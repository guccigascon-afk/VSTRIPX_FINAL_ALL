"""Stdlib unit tests for gmk.inputs (gearmodkit/kit/tools/gmk/inputs.py)."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

TOOLS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools"))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import inputs  # noqa: E402


class TestGmkInputs(unittest.TestCase):
    def _assert_fail(self, fn, *args, **kwargs):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            with self.assertRaises(SystemExit) as cm:
                fn(*args, **kwargs)
        self.assertEqual(cm.exception.code, 2)
        err = buf.getvalue()
        self.assertTrue(err.startswith("FAIL "), f"expected 'FAIL ' prefix, got {err!r}")
        self.assertEqual(len(err.splitlines()), 1, f"expected single-line FAIL message, got {err!r}")
        return err

    def test_fail_exits_2_and_writes_prefixed_stderr(self):
        err = self._assert_fail(inputs.fail, "bad flag")
        self.assertEqual(err, "FAIL bad flag\n")

    def test_take_opts_extracts_flags_and_keeps_positionals(self):
        argv = ["pos1", "--f", "10:100:5", "pos2", "--gain", "3.5"]
        opts = {"--f": None, "--gain": "0", "--missing": "default"}
        inputs.take_opts(argv, opts)
        self.assertEqual(opts, {"--f": "10:100:5", "--gain": "3.5", "--missing": "default"})
        self.assertEqual(argv, ["pos1", "pos2"])

    def test_take_opts_missing_value_at_end_fails(self):
        argv = ["pos1", "--f"]
        opts = {"--f": None}
        err = self._assert_fail(inputs.take_opts, argv, opts)
        self.assertIn("--f needs a value", err)

    def test_num_valid_float_and_int(self):
        self.assertEqual(inputs.num("  3.25 ", "--gain", "1.0"), 3.25)
        self.assertEqual(inputs.num("42", "--n", "10", integer=True), 42)
        self.assertIs(type(inputs.num("42", "--n", "10", integer=True)), int)
        self.assertEqual(inputs.num("5", "--x", "1", lo=5, hi=5), 5.0)
        self.assertEqual(inputs.num("0.1", "--p", "1", positive=True), 0.1)

    def test_num_rejects_non_finite_and_non_numeric(self):
        for bad in ("nan", "NaN", "inf", "-inf", "abc", "", None):
            with self.subTest(bad=bad):
                self._assert_fail(inputs.num, bad, "--x", "1.0")
        self._assert_fail(inputs.num, "1.5", "--n", "1", integer=True)

    def test_num_enforces_bounds_and_positive(self):
        err_pos = self._assert_fail(inputs.num, "0", "--p", "1", positive=True)
        self.assertIn("> 0", err_pos)
        self._assert_fail(inputs.num, "-2", "--p", "1", positive=True)
        err_lo = self._assert_fail(inputs.num, "-1", "--lo", "0", lo=0)
        self.assertIn(">= 0", err_lo)
        err_hi = self._assert_fail(inputs.num, "11", "--hi", "10", hi=10)
        self.assertIn("<= 10", err_hi)

    def test_num_example_prefix_handling(self):
        err_plain = self._assert_fail(inputs.num, "bad", "--x", "2.0")
        self.assertIn("example: --x 2.0", err_plain)
        err_prefixed = self._assert_fail(inputs.num, "bad", "--x", "--other 9")
        self.assertIn("example: --other 9", err_prefixed)

    def test_table_vin_valid_forms(self):
        self.assertEqual(inputs.table_vin("0.8"), (0.8, {}))
        self.assertEqual(inputs.table_vin("0.8, S2=2.4, s4=1.2"), (0.8, {2: 2.4, 4: 1.2}))
        self.assertEqual(inputs.table_vin("2=1.5"), (None, {2: 1.5}))

    def test_table_vin_rejects_duplicate_stage_and_common(self):
        err_dup = self._assert_fail(inputs.table_vin, "0.8,S2=1.0,s2=2.0")
        self.assertIn("S2 given twice", err_dup)
        err_common = self._assert_fail(inputs.table_vin, "0.5,1.0")
        self.assertIn("more than one common value", err_common)

    def test_table_vin_rejects_invalid_formats(self):
        for bad in ("", "0.8,", "abc", "0", "-1", "nan", "inf", "S0=1.0", "X2=1.0", "S2=abc", "S2=0"):
            with self.subTest(bad=bad):
                self._assert_fail(inputs.table_vin, bad)

    def test_levels_valid_and_invalid(self):
        self.assertEqual(inputs.levels("-20, 0, 10"), [-20.0, 0.0, 10.0])
        self._assert_fail(inputs.levels, "")
        self._assert_fail(inputs.levels, " , ")
        too_many = ",".join(["0"] * (inputs.MAX_LEVELS + 1))
        err = self._assert_fail(inputs.levels, too_many)
        self.assertIn(str(inputs.MAX_LEVELS), err)
        self._assert_fail(inputs.levels, "-201")
        self._assert_fail(inputs.levels, "201")

    def test_freq_range_valid(self):
        self.assertEqual(inputs.freq_range("10:40000:240"), (10.0, 40000.0, 240))
        self.assertEqual(inputs.freq_range("1000:1000:1"), (1000.0, 1000.0, 1))

    def test_freq_range_rejects_invalid_inverted_and_non_finite(self):
        cases = [
            "10:100",
            "10:100:5:1",
            "nan:100:5",
            "10:inf:5",
            "-inf:100:5",
            "0:100:5",
            "-10:100:5",
            "10:0:5",
            "10:100:0",
            "10:100:-3",
            "10:100:5.5",
            f"10:100:{inputs.MAX_FREQ_POINTS + 1}",
            "100:50:10",
        ]
        for bad in cases:
            with self.subTest(bad=bad):
                self._assert_fail(inputs.freq_range, bad)

    def test_parse_sets_valid_and_invalid(self):
        self.assertEqual(inputs.parse_sets(""), {})
        self.assertEqual(inputs.parse_sets("P1=0.5, SW1 = HI ,"), {"P1": "0.5", "SW1": "HI"})
        for bad in ("NOEQ", "=1", "A="):
            with self.subTest(bad=bad):
                self._assert_fail(inputs.parse_sets, bad)

    def test_check_map_valid_utf8_and_comments(self):
        with tempfile.TemporaryDirectory() as td:
            p1 = os.path.join(td, "m1.tsv")
            p2 = os.path.join(td, "m2.tsv")
            with open(p1, "w", encoding="utf-8") as fh:
                fh.write("# comment line\n\nR1\tR101\tschematic\tok\n")
            with open(p2, "w", encoding="utf-8") as fh:
                fh.write("VDD\t-\tdatasheet\tmeasured\t15.0\n")
            inputs.check_map(f"{p1},{p2}")
            inputs.check_map("")

    def test_check_map_missing_file_fails(self):
        with tempfile.TemporaryDirectory() as td:
            missing = os.path.join(td, "does_not_exist.tsv")
            err = self._assert_fail(inputs.check_map, missing)
            self.assertIn("file not found", err)

    def test_check_map_invalid_utf8_fails(self):
        with tempfile.TemporaryDirectory() as td:
            bad = os.path.join(td, "bad_utf8.tsv")
            with open(bad, "wb") as fh:
                fh.write(b"\xff\xfe\x00\x01")
            err = self._assert_fail(inputs.check_map, bad)
            self.assertIn("not readable UTF-8 text", err)

    def test_check_map_empty_or_comments_only_fails(self):
        with tempfile.TemporaryDirectory() as td:
            empty = os.path.join(td, "empty.tsv")
            with open(empty, "w", encoding="utf-8") as fh:
                fh.write("  # only comment\n\n")
            err = self._assert_fail(inputs.check_map, empty)
            self.assertIn("no data rows", err)

    def test_check_map_bad_column_counts_fail(self):
        with tempfile.TemporaryDirectory() as td:
            for name, line in [
                ("col1.tsv", "ONLYONE\n"),
                ("col3.tsv", "A\tR1\tsrc\n"),
            ]:
                path = os.path.join(td, name)
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(line)
                with self.subTest(name=name):
                    err = self._assert_fail(inputs.check_map, path)
                    self.assertIn("tab-separated column(s)", err)

    def test_check_map_four_col_dash_row_fails_mutant_kill(self):
        # Kills mutant on inputs.py:98 (`c[1].strip() == '-' and len(c) < 5`).
        with tempfile.TemporaryDirectory() as td:
            for name, line in [
                ("dash4.tsv", "VDD\t-\tdatasheet\tok\n"),
                ("dash4_ws.tsv", "VDD\t - \tdatasheet\tok\n"),
            ]:
                path = os.path.join(td, name)
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(line)
                with self.subTest(name=name):
                    err = self._assert_fail(inputs.check_map, path)
                    self.assertIn("4 tab-separated column(s)", err)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
