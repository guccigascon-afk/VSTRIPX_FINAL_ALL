#!/usr/bin/env python3
"""Regression tests for finite numeric validation in gmk.dk.xfmr_spec.

Covers parse_spec, parse_fr, and fit_xfmr fail-closed handling of inf, -inf,
nan, and overflowing numeric strings (e.g. 1e400, 1e999, 400-digit literals).

Usage:
    python3 -X utf8 -I gearmodkit/kit/tests/test_xfmr_spec.py
    python3 -X utf8 -I gearmodkit/kit/tests/test_xfmr_spec.py gearmodkit/kit/tools/gmk.py
"""
import contextlib
import io
import math
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
if len(sys.argv) > 1 and sys.argv[1].endswith('gmk.py'):
    TOOLS_DIR = Path(sys.argv[1]).resolve().parent
else:
    TOOLS_DIR = KIT_DIR / 'tools'

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk.dk import xfmr_spec  # noqa: E402

NET = (
    '.section MAIN 1\n'
    'T1 XFMR 1:1 P1_TOP=IN P1_BOTTOM=0V S1_TOP=OUT S1_BOTTOM=0V\n'
    'R1 R 10k 1=OUT 2=0V\n'
)

BIG_INT = '9' * 400


def _capture_fail(fn, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            fn(*args)
        except SystemExit as exc:
            msg = buf.getvalue()
            if isinstance(exc.code, str) and exc.code:
                msg = (msg + '\n' + exc.code).strip()
            return exc.code, msg
    return None, buf.getvalue()


class TestParseSpecIsFinite(unittest.TestCase):
    def _assert_fails(self, spec):
        rc, out = _capture_fail(xfmr_spec.parse_spec, spec)
        self.assertIsNotNone(rc, f'expected SystemExit for {spec!r}, but it was accepted')
        self.assertNotEqual(rc, 0, f'expected nonzero rc for {spec!r}, got {rc}: {out!r}')
        self.assertIn('FAIL', out, f'expected FAIL message for {spec!r}, got {out!r}')

    def test_valid_specs_accepted(self):
        d = xfmr_spec.parse_spec('1% 0dBu 30Hz rs=600 rl=10k')
        self.assertEqual(d['thd'], 1.0)
        self.assertFalse(d['limit'])
        self.assertEqual(d['lev'], 0.0)
        self.assertEqual(d['f'], 30.0)
        self.assertEqual(d['rs'], 600.0)
        self.assertEqual(d['rl'], 10000.0)
        self.assertTrue(all(math.isfinite(d[k]) for k in ('thd', 'lev', 'f', 'rs', 'rl')))

        d2 = xfmr_spec.parse_spec('< 0.5% -6dBm@600 1kHz rs=0 pri=P1 sec=S1')
        self.assertTrue(d2['limit'])
        self.assertAlmostEqual(d2['lev'], -6.0, places=6)
        self.assertEqual(d2['f'], 1000.0)
        self.assertEqual(d2['rs'], 0.0)
        self.assertIsNone(d2['rl'])
        self.assertEqual(d2['pri'], 'P1')
        self.assertEqual(d2['sec'], 'S1')

    def test_rejects_nonfinite_rs_and_rl(self):
        bad_vals = ('1e400', '1e999', '-1e400', 'inf', '-inf', 'nan')
        for val in bad_vals:
            with self.subTest(field='rs', val=val):
                self._assert_fails(f'1% 0dBu 30Hz rs={val} rl=10k')
            with self.subTest(field='rl', val=val):
                self._assert_fails(f'1% 0dBu 30Hz rs=600 rl={val}')

    def test_rejects_nonfinite_dbm_ohm(self):
        for val in (BIG_INT, 'inf', '-inf', 'nan', '0', '-600'):
            with self.subTest(field='ohm', val=val[:16]):
                rc, out = _capture_fail(xfmr_spec.parse_spec, f'1% 0dBm@{val} 30Hz rs=600 rl=10k')
                self.assertIsNotNone(rc)
                self.assertNotEqual(rc, 0, out)
                self.assertIn('FAIL', out, out)
                self.assertIn('dBm needs its ohms', out, out)
        for val in ('1e400', '1e999'):
            with self.subTest(field='ohm', val=val):
                self._assert_fails(f'1% 0dBm@{val} 30Hz rs=600 rl=10k')

    def test_rejects_dbm_without_ohms(self):
        rc, out = _capture_fail(xfmr_spec.parse_spec, '1% 0dBm 30Hz rs=600 rl=10k')
        self.assertIsNotNone(rc)
        self.assertNotEqual(rc, 0, out)
        self.assertIn('FAIL', out, out)
        self.assertIn('dBm needs its ohms', out, out)

    def test_rejects_nonfinite_thd_lev_f(self):
        cases = (
            ('thd', f'{BIG_INT}% 0dBu 30Hz rs=600 rl=10k'),
            ('thd_word', 'inf% 0dBu 30Hz rs=600 rl=10k'),
            ('thd_nan', 'nan% 0dBu 30Hz rs=600 rl=10k'),
            ('lev_pos', f'1% {BIG_INT}dBu 30Hz rs=600 rl=10k'),
            ('lev_neg', f'1% -{BIG_INT}dBu 30Hz rs=600 rl=10k'),
            ('f_huge', f'1% 0dBu {BIG_INT}Hz rs=600 rl=10k'),
            ('f_khz_overflow', f'1% 0dBu {"1" + "0" * 306}kHz rs=600 rl=10k'),
        )
        for name, spec in cases:
            with self.subTest(case=name):
                self._assert_fails(spec)


class TestParseFrIsFinite(unittest.TestCase):
    def _assert_fails(self, spec):
        rc, out = _capture_fail(xfmr_spec.parse_fr, spec)
        self.assertIsNotNone(rc, f'expected SystemExit for {spec!r}, but it was accepted')
        self.assertNotEqual(rc, 0, f'expected nonzero rc for {spec!r}, got {rc}: {out!r}')
        self.assertIn('FAIL', out, f'expected FAIL message for {spec!r}, got {out!r}')

    def test_valid_fr_spec_accepted(self):
        d = xfmr_spec.parse_fr('rs=600 rl=6k ref=1kHz tol=0.5dB pri=series sec=parallel')
        self.assertEqual(d['rs'], 600.0)
        self.assertEqual(d['rl'], 6000.0)
        self.assertEqual(d['ref'], 1000.0)
        self.assertEqual(d['tol'], 0.5)
        self.assertEqual(d['pri'], 'series')
        self.assertEqual(d['sec'], 'parallel')

    def test_rejects_nonfinite_fields(self):
        bad_vals = ('1e400', '1e999', '-1e400', 'inf', '-inf', 'nan')
        for val in bad_vals:
            with self.subTest(field='rs', val=val):
                self._assert_fails(f'rs={val} rl=6k')
            with self.subTest(field='rl', val=val):
                self._assert_fails(f'rs=600 rl={val}')
            with self.subTest(field='ref', val=val):
                self._assert_fails(f'rs=600 rl=6k ref={val}')
            with self.subTest(field='tol', val=val):
                self._assert_fails(f'rs=600 rl=6k tol={val}')


class TestFitXfmrIsFinite(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_k12_')
        self.addCleanup(shutil.rmtree, self.td, True)
        self.net = os.path.join(self.td, 't.net')
        with open(self.net, 'w', encoding='utf-8') as fh:
            fh.write(NET)
        self.map_path = os.path.join(self.td, 'm.tsv')
        with open(self.map_path, 'w', encoding='utf-8') as fh:
            fh.write(
                'T1_LM\t-\tsrc\tUNVERIFIED\t1.5\n'
                'T1_DCR_P\t-\tsrc\tUNVERIFIED\t25\n'
                'T1_DCR_S\t-\tsrc\tUNVERIFIED\t25\n'
            )

    def _run_fit_with_fx(self, fx):
        opt = {
            '--map': self.map_path,
            '--board': None,
            '--csv': None,
        }
        with mock.patch.object(xfmr_spec, 'fixtures', return_value=[fx]):
            with mock.patch.object(xfmr_spec.tempfile, 'mkdtemp', side_effect=AssertionError('entered temp circuit with non-finite parameter')):
                return _capture_fail(xfmr_spec.fit_xfmr, self.net, opt, 'T1', ['1% 0dBu 30Hz rs=600 rl=10k'], 'src1')

    def test_rejects_nonfinite_lm_direct(self):
        for bad in (float('nan'), float('inf'), float('-inf'), -1.0, 0.0):
            with self.subTest(lm=bad):
                fx = {'T1_LM': bad, 'T1_DCR_P': 25.0, 'T1_DCR_S': 25.0}
                rc, out = self._run_fit_with_fx(fx)
                self.assertNotEqual(rc, 0, out)
                self.assertIn('FAIL', out, out)
                self.assertIn('T1_LM', out, out)

    def test_rejects_nonfinite_lm_in_map_file(self):
        for bad in ('nan', 'inf', '-inf', '1e400', '-1e400'):
            with self.subTest(lm=bad):
                mp = os.path.join(self.td, 'bad.tsv')
                with open(mp, 'w', encoding='utf-8') as fh:
                    fh.write(
                        f'T1_LM\t-\tsrc\tUNVERIFIED\t{bad}\n'
                        'T1_DCR_P\t-\tsrc\tUNVERIFIED\t25\n'
                        'T1_DCR_S\t-\tsrc\tUNVERIFIED\t25\n'
                    )
                opt = {'--map': mp, '--board': None, '--csv': None}
                rc, out = _capture_fail(xfmr_spec.fit_xfmr, self.net, opt, 'T1', ['1% 0dBu 30Hz rs=600 rl=10k'], 'src1')
                self.assertNotEqual(rc, 0, out)
                self.assertIn('FAIL', out, out)


    def test_rejects_nonfinite_fx_params(self):
        for key in ('T1_DCR_P', 'T1_DCR_S', 'T1_K', 'T1_C', 'T1_HYST'):
            for bad in (float('nan'), float('inf'), float('-inf')):
                with self.subTest(key=key, val=bad):
                    fx = {'T1_LM': 1.5, 'T1_DCR_P': 25.0, 'T1_DCR_S': 25.0, key: bad}
                    rc, out = self._run_fit_with_fx(fx)
                    self.assertNotEqual(rc, 0, out)
                    self.assertIn('FAIL', out, out)
                    self.assertIn(key, out, out)


class TestFitXfmrFrIsFinite(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_k12fr_')
        self.addCleanup(shutil.rmtree, self.td, True)
        self.net = os.path.join(self.td, 't.net')
        with open(self.net, 'w', encoding='utf-8') as fh:
            fh.write(NET)
        self.map_path = os.path.join(self.td, 'm.tsv')
        with open(self.map_path, 'w', encoding='utf-8') as fh:
            fh.write(
                'T1_DCR_P\t-\tsrc\tUNVERIFIED\t25\n'
                'T1_DCR_S\t-\tsrc\tUNVERIFIED\t25\n'
            )
        self.csv_path = os.path.join(self.td, 'fr.csv')
        with open(self.csv_path, 'w', encoding='utf-8') as fh:
            fh.write(
                'f_hz,db\n'
                '20,-1.0\n'
                '100,-0.2\n'
                '1000,0.0\n'
                '10000,-0.2\n'
                '20000,-0.5\n'
            )

    def _run_fit_fr_with_fx(self, fx):
        opt = {
            '--map': self.map_path,
            '--board': None,
            '--csv': None,
        }
        with mock.patch.object(xfmr_spec, 'fixtures', return_value=[fx]):
            with mock.patch.object(xfmr_spec.tempfile, 'mkdtemp', side_effect=AssertionError('entered temp circuit with non-finite parameter')):
                return _capture_fail(xfmr_spec.fit_xfmr_fr, self.net, opt, 'T1', [self.csv_path], ['rs=600 rl=6k'], 'src1')

    def test_rejects_nonfinite_fx_params(self):
        for key in ('T1_DCR_P', 'T1_DCR_S', 'T1_K', 'T1_C', 'T1_HYST'):
            for bad in (float('nan'), float('inf'), float('-inf')):
                with self.subTest(key=key, val=bad):
                    fx = {'T1_DCR_P': 25.0, 'T1_DCR_S': 25.0, key: bad}
                    rc, out = self._run_fit_fr_with_fx(fx)
                    self.assertNotEqual(rc, 0, out)
                    self.assertIn('FAIL', out, out)
                    self.assertIn(key, out, out)


class TestParseSpecScientificNotation(unittest.TestCase):
    def test_accepts_scientific_notation_thd_freq_and_level(self):
        d = xfmr_spec.parse_spec('1e-1% 0dBu 1e2Hz rs=600 rl=10k')
        self.assertAlmostEqual(d['thd'], 0.1, places=9)
        self.assertAlmostEqual(d['f'], 100.0, places=9)
        self.assertEqual(d['lev'], 0.0)

        d2 = xfmr_spec.parse_spec('1E-1% 1e1dBu 1e+2Hz rs=600 rl=10k')
        self.assertAlmostEqual(d2['thd'], 0.1, places=9)
        self.assertAlmostEqual(d2['lev'], 10.0, places=9)
        self.assertAlmostEqual(d2['f'], 100.0, places=9)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])

