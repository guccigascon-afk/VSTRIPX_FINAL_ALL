#!/usr/bin/env python3
"""Unit tests for pure-stdlib helpers in gmk.ospick (K48).

Covers CLI parsing, level conversion, timeout/subprocess wrappers, save-path
hashing, knob expansion, bisection, checkpoint validation, CPU parsing, and
Pareto-front selection/formatting without requiring numpy, ngspice, or a C++
compiler.
"""
import json
import math
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import ospick  # noqa: E402


class TestNums(unittest.TestCase):
    def test_parses_many_and_single(self):
        self.assertEqual(ospick._nums("-18, 0, 6.5", "--dbfs"), [-18.0, 0.0, 6.5])
        self.assertEqual(ospick._nums("3.5", "--nmr-limit", many=False), 3.5)

    def test_rejects_malformed_and_non_finite(self):
        for text, many in (
            ("abc", True),
            ("-18,bad", True),
            ("1,2", False),
            ("nan", True),
            ("inf", True),
            ("-inf", False),
        ):
            with self.subTest(text=text, many=many):
                with self.assertRaises(SystemExit) as ctx:
                    ospick._nums(text, "--flag", many=many)
                self.assertIn("FAIL os-pick --flag", str(ctx.exception))


class TestDbfsToDbu(unittest.TestCase):
    def test_converts_with_and_without_gain(self):
        # 1 Vpk sine is 1/sqrt(2) Vrms = -0.79 dBu (DBU_PK).
        self.assertEqual(ospick.dbfs_to_dbu([0.0, -18.0], 1.0), [-0.79, -18.79])
        self.assertEqual(
            ospick.dbfs_to_dbu([0.0, -12.0], 1.0, input_gain_db=6.0),
            [5.21, -6.79],
        )
        self.assertEqual(ospick.dbfs_to_dbu([], 2.0), [])

    def test_scales_with_vin(self):
        at_1v = ospick.dbfs_to_dbu([0.0], 1.0)[0]
        at_2v = ospick.dbfs_to_dbu([0.0], 2.0)[0]
        self.assertAlmostEqual(at_2v - at_1v, 6.02, places=2)

    def test_rejects_non_positive_or_non_finite_vin(self):
        for bad in (0, -1.0, float("nan"), float("inf"), float("-inf")):
            with self.subTest(vin=bad):
                with self.assertRaises(ValueError):
                    ospick.dbfs_to_dbu([0.0], bad)


class TestTimeoutAndRunStep(unittest.TestCase):
    def setUp(self):
        self._orig_env = os.environ.copy()

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._orig_env)

    def test_default_and_env_override(self):
        os.environ.pop("GMK_OSPICK_TIMEOUT", None)
        self.assertEqual(ospick._resolve_step_timeout(), 300)
        os.environ["GMK_OSPICK_TIMEOUT"] = "45"
        self.assertEqual(ospick._resolve_step_timeout(), 45)
        self.assertEqual(ospick._resolve_step_timeout("12"), 12)
        self.assertEqual(ospick._resolve_step_timeout(7), 7)

    def test_rejects_invalid_timeout_values(self):
        for bad in ("abc", "1.5", "0", "-5", 0, -1, []):
            with self.subTest(raw=bad):
                with self.assertRaises(SystemExit) as ctx:
                    ospick._resolve_step_timeout(bad)
                self.assertIn("--step-timeout", str(ctx.exception))

    def test_rejects_invalid_env_timeout(self):
        os.environ["GMK_OSPICK_TIMEOUT"] = "0"
        with self.assertRaises(SystemExit):
            ospick._resolve_step_timeout()

    def test_run_step_forwards_and_converts_timeout(self):
        sentinel = object()
        with mock.patch.object(subprocess, "run", return_value=sentinel) as mrun:
            got = ospick._run_step(["echo", "hi"], 9, capture_output=True)
        self.assertIs(got, sentinel)
        mrun.assert_called_once_with(["echo", "hi"], timeout=9, capture_output=True)

        exc = subprocess.TimeoutExpired(cmd=["/usr/bin/tool"], timeout=5)
        with mock.patch.object(subprocess, "run", side_effect=exc):
            with self.assertRaises(SystemExit) as ctx:
                ospick._run_step(["/usr/bin/tool", "--arg"], 5)
        self.assertIn("timed out after 5s: tool", str(ctx.exception))

        with mock.patch.object(subprocess, "run", side_effect=exc):
            with self.assertRaises(SystemExit) as ctx:
                ospick._run_step([], 5)
        self.assertIn("timed out after 5s: command", str(ctx.exception))


class TestSavePath(unittest.TestCase):
    def test_explicit_save_flag_both_forms(self):
        self.assertEqual(ospick._save_path(["a.net", "--save", "out/x.txt"]), "out/x.txt")
        self.assertEqual(ospick._save_path(["a.net", "--save=out/y.txt"]), "out/y.txt")

    def test_hash_invariance_and_sensitivity(self):
        base = ["ckt.net", "--in", "IN", "--out", "OUT", "--set", "P1=1.0,SW1=HI"]
        reordered = ["ckt.net", "--in", "IN", "--out", "OUT", "--set", "SW1=HI,P1=1"]
        p1 = ospick._save_path(base)
        p2 = ospick._save_path(reordered)
        self.assertEqual(p1, p2)
        self.assertTrue(p1.startswith(os.path.join("evidence", "os_pick_ckt_IN_OUT_")))
        self.assertTrue(p1.endswith(".txt"))

        # Different temperature changes the hash; default 27 matches omitted.
        p_t27 = ospick._save_path([*base, "--temp", "27"])
        p_t50 = ospick._save_path([*base, "--temp", "50"])
        self.assertEqual(p1, p_t27)
        self.assertNotEqual(p1, p_t50)

    def test_config_single_vs_multiple_and_sanitization(self):
        single_cfg = ["ckt.net", "--in", "IN+", "--out", "OUT", "--config", "A=P1=0.5"]
        as_set = ["ckt.net", "--in", "IN+", "--out", "OUT", "--set", "P1=0.5"]
        self.assertEqual(ospick._save_path(single_cfg), ospick._save_path(as_set))
        self.assertIn("INp", ospick._save_path(single_cfg))

        multi = ["ckt.net", "--in", "IN", "--out", "OUT", "--config", "B=SW=2;A=SW=1"]
        pm = ospick._save_path(multi)
        self.assertIn("A-B", pm)


class TestKnobPositions(unittest.TestCase):
    def test_empty_pots_or_already_full(self):
        self.assertEqual(ospick._knob_positions("SW1=HI", []), ["SW1=HI"])
        self.assertEqual(ospick._knob_positions("P1=1,SW1=HI", ["P1"]), ["P1=1,SW1=HI"])

    def test_expands_single_and_dual_pots(self):
        pos = ospick._knob_positions("SW1=HI,P1=0.25", ["P1A", "P1B", "P2"])
        self.assertEqual(len(pos), 2)
        self.assertEqual(pos[0], "SW1=HI,P1=0.25")
        self.assertEqual(pos[1], "SW1=HI,P1=1,P2=1")

    def test_wildcard_pot_setting_replaced(self):
        pos = ospick._knob_positions("P*=0.1,SW=1", ["P1", "P2"])
        self.assertEqual(pos, ["P*=0.1,SW=1", "SW=1,P1=1,P2=1"])


class TestLevelLimits(unittest.TestCase):
    def test_bisects_between_pass_and_fail(self):
        tested = {2: {-18.0: True, 0.0: False}}
        calls = []

        def judge(lev, oss):
            calls.append((lev, tuple(oss)))
            # True limit is -6.0 dBFS.
            return {v: lev <= -6.0 for v in oss}

        lim = ospick.level_limits(tested, judge, runs=6)
        lo, hi = lim[2]
        self.assertIsNotNone(lo)
        self.assertLessEqual(lo, -6.0)
        self.assertGreater(hi, -6.0)
        self.assertLessEqual(hi - lo, 1.0)
        self.assertLessEqual(len(calls), 6)

    def test_steps_down_and_stops_when_linear(self):
        tested = {2: {-12.0: False}}
        calls = []

        def judge(lev, oss):
            calls.append(lev)
            return {v: False for v in oss}

        lim = ospick.level_limits(tested, judge, runs=6, linear=lambda lev: lev <= -24.0)
        self.assertEqual(calls, [-24.0])
        self.assertEqual(lim[2], (None, -24.0))

    def test_respects_run_budget_and_shared_judge(self):
        tested = {2: {-20.0: True, 0.0: False}, 4: {-20.0: True, 0.0: False}}
        calls = []

        def judge(lev, oss):
            calls.append((lev, list(oss)))
            return {v: lev <= -10.0 for v in oss}

        lim = ospick.level_limits(tested, judge, runs=2)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][1], [2, 4])
        self.assertEqual(lim[2], (-10.0, -5.0))
        self.assertEqual(lim[4], (-10.0, -5.0))


class TestWithout(unittest.TestCase):
    def test_strips_both_flag_forms(self):
        argv = [
            "ckt.net",
            "--set",
            "P1=0.5",
            "--save=evidence/a.txt",
            "--os-list",
            "2,4",
            "--strict",
            "--set",
            "P2=1",
            "--checkpoint",
        ]
        got = ospick._without(argv, "--set", "--save", "--checkpoint")
        self.assertEqual(got, ["ckt.net", "--os-list", "2,4", "--strict"])


class TestCheckpoint(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="gmk_ckpt_test_")
        self.addCleanup(self._td.cleanup)
        self.dir = pathlib.Path(self._td.name)

    def test_missing_or_empty_path(self):
        self.assertEqual(ospick._ckpt_load("", "k"), {})
        self.assertEqual(ospick._ckpt_load(str(self.dir / "none.json"), "k"), {})

    def test_save_and_load_roundtrip_and_key_mismatch(self):
        path = self.dir / "nested" / "ckpt.json"
        data = {
            "A": {"best": 4, "ok": {"2": False, "4": True}},
            "B": {"best": None, "ok": {"2": False}},
        }
        ospick._ckpt_save(str(path), "key-1", data)
        self.assertTrue(path.is_file())
        self.assertEqual(ospick._ckpt_load(str(path), "key-1"), data)
        self.assertEqual(ospick._ckpt_load(str(path), "wrong-key"), {})

    def test_save_empty_path_and_oserror_are_noop(self):
        ospick._ckpt_save("", "k", {"A": {"best": 2, "ok": {}}})
        # Passing an existing directory triggers OSError on write_text.
        ospick._ckpt_save(str(self.dir), "k", {"A": {"best": 2, "ok": {}}})

    def test_drops_string_false_in_ok_mutant_kill(self):
        """Required mutant kill: ospick.py:430 (type(v) is bool)."""
        path = self.dir / "str_bool.json"
        payload = {"key": "k", "completed": {"A": {"best": 4, "ok": {"4": "false"}}}}
        path.write_text(json.dumps(payload), encoding="utf-8")
        self.assertEqual(ospick._ckpt_load(str(path), "k"), {})

    def test_drops_bool_best_and_malformed_entries_keeps_valid(self):
        path = self.dir / "mixed.json"
        payload = {
            "key": "k",
            "completed": {
                "bool_true": {"best": True, "ok": {"4": True}},
                "bool_false": {"best": False, "ok": {"4": True}},
                "str_best": {"best": "4", "ok": {"4": True}},
                "nondigit_ok": {"best": 4, "ok": {"4x": True}},
                "ok_not_dict": {"best": 4, "ok": [True]},
                "missing_best": {"ok": {"4": True}},
                "good": {"best": 8, "ok": {"4": False, "8": True}},
            },
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
        self.assertEqual(
            ospick._ckpt_load(str(path), "k"),
            {"good": {"best": 8, "ok": {"4": False, "8": True}}},
        )

    def test_corrupt_json_returns_empty(self):
        path = self.dir / "bad.json"
        path.write_text("{not valid json", encoding="utf-8")
        self.assertEqual(ospick._ckpt_load(str(path), "k"), {})


class TestParseCpuAndPareto(unittest.TestCase):
    def test_parse_cpu_pct(self):
        self.assertEqual(ospick._parse_cpu_pct(12.5), 12.5)
        self.assertEqual(ospick._parse_cpu_pct("7.25"), 7.25)
        for bad in (None, "n/a", float("nan"), float("inf"), float("-inf"), object()):
            with self.subTest(cpu=bad):
                self.assertEqual(ospick._parse_cpu_pct(bad), float("inf"))

    def test_pareto_filters_non_finite_nmr_mutant_kill(self):
        """Required mutant kill: ospick.py:516 (NaN/inf nmr_db excluded)."""
        cands = [
            {"osf": 2, "cpu": 10.0, "nmr_db": float("nan"), "ok": True},
            {"osf": 4, "cpu": 12.0, "nmr_db": float("inf"), "ok": False},
            {"osf": 6, "cpu": 14.0, "nmr_db": float("-inf"), "ok": True},
        ]
        self.assertEqual(ospick.pareto_front(cands), [])

        mixed = [*cands, {"osf": 8, "cpu": 20.0, "nmr_db": -5.0, "ok": True}]
        self.assertEqual([c["osf"] for c in ospick.pareto_front(mixed)], [8])

    def test_pareto_front_dominance_and_sorting(self):
        cands = [
            {"osf": 2, "cpu": 10.0, "nmr_db": 3.0, "ok": False},
            {"osf": 4, "cpu": 10.0, "nmr_db": 5.0, "ok": False},   # dominated by osf=2
            {"osf": 4, "cpu": 18.0, "nmr_db": -2.0, "ok": True},
            {"osf": 8, "cpu": 30.0, "nmr_db": -1.0, "ok": True},   # dominated by osf=4
            {"osf": 6, "cpu": 25.0, "nmr_db": -6.0, "ok": True},
        ]
        front = ospick.pareto_front(cands)
        self.assertEqual([c["osf"] for c in front], [2, 4, 6])

    def test_pareto_ties_sorted_by_osf(self):
        cands = [
            {"osf": 8, "cpu": 10.0, "nmr_db": -1.0, "ok": True},
            {"osf": 4, "cpu": 10.0, "nmr_db": -1.0, "ok": True},
        ]
        self.assertEqual([c["osf"] for c in ospick.pareto_front(cands)], [4, 8])

    def test_format_pareto(self):
        self.assertEqual(ospick._format_pareto([]), "")
        cands = [
            {"osf": 2, "cpu": 10.5, "nmr_db": 2.34, "ok": False},
            {"osf": 4, "cpu": "19.0", "nmr_db": -3.21, "ok": True, "lin": "D3"},
        ]
        self.assertEqual(
            ospick._format_pareto(cands),
            "# pareto: 2x nmr=2.3dB cpu=10.50% over | 4x(D3) nmr=-3.2dB cpu=19.0% PASS",
        )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
