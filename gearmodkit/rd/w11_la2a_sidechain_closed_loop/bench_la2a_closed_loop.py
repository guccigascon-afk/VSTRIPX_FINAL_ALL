"""Live ngspice-39 closed-loop LA-2A sidechain + T4B attenuator bench (W11-T1).

PROVENANCE: MODEL_BEHAVIORAL_OPTO (UA LA-2A manual specs, NO VTL5C3 substitution).
All simulations run live via `ngspice -b` inside tempfile.TemporaryDirectory().
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import tempfile
from typing import Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_PATH = os.path.join(HERE, "la2a_closed_loop.lib")
V_REF_DBU = 0.7745966692414834  # sqrt(0.6) Vrms = 0 dBu into 600 ohm


def dbu_to_vrms(dbu: float) -> float:
    return V_REF_DBU * (10.0 ** (dbu / 20.0))


def _run_ngspice(netlist: str) -> str:
    with tempfile.TemporaryDirectory() as td:
        cir_path = os.path.join(td, "bench.cir")
        with open(cir_path, "w", encoding="utf-8") as fh:
            fh.write(netlist)
        proc = subprocess.run(
            ["ngspice", "-b", cir_path],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"ngspice exited with rc={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        return proc.stdout


def run_static_transfer_curve(
    mode_limit: int = 0,
    levels_dbu: Optional[List[float]] = None,
    fb_gain: float = 1.0,
    cell_pol: float = 1.0,
) -> Dict[str, object]:
    """Run live ngspice .op sweep across input envelope levels (-30 to +20 dBu)."""
    if levels_dbu is None:
        levels_dbu = [float(x) for x in range(-30, 21, 5)]

    rows: List[Dict[str, float]] = []
    for dbu in levels_dbu:
        vin = dbu_to_vrms(dbu)
        netlist = f"""* LA-2A closed-loop static transfer point ({dbu:+.1f} dBu, mode_limit={mode_limit})
.include "{LIB_PATH}"
V_IN in 0 DC {vin:.8f}
X_DUT in out sc_det v_fast v_slow LA2A_CLOSED_LOOP
+  mode_limit={mode_limit} fb_gain={fb_gain:.4f} cell_pol={cell_pol:.4f}
.control
set noaskquit
op
print v(in) v(out) v(sc_det) v(v_fast) v(v_slow)
quit 0
.endc
.end
"""
        out = _run_ngspice(netlist)
        vals: Dict[str, float] = {}
        for line in out.splitlines():
            m = re.match(r"^\s*(v\([a-z_]+\))\s*=\s*([+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)", line, re.IGNORECASE)
            if m:
                vals[m.group(1).lower()] = float(m.group(2))
        if "v(out)" not in vals:
            raise RuntimeError(f"Failed to parse .op output for {dbu} dBu:\n{out}")
        v_in = vals["v(in)"]
        v_out = vals["v(out)"]
        gr_db = 20.0 * math.log10(max(v_out, 1e-12) / max(v_in, 1e-12))
        rows.append(
            {
                "in_dbu": dbu,
                "v_in": v_in,
                "v_out": v_out,
                "out_dbu": 20.0 * math.log10(max(v_out, 1e-12) / V_REF_DBU),
                "gr_db": gr_db,
                "sc_det": vals.get("v(sc_det)", 0.0),
                "v_fast": vals.get("v(v_fast)", 0.0),
                "v_slow": vals.get("v(v_slow)", 0.0),
            }
        )

    # Estimate slope / ratio between +5 dBu and +20 dBu
    by_dbu = {r["in_dbu"]: r for r in rows}
    delta_in = 15.0  # +20 minus +5
    delta_out = by_dbu[20.0]["out_dbu"] - by_dbu[5.0]["out_dbu"]
    eff_ratio = delta_in / delta_out if delta_out > 1e-6 else float("inf")

    return {
        "mode": "LIMIT" if mode_limit else "COMPRESS",
        "rows": rows,
        "gr_at_m30_db": by_dbu[-30.0]["gr_db"],
        "gr_at_0_db": by_dbu[0.0]["gr_db"],
        "gr_at_p10_db": by_dbu[10.0]["gr_db"],
        "gr_at_p20_db": by_dbu[20.0]["gr_db"],
        "eff_ratio_p5_to_p20": eff_ratio,
    }


def _interp_crossing_ms(times: List[float], vals: List[float], target: float, falling: bool) -> Optional[float]:
    for i in range(1, len(times)):
        y0, y1 = vals[i - 1], vals[i]
        if (not falling and y0 <= target <= y1) or (falling and y0 >= target >= y1):
            if abs(y1 - y0) < 1e-12:
                return times[i] * 1000.0
            frac = (target - y0) / (y1 - y0)
            return (times[i - 1] + frac * (times[i] - times[i - 1])) * 1000.0
    return None


def run_step_burst_transient(
    mode_limit: int = 0,
    w_fast: float = 0.68,
    w_slow: float = 0.32,
    fb_gain: float = 1.0,
    cell_pol: float = 1.0,
    burst_dbu: float = 12.0,
    idle_dbu: float = -30.0,
    t_attack_start: float = 0.050,
    t_release_start: float = 1.050,
    t_end: float = 4.500,
) -> Dict[str, object]:
    """Run live ngspice .tran step-burst to measure attack t90 and dual-stage release t50/t90."""
    v_idle = dbu_to_vrms(idle_dbu)
    v_burst = dbu_to_vrms(burst_dbu)
    # Use PWL with fast 0.1 ms edges so envelope step is crisp yet SPICE-friendly
    with tempfile.TemporaryDirectory() as td:
        cir_path = os.path.join(td, "tran.cir")
        dat_path = os.path.join(td, "tran.dat")
        netlist = f"""* LA-2A closed-loop step-burst transient bench (mode_limit={mode_limit})
.include "{LIB_PATH}"
V_IN in 0 PWL(0 {v_idle:.8f} {t_attack_start:.6f} {v_idle:.8f} {t_attack_start + 0.0001:.6f} {v_burst:.8f} {t_release_start:.6f} {v_burst:.8f} {t_release_start + 0.0001:.6f} {v_idle:.8f} {t_end:.6f} {v_idle:.8f})
X_DUT in out sc_det v_fast v_slow LA2A_CLOSED_LOOP
+  mode_limit={mode_limit} w_fast={w_fast:.4f} w_slow={w_slow:.4f}
+  fb_gain={fb_gain:.4f} cell_pol={cell_pol:.4f}
.control
set noaskquit
tran 0.001 {t_end:.4f} 0 0.001
wrdata {dat_path} v(in) v(out) v(v_fast) v(v_slow)
quit 0
.endc
.end
"""
        with open(cir_path, "w", encoding="utf-8") as fh:
            fh.write(netlist)
        proc = subprocess.run(
            ["ngspice", "-b", cir_path],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"ngspice exited with rc={proc.returncode}\nSTDERR:\n{proc.stderr}")
        times: List[float] = []
        v_in: List[float] = []
        v_out: List[float] = []
        v_fast: List[float] = []
        v_slow: List[float] = []
        with open(dat_path, "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 8:
                    # wrdata outputs: t v1 t v2 t v3 t v4
                    times.append(float(parts[0]))
                    v_in.append(float(parts[1]))
                    v_out.append(float(parts[3]))
                    v_fast.append(float(parts[5]))
                    v_slow.append(float(parts[7]))

    if not times:
        raise RuntimeError("Failed to parse .tran wrdata output (0 samples)")

    s_eff = [w_fast * vf + w_slow * vs for vf, vs in zip(v_fast, v_slow)]
    gr_db = [
        20.0 * math.log10(max(vo, 1e-12) / max(vi, 1e-12))
        for vi, vo in zip(v_in, v_out)
    ]

    # Segment indices
    atk_idx = [i for i, t in enumerate(times) if t_attack_start <= t <= t_release_start]
    rel_idx = [i for i, t in enumerate(times) if t >= t_release_start]

    # Attack t90: 90% of peak GR magnitude reached during the burst
    gr_atk_t = [times[i] - t_attack_start for i in atk_idx]
    gr_atk_mag = [-gr_db[i] for i in atk_idx]
    gr_idle_mag = -gr_db[0]
    gr_peak_mag = max(gr_atk_mag)
    atk_target = gr_idle_mag + 0.90 * (gr_peak_mag - gr_idle_mag)
    attack_t90_ms = _interp_crossing_ms(gr_atk_t, gr_atk_mag, atk_target, falling=False)

    # Release t50 and t90: measure recovery of GR magnitude from value at t_release_start back to gr_idle_mag
    rel_t = [times[i] - t_release_start for i in rel_idx]
    rel_mag = [-gr_db[i] for i in rel_idx]
    rel_start_mag = rel_mag[0]
    target_50 = gr_idle_mag + 0.50 * (rel_start_mag - gr_idle_mag)
    target_90 = gr_idle_mag + 0.10 * (rel_start_mag - gr_idle_mag)
    release_t50_ms = _interp_crossing_ms(rel_t, rel_mag, target_50, falling=True)
    release_t90_ms = _interp_crossing_ms(rel_t, rel_mag, target_90, falling=True)

    # Optical state at release start & +100ms / +500ms / +1500ms
    def _at_rel_ms(ms: float, arr: List[float]) -> float:
        target_t = t_release_start + ms / 1000.0
        idx = min(range(len(times)), key=lambda i: abs(times[i] - target_t))
        return arr[idx]

    ratio = (
        (release_t90_ms / release_t50_ms)
        if (release_t50_ms is not None and release_t90_ms is not None and release_t50_ms > 0)
        else None
    )

    return {
        "mode": "LIMIT" if mode_limit else "COMPRESS",
        "gr_idle_db": -gr_idle_mag,
        "gr_peak_db": -gr_peak_mag,
        "attack_t90_ms": attack_t90_ms,
        "release_t50_ms": release_t50_ms,
        "release_t90_ms": release_t90_ms,
        "release_t90_over_t50": ratio,
        "v_fast_at_rel": _at_rel_ms(0.0, v_fast),
        "v_slow_at_rel": _at_rel_ms(0.0, v_slow),
        "gr_rel_100ms_db": _at_rel_ms(100.0, gr_db),
        "gr_rel_500ms_db": _at_rel_ms(500.0, gr_db),
        "gr_rel_1500ms_db": _at_rel_ms(1500.0, gr_db),
        "s_eff_rel_start": _at_rel_ms(0.0, s_eff),
        "s_eff_rel_100ms": _at_rel_ms(100.0, s_eff),
        "s_eff_rel_500ms": _at_rel_ms(500.0, s_eff),
    }


def run_all() -> Dict[str, object]:
    comp_static = run_static_transfer_curve(mode_limit=0)
    lim_static = run_static_transfer_curve(mode_limit=1)
    comp_tran = run_step_burst_transient(mode_limit=0)
    lim_tran = run_step_burst_transient(mode_limit=1)

    # 3 mutation probes
    mut_open = run_static_transfer_curve(mode_limit=0, fb_gain=0.0)
    mut_inv = run_static_transfer_curve(mode_limit=0, cell_pol=-1.0)
    mut_noslow = run_step_burst_transient(mode_limit=0, w_fast=1.0, w_slow=0.0)

    return {
        "compress_static": comp_static,
        "limit_static": lim_static,
        "compress_transient": comp_tran,
        "limit_transient": lim_tran,
        "mut_open_feedback_loop": mut_open,
        "mut_invert_cell_polarity": mut_inv,
        "mut_disable_slow_tail": mut_noslow,
    }


if __name__ == "__main__":
    import json

    res = run_all()
    print(json.dumps(res, indent=2))
