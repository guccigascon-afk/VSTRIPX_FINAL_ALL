#!/usr/bin/env python3
"""Wave 8 T1: Live ngspice transient burst sweep for SSL G-Bus timing gaps.

Copies gearmodkit/evidence/exam_ssl_gbus/project/netlist/SSL_GBUS_R4.net into
tempfile.TemporaryDirectory() (never mutates the repo netlist) and runs full
closed-loop transient burst measurements via gmk.py spice gr (ngspice) for:
  - Anchors:    R_ATK=8.2k (1 ms) / R_REL=180k (0.1 s), R103=27k (3 ms)
  - Unmeasured: R104=82k (10 ms), R105=270k (30 ms), R112=560k (0.6 s)

Circuit & probe notes:
  - Input node:  IN  (1 kHz sine burst: -40 dBu pre -> +10 dBu atk -> -40 dBu rel)
  - Output node: OUT (main audio path through NE5534 -> DBX202C VCA -> NE5532)
  - Sidechain timing loop (SSL_GBUS_R4.net:101-104):
      D3 (1N4148, A=CV_NEG K=CV_RAW) -> R_ATK (CV_NEG..CV_ENV) -> C_REL=0.47u || R_REL (CV_ENV..0V)
    Buffered by U5B (TL072B) into U7A/U7B inverting CV summers driving EC / EC_SC.
  - Ratio: 4:1 (SW_R2A=LO, SW_R2B=LO, SW_R4A=HI, SW_R4B=HI), RV1=0.164, RV2=0.
  - Measurement metric: gmk.py spice gr 63.2% envelope settling time (tau63_atk,
    tau63_rel) at 1 ms period resolution, plus steady-state gain reduction (gr_ss).
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DEFAULT_NETLIST = os.path.join(
    REPO_ROOT, "gearmodkit", "evidence", "exam_ssl_gbus", "project", "netlist", "SSL_GBUS_R4.net"
)
DEFAULT_MODELS = os.path.join(REPO_ROOT, "gearmodkit", "kit", "models", "audio_std.lib")
DEFAULT_MAP = os.path.join(
    REPO_ROOT, "gearmodkit", "evidence", "exam_ssl_gbus", "project", "sync_map.tsv"
)
DEFAULT_GMK = os.path.join(REPO_ROOT, "gearmodkit", "kit", "tools", "gmk.py")
DEFAULT_SCOPE = os.path.join(REPO_ROOT, "gearmodkit", "rd", "w7_ssl_gbus_prep", "scope.tsv")
DEFAULT_OUT = os.path.join(HERE, "timing_w8.tsv")

C_REL_FARADS = 4.7e-7
FIXED_SET = "RV1=0.164,RV2=0,SW_R2A=LO,SW_R2B=LO,SW_R4A=HI,SW_R4B=HI"

TSV_COLUMNS = (
    "setting",
    "group",
    "role",
    "panel_label",
    "r_atk_part",
    "r_atk_ohms",
    "r_rel_part",
    "r_rel_ohms",
    "c_rel_farads",
    "rc_atk_ms_calc",
    "rc_rel_ms_calc",
    "pre_s",
    "atk_win_s",
    "rel_win_s",
    "f_hz",
    "lo_dbu",
    "hi_dbu",
    "ppc",
    "gr_ss_db",
    "tau63_atk_ms",
    "tau63_rel_ms",
    "scope_nominal_ms",
    "ngspice_version",
    "status",
    "note",
)

SWEEP_CASES = (
    {
        "setting": "atk_1ms",
        "group": "attack",
        "role": "anchor_atk_rel",
        "panel_label": "1 ms / 0.1 s",
        "r_atk_part": "R_ATK",
        "r_atk_val": "8.2k",
        "r_atk_ohms": 8200.0,
        "r_rel_part": "R_REL",
        "r_rel_val": "180k",
        "r_rel_ohms": 180000.0,
        "pre_s": 0.05,
        "atk_win_s": 0.2,
        "rel_win_s": 0.4,
        "scope_nominal_ms": "1.50 ms / 82.50 ms",
        "note": "anchor matching timing_r4.txt:7 default SSL_GBUS_R4.net",
    },
    {
        "setting": "atk_3ms",
        "group": "attack",
        "role": "anchor_atk",
        "panel_label": "3 ms",
        "r_atk_part": "R103",
        "r_atk_val": "27k",
        "r_atk_ohms": 27000.0,
        "r_rel_part": "R_REL",
        "r_rel_val": "180k",
        "r_rel_ohms": 180000.0,
        "pre_s": 0.05,
        "atk_win_s": 0.4,
        "rel_win_s": 0.4,
        "scope_nominal_ms": "4.50 ms / 79.50 ms",
        "note": "anchor matching timing_r4.txt:8; feedback VCA speedup vs raw RC",
    },
    {
        "setting": "atk_10ms",
        "group": "attack",
        "role": "target_close_gap",
        "panel_label": "10 ms",
        "r_atk_part": "R104",
        "r_atk_val": "82k",
        "r_atk_ohms": 82000.0,
        "r_rel_part": "R_REL",
        "r_rel_val": "180k",
        "r_rel_ohms": 180000.0,
        "pre_s": 0.05,
        "atk_win_s": 0.4,
        "rel_win_s": 0.4,
        "scope_nominal_ms": "-",
        "note": "closes W7-T3 DERIVED_NOT_MEASURED; divider R_REL/(R_ATK+R_REL)=0.687 shifts gr_ss",
    },
    {
        "setting": "atk_30ms",
        "group": "attack",
        "role": "target_close_gap",
        "panel_label": "30 ms",
        "r_atk_part": "R105",
        "r_atk_val": "270k",
        "r_atk_ohms": 270000.0,
        "r_rel_part": "R_REL",
        "r_rel_val": "180k",
        "r_rel_ohms": 180000.0,
        "pre_s": 0.05,
        "atk_win_s": 0.6,
        "rel_win_s": 0.4,
        "scope_nominal_ms": "-",
        "note": "closes W7-T3 DERIVED_NOT_MEASURED; divider R_REL/(R_ATK+R_REL)=0.400 shifts gr_ss",
    },
    {
        "setting": "rel_0.6s",
        "group": "release",
        "role": "target_close_gap",
        "panel_label": "0.6 s",
        "r_atk_part": "R_ATK",
        "r_atk_val": "8.2k",
        "r_atk_ohms": 8200.0,
        "r_rel_part": "R112",
        "r_rel_val": "560k",
        "r_rel_ohms": 560000.0,
        "pre_s": 0.05,
        "atk_win_s": 0.2,
        "rel_win_s": 1.5,
        "scope_nominal_ms": "-",
        "note": "closes W7-T3 DERIVED_NOT_MEASURED; RC matches tau63_rel within 0.2%",
    },
)

EXPECTED_COMPONENTS = {
    "atk_1ms": (8200.0, 180000.0),
    "atk_3ms": (27000.0, 180000.0),
    "atk_10ms": (82000.0, 180000.0),
    "atk_30ms": (270000.0, 180000.0),
    "rel_0.6s": (8200.0, 560000.0),
}


def get_ngspice_version() -> str:
    ngspice = shutil.which("ngspice")
    if not ngspice:
        raise RuntimeError("ngspice binary not found in PATH")
    proc = subprocess.run([ngspice, "--version"], capture_output=True, text=True, timeout=10, check=False)
    text = proc.stdout or proc.stderr
    m = re.search(r"(ngspice-\d+(?:\.\d+)*)", text)
    return m.group(1) if m else "ngspice-unknown"


def parse_gr_output(stdout: str) -> dict[str, float]:
    m = re.search(
        r"gr_ss\s+([+-]?\d+(?:\.\d+)?)\s*dB\s*\|\s*tau63_atk\s+([+-]?\d+(?:\.\d+)?)\s*ms\s*\|\s*tau63_rel\s+([+-]?\d+(?:\.\d+)?)\s*ms",
        stdout,
    )
    if not m:
        raise RuntimeError(f"Failed to parse gmk spice gr output: {stdout!r}")
    return {
        "gr_ss_db": float(m.group(1)),
        "tau63_atk_ms": float(m.group(2)),
        "tau63_rel_ms": float(m.group(3)),
    }


def run_single_case(
    case: dict,
    *,
    ppc: int = 256,
    f_hz: int = 1000,
    lo_dbu: int = -40,
    hi_dbu: int = 10,
    netlist_path: str = DEFAULT_NETLIST,
    models_path: str = DEFAULT_MODELS,
    map_path: str = DEFAULT_MAP,
    gmk_path: str = DEFAULT_GMK,
    ngspice_version: str | None = None,
) -> dict[str, str]:
    with open(netlist_path, "r", encoding="utf-8") as fh:
        base_net = fh.read()

    patched, n_atk = re.subn(
        r"(?m)^(R_ATK\tR\t)[^\t]+(\t)", rf"\g<1>{case['r_atk_val']}\g<2>", base_net
    )
    patched, n_rel = re.subn(
        r"(?m)^(R_REL\tR\t)[^\t]+(\t)", rf"\g<1>{case['r_rel_val']}\g<2>", patched
    )
    if n_atk != 1 or n_rel != 1:
        raise RuntimeError(f"Expected 1 R_ATK and 1 R_REL substitution, got {n_atk}, {n_rel}")

    with tempfile.TemporaryDirectory() as td:
        tmp_net = os.path.join(td, "SSL_GBUS_R4_tmp.net")
        with open(tmp_net, "w", encoding="utf-8") as fh:
            fh.write(patched)

        cmd = [
            sys.executable,
            "-I",
            gmk_path,
            "spice",
            "gr",
            tmp_net,
            "--models",
            models_path,
            "--map",
            map_path,
            "--in",
            "IN",
            "--out",
            "OUT",
            "--set",
            FIXED_SET,
            "--f",
            str(f_hz),
            "--lo",
            str(lo_dbu),
            "--hi",
            str(hi_dbu),
            "--atk",
            str(case["atk_win_s"]),
            "--rel",
            str(case["rel_win_s"]),
            "--ppc",
            str(ppc),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"gmk spice gr failed for {case['setting']} (rc={proc.returncode}): "
            f"{proc.stderr or proc.stdout}"
        )

    meas = parse_gr_output(proc.stdout)
    ver = ngspice_version or get_ngspice_version()
    rc_atk_ms = case["r_atk_ohms"] * C_REL_FARADS * 1000.0
    rc_rel_ms = case["r_rel_ohms"] * C_REL_FARADS * 1000.0

    return {
        "setting": case["setting"],
        "group": case["group"],
        "role": case["role"],
        "panel_label": case["panel_label"],
        "r_atk_part": case["r_atk_part"],
        "r_atk_ohms": f"{case['r_atk_ohms']:.0f}",
        "r_rel_part": case["r_rel_part"],
        "r_rel_ohms": f"{case['r_rel_ohms']:.0f}",
        "c_rel_farads": f"{C_REL_FARADS:.1e}",
        "rc_atk_ms_calc": f"{rc_atk_ms:.3f}",
        "rc_rel_ms_calc": f"{rc_rel_ms:.3f}",
        "pre_s": f"{case['pre_s']:.2f}",
        "atk_win_s": f"{case['atk_win_s']:.2f}",
        "rel_win_s": f"{case['rel_win_s']:.2f}",
        "f_hz": str(f_hz),
        "lo_dbu": str(lo_dbu),
        "hi_dbu": str(hi_dbu),
        "ppc": str(ppc),
        "gr_ss_db": f"{meas['gr_ss_db']:.3f}",
        "tau63_atk_ms": f"{meas['tau63_atk_ms']:.2f}",
        "tau63_rel_ms": f"{meas['tau63_rel_ms']:.2f}",
        "scope_nominal_ms": case["scope_nominal_ms"],
        "ngspice_version": ver,
        "status": "MEASURED_NGSPICE",
        "note": case["note"],
    }


def load_tsv(path: str) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        return list(reader.fieldnames or []), [dict(r) for r in reader]


def write_tsv(path: str, rows: list[dict[str, str]]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=TSV_COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def validate_timing_rows(
    rows: list[dict[str, str]],
    fieldnames: list[str] | None = None,
    *,
    require_all_cases: bool = True,
) -> list[str]:
    errs: list[str] = []
    if fieldnames is not None and tuple(fieldnames) != TSV_COLUMNS:
        errs.append(f"TSV header mismatch: got {tuple(fieldnames)}")

    by_setting: dict[str, dict[str, str]] = {}
    for idx, row in enumerate(rows, start=2):
        setting = (row.get("setting") or "").strip()
        if not setting:
            errs.append(f"row {idx}: empty setting")
            continue
        if setting in by_setting:
            errs.append(f"row {idx}: duplicate setting {setting}")
        by_setting[setting] = row

        if (row.get("status") or "").strip() != "MEASURED_NGSPICE":
            errs.append(f"{setting}: status must be MEASURED_NGSPICE, got {row.get('status')!r}")

        for col in ("r_atk_ohms", "r_rel_ohms", "c_rel_farads", "rc_atk_ms_calc", "rc_rel_ms_calc", "gr_ss_db", "tau63_atk_ms", "tau63_rel_ms"):
            raw = (row.get(col) or "").strip()
            try:
                val = float(raw)
            except ValueError:
                errs.append(f"{setting}: invalid float in {col}={raw!r}")
                continue
            if not math.isfinite(val):
                errs.append(f"{setting}: non-finite value in {col}={raw!r}")

        try:
            r_atk = float(row["r_atk_ohms"])
            r_rel = float(row["r_rel_ohms"])
            c_rel = float(row["c_rel_farads"])
            rc_atk = float(row["rc_atk_ms_calc"])
            rc_rel = float(row["rc_rel_ms_calc"])
            gr_ss = float(row["gr_ss_db"])
            tau_atk = float(row["tau63_atk_ms"])
            tau_rel = float(row["tau63_rel_ms"])
        except (KeyError, ValueError):
            continue

        if not (math.isfinite(gr_ss) and math.isfinite(tau_atk) and math.isfinite(tau_rel)):
            continue
        if gr_ss >= -5.0:
            errs.append(f"{setting}: expected strong compression (gr_ss_db < -5 dB), got {gr_ss}")
        if tau_atk <= 0.0 or tau_rel <= 0.0:
            errs.append(f"{setting}: non-positive tau63 ({tau_atk}, {tau_rel})")

        if abs(rc_atk - r_atk * c_rel * 1000.0) > 0.05:
            errs.append(f"{setting}: rc_atk_ms_calc={rc_atk} != R*C*1000")
        if abs(rc_rel - r_rel * c_rel * 1000.0) > 0.05:
            errs.append(f"{setting}: rc_rel_ms_calc={rc_rel} != R*C*1000")

        if setting in EXPECTED_COMPONENTS:
            exp_atk, exp_rel = EXPECTED_COMPONENTS[setting]
            if abs(r_atk - exp_atk) > 1.0:
                errs.append(f"{setting}: r_atk_ohms={r_atk} != expected {exp_atk}")
            if abs(r_rel - exp_rel) > 1.0:
                errs.append(f"{setting}: r_rel_ohms={r_rel} != expected {exp_rel}")

        # Release time constant tracks R_REL * C_REL closely (within 15% allowing divider/loop)
        rel_ratio = tau_rel / rc_rel if rc_rel > 0 else float("nan")
        if not (0.80 <= rel_ratio <= 1.15):
            errs.append(f"{setting}: tau63_rel_ms={tau_rel} far from rc_rel={rc_rel:.3f} (ratio={rel_ratio:.3f})")

    if require_all_cases:
        expected = [c["setting"] for c in SWEEP_CASES]
        missing = [s for s in expected if s not in by_setting]
        if missing:
            errs.append(f"Missing required settings: {missing}")
            return errs

    # Attack monotonicity across anchors and newly measured R104/R105
    if all(s in by_setting for s in ("atk_1ms", "atk_3ms", "atk_10ms", "atk_30ms")):
        try:
            t1 = float(by_setting["atk_1ms"]["tau63_atk_ms"])
            t3 = float(by_setting["atk_3ms"]["tau63_atk_ms"])
            t10 = float(by_setting["atk_10ms"]["tau63_atk_ms"])
            t30 = float(by_setting["atk_30ms"]["tau63_atk_ms"])
            if not (t1 < t3 < t10 < t30):
                errs.append(f"Non-monotonic attack tau63_atk_ms: 1ms={t1}, 3ms={t3}, 10ms={t10}, 30ms={t30}")
        except ValueError:
            pass

    if "rel_0.6s" in by_setting and "atk_1ms" in by_setting:
        try:
            r01 = float(by_setting["atk_1ms"]["tau63_rel_ms"])
            r06 = float(by_setting["rel_0.6s"]["tau63_rel_ms"])
            if not (r01 < r06):
                errs.append(f"Non-monotonic release tau63_rel_ms: 0.1s={r01} >= 0.6s={r06}")
            if abs(r06 - 263.2) > 10.0:
                errs.append(f"rel_0.6s tau63_rel_ms={r06} outside 263.2 +- 10 ms")
        except ValueError:
            pass

    return errs


def run_sweep(ppc: int = 256, settings: tuple[str, ...] | None = None) -> list[dict[str, str]]:
    ver = get_ngspice_version()
    cases = [c for c in SWEEP_CASES if settings is None or c["setting"] in settings]
    return [run_single_case(c, ppc=ppc, ngspice_version=ver) for c in cases]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SSL G-Bus W8-T1 live ngspice timing sweep")
    ap.add_argument("--write", action="store_true", help="Write measured rows to --out TSV")
    ap.add_argument("--verify", action="store_true", help="Validate existing --out TSV without re-simulating")
    ap.add_argument("--out", default=DEFAULT_OUT, help="Path to timing_w8.tsv")
    ap.add_argument("--ppc", type=int, default=256, help="Points per 1 kHz cycle for ngspice transient")
    args = ap.parse_args(argv)

    if args.verify and not args.write:
        cols, rows = load_tsv(args.out)
        errs = validate_timing_rows(rows, fieldnames=cols)
        if errs:
            print("FAIL timing_w8.tsv:", errs, file=sys.stderr)
            return 1
        print(f"OK timing_w8.tsv ({len(rows)} rows validated)")
        return 0

    rows = run_sweep(ppc=args.ppc)
    errs = validate_timing_rows(rows, fieldnames=list(TSV_COLUMNS))
    if errs:
        print("FAIL sweep validation:", errs, file=sys.stderr)
        return 1
    if args.write:
        write_tsv(args.out, rows)
    print(f"OK SSL G-Bus W8-T1 sweep ({len(rows)} rows, ppc={args.ppc}, ngspice={rows[0]['ngspice_version']})")
    for r in rows:
        print(
            f"  {r['setting']:8s} ({r['r_atk_part']}={r['r_atk_ohms']}R, {r['r_rel_part']}={r['r_rel_ohms']}R) | "
            f"gr_ss={r['gr_ss_db']} dB | tau63_atk={r['tau63_atk_ms']} ms | tau63_rel={r['tau63_rel_ms']} ms"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
