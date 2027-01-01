"""TDD hardening tests for A9-CORE-B7 (admin, extra/hph_check, extra/check_deck)."""
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
EXTRA_DIR = TOOLS_DIR / "extra"
for _p in (str(TOOLS_DIR), str(EXTRA_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from gmk import admin
import check_deck
import hph_check


class TestAdminHardening(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_cmd_doctor_missing_or_empty_flag_values(self):
        for args in (["--root"], ["--root", "   "], ["--tools"], ["--missing"]):
            with self.assertRaises(SystemExit) as cm:
                admin.cmd_doctor(args)
            self.assertIn("FAIL doctor:", str(cm.exception))

    def test_cmd_doctor_probe_write_oserror_exits_cleanly(self):
        with mock.patch("os.makedirs", side_effect=OSError("rofs")):
            with self.assertRaises(SystemExit) as cm:
                admin.cmd_doctor(["--root", str(self.root)])
        self.assertIn("FAIL doctor: cannot write", str(cm.exception))

    def test_audit_arsenal_tables_fail_closed_on_oserror(self):
        t_tsv = self.root / "tools.tsv"
        l_tsv = self.root / "LICENSES.tsv"
        t_tsv.write_text("name\tstate\nfoo\tUSE\n", encoding="utf-8")
        l_tsv.write_text("name\tspdx_license\tisolation\nfoo\tMIT\tin-process\n", encoding="utf-8")
        with mock.patch("builtins.open", side_effect=OSError("perm")):
            res = admin.audit_arsenal_tables(str(t_tsv), str(l_tsv))
        self.assertFalse(res["ok"])
        self.assertTrue(any("unreadable" in x for x in res["banned_hits"]))
        self.assertTrue(any("unreadable" in x for x in res["missing_oop_tags"]))

    def test_cmd_tools_oserror_and_malformed_rows(self):
        with mock.patch("builtins.open", side_effect=OSError("denied")):
            with self.assertRaises(SystemExit) as cm:
                admin.cmd_tools([])
        self.assertIn("FAIL tools: cannot read", str(cm.exception))

        tsv_text = (
            "name\tdesc\tstage\tc3\tc4\tc5\tc6\tc7\tstate\tc9\tc10\n"
            "short_row\tonly_two_cols\n"
            "bad_state\td\tS1\ta\tb\tc\td\te\tBOGUS\tf\tg\n"
            "good_tool\tdesc\tS1\ta\tb\tc\td\te\tUSE\tf\tg\n"
        )
        fake_kit = self.root / "kit"
        fake_kit.mkdir()
        (fake_kit / "tools.tsv").write_text(tsv_text, encoding="utf-8")
        buf = io.StringIO()
        with mock.patch.object(admin, "KIT", str(fake_kit)), mock.patch.object(sys, "stdout", buf):
            admin.cmd_tools(["good_tool"])
        self.assertIn("USE S1 good_tool", buf.getvalue())


class TestHphCheckHardening(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_older_than_source_handles_oserror(self):
        plugin = self.root / "demo.vst3"
        plugin.mkdir()
        (self.root / "DECISIONS.md").write_text("# ledger\n", encoding="utf-8")
        with mock.patch("builtins.open", side_effect=OSError("locked")):
            self.assertIsNone(hph_check.older_than_source(str(plugin), str(self.root)))

    def test_main_rejects_empty_and_missing_flags(self):
        plugin = self.root / "demo.vst3"
        plugin.mkdir()
        for args in (
            [str(plugin), "--root", "   "],
            [str(plugin), "--save", ""],
            [str(plugin), "--save"],
        ):
            err = io.StringIO()
            with mock.patch.object(sys, "stderr", err), mock.patch.object(sys, "stdout", io.StringIO()):
                rc = hph_check.main(list(args))
            self.assertEqual(rc, 2, f"expected rc=2 for {args}")

    def test_main_save_oserror_returns_fail(self):
        plugin = self.root / "demo.vst3"
        plugin.mkdir()
        fake_hph = self.root / "hph_bin"
        fake_hph.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        os.chmod(fake_hph, 0o755)
        fake_run = mock.Mock(returncode=0, stdout="block size ok\n", stderr="")
        save_path = self.root / "out" / "hph.txt"
        err = io.StringIO()
        out = io.StringIO()
        orig_open = open

        def _guarded_open(path, *a, **kw):
            if str(path) == str(save_path):
                raise OSError("disk full")
            return orig_open(path, *a, **kw)

        with mock.patch.dict(os.environ, {"HPH": str(fake_hph)}), \
             mock.patch.object(hph_check, "build_heap_counter", return_value=False), \
             mock.patch.object(hph_check.subprocess, "run", return_value=fake_run), \
             mock.patch.object(hph_check, "older_than_source", return_value=None), \
             mock.patch("gmk.core.dsp_stamp_line", return_value="# dsp sha256 a=1"), \
             mock.patch("gmk.gate.validators.vst3_sha", return_value="0" * 16), \
             mock.patch("gmk.gate.validators._validate_hph", return_value=[]), \
             mock.patch("builtins.open", side_effect=_guarded_open), \
             mock.patch.object(sys, "stderr", err), \
             mock.patch.object(sys, "stdout", out):
            rc = hph_check.main([str(plugin), "--root", str(self.root), "--save", str(save_path)])
        self.assertEqual(rc, 1)
        self.assertIn("FAIL cannot write --save", err.getvalue())


class TestCheckDeckHardening(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_lib_rejects_empty_whitespace_and_flag_value(self):
        deck = self.root / "ok.cir"
        deck.write_text("* test\nR1 in out 1k\n.end\n", encoding="utf-8")
        for bad_lib in ("", "   ", "--other"):
            err = io.StringIO()
            with mock.patch.object(sys, "stderr", err):
                rc = check_deck.main([str(deck), "--lib", bad_lib])
            self.assertEqual(rc, 2, f"expected rc=2 for --lib {bad_lib!r}")
            self.assertIn("FAIL --lib requires a file path", err.getvalue())

    def test_main_handles_oserror_cleanly(self):
        deck = self.root / "ok.cir"
        deck.write_text("* test\nR1 in out 1k\n.end\n", encoding="utf-8")
        err = io.StringIO()
        with mock.patch.object(check_deck, "check_deck_file", side_effect=OSError("perm")), \
             mock.patch.object(sys, "stderr", err):
            rc = check_deck.main([str(deck)])
        self.assertEqual(rc, 1)
        self.assertIn("FAIL cannot read input file", err.getvalue())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
