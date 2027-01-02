#!/usr/bin/env python3
"""Deterministic runner: ASan/UBSan C++17 ChanDcBiasCore vs ngspice DC-bias parity."""

import csv
import io
import json
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH_CPP = os.path.join(HERE, "chan_dc_bias_bench.cpp")
NGSPICE_BIN = "/usr/bin/ngspice"

BS = 1.2
A_EFF = 12.0
FREQ = 100.0
H_AC = 24.0
H_DC = 12.0
N_CYC = 256


def _dft_harmonics(vals):
    n = len(vals)
    def bin_mag(k):
        re = sum(vals[i] * math.cos(2.0 * math.pi * k * i / n) for i in range(n))
        im = -sum(vals[i] * math.sin(2.0 * math.pi * k * i / n) for i in range(n))
        return (2.0 / n) * math.hypot(re, im)
    return {
        "h1": bin_mag(1),
        "h2": bin_mag(2),
        "h3": bin_mag(3),
    }


def _run_ngspice_case(td, label, h_dc):
    t_stop = 1.0 / FREQ
    t_step = t_stop / N_CYC
    out_txt = os.path.join(td, f"{label}.txt")
    cir_path = os.path.join(td, f"{label}.cir")
    netlist = f"""* W12-T2 Chan DC-Bias Reference Core ({label})
V_ac nH 0 SIN({h_dc:.12g} {H_AC:.12g} {FREQ:.12g})
R_in nH 0 1e6
B_core nB 0 V = {BS:.12g} * V(nH) / (abs(V(nH)) + {A_EFF:.12g})
R_out nB 0 1e6
.options reltol=1e-7 abstol=1e-9 vntol=1e-9
.control
set wr_vecnames
set wr_singlescale
tran {t_step:.12e} {t_stop:.12e} 0 {t_step/8:.12e}
wrdata {out_txt} V(nH) V(nB)
quit
.endc
.end
"""
    with open(cir_path, "w", encoding="utf-8") as fh:
        fh.write(netlist)

    proc = subprocess.run(
        [NGSPICE_BIN, "-b", cir_path],
        capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ngspice failed ({label}) rc={proc.returncode}\n{proc.stderr}")

    t_vals, h_vals, b_vals = [], [], []
    with open(out_txt, "r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s or s.startswith("time"):
                continue
            parts = s.split()
            if len(parts) < 3:
                continue
            t_vals.append(float(parts[0]))
            h_vals.append(float(parts[1]))
            b_vals.append(float(parts[2]))
    return t_vals, h_vals, b_vals, proc.returncode


def _interp_linear(ts, ys, t_query):
    if t_query <= ts[0]:
        return ys[0]
    if t_query >= ts[-1]:
        return ys[-1]
    lo, hi = 0, len(ts) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ts[mid] <= t_query:
            lo = mid
        else:
            hi = mid
    span = ts[hi] - ts[lo]
    if span == 0.0:
        return ys[lo]
    alpha = (t_query - ts[lo]) / span
    return ys[lo] + alpha * (ys[hi] - ys[lo])


def _run_cpp_csv(exe, h_dc):
    proc = subprocess.run(
        [exe, "--mode=csv", f"--hdc={h_dc}", f"--hac={H_AC}", "--hc=0", f"--n={N_CYC}"],
        capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"C++ csv failed rc={proc.returncode}\n{proc.stderr}")
    ts, hs, bs = [], [], []
    reader = csv.DictReader(io.StringIO(proc.stdout))
    for row in reader:
        ts.append(float(row["t"]))
        hs.append(float(row["H_eff"]))
        bs.append(float(row["B"]))
    return ts, hs, bs


def main():
    as_json = "--json" in sys.argv[1:]
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "chan_dc_bias_bench")
        comp = subprocess.run(
            [
                "g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                "-I", HERE, BENCH_CPP, "-o", exe,
            ],
            capture_output=True, text=True, check=False,
        )
        if comp.returncode != 0:
            raise SystemExit(f"Compile failed rc={comp.returncode}\n{comp.stderr}")

        ver = subprocess.run([exe, "--mode=verify"], capture_output=True, text=True, check=False)
        if ver.returncode != 0:
            raise SystemExit(f"Verify failed rc={ver.returncode}\n{ver.stdout}\n{ver.stderr}")
        vdata = json.loads(ver.stdout.strip())

        cpp_sym_t, _, cpp_sym_b = _run_cpp_csv(exe, 0.0)
        cpp_asym_t, _, cpp_asym_b = _run_cpp_csv(exe, H_DC)

        ng_sym_t, _, ng_sym_b, rc_sym = _run_ngspice_case(td, "sym", 0.0)
        ng_asym_t, _, ng_asym_b, rc_asym = _run_ngspice_case(td, "asym", H_DC)

    # Sample ngspice on the exact C++ uniform grid (N_CYC points, drop endpoint duplicate)
    ng_sym_grid = [_interp_linear(ng_sym_t, ng_sym_b, t) for t in cpp_sym_t[:-1]]
    ng_asym_grid = [_interp_linear(ng_asym_t, ng_asym_b, t) for t in cpp_asym_t[:-1]]
    cpp_sym_grid = cpp_sym_b[:-1]
    cpp_asym_grid = cpp_asym_b[:-1]

    sym_errs = [abs(a - b) for a, b in zip(cpp_sym_grid, ng_sym_grid)]
    asym_errs = [abs(a - b) for a, b in zip(cpp_asym_grid, ng_asym_grid)]
    sym_max_err = max(sym_errs)
    asym_max_err = max(asym_errs)

    ng_sym_h = _dft_harmonics(ng_sym_grid)
    ng_asym_h = _dft_harmonics(ng_asym_grid)
    cpp_sym_h = _dft_harmonics(cpp_sym_grid)
    cpp_asym_h = _dft_harmonics(cpp_asym_grid)

    ng_sym_h2r = ng_sym_h["h2"] / ng_sym_h["h1"]
    ng_asym_h2r = ng_asym_h["h2"] / ng_asym_h["h1"]
    cpp_sym_h2r = cpp_sym_h["h2"] / cpp_sym_h["h1"]
    cpp_asym_h2r = cpp_asym_h["h2"] / cpp_asym_h["h1"]

    report = {
        "cpp_rc": ver.returncode,
        "ngspice_rc": 0 if (rc_sym == 0 and rc_asym == 0) else 1,
        "rollback_exact": vdata["rollback_exact"],
        "rollback_max_abs_diff": vdata["rollback_max_abs_diff"],
        "rollback_state_diff": vdata["rollback_state_diff"],
        "hyst_loop_energy": vdata["hyst_loop_energy"],
        "extreme_finite_ok": vdata["extreme_finite_ok"],
        "extreme_max_abs_B": vdata["extreme_max_abs_B"],
        "sym_max_abs_B_err": sym_max_err,
        "asym_max_abs_B_err": asym_max_err,
        "cpp_sym_h2_over_h1": cpp_sym_h2r,
        "ngspice_sym_h2_over_h1": ng_sym_h2r,
        "cpp_asym_h2_over_h1": cpp_asym_h2r,
        "ngspice_asym_h2_over_h1": ng_asym_h2r,
        "asym_h2_ratio_delta": abs(cpp_asym_h2r - ng_asym_h2r),
    }

    if as_json:
        print(json.dumps(report))
    else:
        print("W12-T2 ChanDcBiasCore vs ngspice Parity Report")
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
