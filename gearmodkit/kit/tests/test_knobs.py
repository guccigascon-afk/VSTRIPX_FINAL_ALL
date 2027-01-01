#!/usr/bin/env python3
"""Stdlib unit tests for gmk.dk.knobs._loud and gmk.dk.knobs.knob_lines.

Usage: test_knobs.py [gmk.py]
"""
import cmath
import math
from pathlib import Path
import sys
import types
import unittest
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk.dk import knobs  # noqa: E402


class _FakeArr:
    """Minimal pure-stdlib 1-D array supporting knobs._loud operations."""

    def __init__(self, data):
        self._d = list(data)

    def __len__(self):
        return len(self._d)

    def __getitem__(self, idx):
        if isinstance(idx, slice):
            return _FakeArr(self._d[idx])
        return self._d[idx]

    def __mul__(self, other):
        if isinstance(other, _FakeArr):
            return _FakeArr([a * b for a, b in zip(self._d, other._d)])
        return _FakeArr([a * other for a in self._d])

    def __rmul__(self, other):
        return self.__mul__(other)

    def __truediv__(self, other):
        return _FakeArr([a / other for a in self._d])

    def __neg__(self):
        return _FakeArr([-a for a in self._d])

    def __lt__(self, other):
        return _FakeArr([a < other for a in self._d])

    def __matmul__(self, other):
        return sum(a * b for a, b in zip(self._d, other._d))


def _make_fake_numpy():
    mod = types.ModuleType("numpy")
    mod.arange = lambda n: _FakeArr(range(n))
    mod.where = lambda cond, x, y: _FakeArr([x if c else y for c in cond._d])
    mod.exp = lambda arr: _FakeArr([cmath.exp(v) for v in arr._d])
    mod.sin = lambda arr: _FakeArr([math.sin(v) for v in arr._d])
    return mod


class _FakeModel:
    def __init__(self, gain_fn=None, fail_delta=0, dc_ok=True):
        self.gain_fn = gain_fn or (lambda i, v: v)
        self.fail_delta = fail_delta
        self.dc_ok = dc_ok
        self.stats = {"fail": 2}
        self.fs = None
        self.last_in = None

    def set_fs(self, fs):
        self.fs = fs

    def run(self, x):
        self.last_in = x
        self.stats["fail"] += self.fail_delta
        return _FakeArr([self.gain_fn(i, v) for i, v in enumerate(x._d)])


class TestLoud(unittest.TestCase):
    def _run_loud(self, model, vin=1.0):
        with mock.patch.dict(sys.modules, {"numpy": _make_fake_numpy()}):
            return knobs._loud({"model": model}, vin)

    def test_loud_computes_three_segment_gains_and_envelope(self):
        def gain(i, v):
            if 48 <= i < 144:
                return 2.0 * v
            if 2400 <= i < 2880:
                return 0.5 * v
            if 3600 <= i < 4080:
                return 4.0 * v
            return v

        model = _FakeModel(gain_fn=gain)
        res = self._run_loud(model, vin=0.5)
        self.assertEqual(model.fs, 48000.0)
        self.assertEqual(len(model.last_in), 4080)
        self.assertAlmostEqual(model.last_in[2879], 0.5 * math.sin(2 * math.pi * 2879 / 48), places=12)
        self.assertAlmostEqual(model.last_in[2881], 0.005 * math.sin(2 * math.pi * 2881 / 48), places=12)
        self.assertIsNotNone(res)
        self.assertEqual(len(res), 3)
        self.assertAlmostEqual(res[0], 20.0 * math.log10(2.0), places=5)
        self.assertAlmostEqual(res[1], 20.0 * math.log10(0.5), places=5)
        self.assertAlmostEqual(res[2], 20.0 * math.log10(4.0), places=5)

    def test_loud_returns_none_on_solver_fail_increment(self):
        model = _FakeModel(fail_delta=1, dc_ok=True)
        self.assertIsNone(self._run_loud(model))

    def test_loud_returns_none_when_dc_not_ok(self):
        model = _FakeModel(fail_delta=0, dc_ok=False)
        self.assertIsNone(self._run_loud(model))


class TestKnobLines(unittest.TestCase):
    def _run(
        self,
        small_vals,
        loud_vals=None,
        rows=None,
        sets="",
        groups=("P1",),
        names=None,
        opt=None,
        devs=(),
    ):
        if rows is None:
            rows = {("M", "P1"): ("pot", "10k"), ("M", "R1"): ("R", "1k")}
        seen_sets = []
        seen_vins = []

        def fake_setup(net, o):
            seen_sets.append(o["--set"])
            self.assertEqual(o["--f"], "1000")
            self.assertEqual(o["--ppc"], "48")
            return {"devs": list(devs), "set": o["--set"]}

        def fake_loud(S, vin):
            seen_vins.append(vin)
            if callable(loud_vals):
                return loud_vals(S, vin)
            if isinstance(loud_vals, list):
                return loud_vals.pop(0)
            return loud_vals

        with mock.patch.object(knobs.audit_netlist, "read", return_value=(rows,)):
            with mock.patch("gmk.dk.setup.dk_setup", side_effect=fake_setup):
                with mock.patch.object(knobs, "_small", side_effect=small_vals):
                    with mock.patch.object(knobs, "_loud", side_effect=fake_loud) as m_loud:
                        out = list(knobs.knob_lines("x.net", opt or {}, sets, list(groups), names or {}))
        return out, seen_sets, seen_vins, m_loud

    def test_wildcard_set_preservation_and_priority(self):
        rows = {
            ("M", "P1"): ("POT", "10k"),
            ("M", "P1A"): ("POT", "10k"),
            ("M", "P2"): ("TRIMMER", "5k"),
            ("M", "P10"): ("RHEOSTAT", "1k"),
            ("M", "Q1"): ("SWITCH", "1"),
            ("M", "R1"): ("R", "100"),
        }
        vals = [[-6.0, -6.0, -6.0], [-3.0, -3.0, -3.0], [0.0, 0.0, 0.0]]
        lines, seen_sets, _, m_loud = self._run(
            vals,
            rows=rows,
            sets="P1=0.2,P1A=0.3,P*=0.4,P10=0.8,Q*=0.9,R1=0.1",
            groups=("P1",),
        )
        self.assertEqual(len(lines), 1)
        m_loud.assert_not_called()
        # P1=x comes first; P1/P1A removed; P* kept (matches P2/P10); P10/Q*/R1 preserved.
        self.assertEqual(seen_sets, [
            "P1=0,P*=0.4,P10=0.8,Q*=0.9,R1=0.1",
            "P1=0.5,P*=0.4,P10=0.8,Q*=0.9,R1=0.1",
            "P1=1,P*=0.4,P10=0.8,Q*=0.9,R1=0.1",
        ])

    def test_wildcard_only_matching_current_knob_is_dropped(self):
        rows = {("M", "Q1"): ("SWITCH", "1"), ("M", "Q1A"): ("SWITCH", "1"), ("M", "R1"): ("R", "10")}
        vals = [[-6.0, -6.0, -6.0], [-3.0, -3.0, -3.0], [0.0, 0.0, 0.0]]
        _, seen_sets, _, _ = self._run(vals, rows=rows, sets="Q*=0.7,R1=0.2", groups=("Q1",))
        self.assertEqual(seen_sets[0], "Q1=0,R1=0.2")
        self.assertEqual(seen_sets[1], "Q1=0.5,R1=0.2")
        self.assertEqual(seen_sets[2], "Q1=1,R1=0.2")

    def test_silent_small_signal_with_no_devs(self):
        v = [[knobs.FLOOR_DB] * 3] * 3
        lines, _, _, m_loud = self._run(v, devs=())
        m_loud.assert_not_called()
        self.assertEqual(
            lines,
            ["knob P1: nothing reaches the output in these settings, at any position: put the switches in --set or --config"],
        )

    def test_silent_small_signal_with_devs_and_unsolved_loud(self):
        v = [[knobs.FLOOR_DB] * 3] * 3
        lines, _, seen_vins, m_loud = self._run(v, loud_vals=[None, None], devs=("D1",), opt={"--vfs-in": "2.5"})
        self.assertEqual(m_loud.call_count, 2)
        self.assertEqual(seen_vins, [2.5, 2.5])
        self.assertEqual(
            lines,
            ["knob P1: nothing reaches the output in these settings, at any position and loud input was not solved: put the switches in --set or --config"],
        )

    def test_silent_small_signal_loud_still_at_floor(self):
        v = [[knobs.FLOOR_DB] * 3] * 3
        lines, _, seen_vins, _ = self._run(
            v,
            loud_vals=[[knobs.FLOOR_DB] * 3, [knobs.FLOOR_DB] * 3],
            devs=("D1",),
        )
        self.assertEqual(seen_vins, [1.0, 1.0])
        self.assertEqual(
            lines,
            ["knob P1: nothing reaches the output in these settings, at any position: put the switches in --set or --config"],
        )

    def test_silent_small_signal_rescued_by_loud(self):
        v = [[knobs.FLOOR_DB] * 3] * 3
        lines, _, _, _ = self._run(
            v,
            loud_vals=[[-10.0, -10.0, -10.0], [-4.0, -4.0, -4.0]],
            devs=("D1",),
        )
        self.assertEqual(len(lines), 1)
        self.assertIn("silent at small level, loud 1 kHz: start -10.0 -> -4.0, end -10.0 -> -4.0, 20 ms after -10.0 -> -4.0 dB", lines[0])
        self.assertTrue(lines[0].endswith("=> up is louder on loud input, comes back faster after a loud note"))

    def test_flat_small_signal_devs_empty_vs_loud_none_vs_solved(self):
        flat = [[0.0, 0.0, 0.0]] * 3
        lines_empty, _, _, m_empty = self._run(flat, devs=())
        m_empty.assert_not_called()
        self.assertEqual(
            lines_empty,
            ["knob P1: nothing moves at small level => no change: this knob is not in the signal path of these settings"],
        )
        lines_none, _, _, m_none = self._run(flat, loud_vals=[None, None], devs=("D1",))
        self.assertEqual(m_none.call_count, 2)
        self.assertEqual(
            lines_none,
            ["knob P1: nothing moves at small level => loud input was not solved: listen to it"],
        )
        lines_ok, _, _, _ = self._run(flat, loud_vals=[[0.0, 0.0, 0.0], [0.0, -3.0, 0.0]], devs=("D1",))
        self.assertIn("nothing moves at small level, loud 1 kHz: start 0.0 -> 0.0, end 0.0 -> -3.0, 20 ms after 0.0 -> 0.0 dB", lines_ok[0])
        self.assertTrue(lines_ok[0].endswith("=> up is quieter on loud input"))

    def test_small_signal_sign_reversal_and_small_end(self):
        # small = +1.0, end = -0.5 -> "but quieter on loud input"
        v_pos = [[0.0, 0.0, 0.0], [0.5, 0.5, 0.5], [1.0, 1.0, 1.0]]
        lines_q, _, _, _ = self._run(v_pos, loud_vals=[[0.0, 0.0, 0.0], [0.0, -0.5, 0.0]], devs=("D1",))
        self.assertIn("loud 1 kHz 0.0 -> -0.5 dB", lines_q[0])
        self.assertTrue(lines_q[0].endswith("at small level, but quieter on loud input"))

        # small = -1.0, end = +0.5 -> "but louder on loud input"
        v_neg = [[1.0, 1.0, 1.0], [0.5, 0.5, 0.5], [0.0, 0.0, 0.0]]
        lines_l, _, _, _ = self._run(v_neg, loud_vals=[[0.0, 0.0, 0.0], [0.0, 0.5, 0.0]], devs=("D1",))
        self.assertTrue(lines_l[0].endswith("at small level, but louder on loud input"))

        # small = +0.6, end = -0.05 (abs(end) < SAME_DB) -> numeric format
        v_sm = [[0.0, 0.0, 0.0], [0.3, 0.3, 0.3], [0.6, 0.6, 0.6]]
        lines_n, _, _, _ = self._run(v_sm, loud_vals=[[0.0, 0.0, 0.0], [0.0, -0.05, 0.0]], devs=("D1",))
        self.assertTrue(lines_n[0].endswith("at small level, -0.1 dB on loud input"))

        # abs(end - small) < HEARD_DB -> no loud suffix
        lines_skip, _, _, _ = self._run(v_pos, loud_vals=[[0.0, 0.0, 0.0], [0.0, 1.2, 0.0]], devs=("D1",))
        self.assertNotIn("loud 1 kHz", lines_skip[0])
        self.assertTrue(lines_skip[0].endswith("=> up is louder"))

    def test_mutant_kill_zero_small_uses_numeric_not_but_louder(self):
        # Kills knobs.py:88 mutant: `small * end < 0` -> `small * end <= 0`.
        # Bass moves 0 -> 1.0 (so say != ''), mids stays 0.0 -> 0.0 (small == 0.0), end == +1.0.
        v = [[0.0, 0.0, 0.0], [0.5, 0.0, 0.0], [1.0, 0.0, 0.0]]
        lines, _, _, _ = self._run(v, loud_vals=[[0.0, 0.0, 0.0], [0.0, 1.0, 0.0]], devs=("D1",))
        self.assertEqual(len(lines), 1)
        self.assertIn("+1.0 dB on loud input", lines[0])
        self.assertNotIn("but louder", lines[0])

    def test_mutant_kill_empty_exception_uses_type_name(self):
        # Kills knobs.py:90 mutant dropping `type(e).__name__` fallback.
        lines, _, _, _ = self._run(RuntimeError())
        self.assertEqual(lines, ["knob P1: not measured (RuntimeError)"])
        lines_exit, _, _, _ = self._run(SystemExit())
        self.assertEqual(lines_exit, ["knob P1: not measured (SystemExit)"])

    def test_exception_message_first_line_truncated_120(self):
        long_msg = "E" * 150 + "\nsecond line"
        lines, _, _, _ = self._run(ValueError(long_msg))
        self.assertEqual(lines, [f"knob P1: not measured ({'E' * 120})"])

    def test_non_finite_small_signal_fails_closed(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad=bad):
                v = [[0.0, bad, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
                lines, _, _, _ = self._run(v)
                self.assertEqual(len(lines), 1)
                self.assertTrue(lines[0].startswith("knob P1: not measured ("), lines[0])
                self.assertIn("non-finite", lines[0])

    def test_non_finite_loud_signal_fails_closed(self):
        flat = [[0.0, 0.0, 0.0]] * 3
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad=bad):
                lines, _, _, _ = self._run(
                    flat,
                    loud_vals=[[0.0, bad, 0.0], [0.0, 0.0, 0.0]],
                    devs=("D1",),
                )
                self.assertEqual(len(lines), 1)
                self.assertTrue(lines[0].startswith("knob P1: not measured ("), lines[0])
                self.assertIn("non-finite", lines[0])


class TestDbNonFinite(unittest.TestCase):
    def test_db_rejects_non_finite_values(self):
        for bad in (
            float("nan"),
            float("inf"),
            float("-inf"),
            complex(float("nan"), 0.0),
            complex(0.0, float("inf")),
            complex(float("nan"), float("inf")),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError) as ctx:
                    knobs._db(bad)
                self.assertIn("non-finite", str(ctx.exception))

    def test_db_preserves_finite_floor_and_reference_behavior(self):
        for val in (0.0, -0.0, 1e-6, -1e-6, 1e-30, -1e-30):
            with self.subTest(val=val):
                self.assertEqual(knobs._db(val), knobs.FLOOR_DB)
        self.assertAlmostEqual(knobs._db(1.0), 0.0, places=9)
        self.assertAlmostEqual(knobs._db(-10.0), 20.0, places=9)

    def test_loud_rejects_non_finite_output(self):
        def nan_gain(i, v):
            return float("nan") if i == 50 else v

        model = _FakeModel(gain_fn=nan_gain)
        with mock.patch.dict(sys.modules, {"numpy": _make_fake_numpy()}):
            with self.assertRaises(ValueError) as ctx:
                knobs._loud({"model": model}, 1.0)
        self.assertIn("non-finite", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
