#!/usr/bin/env python3
"""Live ngspice AC bench for primary-sourced Pultec EQP-1A / EQP-1A3 passive LCR filter.

All component values come directly from:
  - Sowter / Pulse Techniques Pultec EQP-1A PDF (p.9 Passive Filter Section, p.7 DWG. E-72,658-2)
  - Pulse Techniques EQP-1A Manual (Allen-Bradley potentiometer values & tapers)
  - Triad Magnetics HS-29 / HS-56 official datasheets

Runs strictly inside tempfile.TemporaryDirectory() with zero persistent scratch files.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

# Cumulative ladder capacitors (F) from Sowter Pultec EQP-1A PDF p.9
C_LB_MAP = {
    100: 0.33e-6,
    60: 0.33e-6 + 0.22e-6,
    30: 0.33e-6 + 0.22e-6 + 0.82e-6,
    20: 0.33e-6 + 0.22e-6 + 0.82e-6 + 1.5e-6,
}
C_LC_MAP = {
    100: 0.012e-6,
    60: 0.012e-6 + 0.0082e-6,
    30: 0.012e-6 + 0.0082e-6 + 0.027e-6,
    20: 0.012e-6 + 0.0082e-6 + 0.027e-6 + 0.058e-6,
}
# HF Boost resonant LC taps (H, F) from Sowter Pultec EQP-1A PDF p.9
HF_BOOST_MAP = {
    3000: (150e-3, 0.018e-6),
    4000: (82e-3, 0.018e-6),
    5000: (68e-3, 0.015e-6),
    8000: (47e-3, 0.0082e-6),
    10000: (33e-3, 0.0082e-6),
    12000: (33e-3, 0.0056e-6),
    16000: (27e-3, 0.0033e-6),
}
# HF Cut cumulative capacitors (F) from Sowter Pultec EQP-1A PDF p.9
C_HC_MAP = {
    20000: 0.068e-6,
    10000: 0.068e-6 + 0.068e-6,
    5000: 0.068e-6 + 0.068e-6 + 0.22e-6,
}


def run_ac(
    lb=0.0,
    lc=0.0,
    lf_hz=60,
    hb=0.0,
    bw=0.0,
    hf_hz=8000,
    hc=0.0,
    hc_hz=10000,
    r_dcr=15.0,
    mutate="NONE",
):
    c_lb = C_LB_MAP[lf_hz]
    c_lc = C_LC_MAP[lf_hz]
    l_hf, c_hf = HF_BOOST_MAP[hf_hz]
    c_hc = C_HC_MAP[hc_hz]

    r_l_open = 0.0
    if mutate == "MUTATE_OPEN_INDUCTOR":
        r_l_open = 1.0e9
    elif mutate == "MUTATE_SWAP_LF_CAPS":
        # Deliberately swap 60 Hz LF boost cap to a much smaller 0.05 uF cap
        c_lb = 0.05e-6
    elif mutate == "MUTATE_SHORT_BANDWIDTH_POT":
        bw = 0.0

    r_hb_a = max(1e-3, (1.0 - hb) * 10000.0)
    r_hb_b = max(1e-3, hb * 10000.0)
    r_bw = max(1e-3, bw * 2500.0) + r_dcr + r_l_open
    r_lc = max(1e-3, lc * 100000.0)
    r_lb = max(1e-3, lb * 10000.0)
    r_hc_ser = 100000.0 if hc == 0.0 else max(1e-3, (1.0 - hc) * 1000.0)

    netlist = f"""* Pultec EQP-1A S1 LCR Passive Filter Bench (mutate={mutate})
Vin n_src 0 AC 1
Rsrc n_src n_in 50
Rterm n_in 0 620
Rhba n_in n_hbw {r_hb_a:.4f}
Rhbb n_hbw n_1 {r_hb_b:.4f}
Chfb n_hbw n_hfb1 {c_hf:.9e}
Lhfb n_hfb1 n_hfb2 {l_hf:.9e}
Rbw n_hfb2 n_1 {r_bw:.4f}
Rlc n_1 n_2 {r_lc:.4f}
Clc n_1 n_2 {c_lc:.9e}
Rshunt_1k n_2 n_lb_top 1000
Rlb n_lb_top 0 {r_lb:.4f}
Clb n_lb_top 0 {c_lb:.9e}
Rhc_ser n_2 n_hc_w {r_hc_ser:.4f}
Rhc_75 n_hc_w n_hc_c 75
Chc n_hc_c 0 {c_hc:.9e}
Rload n_2 0 100000
.ac dec 60 10 30000
.control
run
let vdb = db(v(n_2))
wrdata out.dat vdb
quit
.endc
.end
"""
    with tempfile.TemporaryDirectory() as td:
        cir_path = os.path.join(td, "eqp1a_lcr.cir")
        with open(cir_path, "w", encoding="utf-8") as f:
            f.write(netlist)
        subprocess.run(
            ["ngspice", "-b", cir_path],
            cwd=td,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        rows = []
        with open(os.path.join(td, "out.dat"), encoding="utf-8") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2:
                    rows.append((float(parts[0]), float(parts[1])))
    return rows


def _at(rows, ftarget):
    return min(rows, key=lambda r: abs(r[0] - ftarget))[1]


def _bw_3db(rows, pk_freq, pk_val):
    half = pk_val - 3.0
    below = [f for f, v in rows if f < pk_freq and v <= half]
    above = [f for f, v in rows if f > pk_freq and v <= half]
    if not below or not above:
        return -1.0
    return above[0] - below[-1]


def evaluate_all(mutate="NONE", r_dcr=15.0):
    flat = run_ac(mutate=mutate, r_dcr=r_dcr)
    flat_1k = _at(flat, 1000.0)
    band = [v for f, v in flat if 20.0 <= f <= 20000.0]
    flat_ripple = max(band) - min(band)

    lb60 = run_ac(lb=1.0, lf_hz=60, mutate=mutate, r_dcr=r_dcr)
    lb100 = run_ac(lb=1.0, lf_hz=100, mutate=mutate, r_dcr=r_dcr)
    lc60 = run_ac(lc=1.0, lf_hz=60, mutate=mutate, r_dcr=r_dcr)
    lc100 = run_ac(lc=1.0, lf_hz=100, mutate=mutate, r_dcr=r_dcr)

    trick60 = run_ac(lb=1.0, lc=1.0, lf_hz=60, mutate=mutate, r_dcr=r_dcr)
    t1k = _at(trick60, 1000.0)
    t_dip = min((r for r in trick60 if 60.0 <= r[0] <= 1200.0), key=lambda r: r[1])
    t_pk = max((r for r in trick60 if 10.0 <= r[0] <= 120.0), key=lambda r: r[1])

    hf_metrics = {}
    for tap in (3000, 8000, 16000):
        label = f"{tap // 1000}k"
        s_rows = run_ac(hb=1.0, bw=0.0, hf_hz=tap, mutate=mutate, r_dcr=r_dcr)
        b_rows = run_ac(hb=1.0, bw=1.0, hf_hz=tap, mutate=mutate, r_dcr=r_dcr)
        s_ref = _at(s_rows, 500.0)
        b_ref = _at(b_rows, 500.0)
        s_pk = max(s_rows, key=lambda r: r[1])
        b_pk = max(b_rows, key=lambda r: r[1])
        hf_metrics[f"hf_{label}_sharp_hz"] = round(s_pk[0], 1)
        hf_metrics[f"hf_{label}_sharp_db"] = round(s_pk[1] - s_ref, 3)
        hf_metrics[f"hf_{label}_sharp_bw3db_hz"] = round(_bw_3db(s_rows, s_pk[0], s_pk[1]), 1)
        hf_metrics[f"hf_{label}_broad_db"] = round(b_pk[1] - b_ref, 3)

    hc5 = run_ac(hc=1.0, hc_hz=5000, mutate=mutate, r_dcr=r_dcr)
    hc10 = run_ac(hc=1.0, hc_hz=10000, mutate=mutate, r_dcr=r_dcr)
    hc20 = run_ac(hc=1.0, hc_hz=20000, mutate=mutate, r_dcr=r_dcr)

    metrics = {
        "flat_il_1khz_db": round(flat_1k, 3),
        "flat_ripple_20_20k_db": round(flat_ripple, 4),
        "lf_boost_60hz_db": round(_at(lb60, 60.0) - _at(lb60, 1000.0), 3),
        "lf_boost_100hz_db": round(_at(lb100, 100.0) - _at(lb100, 1000.0), 3),
        "lf_cut_60hz_db": round(_at(lc60, 60.0) - _at(lc60, 1000.0), 3),
        "lf_cut_100hz_db": round(_at(lc100, 100.0) - _at(lc100, 1000.0), 3),
        "pultec_trick_60hz_pk_hz": round(t_pk[0], 1),
        "pultec_trick_60hz_pk_db": round(t_pk[1] - t1k, 3),
        "pultec_trick_60hz_dip_hz": round(t_dip[0], 1),
        "pultec_trick_60hz_dip_db": round(t_dip[1] - t1k, 3),
        "pultec_trick_60hz_bump_db": round(t_pk[1] - t_dip[1], 3),
        "hf_cut_5k_at_5k_db": round(_at(hc5, 5000.0) - _at(hc5, 1000.0), 3),
        "hf_cut_10k_at_10k_db": round(_at(hc10, 10000.0) - _at(hc10, 1000.0), 3),
        "hf_cut_20k_at_20k_db": round(_at(hc20, 20000.0) - _at(hc20, 1000.0), 3),
    }
    metrics.update(hf_metrics)
    return {"mutate": mutate, "r_dcr_ohm": r_dcr, "metrics": metrics}


def main():
    ap = argparse.ArgumentParser(description="Live ngspice AC bench for Pultec EQP-1A S1 LCR.")
    ap.add_argument("--json", action="store_true", help="Emit JSON metrics to stdout")
    ap.add_argument(
        "--mutate",
        default="NONE",
        choices=["NONE", "MUTATE_OPEN_INDUCTOR", "MUTATE_SWAP_LF_CAPS", "MUTATE_SHORT_BANDWIDTH_POT"],
    )
    ap.add_argument("--r-dcr", type=float, default=15.0, help="Inductor ESR/DCR bound (ohm)")
    args = ap.parse_args()

    res = evaluate_all(mutate=args.mutate, r_dcr=args.r_dcr)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Pultec EQP-1A S1 LCR ngspice bench (mutate={args.mutate}, r_dcr={args.r_dcr} ohm)")
        for k, v in res["metrics"].items():
            print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
