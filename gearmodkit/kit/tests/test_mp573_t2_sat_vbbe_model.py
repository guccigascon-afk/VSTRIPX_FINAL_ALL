#!/usr/bin/env python3
"""Standalone kit promotion tests for mp573_t2_sat_vbbe.lib (AG-D3).

Verifies static hygiene, provenance header, zero symbol collisions against
audio_std.lib, audio_promoted_rd.lib, and ssl_gbus_closed_loop.lib, live
ngspice vs Python parity at 1 kHz (+4..+24 dBu) and 60 Hz (+20 dBu),
monotonic saturation/VBBE-sag trends, and 3 live mutation-kill probes.

Pure stdlib unittest ONLY (0 pytest, 0 numpy, 0 third-party imports).
"""

from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
MODELS_DIR = KIT_DIR / "models"
LIB_PATH = MODELS_DIR / "mp573_t2_sat_vbbe.lib"
STD_LIB = MODELS_DIR / "audio_std.lib"
PROMOTED_LIB = MODELS_DIR / "audio_promoted_rd.lib"
SSL_LIB = MODELS_DIR / "ssl_gbus_closed_loop.lib"

NGSPICE = (
    shutil.which("ngspice")
    or shutil.which("ngspice_con")
    or ("/usr/bin/ngspice" if os.path.isfile("/usr/bin/ngspice") else None)
)

DEFAULT_PARAMS: dict[str, float] = {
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

LEVELS_DBU = (4, 10, 16, 20, 24)
V_REF_DBU = math.sqrt(0.6)  # 0.7745966692414834 Vrms = 0 dBu into 600 ohm
FORBIDDEN_TOKENS = (
    "/working_dir/",
    "/tmp/",
    "/home/",
    "file://",
    "pytest",
    "ngspice-39",
)


def _extract_symbols(text: str) -> dict[str, tuple[str, int]]:
    """Return {UPPER_NAME: (kind, 0-based line index)} for .model/.subckt definitions."""
    syms: dict[str, tuple[str, int]] = {}
    pat = re.compile(r"^\s*\.(model|subckt)\s+([A-Za-z0-9_]+)\b", re.IGNORECASE)
    for idx, line in enumerate(text.splitlines()):
        m = pat.match(line)
        if m:
            syms[m.group(2).upper()] = (m.group(1).upper(), idx)
    return syms


def _dbu_to_pri_peak(level_dbu: float, n_ratio: float) -> float:
    v_out_rms = V_REF_DBU * (10.0 ** (level_dbu / 20.0))
    return (v_out_rms / n_ratio) * math.sqrt(2.0)


def _wrap_deg(deg: float) -> float:
    return ((deg + 180.0) % 360.0) - 180.0


def _interp_linear(xs: list[float], ys: list[float], x_query: list[float]) -> list[float]:
    """Piecewise-linear interpolation matching numpy.interp for monotonic xs/x_query."""
    n = len(xs)
    if n == 0:
        raise ValueError("Empty abscissa array for linear interpolation")
    if n == 1:
        return [ys[0]] * len(x_query)

    out: list[float] = []
    j = 0
    x_min = xs[0]
    x_max = xs[-1]
    y_min = ys[0]
    y_max = ys[-1]
    for x in x_query:
        if x <= x_min:
            out.append(y_min)
            continue
        if x >= x_max:
            out.append(y_max)
            continue
        while j < n - 2 and xs[j + 1] < x:
            j += 1
        x0 = xs[j]
        x1 = xs[j + 1]
        y0 = ys[j]
        y1 = ys[j + 1]
        dx = x1 - x0
        if dx == 0.0:
            out.append(y1)
        else:
            out.append(y0 + (x - x0) * (y1 - y0) / dx)
    return out


def _coherent_dft_bin(samples: list[float], harm_k: int, steps_per_period: int) -> tuple[float, float]:
    """Return (re, im) for harmonic k matching rfft(samples)[k * eval_periods] / (0.5 * len)."""
    n_eval = len(samples)
    w = 2.0 * math.pi * harm_k / steps_per_period
    re_sum = 0.0
    im_sum = 0.0
    for n, val in enumerate(samples):
        theta = w * n
        re_sum += val * math.cos(theta)
        im_sum -= val * math.sin(theta)
    scale = 2.0 / n_eval
    return re_sum * scale, im_sum * scale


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


def _simulate_python(
    freq_hz: float,
    v_pk: float,
    n_periods: int,
    steps_per_period: int,
    params: dict[str, float],
) -> tuple[list[float], list[float]]:
    """Pure-stdlib trapezoidal discrete-time solver matching mp573_t2_sat_vbbe.lib."""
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
    omega_dt = 2.0 * math.pi * freq_hz * dt

    v_out_list: list[float] = [0.0] * n_total
    v_vbbe_list: list[float] = [0.0] * n_total

    lam_prev = 0.0
    vp_prev = 0.0
    ipri_prev = 0.0
    vbbe_prev = vp - i_dc * r_sup

    c_dt = c_bulk / dt
    r_sup_eff = r_sup + 1e-9
    g_sup = 1.0 / r_sup_eff

    for idx in range(n_total):
        vs = v_pk * math.sin(omega_dt * idx)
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
            rhs = c_dt * vbbe_prev - 0.5 * g_sup * (vbbe_prev - 2.0 * vp) - i_dc - 0.5 * (i_pri + ipri_prev)
            v_vbbe = rhs / (c_dt + 0.5 * g_sup)

        v_out_list[idx] = v_out_scale * v_p
        v_vbbe_list[idx] = v_vbbe
        lam_prev = lam
        vp_prev = v_p
        ipri_prev = i_pri
        vbbe_prev = v_vbbe

    return v_out_list, v_vbbe_list


def _simulate_ngspice(
    lib_text: str,
    freq_hz: float,
    v_pk: float,
    n_periods: int,
    steps_per_period: int,
    params: dict[str, float],
) -> tuple[list[float], list[float]]:
    """Run live ngspice transient inside TemporaryDirectory with local m.lib."""
    assert NGSPICE is not None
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
    deck = f"""* AG-D3 MP573DK T2_SAT + VBBE supply sag transient
.include m.lib
V_SIG drv vbbe SIN(0 {v_pk:.12g} {freq_hz:.12g})
X1 drv out vbbe MP573_T2_SAT_VBBE {p_str}
.options reltol=1e-6 abstol=1e-10 vntol=1e-8 method=trap
.control
set noaskquit
set wr_singlescale
set numdgt=12
tran {tstep:.12e} {tstop:.12e} 0 {tmax:.12e}
linearize v(out) v(vbbe)
wrdata tran.txt v(out) v(vbbe)
quit 0
.endc
.end
"""
    with tempfile.TemporaryDirectory(prefix="gmk_agd3_") as td:
        td_path = Path(td)
        (td_path / "m.lib").write_text(lib_text, encoding="utf-8")
        (td_path / "run.cir").write_text(deck, encoding="utf-8")
        proc = subprocess.run(
            [NGSPICE, "-b", "run.cir"],
            cwd=td,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
        )
        out_txt = td_path / "tran.txt"
        if proc.returncode != 0 or not out_txt.is_file():
            raise RuntimeError(
                f"ngspice failed (rc={proc.returncode}): {(proc.stdout + proc.stderr)[-800:]}"
            )
        raw_text = out_txt.read_text(encoding="utf-8")

    t_raw: list[float] = []
    v_out_raw: list[float] = []
    v_vbbe_raw: list[float] = []
    for line in raw_text.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        t_val = float(parts[0])
        vo_val = float(parts[1])
        vb_val = float(parts[2])
        if not (math.isfinite(t_val) and math.isfinite(vo_val) and math.isfinite(vb_val)):
            raise RuntimeError(f"Non-finite sample in ngspice output: {line!r}")
        t_raw.append(t_val)
        v_out_raw.append(vo_val)
        v_vbbe_raw.append(vb_val)

    if len(t_raw) < 2:
        raise RuntimeError(f"Insufficient transient samples parsed from ngspice: {len(t_raw)}")

    t_uni = [i * tstep for i in range(n_periods * steps_per_period)]
    v_out_uni = _interp_linear(t_raw, v_out_raw, t_uni)
    v_vbbe_uni = _interp_linear(t_raw, v_vbbe_raw, t_uni)
    return v_out_uni, v_vbbe_uni


def _analyze_waveforms(
    v_out: list[float],
    v_vbbe: list[float],
    steps_per_period: int,
    eval_periods: int,
    vbbe_idle_v: float,
) -> dict[str, float]:
    n_eval = eval_periods * steps_per_period
    y = v_out[-n_eval:]
    vb = v_vbbe[-n_eval:]

    c1_re, c1_im = _coherent_dft_bin(y, 1, steps_per_period)
    h1 = math.hypot(c1_re, c1_im)
    harm: dict[int, float] = {}
    c2_re = 0.0
    c2_im = 0.0
    h_sq_sum = 0.0
    for k in range(2, 10):
        ck_re, ck_im = _coherent_dft_bin(y, k, steps_per_period)
        ak = math.hypot(ck_re, ck_im)
        harm[k] = ak
        h_sq_sum += ak * ak
        if k == 2:
            c2_re, c2_im = ck_re, ck_im

    thd_pct = 100.0 * math.sqrt(h_sq_sum) / max(h1, 1e-18)
    h2_dbc = 20.0 * math.log10(max(harm[2], 1e-18) / max(h1, 1e-18))
    h3_dbc = 20.0 * math.log10(max(harm[3], 1e-18) / max(h1, 1e-18))
    phi1 = math.atan2(c1_im, c1_re)
    phi2 = math.atan2(c2_im, c2_re)
    h2_phase_deg = _wrap_deg(math.degrees(phi2 - 2.0 * phi1))

    vbbe_mean = sum(vb) / len(vb)
    vbbe_min = min(vb)
    vbbe_max = max(vb)
    vbbe_vpp_mv = (vbbe_max - vbbe_min) * 1000.0
    vbbe_sag_mv = (vbbe_idle_v - vbbe_mean) * 1000.0
    vbbe_peak_sag_mv = (vbbe_idle_v - vbbe_min) * 1000.0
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


def _run_point(
    lib_text: str,
    freq_hz: float,
    level_dbu: int,
    **overrides: float,
) -> dict[str, float]:
    params = dict(DEFAULT_PARAMS)
    params.update(overrides)
    v_pk = _dbu_to_pri_peak(level_dbu, params["n_ratio"])
    if freq_hz >= 500.0:
        n_periods, steps_per_period, eval_periods = 16, 256, 4
    else:
        n_periods, steps_per_period, eval_periods = 12, 256, 4
    vbbe_idle = params["vp"] - params["i_dc"] * params["r_sup"]

    sp_out, sp_vb = _simulate_ngspice(lib_text, freq_hz, v_pk, n_periods, steps_per_period, params)
    py_out, py_vb = _simulate_python(freq_hz, v_pk, n_periods, steps_per_period, params)

    sp = _analyze_waveforms(sp_out, sp_vb, steps_per_period, eval_periods, vbbe_idle)
    py = _analyze_waveforms(py_out, py_vb, steps_per_period, eval_periods, vbbe_idle)

    return {
        "freq_hz": freq_hz,
        "level_dbu": float(level_dbu),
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


def _assert_t2_sat_contract(row_60hz: dict[str, float], nom_thd_pct: float) -> None:
    thd = row_60hz["spice_thd_pct"]
    if not (thd > 0.05 and thd > 0.5 * nom_thd_pct):
        raise AssertionError(
            f"T2_SAT saturation contract violated at 60 Hz +20 dBu: "
            f"THD={thd:.4f}% (nominal={nom_thd_pct:.4f}%)"
        )


def _assert_vbbe_sag_contract(row_60hz: dict[str, float], nom_vpp_mv: float) -> None:
    vpp = row_60hz["spice_vbbe_vpp_mv"]
    sag = row_60hz["spice_vbbe_sag_mv"]
    if not (vpp > 0.5 and vpp > 0.5 * nom_vpp_mv and sag > 0.5):
        raise AssertionError(
            f"VBBE supply sag/ripple contract violated at 60 Hz +20 dBu: "
            f"vpp={vpp:.3f} mV, sag={sag:.3f} mV (nominal vpp={nom_vpp_mv:.3f} mV)"
        )


def _assert_h2_phase_polarity_contract(row_60hz: dict[str, float], nom_h2_phase_deg: float) -> None:
    dphi = abs(_wrap_deg(row_60hz["spice_h2_phase_deg"] - nom_h2_phase_deg))
    if dphi > 120.0:
        raise AssertionError(
            f"H2 phase polarity contract violated at 60 Hz +20 dBu: "
            f"phase={row_60hz['spice_h2_phase_deg']:.2f} deg vs nominal "
            f"{nom_h2_phase_deg:.2f} deg (delta={dphi:.2f} deg > 120 deg)"
        )


class TestMP573T2SatVbbeStaticHygiene(unittest.TestCase):
    def test_static_hygiene_provenance_and_zero_collisions(self) -> None:
        self.assertTrue(LIB_PATH.is_file(), f"Missing standalone kit model: {LIB_PATH}")
        size = LIB_PATH.stat().st_size
        self.assertGreater(size, 500, f"Model file suspiciously small: {size} B")
        self.assertLessEqual(size, 10_000, f"Model file exceeds 10 KB cap: {size} B")

        text = LIB_PATH.read_text(encoding="utf-8")
        for tok in FORBIDDEN_TOKENS:
            self.assertNotIn(tok, text, f"Forbidden token '{tok}' found in {LIB_PATH.name}")

        lines = text.splitlines()
        sub_syms = _extract_symbols(text)
        self.assertIn("MP573_T2_SAT_VBBE", sub_syms)
        kind, sub_idx = sub_syms["MP573_T2_SAT_VBBE"]
        self.assertEqual(kind, "SUBCKT")

        window = "\n".join(lines[max(0, sub_idx - 12) : sub_idx])
        self.assertRegex(
            window,
            re.compile(r"^\s*\*\s*gmk:.*\bsrc=", re.IGNORECASE | re.MULTILINE),
            "Missing '* gmk: ... src=...' provenance header within 12 lines above .SUBCKT MP573_T2_SAT_VBBE",
        )

        for ref_lib in (STD_LIB, PROMOTED_LIB, SSL_LIB):
            self.assertTrue(ref_lib.is_file(), f"Missing reference kit library: {ref_lib}")
            ref_syms = _extract_symbols(ref_lib.read_text(encoding="utf-8"))
            collisions = sorted(set(sub_syms) & set(ref_syms))
            self.assertEqual(
                collisions,
                [],
                f"Symbol collision(s) between {LIB_PATH.name} and {ref_lib.name}: {collisions}",
            )


@unittest.skipUnless(NGSPICE, "ngspice binary not found on PATH")
class TestMP573T2SatVbbeLiveNgspice(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lib_text = LIB_PATH.read_text(encoding="utf-8")
        cls.rows_1khz = [_run_point(cls.lib_text, 1000.0, lvl) for lvl in LEVELS_DBU]
        cls.row_60hz = _run_point(cls.lib_text, 60.0, 20)

    def test_live_ngspice_vs_python_parity_1khz_and_60hz(self) -> None:
        self.assertEqual([int(r["level_dbu"]) for r in self.rows_1khz], list(LEVELS_DBU))
        self.assertEqual(self.row_60hz["freq_hz"], 60.0)
        self.assertEqual(int(self.row_60hz["level_dbu"]), 20)

        for r in self.rows_1khz + [self.row_60hz]:
            tag = f"{r['freq_hz']:.1f}Hz +{int(r['level_dbu'])}dBu"
            for key, val in r.items():
                self.assertTrue(math.isfinite(val), f"{tag}: non-finite {key}={val!r}")
            self.assertLessEqual(
                abs(r["thd_err_pct"]),
                0.05,
                f"{tag}: THD err {r['thd_err_pct']:.4f}% exceeds 0.05%",
            )
            self.assertLessEqual(
                abs(r["h2_err_db"]),
                1.5,
                f"{tag}: H2 err {r['h2_err_db']:.2f} dB exceeds 1.5 dB",
            )
            self.assertLessEqual(
                abs(r["h3_err_db"]),
                1.5,
                f"{tag}: H3 err {r['h3_err_db']:.2f} dB exceeds 1.5 dB",
            )
            self.assertLessEqual(
                abs(r["vbbe_sag_err_mv"]),
                5.0,
                f"{tag}: VBBE sag err {r['vbbe_sag_err_mv']:.2f} mV exceeds 5.0 mV",
            )

    def test_monotonic_saturation_and_vbbe_sag_trends(self) -> None:
        thds = [r["spice_thd_pct"] for r in self.rows_1khz]
        vpps = [r["spice_vbbe_vpp_mv"] for r in self.rows_1khz]
        for i in range(len(self.rows_1khz) - 1):
            self.assertGreater(
                thds[i + 1],
                thds[i],
                f"spice_thd_pct not strictly increasing: {thds}",
            )
            self.assertGreater(
                vpps[i + 1],
                vpps[i],
                f"spice_vbbe_vpp_mv not strictly increasing: {vpps}",
            )

        row_1k_20 = [r for r in self.rows_1khz if int(r["level_dbu"]) == 20][0]
        self.assertGreater(
            self.row_60hz["spice_thd_pct"],
            5.0 * row_1k_20["spice_thd_pct"],
            f"60 Hz THD {self.row_60hz['spice_thd_pct']:.4f}% not > 5x 1 kHz THD {row_1k_20['spice_thd_pct']:.4f}%",
        )
        self.assertGreater(
            self.row_60hz["spice_h2_dbc"],
            self.row_60hz["spice_h3_dbc"],
            f"Expected H2 > H3 at 60 Hz +20 dBu: H2={self.row_60hz['spice_h2_dbc']:.2f}, H3={self.row_60hz['spice_h3_dbc']:.2f}",
        )

    def test_mutation_kill_disable_t2_sat(self) -> None:
        nom_thd = self.row_60hz["spice_thd_pct"]
        _assert_t2_sat_contract(self.row_60hz, nom_thd)
        mut = _run_point(self.lib_text, 60.0, 20, nl_en=0.0)
        with self.assertRaisesRegex(AssertionError, r"T2_SAT saturation contract violated"):
            _assert_t2_sat_contract(mut, nom_thd)

    def test_mutation_kill_zero_vbbe_sag_impedance(self) -> None:
        nom_vpp = self.row_60hz["spice_vbbe_vpp_mv"]
        _assert_vbbe_sag_contract(self.row_60hz, nom_vpp)
        mut = _run_point(self.lib_text, 60.0, 20, r_sup=0.0)
        with self.assertRaisesRegex(AssertionError, r"VBBE supply sag/ripple contract violated"):
            _assert_vbbe_sag_contract(mut, nom_vpp)

    def test_mutation_kill_invert_dc_flux_asymmetry(self) -> None:
        nom_phase = self.row_60hz["spice_h2_phase_deg"]
        _assert_h2_phase_polarity_contract(self.row_60hz, nom_phase)
        mut = _run_point(self.lib_text, 60.0, 20, asym_sign=-1.0)
        with self.assertRaisesRegex(AssertionError, r"H2 phase polarity contract violated"):
            _assert_h2_phase_polarity_contract(mut, nom_phase)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
