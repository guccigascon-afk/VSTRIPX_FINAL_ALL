#!/usr/bin/env python3
"""TDD tests for M2-SPICE-GUARD: control_path(), review_job(), and --override REF=VAL."""
import contextlib
import io
import os
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import spice  # noqa: E402


SIMPLE_NET = """.section MAIN 1
R1 R 1k 1=IN 2=OUT
R2 R 10k 1=OUT 2=0V
C1 C 100n 1=OUT 2=0V
Q1 NPN 2N3904 C=OUT B=IN E=0V
"""


class TestControlPath(unittest.TestCase):
    def test_rejects_forbidden_metacharacters(self):
        bad_chars = ("'", '"', '$', '`', '\\', '{', '}')
        for ch in bad_chars:
            with self.subTest(char=repr(ch)):
                with self.assertRaises(SystemExit) as cm:
                    spice.control_path(f'/tmp/a{ch}b/models.lib')
                self.assertIn('FAIL', str(cm.exception.code))

    def test_rejects_windows_backslash_raw(self):
        with self.assertRaises(SystemExit) as cm:
            spice.control_path(r'C:\Users\Alice\models.lib')
        self.assertIn('FAIL', str(cm.exception.code))

    def test_rejects_ascii_control_chars(self):
        for ch in ('\x00', '\n', '\r', '\t', '\x1f', '\x7f'):
            with self.subTest(char=repr(ch)):
                with self.assertRaises(SystemExit) as cm:
                    spice.control_path(f'/tmp/a{ch}b/models.lib')
                self.assertIn('FAIL', str(cm.exception.code))

    def test_rejects_leading_tilde(self):
        for p in ('~/models.lib', '~alice/models.lib', '  ~/models.lib', '~'):
            with self.subTest(path=p):
                with self.assertRaises(SystemExit) as cm:
                    spice.control_path(p)
                self.assertIn('FAIL', str(cm.exception.code))

    def test_rejects_empty_path(self):
        with self.assertRaises(SystemExit) as cm:
            spice.control_path('')
        self.assertIn('FAIL', str(cm.exception.code))

    def test_allows_spaces_on_linux_and_windows(self):
        p = '/tmp/a b/my models (v1).lib'
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': ''}, clear=False):
            self.assertEqual(spice.control_path(p), p)
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': '1'}, clear=False):
            self.assertEqual(spice.control_path(p), p)

    def test_allows_utf8_vietnamese_on_linux_and_rejects_on_windows(self):
        vp = '/tmp/Nguyễn Văn Ạ/GMK kit (bản 1)/models.lib'
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': ''}, clear=False):
            self.assertEqual(spice.control_path(vp), vp)
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': '1'}, clear=False):
            with self.assertRaises(SystemExit) as cm:
                spice.control_path(vp)
            msg = str(cm.exception.code)
            self.assertIn('FAIL', msg)
            self.assertIn('non-ascii', msg.lower())

    def test_spice_deck_include_uses_control_path_windows_non_ascii(self):
        td = tempfile.mkdtemp(prefix='gmk_cp_')
        self.addCleanup(shutil.rmtree, td, True)
        sub = os.path.join(td, 'Nguyễn Văn Ạ')
        os.makedirs(sub)
        net = os.path.join(td, 't.net')
        lib = os.path.join(sub, 'm.lib')
        with open(net, 'w', encoding='utf-8') as fh:
            fh.write('.section MAIN 1\nR1 R 1k 1=IN 2=0V\n')
        with open(lib, 'w', encoding='utf-8') as fh:
            fh.write('* gmk: VERIFIED src=test\n.model 2N3904 NPN (IS=1e-14 BF=200)\n')
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': ''}, clear=False):
            deck, _, _ = spice.spice_deck(net, None, {}, lib, {}, {'0V', 'GND'}, [], 'V1 IN 0 0', '.op')
            self.assertIn('.include "', deck)
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': '1'}, clear=False):
            with self.assertRaises(SystemExit) as cm:
                spice.spice_deck(net, None, {}, lib, {}, {'0V', 'GND'}, [], 'V1 IN 0 0', '.op')
            self.assertIn('FAIL', str(cm.exception.code))

    def test_rejects_non_path_types_with_system_exit(self):
        for bad in (123, b'/tmp/m.lib', ['a'], object()):
            with self.subTest(bad=repr(bad)):
                with self.assertRaises(SystemExit) as cm:
                    spice.control_path(bad)
                self.assertIn('FAIL', str(cm.exception.code))
        self.assertEqual(spice.control_path(pathlib.Path('/tmp/clean/models.lib')), '/tmp/clean/models.lib')

    def test_inline_lib_include_validated_by_control_path(self):
        td = tempfile.mkdtemp(prefix='gmk_inl_cp_')
        self.addCleanup(shutil.rmtree, td, True)
        net = os.path.join(td, 't.net')
        lib = os.path.join(td, 't.lib')
        with open(net, 'w', encoding='utf-8') as fh:
            fh.write('.section MAIN 1\nV1 TRIODE 12AX7 P=OUT G=IN K=0V\nR1 R 100k 1=OUT 2=0V\n')
        triode_card = (
            '* gmk: VERIFIED src=t\n'
            '.model 12AX7 TRIODE (MU=100 EX=1.4 KG1=1060 KP=600 KVB=300 RGI=2000)\n'
        )
        bad_includes = [
            '.include "bad$quote.lib"',
            ".include 'bad$quote.lib'",
            '.include bad$quote.lib',
            '.INCLUDE "~/evil.lib"',
            '.include "unclosed.lib',
            '.include "a"b.lib"',
            '.inc "bad`cmd`.lib"',
            '.include',
        ]
        for line in bad_includes:
            with self.subTest(line=line):
                with open(lib, 'w', encoding='utf-8') as fh:
                    fh.write(triode_card + line + '\n')
                with self.assertRaises(SystemExit) as cm:
                    spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
                self.assertIn('FAIL', str(cm.exception.code))

        # Windows-only non-ASCII rejection & backslash normalization on embedded .include
        with open(lib, 'w', encoding='utf-8') as fh:
            fh.write(triode_card + '.include "Nguyễn Văn Ạ/sub.lib"\n')
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': ''}, clear=False):
            deck, _, _ = spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
            self.assertIn('.include "Nguyễn Văn Ạ/sub.lib"', deck)
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': '1'}, clear=False):
            with self.assertRaises(SystemExit) as cm:
                spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
            self.assertIn('non-ascii', str(cm.exception.code).lower())

        with open(lib, 'w', encoding='utf-8') as fh:
            fh.write(triode_card + '.include "C:\\Users\\Alice\\sub.lib"\n')
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': ''}, clear=False):
            with self.assertRaises(SystemExit) as cm:
                spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
            self.assertIn('FAIL', str(cm.exception.code))
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': '1'}, clear=False):
            deck, _, _ = spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
            self.assertIn('.include "C:\\Users\\Alice\\sub.lib"', deck)

        # Clean path with space & comment mentioning .include are both allowed
        with open(lib, 'w', encoding='utf-8') as fh:
            fh.write(triode_card + '.include "clean file.lib"\n* .include "bad$quote.lib"\n')
        deck, _, _ = spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
        self.assertIn('.include "clean file.lib"', deck)

    def test_inline_lib_dot_lib_validated_by_control_path(self):
        td = tempfile.mkdtemp(prefix='gmk_inl_lib_')
        self.addCleanup(shutil.rmtree, td, True)
        net = os.path.join(td, 't.net')
        lib = os.path.join(td, 't.lib')
        with open(net, 'w', encoding='utf-8') as fh:
            fh.write('.section MAIN 1\nV1 TRIODE 12AX7 P=OUT G=IN K=0V\nR1 R 100k 1=OUT 2=0V\n')
        triode_card = (
            '* gmk: VERIFIED src=t\n'
            '.model 12AX7 TRIODE (MU=100 EX=1.4 KG1=1060 KP=600 KVB=300 RGI=2000)\n'
        )
        bad_libs = [
            '.lib "bad$quote.lib" sec1',
            ".lib 'bad$quote.lib' sec1",
            '.lib ~/evil.lib sec',
            '.lib bad$quote.lib sec',
            '.LIB "bad`cmd`.lib" sec',
            '.lib\t"bad$quote.lib"\tsec1',
            '.lib "unclosed.lib sec1',
            '.lib "a"b.lib" sec1',
            '.lib "bad$quote.lib" sec1 ; trailing comment',
            '.lib "bad$quote.lib" ; comment',
            '.lib bad$quote.lib ; comment',
            '.lib ~/evil.lib ; comment',
        ]
        for line in bad_libs:
            with self.subTest(line=line):
                with open(lib, 'w', encoding='utf-8') as fh:
                    fh.write(triode_card + line + '\n')
                with self.assertRaises(SystemExit) as cm:
                    spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
                self.assertIn('FAIL spice control_path:', str(cm.exception.code))

        # Windows-only non-ASCII rejection on .lib <path> <section> (including ; comment)
        for na_line in ('.lib "Nguyễn/m.lib" sec', '.lib "Nguyễn/m.lib" ; comment'):
            with self.subTest(na_line=na_line):
                with open(lib, 'w', encoding='utf-8') as fh:
                    fh.write(triode_card + na_line + '\n')
                with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': ''}, clear=False):
                    deck, _, _ = spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
                    self.assertIn(na_line, deck)
                with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': '1'}, clear=False):
                    with self.assertRaises(SystemExit) as cm:
                        spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
                    msg = str(cm.exception.code)
                    self.assertIn('FAIL spice control_path:', msg)
                    self.assertIn('non-ascii', msg.lower())

        # Windows backslash normalization on quoted and unquoted .lib <path> <section>
        for win_line in ('.lib "C:\\Users\\Alice\\m.lib" sec1', '.lib C:\\Users\\Alice\\m.lib sec1'):
            with self.subTest(win_line=win_line):
                with open(lib, 'w', encoding='utf-8') as fh:
                    fh.write(triode_card + win_line + '\n')
                with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': ''}, clear=False):
                    with self.assertRaises(SystemExit) as cm:
                        spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
                    self.assertIn('FAIL spice control_path:', str(cm.exception.code))
                with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': '1'}, clear=False):
                    deck, _, _ = spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
                    self.assertIn(win_line, deck)

        # Safe quoted path with space, unquoted path with comment, 1-arg section header, and comment line are allowed
        allowed_block = (
            '.lib "safe path/m.lib" sec1\n'
            '.lib "safe path/m.lib" sec1 ; comment\n'
            '.lib safe.lib sec1 ; comment\n'
            '.lib sec1\n'
            '.lib sec2 ; header comment\n'
            '.endl sec2\n'
            '* .lib "bad$quote.lib" sec1\n'
        )
        with open(lib, 'w', encoding='utf-8') as fh:
            fh.write(triode_card + allowed_block)
        with mock.patch.dict(os.environ, {'GMK_PROBE_WINDOWS': ''}, clear=False):
            deck, _, _ = spice.spice_deck(net, None, {}, lib, {}, {'0V'}, [], 'V1 IN 0 0', '.op')
            self.assertIn('.lib "safe path/m.lib" sec1', deck)
            self.assertIn('.lib "safe path/m.lib" sec1 ; comment', deck)
            self.assertIn('.lib safe.lib sec1 ; comment', deck)
            self.assertIn('.lib sec1', deck)
            self.assertIn('.lib sec2 ; header comment', deck)


class TestReviewJob(unittest.TestCase):
    def test_accepts_clean_log(self):
        clean = (
            'Circuit: * test\n'
            'Doing analysis at TEMP = 27.000000 and TNOM = 27.000000\n'
            'No. of Data Rows : 101\n'
            'Total analysis time (seconds) = 0.01\n'
        )
        self.assertEqual(spice.review_job(clean), [])
        self.assertEqual(spice.review_job(''), [])
        self.assertEqual(spice.review_job(None), [])

    def test_rejects_fatal_ngspice_lines(self):
        fatals = [
            'doAnalyses: TRAN:  Timestep too small; time = 0.001, timestep = 1e-18',
            'run simulation(s) aborted',
            'Error: no convergence in DC transfer curves',
            'Warning: singular matrix:  check nodes n1 and n2',
            'Simulation aborted due to error',
            'analysis aborted',
            'Internal Error: invalid node index',
            'doAnalyses: OP: failed',
        ]
        for line in fatals:
            with self.subTest(line=line):
                with self.assertRaises(SystemExit) as cm:
                    spice.review_job(f'Circuit: * test\n{line}\n')
                msg = str(cm.exception.code)
                self.assertIn('FAIL ngspice review_job', msg)
                self.assertIn(line.strip()[:20], msg)

    def test_run_ngspice_calls_review_job(self):
        clean_deck = '* t\nR1 1 0 1k\n.op\n.end\n'
        fake = mock.Mock(stdout='Circuit: * t\n', stderr='doAnalyses: TRAN: Timestep too small\n', returncode=0)
        with mock.patch.object(spice, 'ngspice_bin', return_value='/usr/bin/ngspice'), \
                mock.patch.object(spice, 'run_cmd', return_value=fake):
            with self.assertRaises(SystemExit) as cm:
                spice.run_ngspice(clean_deck)
        self.assertIn('FAIL ngspice review_job', str(cm.exception.code))

    def test_ignores_comment_lines_in_log(self):
        log = '* comment mentioning singular matrix and timestep too small\nCircuit: * ok\n'
        self.assertEqual(spice.review_job(log), [])

    def test_ignores_circuit_title_and_note_lines(self):
        log = (
            'Circuit: * singular matrix test\n'
            'circuit: timestep too small demo\n'
            'Note: check if no convergence occurs\n'
            'NOTE: internal error fallback info\n'
        )
        self.assertEqual(spice.review_job(log), [])

    def test_rejects_failed_to_converge(self):
        for line in ('OP failed to converge', 'TRAN failed to converge at t=0.001'):
            with self.subTest(line=line):
                with self.assertRaises(SystemExit) as cm:
                    spice.review_job(f'Circuit: * test\n{line}\n')
                msg = str(cm.exception.code)
                self.assertIn('FAIL ngspice review_job', msg)
                self.assertIn('failed to converge', msg.lower())


class TestOverride(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_ovr_')
        self.addCleanup(shutil.rmtree, self.td, True)
        self.net = os.path.join(self.td, 'c.net')
        self.lib = os.path.join(self.td, 'm.lib')
        with open(self.net, 'w', encoding='utf-8') as fh:
            fh.write(SIMPLE_NET)
        with open(self.lib, 'w', encoding='utf-8') as fh:
            fh.write('* gmk: VERIFIED src=test\n.model 2N3904 NPN (IS=1e-14 BF=200)\n')

    def test_spice_deck_single_and_multi_override(self):
        deck0, _, _ = spice.spice_deck(self.net, None, {}, self.lib, {}, {'0V', 'GND'}, [], 'V1 IN 0 0', '.op')
        self.assertIn('RR1 IN OUT 1000.0', deck0)
        self.assertIn('CC1 OUT 0 1e-07', deck0)

        deck1, _, _ = spice.spice_deck(
            self.net, None, {}, self.lib, {}, {'0V', 'GND'}, [], 'V1 IN 0 0', '.op',
            overrides={'R1': '4k7'},
        )
        self.assertIn('RR1 IN OUT 4700.0', deck1)
        self.assertIn('RR2 OUT 0 10000.0', deck1)
        self.assertIn('QQ1 OUT IN 0 2N3904', deck1)

        deck2, _, _ = spice.spice_deck(
            self.net, None, {}, self.lib, {}, {'0V', 'GND'}, [], 'V1 IN 0 0', '.op',
            overrides='r1=2k,C1=220n',
        )
        self.assertIn('RR1 IN OUT 2000.0', deck2)
        self.assertIn('CC1 OUT 0 2.2e-07', deck2)

    def test_cmd_spice_deck_override_comma_and_repeated(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            spice.cmd_spice(['deck', self.net, '--models', self.lib, '--override', 'R1=3k3,C1=47n'])
        out = buf.getvalue()
        self.assertIn('RR1 IN OUT 3300.0', out)
        self.assertIn('CC1 OUT 0 4.7e-08', out)

        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            spice.cmd_spice(['deck', self.net, '--models', self.lib, '--override', 'R1=2k2', '--override', 'R2=22k'])
        out2 = buf2.getvalue()
        self.assertIn('RR1 IN OUT 2200.0', out2)
        self.assertIn('RR2 OUT 0 22000.0', out2)

    def test_override_rejects_malformed_and_invalid(self):
        bad_specs = [
            'R1',
            'R1=',
            '=1k',
            'R1=abc',
            'R1=-1k',
            'R1=0',
            'R1=1k,R1=2k',
            'R1=1k,',
            '',
        ]
        for spec in bad_specs:
            with self.subTest(spec=spec):
                with self.assertRaises(SystemExit) as cm:
                    spice.cmd_spice(['deck', self.net, '--models', self.lib, '--override', spec])
                self.assertIn('FAIL', str(cm.exception.code))

    def test_override_rejects_unknown_ref_and_non_valued_part(self):
        with self.assertRaises(SystemExit) as cm:
            spice.spice_deck(
                self.net, None, {}, self.lib, {}, {'0V', 'GND'}, [], 'V1 IN 0 0', '.op',
                overrides='R999=1k',
            )
        self.assertIn('FAIL', str(cm.exception.code))
        self.assertIn('R999', str(cm.exception.code))

        with self.assertRaises(SystemExit) as cm2:
            spice.spice_deck(
                self.net, None, {}, self.lib, {}, {'0V', 'GND'}, [], 'V1 IN 0 0', '.op',
                overrides='Q1=1k',
            )
        self.assertIn('FAIL', str(cm2.exception.code))
        self.assertIn('Q1', str(cm2.exception.code))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
