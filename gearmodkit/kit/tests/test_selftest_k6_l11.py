"""Regression tests for selftest K6/L11 aborted ngspice tran failure checks.

Accepts both the legacy 'FAIL ngspice tran' message and the earlier
'FAIL ngspice review_job' abort report without accepting unrelated errors
or partial numeric output.
"""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = KIT_DIR / "tools"
GMK_PY = TOOLS_DIR / "gmk.py"
AUDIO_STD_LIB = KIT_DIR / "models" / "audio_std.lib"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk.selftest import _is_aborted_tran_fail

Z2V4_NETLIST = (
    ".section MAIN 1\n"
    "RIN R 1M 1=IN 2=0V\n"
    "R1 R 1k 1=IN 2=OUT\n"
    "D1 DIODE Z2V4 A=0V K=OUT\n"
    "RL R 100k 1=OUT 2=0V\n"
)


class TestSelftestK6L11(unittest.TestCase):
    def test_helper_accepts_review_job_and_tran(self):
        self.assertTrue(_is_aborted_tran_fail("FAIL ngspice tran:\nTimestep too small"))
        self.assertTrue(_is_aborted_tran_fail("FAIL ngspice tran stopped at 0.001 s of 0.012 s"))
        self.assertTrue(_is_aborted_tran_fail("FAIL ngspice review_job: tran simulation(s) aborted"))
        self.assertTrue(_is_aborted_tran_fail("prefix\nFAIL ngspice review_job: Timestep too small\n"))

    def test_helper_negative_controls(self):
        for sample in (
            "",
            "PASS",
            "FAIL ngspice: unrelated error",
            "gain -85 dB, H2..H7 0.00, gr_ss -1.2",
            "Traceback (most recent call last):",
        ):
            with self.subTest(sample=sample):
                self.assertFalse(_is_aborted_tran_fail(sample))

    @unittest.skipUnless(shutil.which("ngspice"), "ngspice is required for live K6/L11 test")
    def test_k6_and_l11_live_aborted_tran(self):
        env = dict(os.environ)
        env["GMK_ZENER_SPLIT"] = "0"
        env["GMK_NO_CACHE"] = "1"
        with tempfile.TemporaryDirectory(prefix="gmk_k6_l11_") as td:
            net_path = Path(td) / "z.net"
            net_path.write_text(Z2V4_NETLIST, encoding="utf-8")
            za = [
                str(net_path),
                "--models",
                str(AUDIO_STD_LIB),
                "--gnd",
                "0V",
                "--in",
                "IN",
                "--out",
                "OUT",
            ]

            rk = subprocess.run(
                [sys.executable, str(GMK_PY), "spice", "thd", *za,
                 "--levels", "-10", "--ppc", "2048", "--per", "12", "--ana", "4"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=td,
                env=env,
                timeout=180,
            )
            rk_out = rk.stdout + rk.stderr
            self.assertNotEqual(rk.returncode, 0, f"K6 spice thd rc=0: {rk_out}")
            self.assertTrue(_is_aborted_tran_fail(rk_out), f"K6 unexpected output: {rk_out}")
            self.assertNotIn("Traceback", rk.stderr)

            rg = subprocess.run(
                [sys.executable, str(GMK_PY), "spice", "gr", *za,
                 "--f", "1000", "--ppc", "2048", "--lo", "-10", "--hi", "10"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=td,
                env=env,
                timeout=180,
            )
            rg_out = rg.stdout + rg.stderr
            self.assertEqual(rg.returncode, 1, f"L11 spice gr rc={rg.returncode}: {rg_out}")
            self.assertTrue(_is_aborted_tran_fail(rg_out), f"L11 unexpected output: {rg_out}")
            self.assertNotIn("Traceback", rg.stderr)
            self.assertNotIn("gr_ss", rg.stdout)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
