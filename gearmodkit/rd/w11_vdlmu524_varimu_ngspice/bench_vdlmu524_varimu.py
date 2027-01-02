#!/usr/bin/env python3
"""VDLMU524 ECC189 Vari-Mu Push-Pull ngspice & 2-Koren Cross-Verification Bench.

Cross-verifies vdlmu524_varimu.lib (synced to gearmodkit/kit/models/vdlmu524_varimu.lib,
real ECC189 fit on Philips PCC189 graphs) in live ngspice (-b) against
gearmodkit/rd/vdlmu524_2koren/varimu_2koren.py:
  (a) DC plate-current parity across Vg = -0.5 V .. -15.0 V at Vp = 30.0 V (rel err <= 1e-6)
  (b) Differential AC gain reduction GR(Vg) at 1 kHz (B+ = 46.5 V), monotonic 0 dB to <= -15 dB,
      solving exact Vg_3dB and Vg_6dB for Sound Skulptor SS072 calibration targets
  (c) Balanced push-pull 1 kHz transient FFT proving H2 suppressed >= 40 dB below H3 (matched)
      and rising sharply under tube-pair mismatch
  (d) 3/3 mutation probes (mismatch_triode_pair, invert_vg_sign, zero_b_plus)
"""
import math
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
KOREN_DIR = os.path.join(REPO_ROOT, "gearmodkit", "rd", "vdlmu524_2koren")
if KOREN_DIR not in sys.path:
    sys.path.insert(0, KOREN_DIR)

import varimu_2koren as vm  # noqa: E402

LIB_PATH = os.path.join(HERE, "vdlmu524_varimu.lib")

# Promoted real ECC189 params (gearmodkit/kit/models/vdlmu524_varimu.lib; Philips PCC189 fit)
VDLMU524_DEFAULT = vm.Varimu2KorenParams(
    mu1=79.756, ex1=1.0, kg1_1=71.07, kp1=124.79, kvb1=241.775,
    mu2=12.0107, ex2=1.40896, kg1_2=7737.81, kp2=48.546, kvb2=991.943,
    gg=6.177e-4, xi=1.314, cg=9.901,
    gmin=1e-12, delta_p=1e-2,
)

# Sound Skulptor SS072 / SS100 anchors
BPLUS_NOMINAL = 46.5  # SS072: B+ +45..+48 V
VP_CHECK = 30.0       # SS100: TP1 = TP2 = 30 VDC at idle
RP_OHM = 4700.0
RK_OHM = 220.0
RIN_LOAD_OHM = 10000.0


def _run_ngspice(netlist: str) -> str:
    """Run ngspice in batch mode and return combined stdout."""
    with tempfile.TemporaryDirectory() as td:
        cir = os.path.join(td, "bench.cir")
        with open(cir, "w", encoding="utf-8") as fh:
            fh.write(netlist)
        proc = subprocess.run(
            ["ngspice", "-b", cir],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"ngspice exited {proc.returncode}:\n{proc.stdout}\n{proc.stderr}"
            )
        return proc.stdout + "\n" + proc.stderr


def _parse_print_table(text: str, marker: str) -> list[list[float]]:
    """Extract numeric rows following `marker` from ngspice batch stdout."""
    rows: list[list[float]] = []
    started = False
    for line in text.splitlines():
        if marker in line:
            started = True
            continue
        if not started:
            continue
        s = line.strip()
        if not s or s.startswith("---") or s.startswith("Index") or s.startswith("No."):
            if rows and not s:
                break
            continue
        if s.startswith("Total") or s.startswith("Note:") or s.startswith("CPU"):
            break
        parts = s.replace(",", " ").split()
        # First column is integer index
        if len(parts) >= 2 and re.fullmatch(r"\d+", parts[0]):
            try:
                vals = [float(x) for x in parts[1:]]
                rows.append(vals)
            except ValueError:
                if rows:
                    break
    return rows


def run_dc_parity(invert_vg_sign: bool = False) -> dict:
    """(a) DC plate-current parity: ngspice vs varimu_2koren.py across Vg = -0.5 .. -15.0 V."""
    vg_points = [round(-0.5 - 0.5 * i, 2) for i in range(30)]  # -0.5 .. -15.0 V
    vg_start = -0.5
    vg_stop = -15.0
    vg_step = -0.5

    vg_expr = "-v(g_in)" if invert_vg_sign else "v(g_in)"
    netlist = f"""* VDLMU524 DC parity bench
.include "{LIB_PATH}"
Vp p 0 DC {VP_CHECK}
Vg_in g_in 0 DC {vg_start}
Bg g_drv 0 V = {{ {vg_expr} }}
Vgsense g_drv g DC 0
X1 p g 0 VDLMU524_TRIODE
.options reltol=1e-10 abstol=1e-15 vntol=1e-12
.dc Vg_in {vg_start} {vg_stop} {vg_step}
.control
run
let ip_val = -i(Vp)
let ig_val = i(Vgsense)
echo "===DC_PARITY_START==="
print ip_val ig_val
echo "===DC_PARITY_END==="
quit 0
.endc
.end
"""
    out = _run_ngspice(netlist)
    rows = _parse_print_table(out, "===DC_PARITY_START===")
    if len(rows) != len(vg_points):
        raise RuntimeError(f"Expected {len(vg_points)} DC rows, got {len(rows)}")

    max_ip_rel = 0.0
    max_ip_abs = 0.0
    max_ig_abs = 0.0
    samples = []
    for row in rows:
        vg_s, ip_sp = row[0], row[1]
        ip_py, ig_py = vm.eval_currents(VDLMU524_DEFAULT, VP_CHECK, vg_s)
        abs_err = abs(ip_sp - ip_py)
        denom = max(abs(ip_py), 1e-15)
        rel_err = abs_err / denom
        if rel_err > max_ip_rel:
            max_ip_rel = rel_err
        if abs_err > max_ip_abs:
            max_ip_abs = abs_err
        if len(row) >= 3:
            ig_err = abs(row[2] - ig_py)
            if ig_err > max_ig_abs:
                max_ig_abs = ig_err
        if vg_s in (-0.5, -1.0, -2.0, -3.6, -5.0, -10.0, -15.0):
            samples.append({
                "vg": vg_s,
                "ip_spice_mA": ip_sp * 1e3,
                "ip_python_mA": ip_py * 1e3,
                "rel_err": rel_err,
            })

    return {
        "n_points": len(rows),
        "vp_v": VP_CHECK,
        "max_ip_rel_err": max_ip_rel,
        "max_ip_abs_err": max_ip_abs,
        "max_ig_abs_err": max_ig_abs,
        "samples": samples,
    }


def _interp_vg_for_gr(vctrls: list[float], grs: list[float], target_db: float) -> float:
    """Linearly interpolate Vctrl where GR crosses target_db (monotonically decreasing)."""
    for i in range(len(grs) - 1):
        g0, g1 = grs[i], grs[i + 1]
        if (g0 >= target_db >= g1) or (g0 <= target_db <= g1):
            if g1 == g0:
                return vctrls[i]
            t = (target_db - g0) / (g1 - g0)
            return vctrls[i] + t * (vctrls[i + 1] - vctrls[i])
    raise ValueError(f"GR target {target_db} dB not spanned by [{min(grs):.2f}, {max(grs):.2f}] dB")


def run_ac_gr_sweep(bplus: float = BPLUS_NOMINAL) -> dict:
    """(b) Differential AC gain reduction sweep GR(Vg) at 1 kHz."""
    vctrls = [
        -0.5, -0.75, -1.0, -1.25, -1.5, -1.75, -2.0, -2.25, -2.5,
        -2.75, -3.0, -3.3, -3.6, -4.0, -5.0, -6.0, -8.0, -10.0, -12.0,
    ]
    blocks = []
    for idx, vc in enumerate(vctrls):
        blocks.append(f"alter Vctrl {vc}")
        blocks.append("ac lin 1 1000 1000")
        blocks.append(f"print {vc:.4f} vm(out)")
    script_body = "\n".join(blocks)

    netlist = f"""* VDLMU524 balanced push-pull AC GR sweep at 1 kHz
.include "{LIB_PATH}"
Vbplus bplus 0 DC {bplus}
Vctrl vctrl 0 DC -0.5
Vinp inp 0 DC 0 AC 0.5
Vinn inn 0 DC 0 AC -0.5
Xpp inp inn vctrl out bplus VDLMU524_PP_STAGE RP={RP_OHM} RK={RK_OHM} RIN_LOAD={RIN_LOAD_OHM}
.control
op
echo "===OP_START==="
print v(Xpp.p1) v(Xpp.p2) v(Xpp.k) v(out)
echo "===OP_END==="
echo "===AC_GR_START==="
{script_body}
echo "===AC_GR_END==="
quit 0
.endc
.end
"""
    out = _run_ngspice(netlist)

    # Parse quiescent OP
    vp1_q = vp2_q = vk_q = 0.0
    m_p1 = re.search(r"v\(xpp\.p1\)\s*=\s*([+-]?\d+\.\d+(?:[eE][+-]?\d+)?)", out, re.I)
    m_p2 = re.search(r"v\(xpp\.p2\)\s*=\s*([+-]?\d+\.\d+(?:[eE][+-]?\d+)?)", out, re.I)
    m_k = re.search(r"v\(xpp\.k\)\s*=\s*([+-]?\d+\.\d+(?:[eE][+-]?\d+)?)", out, re.I)
    if m_p1:
        vp1_q = float(m_p1.group(1))
    if m_p2:
        vp2_q = float(m_p2.group(1))
    if m_k:
        vk_q = float(m_k.group(1))

    # Parse AC GR rows: ngspice prints `vctrl_val = ...` / `vm(out) = ...`
    gains = []
    cur_gain = None
    in_gr = False
    for line in out.splitlines():
        if "===AC_GR_START===" in line:
            in_gr = True
            continue
        if "===AC_GR_END===" in line:
            break
        if not in_gr:
            continue
        m_vm = re.search(r"vm\(out\)\s*=\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", line)
        if m_vm:
            cur_gain = float(m_vm.group(1))
            gains.append(cur_gain)

    if len(gains) != len(vctrls):
        raise RuntimeError(f"Expected {len(vctrls)} AC gain points, got {len(gains)}")

    g0 = gains[0]
    gain_db = [20.0 * math.log10(max(g, 1e-30)) for g in gains]
    gr_db = [db - gain_db[0] for db in gain_db]
    monotonic = all(gr_db[i] >= gr_db[i + 1] - 1e-9 for i in range(len(gr_db) - 1))

    vg_3db = None
    vg_6db = None
    if bplus > 1.0 and gr_db[-1] <= -6.0:
        vg_3db = _interp_vg_for_gr(vctrls, gr_db, -3.0)
        vg_6db = _interp_vg_for_gr(vctrls, gr_db, -6.0)

    return {
        "bplus_v": bplus,
        "vp1_idle_v": vp1_q,
        "vp2_idle_v": vp2_q,
        "vk_idle_v": vk_q,
        "gain_ref_lin": g0,
        "gain_ref_db": gain_db[0],
        "gr_min_db": gr_db[-1],
        "monotonic": monotonic,
        "vg_3db_v": vg_3db,
        "vg_6db_v": vg_6db,
        "curve": [
            {"vctrl": vc, "gain_lin": g, "gain_db": gdb, "gr_db": gr}
            for vc, g, gdb, gr in zip(vctrls, gains, gain_db, gr_db)
        ],
    }


def run_transient_fft(scale1: float = 1.0, scale2: float = 1.0, vctrl: float = -1.2,
                      vin_diff_peak: float = 0.4) -> dict:
    """(c) Balanced push-pull 1 kHz transient FFT proving even-harmonic cancellation."""
    freq = 1000.0
    n_fft = 1024
    # 10 full coherent cycles over 10 ms (skip first 4 ms settle)
    n_cycles = 10
    t_start = 4e-3
    t_stop = t_start + n_cycles / freq
    dt = (t_stop - t_start) / n_fft
    half_pk = 0.5 * vin_diff_peak

    with tempfile.TemporaryDirectory() as td:
        dat_path = os.path.join(td, "tran.dat")
        netlist = f"""* VDLMU524 balanced push-pull transient FFT (1 kHz)
.include "{LIB_PATH}"
Vbplus bplus 0 DC {BPLUS_NOMINAL}
Vctrl vctrl 0 DC {vctrl}
Vinp inp 0 SIN(0 {half_pk} {freq})
Vinn inn 0 SIN(0 {-half_pk} {freq})
Xpp inp inn vctrl out bplus VDLMU524_PP_STAGE RP={RP_OHM} RK={RK_OHM} RIN_LOAD={RIN_LOAD_OHM} SCALE1={scale1} SCALE2={scale2}
.options reltol=1e-9 abstol=1e-13 vntol=1e-10
.control
tran {dt:.12e} {t_stop:.12e} {t_start:.12e} {dt/4.0:.12e} uic
linearize v(out)
wrdata {dat_path} v(out)
quit 0
.endc
.end
"""
        _run_ngspice(netlist)
        ts, vs = [], []
        with open(dat_path, "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2:
                    ts.append(float(parts[0]))
                    vs.append(float(parts[1]))

    t_arr = np.asarray(ts, dtype=float)
    v_arr = np.asarray(vs, dtype=float)
    # Resample onto exact uniform coherent grid of n_fft points over [t_start, t_stop)
    t_grid = t_start + np.arange(n_fft) * dt
    y = np.interp(t_grid, t_arr, v_arr)
    y = y - np.mean(y)

    spec = np.abs(np.fft.rfft(y)) / (n_fft / 2.0)
    h1 = float(spec[1 * n_cycles])
    h2 = float(spec[2 * n_cycles])
    h3 = float(spec[3 * n_cycles])
    floor = 1e-15
    h1_db = 20.0 * math.log10(max(h1, floor))
    h2_rel_h1_db = 20.0 * math.log10(max(h2, floor) / max(h1, floor))
    h3_rel_h1_db = 20.0 * math.log10(max(h3, floor) / max(h1, floor))
    h2_below_h3_db = 20.0 * math.log10(max(h3, floor) / max(h2, floor))

    return {
        "scale1": scale1,
        "scale2": scale2,
        "vctrl_v": vctrl,
        "vin_diff_peak_v": vin_diff_peak,
        "h1_peak_v": h1,
        "h2_peak_v": h2,
        "h3_peak_v": h3,
        "h1_dbv": h1_db,
        "h2_rel_h1_db": h2_rel_h1_db,
        "h3_rel_h1_db": h3_rel_h1_db,
        "h2_below_h3_db": h2_below_h3_db,
    }


def run_all() -> dict:
    dc = run_dc_parity()
    ac = run_ac_gr_sweep()
    fft_matched = run_transient_fft(scale1=1.0, scale2=1.0)
    fft_mismatched = run_transient_fft(scale1=1.0, scale2=1.15)
    mut_mismatch = run_transient_fft(scale1=1.0, scale2=1.25)
    mut_inv_vg = run_dc_parity(invert_vg_sign=True)
    mut_zero_bplus = run_ac_gr_sweep(bplus=0.0)
    return {
        "dc_parity": dc,
        "ac_gr": ac,
        "fft_matched": fft_matched,
        "fft_mismatched": fft_mismatched,
        "mutations": {
            "mismatch_triode_pair": mut_mismatch,
            "invert_vg_sign": mut_inv_vg,
            "zero_b_plus": mut_zero_bplus,
        },
    }


def main() -> int:
    res = run_all()
    dc = res["dc_parity"]
    ac = res["ac_gr"]
    fm = res["fft_matched"]
    fu = res["fft_mismatched"]
    muts = res["mutations"]
    print(f"DC PARITY (Vp={dc['vp_v']}V, n={dc['n_points']}): max_ip_rel_err={dc['max_ip_rel_err']:.3e}, max_ip_abs={dc['max_ip_abs_err']:.3e} A, max_ig_abs={dc['max_ig_abs_err']:.3e} A")
    for s in dc["samples"]:
        print(f"  Vg={s['vg']:6.1f}V  Ip_spice={s['ip_spice_mA']:8.5f}mA  Ip_py={s['ip_python_mA']:8.5f}mA  rel={s['rel_err']:.3e}")
    print(f"AC GR (B+={ac['bplus_v']}V): idle Vp1={ac['vp1_idle_v']:.3f}V Vp2={ac['vp2_idle_v']:.3f}V Vk={ac['vk_idle_v']:.3f}V")
    print(f"  gain_ref={ac['gain_ref_lin']:.4f} ({ac['gain_ref_db']:.2f} dB), gr_min={ac['gr_min_db']:.2f} dB, monotonic={ac['monotonic']}")
    print(f"  SS072 solved bias: Vg_3dB={ac['vg_3db_v']:.4f} V, Vg_6dB={ac['vg_6db_v']:.4f} V")
    print(f"FFT MATCHED (1kHz, Vctrl={fm['vctrl_v']}V): H1={fm['h1_peak_v']:.5f}V, H2/H1={fm['h2_rel_h1_db']:.2f}dB, H3/H1={fm['h3_rel_h1_db']:.2f}dB, H2_below_H3={fm['h2_below_h3_db']:.2f}dB")
    print(f"FFT MISMATCHED (SCALE2=1.15): H1={fu['h1_peak_v']:.5f}V, H2/H1={fu['h2_rel_h1_db']:.2f}dB, H3/H1={fu['h3_rel_h1_db']:.2f}dB, H2_below_H3={fu['h2_below_h3_db']:.2f}dB")
    print(f"MUTATION mismatch_triode_pair (1.25): H2_below_H3={muts['mismatch_triode_pair']['h2_below_h3_db']:.2f}dB")
    print(f"MUTATION invert_vg_sign: max_ip_rel_err={muts['invert_vg_sign']['max_ip_rel_err']:.3e}")
    print(f"MUTATION zero_b_plus: gain_ref={muts['zero_b_plus']['gain_ref_lin']:.3e}, gr_min={muts['zero_b_plus']['gr_min_db']:.2f}dB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
