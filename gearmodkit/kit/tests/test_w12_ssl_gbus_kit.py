#!/usr/bin/env python3
"""Standalone kit promotion tests for ssl_gbus_closed_loop.lib (AG-D1).

Verifies static hygiene, provenance header, zero symbol collisions against
both audio_std.lib and audio_promoted_rd.lib, live ngspice ratio parity,
stereo-link/bypass behavior, attack/release transient timing, and 3 live
mutation-kill probes.

Stdlib unittest ONLY (0 pytest, 0 third-party imports).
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
from typing import Optional

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
MODELS_DIR = KIT_DIR / "models"
LIB_PATH = MODELS_DIR / "ssl_gbus_closed_loop.lib"
STD_LIB = MODELS_DIR / "audio_std.lib"
PROMOTED_LIB = MODELS_DIR / "audio_promoted_rd.lib"

NGSPICE = (
    shutil.which("ngspice")
    or shutil.which("ngspice_con")
    or ("/usr/bin/ngspice" if os.path.isfile("/usr/bin/ngspice") else None)
)

V_REF_DBU = 0.7745966692414834  # sqrt(0.6) Vrms = 0 dBu into 600 ohm
C_REL_FARADS = 4.7e-7
LEVELS_DBU = (-20.0, -10.0, 0.0, 5.0, 10.0, 15.0, 20.0)
FORBIDDEN_TOKENS = ("/working_dir/", "/tmp/", "/home/", "file://", "pytest")


def _dbu_to_vrms(dbu: float) -> float:
    return V_REF_DBU * (10.0 ** (dbu / 20.0))


def _extract_symbols(text: str) -> dict[str, tuple[str, int]]:
    """Return {UPPER_NAME: (kind, 0-based line index)} for .model/.subckt definitions."""
    syms: dict[str, tuple[str, int]] = {}
    pat = re.compile(r"^\s*\.(model|subckt)\s+([A-Za-z0-9_]+)\b", re.IGNORECASE)
    for idx, line in enumerate(text.splitlines()):
        m = pat.match(line)
        if m:
            syms[m.group(2).upper()] = (m.group(1).upper(), idx)
    return syms


def _run_ngspice(lib_text: str, netlist_body: str, *, wrdata_file: Optional[str] = None) -> tuple[str, str]:
    """Run ngspice batch simulation inside TemporaryDirectory with local m.lib."""
    assert NGSPICE is not None
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        (td_path / "m.lib").write_text(lib_text, encoding="utf-8")
        cir_path = td_path / "bench.cir"
        cir_path.write_text(netlist_body, encoding="utf-8")
        proc = subprocess.run(
            [NGSPICE, "-b", "bench.cir"],
            cwd=td,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"ngspice exited with rc={proc.returncode}\n"
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        dat_text = ""
        if wrdata_file is not None:
            dat_path = td_path / wrdata_file
            dat_text = dat_path.read_text(encoding="utf-8")
        return proc.stdout + "\n" + proc.stderr, dat_text


def _parse_op_vals(output: str) -> dict[str, float]:
    vals: dict[str, float] = {}
    for line in output.splitlines():
        m = re.match(
            r"^\s*(v\([a-z0-9_]+\))\s*=\s*([+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)",
            line,
            re.IGNORECASE,
        )
        if m:
            vals[m.group(1).lower()] = float(m.group(2))
    return vals


def _run_op_point(
    lib_text: str,
    in_l_dbu: float,
    in_r_dbu: float,
    *,
    ratio_sel: float = 4.0,
    thresh_dbu: float = 0.0,
    bypass: int = 0,
    link_en: float = 1.0,
    ratio_mult: float = 1.0,
    vca_pol: float = 1.0,
) -> dict[str, float]:
    vin_l = _dbu_to_vrms(in_l_dbu)
    vin_r = _dbu_to_vrms(in_r_dbu)
    netlist = f"""* SSL G-Bus OP point (L={in_l_dbu:+.1f} dBu, R={in_r_dbu:+.1f} dBu, ratio={ratio_sel})
.include m.lib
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
    out, _ = _run_ngspice(lib_text, netlist)
    vals = _parse_op_vals(out)
    for k in ("v(in_l)", "v(in_r)", "v(out_l)", "v(out_r)", "v(v_sc_6p1)", "v(ec)"):
        if k not in vals:
            raise RuntimeError(f"Missing {k} in ngspice OP output:\n{out[:1000]}")
        if not math.isfinite(vals[k]):
            raise RuntimeError(f"Non-finite {k}: {vals[k]!r}")
    gr_l_db = 20.0 * math.log10(max(vals["v(out_l)"], 1e-12) / max(vals["v(in_l)"], 1e-12))
    gr_r_db = 20.0 * math.log10(max(vals["v(out_r)"], 1e-12) / max(vals["v(in_r)"], 1e-12))
    out_l_dbu = 20.0 * math.log10(max(vals["v(out_l)"], 1e-12) / V_REF_DBU)
    out_r_dbu = 20.0 * math.log10(max(vals["v(out_r)"], 1e-12) / V_REF_DBU)
    return {
        "in_l_dbu": in_l_dbu,
        "in_r_dbu": in_r_dbu,
        "out_l_dbu": out_l_dbu,
        "out_r_dbu": out_r_dbu,
        "gr_l_db": gr_l_db,
        "gr_r_db": gr_r_db,
        "v_sc_6p1": vals["v(v_sc_6p1)"],
        "ec_v": vals["v(ec)"],
    }


def _run_ratio_sweep(
    lib_text: str,
    ratio_sel: float,
    *,
    ratio_mult: float = 1.0,
    vca_pol: float = 1.0,
) -> dict[str, object]:
    rows = [
        _run_op_point(
            lib_text,
            lvl,
            lvl,
            ratio_sel=ratio_sel,
            ratio_mult=ratio_mult,
            vca_pol=vca_pol,
        )
        for lvl in LEVELS_DBU
    ]
    by_dbu = {r["in_l_dbu"]: r for r in rows}
    d_out = by_dbu[20.0]["out_l_dbu"] - by_dbu[5.0]["out_l_dbu"]
    eff_ratio = 15.0 / d_out if abs(d_out) > 1e-9 else float("inf")
    return {
        "ratio_sel": ratio_sel,
        "eff_ratio_p5_to_p20": eff_ratio,
        "gr_at_m20_db": by_dbu[-20.0]["gr_l_db"],
        "gr_at_p20_db": by_dbu[20.0]["gr_l_db"],
        "rows": rows,
    }


def _run_stereo_link_check(lib_text: str, *, link_en: float = 1.0) -> dict[str, object]:
    sym = _run_op_point(lib_text, 10.0, 10.0, ratio_sel=4.0, link_en=link_en)
    asym = _run_op_point(lib_text, 10.0, -60.0, ratio_sel=4.0, link_en=link_en)
    return {
        "sym": sym,
        "asym": asym,
        "sym_diff_db": abs(sym["gr_l_db"] - sym["gr_r_db"]),
        "asym_diff_db": abs(asym["gr_l_db"] - asym["gr_r_db"]),
    }


def _interp_crossing_ms(
    times: list[float], vals: list[float], target: float, falling: bool
) -> Optional[float]:
    for i in range(1, len(times)):
        y0, y1 = vals[i - 1], vals[i]
        if (not falling and y0 <= target <= y1) or (falling and y0 >= target >= y1):
            if abs(y1 - y0) < 1e-12:
                return times[i] * 1000.0
            frac = (target - y0) / (y1 - y0)
            return (times[i - 1] + frac * (times[i] - times[i - 1])) * 1000.0
    return None


def _run_transient_preset(
    lib_text: str,
    name: str,
    r_atk: float,
    r_rel: float,
    *,
    t_atk_start: float = 0.020,
    t_rel_start: float = 0.300,
    t_end: float = 1.600,
    dt: float = 0.0005,
) -> dict[str, float | None]:
    v_idle = _dbu_to_vrms(-20.0)
    v_burst = _dbu_to_vrms(12.0)
    netlist = f"""* SSL G-Bus transient preset {name} (R_ATK={r_atk}, R_REL={r_rel})
.include m.lib
V_IN_L in_l 0 PWL(0 {v_idle:.8f} {t_atk_start:.6f} {v_idle:.8f} {t_atk_start + 0.0001:.6f} {v_burst:.8f} {t_rel_start:.6f} {v_burst:.8f} {t_rel_start + 0.0001:.6f} {v_idle:.8f} {t_end:.6f} {v_idle:.8f})
V_IN_R in_r 0 PWL(0 {v_idle:.8f} {t_atk_start:.6f} {v_idle:.8f} {t_atk_start + 0.0001:.6f} {v_burst:.8f} {t_rel_start:.6f} {v_burst:.8f} {t_rel_start + 0.0001:.6f} {v_idle:.8f} {t_end:.6f} {v_idle:.8f})
X_DUT in_l in_r out_l out_r v_sc_6p1 cv_env ec SSL_GBUS_CLOSED_LOOP
+  ratio_sel=4.0 r_atk={r_atk:.1f} r_rel={r_rel:.1f} c_rel={C_REL_FARADS:.3e}
.control
set noaskquit
tran {dt:.6f} {t_end:.4f} 0 {dt:.6f}
wrdata tran.dat v(in_l) v(out_l) v(ec)
quit 0
.endc
.end
"""
    _, dat_text = _run_ngspice(lib_text, netlist, wrdata_file="tran.dat")
    times: list[float] = []
    v_in: list[float] = []
    v_out: list[float] = []
    for line in dat_text.splitlines():
        parts = line.split()
        if len(parts) >= 6:
            t = float(parts[0])
            vi = float(parts[1])
            vo = float(parts[3])
            ec = float(parts[5])
            if not (math.isfinite(t) and math.isfinite(vi) and math.isfinite(vo) and math.isfinite(ec)):
                raise RuntimeError(f"Non-finite transient sample in {name}")
            times.append(t)
            v_in.append(vi)
            v_out.append(vo)
    if not times:
        raise RuntimeError(f"No transient samples parsed for {name}")

    gr_mag = [
        -20.0 * math.log10(max(vo, 1e-12) / max(vi, 1e-12))
        for vi, vo in zip(v_in, v_out)
    ]
    idle_mag = gr_mag[0]
    atk_idx = [i for i, t in enumerate(times) if t_atk_start <= t <= t_rel_start]
    rel_idx = [i for i, t in enumerate(times) if t >= t_rel_start]

    atk_t = [times[i] - t_atk_start for i in atk_idx]
    atk_mag = [gr_mag[i] for i in atk_idx]
    peak_mag = max(atk_mag)
    span_atk = peak_mag - idle_mag
    atk_tau63 = _interp_crossing_ms(atk_t, atk_mag, idle_mag + 0.63212 * span_atk, falling=False)

    rel_t = [times[i] - t_rel_start for i in rel_idx]
    rel_mag = [gr_mag[i] for i in rel_idx]
    span_rel = rel_mag[0] - idle_mag
    rel_tau63 = _interp_crossing_ms(rel_t, rel_mag, idle_mag + 0.36788 * span_rel, falling=True)

    return {
        "atk_tau63_ms": atk_tau63,
        "rel_tau63_ms": rel_tau63,
        "rc_atk_ms": r_atk * C_REL_FARADS * 1000.0,
        "rc_rel_ms": r_rel * C_REL_FARADS * 1000.0,
    }


def _assert_single_ratio_monotonic_compress(res: dict[str, object]) -> None:
    rows = res["rows"]
    assert isinstance(rows, list)
    grs = [float(r["gr_l_db"]) for r in rows]
    for i in range(1, len(grs)):
        if not (grs[i] < grs[i - 1]):
            raise AssertionError(
                f"Non-monotonic GR at step {i}: {grs[i - 1]:.4f} -> {grs[i]:.4f} dB"
            )
    if float(res["gr_at_m20_db"]) < -0.5:
        raise AssertionError(f"Excessive idle GR at -20 dBu: {res['gr_at_m20_db']}")
    if float(res["gr_at_p20_db"]) > -5.0:
        raise AssertionError(f"Insufficient GR at +20 dBu: {res['gr_at_p20_db']}")


def _assert_ratio_band(ratio_label: str, res: dict[str, object], lo: float, hi: float) -> None:
    eff = float(res["eff_ratio_p5_to_p20"])
    if not (lo <= eff <= hi):
        raise AssertionError(f"{ratio_label} effective ratio {eff:.4f} outside [{lo}, {hi}]")


def _assert_stereo_link_contract(res: dict[str, object]) -> None:
    if float(res["sym_diff_db"]) > 0.05:
        raise AssertionError(f"Symmetric stereo-link mismatch: {res['sym_diff_db']:.6f} dB > 0.05 dB")
    if float(res["asym_diff_db"]) > 0.05:
        raise AssertionError(f"Asymmetric stereo-link mismatch: {res['asym_diff_db']:.6f} dB > 0.05 dB")


class TestSSLGBusStaticHygiene(unittest.TestCase):
    def test_static_hygiene_provenance_and_zero_collisions(self) -> None:
        self.assertTrue(LIB_PATH.is_file(), f"Missing standalone kit model: {LIB_PATH}")
        size = LIB_PATH.stat().st_size
        self.assertGreater(size, 500, f"Model file suspiciously small: {size} B")
        self.assertLessEqual(size, 10_000, f"Model file exceeds 10 KB cap: {size} B")

        text = LIB_PATH.read_text(encoding="utf-8")
        self.assertIn("PROVENANCE: MODEL_BEHAVIORAL_FEEDFORWARD", text)
        for tok in FORBIDDEN_TOKENS:
            self.assertNotIn(tok, text, f"Forbidden token '{tok}' found in {LIB_PATH.name}")

        lines = text.splitlines()
        sub_syms = _extract_symbols(text)
        self.assertIn("SSL_GBUS_CLOSED_LOOP", sub_syms)
        kind, sub_idx = sub_syms["SSL_GBUS_CLOSED_LOOP"]
        self.assertEqual(kind, "SUBCKT")

        window = "\n".join(lines[max(0, sub_idx - 12) : sub_idx])
        self.assertRegex(
            window,
            re.compile(r"^\s*\*\s*gmk:.*\bsrc=", re.IGNORECASE | re.MULTILINE),
            "Missing '* gmk: ... src=...' provenance header within 12 lines above .subckt SSL_GBUS_CLOSED_LOOP",
        )

        std_syms = _extract_symbols(STD_LIB.read_text(encoding="utf-8"))
        promoted_syms = _extract_symbols(PROMOTED_LIB.read_text(encoding="utf-8"))
        coll_std = sorted(set(sub_syms) & set(std_syms))
        coll_promoted = sorted(set(sub_syms) & set(promoted_syms))
        self.assertEqual(coll_std, [], f"Symbol collision(s) with audio_std.lib: {coll_std}")
        self.assertEqual(coll_promoted, [], f"Symbol collision(s) with audio_promoted_rd.lib: {coll_promoted}")


@unittest.skipUnless(NGSPICE, "ngspice binary not found on PATH")
class TestSSLGBusLiveNgspice(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lib_text = LIB_PATH.read_text(encoding="utf-8")

    def test_live_ngspice_ratio_parity_and_monotonic_gr(self) -> None:
        r2 = _run_ratio_sweep(self.lib_text, 2.0)
        r4 = _run_ratio_sweep(self.lib_text, 4.0)
        r10 = _run_ratio_sweep(self.lib_text, 10.0)

        for res in (r2, r4, r10):
            _assert_single_ratio_monotonic_compress(res)

        gr2 = float(r2["gr_at_p20_db"])
        gr4 = float(r4["gr_at_p20_db"])
        gr10 = float(r10["gr_at_p20_db"])
        self.assertTrue(
            gr10 < gr4 < gr2 < -5.0,
            f"Ratio GR ordering broken at +20 dBu: 10:1={gr10:.4f}, 4:1={gr4:.4f}, 2:1={gr2:.4f}",
        )
        _assert_ratio_band("2:1", r2, 1.85, 2.15)
        _assert_ratio_band("4:1", r4, 3.70, 4.30)
        _assert_ratio_band("10:1", r10, 8.50, 11.00)

    def test_live_ngspice_stereo_link_and_bypass(self) -> None:
        link = _run_stereo_link_check(self.lib_text, link_en=1.0)
        _assert_stereo_link_contract(link)
        asym = link["asym"]
        assert isinstance(asym, dict)
        self.assertLess(float(asym["gr_l_db"]), -1.0)

        byp = _run_op_point(self.lib_text, 15.0, 15.0, ratio_sel=10.0, bypass=1)
        self.assertLessEqual(abs(byp["gr_l_db"]), 0.01)
        self.assertLessEqual(abs(byp["gr_r_db"]), 0.01)
        self.assertLessEqual(abs(byp["ec_v"]), 1e-4)

    def test_live_ngspice_attack_release_timing(self) -> None:
        fast = _run_transient_preset(self.lib_text, "fast", 8200.0, 180000.0)
        slow = _run_transient_preset(self.lib_text, "slow", 82000.0, 560000.0)
        for row in (fast, slow):
            for key in ("atk_tau63_ms", "rel_tau63_ms"):
                val = row[key]
                self.assertIsNotNone(val, f"Missing {key} in {row}")
                assert val is not None
                self.assertTrue(math.isfinite(val))
                self.assertGreater(val, 0.0)
            self.assertAlmostEqual(
                row["atk_tau63_ms"], row["rc_atk_ms"], delta=0.05 * row["rc_atk_ms"]
            )
            self.assertAlmostEqual(
                row["rel_tau63_ms"], row["rc_rel_ms"], delta=0.05 * row["rc_rel_ms"]
            )
        assert fast["atk_tau63_ms"] is not None and slow["atk_tau63_ms"] is not None
        assert fast["rel_tau63_ms"] is not None and slow["rel_tau63_ms"] is not None
        self.assertLess(fast["atk_tau63_ms"], slow["atk_tau63_ms"])
        self.assertLess(fast["rel_tau63_ms"], slow["rel_tau63_ms"])

    def test_mutation_kill_vca_polarity(self) -> None:
        mut = _run_ratio_sweep(self.lib_text, 4.0, vca_pol=-1.0)
        with self.assertRaises(AssertionError):
            _assert_single_ratio_monotonic_compress(mut)

    def test_mutation_kill_unlinked_stereo(self) -> None:
        mut = _run_stereo_link_check(self.lib_text, link_en=0.0)
        with self.assertRaises(AssertionError):
            _assert_stereo_link_contract(mut)

    def test_mutation_kill_ratio_slope(self) -> None:
        mut = _run_ratio_sweep(self.lib_text, 4.0, ratio_mult=0.5)
        with self.assertRaises(AssertionError):
            _assert_ratio_band("4:1", mut, 3.70, 4.30)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
