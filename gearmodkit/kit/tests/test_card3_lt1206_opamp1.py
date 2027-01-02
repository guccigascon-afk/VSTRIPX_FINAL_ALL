#!/usr/bin/env python3
"""CARD-3 regression tests: built-in LT1206 registration in gmk.core.OPAMP1.

Verifies that LT1206 is recognised out of the box (without --models or --opamp)
by gmk.core.OPAMP1, gmk.core.opamp_layout(), gmk.py ac, and gmk.py dk op.

Usage: python3 -I gearmodkit/kit/tests/test_card3_lt1206_opamp1.py
"""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
TOOLS = KIT / "tools"
GMK = TOOLS / "gmk.py"

if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from gmk import core  # noqa: E402


class TestCard3Lt1206Opamp1(unittest.TestCase):
    def test_lt1206_in_builtin_opamp1(self) -> None:
        self.assertIn("LT1206", core.OPAMP1)
        self.assertNotIn("LT1206", core.OPAMP2)
        self.assertNotIn("LT1206", core.OPAMP4)

    def test_opamp_layout_lt1206(self) -> None:
        expected = (core.HALVES1, "7", "4", "A")
        self.assertEqual(core.opamp_layout("LT1206", "LT1206"), expected)
        self.assertEqual(core.opamp_layout("OPAMP", "LT1206"), expected)

    def test_cli_ac_and_dk_op_recognise_lt1206_without_extra_flags(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gmk_card3_lt1206_") as td:
            td_path = Path(td)
            net = td_path / "lt1206_follower.net"
            mtsv = td_path / "map.tsv"
            net.write_text(
                "# LT1206 unity follower\n"
                ".section MAIN 1\n"
                "U1 LT1206 LT1206 2=OUT 3=IN 4=V- 6=OUT 7=V+\n"
                "R1 R 100k 1=OUT 2=0V\n",
                encoding="utf-8",
            )
            mtsv.write_text(
                "V+\t-\trails\tbench\t15\n"
                "V-\t-\trails\tbench\t-15\n",
                encoding="utf-8",
            )

            r_ac = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(GMK),
                    "ac",
                    str(net),
                    "--in",
                    "IN",
                    "--out",
                    "OUT",
                    "--gnd",
                    "0V,V+,V-",
                ],
                capture_output=True,
                text=True,
                cwd=td,
                timeout=60,
            )
            out_ac = r_ac.stdout + r_ac.stderr
            self.assertEqual(r_ac.returncode, 0, f"gmk ac failed:\n{out_ac}")
            self.assertIn("1 kHz", out_ac)
            self.assertNotIn("OPAMP1/OPAMP2", out_ac)

            r_dk = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(GMK),
                    "dk",
                    "op",
                    str(net),
                    "--map",
                    str(mtsv),
                    "--gnd",
                    "0V,GND",
                    "--in",
                    "IN",
                    "--out",
                    "OUT",
                ],
                capture_output=True,
                text=True,
                cwd=td,
                timeout=60,
            )
            out_dk = r_dk.stdout + r_dk.stderr
            self.assertEqual(r_dk.returncode, 0, f"gmk dk op failed:\n{out_dk}")
            self.assertIn("op converged", out_dk)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
