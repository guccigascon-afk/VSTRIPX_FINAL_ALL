"""Stdlib unit tests for gmk.ac (zero pytest, zero bare open())."""

import cmath
import contextlib
import io
import math
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

KIT_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = KIT_DIR / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import ac
from gmk.core import A0, GBW, REG_VREF, RW

try:
    import numpy  # noqa: F401
    _HAS_NUMPY = True
except ImportError:
    _HAS_NUMPY = False


def _write(path: Path, text: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return str(path)


class TestActiveNlAndSensTol(unittest.TestCase):
    def test_is_active_nl(self) -> None:
        for typ in (
            "NPN", "pnp", "NJF", "PJF", "BJT", "JFET",
            "MOSFET", "NMOS", "PMOS", "TRIODE", "PENTODE", "V", "TUBE",
            "D", "DIODE", "ZENER", "LED", "VCA", "OTA", "OPTO",
            "OPAMP", "OPAMP2", "OPA2134", " subckt ",
        ):
            with self.subTest(typ=typ):
                self.assertTrue(ac._is_active_nl(typ))
        for typ in ("R", "C", "L", "POT", "RHEOSTAT", "SWITCH", "XFMR", "BUSSED_RN", "", None):
            with self.subTest(typ=typ):
                self.assertFalse(ac._is_active_nl(typ))

    def test_sens_tol_valid(self) -> None:
        self.assertAlmostEqual(ac.sens_tol("1%"), 0.01)
        self.assertAlmostEqual(ac.sens_tol("0.05"), 0.05)
        self.assertAlmostEqual(ac.sens_tol("50%"), 0.5)
        self.assertAlmostEqual(ac.sens_tol("20%"), 0.2)

    def test_sens_tol_strict_bounds_mutant_kill(self) -> None:
        # Strict 0 < t < 1: endpoints 0 and 1 must raise SystemExit.
        for bad in ("0%", "0", "100%", "1", "-1%", "-0.1", "101%", "1.5", "abc", ""):
            with self.subTest(bad=bad):
                with self.assertRaises(SystemExit) as ctx:
                    ac.sens_tol(bad)
                self.assertIn("FAIL --sens", str(ctx.exception))


class TestElaborateAndOpPoles(unittest.TestCase):
    def test_elaborate_rcl_pot_rheo_switch_bussed_coil_reg_dg_xfmr(self) -> None:
        net_text = "\n".join([
            ".section MAIN",
            "R1 R 10k 1=IN 2=N1",
            "C1 C 10n 1=N1 2=0V",
            "L1 L 1m 1=N1 2=OUT",
            "P1 POT 10k HI=IN W=PW LO=0V",
            "RV1 RHEOSTAT 10k@2k 1=PW 2=N2",
            "RV2 TRIMMER 10k 1=N2 2=0V",
            "SW1 SWITCH - C=N1 HI=OUT LO=0V",
            "RN1 BUSSED_RN 4.7k COM=0V P1=N1 P2=N2",
            "H1 HEAD_COIL - 1=N2 2=0V",
            "U1 REG_ADJ - IN=V+ OUT=VR ADJ=ADJ",
            "S1 DG412 - 2=N1 3=N2 6=N2 7=0V",
            "T1 XFMR 2:1 P_TOP=IN P_BOTTOM=0V S_TOP=OUT S_BOTTOM=0V",
            "Q1 NPN 2N3904 C=N1 B=IN E=0V",
            "J1 CONN - 1=IN 2=0V",
            ".section OTHER",
            "R9 R 1k 1=X 2=Y",
        ]) + "\n"
        with tempfile.TemporaryDirectory() as td:
            net = _write(Path(td) / "test.net", net_text)
            el, open_, notes = ac.elaborate(
                net, "MAIN", {"P1": "0.25", "SW1": "HI", "S1": "1000"}, [], {"0V", "V+"}, fx=None
            )
            by_ref = {e[1]: e for e in el}
            self.assertEqual(by_ref["R1"], ("R", "R1", "IN", "N1", 10000.0))
            self.assertEqual(by_ref["C1"][0], "C")
            self.assertEqual(by_ref["L1"][0], "L")
            self.assertAlmostEqual(by_ref["P1.LO"][4], 2500.0)
            self.assertAlmostEqual(by_ref["P1.HI"][4], 7500.0)
            self.assertAlmostEqual(by_ref["RV1"][4], 2000.0)
            self.assertAlmostEqual(by_ref["RV2"][4], 5000.0)
            self.assertTrue(any("RV2 default 0.5" in n for n in notes))
            self.assertEqual(by_ref["SW1"], ("R", "SW1", "N1", "OUT", RW))
            self.assertIn("RN1.P1", by_ref)
            self.assertIn("H1.R", by_ref)
            self.assertIn("H1.L", by_ref)
            self.assertEqual(by_ref["U1"], ("REG", "U1", "V+", "VR", "ADJ", REG_VREF))
            self.assertEqual(by_ref["S1.CH1"][4], 25.0)
            self.assertNotIn("S1.CH2", by_ref)
            self.assertEqual(by_ref["T1"][0], "X")
            self.assertNotIn("R9", by_ref)
            self.assertIn("Q1 NPN", open_)

            # Coupled transformer branch (fx is not None)
            el_fx, _, _ = ac.elaborate(
                net, "MAIN", {"P1": "0.25", "SW1": "HI", "S1": "1000"}, ["Q1:B-C=1k"], {"0V", "V+"}, fx={}
            )
            by_ref_fx = {e[1]: e for e in el_fx}
            self.assertEqual(by_ref_fx["T1"][0], "XL")
            self.assertEqual(by_ref_fx["Q1:B-C=1k"][4], 1000.0)

    def test_elaborate_error_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad_pot = _write(Path(td) / "pot.net", "RV1 RHEOSTAT 10k@20k 1=IN 2=0V\n")
            with self.assertRaises(SystemExit):
                ac.elaborate(bad_pot, None, {}, [], {"0V"})

            bad_sw = _write(Path(td) / "sw.net", "SW1 SWITCH - C=IN HI=OUT LO=0V\n")
            with self.assertRaises(SystemExit):
                ac.elaborate(bad_sw, None, {"SW1": "UP"}, [], {"0V"})

            bad_dg = _write(Path(td) / "dg.net", "S1 DG412 - 2=IN 3=OUT\n")
            with self.assertRaises(SystemExit):
                ac.elaborate(bad_dg, None, {"S1": "102"}, [], {"0V"})

            ok_r = _write(Path(td) / "r.net", "R1 R 10k 1=IN 2=OUT\n")
            with self.assertRaises(SystemExit):
                ac.elaborate(ok_r, None, {"NOPE": "1"}, [], {"0V"})
            with self.assertRaises(SystemExit):
                ac.elaborate(ok_r, None, {}, ["R1:1-9"], {"0V"})
            with self.assertRaises(SystemExit):
                ac.elaborate(ok_r, None, {}, ["R1:1-2=notohm"], {"0V"})

            self.assertRaises(SystemExit, ac.elaborate, str(Path(td) / "missing.net"), None, {}, [], {"0V"})

    def test_op_poles(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = _write(Path(td) / "op.net", "U1 OPAMP1 NE5534 OUT=O INP=P INN=N\n")
            self.assertEqual(ac.op_poles(net, None, None), ({}, ""))
            with self.assertRaises(SystemExit):
                ac.op_poles(net, None, str(Path(td) / "nope.lib"))
            lib = _write(Path(td) / "m.lib", ".model NE5534 OPAMP(A0=50000 GBW=1e7)\n")
            fake_dk = types.SimpleNamespace(
                parse_models=lambda _p: {"NE5534": ("opamp", {"A0": 50000.0, "GBW": 1e7})}
            )
            with mock.patch.dict(sys.modules, {"dk_engine": fake_dk}):
                pole, txt = ac.op_poles(net, None, lib)
            self.assertEqual(pole, {"U1A": (50000.0, 1e7)})
            self.assertIn("U1 A0 50000 GBW 1e+07", txt)

            # Model without A0/GBW falls back to kit defaults.
            fake_dk_def = types.SimpleNamespace(parse_models=lambda _p: {"NE5534": ("opamp", {})})
            with mock.patch.dict(sys.modules, {"dk_engine": fake_dk_def}):
                pole_def, _ = ac.op_poles(net, None, lib)
            self.assertEqual(pole_def, {"U1A": (A0, GBW)})


class TestReachAndSignalPath(unittest.TestCase):
    def test_signal_path_directional_vs_undirected_reach_opamp(self) -> None:
        gnd = {"0V"}
        el = [("A", "U1", "OUT", "INP", "INN"), ("R", "R1", "IN", "INP", 1000.0)]

        # Forward: IN -> INP -> OUT works in both.
        self.assertEqual(ac.reach(el, ("IN", None), gnd), {"IN", "INP", "OUT", "INN"})
        f_fwd, p_fwd = ac.signal_path(el, ("IN", None), ("OUT", None), gnd)
        self.assertEqual(f_fwd, {"IN", "INP", "OUT"})
        self.assertEqual(p_fwd, {"IN", "INP", "OUT"})

        # Backward: OUT -> INP -> IN is reachable in undirected reach()
        # but BLOCKED in directional signal_path().
        self.assertIn("IN", ac.reach(el, ("OUT", None), gnd))
        f_rev, p_rev = ac.signal_path(el, ("OUT", None), ("IN", None), gnd)
        self.assertEqual(f_rev, {"OUT"})
        self.assertEqual(p_rev, set())

    def test_signal_path_directional_vs_undirected_reach_vca_and_ota(self) -> None:
        gnd = {"0V"}
        el_vca = [("VCA", "V1", "NI", "NO", "0V", 1e-4, 1e-3)]
        self.assertIn("NI", ac.reach(el_vca, ("NO", None), gnd))
        self.assertEqual(ac.signal_path(el_vca, ("NI", None), ("NO", None), gnd), ({"NI", "NO"}, {"NI", "NO"}))
        self.assertEqual(ac.signal_path(el_vca, ("NO", None), ("NI", None), gnd), ({"NO"}, set()))

        el_ota = [("OTA", "O1", "NP", "NM", "NO", "0V", 1e-3)]
        self.assertIn("NP", ac.reach(el_ota, ("NO", None), gnd))
        self.assertEqual(ac.signal_path(el_ota, ("NO", None), ("NP", None), gnd), ({"NO"}, set()))

    def test_signal_path_drops_opamp_driving_src_and_handles_xfmr_reg(self) -> None:
        gnd = {"0V"}
        el = [
            ("A", "U_SRC", "IN", "A_IN", "0V"),
            ("REG", "RG1", "IN", "MID", "ADJ", REG_VREF),
            ("X", "T1", [("MID", "0V", 1.0), ("OUT", "0V", 2.0)]),
        ]
        fset, pset = ac.signal_path(el, ("IN", None), ("OUT", None), gnd)
        self.assertEqual(fset, {"IN", "MID", "ADJ", "OUT"})
        self.assertEqual(pset, {"IN", "MID", "ADJ", "OUT"})


class TestSolveSensAndCli(unittest.TestCase):
    def test_solve_missing_node_raises_without_numpy(self) -> None:
        el = [("R", "R1", "IN", "OUT", 1000.0)]
        with self.assertRaises(SystemExit) as ctx:
            ac.solve(el, ("IN", None), ("MISSING", None), [1000.0], {"0V"})
        self.assertIn("FAIL node MISSING", str(ctx.exception))
        with self.assertRaises(SystemExit) as ctx2:
            ac.solve(el, ("NO_SRC", None), ("OUT", None), [1000.0], {"0V"})
        self.assertIn("FAIL node NO_SRC", str(ctx2.exception))

    def test_sens_table_formatting_and_ignore_cap(self) -> None:
        rows = [(10.0, "R1", 1000.0, [2.0, 0.5, 0.1], "FAIL")]
        for i in range(7):
            rows.append((0.01 * i, f"R{i+2}", 100.0, [0.01, 0.0, 0.0], "BỎ QUA"))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ac.sens_table(rows, "5%")
        out = buf.getvalue()
        self.assertIn("8 refs, 7 below \"ignore\"", out)
        self.assertIn("... 2 more below ignore:", out)

    @unittest.skipUnless(_HAS_NUMPY, "numpy not installed")
    def test_solve_divider_rc_opamp_vca_ota_reg_xfmr_and_singular(self) -> None:
        gnd = {"0V"}
        # 1:1 voltage divider -> 0.5 (-6.02 dB)
        div = [("R", "R1", "IN", "OUT", 1000.0), ("R", "R2", "OUT", "0V", 1000.0)]
        H, drop = ac.solve(div, ("IN", None), ("OUT", None), [100.0, 1000.0], gnd)
        self.assertEqual(drop, [])
        self.assertAlmostEqual(abs(H[0]), 0.5, places=6)

        # RC low-pass at f_c = 1 / (2*pi*R*C) -> -3.01 dB, -45 deg
        R, C = 1000.0, 1e-6
        fc = 1.0 / (2.0 * math.pi * R * C)
        rc = [("R", "R1", "IN", "OUT", R), ("C", "C1", "OUT", "0V", C)]
        H_rc, _ = ac.solve(rc, ("IN", None), ("OUT", None), [fc], gnd)
        self.assertAlmostEqual(abs(H_rc[0]), 1.0 / math.sqrt(2.0), places=4)
        self.assertAlmostEqual(math.degrees(cmath.phase(H_rc[0])), -45.0, places=2)

        # Inverting op-amp gain = -10, plus op-amp driving IN is dropped.
        inv = [
            ("A", "U_PRE", "IN", "P", "0V"),
            ("R", "R1", "IN", "SUM", 1000.0),
            ("R", "R2", "SUM", "OUT", 10000.0),
            ("A", "U1", "OUT", "0V", "SUM"),
        ]
        H_inv, drop_inv = ac.solve(inv, ("IN", None), ("OUT", None), [100.0], gnd, {"U1": (1e6, 1e8)})
        self.assertEqual(drop_inv, ["U_PRE"])
        self.assertAlmostEqual(H_inv[0].real, -10.0, places=2)

        # Ideal XFMR 1:2 step-up, coupled XL, REG, VCA, OTA smoke solves
        xf = [("X", "T1", [("IN", "0V", 1.0), ("OUT", "0V", 2.0)])]
        H_xf, _ = ac.solve(xf, ("IN", None), ("OUT", None), [1000.0], gnd)
        self.assertAlmostEqual(abs(H_xf[0]), 2.0, places=3)

        xl = [("XL", "T1", [("IN", "0V", 1.0, 1.0), ("OUT", "0V", 1.0, 1.0)], 0.99), ("R", "RL", "OUT", "0V", 1000.0)]
        H_xl, _ = ac.solve(xl, ("IN", None), ("OUT", None), [1000.0], gnd)
        self.assertGreater(abs(H_xl[0]), 0.9)

        reg = [("REG", "RG1", "IN", "OUT", "ADJ", REG_VREF), ("R", "R1", "ADJ", "IN", 10.0), ("R", "RL", "OUT", "0V", 100.0)]
        H_reg, _ = ac.solve(reg, ("IN", None), ("OUT", None), [1000.0], gnd)
        self.assertAlmostEqual(abs(H_reg[0]), 1.0, places=2)

        vca = [("VCA", "V1", "IN", "OUT", "0V", 1e-4, 1e-2), ("R", "RL", "OUT", "0V", 1000.0)]
        H_vca, _ = ac.solve(vca, ("IN", None), ("OUT", None), [1000.0], gnd)
        self.assertAlmostEqual(abs(H_vca[0]), 10.0, places=3)

        ota = [("OTA", "O1", "IN", "0V", "OUT", "0V", 1e-3), ("R", "RL", "OUT", "0V", 1000.0)]
        H_ota, _ = ac.solve(ota, ("IN", None), ("OUT", None), [1000.0], gnd)
        self.assertAlmostEqual(abs(H_ota[0]), 1.0, places=3)

        # Singular circuit: two op-amp outputs tied together to OUT
        sing = [("A", "U1", "OUT", "IN", "0V"), ("A", "U2", "OUT", "IN", "0V")]
        with self.assertRaises(SystemExit) as ctx:
            ac.solve(sing, ("IN", None), ("OUT", None), [1000.0], gnd)
        self.assertIn("FAIL singular circuit", str(ctx.exception))

    @unittest.skipUnless(_HAS_NUMPY, "numpy not installed")
    def test_sens_and_cmd_ac_paths(self) -> None:
        gnd = {"0V"}
        el = [
            ("R", "R1", "IN", "OUT", 1000.0),
            ("R", "R2", "OUT", "0V", 1000.0),
            ("R", "P1.LO", "OUT", "0V", 10000.0),
        ]
        freqs = [100.0, 1000.0, 10000.0]
        base = [-6.02] * 3
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ac.sens(el, ("IN", None), ("OUT", None), freqs, gnd, "10%", base)
        self.assertIn("2 refs", buf.getvalue())
        self.assertNotIn("P1.LO", buf.getvalue())

        with tempfile.TemporaryDirectory() as td:
            net = _write(Path(td) / "div.net", "R1 R 10k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\n")
            csv_path = str(Path(td) / "out.csv")
            buf2 = io.StringIO()
            with contextlib.redirect_stdout(buf2):
                ac.cmd_ac([net, "--in", "IN", "--out", "OUT", "--f", "100:10000:5", "--csv", csv_path])
            self.assertIn("=> ac OK:", buf2.getvalue())
            self.assertTrue(Path(csv_path).is_file())
            self.assertIn("f_hz,db,deg", Path(csv_path).read_text(encoding="utf-8"))

            # Missing required CLI args
            with self.assertRaises(SystemExit):
                ac.cmd_ac([net])

            # Unreachable --out
            disc = _write(Path(td) / "disc.net", "R1 R 10k 1=IN 2=A\nR2 R 10k 1=OUT 2=0V\n")
            with self.assertRaises(SystemExit) as ctx_u:
                ac.cmd_ac([disc, "--in", "IN", "--out", "OUT"])
            self.assertIn("not reached", str(ctx_u.exception))

            # Active/nonlinear OPEN part on signal path: exit 2 without --allow-open, OK with it.
            nl = _write(
                Path(td) / "nl.net",
                "R1 R 10k 1=IN 2=OUT\nQ1 NPN 2N3904 C=OUT B=IN E=0V\n",
            )
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx_nl:
                    ac.cmd_ac([nl, "--in", "IN", "--out", "OUT", "--f", "100:1000:3"])
            self.assertEqual(ctx_nl.exception.code, 2)

            buf3 = io.StringIO()
            with contextlib.redirect_stdout(buf3):
                ac.cmd_ac([nl, "--in", "IN", "--out", "OUT", "--f", "100:1000:3", "--allow-open"])
            self.assertIn("=> ac WARN:", buf3.getvalue())

    @unittest.skipUnless(_HAS_NUMPY, "numpy not installed")
    def test_sens_row_non_finite_fails_closed(self) -> None:
        freqs = [20.0, 1000.0, 20000.0]
        base = [0.0, 0.0, 0.0]
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad=bad):
                with self.assertRaises(SystemExit) as ctx:
                    ac.sens_row("R1", 1e3, freqs, base, [[0.0, bad, 0.0]])
                self.assertNotEqual(ctx.exception.code, 0)
                self.assertNotIn("GHI (xem os-pick)", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
