#!/usr/bin/env python3
"""Live ngspice-39 vs Python parity bench for MP573DK T2_SAT & VBBE supply sag.

Models the MP573DK Class-A output stage driving Carnhill VTB1148/VTB1847 (1:1.7)
with the kit's exact `CORE` sinh saturation law (dk_engine.py) plus dynamic
rail sag on the 24 V supply node (`vbbe`).
"""
import argparse
import json
import math
import os
import subprocess
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_PATH = os.path.join(HERE, "mp573_t2_sat_vbbe.lib")

# Repo-grounded MP573DK defaults (gearmodkit/evidence/table_engine_20261217/mp573_map.tsv)
DEFAULT_PARAMS = {
    "vp": 24.0,
    "i_dc": 0.06383,
    "lm": 1.32,
    "ls": 0.0288539,
    "r_dcrp": 16.0,
    "r_dcrs": 42.0,
    "n_ratio": 1.7,
    "r_load": 24000.0,
    "r_sup": 15.0,
    "c_bulk": 220e-6,
    "nl_en": 1.0,
    "asym_sign": 1.0,
}

# Reference 2N6488 reverse B-E breakdown parameter in repo (test_bjt_be_breakdown.py)
VBBE_BJT_REF = {"device": "2N6488", "VBBE_V": 6.0, "NBBE": 1.5, "IBBE_A": 1e-5}

LEVELS_DBU = [4, 10, 16, 20, 24]
V_REF_DBU = math.sqrt(0.6)  # 0.7745966692414834 Vrms


def dbu_to_pri_peak(level_dbu: float, n_ratio: float) -> float:
    v_out_rms = V_REF_DBU * (10.0 ** (level_dbu / 20.0))
    return (v_out_rms / n_ratio) * math.sqrt(2.0)


def _core_i_and_g(lam: float, lm: float, ls: float, l0: float, nl_en: float) -> tuple[float, float]:
    if nl_en == 0.0:
        return 0.0, 0.0
    a = (lam + l0) / ls
    a0 = max(-50.0, min(50.0, l0 / ls))
    ac = max(-50.0, min(50.0, a))
    c0 = math.cosh(a0)
    s0 = math.sinh(a0)
    sh = math.sinh(ac) + (a - ac) * math.cosh(ac)
    ch = math.cosh(ac)
    i_ex = nl_en * ((ls / lm) * (sh - s0) - c0 * lam / lm)
    g_ex = nl_en * ((ch - c0) / lm)
    return i_ex, g_ex


def simulate_python(
    freq_hz: float,
    v_pk: float,
    n_periods: int,
    steps_per_period: int,
    params: dict,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Trapezoidal discrete-time parity solver matching mp573_t2_sat_vbbe.lib."""
    vp = params["vp"]
    i_dc = params["i_dc"]
    lm = params["lm"]
    ls = params["ls"]
    r_dcrp = params["r_dcrp"]
    r_dcrs = params["r_dcrs"]
    n_ratio = params["n_ratio"]
    r_load = params["r_load"]
    r_sup = params["r_sup"]
    c_bulk = params["c_bulk"]
    nl_en = params["nl_en"]
    asym_sign = params["asym_sign"]
    l0 = asym_sign * lm * i_dc

    g_pri = 1.0 / r_dcrp
    g_load_ref = (n_ratio * n_ratio) / (r_dcrs + r_load)
    v_out_scale = n_ratio * (r_load / (r_dcrs + r_load))
    period = 1.0 / freq_hz
    dt = period / steps_per_period
    n_total = n_periods * steps_per_period

    t_arr = np.arange(n_total, dtype=float) * dt
    v_sig_arr = v_pk * np.sin(2.0 * math.pi * freq_hz * t_arr)
    v_out_arr = np.empty(n_total, dtype=float)
    v_vbbe_arr = np.empty(n_total, dtype=float)

    lam_prev = 0.0
    vp_prev = 0.0
    ipri_prev = 0.0
    vbbe_prev = vp - i_dc * r_sup

    c_dt = c_bulk / dt
    r_sup_eff = r_sup + 1e-9
    g_sup = 1.0 / r_sup_eff

    for idx in range(n_total):
        vs = v_sig_arr[idx]
        v_p = vp_prev
        lam_base = lam_prev + 0.5 * dt * vp_prev
        for _ in range(30):
            lam = lam_base + 0.5 * dt * v_p
            i_ex, g_ex = _core_i_and_g(lam, lm, ls, l0, nl_en)
            i_pri = (lam / lm) + i_ex + g_load_ref * v_p
            f_val = (v_p - vs) * g_pri + i_pri
            if abs(f_val) < 1e-13:
                break
            df = g_pri + (0.5 * dt) * ((1.0 / lm) + g_ex) + g_load_ref
            step = f_val / df
            v_p -= step
            if abs(step) < 1e-13:
                break
        lam = lam_base + 0.5 * dt * v_p
        i_ex, _ = _core_i_and_g(lam, lm, ls, l0, nl_en)
        i_pri = (lam / lm) + i_ex + g_load_ref * v_p

        if r_sup <= 0.0:
            v_vbbe = vp
        else:
            # C/dt*(v - v_prev) + 0.5*g_sup*(v + v_prev - 2*vp) + i_dc + 0.5*(i_pri + ipri_prev) = 0
            rhs = c_dt * vbbe_prev - 0.5 * g_sup * (vbbe_prev - 2.0 * vp) - i_dc - 0.5 * (i_pri + ipri_prev)
            v_vbbe = rhs / (c_dt + 0.5 * g_sup)

        v_out_arr[idx] = v_out_scale * v_p
        v_vbbe_arr[idx] = v_vbbe
        lam_prev = lam
        vp_prev = v_p
        ipri_prev = i_pri
        vbbe_prev = v_vbbe

    return t_arr, v_out_arr, v_vbbe_arr


def simulate_ngspice(
    freq_hz: float,
    v_pk: float,
    n_periods: int,
    steps_per_period: int,
    params: dict,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Run live ngspice-39 transient simulation and return uniformly sampled tail."""
    period = 1.0 / freq_hz
    tstop = n_periods * period
    tstep = period / steps_per_period
    tmax = tstep * 0.5
    p_str = (
        f"VP={params['vp']} I_DC={params['i_dc']} LM={params['lm']} LS={params['ls']} "
        f"R_DCRP={params['r_dcrp']} R_DCRS={params['r_dcrs']} N_RATIO={params['n_ratio']} "
        f"R_LOAD={params['r_load']} R_SUP={params['r_sup']} C_BULK={params['c_bulk']} "
        f"NL_EN={params['nl_en']} ASYM_SIGN={params['asym_sign']}"
    )
    with tempfile.TemporaryDirectory(prefix="gmk_w13_") as td:
        out_txt = os.path.join(td, "tran.txt")
        cir_path = os.path.join(td, "run.cir")
        deck = f"""* W13-T1 MP573DK T2_SAT + VBBE supply sag transient
.include "{LIB_PATH}"
V_SIG drv vbbe SIN(0 {v_pk:.12g} {freq_hz:.12g})
X1 drv out vbbe MP573_T2_SAT_VBBE {p_str}
.options reltol=1e-6 abstol=1e-10 vntol=1e-8 method=trap
.control
set wr_singlescale
set numdgt=12
tran {tstep:.12e} {tstop:.12e} 0 {tmax:.12e}
linearize v(out) v(vbbe)
wrdata tran.txt v(out) v(vbbe)
quit 0
.endc
.end
"""
        with open(cir_path, "w", encoding="utf-8") as fh:
            fh.write(deck)
        proc = subprocess.run(
            ["ngspice", "-b", cir_path],
            capture_output=True,
            text=True,
            cwd=td,
            timeout=120,
        )
        if proc.returncode != 0 or not os.path.exists(out_txt):
            raise RuntimeError(f"ngspice-39 failed (rc={proc.returncode}): {(proc.stdout + proc.stderr)[-800:]}")
        data = np.loadtxt(out_txt)

    t_raw = data[:, 0]
    v_out_raw = data[:, 1]
    v_vbbe_raw = data[:, 2]
    t_uni = np.arange(n_periods * steps_per_period, dtype=float) * tstep
    v_out_uni = np.interp(t_uni, t_raw, v_out_raw)
    v_vbbe_uni = np.interp(t_uni, t_raw, v_vbbe_raw)
    return t_uni, v_out_uni, v_vbbe_uni


def analyze_waveforms(
    v_out: np.ndarray,
    v_vbbe: np.ndarray,
    steps_per_period: int,
    eval_periods: int,
    vbbe_idle_v: float,
) -> dict:
    n_eval = eval_periods * steps_per_period
    y = v_out[-n_eval:]
    vb = v_vbbe[-n_eval:]
    spec = np.fft.rfft(y) / (0.5 * n_eval)
    b1 = eval_periods
    c1 = spec[b1]
    h1 = float(abs(c1))
    harm = {}
    h_sq_sum = 0.0
    for k in range(2, 10):
        ck = spec[k * b1]
        ak = float(abs(ck))
        harm[k] = ak
        h_sq_sum += ak * ak
    thd_pct = 100.0 * math.sqrt(h_sq_sum) / max(h1, 1e-18)
    h2_dbc = 20.0 * math.log10(max(harm[2], 1e-18) / max(h1, 1e-18))
    h3_dbc = 20.0 * math.log10(max(harm[3], 1e-18) / max(h1, 1e-18))
    # Phase of H2 normalized to fundamental phase (removes arbitrary t0 shift)
    phi1 = math.atan2(c1.imag, c1.real)
    phi2 = math.atan2(spec[2 * b1].imag, spec[2 * b1].real)
    h2_phase_deg = math.degrees(phi2 - 2.0 * phi1)
    h2_phase_deg = ((h2_phase_deg + 180.0) % 360.0) - 180.0

    vbbe_mean = float(np.mean(vb))
    vbbe_min = float(np.min(vb))
    vbbe_vpp_mv = float((np.max(vb) - np.min(vb)) * 1000.0)
    vbbe_sag_mv = float((vbbe_idle_v - vbbe_mean) * 1000.0)
    vbbe_peak_sag_mv = float((vbbe_idle_v - vbbe_min) * 1000.0)
    return {
        "h1_peak_v": h1,
        "h2_dbc": h2_dbc,
        "h3_dbc": h3_dbc,
        "h2_phase_deg": h2_phase_deg,
        "thd_pct": thd_pct,
        "vbbe_mean_v": vbbe_mean,
        "vbbe_sag_mv": vbbe_sag_mv,
        "vbbe_peak_sag_mv": vbbe_peak_sag_mv,
        "vbbe_vpp_mv": vbbe_vpp_mv,
    }


def _run_point(freq_hz: float, level_dbu: int, params: dict) -> dict:
    v_pk = dbu_to_pri_peak(level_dbu, params["n_ratio"])
    # Enough cycles for steady-state flux and bulk-cap settling
    if freq_hz >= 500.0:
        n_periods, steps_per_period, eval_periods = 16, 256, 4
    else:
        n_periods, steps_per_period, eval_periods = 12, 256, 4
    vbbe_idle = params["vp"] - params["i_dc"] * params["r_sup"]

    _, sp_out, sp_vb = simulate_ngspice(freq_hz, v_pk, n_periods, steps_per_period, params)
    _, py_out, py_vb = simulate_python(freq_hz, v_pk, n_periods, steps_per_period, params)

    sp = analyze_waveforms(sp_out, sp_vb, steps_per_period, eval_periods, vbbe_idle)
    py = analyze_waveforms(py_out, py_vb, steps_per_period, eval_periods, vbbe_idle)

    return {
        "freq_hz": freq_hz,
        "level_dbu": level_dbu,
        "v_pri_pk": v_pk,
        "spice_h1_peak_v": sp["h1_peak_v"],
        "py_h1_peak_v": py["h1_peak_v"],
        "spice_h2_dbc": sp["h2_dbc"],
        "py_h2_dbc": py["h2_dbc"],
        "h2_err_db": py["h2_dbc"] - sp["h2_dbc"],
        "spice_h2_phase_deg": sp["h2_phase_deg"],
        "py_h2_phase_deg": py["h2_phase_deg"],
        "spice_h3_dbc": sp["h3_dbc"],
        "py_h3_dbc": py["h3_dbc"],
        "h3_err_db": py["h3_dbc"] - sp["h3_dbc"],
        "spice_thd_pct": sp["thd_pct"],
        "py_thd_pct": py["thd_pct"],
        "thd_err_pct": py["thd_pct"] - sp["thd_pct"],
        "spice_vbbe_sag_mv": sp["vbbe_sag_mv"],
        "py_vbbe_sag_mv": py["vbbe_sag_mv"],
        "vbbe_sag_err_mv": py["vbbe_sag_mv"] - sp["vbbe_sag_mv"],
        "spice_vbbe_vpp_mv": sp["vbbe_vpp_mv"],
        "py_vbbe_vpp_mv": py["vbbe_vpp_mv"],
    }


def run_sweep(**overrides) -> dict:
    params = dict(DEFAULT_PARAMS)
    params.update(overrides)
    rows_1khz = [_run_point(1000.0, lvl, params) for lvl in LEVELS_DBU]
    row_60hz = _run_point(60.0, 20, params)
    return {
        "params": params,
        "vbbe_bjt_ref": VBBE_BJT_REF,
        "rows_1khz": rows_1khz,
        "row_60hz_20dbu": row_60hz,
    }


def _print_table(data: dict) -> None:
    print("Freq(Hz) | Level | SP THD(%) | Py THD(%) | err(%) | SP H2(dBc) | SP H3(dBc) | SP sag(mV) | SP vpp(mV)")
    for r in data["rows_1khz"] + [data["row_60hz_20dbu"]]:
        print(
            f"{r['freq_hz']:8.1f} | +{r['level_dbu']:2d}   | "
            f"{r['spice_thd_pct']:9.4f} | {r['py_thd_pct']:9.4f} | {r['thd_err_pct']:+6.4f} | "
            f"{r['spice_h2_dbc']:10.2f} | {r['spice_h3_dbc']:10.2f} | "
            f"{r['spice_vbbe_sag_mv']:10.3f} | {r['spice_vbbe_vpp_mv']:10.3f}"
        )


def main() -> int:
    ap = argparse.ArgumentParser(description="MP573DK T2_SAT + VBBE supply-sag parity bench")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    ap.add_argument("--nl-en", type=float, default=1.0, help="T2_SAT nonlinearity scale (0 disables)")
    ap.add_argument("--r-sup", type=float, default=DEFAULT_PARAMS["r_sup"], help="VBBE supply impedance ohm")
    ap.add_argument("--asym-sign", type=float, default=1.0, help="DC flux asymmetry sign (+1/-1)")
    args = ap.parse_args()
    res = run_sweep(nl_en=args.nl_en, r_sup=args.r_sup, asym_sign=args.asym_sign)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        _print_table(res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
