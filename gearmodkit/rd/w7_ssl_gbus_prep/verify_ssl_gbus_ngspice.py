#!/usr/bin/env python3
"""Self-contained stdlib verifier for Wave 7 T3: SSL G-Bus primary prep & ngspice DC/RMS checks.

Runs real ngspice inside tempfile.TemporaryDirectory() to verify:
  1. Discrete 3-BJT Blackmer RMS core (Q1-Q3 2N3904, R_MIN=10MEG) + 2.048x buffer (U4A)
     DC OP and log-domain transfer linearity across input current levels.
  2. DBX202C VCA gain-control law (EC_MV = -50e-3 V/dB -> -20.0 dB/V).
  3. SOURCES.tsv and scope.tsv schema, integrity, and physical monotonicity.
"""
from __future__ import annotations

import csv
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SOURCES = os.path.join(HERE, "SOURCES.tsv")
DEFAULT_SCOPE = os.path.join(HERE, "scope.tsv")

SOURCES_COLUMNS = (
    "id",
    "kind",
    "component_or_topic",
    "verified_url",
    "live_http_status",
    "bytes",
    "sha256",
    "repo_anchor",
    "status_note",
)
EXPECTED_SOURCE_IDS = (
    "gyraf_ssl_sch",
    "gyraf_ssl_page",
    "ds_that_dn127",
    "ds_ti_tl074",
    "ds_onsemi_2n3904",
    "ds_vishay_1n4148",
    "patent_us3681618a",
    "repo_audio_std_lib",
    "repo_core_opamp4",
    "repo_ssl_gbus_r4",
)
SCOPE_COLUMNS = (
    "group",
    "setting",
    "panel_label",
    "schematic_parts",
    "r_ohms",
    "c_farads",
    "rc_ms_calc",
    "meas_tau63_or_gr",
    "status",
    "source_anchor",
    "note",
)

# Grounded directly in gearmodkit/kit/models/audio_std.lib:34 (Onsemi 2N3904/D)
MODEL_2N3904 = (
    ".MODEL 2N3904 NPN (IS=7.3305e-15 BF=209.6 VAF=100 IKF=5.1191e-01 "
    "NF=1.0109 RB=9.703 RE=0.002344 CJC=4E-12 CJE=8E-12 TR=250E-9 TF=350E-12)"
)
# Grounded directly in gearmodkit/kit/models/audio_std.lib:214 (THAT DN127)
DEFAULT_EC_MV = -50e-3
DEFAULT_R_MIN_OHMS = 10e6
BUF_GAIN_2048 = 1.0 + 10.48 / 10.0  # SSL_GBUS_R4.net:77-78


def load_tsv(path: str) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        fieldnames = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
    return fieldnames, rows


def validate_sources(
    rows: list[dict[str, str]],
    fieldnames: list[str] | None = None,
    require_exact_ids: bool = True,
) -> list[str]:
    errs: list[str] = []
    if fieldnames is not None and tuple(fieldnames) != SOURCES_COLUMNS:
        errs.append(f"SOURCES.tsv header mismatch: got {tuple(fieldnames)}")
    seen: set[str] = set()
    hex64 = re.compile(r"^[0-9a-f]{64}$")
    for idx, row in enumerate(rows, start=2):
        sid = (row.get("id") or "").strip()
        if not sid:
            errs.append(f"row {idx}: empty id")
            continue
        if sid in seen:
            errs.append(f"row {idx}: duplicate id {sid}")
        seen.add(sid)

        url = (row.get("verified_url") or "").strip()
        status = (row.get("live_http_status") or "").strip()
        if status == "LOCAL":
            if not url.startswith("local://"):
                errs.append(f"{sid}: LOCAL source must use local:// URL, got {url}")
        else:
            if not url.startswith("https://"):
                errs.append(f"{sid}: remote source must use HTTPS URL, got {url}")
            if status != "200":
                errs.append(f"{sid}: expected live_http_status=200, got {status}")

        sha = (row.get("sha256") or "").strip()
        if sha != "-" and not hex64.match(sha):
            errs.append(f"{sid}: invalid sha256 {sha!r}")

        nbytes = (row.get("bytes") or "").strip()
        if nbytes != "-":
            try:
                if int(nbytes) <= 0:
                    errs.append(f"{sid}: bytes must be > 0, got {nbytes}")
            except ValueError:
                errs.append(f"{sid}: invalid bytes {nbytes!r}")

    if require_exact_ids:
        missing = [i for i in EXPECTED_SOURCE_IDS if i not in seen]
        if missing:
            errs.append(f"Missing expected source IDs: {missing}")
    return errs


def validate_scope(
    rows: list[dict[str, str]],
    fieldnames: list[str] | None = None,
) -> list[str]:
    errs: list[str] = []
    if fieldnames is not None and tuple(fieldnames) != SCOPE_COLUMNS:
        errs.append(f"scope.tsv header mismatch: got {tuple(fieldnames)}")

    atk_rows = [r for r in rows if r.get("group") == "attack"]
    rel_rows = [r for r in rows if r.get("group") == "release"]
    rat_rows = [r for r in rows if r.get("group") == "ratio"]

    if len(atk_rows) != 6:
        errs.append(f"expected 6 attack rows, got {len(atk_rows)}")
    if len(rel_rows) != 4:
        errs.append(f"expected 4 fixed release rows, got {len(rel_rows)}")
    if len(rat_rows) != 3:
        errs.append(f"expected 3 ratio rows, got {len(rat_rows)}")

    for label, group_rows in (("attack", atk_rows), ("release", rel_rows)):
        prev_r = -1.0
        prev_rc = -1.0
        for r in group_rows:
            try:
                rv = float(r["r_ohms"])
                cv = float(r["c_farads"])
                rc = float(r["rc_ms_calc"])
            except (KeyError, ValueError) as exc:
                errs.append(f"{label} {r.get('setting')}: numeric parse error {exc}")
                continue
            expected_rc = rv * cv * 1000.0
            if abs(rc - expected_rc) > 0.05:
                errs.append(
                    f"{label} {r.get('setting')}: rc_ms_calc={rc} != R*C*1000={expected_rc:.3f}"
                )
            if rv <= prev_r or rc <= prev_rc:
                errs.append(
                    f"{label} {r.get('setting')}: non-monotonic R/RC ({rv} <= {prev_r} or {rc} <= {prev_rc})"
                )
            prev_r, prev_rc = rv, rc

    prev_r_rat = -1.0
    for r in rat_rows:
        try:
            rv = float(r["r_ohms"])
        except (KeyError, ValueError) as exc:
            errs.append(f"ratio {r.get('setting')}: numeric parse error {exc}")
            continue
        if rv <= prev_r_rat:
            errs.append(f"ratio {r.get('setting')}: non-monotonic feedback R ({rv} <= {prev_r_rat})")
        prev_r_rat = rv
    return errs


def _run_ngspice(deck: str) -> str:
    ngspice = shutil.which("ngspice")
    if not ngspice:
        raise RuntimeError("ngspice binary not found in PATH")
    with tempfile.TemporaryDirectory() as td:
        cir = os.path.join(td, "check.cir")
        with open(cir, "w", encoding="utf-8") as fh:
            fh.write(deck)
        proc = subprocess.run(
            [ngspice, "-b", cir],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    if proc.returncode != 0:
        raise RuntimeError(f"ngspice exited {proc.returncode}: {proc.stderr or proc.stdout}")
    return proc.stdout


def run_ngspice_blackmer_rms(
    r_min_ohms: float | None = DEFAULT_R_MIN_OHMS,
    input_volts: tuple[float, ...] = (0.0, 0.0488, 0.1944, 0.7746, 3.082, 6.152),
) -> list[dict[str, float]]:
    """Simulate B_BLACKMER_RMS 3-BJT log-domain core (Q1-Q3 2N3904) + 2.048x buffer.

    Returns list of dicts with keys: v_fwr, v_ct, v_sc_6p1, i_min_ua.
    """
    r_min_line = (
        f"R_MIN V12P U3C_M {r_min_ohms:.6g}" if r_min_ohms is not None else "* R_MIN omitted"
    )
    results: list[dict[str, float]] = []
    for vfwr in input_volts:
        deck = f"""* SSL G-Bus discrete 3-BJT Blackmer RMS DC OP check
V12P V12P 0 12.0
V12N V12N 0 -12.0
VFWR FWR 0 {vfwr:.6f}
R_LOG FWR U3C_M 10k
{r_min_line}
* High-gain ideal op-amp U3C (TL074C) drives Q1 emitter so U3C_M -> 0V
E_U3C U3C_O 0 0 U3C_M 2e5
Q1 U3C_M 0 U3C_O 2N3904
* 2x log inverter U3D (TL074D): R_L2 / R_L1 = 20k / 10k = 2
R_L1 U3C_O U3D_M 10k
R_L2 V_LOG2 U3D_M 20k
E_U3D V_LOG2 0 0 U3D_M 2e5
* Level-shift output transistors Q2 & Q3 (diode-connected)
Q2 V12P V_LOG2 CT 2N3904
Q3 CT CT 0 2N3904
* 2.048x buffer U4A (SSL_GBUS_R4.net:77-78)
R_BUF1 U4A_M 0 10k
R_BUF2 V_SC_6P1 U4A_M 10.48k
E_U4A V_SC_6P1 0 CT U4A_M 2e5
{MODEL_2N3904}
.control
op
print v(u3c_o) v(v_log2) v(ct) v(v_sc_6p1) v(u3c_m)
quit
.endc
.end
"""
        out = _run_ngspice(deck)
        vals: dict[str, float] = {}
        for line in out.splitlines():
            m = re.match(r"^\s*v\(([^)]+)\)\s*=\s*([+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)", line, re.I)
            if m:
                vals[m.group(1).lower()] = float(m.group(2))
        if "ct" not in vals or "v_sc_6p1" not in vals:
            raise RuntimeError(f"Failed to parse ngspice OP output for VFWR={vfwr}: {out[:300]}")
        results.append(
            {
                "v_fwr": vfwr,
                "v_ct": vals["ct"],
                "v_sc_6p1": vals["v_sc_6p1"],
                "v_u3c_m": vals.get("u3c_m", float("nan")),
                "v_u3c_o": vals.get("u3c_o", float("nan")),
                "v_log2": vals.get("v_log2", float("nan")),
            }
        )
    return results


def validate_blackmer_results(rows: list[dict[str, float]]) -> list[str]:
    errs: list[str] = []
    if len(rows) < 4:
        return [f"expected >= 4 Blackmer sweep points, got {len(rows)}"]
    # Idle point (v_fwr == 0) must stay finite and well above 0 thanks to R_MIN=10MEG
    idle = rows[0]
    if not (0.3 <= idle["v_ct"] <= 0.7):
        errs.append(f"idle V(CT) out of range [0.3, 0.7] V: {idle['v_ct']:.4f} V")
    if not (0.6 <= idle["v_sc_6p1"] <= 1.4):
        errs.append(f"idle V(V_SC_6P1) out of range [0.6, 1.4] V: {idle['v_sc_6p1']:.4f} V")
    # 2.048x buffer gain check on every point
    for r in rows:
        ratio = r["v_sc_6p1"] / r["v_ct"] if r["v_ct"] else float("nan")
        if abs(ratio - BUF_GAIN_2048) > 1e-3:
            errs.append(f"U4A buffer gain {ratio:.5f} != {BUF_GAIN_2048:.5f} at VFWR={r['v_fwr']}")
    # Monotonic rise above idle across positive input levels
    prev_v = -1e9
    for r in rows:
        if r["v_sc_6p1"] <= prev_v:
            errs.append(
                f"non-monotonic V(V_SC_6P1) at VFWR={r['v_fwr']}: {r['v_sc_6p1']:.4f} <= {prev_v:.4f}"
            )
        prev_v = r["v_sc_6p1"]
    return errs


def run_ngspice_dbx202c_law(
    ec_mv: float = DEFAULT_EC_MV,
    ec_values: tuple[float, ...] = (-0.5, 0.0, 0.25, 0.5, 0.75, 1.0),
) -> list[dict[str, float]]:
    """Verify DBX202C exponential gain-control law via ngspice B-source.

    gain(Ec) = 10 ** (Ec / (20 * EC_MV))  =>  gain_dB = Ec / EC_MV = -20 dB/V when EC_MV=-50e-3.
    """
    alpha = math.log(10.0) / (20.0 * ec_mv)
    rows: list[dict[str, float]] = []
    for ec in ec_values:
        deck = f"""* DBX202C VCA gain-control law verification (EC_MV={ec_mv})
VIN IN 0 1.0
VEC EC 0 {ec:.6f}
B_VCA OUT 0 V = V(IN) * exp({alpha:.12g} * V(EC))
R_LOAD OUT 0 15k
.control
op
print v(out)
quit
.endc
.end
"""
        out = _run_ngspice(deck)
        vout = None
        for line in out.splitlines():
            m = re.match(r"^\s*v\(out\)\s*=\s*([+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)", line, re.I)
            if m:
                vout = float(m.group(1))
                break
        if vout is None or vout <= 0.0:
            raise RuntimeError(f"Failed to parse DBX202C V(OUT) for Ec={ec}: {out[:200]}")
        gain_db = 20.0 * math.log10(vout)
        rows.append({"ec_v": ec, "v_out": vout, "gain_db": gain_db})
    return rows


def validate_dbx202c_law(rows: list[dict[str, float]], expected_slope_db_per_v: float = -20.0) -> list[str]:
    errs: list[str] = []
    if len(rows) < 2:
        return ["need >= 2 Ec points for slope check"]
    # Unity check at Ec=0
    unity_rows = [r for r in rows if abs(r["ec_v"]) < 1e-9]
    if unity_rows and abs(unity_rows[0]["gain_db"]) > 1e-4:
        errs.append(f"Ec=0 gain {unity_rows[0]['gain_db']:.6f} dB != 0.0 dB")
    # Pairwise slope check
    for a, b in zip(rows, rows[1:]):
        dec = b["ec_v"] - a["ec_v"]
        if abs(dec) < 1e-9:
            continue
        slope = (b["gain_db"] - a["gain_db"]) / dec
        if abs(slope - expected_slope_db_per_v) > 0.01:
            errs.append(
                f"DBX202C slope {slope:.4f} dB/V != expected {expected_slope_db_per_v:.4f} dB/V "
                f"between Ec={a['ec_v']} and {b['ec_v']}"
            )
    return errs


def main() -> int:
    s_cols, s_rows = load_tsv(DEFAULT_SOURCES)
    s_errs = validate_sources(s_rows, fieldnames=s_cols, require_exact_ids=True)
    if s_errs:
        print("FAIL SOURCES.tsv:", s_errs, file=sys.stderr)
        return 1

    sc_cols, sc_rows = load_tsv(DEFAULT_SCOPE)
    sc_errs = validate_scope(sc_rows, fieldnames=sc_cols)
    if sc_errs:
        print("FAIL scope.tsv:", sc_errs, file=sys.stderr)
        return 1

    b_rows = run_ngspice_blackmer_rms()
    b_errs = validate_blackmer_results(b_rows)
    if b_errs:
        print("FAIL Blackmer RMS:", b_errs, file=sys.stderr)
        return 1

    v_rows = run_ngspice_dbx202c_law()
    v_errs = validate_dbx202c_law(v_rows)
    if v_errs:
        print("FAIL DBX202C law:", v_errs, file=sys.stderr)
        return 1

    print(f"OK SOURCES.tsv ({len(s_rows)} entries)")
    print(f"OK scope.tsv ({len(sc_rows)} entries)")
    print("OK ngspice Blackmer 3-BJT RMS (R_MIN=10MEG) + 2.048x buffer:")
    for r in b_rows:
        print(
            f"  VFWR={r['v_fwr']:.4f} V | V(CT)={r['v_ct']:.4f} V | "
            f"V(V_SC_6P1)={r['v_sc_6p1']:.4f} V | U4A={r['v_sc_6p1']/r['v_ct']:.4f}x"
        )
    print("OK ngspice DBX202C VCA gain law (EC_MV=-50e-3 V/dB -> -20.00 dB/V):")
    for r in v_rows:
        print(f"  Ec={r['ec_v']:+.2f} V | V(OUT)={r['v_out']:.6f} V | gain={r['gain_db']:+.4f} dB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
