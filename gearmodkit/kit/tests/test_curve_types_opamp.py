#!/usr/bin/env python3
"""TDD unit tests for OPAMP in core.CURVE_TYPES and core.curve_evidence_err (S12c / F-05).
Usage:
    python3 -I gearmodkit/kit/tests/test_curve_types_opamp.py
    python3 -W error::ResourceWarning -m unittest -v gearmodkit/kit/tests/test_curve_types_opamp.py
"""
import os
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import core


EXPECTED_CURVE_TYPES = {
    'D', 'NPN', 'PNP', 'NJF', 'PJF', 'TRIODE', 'PENTODE',
    'OPTO', 'VCA', 'OTA', 'NMOS', 'PMOS', 'OPAMP',
}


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


if __name__ == '__main__':
    unittest.main()
