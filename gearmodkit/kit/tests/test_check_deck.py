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


class TestCheckDeckMTrapForms(unittest.TestCase):
    """ngspice reads every one of these as 1e-3; tube subcircuits keep such values in parameter lists."""
    def test_every_way_to_write_a_mega_with_M(self):
        for l in ('R1 a b R=1M', 'R1 a b R = 1M', 'R1 a b .5M', 'R1 a b 1M0', 'R1 a b {1M}', 'R1 a b {2*1M}', 'R1 a b RMOD 1M', 'R1 a b 1M tc=1e-3', 'C1 a b C=1M', '.PARAM RG=1M', '.PARAM RG = 2 * 1M', '.PARAM RG {1M}', '.param rg = 1m',
                  '.SUBCKT T P G K PARAMS: MU=100 RGI=1M', 'X1 p g k T PARAMS: RGI=2M'):
            r = run_cli('* t\n' + l + '\n'); self.assertEqual(r.returncode, 1, l); self.assertIn('M_TRAP', r.stderr, l)

    def test_other_values_are_not_flagged(self):
        for l in ('R1 a b R=1Meg', 'R1 a b {1Meg*2}', 'R1 a b {RM}', 'R1 a b 10k M=2', 'R1 a b 4mohm', 'C1 a b C=1mF', 'L1 a b 1m', '.PARAM RG=1MEG LK=1m MU=100', '.param K2M=3', '.param rise=1m', '.PARAM Rdson=17m ratio=5m rate=2m', 'X1 a b S RSER=20m', 'R1 a b 1k $ was 1M', '.PARAM A=1K B=1MEG',
                  '.SUBCKT T P G K PARAMS: MU=100 RGI=2000 CCG=1.6P', 'X1 p g k T PARAMS: RGI=1MEG'):
            r = run_cli('* t\n' + l + '\n'); self.assertEqual(r.returncode, 0, l + r.stderr)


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


class TestDeckRealDecks(unittest.TestCase):
    def test_spice_reads_1M_as_milli_in_ngspice(self):
        # The premise of the whole M rule, checked on the simulator and not on our word
        ng = shutil.which('ngspice')
        if not ng:
            self.skipTest('ngspice not installed')
        with tempfile.TemporaryDirectory(prefix='gmk_cdn_') as td:
            with open(os.path.join(td, 'a.cir'), 'w', encoding='utf-8') as f:
                f.write('* t\nI1 0 a 1\nR1 a 0 1M\nI2 0 b 1u\nR2 b 0 1Meg\n.control\nop\nprint v(a) v(b)\nquit 0\n.endc\n.end\n')
            o = subprocess.run([ng, '-b', 'a.cir'], capture_output=True, text=True, cwd=td, timeout=60).stdout
        v = [float(l.split('=')[1]) for l in o.splitlines() if l.startswith('v(')]
        self.assertEqual([round(x, 6) for x in v], [0.001, 1.0], o)

    def test_decks_written_by_the_kit_are_not_flagged(self):
        fx = os.path.join(os.path.dirname(KIT), 'fixtures', 'bridge_suite')
        n = 0
        for net in ('ce_bjt.net', 'triode_12ax7.net', 'jfet_cs.net', 'xfmr_amp.net'):
            r = subprocess.run([sys.executable, '-I', os.path.join(KIT, 'tools', 'gmk.py'), 'spice', 'deck', os.path.join(fx, net), '--models', os.path.join(fx, 'models.lib'),
                                '--map', os.path.join(fx, 'sync_map.tsv')], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, net + r.stdout + r.stderr)
            c = run_cli(r.stdout)
            self.assertEqual(c.returncode, 0, net + c.stdout + c.stderr)
            n += 1
        self.assertEqual(n, 4)

    def test_value_split_over_a_continuation_line_is_still_read(self):
        r = run_cli('* t\nR1 a b\n+ 1M\n.end\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('R1', r.stderr)

    def test_control_block_and_comments_are_ignored(self):
        r = run_cli('* R9 a b 1M\nR1 a b 1k ; was 1M\n.control\nR2 a b 1M\n.endc\n.end\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestCheckDeckEmptyOrGarbage(unittest.TestCase):
    """A8.3: empty files, comment-only files, and non-SPICE garbage must fail-closed."""
    def test_empty_file_fails(self):
        r = run_cli('')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('FAIL', r.stderr)

    def test_whitespace_only_file_fails(self):
        r = run_cli('   \n\t\n  \r\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('FAIL', r.stderr)

    def test_comment_only_file_fails(self):
        r = run_cli('* just a comment\n; another comment\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('FAIL', r.stderr)

    def test_plain_prose_garbage_fails(self):
        r = run_cli(
            'This is a plain text README file.\n'
            'It has no SPICE elements or directives.\n'
            'Just random prose about audio plugins.\n'
        )
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('FAIL', r.stderr)

    def test_random_tokens_garbage_fails(self):
        r = run_cli('hello world\nfoo bar baz\n12345 67890\n')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('FAIL', r.stderr)

    def test_minimal_valid_source_and_diode_deck_passes(self):
        r = run_cli('* minimal\nV1 in 0 1\nD1 in out 1N4148\n.end\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
