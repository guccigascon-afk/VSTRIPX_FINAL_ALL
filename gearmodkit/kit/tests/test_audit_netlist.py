"""Stdlib unittest suite for gearmodkit/kit/tools/audit_netlist.py."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import audit_netlist


class TestRead(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)

    def _write(self, name, content, mode="w", encoding="utf-8"):
        path = os.path.join(self._td.name, name)
        if "b" in mode:
            with open(path, mode) as fh:
                fh.write(content)
        else:
            with open(path, mode, encoding=encoding) as fh:
                fh.write(content)
        return path

    def test_read_valid_netlist_with_sections_and_comments(self):
        net = self._write(
            "valid.net",
            "\n".join([
                "# header comment",
                ".model D1 D",
                "R1 R 10k 1=IN 2=OUT  # inline comment",
                ".section METER",
                "C1 C 100n 1=OUT 2=GND",
                ".section",
                "R2 R 1k 1=IN 2=GND",
                "",
            ]),
        )
        rows, err = audit_netlist.read(net)
        self.assertEqual(err, [])
        self.assertEqual(
            rows,
            {
                (None, "R1"): ("R", "10k", {"1": "IN", "2": "OUT"}),
                ("METER", "C1"): ("C", "100n", {"1": "OUT", "2": "GND"}),
                (None, "R2"): ("R", "1k", {"1": "IN", "2": "GND"}),
            },
        )

    def test_read_empty_netlist(self):
        net = self._write("empty.net", "   \n# only comment\n.end\n")
        rows, err = audit_netlist.read(net)
        self.assertEqual(rows, {})
        self.assertEqual(err, [])

    def test_read_missing_file(self):
        missing = os.path.join(self._td.name, "nope.net")
        rows, err = audit_netlist.read(missing)
        self.assertEqual(rows, {})
        self.assertEqual(len(err), 1)
        self.assertIn("file not found", err[0])

    def test_read_invalid_utf8(self):
        bad = self._write("bad_utf8.net", b"\xff\xfeR1 R 10k 1=A 2=B\n", mode="wb")
        rows, err = audit_netlist.read(bad)
        self.assertEqual(rows, {})
        self.assertEqual(len(err), 1)
        self.assertIn("not readable UTF-8 text", err[0])

    def test_read_nul_bytes(self):
        bad = self._write("nul.net", b"R1 R 10k 1=A\x002=B\n", mode="wb")
        rows, err = audit_netlist.read(bad)
        self.assertEqual(rows, {})
        self.assertEqual(len(err), 1)
        self.assertIn("contains NUL bytes", err[0])

    def test_read_row_without_pins_and_without_value(self):
        net = self._write(
            "missing_fields.net",
            "R1 R 10k\nR2 R 1=IN 2=OUT\n",
        )
        rows, err = audit_netlist.read(net)
        self.assertEqual(rows, {})
        self.assertEqual(len(err), 2)
        self.assertIn("has no pins", err[0])
        self.assertIn("has no value", err[1])

    def test_read_bad_and_duplicate_pins(self):
        net = self._write(
            "bad_pins.net",
            "R1 R 10k badtok =N1 1= 2=A 2=B\n",
        )
        rows, err = audit_netlist.read(net)
        self.assertEqual(rows[(None, "R1")], ("R", "10k", {"2": "A"}))
        self.assertEqual(len(err), 4)
        self.assertIn('bad pin "badtok"', err[0])
        self.assertIn('bad pin "=N1"', err[1])
        self.assertIn('bad pin "1="', err[2])
        self.assertIn("duplicate pin 2", err[3])

    def test_read_duplicate_ref_same_vs_different_board(self):
        net = self._write(
            "dup_ref.net",
            "\n".join([
                ".section MAIN",
                "R1 R 10k 1=A 2=B",
                "R1 R 22k 1=A 2=C",
                ".section AUX",
                "R1 R 47k 1=X 2=Y",
            ]),
        )
        rows, err = audit_netlist.read(net)
        self.assertEqual(len(err), 1)
        self.assertIn("duplicate ref R1 on board MAIN", err[0])
        self.assertIn(("AUX", "R1"), rows)
        self.assertEqual(rows[("MAIN", "R1")][1], "22k")


class TestReportRefs(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)

    def _write_report(self, name, text):
        path = os.path.join(self._td.name, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_report_refs_all_supported_forms(self):
        rp = self._write_report(
            "report.md",
            "\n".join([
                "## Khác",
                "| Ref | Note |",
                "| --- | --- |",
                "| R99 | ignored outside section |",
                "## Thay đổi",
                "| Ref | Note |",
                "| --- | --- |",
                "| | empty |",
                "| <placeholder> | skip |",
                "| `R3` | single |",
                "| R4, R5 | comma |",
                "| R6/R7 | slash |",
                "| C26\u2013C28 | en-dash range |",
                "| C30-C31 | ascii hyphen range |",
                "| METER.P1 | board-qualified |",
                "| TP_VPLUS | literal no digits |",
                "## Hậu kiểm",
                "| R100 | ignored after section |",
            ]),
        )
        refs = audit_netlist.report_refs(rp)
        expected = {
            (None, "R3"),
            (None, "R4"),
            (None, "R5"),
            (None, "R6"),
            (None, "R7"),
            (None, "C26"),
            (None, "C27"),
            (None, "C28"),
            (None, "C30"),
            (None, "C31"),
            ("METER", "P1"),
            (None, "TP_VPLUS"),
        }
        self.assertEqual(refs, expected)

    def test_report_refs_invalid_cells_raise_value_error(self):
        bad_cells = [
            "R1-C3",
            "A.R1-B.R3",
            "R1A-R3A",
            "123bad",
        ]
        for idx, cell in enumerate(bad_cells):
            rp = self._write_report(
                f"bad_{idx}.md",
                f"## Thay đổi\n| Ref | Note |\n| --- | --- |\n| {cell} | bad |\n",
            )
            with self.subTest(cell=cell):
                with self.assertRaises(ValueError):
                    audit_netlist.report_refs(rp)


class TestCovered(unittest.TestCase):
    def test_covered_exact_subpart_and_board_precedence(self):
        listed = {
            (None, "C3"),
            ("METER", "C3"),
            (None, "P3"),
            ("AUX", "R9"),
        }
        self.assertEqual(audit_netlist.covered(("METER", "C3"), listed), ("METER", "C3"))
        self.assertEqual(audit_netlist.covered(("MAIN", "C3"), listed), (None, "C3"))
        self.assertEqual(audit_netlist.covered((None, "P3A"), listed), (None, "P3"))
        self.assertEqual(audit_netlist.covered((None, "P3B"), listed), (None, "P3"))
        self.assertIsNone(audit_netlist.covered(("MAIN", "R9"), listed))
        self.assertIsNone(audit_netlist.covered((None, "P31"), listed))


class TestMainCLI(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)

    def _write(self, name, text):
        path = os.path.join(self._td.name, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def _run(self, argv):
        buf = io.StringIO()
        with mock.patch.object(sys, "argv", ["audit_netlist.py"] + list(argv)):
            with contextlib.redirect_stdout(buf):
                with self.assertRaises(SystemExit) as ctx:
                    audit_netlist.main()
        return ctx.exception.code, buf.getvalue()

    def test_main_pass_with_open_throw_and_unknown_pins(self):
        net = self._write(
            "ok.net",
            "\n".join([
                "R1 R 10k 1=IN 2=OUT",
                "R2 R 10k 1=IN 2=OUT",
                "SW1 SW - 1=OUT 2=- 3=?UNSHOWN",
            ]),
        )
        rc, out = self._run([net])
        self.assertEqual(rc, 0)
        self.assertIn("3 rows, 2 nets, 0 structural error(s)", out)
        self.assertTrue(out.strip().endswith("PASS"))

    def test_main_fail_floating_net_and_unreadable_value(self):
        net = self._write(
            "bad.net",
            "\n".join([
                "R1 R notanumber 1=A 2=B",
                "R2 R 10k 1=B 2=FLOAT",
            ]),
        )
        rc, out = self._run([net])
        self.assertEqual(rc, 1)
        self.assertIn("FAIL floating net A:", out)
        self.assertIn("FAIL floating net FLOAT:", out)
        self.assertIn("FAIL unreadable value: R1 R notanumber", out)
        self.assertTrue(out.strip().endswith("FAIL"))

    def test_main_golden_added_removed_changed(self):
        base = self._write(
            "base.net",
            "\n".join([
                "R1 R 10k 1=A 2=B",
                "R2 R 22k 1=A 2=B",
                "R3 R 33k 1=A 2=B",
            ]),
        )
        mod = self._write(
            "mod.net",
            "\n".join([
                "R1 R 10k 1=A 2=B",
                "R2 R 47k 1=A 2=C",
                "R4 R 1k 1=B 2=C",
            ]),
        )
        rc, out = self._run([mod, "--golden", base])
        self.assertEqual(rc, 0)
        self.assertIn("1 rows identical", out)
        self.assertIn("ADDED   R4 R 1k", out)
        self.assertIn("REMOVED R3 R 33k", out)
        self.assertIn("CHANGED R2 R 22k -> R 47k; 2: B -> C", out)
        self.assertTrue(out.strip().endswith("PASS"))

    def test_main_golden_with_multiple_reports_pass(self):
        base = self._write(
            "base.net",
            "R1 R 10k 1=A 2=B\nR2 R 22k 1=A 2=B\n",
        )
        mod = self._write(
            "mod.net",
            "R1 R 10k 1=A 2=B\nR2 R 47k 1=A 2=B\nR3 R 1k 1=A 2=B\n",
        )
        rep1 = self._write(
            "rep1.md",
            "## Thay đổi\n| Ref | Note |\n| --- | --- |\n| R2 | value |\n",
        )
        rep2 = self._write(
            "rep2.md",
            "## Thay đổi\n| Ref | Note |\n| --- | --- |\n| R3 | added |\n",
        )
        rc, out = self._run([mod, "--golden", base, "--report", rep1, "--report", rep2])
        self.assertEqual(rc, 0)
        self.assertIn("2 refs listed, 2 differences", out)
        self.assertTrue(out.strip().endswith("PASS"))

    def test_main_golden_with_undocumented_stale_and_bad_report(self):
        base = self._write(
            "base.net",
            "R1 R 10k 1=A 2=B\nR2 R 22k 1=A 2=B\n",
        )
        mod = self._write(
            "mod.net",
            "R1 R 10k 1=A 2=B\nR2 R 47k 1=A 2=B\n",
        )
        rep_stale = self._write(
            "stale.md",
            "## Thay đổi\n| Ref | Note |\n| --- | --- |\n| R1 | unchanged |\n",
        )
        rep_bad = self._write(
            "bad.md",
            "## Thay đổi\n| Ref | Note |\n| --- | --- |\n| R1-C2 | invalid |\n",
        )
        rc, out = self._run([mod, "--golden", base, "--report", rep_stale, "--report", rep_bad])
        self.assertEqual(rc, 1)
        self.assertIn('cannot read ref "R1-C2"', out)
        self.assertIn("FAIL undocumented mod R2: not in any --report", out)
        self.assertIn("FAIL stale report row R1: no change against the base", out)
        self.assertTrue(out.strip().endswith("FAIL"))

    def test_main_golden_structural_error_fails(self):
        base = self._write("base.net", "R1 R 10k\n")
        mod = self._write("mod.net", "R1 R 10k 1=A 2=B\nR2 R 10k 1=A 2=B\n")
        rc, out = self._run([mod, "--golden", base])
        self.assertEqual(rc, 1)
        self.assertIn(f"FAIL golden {base} has 1 structural error(s)", out)

    def test_main_empty_and_comment_only_netlist_fail(self):
        cases = [
            ("empty.net", "", "0 components/rows"),
            ("comments.net", "# header comment\n   \n.end\n", "0 components/rows"),
            ("no_nets.net", "SW1 SW - 1=- 2=?UNSHOWN\n", "0 nets"),
        ]
        for fname, content, expected in cases:
            with self.subTest(case=fname):
                net = self._write(fname, content)
                rc, out = self._run([net])
                self.assertEqual(rc, 1)
                self.assertIn(expected, out)
                self.assertTrue(out.strip().endswith("FAIL"))

    def test_main_golden_empty_netlist_fail(self):
        valid = self._write("valid.net", "R1 R 10k 1=A 2=B\nR2 R 10k 1=A 2=B\n")
        empty = self._write("empty.net", "# only comment\n.end\n")
        no_nets = self._write("no_nets.net", "SW1 SW - 1=- 2=?UNSHOWN\n")
        cases = [
            ("empty_target", empty, valid),
            ("empty_golden", valid, empty),
            ("both_empty", empty, empty),
            ("golden_no_nets", valid, no_nets),
        ]
        for label, target, golden in cases:
            with self.subTest(case=label):
                rc, out = self._run([target, "--golden", golden])
                self.assertEqual(rc, 1)
                self.assertIn("FAIL", out)
                self.assertTrue(out.strip().endswith("FAIL"))

    def test_main_bad_cli_args_exits_with_usage(self):
        rep = self._write("r.md", "## Thay đổi\n")
        net = self._write("n.net", "R1 R 10k 1=A 2=B\nR2 R 10k 1=A 2=B\n")
        for argv in ([], [net, "--report", rep]):
            with self.subTest(argv=argv):
                rc, _ = self._run(argv)
                self.assertIsInstance(rc, str)
                self.assertIn("usage: python3 audit_netlist.py", rc)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
