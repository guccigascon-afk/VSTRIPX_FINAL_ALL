#!/usr/bin/env python3
"""Live ngspice-39 stereo-linked SSL G-Bus feedforward VCA bench (W12-T1).

PROVENANCE: MODEL_BEHAVIORAL_FEEDFORWARD (Gyraf SSL G-Bus ssl.pdf,
gearmodkit/rd/w7_ssl_gbus_prep, gearmodkit/rd/w8_ssl_gbus_timing_sweep).
All simulations run live via `/usr/bin/ngspice -b` inside tempfile.TemporaryDirectory().
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
LIB_PATH = os.path.join(HERE, "ssl_gbus_closed_loop.lib")
V_REF_DBU = 0.7745966692414834  # sqrt(0.6) Vrms = 0 dBu into 600 ohm
C_REL_FARADS = 4.7e-7


def dbu_to_vrms(dbu: float) -> float:
    return V_REF_DBU * (10.0 ** (dbu / 20.0))


def _find_ngspice() -> str:
    path = "/usr/bin/ngspice" if os.path.isfile("/usr/bin/ngspice") else shutil.which("ngspice")
    if not path:
        raise RuntimeError("ngspice binary not found")
    return path


def _run_ngspice(netlist: str) -> str:
    ngspice = _find_ngspice()
    with tempfile.TemporaryDirectory() as td:
        cir_path = os.path.join(td, "bench.cir")
        with open(cir_path, "w", encoding="utf-8") as fh:
            fh.write(netlist)
        proc = subprocess.run(
            [ngspice, "-b", cir_path],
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


def _parse_op_vals(stdout: str) -> Dict[str, float]:
    vals: Dict[str, float] = {}
    for line in stdout.splitlines():
        m = re.match(
            r"^\s*(v\([a-z0-9_]+\))\s*=\s*([+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)",
            line,
            re.IGNORECASE,
        )
        if m:
            vals[m.group(1).lower()] = float(m.group(2))
    return vals


def _assert_finite(val: float, name: str) -> None:
    if not math.isfinite(val):
        raise RuntimeError(f"Non-finite value for {name}: {val!r}")


def run_static_op_point(
    in_l_dbu: float,
    in_r_dbu: float,
    *,
    ratio_sel: float = 4.0,
    thresh_dbu: float = 0.0,
    bypass: int = 0,
    link_en: float = 1.0,
    ratio_mult: float = 1.0,
    vca_pol: float = 1.0,
) -> Dict[str, float]:
    vin_l = dbu_to_vrms(in_l_dbu)
    vin_r = dbu_to_vrms(in_r_dbu)
    netlist = f"""* SSL G-Bus OP point (L={in_l_dbu:+.1f} dBu, R={in_r_dbu:+.1f} dBu, ratio={ratio_sel})
.include "{LIB_PATH}"
V_IN_L in_l 0 DC {vin_l:.8f}
V_IN_R in_r 0 DC {vin_r:.8f}
X_DUT in_l in_r out_l out_r v_sc_6p1 cv_env ec SSL_GBUS_CLOSED_LOOP
+  ratio_sel={ratio_sel:.4f} thresh_dbu={thresh_dbu:.4f} bypass={bypass}
+  link_en={link_en:.4f} ratio_mult={ratio_mult:.4f} vca_pol={vca_pol:.4f}
.control
set noaskquit
op
print v(in_l) v(in_r) v(out_l) v(out_r) v(v_sc_6p1) v(cv_env) v(ec)
quit 0
.endc
.end
"""
    vals = _parse_op_vals(_run_ngspice(netlist))
    for k in ("v(in_l)", "v(in_r)", "v(out_l)", "v(out_r)", "v(v_sc_6p1)", "v(ec)"):
        if k not in vals:
            raise RuntimeError(f"Missing {k} in ngspice OP output")
        _assert_finite(vals[k], k)

    gr_l_db = 20.0 * math.log10(max(vals["v(out_l)"], 1e-12) / max(vals["v(in_l)"], 1e-12))
    gr_r_db = 20.0 * math.log10(max(vals["v(out_r)"], 1e-12) / max(vals["v(in_r)"], 1e-12))
    out_l_dbu = 20.0 * math.log10(max(vals["v(out_l)"], 1e-12) / V_REF_DBU)
    out_r_dbu = 20.0 * math.log10(max(vals["v(out_r)"], 1e-12) / V_REF_DBU)
    return {
        "in_l_dbu": in_l_dbu,
        "in_r_dbu": in_r_dbu,
        "out_l_dbu": round(out_l_dbu, 4),
        "out_r_dbu": round(out_r_dbu, 4),
        "gr_l_db": round(gr_l_db, 4),
        "gr_r_db": round(gr_r_db, 4),
        "v_sc_6p1": round(vals["v(v_sc_6p1)"], 5),
        "ec_v": round(vals["v(ec)"], 5),
    }


def run_ratio_sweep(
    ratio_sel: float,
    *,
    levels_dbu: Optional[List[float]] = None,
    thresh_dbu: float = 0.0,
    ratio_mult: float = 1.0,
    vca_pol: float = 1.0,
) -> Dict[str, object]:
    if levels_dbu is None:
        levels_dbu = [-20.0, -10.0, 0.0, 5.0, 10.0, 15.0, 20.0]
    rows = [
        run_static_op_point(
            lvl,
            lvl,
            ratio_sel=ratio_sel,
            thresh_dbu=thresh_dbu,
            ratio_mult=ratio_mult,
            vca_pol=vca_pol,
        )
        for lvl in levels_dbu
    ]
    by_dbu = {r["in_l_dbu"]: r for r in rows}
    d_in = 15.0
    d_out = by_dbu[20.0]["out_l_dbu"] - by_dbu[5.0]["out_l_dbu"]
    eff_ratio = d_in / d_out if abs(d_out) > 1e-9 else float("inf")
    return {
        "ratio_sel": ratio_sel,
        "theoretical_slope": round(1.0 - 1.0 / ratio_sel, 4),
        "eff_ratio_p5_to_p20": round(eff_ratio, 4),
        "gr_at_m20_db": by_dbu[-20.0]["gr_l_db"],
        "gr_at_0_db": by_dbu[0.0]["gr_l_db"],
        "gr_at_p10_db": by_dbu[10.0]["gr_l_db"],
        "gr_at_p20_db": by_dbu[20.0]["gr_l_db"],
        "rows": rows,
    }


def run_stereo_link_check(
    *,
    link_en: float = 1.0,
    ratio_sel: float = 4.0,
    drive_dbu: float = 10.0,
    quiet_dbu: float = -60.0,
) -> Dict[str, object]:
    sym = run_static_op_point(drive_dbu, drive_dbu, ratio_sel=ratio_sel, link_en=link_en)
    asym = run_static_op_point(drive_dbu, quiet_dbu, ratio_sel=ratio_sel, link_en=link_en)
    return {
        "link_en": link_en,
        "symmetric": sym,
        "asymmetric_l_only": asym,
        "sym_diff_db": round(abs(sym["gr_l_db"] - sym["gr_r_db"]), 6),
        "asym_diff_db": round(abs(asym["gr_l_db"] - asym["gr_r_db"]), 6),
    }


def _interp_crossing_ms(
    times: List[float], vals: List[float], target: float, falling: bool
) -> Optional[float]:
    for i in range(1, len(times)):
        y0, y1 = vals[i - 1], vals[i]
        if (not falling and y0 <= target <= y1) or (falling and y0 >= target >= y1):
            if abs(y1 - y0) < 1e-12:
                return times[i] * 1000.0
            frac = (target - y0) / (y1 - y0)
            return (times[i - 1] + frac * (times[i] - times[i - 1])) * 1000.0
    return None


def run_transient_preset(
    name: str,
    r_atk: float,
    r_rel: float,
    *,
    ratio_sel: float = 4.0,
    idle_dbu: float = -20.0,
    burst_dbu: float = 12.0,
    t_atk_start: float = 0.020,
    t_rel_start: float = 0.300,
    t_end: float = 1.600,
    dt: float = 0.0005,
) -> Dict[str, object]:
    v_idle = dbu_to_vrms(idle_dbu)
    v_burst = dbu_to_vrms(burst_dbu)
    ngspice = _find_ngspice()
    with tempfile.TemporaryDirectory() as td:
        cir_path = os.path.join(td, "tran.cir")
        dat_path = os.path.join(td, "tran.dat")
        netlist = f"""* SSL G-Bus transient preset {name} (R_ATK={r_atk}, R_REL={r_rel})
.include "{LIB_PATH}"
V_IN_L in_l 0 PWL(0 {v_idle:.8f} {t_atk_start:.6f} {v_idle:.8f} {t_atk_start + 0.0001:.6f} {v_burst:.8f} {t_rel_start:.6f} {v_burst:.8f} {t_rel_start + 0.0001:.6f} {v_idle:.8f} {t_end:.6f} {v_idle:.8f})
V_IN_R in_r 0 PWL(0 {v_idle:.8f} {t_atk_start:.6f} {v_idle:.8f} {t_atk_start + 0.0001:.6f} {v_burst:.8f} {t_rel_start:.6f} {v_burst:.8f} {t_rel_start + 0.0001:.6f} {v_idle:.8f} {t_end:.6f} {v_idle:.8f})
X_DUT in_l in_r out_l out_r v_sc_6p1 cv_env ec SSL_GBUS_CLOSED_LOOP
+  ratio_sel={ratio_sel:.4f} r_atk={r_atk:.1f} r_rel={r_rel:.1f} c_rel={C_REL_FARADS:.3e}
.control
set noaskquit
tran {dt:.6f} {t_end:.4f} 0 {dt:.6f}
wrdata {dat_path} v(in_l) v(out_l) v(ec)
quit 0
.endc
.end
"""
        with open(cir_path, "w", encoding="utf-8") as fh:
            fh.write(netlist)
        proc = subprocess.run(
            [ngspice, "-b", cir_path],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"ngspice tran failed ({name}): {proc.stderr or proc.stdout}")
        times: List[float] = []
        v_in: List[float] = []
        v_out: List[float] = []
        ec_arr: List[float] = []
        with open(dat_path, "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 6:
                    t = float(parts[0])
                    vi = float(parts[1])
                    vo = float(parts[3])
                    ec = float(parts[5])
                    _assert_finite(t, "t")
                    _assert_finite(vi, "v_in")
                    _assert_finite(vo, "v_out")
                    _assert_finite(ec, "ec")
                    times.append(t)
                    v_in.append(vi)
                    v_out.append(vo)
                    ec_arr.append(ec)

    if not times:
        raise RuntimeError(f"No transient samples parsed for {name}")

    gr_mag = [
        -20.0 * math.log10(max(vo, 1e-12) / max(vi, 1e-12))
        for vi, vo in zip(v_in, v_out)
    ]
    atk_idx = [i for i, t in enumerate(times) if t_atk_start <= t <= t_rel_start]
    rel_idx = [i for i, t in enumerate(times) if t >= t_rel_start]

    atk_t = [times[i] - t_atk_start for i in atk_idx]
    atk_mag = [gr_mag[i] for i in atk_idx]
    idle_mag = gr_mag[0]
    peak_mag = max(atk_mag)
    span_atk = peak_mag - idle_mag
    t10 = _interp_crossing_ms(atk_t, atk_mag, idle_mag + 0.10 * span_atk, falling=False)
    t63 = _interp_crossing_ms(atk_t, atk_mag, idle_mag + 0.63212 * span_atk, falling=False)
    t90 = _interp_crossing_ms(atk_t, atk_mag, idle_mag + 0.90 * span_atk, falling=False)
    t10_90 = (t90 - t10) if (t10 is not None and t90 is not None) else None

    rel_t = [times[i] - t_rel_start for i in rel_idx]
    rel_mag = [gr_mag[i] for i in rel_idx]
    rel_start_mag = rel_mag[0]
    span_rel = rel_start_mag - idle_mag
    rel_tau63 = _interp_crossing_ms(rel_t, rel_mag, idle_mag + 0.36788 * span_rel, falling=True)
    rel_t90 = _interp_crossing_ms(rel_t, rel_mag, idle_mag + 0.10 * span_rel, falling=True)

    return {
        "preset": name,
        "r_atk_ohms": r_atk,
        "r_rel_ohms": r_rel,
        "rc_atk_calc_ms": round(r_atk * C_REL_FARADS * 1000.0, 3),
        "rc_rel_calc_ms": round(r_rel * C_REL_FARADS * 1000.0, 3),
        "gr_idle_db": round(-idle_mag, 4),
        "gr_peak_db": round(-peak_mag, 4),
        "attack_tau63_ms": round(t63, 3) if t63 is not None else None,
        "attack_t10_90_ms": round(t10_90, 3) if t10_90 is not None else None,
        "release_tau63_ms": round(rel_tau63, 3) if rel_tau63 is not None else None,
        "release_t90_ms": round(rel_t90, 3) if rel_t90 is not None else None,
    }


def run_all() -> Dict[str, object]:
    ratios = {
        "2:1": run_ratio_sweep(2.0),
        "4:1": run_ratio_sweep(4.0),
        "10:1": run_ratio_sweep(10.0),
    }
    bypass_check = run_static_op_point(15.0, 15.0, ratio_sel=10.0, bypass=1)
    stereo_link = run_stereo_link_check(link_en=1.0)
    transients = {
        "fast": run_transient_preset("fast_1ms_0.1s", 8200.0, 180000.0),
        "slow": run_transient_preset("slow_10ms_0.6s", 82000.0, 560000.0),
    }
    return {
        "ratios": ratios,
        "bypass": bypass_check,
        "stereo_link": stereo_link,
        "transients": transients,
        "mut_ratio_slope": run_ratio_sweep(10.0, ratio_mult=0.25),
        "mut_unlinked_stereo": run_stereo_link_check(link_en=0.0),
        "mut_invert_vca_polarity": run_ratio_sweep(4.0, vca_pol=-1.0),
    }


if __name__ == "__main__":
    print(json.dumps(run_all(), indent=2))
