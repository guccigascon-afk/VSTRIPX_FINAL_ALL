#!/usr/bin/env python3
"""Live ngspice verification bench for W10-T3: Teletronix LA-2A Complete Signal-Chain.

Executes all SPICE netlists inside tempfile.TemporaryDirectory() using the
self-contained la2a_chain.lib in this directory (zero modification to
gearmodkit/kit/models/audio_std.lib).

Measurements (100% live ngspice-39, zero mocked/hardcoded numbers):
  1. DC operating points: V1A/V1B (12AX7A), V2A/V2B (12BH7A WCF), V3 (12AX7A SC),
     V4 (6AQ5A EL driver) plate/cathode/screen/B+ voltages.
  2. Small-signal Frequency Response: 20 Hz, 100 Hz, 1 kHz, 10 kHz, 20 kHz
     at 0 dB GR (dark T4B, R_cell = 10 MEG).
  3. Gain Reduction Sweep: stepped T4B CdS photoresistor R_cell from dark
     (10 MEG) down to compressed (1.0 kOhm).
  4. Transient 1 kHz THD at +10 dBu output (2.4495 Vrms / 3.464 Vpk into 600 ohm,
     dark T4B) via ngspice .tran + fourier.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from typing import Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_PATH = os.path.join(HERE, "la2a_chain.lib")

# Stepped T4B CdS photoresistor values anchored to W8-T3 (R_ser = 68k, R_dark = 10MEG,
# R_on_eff = 2k, gamma = 1.6) plus 1.0k deep-compression point.
T4B_R_CELL_STEPS_OHM: List[Tuple[str, float]] = [
    ("dark_s0.00", 10_000_000.0),
    ("s0.05", 240_340.0),
    ("s0.10", 79_610.0),
    ("s0.20", 26_210.0),
    ("s0.40", 8_660.0),
    ("s0.60", 4_530.0),
    ("s0.80", 2_860.0),
    ("s1.00", 2_000.0),
    ("deep_1k", 1_000.0),
]

FR_FREQS_HZ = [20.0, 100.0, 1000.0, 10000.0, 20000.0]


def find_ngspice() -> str:
    exe = shutil.which("ngspice")
    if not exe:
        raise RuntimeError("ngspice executable not found in PATH")
    return exe


def get_ngspice_version() -> str:
    exe = find_ngspice()
    proc = subprocess.run([exe, "--version"], capture_output=True, text=True, check=False)
    for line in (proc.stdout + proc.stderr).splitlines():
        if "ngspice-" in line:
            return line.strip("* ").split(":")[0].strip()
    return "unknown"


def run_ngspice_deck(deck_text: str, timeout: int = 45) -> Tuple[str, str]:
    exe = find_ngspice()
    with tempfile.TemporaryDirectory(prefix="gmk_w10_t3_") as tmpdir:
        cir_path = os.path.join(tmpdir, "deck.cir")
        with open(cir_path, "w", encoding="utf-8") as fh:
            fh.write(deck_text)
        proc = subprocess.run(
            [exe, "-b", cir_path],
            cwd=tmpdir,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"ngspice exited with rc={proc.returncode}\n"
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        return proc.stdout, proc.stderr


def _parse_op_val(stdout: str, name: str) -> float:
    m = re.search(
        rf"^\s*{re.escape(name)}\s*=\s*([0-9eE+\-.]+)",
        stdout,
        re.MULTILINE | re.IGNORECASE,
    )
    if not m:
        raise RuntimeError(f"Missing OP value {name} in ngspice output:\n{stdout[:1500]}")
    val = float(m.group(1))
    if not math.isfinite(val):
        raise RuntimeError(f"Non-finite OP value {name}={val}")
    return val


def _parse_ac_table(stdout: str) -> List[Tuple[float, float]]:
    rows: List[Tuple[float, float]] = []
    line_re = re.compile(
        r"^\s*\d+\s+([0-9eE+\-.]+)\s+([0-9eE+\-.]+)",
        re.MULTILINE,
    )
    for m in line_re.finditer(stdout):
        f = float(m.group(1))
        mag = float(m.group(2))
        if f > 0.0 and math.isfinite(mag):
            rows.append((f, mag))
    if not rows:
        raise RuntimeError(f"No AC rows parsed from ngspice output:\n{stdout[:1500]}")
    return rows


def _mag_to_db(mag: float) -> float:
    if mag <= 1e-30:
        return -600.0
    return 20.0 * math.log10(mag)


def _interp_db(rows: List[Tuple[float, float]], target_hz: float) -> float:
    # Exact match check first
    for f, m in rows:
        if abs(f - target_hz) / target_hz < 1e-4:
            return _mag_to_db(m)
    # Log-frequency linear interpolation in dB
    for i in range(len(rows) - 1):
        f0, m0 = rows[i]
        f1, m1 = rows[i + 1]
        if f0 <= target_hz <= f1:
            t = (math.log10(target_hz) - math.log10(f0)) / (math.log10(f1) - math.log10(f0))
            return _mag_to_db(m0) * (1.0 - t) + _mag_to_db(m1) * t
    raise RuntimeError(f"Frequency {target_hz} Hz out of AC sweep bounds [{rows[0][0]}, {rows[-1][0]}]")


def _load_lib_text() -> str:
    with open(LIB_PATH, "r", encoding="utf-8") as fh:
        return fh.read()


def build_la2a_netlist(
    r_cell_ohm: float = 10_000_000.0,
    b_plus_v: float = 275.0,
    vin_ac_v: float = 1.0,
    vin_sin_amp_v: float = 0.0,
    vin_sin_freq_hz: float = 1000.0,
    short_nfb: bool = False,
    control_block: str = "",
) -> str:
    lib_text = _load_lib_text()
    if vin_sin_amp_v > 0.0:
        vin_line = f"Vin in_src 0 DC 0 AC {vin_ac_v} SIN(0 {vin_sin_amp_v:.6f} {vin_sin_freq_hz:.1f})"
    else:
        vin_line = f"Vin in_src 0 DC 0 AC {vin_ac_v}"

    if short_nfb:
        # Deliberate mutation: short NFB loop (open feedback / dump cathode to GND)
        nfb_lines = [
            "C_fb v2_out fb_mid 4.7u",
            "R_fb fb_mid 0 1.0",
        ]
    else:
        nfb_lines = [
            "C_fb v2_out fb_mid 4.7u",
            "R_fb fb_mid v1a_k 47k",
        ]

    lines = [
        "* Teletronix LA-2A Complete Signal-Chain Parity Bench (W10-T3)",
        lib_text,
        "",
        "* --- Power Supply ---",
        f"VBPLUS bplus 0 DC {b_plus_v}",
        "",
        "* --- Audio Input + UTC A-10 (MODEL_BOUND 1:10) ---",
        vin_line,
        "R_src in_src a10_p 600",
        "XA10 a10_p 0 a10_s 0 A10_BOUND",
        "",
        "* --- T4B Opto-Attenuator Divider (R_ser=68k, stepped CdS R_cell) ---",
        "R_ser a10_s v1a_g 68k",
        f"R_cell v1a_g 0 {r_cell_ohm:.3f}",
        "R_g1leak v1a_g 0 10MEG",
        "",
        "* --- Audio Stage V1A (12AX7A voltage amp, cathode receives NFB) ---",
        "R_p1a bplus v1a_p 220k",
        "R_k1a v1a_k 0 1.5k",
        "XV1A v1a_p v1a_g v1a_k 12AX7A",
        "",
        "* --- Coupling to V1B ---",
        "C_1 v1a_p v1b_g 0.1u",
        "R_g1b v1b_g 0 470k",
        "",
        "* --- Audio Stage V1B (12AX7A voltage amp) ---",
        "R_p1b bplus v1b_p 100k",
        "R_k1b v1b_k 0 1.5k",
        "C_k1b v1b_k 0 47u",
        "XV1B v1b_p v1b_g v1b_k 12AX7A",
        "",
        "* --- Coupling & Mid-Rail Bias to V2 (12BH7A White Cathode Follower) ---",
        "C_2 v1b_p v2a_g 0.1u",
        "R_b2_top bplus v2_bias 470k",
        "R_b2_bot v2_bias 0 470k",
        "C_b2 v2_bias 0 10u",
        "R_g2a v2_bias v2a_g 470k",
        "R_p2a bplus v2a_p 1.2k",
        "R_k2a v2a_k v2_out 1.0k",
        "XV2A v2a_p v2a_g v2a_k 12BH7A",
        "C_wcf v2a_p v2b_g 0.1u",
        "R_g2b v2b_g 0 470k",
        "R_k2b v2b_k 0 1.0k",
        "XV2B v2_out v2b_g v2b_k 12BH7A",
        "",
        "* --- Global Negative Feedback (V2 out -> V1A cathode, in-phase non-inv loop) ---",
        *nfb_lines,
        "",
        "* --- Output Coupling + UTC A-24 (MODEL_BOUND 5:1 step-down into 600 ohm) ---",
        "C_out v2_out a24_p 10u",
        "XA24 a24_p 0 out 0 A24_BOUND",
        "R_load out 0 600",
        "",
        "* --- Sidechain Stage V3 (12AX7A SC amp) DC operating point ---",
        "R_g3 v3_g 0 1MEG",
        "R_p3 bplus v3_p 100k",
        "R_k3 v3_k 0 1.5k",
        "XV3 v3_p v3_g v3_k 12AX7A",
        "",
        "* --- Sidechain Stage V4 (6AQ5A EL-panel driver) DC operating point ---",
        "R_g4 v4_g1 0 470k",
        "R_p4 bplus v4_p 1.0k",
        "R_sg4 bplus v4_g2 47k",
        "R_k4 v4_k 0 390",
        "XV4 v4_p v4_g2 v4_g1 v4_k 6AQ5A",
        "",
        ".control",
        control_block,
        "quit 0",
        ".endc",
        ".end",
        "",
    ]
    return "\n".join(lines)


def measure_dc_and_fr(
    r_cell_ohm: float = 10_000_000.0,
    b_plus_v: float = 275.0,
    short_nfb: bool = False,
) -> Dict[str, object]:
    ctrl = "\n".join([
        "op",
        "print v(bplus) v(v1a_p) v(v1a_k) v(v1b_p) v(v1b_k) v(v2a_p) v(v2a_k) v(v2_out) v(v2b_k) v(v3_p) v(v3_k) v(v4_p) v(v4_g2) v(v4_k)",
        "ac dec 40 20 20000",
        "print frequency vm(out)",
    ])
    deck = build_la2a_netlist(
        r_cell_ohm=r_cell_ohm,
        b_plus_v=b_plus_v,
        short_nfb=short_nfb,
        control_block=ctrl,
    )
    stdout, _ = run_ngspice_deck(deck)

    nodes = [
        "v(bplus)", "v(v1a_p)", "v(v1a_k)", "v(v1b_p)", "v(v1b_k)",
        "v(v2a_p)", "v(v2a_k)", "v(v2_out)", "v(v2b_k)",
        "v(v3_p)", "v(v3_k)", "v(v4_p)", "v(v4_g2)", "v(v4_k)",
    ]
    dc = {n: round(_parse_op_val(stdout, n), 3) for n in nodes}
    # Derive quiescent currents from known resistor values
    dc["ia_v1a_ma"] = round((dc["v(bplus)"] - dc["v(v1a_p)"]) / 220.0, 4)
    dc["ia_v1b_ma"] = round((dc["v(bplus)"] - dc["v(v1b_p)"]) / 100.0, 4)
    dc["ia_v2a_ma"] = round((dc["v(bplus)"] - dc["v(v2a_p)"]) / 1.2, 4)
    dc["ia_v2b_ma"] = round(dc["v(v2b_k)"] / 1.0, 4)
    dc["ia_v3_ma"] = round((dc["v(bplus)"] - dc["v(v3_p)"]) / 100.0, 4)
    dc["ia_v4_ma"] = round((dc["v(bplus)"] - dc["v(v4_p)"]) / 1.0, 4)
    dc["ig2_v4_ma"] = round((dc["v(bplus)"] - dc["v(v4_g2)"]) / 47.0, 4)

    rows = _parse_ac_table(stdout)
    ref_1k = _interp_db(rows, 1000.0)
    fr_abs = {f"{int(f)}Hz": round(_interp_db(rows, f), 3) for f in FR_FREQS_HZ}
    fr_rel = {f"{int(f)}Hz": round(_interp_db(rows, f) - ref_1k, 3) for f in FR_FREQS_HZ}

    return {
        "dc": dc,
        "gain_1khz_db": round(ref_1k, 3),
        "fr_abs_db": fr_abs,
        "fr_rel_1khz_db": fr_rel,
        "max_abs_dev_db": round(max(abs(v) for v in fr_rel.values()), 3),
    }


def measure_gr_sweep(
    b_plus_v: float = 275.0,
    invert_r_cell: bool = False,
    short_nfb: bool = False,
) -> Dict[str, object]:
    steps = list(T4B_R_CELL_STEPS_OHM)
    if invert_r_cell:
        # Deliberate mutation: resistance increases with optical drive (reverses GR polarity)
        steps = [(lbl, 10_000_000.0 if i == 0 else 10_000_000.0 * (1.0 + i * 2.0)) for i, (lbl, _) in enumerate(steps)]

    results = []
    ref_gain_db = None
    for lbl, r_cell in steps:
        ctrl = "\n".join([
            "ac lin 3 900 1100",
            "print frequency vm(out)",
        ])
        deck = build_la2a_netlist(
            r_cell_ohm=r_cell,
            b_plus_v=b_plus_v,
            short_nfb=short_nfb,
            control_block=ctrl,
        )
        stdout, _ = run_ngspice_deck(deck)
        rows = _parse_ac_table(stdout)
        g_db = _interp_db(rows, 1000.0)
        if ref_gain_db is None:
            ref_gain_db = g_db
        gr_db = g_db - ref_gain_db
        results.append({
            "label": lbl,
            "r_cell_ohm": r_cell,
            "gain_1khz_db": round(g_db, 3),
            "gr_db": round(gr_db, 3),
        })

    monotonic = all(
        results[i]["gr_db"] >= results[i + 1]["gr_db"] - 1e-4
        for i in range(len(results) - 1)
    )
    return {
        "steps": results,
        "max_gr_db": results[-1]["gr_db"],
        "monotonic_decreasing": monotonic,
    }


def measure_thd_1khz(
    gain_1khz_db: float,
    target_out_dbu: float = 10.0,
    b_plus_v: float = 275.0,
    short_nfb: bool = False,
) -> Dict[str, object]:
    target_vrms = 0.77459666924 * (10.0 ** (target_out_dbu / 20.0))
    target_vpk = target_vrms * math.sqrt(2.0)
    # Note: Vin is behind R_src=600, so gain_1khz_db already includes source divider
    gain_lin = 10.0 ** (gain_1khz_db / 20.0)
    vin_amp_v = target_vpk / gain_lin if gain_lin > 1e-6 else 0.01

    ctrl = "\n".join([
        "tran 10u 20m 10m 10u",
        "fourier 1000 v(out)",
    ])
    deck = build_la2a_netlist(
        r_cell_ohm=10_000_000.0,
        b_plus_v=b_plus_v,
        vin_ac_v=0.0,
        vin_sin_amp_v=vin_amp_v,
        vin_sin_freq_hz=1000.0,
        short_nfb=short_nfb,
        control_block=ctrl,
    )
    stdout, _ = run_ngspice_deck(deck, timeout=60)

    m_thd = re.search(
        r"(?:Total Harmonic Distortion:|THD:)\s*([0-9eE+\-.]+)\s*%",
        stdout,
        re.IGNORECASE,
    )
    if not m_thd:
        raise RuntimeError(f"Could not parse THD from ngspice fourier output:\n{stdout[:2000]}")
    thd_pct = float(m_thd.group(1))

    # Fundamental amplitude (harmonic 1)
    m_h1 = re.search(r"^\s*1\s+[0-9eE+\-.]+\s+([0-9eE+\-.]+)", stdout, re.MULTILINE)
    out_vpk_meas = float(m_h1.group(1)) if m_h1 else 0.0
    out_vrms_meas = out_vpk_meas / math.sqrt(2.0)
    out_dbu_meas = 20.0 * math.log10(out_vrms_meas / 0.77459666924) if out_vrms_meas > 1e-9 else -200.0

    return {
        "target_out_dbu": target_out_dbu,
        "vin_amp_vpk": round(vin_amp_v, 5),
        "out_vpk_1khz": round(out_vpk_meas, 4),
        "out_vrms_1khz": round(out_vrms_meas, 4),
        "out_dbu_1khz": round(out_dbu_meas, 3),
        "thd_pct": round(thd_pct, 5),
    }


def run_all(
    b_plus_v: float = 275.0,
    invert_r_cell: bool = False,
    short_nfb: bool = False,
) -> Dict[str, object]:
    ngspice_ver = get_ngspice_version()
    dc_fr = measure_dc_and_fr(b_plus_v=b_plus_v, short_nfb=short_nfb)
    gr = measure_gr_sweep(b_plus_v=b_plus_v, invert_r_cell=invert_r_cell, short_nfb=short_nfb)
    thd = measure_thd_1khz(
        gain_1khz_db=float(dc_fr["gain_1khz_db"]),
        target_out_dbu=10.0,
        b_plus_v=b_plus_v,
        short_nfb=short_nfb,
    )
    return {
        "ngspice_version": ngspice_ver,
        "b_plus_v": b_plus_v,
        "mutations": {
            "invert_r_cell": invert_r_cell,
            "short_nfb": short_nfb,
        },
        "dc_and_fr": dc_fr,
        "gr_sweep": gr,
        "thd_1khz": thd,
    }


def _print_report(res: Dict[str, object]) -> None:
    print(f"LA-2A Complete Signal-Chain Parity Bench ({res['ngspice_version']})")
    print(f"B+ = {res['b_plus_v']:.1f} V")
    dc = res["dc_and_fr"]["dc"]
    print("\n[1] DC Operating Points:")
    for k, v in dc.items():
        unit = "mA" if k.endswith("_ma") else "V"
        print(f"  {k:12s} = {v:8.3f} {unit}")

    print(f"\n[2] Frequency Response (dark T4B, 1 kHz gain = {res['dc_and_fr']['gain_1khz_db']:+.3f} dB):")
    for freq, rel_db in res["dc_and_fr"]["fr_rel_1khz_db"].items():
        abs_db = res["dc_and_fr"]["fr_abs_db"][freq]
        print(f"  {freq:8s}: abs={abs_db:+7.3f} dB  rel_1k={rel_db:+7.3f} dB")
    print(f"  max |dev| 20Hz-20kHz = {res['dc_and_fr']['max_abs_dev_db']:.3f} dB")

    print("\n[3] T4B Gain Reduction Sweep (1 kHz):")
    for st in res["gr_sweep"]["steps"]:
        print(
            f"  {st['label']:11s}  R_cell={st['r_cell_ohm']:10.1f} ohm  "
            f"gain={st['gain_1khz_db']:+7.3f} dB  GR={st['gr_db']:+7.3f} dB"
        )
    print(f"  monotonic={res['gr_sweep']['monotonic_decreasing']}  max_gr={res['gr_sweep']['max_gr_db']:+.3f} dB")

    thd = res["thd_1khz"]
    print("\n[4] Transient 1 kHz THD (+10 dBu target):")
    print(
        f"  vin={thd['vin_amp_vpk']:.5f} Vpk  out={thd['out_vrms_1khz']:.4f} Vrms "
        f"({thd['out_dbu_1khz']:+.3f} dBu)  THD={thd['thd_pct']:.5f}%"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="W10-T3 LA-2A Complete Signal-Chain ngspice bench")
    ap.add_argument("--json", action="store_true", help="Print JSON output to stdout")
    args = ap.parse_args()
    res = run_all()
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        _print_report(res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
