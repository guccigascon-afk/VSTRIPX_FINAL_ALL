#!/usr/bin/env python3
"""TDD unit tests for OPAMP in core.CURVE_TYPES and core.curve_evidence_err (S12c / F-05).
Usage:
    python3 -I gearmodkit/kit/tests/test_curve_types_opamp.py
    python3 -W error::ResourceWarning -m unittest -v gearmodkit/kit/tests/test_curve_types_opamp.py
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import dk_engine as _dk
from gmk import core

GMK_PY = os.path.join(TOOLS, 'gmk.py')
FIT_CURVE_PY = os.path.join(TOOLS, 'fit_curve.py')

EXPECTED_CURVE_TYPES = {
    'D', 'NPN', 'PNP', 'NJF', 'PJF', 'TRIODE', 'PENTODE',
    'OPTO', 'VCA', 'OTA', 'NMOS', 'PMOS', 'OPAMP',
}


def _opamp_dc_vout(vid, vsup, a0, gbw, vhr, sr):
    """Exact DC steady-state Vout matching gmk/spice.py:451-458 and dk_engine.py:326,657-673."""
    vhalf = vsup - vhr
    vsl = sr * a0 / (2.0 * math.pi * gbw)
    drive = vsl * math.tanh(a0 * vid / vsl)
    lim = _dk.AW_SPAN * vhalf
    aw = vsl / (_dk.AW_OVER * vhalf)
    if abs(drive) <= lim:
        x = drive
    else:
        s = 1.0 if drive > 0 else -1.0
        x = s * (abs(drive) + aw * lim) / (1.0 + aw)
    return vhalf * math.tanh(x / vhalf)


class TestCurveTypesOpamp(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix='gmk_opamp_ct_')
        self.root = self._td.name
        os.makedirs(os.path.join(self.root, 'evidence'), exist_ok=True)
        self.model_name = 'NE5534'
        self.lib_p = os.path.join(self.root, 'models.lib')
        with open(self.lib_p, 'w', encoding='utf-8') as fh:
            fh.write(
                '* gmk: VERIFIED src=ds_ti_ne5534 range="t"\n'
                '.MODEL NE5534 OPAMP (A0=1e5 GBW=10e6 VHR=2.0)\n'
            )
        self.csv_rel = 'd_ne5534.csv'
        self.csv_p = os.path.join(self.root, self.csv_rel)
        with open(self.csv_p, 'w', encoding='utf-8') as fh:
            fh.write('# src=ds_ti_ne5534 page=1 method=table\n0,0,1\n')
        self.card_sha = core.card_sha(self.lib_p, self.model_name)
        self.csv_sha = core.sha(self.csv_p, 8)
        self.ev_p = os.path.join(self.root, 'evidence', f'curve_{self.model_name}.txt')

    def tearDown(self):
        self._td.cleanup()

    def _write_ev(self, card_sha=None, csv_sha=None, method='table',
                  kind='opamp', max_err='1.50', med_err='0.80'):
        csha = self.card_sha if card_sha is None else card_sha
        dsha = self.csv_sha if csv_sha is None else csv_sha
        with open(self.ev_p, 'w', encoding='utf-8') as fh:
            fh.write(
                f'# curve-check {self.model_name} card sha256 {csha} '
                f'csv {self.csv_rel} sha256 {dsha} method {method}\n'
                f'# kind {kind}\n'
                f'# max_rel_err = {max_err}% | median_rel_err = {med_err}%\n'
                f'=> PASS (default max-err 10%: max and median)\n'
            )

    def test_opamp_in_curve_types_and_count_13(self):
        self.assertIn('OPAMP', core.CURVE_TYPES)
        self.assertEqual(len(core.CURVE_TYPES), 13)
        self.assertEqual(core.CURVE_TYPES, EXPECTED_CURVE_TYPES)

    def test_accepts_valid_opamp_evidence(self):
        self._write_ev(kind='opamp', method='table', max_err='10.0', med_err='0.5')
        self.assertIsNone(core.curve_evidence_err(self.root, self.lib_p, self.model_name))

    def test_rejects_wrong_kind_bjt_on_opamp_card(self):
        self._write_ev(kind='bjt')
        err = core.curve_evidence_err(self.root, self.lib_p, self.model_name)
        self.assertIsNotNone(err)
        self.assertIn('kind=bjt', err)
        self.assertIn('OPAMP', err)
        self.assertIn('expected opamp', err)

    def test_rejects_missing_evidence(self):
        err = core.curve_evidence_err(self.root, self.lib_p, self.model_name)
        self.assertIsNotNone(err)
        self.assertIn(f'evidence/curve_{self.model_name}.txt', err)

    def test_rejects_stale_card_sha(self):
        self._write_ev(card_sha='00000000')
        err = core.curve_evidence_err(self.root, self.lib_p, self.model_name)
        self.assertIsNotNone(err)
        self.assertIn('STALE', err)
        self.assertIn('model card changed', err)

    def test_rejects_stale_csv_sha(self):
        self._write_ev(csv_sha='00000000')
        err = core.curve_evidence_err(self.root, self.lib_p, self.model_name)
        self.assertIsNotNone(err)
        self.assertIn('STALE', err)
        self.assertIn('CSV', err)

    def test_rejects_non_table_method(self):
        self._write_ev(method='plot')
        err = core.curve_evidence_err(self.root, self.lib_p, self.model_name)
        self.assertIsNotNone(err)
        self.assertIn('method=plot', err)

    def test_rejects_error_above_10_pct(self):
        self._write_ev(max_err='10.01', med_err='1.0')
        err = core.curve_evidence_err(self.root, self.lib_p, self.model_name)
        self.assertIsNotNone(err)
        self.assertIn('max_rel_err', err)
        self.assertIn('10.0%', err)

        self._write_ev(max_err='1.0', med_err='12.5')
        err = core.curve_evidence_err(self.root, self.lib_p, self.model_name)
        self.assertIsNotNone(err)
        self.assertIn('median_rel_err', err)
        self.assertIn('10.0%', err)


class TestOpampCurveCheckE2E(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(
            shutil.which('ngspice_con') or shutil.which('ngspice'),
            'real ngspice is required for S12c OPAMP E2E tests',
        )
        self._td = tempfile.TemporaryDirectory(prefix='gmk_opamp_e2e_')
        self.root = self._td.name
        os.makedirs(os.path.join(self.root, 'evidence'), exist_ok=True)
        self.a0, self.gbw, self.vhr, self.sr = 1e5, 10e6, 2.0, 13e6
        self.lib_p = os.path.join(self.root, 'models.lib')
        with open(self.lib_p, 'w', encoding='utf-8') as fh:
            fh.write(
                '* gmk: UNVERIFIED src=ds_ti_ne5534 range="t"\n'
                '.MODEL NE5534 OPAMP (A0=1e5 GBW=10e6 VHR=2.0 SR=13e6)\n'
                '* gmk: UNVERIFIED src=ds_ti_ne5534_bad range="t"\n'
                '.MODEL NE5534_BAD OPAMP (A0=1e4 GBW=10e6 VHR=6.0 SR=13e6)\n'
            )
        self.pts = [
            (-1e-3, 15.0),
            (-100e-6, 15.0),
            (-50e-6, 15.0),
            (0.0, 15.0),
            (50e-6, 15.0),
            (100e-6, 15.0),
            (1e-3, 15.0),
            (100e-6, 12.0),
            (-1e-3, 12.0),
        ]
        self.csv_rel = 'ne5534_table.csv'
        self.csv_p = os.path.join(self.root, self.csv_rel)
        with open(self.csv_p, 'w', encoding='utf-8') as fh:
            fh.write('# src=ds_ti_ne5534 page=1 method=table\n')
            fh.write('vid_v, vsup_v, vout_v\n')
            for vid, vsup in self.pts:
                vout = _opamp_dc_vout(vid, vsup, self.a0, self.gbw, self.vhr, self.sr)
                fh.write(f'{vid:.8g}, {vsup:.8g}, {vout:.10g}\n')

    def tearDown(self):
        self._td.cleanup()

    def test_e2e_gmk_curve_check_opamp_pass(self):
        ev_rel = os.path.join('evidence', 'curve_NE5534.txt')
        ev_p = os.path.join(self.root, ev_rel)
        r = subprocess.run(
            [
                sys.executable, '-I', GMK_PY, 'curve-check',
                'models.lib', 'NE5534', self.csv_rel,
                '--kind', 'opamp', '--out', ev_rel, '--root', self.root,
            ],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(r.returncode, 0, f'stdout:\n{r.stdout}\nstderr:\n{r.stderr}')
        self.assertTrue(os.path.isfile(ev_p), 'evidence file was not written')
        self.assertIsNone(core.curve_evidence_err(self.root, self.lib_p, 'NE5534'))

    def test_e2e_opamp_wrong_params_fails(self):
        ev_p = os.path.join(self.root, 'evidence', 'curve_NE5534_BAD.txt')
        r = subprocess.run(
            [
                sys.executable, '-I', FIT_CURVE_PY, 'verify',
                self.lib_p, 'NE5534_BAD', self.csv_p,
                '--kind', 'opamp', '--out', ev_p,
            ],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(r.returncode, 1, f'expected rc=1, got {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}')
        self.assertFalse(os.path.exists(ev_p), 'failing verify must not write evidence file')

    def test_e2e_opamp_vsup_le_vhr_fails(self):
        bad_csv = os.path.join(self.root, 'bad_vsup.csv')
        with open(bad_csv, 'w', encoding='utf-8') as fh:
            fh.write('# src=ds_ti_ne5534 page=1 method=table\nvid_v, vsup_v, vout_v\n')
            for vid in (-100e-6, -50e-6, 50e-6, 100e-6, 1e-3):
                fh.write(f'{vid:.8g}, 2.0, 0.1\n')
        r = subprocess.run(
            [
                sys.executable, '-I', FIT_CURVE_PY, 'verify',
                self.lib_p, 'NE5534', bad_csv,
                '--kind', 'opamp', '--out', '-',
            ],
            capture_output=True, text=True, timeout=120,
        )
        self.assertNotEqual(r.returncode, 0, f'expected non-zero rc for Vsup<=VHR\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}')
        self.assertIn('VHR', r.stdout + r.stderr)

    def test_e2e_unknown_kind_fails_closed(self):
        r = subprocess.run(
            [
                sys.executable, '-I', FIT_CURVE_PY, 'verify',
                self.lib_p, 'NE5534', self.csv_p,
                '--kind', 'bogus', '--out', '-',
            ],
            capture_output=True, text=True, timeout=120,
        )
        self.assertNotEqual(r.returncode, 0, f'expected non-zero rc for --kind bogus\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}')
        self.assertIn('unsupported --kind', r.stdout + r.stderr)

    def test_direct_api_rejects_nonfinite_vsup(self):
        import fit_curve as _fc
        card = '.MODEL NE5534 OPAMP (A0=1e5 GBW=10e6 VHR=2.0 SR=13e6)'
        for bad_vsup in (float('nan'), float('inf'), float('-inf'), 2.0):
            with self.assertRaises(SystemExit) as ctx:
                _fc.verify_with_ngspice('opamp', card, 'NE5534', [[1e-3, bad_vsup, 1.0]])
            self.assertIn('VHR', str(ctx.exception))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].endswith('gmk.py'):
        GMK_PY = os.path.abspath(sys.argv[1])
        TOOLS = os.path.dirname(GMK_PY)
        FIT_CURVE_PY = os.path.join(TOOLS, 'fit_curve.py')
    unittest.main(argv=[sys.argv[0]])
