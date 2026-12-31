"""Unit tests for pure helpers in gmk.dk.common (no dk_engine or external binaries)."""
import math
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk.dk import common  # noqa: E402


class _FakeModel:
    def __init__(self, rows):
        self._rows = rows

    def grid_bias(self):
        return self._rows


class TestConstantsAndCurves(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(common.DK_TAU, 100.0)
        self.assertEqual(common.GRID_BIAS_LIM, 0.010)

    def test_per_auto_explicit_overrides(self):
        self.assertEqual(common.per_auto(50, 12), 12)
        self.assertEqual(common.per_auto(1000, 5), 5)
        self.assertEqual(common.per_auto(10, 1), 1)

    def test_per_auto_thresholds(self):
        self.assertEqual(common.per_auto(200, "auto"), 30)
        self.assertEqual(common.per_auto(1000, "auto"), 30)
        self.assertEqual(common.per_auto(10, "auto"), 30)
        self.assertEqual(common.per_auto(20, "auto"), 30)
        self.assertEqual(common.per_auto(21, "auto"), 32)
        self.assertEqual(common.per_auto(50, "auto"), 75)
        self.assertEqual(common.per_auto(100, "auto"), 150)
        self.assertEqual(common.per_auto(199, "auto"), 299)

    def test_thd_pct(self):
        self.assertEqual(common.thd_pct([]), 0.0)
        self.assertAlmostEqual(common.thd_pct([0.0]), 100.0, places=9)
        self.assertAlmostEqual(common.thd_pct([-20.0]), 10.0, places=9)
        self.assertAlmostEqual(common.thd_pct([-40.0]), 1.0, places=9)
        self.assertAlmostEqual(common.thd_pct([-20.0, -20.0]), 100.0 * math.sqrt(0.02), places=9)
        expected = 100.0 * math.sqrt(10 ** -0.6 + 10 ** -1.2 + 10 ** -1.8)
        self.assertAlmostEqual(common.thd_pct([-6.0, -12.0, -18.0]), expected, places=9)


class TestDeviceParams(unittest.TestCase):
    def test_mosfet_params_no_body_effect(self):
        base = {"KP": 1e-3, "VTO": 2.0, "LAMBDA": 0.02}
        self.assertEqual(common.mosfet_params(base), [1e-3, 2.0, 0.02, 0.0, 1.0])
        with_bd = {**base, "IS_BD": 1e-12, "N_BD": 1.5, "GAMMA": 0.0, "PHI": 0.7}
        self.assertEqual(common.mosfet_params(with_bd), [1e-3, 2.0, 0.02, 1e-12, 1.5])

    def test_mosfet_params_with_body_effect(self):
        p = {
            "KP": 2e-3,
            "VTO": 1.5,
            "LAMBDA": 0.01,
            "IS_BD": 2e-12,
            "N_BD": 1.2,
            "GAMMA": 0.4,
            "PHI": 0.65,
        }
        self.assertEqual(common.mosfet_params(p), [2e-3, 1.5, 0.01, 2e-12, 1.2, 0.4, 0.65])

    def test_pentode_params_gg_off_and_on(self):
        p = {
            "MU": 100.0,
            "EX": 1.4,
            "KG1": 1060.0,
            "KG2": 4500.0,
            "KP": 600.0,
            "KVB": 300.0,
            "ISG": 1e-9,
            "NG": 1.5,
            "GG": 0.0,
            "XI": 0.3,
            "CG": 0.1,
        }
        off = common.pentode_params(p)
        self.assertEqual(len(off), 8)
        self.assertEqual(off, [100.0, 1.4, 1060.0, 4500.0, 600.0, 300.0, 1e-9, 1.5])

        on = common.pentode_params({**p, "GG": 1e-4})
        self.assertEqual(len(on), 11)
        self.assertEqual(on[-3:], [1e-4, 0.3, 0.1])

    def test_pentode_params_negative_gg_stays_off(self):
        p = {
            "MU": 20.0, "EX": 1.3, "KG1": 500.0, "KG2": 1000.0,
            "KP": 300.0, "KVB": 100.0, "ISG": 1e-10, "NG": 1.0, "GG": -1.0,
        }
        self.assertEqual(len(common.pentode_params(p)), 8)

    def test_core_params_chan_and_sat(self):
        chan = {
            "BS": 1.2, "BR": 0.4, "HC": 25.0, "AREA": 1e-4,
            "LPATH": 0.05, "LGAP": 1e-4, "TURNS": 400.0, "KMIN": 0.01, "LM": 0.8,
        }
        kind, vals = common.core_params(chan)
        self.assertEqual(kind, 12)
        self.assertEqual(vals, [1.2, 0.4, 25.0, 1e-4, 0.05, 1e-4, 400.0, 0.01, 0.8])

        kind2, vals2 = common.core_params({"LS": 1e-3, "LM": 2.5})
        self.assertEqual(kind2, 2)
        self.assertEqual(vals2, [1e-3, 2.5, 0.0, 0.0, 0.0])

        kind3, vals3 = common.core_params({"LS": 1e-3, "LM": 2.5, "HYST": 0.15})
        self.assertEqual(kind3, 2)
        self.assertEqual(vals3, [1e-3, 2.5, 0.0, 0.15, 0.0])


class TestTemperature(unittest.TestCase):
    def test_defaults_and_valid(self):
        self.assertEqual(common.temperature({}), 27.0)
        self.assertEqual(common.temperature({"--temp": None}), 27.0)
        self.assertEqual(common.temperature({"--temp": ""}), 27.0)
        self.assertEqual(common.temperature({"--temp": "0"}), 0.0)
        self.assertEqual(common.temperature({"--temp": 25}), 25.0)
        self.assertEqual(common.temperature({"--temp": "-10.5"}), -10.5)
        self.assertAlmostEqual(common.temperature({"--temp": "-273.14"}), -273.14, places=9)

    def test_absolute_zero_and_below_rejected(self):
        for bad in ("-273.15", -273.15, "-273.16", "-300"):
            with self.subTest(temp=bad):
                with self.assertRaises(SystemExit) as cm:
                    common.temperature({"--temp": bad})
                self.assertIn("FAIL --temp", str(cm.exception))

    def test_non_finite_and_invalid_rejected(self):
        for bad in ("nan", float("nan"), "inf", "-inf", float("inf"), float("-inf"), "abc"):
            with self.subTest(temp=bad):
                with self.assertRaises(SystemExit) as cm:
                    common.temperature({"--temp": bad})
                self.assertIn("FAIL --temp", str(cm.exception))


class TestGridBias(unittest.TestCase):
    def test_grid_bias_errors_filtering(self):
        self.assertEqual(common.grid_bias_errors(_FakeModel(None), lambda n: 0), [])
        self.assertEqual(common.grid_bias_errors(_FakeModel([]), lambda n: 0), [])

        rows = [
            ({"ref": "V1", "n": {"G": "G1"}, "p": {"ISG": 1e-9}, "card": "12AX7"}, [1.0], [1.0]),
            ({"ref": "V2", "n": {"G": "G2"}, "p": {"ISG": 1e-9}, "card": "12AX7"}, [0.010], [0.0]),
            ({"ref": "V3", "n": {"G": "G3"}, "p": {"ISG": 2e-9}, "card": "12AT7"}, [0.015], [0.0]),
            ({"ref": "V4", "n": {"G": "GND"}, "p": {"ISG": 1e-6}, "card": "12AU7"}, [5.0], [0.0]),
            ({"ref": "V5", "n": {"G": "G5"}, "p": {"ISG": 3e-9}}, [0.0], None),
        ]
        idx = {"G1": 0, "G2": 0, "G3": 0, "GND": -1, "G5": 0}
        errs = common.grid_bias_errors(_FakeModel(rows), lambda n: idx[n])
        self.assertEqual(len(errs), 2)
        self.assertEqual(errs[0][0], "V3")
        self.assertEqual(errs[0][1], "G3")
        self.assertAlmostEqual(errs[0][2], 0.015, places=9)
        self.assertEqual(errs[0][3], 2e-9)
        self.assertEqual(errs[0][4], "12AT7")
        self.assertEqual(errs[1], ("V5", "G5", None, 3e-9, "?"))

    def test_grid_bias_warn_dedup_and_escalation(self):
        seen = {}
        self.assertEqual(common.grid_bias_warn({"grid_bias": []}, seen), "")
        self.assertEqual(seen, {})

        w1 = common.grid_bias_warn({"grid_bias": [("V1", "G1", 0.025, 1e-9, "12AX7")]}, seen)
        self.assertIn("WARN tube grid bias is false", w1)
        self.assertIn("V1 v(G1) +0.025 V", w1)
        self.assertEqual(seen, {"V1": 0.025})

        # Within GRID_BIAS_LIM (+0.010) of previous error -> suppressed.
        w2 = common.grid_bias_warn({"grid_bias": [("V1", "G1", 0.035, 1e-9, "12AX7")]}, seen)
        self.assertEqual(w2, "")

        # Worse by more than GRID_BIAS_LIM -> reported again.
        w3 = common.grid_bias_warn({"grid_bias": [("V1", "G1", -0.040, 1e-9, "12AX7")]}, seen)
        self.assertIn("V1 v(G1) -0.040 V", w3)
        self.assertEqual(seen["V1"], -0.040)

        # None error path and fallback to model.grid_bias().
        rows = [({"ref": "V2", "n": {"G": "G2"}, "p": {"ISG": 5e-9}, "card": "EF86"}, [0.0], None)]
        S = {"grid_bias": None, "model": _FakeModel(rows), "ix": lambda n: 0}
        w4 = common.grid_bias_warn(S, seen)
        self.assertIn("not known (no operating point without that current)", w4)
        self.assertIn("V2 v(G2)", w4)


class TestMergeCfgsSet(unittest.TestCase):
    def test_empty_inputs(self):
        self.assertEqual(common._merge_cfgs_set("", ""), "MAIN=")
        self.assertEqual(common._merge_cfgs_set(None, None), "MAIN=")
        self.assertEqual(common._merge_cfgs_set("", "P1=0.5"), "MAIN=P1=0.5")
        self.assertEqual(common._merge_cfgs_set("A=P1=1", ""), "A=P1=1")
        self.assertEqual(common._merge_cfgs_set("A=P1=1", "noequals"), "A=P1=1")

    def test_merge_preserves_per_config_overrides(self):
        got = common._merge_cfgs_set("A=P1=1;B=P2=0.2;C", "P1=0.5, P2=0.8, SW=HI")
        self.assertEqual(
            got,
            "A=P1=1,P2=0.8,SW=HI;B=P2=0.2,P1=0.5,SW=HI;C=P1=0.5,P2=0.8,SW=HI",
        )

    def test_skips_empty_segments(self):
        got = common._merge_cfgs_set("A=P1=1;;B=;", "P2=0.3")
        self.assertEqual(got, "A=P1=1,P2=0.3;B=P2=0.3")


class TestPotsLive(unittest.TestCase):
    def test_zero_and_exact_limit_allowed(self):
        self.assertIsNone(common.pots_live("EMPTY", []))
        self.assertIsNone(common.pots_live("LIMIT", [None] * 32))

    def test_above_limit_exits(self):
        for count in (33, 40):
            with self.subTest(count=count):
                with self.assertRaises(SystemExit) as cm:
                    common.pots_live("BIG", [None] * count)
                self.assertIn(f"FAIL {count} pot elements in config BIG", str(cm.exception))


class TestPotSkew(unittest.TestCase):
    def test_tapers_and_filters(self):
        net = (
            "R1 R 1k 1=IN 2=A\n"
            "P1 POT 10kA HI=A W=OUT LO=0V\n"
            "P2 POT 10kC HI=A W=OUT LO=0V\n"
            "P3 POT 10kB HI=A W=OUT LO=0V\n"
            "P4A RHEOSTAT 50kA 1=A 2=OUT\n"
            ".section B2\n"
            "P5 POT 10kC HI=A W=OUT LO=0V\n"
        )
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "t.net")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(net)
            log_skew = math.log(0.5) / math.log(0.15)
            rev_skew = math.log(0.5) / math.log(0.85)
            self.assertAlmostEqual(common._pot_skew(path, None, "P1"), log_skew, places=9)
            self.assertAlmostEqual(common._pot_skew(path, None, "P2"), rev_skew, places=9)
            self.assertEqual(common._pot_skew(path, None, "P3"), 1.0)
            self.assertAlmostEqual(common._pot_skew(path, None, "P4"), log_skew, places=9)
            self.assertAlmostEqual(common._pot_skew(path, "B2", "P5"), rev_skew, places=9)
            self.assertEqual(common._pot_skew(path, "B1", "P5"), 1.0)
            self.assertEqual(common._pot_skew(path, None, "MISSING"), 1.0)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
