#!/usr/bin/env python3
"""Fast stdlib unit tests for pure helpers in gmk.dk.knobs.

Usage: test_knobs_unit.py [gmk.py]
"""
import math
from pathlib import Path
import sys
import unittest
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk.dk import knobs  # noqa: E402


class TestDbHelper(unittest.TestCase):
    def test_exact_reference_levels(self):
        self.assertAlmostEqual(knobs._db(1.0), 0.0, places=9)
        self.assertAlmostEqual(knobs._db(0.1), -20.0, places=9)
        self.assertAlmostEqual(knobs._db(10.0), 20.0, places=9)
        self.assertAlmostEqual(knobs._db(100.0), 40.0, places=9)
        self.assertAlmostEqual(knobs._db(1e-5), -100.0, places=9)

    def test_negative_values_use_magnitude(self):
        self.assertAlmostEqual(knobs._db(-1.0), 0.0, places=9)
        self.assertAlmostEqual(knobs._db(-0.1), -20.0, places=9)
        self.assertAlmostEqual(knobs._db(-10.0), 20.0, places=9)

    def test_complex_values_use_magnitude(self):
        self.assertAlmostEqual(knobs._db(3.0 + 4.0j), 20.0 * math.log10(5.0), places=9)

    def test_zero_and_tiny_values_clamp_to_floor(self):
        for val in (0.0, -0.0, 1e-6, -1e-6, 1e-30, -1e-30, 1e-300, -1e-300):
            self.assertEqual(knobs._db(val), knobs.FLOOR_DB)

    def test_constants_sanity(self):
        self.assertEqual(knobs.FLOOR_DB, -120.0)
        self.assertEqual(knobs.SAME_DB, 0.1)
        self.assertEqual(knobs.HEARD_DB, 0.5)
        self.assertEqual([b for _, _, b in knobs.FREQS], ["bass", "mids", "treble"])


class TestLoudVerdict(unittest.TestCase):
    def test_no_change_below_same_db(self):
        msg = knobs._loud_verdict([0.0, 0.0, 0.0], [0.05, -0.09, 0.099])
        self.assertEqual(
            msg,
            "no change either: this knob is not in the signal path of these settings, or slower than 60 ms",
        )

    def test_attack_slower_and_faster_branches(self):
        slower = knobs._loud_verdict([0.0, 0.0, 0.0], [3.0, 1.0, 0.0])
        self.assertEqual(slower, "up lets more of a sudden loud note through (slower attack)")
        faster = knobs._loud_verdict([0.0, 0.0, 0.0], [-3.0, -1.0, 0.0])
        self.assertEqual(faster, "up lets less of a sudden loud note through (faster attack)")

    def test_attack_threshold_boundary_strict_gt(self):
        # abs(start) == 2 * abs(end) must fall into the else branch (loudness, not attack)
        msg = knobs._loud_verdict([0.0, 0.0, 0.0], [2.0, 1.0, 0.0])
        self.assertEqual(msg, "up is louder on loud input")

    def test_louder_and_quieter_on_loud_input(self):
        self.assertEqual(knobs._loud_verdict([0.0, -6.0, 0.0], [0.0, -2.0, 0.0]), "up is louder on loud input")
        self.assertEqual(knobs._loud_verdict([0.0, -2.0, 0.0], [0.0, -6.0, 0.0]), "up is quieter on loud input")

    def test_release_only_branches(self):
        self.assertEqual(
            knobs._loud_verdict([0.0, 0.0, 0.0], [0.0, 0.0, 2.0]),
            "up comes back faster after a loud note",
        )
        self.assertEqual(
            knobs._loud_verdict([0.0, 0.0, 0.0], [0.0, 0.0, -2.0]),
            "up comes back slower after a loud note",
        )

    def test_combined_attack_or_loudness_with_release(self):
        self.assertEqual(
            knobs._loud_verdict([0.0, 0.0, 0.0], [-4.0, -1.0, 2.0]),
            "up lets less of a sudden loud note through (faster attack), comes back faster after a loud note",
        )
        self.assertEqual(
            knobs._loud_verdict([0.0, 0.0, 0.0], [0.5, 4.0, -2.0]),
            "up is louder on loud input, comes back slower after a loud note",
        )

    def test_small_component_below_twenty_percent_ignored(self):
        # big=10.0 -> cutoff=max(0.1, 2.0)=2.0; start=1.5 and after=-1.9 are zeroed
        msg = knobs._loud_verdict([0.0, 0.0, 0.0], [1.5, 10.0, -1.9])
        self.assertEqual(msg, "up is louder on loud input")

    def test_exact_same_db_boundary_is_active(self):
        msg = knobs._loud_verdict([0.0, 0.0, 0.0], [0.0, 0.1, 0.0])
        self.assertEqual(msg, "up is louder on loud input")


class TestVerdict(unittest.TestCase):
    def test_no_movement_returns_empty(self):
        g = [[0.0, 0.0, 0.0], [0.05, -0.05, 0.09], [0.02, -0.02, 0.0]]
        self.assertEqual(knobs._verdict(g), "")

    def test_changes_little_when_below_heard_db(self):
        g = [[0.0, 0.0, 0.0], [0.1, 0.1, 0.1], [0.3, 0.3, 0.3]]
        self.assertEqual(knobs._verdict(g), "up changes little from end to end")

    def test_uniform_louder_and_quieter(self):
        louder = [[0.0, 0.0, 0.0], [3.0, 3.0, 3.0], [6.0, 6.0, 6.0]]
        self.assertEqual(knobs._verdict(louder), "up is louder")
        quieter = [[6.0, 6.0, 6.0], [3.0, 3.0, 3.0], [0.0, 0.0, 0.0]]
        self.assertEqual(knobs._verdict(quieter), "up is quieter")

    def test_one_way_most_of_all_in_each_band(self):
        # low >= max(0.5, 0.2 * big) and low < 0.5 * big
        bass = [[0.0, 0.0, 0.0], [3.0, 1.0, 1.0], [6.0, 2.0, 2.0]]
        self.assertEqual(knobs._verdict(bass), "up is louder, most of all in the bass")
        mids = [[0.0, 0.0, 0.0], [-1.0, -3.0, -1.0], [-2.0, -6.0, -2.0]]
        self.assertEqual(knobs._verdict(mids), "up is quieter, most of all in the mids")
        treble = [[0.0, 0.0, 0.0], [1.0, 1.0, 3.0], [2.0, 2.0, 6.0]]
        self.assertEqual(knobs._verdict(treble), "up is louder, most of all in the treble")

    def test_band_specific_and_tilt_verdicts(self):
        less_treble = [[0.0, 0.0, 0.0], [0.0, -0.2, -3.0], [-0.1, -0.4, -6.0]]
        self.assertEqual(knobs._verdict(less_treble), "up gives less treble")
        tilt = [[0.0, 0.0, 0.0], [2.0, 0.0, -2.0], [4.0, 0.0, -4.0]]
        self.assertEqual(knobs._verdict(tilt), "up gives more bass, less treble")

    def test_non_monotonic_middle_outside_both_ends(self):
        g = [[0.0, 0.0, 0.0], [0.0, 3.0, 0.0], [2.0, 2.0, 2.0]]
        self.assertEqual(
            knobs._verdict(g),
            "up is louder, but not one way: the middle lies outside both ends",
        )
        dip = [[2.0, 2.0, 2.0], [2.0, -1.0, 2.0], [2.0, 2.0, 2.0]]
        self.assertEqual(
            knobs._verdict(dip),
            "up changes little from end to end, but not one way: the middle lies outside both ends",
        )


class TestIsPart(unittest.TestCase):
    def test_exact_match(self):
        self.assertTrue(knobs._is_part("P1", "P1"))
        self.assertTrue(knobs._is_part("P10", "P10"))
        self.assertTrue(knobs._is_part("VOL", "VOL"))

    def test_dual_gang_halves_match_digit_suffix_only(self):
        self.assertTrue(knobs._is_part("P1A", "P1"))
        self.assertTrue(knobs._is_part("P1B", "P1"))
        self.assertTrue(knobs._is_part("P1a", "P1"))
        self.assertTrue(knobs._is_part("P1z", "P1"))
        self.assertTrue(knobs._is_part("P10A", "P10"))
        self.assertTrue(knobs._is_part("SW1A", "SW1"))

    def test_non_matches_and_boundary_cases(self):
        self.assertFalse(knobs._is_part("P10", "P1"))
        self.assertFalse(knobs._is_part("P11", "P1"))
        self.assertFalse(knobs._is_part("P10A", "P1"))
        self.assertFalse(knobs._is_part("P1AB", "P1"))
        self.assertFalse(knobs._is_part("P1A1", "P1"))
        self.assertFalse(knobs._is_part("VOLA", "VOL"))
        self.assertFalse(knobs._is_part("GAINB", "GAIN"))

    def test_case_sensitivity_and_regex_escaping(self):
        self.assertFalse(knobs._is_part("p1", "P1"))
        self.assertFalse(knobs._is_part("p1A", "P1"))
        self.assertFalse(knobs._is_part("P1A", "p1"))
        self.assertTrue(knobs._is_part("P.1", "P.1"))
        self.assertTrue(knobs._is_part("P.1A", "P.1"))
        self.assertFalse(knobs._is_part("PX1", "P.1"))
        self.assertFalse(knobs._is_part("PX1A", "P.1"))


class TestKnobLinesMocked(unittest.TestCase):
    def _run_knob_lines(self, small_side_effect, names=None):
        fake_rows = {("MAIN", "P1"): ("POT", "10k")}
        with mock.patch.object(knobs.audit_netlist, "read", return_value=(fake_rows,)):
            with mock.patch("gmk.dk.setup.dk_setup", return_value={"devs": []}):
                with mock.patch.object(knobs, "_small", side_effect=small_side_effect):
                    return list(knobs.knob_lines("dummy.net", {}, "P1=0.5", ["P1"], names or {}))

    def test_no_operating_point_reported(self):
        lines = self._run_knob_lines([None, [0.0, 0.0, 0.0], None])
        self.assertEqual(lines, ["knob P1: no operating point at 0, 1: check the bias there"])

    def test_oscillating_operating_point_reported(self):
        lines = self._run_knob_lines([[0.0, 0.0, 0.0], "osc", [0.0, 0.0, 0.0]])
        self.assertEqual(
            lines,
            ["knob P1: not stable at 0.5, it oscillates or sticks by itself: no gain to state, check the feedback there"],
        )

    def test_exception_is_caught_and_never_raises(self):
        lines = self._run_knob_lines(RuntimeError("singular matrix\nmore detail"))
        self.assertEqual(lines, ["knob P1: not measured (singular matrix)"])

    def test_normal_small_signal_line_with_display_name(self):
        vals = [[-6.0, -6.0, -6.0], [-3.0, -3.0, -3.0], [0.0, 0.0, 0.0]]
        lines = self._run_knob_lines(vals, names={"P1": "Gain"})
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("knob P1 (Gain): "))
        self.assertIn("1 kHz -6.0 -> -3.0 -> 0.0, 10 kHz -6.0 -> -3.0 -> 0.0 dB", lines[0])
        self.assertTrue(lines[0].endswith("=> up is louder"))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
