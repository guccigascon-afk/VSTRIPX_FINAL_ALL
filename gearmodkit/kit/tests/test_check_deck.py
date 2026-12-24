#!/usr/bin/env python3
"""TDD tests for Phase 2.2b check_deck lint tool:
  1. SPICE 1M = milli trap (resistors/passive components with 1M, 2.2M, 10M FAIL; 1Meg, 1mH, 1mF, 10mohm PASS)
  2. Pin-order mismatch (BJT C B E vs E B C / B C E; JFET D G S; Triode P G K vs A G K; Op-amp pin count/order vs audio_std.lib / .SUBCKT)
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK_DECK = os.path.join(KIT, 'tools', 'extra', 'check_deck.py')
AUDIO_LIB = os.path.join(KIT, 'models', 'audio_std.lib')


def run_cli(deck_text, lib_path=None):
    td = tempfile.mkdtemp(prefix='gmk_cd_')
    try:
        dp = os.path.join(td, 'deck.cir')
        with open(dp, 'w', encoding='utf-8') as f:
            f.write(deck_text)
        cmd = [sys.executable, CHECK_DECK, dp]
        if lib_path:
            cmd += ['--lib', lib_path]
        return subprocess.run(cmd, capture_output=True, text=True)
    finally:
        shutil.rmtree(td, ignore_errors=True)


class TestCheckDeckMTrap(unittest.TestCase):
    def test_resistor_1M_fails(self):
        r = run_cli('* test\nR1 in 0 1M\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('1M', r.stdout + r.stderr)

    def test_resistor_2p2M_fails(self):
        r = run_cli('* test\nR2 a b 2.2M\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('2.2M', r.stdout + r.stderr)

    def test_resistor_10M_fails(self):
        r = run_cli('* test\nR3 a b 10M\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('10M', r.stdout + r.stderr)

    def test_resistor_1Meg_passes(self):
        r = run_cli('* test\nR1 in 0 1Meg\nR2 a b 2.2MEG\nR3 c d 10meg\n.end\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_resistor_explicit_mohm_passes(self):
        r = run_cli('* test\nRsense in out 10mohm\n.end\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_inductor_cap_milli_with_unit_passes(self):
        r = run_cli('* test\nL1 a b 1mH\nC1 b 0 1mF\nL2 c d 4.7m\n.end\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_cap_bare_uppercase_M_fails(self):
        r = run_cli('* test\nC1 a b 10M\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)


class TestCheckDeckPinOrder(unittest.TestCase):
    def test_bjt_ebc_subckt_fails(self):
        r = run_cli('* bjt\n.SUBCKT MY_NPN E B C\nQ1 C B E 2N3904\n.ENDS\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_bjt_bce_instance_fails(self):
        r = run_cli('* bjt\nQ1 b c e 2N3904\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_bjt_cbe_passes(self):
        r = run_cli('* bjt\nQ1 c b e 2N3904\n.end\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_jfet_gds_fails(self):
        r = run_cli('* jfet\nJ1 g d s 2N5485\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_jfet_dgs_passes(self):
        r = run_cli('* jfet\nJ1 d g s 2N5485\n.end\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_triode_pkg_vs_swapped_fails(self):
        r = run_cli('* triode\n.SUBCKT T12AX7 P G K\n.ENDS\nX1 p k g T12AX7\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_triode_agk_swapped_fails(self):
        r = run_cli('* triode\n.SUBCKT T12AU7 A G K\n.ENDS\nX1 a k g T12AU7\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_triode_pgk_and_agk_valid_pass(self):
        r = run_cli('* triode\n.SUBCKT T12AX7 P G K\n.ENDS\nX1 a g k T12AX7\n.end\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_opamp_pin_count_mismatch_fails(self):
        r = run_cli('* opamp\nX1 in_p in_m out OPA2134\n.end\n', lib_path=AUDIO_LIB)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_opamp_pin_order_swapped_fails(self):
        r = run_cli('* opamp\nX1 out in_p in_m vcc vee OPA2134\n.end\n', lib_path=AUDIO_LIB)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_opamp_5pin_valid_passes(self):
        r = run_cli('* opamp\nX1 in_p in_m vcc vee out OPA2134\n.end\n', lib_path=AUDIO_LIB)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
