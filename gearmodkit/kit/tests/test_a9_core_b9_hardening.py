"""TDD hardening tests for A9-CORE-B9 (gmk/audit.py)."""
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import audit


class TestAuditDiffCliHardening(unittest.TestCase):
    def test_audit_diff_missing_flag_value_fails_cleanly(self):
        err = io.StringIO()
        with mock.patch.object(audit, "ngspice_bin", return_value="/usr/bin/ngspice"), \
             mock.patch.object(sys, "stderr", err):
            with self.assertRaises(SystemExit) as cm:
                audit.cmd_audit_diff(["dummy.net", "--in"])
        self.assertEqual(cm.exception.code, 2)
        self.assertIn("FAIL --in needs a value", err.getvalue())


class TestCurveCheckHardening(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.models = self.root / "m.lib"
        self.data = self.root / "d.csv"
        self.models.write_text(".model D1 D\n", encoding="utf-8")
        self.data.write_text("v,i\n0,0\n", encoding="utf-8")

    def tearDown(self):
        self._td.cleanup()

    def test_curve_check_trailing_out_flag_does_not_crash(self):
        ok = subprocess.CompletedProcess(["fit_curve.py"], 0)
        with mock.patch.object(audit, "run_cmd", return_value=ok):
            with self.assertRaises(SystemExit) as cm:
                audit.cmd_curve_check([str(self.models), "D1", str(self.data), "--root", str(self.root), "--out"])
        self.assertEqual(cm.exception.code, 0)

    def test_curve_check_out_oserror_fails_cleanly(self):
        ok = subprocess.CompletedProcess(["fit_curve.py"], 0)
        err = io.StringIO()
        with mock.patch.object(audit, "run_cmd", return_value=ok), \
             mock.patch.object(audit, "read_text", side_effect=OSError("disk full")), \
             mock.patch.object(sys, "stderr", err):
            with self.assertRaises(SystemExit) as cm:
                audit.cmd_curve_check([
                    str(self.models), "D1", str(self.data),
                    "--root", str(self.root), "--out", "ev.txt",
                ])
        self.assertEqual(cm.exception.code, 2)
        self.assertIn("FAIL curve-check: cannot update", err.getvalue())
        self.assertIn("disk full", err.getvalue())


class TestAuditHeaderHelpersHardening(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_dk_circuit_mismatch_unreadable_header_fails_closed(self):
        hdr = self.root / "stage_dk.h"
        hdr.write_text("// gmk dk circuit | rs 0 | load -\n", encoding="utf-8")
        with mock.patch("builtins.open", side_effect=PermissionError("denied")):
            msg = audit.dk_circuit_mismatch(str(self.root), {"--rs": "0", "--load": ""})
        self.assertIsNotNone(msg)
        self.assertIn("stage_dk.h", msg)
        self.assertIn("unreadable", msg)

    def test_dk_circuit_mismatch_bad_rs_float_fails_closed(self):
        hdr = self.root / "stage_dk.h"
        hdr.write_text("// gmk dk circuit | rs BADNUM | load -\n", encoding="utf-8")
        msg = audit.dk_circuit_mismatch(str(self.root), {"--rs": "0", "--load": ""})
        self.assertIsNotNone(msg)
        self.assertIn("stage_dk.h", msg)
        self.assertIn("BADNUM", msg)

    def test_bridge_vfs_valueerror_fallback(self):
        src = self.root / "source"
        src.mkdir()
        (src / "CompModel.h").write_text("kVfsIn = 1.2.3, kVfsOut = 2.0\n", encoding="utf-8")
        self.assertEqual(audit.bridge_vfs(str(self.root)), (1.0, 1.0))

    def test_bridge_vfs_oserror_fallback(self):
        src = self.root / "source"
        src.mkdir()
        (src / "CompModel.h").write_text("kVfsIn = 3.0, kVfsOut = 4.0\n", encoding="utf-8")
        with mock.patch("builtins.open", side_effect=OSError("locked")):
            self.assertEqual(audit.bridge_vfs(str(self.root)), (1.0, 1.0))

    def test_product_controls_oserror_fallback(self):
        src = self.root / "source"
        src.mkdir()
        (src / "Params.h").write_text('/* GMK dk bridge */ kId[]={"a"}; kConfigNames[]={"c"};\n', encoding="utf-8")
        with mock.patch("builtins.open", side_effect=OSError("denied")):
            self.assertEqual(audit.product_controls(str(self.root)), ([], []))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
