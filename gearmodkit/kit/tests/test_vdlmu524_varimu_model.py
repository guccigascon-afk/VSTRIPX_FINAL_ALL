#!/usr/bin/env python3
"""Standalone kit promotion tests for vdlmu524_varimu.lib (AG-D5).

Verifies static hygiene, ASCII cleanliness, provenance headers on both
subcircuits, zero symbol collisions against all existing kit model libraries,
live ngspice vs pure-Python 2-Koren DC plate/grid parity, balanced push-pull
1 kHz AC gain reduction sweep, transient coherent DFT H2 cancellation and
mismatch sensitivity, and 3 live mutation-kill probes.

Pure stdlib unittest ONLY (zero third-party imports, zero rd/ imports).
"""

from __future__ import annotations

from dataclasses import dataclass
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
LIB_PATH = MODELS_DIR / "vdlmu524_varimu.lib"
REF_LIBS = (
    MODELS_DIR / "audio_std.lib",
    MODELS_DIR / "audio_promoted_rd.lib",
    MODELS_DIR / "ssl_gbus_closed_loop.lib",
    MODELS_DIR / "mp573_t2_sat_vbbe.lib",
)

NGSPICE = (
    shutil.which("ngspice")
    or shutil.which("ngspice_con")
    or ("/usr/bin/ngspice" if os.path.isfile("/usr/bin/ngspice") else None)
)

FORBIDDEN_TOKENS = (
    "/working_dir/",
    "/tmp/",
    "/home/",
    "file://",
    "pytest",
    "ngspice-39",
)

BPLUS_NOMINAL = 46.5
VP_CHECK = 30.0
RP_OHM = 4700.0
RK_OHM = 220.0
RIN_LOAD_OHM = 10000.0
AC_VCTRLS = (
    -0.5, -0.75, -1.0, -1.25, -1.5, -1.75, -2.0, -2.25, -2.5,
    -2.75, -3.0, -3.3, -3.6, -4.0, -5.0, -6.0, -8.0, -10.0, -12.0,
)


@dataclass(frozen=True)
class Varimu2KorenParams:
    """Two-section parallel Koren triode + smooth DAFx-11 grid conduction."""

    mu1: float
    ex1: float
    kg1_1: float
    kp1: float
    kvb1: float
    mu2: float
    ex2: float
    kg1_2: float
    kp2: float
    kvb2: float
    gg: float = 6.177e-4
    xi: float = 1.314
    cg: float = 9.901
    gmin: float = 1e-12
    delta_p: float = 1e-2


VDLMU524_DEFAULT = Varimu2KorenParams(
    mu1=79.756,
    ex1=1.0,
    kg1_1=71.07,
    kp1=124.79,
    kvb1=241.775,
    mu2=12.0107,
    ex2=1.40896,
    kg1_2=7737.81,
    kp2=48.546,
    kvb2=991.943,
    gg=6.177e-4,
    xi=1.314,
    cg=9.901,
    gmin=1e-12,
    delta_p=1e-2,
)


def _eval_koren_section(
    vp: float,
    vg: float,
    mu: float,
    ex: float,
    kg1: float,
    kp: float,
    kvb: float,
    delta_p: float,
) -> float:
    """Mirror of varimu_2koren._eval_koren_section plate current (pure math)."""
    if vp <= 0.0 or kg1 <= 0.0 or kp <= 0.0 or mu <= 0.0:
        return 0.0
    if delta_p <= 0.0:
        w = 1.0
    else:
        vp2 = vp * vp
        dp2 = delta_p * delta_p
        w = vp2 / (vp2 + dp2)

    kvb_pos = kvb if kvb > 0.0 else 0.0
    r = (
        math.sqrt(kvb_pos + vp * vp)
        if (1e-100 <= vp <= 1e100 and kvb_pos <= 1e200)
        else math.hypot(math.sqrt(kvb_pos), vp)
    )
    if r <= 0.0:
        return 0.0

    a = kp * (1.0 / mu + vg / r)
    log_vp_kp = math.log(vp / kp)
    inv_kg1 = 2.0 / kg1

    if a < -37.0:
        log_e1 = log_vp_kp + a
    elif a > 37.0:
        l1p = a + math.log1p(math.exp(-a))
        log_e1 = log_vp_kp + math.log(l1p)
    else:
        l1p = math.log1p(math.exp(a))
        log_e1 = log_vp_kp + math.log(l1p)

    return w * inv_kg1 * math.exp(ex * log_e1)


def _eval_grid_nonlinear(params: Varimu2KorenParams, vg: float) -> float:
    """Mirror of varimu_2koren.eval_grid_nonlinear current (pure math)."""
    gg, xi, cg = params.gg, params.xi, params.cg
    if gg <= 0.0 or cg <= 0.0:
        return 0.0
    u = cg * vg
    if u < -37.0:
        return gg * math.exp(xi * (u - math.log(cg)))
    if u > 37.0:
        l_val = u + math.log1p(math.exp(-u))
    else:
        l_val = math.log1p(math.exp(u))
    return gg * ((l_val / cg) ** xi)


def _eval_currents(params: Varimu2KorenParams, vp: float, vg: float) -> tuple[float, float]:
    """Return (Ip, Ig) mirroring varimu_2koren.eval_currents."""
    ip1 = _eval_koren_section(
        vp, vg, params.mu1, params.ex1, params.kg1_1, params.kp1, params.kvb1, params.delta_p
    )
    ip2 = _eval_koren_section(
        vp, vg, params.mu2, params.ex2, params.kg1_2, params.kp2, params.kvb2, params.delta_p
    )
    ig_nl = _eval_grid_nonlinear(params, vg)
    return ip1 + ip2 + params.gmin * vp, ig_nl + params.gmin * vg


def _extract_symbols(text: str) -> dict[str, tuple[str, int]]:
    """Return {UPPER_NAME: (kind, 0-based line index)} for .model/.subckt definitions."""
    syms: dict[str, tuple[str, int]] = {}
    pat = re.compile(r"^\s*\.(model|subckt)\s+([A-Za-z0-9_]+)\b", re.IGNORECASE)
    for idx, line in enumerate(text.splitlines()):
        m = pat.match(line)
        if m:
            syms[m.group(2).upper()] = (m.group(1).upper(), idx)
    return syms


def _interp_linear(xs: list[float], ys: list[float], x_query: list[float]) -> list[float]:
    """Piecewise-linear interpolation for monotonic abscissa xs and queries x_query."""
    n = len(xs)
    if n == 0:
        raise ValueError("Empty abscissa array for linear interpolation")
    if n == 1:
        return [ys[0]] * len(x_query)

    out: list[float] = []
    j = 0
    x_min, x_max = xs[0], xs[-1]
    y_min, y_max = ys[0], ys[-1]
    for x in x_query:
        if x <= x_min:
            out.append(y_min)
            continue
        if x >= x_max:
            out.append(y_max)
            continue
        while j < n - 2 and xs[j + 1] < x:
            j += 1
        x0, x1 = xs[j], xs[j + 1]
        y0, y1 = ys[j], ys[j + 1]
        dx = x1 - x0
        out.append(y1 if dx == 0.0 else y0 + (x - x0) * (y1 - y0) / dx)
    return out


def _interp_vg_for_gr(vctrls: list[float], grs: list[float], target_db: float) -> float:
    """Linearly interpolate Vctrl where GR crosses target_db."""
    for i in range(len(grs) - 1):
        g0, g1 = grs[i], grs[i + 1]
        if (g0 >= target_db >= g1) or (g0 <= target_db <= g1):
            if g1 == g0:
                return vctrls[i]
            t = (target_db - g0) / (g1 - g0)
            return vctrls[i] + t * (vctrls[i + 1] - vctrls[i])
    raise ValueError(f"GR target {target_db} dB not spanned by [{min(grs):.2f}, {max(grs):.2f}] dB")


def _coherent_dft_mag(samples: list[float], harm_k: int, n_cycles: int) -> float:
    """Return peak amplitude for harmonic k over n_cycles coherent periods."""
    n = len(samples)
    bin_idx = harm_k * n_cycles
    w = 2.0 * math.pi * bin_idx / n
    re_sum = 0.0
    im_sum = 0.0
    for idx, val in enumerate(samples):
        theta = w * idx
        re_sum += val * math.cos(theta)
        im_sum -= val * math.sin(theta)
    return (2.0 / n) * math.hypot(re_sum, im_sum)


def _run_ngspice(lib_text: str, netlist: str, read_file: str | None = None) -> tuple[str, str]:
    """Run ngspice in batch mode inside TemporaryDirectory with local m.lib."""
    assert NGSPICE is not None
    with tempfile.TemporaryDirectory(prefix="gmk_agd5_") as td:
        td_path = Path(td)
        (td_path / "m.lib").write_text(lib_text, encoding="utf-8")
        (td_path / "run.cir").write_text(netlist, encoding="utf-8")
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
        combined = proc.stdout + "\n" + proc.stderr
        if proc.returncode != 0:
            raise RuntimeError(f"ngspice exited {proc.returncode}:\n{combined[-1200:]}")
        extra = ""
        if read_file is not None:
            out_path = td_path / read_file
            if not out_path.is_file():
                raise RuntimeError(f"Expected ngspice output file missing: {read_file}\n{combined[-800:]}")
            extra = out_path.read_text(encoding="utf-8")
        return combined, extra


def _parse_print_table(text: str, marker: str) -> list[list[float]]:
    """Extract numeric rows following marker from ngspice batch stdout."""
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
        if s.startswith("Total") or s.startswith("Note:") or s.startswith("CPU") or s.startswith("==="):
            break
        parts = s.replace(",", " ").split()
        if len(parts) >= 2 and re.fullmatch(r"\d+", parts[0]):
            try:
                rows.append([float(x) for x in parts[1:]])
            except ValueError:
                if rows:
                    break
    return rows


def _run_dc_parity(lib_text: str, invert_vg_sign: bool = False) -> dict[str, float | int]:
    vg_start, vg_stop, vg_step = -0.5, -15.0, -0.5
    n_expected = 30
    vg_expr = "-v(g_in)" if invert_vg_sign else "v(g_in)"
    netlist = f"""* VDLMU524 DC parity bench
.include m.lib
Vp p 0 DC {VP_CHECK}
Vg_in g_in 0 DC {vg_start}
Bg g_drv 0 V = {{ {vg_expr} }}
Vgsense g_drv g DC 0
X1 p g 0 VDLMU524_TRIODE
.options reltol=1e-10 abstol=1e-15 vntol=1e-12
.dc Vg_in {vg_start} {vg_stop} {vg_step}
.control
set noaskquit
set numdgt=12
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
    out, _ = _run_ngspice(lib_text, netlist)
    rows = _parse_print_table(out, "===DC_PARITY_START===")
    if len(rows) != n_expected:
        raise RuntimeError(f"Expected {n_expected} DC rows, got {len(rows)}")

    max_ip_rel = 0.0
    max_ip_abs = 0.0
    max_ig_abs = 0.0
    for row in rows:
        if len(row) < 3:
            raise RuntimeError(f"DC row missing columns: {row!r}")
        vg_s, ip_sp, ig_sp = row[0], row[1], row[2]
        ip_py, ig_py = _eval_currents(VDLMU524_DEFAULT, VP_CHECK, vg_s)
        abs_err = abs(ip_sp - ip_py)
        rel_err = abs_err / max(abs(ip_py), 1e-15)
        ig_err = abs(ig_sp - ig_py)
        if not (math.isfinite(ip_sp) and math.isfinite(ig_sp) and math.isfinite(rel_err) and math.isfinite(ig_err)):
            raise RuntimeError(f"Non-finite DC sample at Vg={vg_s}: {row!r}")
        max_ip_rel = max(max_ip_rel, rel_err)
        max_ip_abs = max(max_ip_abs, abs_err)
        max_ig_abs = max(max_ig_abs, ig_err)

    return {
        "n_points": len(rows),
        "max_ip_rel_err": max_ip_rel,
        "max_ip_abs_err": max_ip_abs,
        "max_ig_abs_err": max_ig_abs,
    }


def _run_ac_gr_sweep(lib_text: str, bplus: float = BPLUS_NOMINAL) -> dict[str, object]:
    blocks = []
    for vc in AC_VCTRLS:
        blocks.append(f"alter Vctrl {vc}")
        blocks.append("ac lin 1 1000 1000")
        blocks.append(f"print {vc:.4f} vm(out)")
    script_body = "\n".join(blocks)
    netlist = f"""* VDLMU524 balanced push-pull AC GR sweep at 1 kHz
.include m.lib
Vbplus bplus 0 DC {bplus}
Vctrl vctrl 0 DC -0.5
Vinp inp 0 DC 0 AC 0.5
Vinn inn 0 DC 0 AC -0.5
Xpp inp inn vctrl out bplus VDLMU524_PP_STAGE RP={RP_OHM} RK={RK_OHM} RIN_LOAD={RIN_LOAD_OHM}
.control
set noaskquit
set numdgt=12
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
    out, _ = _run_ngspice(lib_text, netlist)
    m_p1 = re.search(r"v\(xpp\.p1\)\s*=\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", out, re.I)
    m_p2 = re.search(r"v\(xpp\.p2\)\s*=\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", out, re.I)
    m_k = re.search(r"v\(xpp\.k\)\s*=\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", out, re.I)
    if not (m_p1 and m_p2 and m_k):
        raise RuntimeError(f"Failed to parse quiescent OP from ngspice output:\n{out[-800:]}")
    vp1_q = float(m_p1.group(1))
    vp2_q = float(m_p2.group(1))
    vk_q = float(m_k.group(1))

    gains: list[float] = []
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
            gains.append(float(m_vm.group(1)))

    if len(gains) != len(AC_VCTRLS):
        raise RuntimeError(f"Expected {len(AC_VCTRLS)} AC gain points, got {len(gains)}")
    if not all(math.isfinite(g) for g in gains):
        raise RuntimeError(f"Non-finite AC gain sample: {gains!r}")

    gain_db = [20.0 * math.log10(max(g, 1e-30)) for g in gains]
    gr_db = [db - gain_db[0] for db in gain_db]
    strictly_decreasing = all(gr_db[i] > gr_db[i + 1] for i in range(len(gr_db) - 1))

    vg_3db: float | None = None
    vg_6db: float | None = None
    if bplus > 1.0 and gr_db[-1] <= -6.0:
        vg_3db = _interp_vg_for_gr(list(AC_VCTRLS), gr_db, -3.0)
        vg_6db = _interp_vg_for_gr(list(AC_VCTRLS), gr_db, -6.0)

    return {
        "bplus_v": bplus,
        "vp1_idle_v": vp1_q,
        "vp2_idle_v": vp2_q,
        "vk_idle_v": vk_q,
        "gain_ref_lin": gains[0],
        "gain_ref_db": gain_db[0],
        "gr_min_db": gr_db[-1],
        "strictly_decreasing": strictly_decreasing,
        "vg_3db_v": vg_3db,
        "vg_6db_v": vg_6db,
    }


def _run_transient_dft(
    lib_text: str,
    scale1: float = 1.0,
    scale2: float = 1.0,
    vctrl: float = -1.2,
    vin_diff_peak: float = 0.4,
) -> dict[str, float]:
    freq = 1000.0
    n_fft = 1024
    n_cycles = 10
    t_start = 4e-3
    t_stop = t_start + n_cycles / freq
    dt = (t_stop - t_start) / n_fft
    half_pk = 0.5 * vin_diff_peak

    netlist = f"""* VDLMU524 balanced push-pull transient coherent DFT (1 kHz)
.include m.lib
Vbplus bplus 0 DC {BPLUS_NOMINAL}
Vctrl vctrl 0 DC {vctrl}
Vinp inp 0 SIN(0 {half_pk} {freq})
Vinn inn 0 SIN(0 {-half_pk} {freq})
Xpp inp inn vctrl out bplus VDLMU524_PP_STAGE RP={RP_OHM} RK={RK_OHM} RIN_LOAD={RIN_LOAD_OHM} SCALE1={scale1} SCALE2={scale2}
.options reltol=1e-9 abstol=1e-13 vntol=1e-10
.control
set noaskquit
set numdgt=12
tran {dt:.12e} {t_stop:.12e} {t_start:.12e} {dt/4.0:.12e} uic
linearize v(out)
wrdata tran.dat v(out)
quit 0
.endc
.end
"""
    _, dat_text = _run_ngspice(lib_text, netlist, read_file="tran.dat")
    ts: list[float] = []
    vs: list[float] = []
    for line in dat_text.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            t_val = float(parts[0])
            v_val = float(parts[1])
            if not (math.isfinite(t_val) and math.isfinite(v_val)):
                raise RuntimeError(f"Non-finite transient sample: {line!r}")
            ts.append(t_val)
            vs.append(v_val)
    if len(ts) < 2:
        raise RuntimeError(f"Insufficient transient samples parsed: {len(ts)}")

    t_grid = [t_start + i * dt for i in range(n_fft)]
    y = _interp_linear(ts, vs, t_grid)
    mean_y = sum(y) / len(y)
    y = [val - mean_y for val in y]

    harms = {k: _coherent_dft_mag(y, k, n_cycles) for k in range(1, 6)}
    floor = 1e-15
    h1, h2, h3 = harms[1], harms[2], harms[3]
    return {
        "h1_peak_v": h1,
        "h2_peak_v": h2,
        "h3_peak_v": h3,
        "h4_peak_v": harms[4],
        "h5_peak_v": harms[5],
        "h2_rel_h1_db": 20.0 * math.log10(max(h2, floor) / max(h1, floor)),
        "h3_rel_h1_db": 20.0 * math.log10(max(h3, floor) / max(h1, floor)),
        "h2_below_h3_db": 20.0 * math.log10(max(h3, floor) / max(h2, floor)),
    }


def _assert_dc_parity_contract(dc: dict[str, float | int]) -> None:
    rel_err = float(dc["max_ip_rel_err"])
    abs_err = float(dc["max_ip_abs_err"])
    ig_err = float(dc["max_ig_abs_err"])
    if not (
        math.isfinite(rel_err)
        and math.isfinite(abs_err)
        and math.isfinite(ig_err)
        and rel_err <= 1e-6
        and abs_err <= 1e-9
        and ig_err <= 1e-12
    ):
        raise AssertionError(
            f"DC parity contract violated: max_ip_rel_err={rel_err:.3e}, "
            f"max_ip_abs_err={abs_err:.3e} A, max_ig_abs_err={ig_err:.3e} A"
        )


def _assert_ac_gr_contract(ac: dict[str, object]) -> None:
    gain_ref_db = float(ac["gain_ref_db"])
    gr_min_db = float(ac["gr_min_db"])
    if not (
        math.isfinite(gain_ref_db)
        and math.isfinite(gr_min_db)
        and gain_ref_db > 15.0
        and gr_min_db <= -15.0
    ):
        raise AssertionError(
            f"AC GR contract violated: gain_ref_db={gain_ref_db:.2f} dB, gr_min_db={gr_min_db:.2f} dB"
        )


def _assert_matched_h2_contract(dft: dict[str, float]) -> None:
    h2_below_h3 = dft["h2_below_h3_db"]
    if not (math.isfinite(h2_below_h3) and h2_below_h3 >= 40.0):
        raise AssertionError(
            f"Matched H2 cancellation contract violated: H2_below_H3={h2_below_h3:.2f} dB < 40.0 dB"
        )


class TestVDLMU524VarimuStaticHygiene(unittest.TestCase):
    def test_static_hygiene_provenance_and_zero_collisions(self) -> None:
        self.assertTrue(LIB_PATH.is_file(), f"Missing standalone kit model: {LIB_PATH}")
        raw_bytes = LIB_PATH.read_bytes()
        size = len(raw_bytes)
        self.assertGreater(size, 500, f"Model file suspiciously small: {size} B")
        self.assertLessEqual(size, 10_000, f"Model file exceeds 10 KB cap: {size} B")
        non_ascii = sum(1 for b in raw_bytes if b > 127)
        self.assertEqual(non_ascii, 0, f"Model file contains {non_ascii} non-ASCII byte(s)")

        text = raw_bytes.decode("ascii")
        for tok in FORBIDDEN_TOKENS:
            self.assertNotIn(tok, text, f"Forbidden token '{tok}' found in {LIB_PATH.name}")

        lines = text.splitlines()
        sub_syms = _extract_symbols(text)
        prov_re = re.compile(r"^\s*\*\s*gmk:.*\bsrc=", re.IGNORECASE | re.MULTILINE)
        for name in ("VDLMU524_TRIODE", "VDLMU524_PP_STAGE"):
            self.assertIn(name, sub_syms, f"Missing subcircuit {name} in {LIB_PATH.name}")
            kind, sub_idx = sub_syms[name]
            self.assertEqual(kind, "SUBCKT")
            window = "\n".join(lines[max(0, sub_idx - 12) : sub_idx])
            self.assertRegex(
                window,
                prov_re,
                f"Missing '* gmk: ... src=...' provenance header within 12 lines above .subckt {name}",
            )

        for ref_lib in REF_LIBS:
            self.assertTrue(ref_lib.is_file(), f"Missing reference kit library: {ref_lib}")
            ref_syms = _extract_symbols(ref_lib.read_text(encoding="utf-8"))
            collisions = sorted(set(sub_syms) & set(ref_syms))
            self.assertEqual(
                collisions,
                [],
                f"Symbol collision(s) between {LIB_PATH.name} and {ref_lib.name}: {collisions}",
            )


@unittest.skipUnless(NGSPICE, "ngspice binary not found on PATH")
class TestVDLMU524VarimuLiveNgspice(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lib_text = LIB_PATH.read_text(encoding="utf-8")
        cls.dc = _run_dc_parity(cls.lib_text)
        cls.ac = _run_ac_gr_sweep(cls.lib_text)
        cls.dft_matched = _run_transient_dft(cls.lib_text, scale1=1.0, scale2=1.0)
        cls.dft_mismatched = _run_transient_dft(cls.lib_text, scale1=1.0, scale2=1.15)

    def test_live_ngspice_dc_plate_and_grid_parity(self) -> None:
        self.assertEqual(int(self.dc["n_points"]), 30)
        _assert_dc_parity_contract(self.dc)

    def test_live_ngspice_pp_ac_gain_reduction_sweep(self) -> None:
        ac = self.ac
        vp1 = float(ac["vp1_idle_v"])
        vp2 = float(ac["vp2_idle_v"])
        vk = float(ac["vk_idle_v"])
        self.assertTrue(math.isfinite(vp1) and math.isfinite(vp2) and math.isfinite(vk))
        self.assertLess(abs(vp1 - vp2), 1e-6, f"Unbalanced quiescent OP: Vp1={vp1}, Vp2={vp2}")
        _assert_ac_gr_contract(ac)
        self.assertTrue(bool(ac["strictly_decreasing"]), "AC GR curve is not strictly decreasing")
        vg3 = ac["vg_3db_v"]
        vg6 = ac["vg_6db_v"]
        self.assertIsNotNone(vg3)
        self.assertIsNotNone(vg6)
        assert isinstance(vg3, float) and isinstance(vg6, float)
        self.assertTrue(math.isfinite(vg3) and math.isfinite(vg6))
        self.assertLess(vg6, vg3)
        self.assertLess(vg3, -0.5)

    def test_live_ngspice_pp_transient_h2_cancellation_and_mismatch(self) -> None:
        fm = self.dft_matched
        fu = self.dft_mismatched
        for val in list(fm.values()) + list(fu.values()):
            self.assertTrue(math.isfinite(val))
        _assert_matched_h2_contract(fm)
        h2_jump_db = fu["h2_rel_h1_db"] - fm["h2_rel_h1_db"]
        self.assertGreater(
            h2_jump_db,
            40.0,
            f"Expected H2 jump > +40 dB under SCALE2=1.15 mismatch, got {h2_jump_db:.2f} dB",
        )

    def test_mutation_kill_mismatch_triode_pair(self) -> None:
        _assert_matched_h2_contract(self.dft_matched)
        mut = _run_transient_dft(self.lib_text, scale1=1.0, scale2=1.25)
        with self.assertRaisesRegex(AssertionError, r"Matched H2 cancellation contract violated"):
            _assert_matched_h2_contract(mut)

    def test_mutation_kill_invert_vg_sign(self) -> None:
        _assert_dc_parity_contract(self.dc)
        mut = _run_dc_parity(self.lib_text, invert_vg_sign=True)
        with self.assertRaisesRegex(AssertionError, r"DC parity contract violated"):
            _assert_dc_parity_contract(mut)

    def test_mutation_kill_zero_b_plus(self) -> None:
        _assert_ac_gr_contract(self.ac)
        mut = _run_ac_gr_sweep(self.lib_text, bplus=0.0)
        with self.assertRaisesRegex(AssertionError, r"AC GR contract violated"):
            _assert_ac_gr_contract(mut)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
