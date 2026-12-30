#!/usr/bin/env python3
"""TDD unit tests for Wave 5 Workstream B: doctor --arsenal, gmk.py digitize, ear .frd/.zma/wav_to_fr, fit_curve .utd Ig+Welford."""
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(TESTS_DIR)
TOOLS_DIR = os.path.join(KIT_DIR, 'tools')
GMK_PY = os.path.join(TOOLS_DIR, 'gmk.py')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import ear as gmk_ear
import fit_curve


class TestDoctorArsenal(unittest.TestCase):
    def test_doctor_arsenal_flag_runs_and_reports_probes(self):
        r = subprocess.run(
            [sys.executable, '-I', GMK_PY, 'doctor', '--arsenal'],
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = r.stdout
        self.assertRegex(out, r'digitizer=(OK|MISSING)')
        self.assertIn('arsenal', out.lower())
        self.assertIn('vtspicer', out.lower())
        self.assertIn('(oop)', out)
        self.assertNotIn('aliasingMeasurement', out)
        self.assertIn('dawdreamer', out.lower())


class TestDigitizeCLI(unittest.TestCase):
    def test_digitize_help_wired_in_gmk_py(self):
        r = subprocess.run(
            [sys.executable, '-I', GMK_PY, 'digitize', '--help'],
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('digitize', r.stdout.lower())
        self.assertIn('overlay', r.stdout.lower())


class TestEarFrdZmaWavToFr(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_ear_m3b_')

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_read_frd_and_zma(self):
        frd_p = os.path.join(self.td, 'resp.frd')
        with open(frd_p, 'w', encoding='utf-8') as fh:
            fh.write('* FRD response\n20.0 -0.5 12.0\n1000.0 0.0 0.0\n20000.0 -1.2 -35.0\n')
        f, db, ph = gmk_ear.read_frd(frd_p)
        self.assertEqual(f, [20.0, 1000.0, 20000.0])
        self.assertEqual(db, [-0.5, 0.0, -1.2])
        self.assertEqual(ph, [12.0, 0.0, -35.0])

        zma_p = os.path.join(self.td, 'imp.zma')
        with open(zma_p, 'w', encoding='utf-8') as fh:
            fh.write('# ZMA impedance\n20 600.0 5.0\n1000 610.0 1.0\n20000 720.0 -10.0\n')
        fz, zm, pz = gmk_ear.read_frd(zma_p)
        self.assertEqual(fz, [20.0, 1000.0, 20000.0])
        self.assertAlmostEqual(zm[0], 600.0)
        self.assertAlmostEqual(pz[2], -10.0)

        # read_fr delegates .frd cleanly
        f2, db2, ph2 = gmk_ear.read_fr(frd_p)
        self.assertEqual(f2, f)
        self.assertEqual(db2, db)

    def test_wav_to_fr_synthetic_flat_gain(self):
        rng = np.random.default_rng(42)
        fs = 48000
        xa = rng.normal(0.0, 0.2, size=fs)
        xb = xa * (10.0 ** (-6.0 / 20.0))  # exact -6.0 dB flat
        f, db, deg = gmk_ear.wav_to_fr(xa, xb, fs)
        self.assertGreater(len(f), 50)
        self.assertAlmostEqual(float(np.median(db)), -6.0, places=2)
        self.assertLess(float(np.max(np.abs(deg))), 0.5)


class TestUtdIgAndWelford(unittest.TestCase):
    def test_welford_stats(self):
        n, mean, var = fit_curve.welford_stats([2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0])
        self.assertEqual(n, 8)
        self.assertAlmostEqual(mean, 5.0, places=9)
        self.assertAlmostEqual(var, 4.0, places=9)

    def test_read_utd_with_ig_column(self):
        lines = [
            'Point Curve Ia (mA) Is (mA) Ig (mA) Vg (V) Va (V) Vs (V) Vf (V)',
            '1 1 2.0 0.0 0.05 -1.0 100.0 0.0 6.3',
            '2 1 4.0 0.0 0.15 -1.0 200.0 0.0 6.3',
        ]
        arr = fit_curve._read_utd('sample.utd', lines, 'triode')
        self.assertEqual(arr.shape, (2, 3))
        self.assertAlmostEqual(arr[0, 0], -1.0)
        self.assertAlmostEqual(arr[0, 1], 100.0)
        self.assertAlmostEqual(arr[0, 2], 2e-3)
        self.assertIsNotNone(getattr(fit_curve._read_utd, 'last_ig', None))
        self.assertEqual(len(fit_curve._read_utd.last_ig), 2)
        self.assertAlmostEqual(float(fit_curve._read_utd.last_ig[1]), 0.15e-3)
        stats = getattr(fit_curve._read_utd, 'last_stats', None)
        self.assertIsNotNone(stats)
        self.assertEqual(stats['ia'][0], 2)
        self.assertAlmostEqual(stats['ia'][1], 3e-3, places=9)
        self.assertEqual(stats['ig'][0], 2)
        self.assertAlmostEqual(stats['ig'][1], 0.10e-3, places=9)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
