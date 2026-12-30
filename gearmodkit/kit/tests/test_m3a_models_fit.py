#!/usr/bin/env python3
"""Wave 3 TDD tests for OPAMP4, CURVE_TYPES, CC0 circuit-codex models, TL074/DBX202C,
spice.py C=30 VCA soft-clamp, audit.py dual-tau U_CELL2, and fit_curve.py hardening/handlers."""
import contextlib
import csv
import inspect
import io
import math
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
LIB = os.path.join(KIT, 'models', 'audio_std.lib')
MANIFEST = os.path.join(TOOLS, 'sources', 'manifest.tsv')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import dk_engine as dk
import fit_curve
from gmk import ac, audit, core, spice

NG = bool(core.ngspice_bin())

EXPECTED_TRIODES = {
    '6EU7': dict(MU=100, EX=1.5, KG1=1315.924, KP=679.774, KVB=25690.8),
    '6J5': dict(MU=20, EX=1.5, KG1=2269.54, KP=127.155, KVB=300),
    '6SC7': dict(MU=70, EX=1.5, KG1=2450.94, KP=224.683, KVB=300),
    '6SN7GT': dict(MU=20, EX=1.5, KG1=2269.54, KP=127.155, KVB=300),
    '12DW7A': dict(MU=100, EX=1.5, KG1=1315.924, KP=679.774, KVB=25690.8),
    '12DW7B': dict(MU=17, EX=1.5, KG1=3147.24, KP=92.0856, KVB=300),
    '7199T': dict(MU=17, EX=1.5, KG1=2481.74, KP=65.1006, KVB=300),
    'ECF82T': dict(MU=40, EX=1.5, KG1=518.966, KP=107.503, KVB=300),
}
EXPECTED_PENTODES = {
    '5881': dict(MU=8, EX=1.5, KG1=1465.24, KG2=14328.9, KP=49.2357, KVB=30),
    '7027A': dict(MU=8, EX=1.5, KG1=1465.24, KG2=14328.9, KP=49.2357, KVB=30),
    '7199P': dict(MU=35.8841, EX=1.5, KG1=492.483, KG2=1219.15, KP=208.631, KVB=30),
    'ECF82P': dict(MU=28.9805, EX=1.5, KG1=660.682, KG2=1335.54, KP=163.582, KVB=30),
}

QUAD_NET = (
    '.section MAIN 1\n'
    'U1 TL074 TL074 1=OA 2=MA 3=IN 4=V+ 5=0V 6=MB 7=OB 8=OC 9=MC 10=0V 11=V- 12=0V 13=MD 14=OD\n'
    'RFA R 10k 1=OA 2=MA\n'
    'RGA R 1k 1=MA 2=0V\n'
    'RFB R 10k 1=OB 2=MB\n'
    'RGB R 1k 1=OA 2=MB\n'
    'RFC R 10k 1=OC 2=MC\n'
    'RGC R 1k 1=OB 2=MC\n'
    'RFD R 10k 1=OD 2=MD\n'
    'RGD R 1k 1=OC 2=MD\n'
    'RL R 10k 1=OD 2=0V\n'
)


class TestOpamp4LayoutAndRegistry(unittest.TestCase):
    def test_opamp4_constants_and_layout(self):
        self.assertIn('TL074', core.OPAMP4)
        self.assertEqual(
            core.HALVES4,
            (('1', '3', '2'), ('7', '5', '6'), ('8', '10', '9'), ('14', '12', '13')),
        )
        self.assertEqual(core.opamp_layout('TL074', 'TL074'), (core.HALVES4, '4', '11', 'ABCD'))
        self.assertEqual(core.opamp_layout('TL072', 'TL072'), (core.HALVES2, '8', '4', 'AB'))
        self.assertEqual(core.opamp_layout('TL071', 'TL071'), (core.HALVES1, '7', '4', 'A'))
        self.assertIsNone(core.opamp_layout('R', '10k'))

    def test_registry_quad_lib_and_spec_and_exclusivity(self):
        with tempfile.TemporaryDirectory() as td:
            lp = os.path.join(td, 'q.lib')
            with open(lp, 'w', encoding='utf-8') as fh:
                fh.write(
                    '.MODEL MYQ1 OPAMP (A0=1e5 GBW=5e6\n+ QUAD=1)\n'
                    '.MODEL MYQ2 OPAMP (A0=1e5\n+ HALVES=4)\n'
                )
            try:
                core.register_opamps_from_lib(lp)
                self.assertIn('MYQ1', core.OPAMP4)
                self.assertNotIn('MYQ1', core.OPAMP1 | core.OPAMP2)
                self.assertIn('MYQ2', core.OPAMP4)
                self.assertNotIn('MYQ2', core.OPAMP1 | core.OPAMP2)

                core.register_opamp('MYQ3', halves=4)
                self.assertIn('MYQ3', core.OPAMP4)
                core.register_opamp('MYQ3', dual=True)
                self.assertIn('MYQ3', core.OPAMP2)
                self.assertNotIn('MYQ3', core.OPAMP4)
                core.register_opamp('MYQ3', dual=False)
                self.assertIn('MYQ3', core.OPAMP1)
                self.assertNotIn('MYQ3', core.OPAMP2 | core.OPAMP4)

                core.register_opamps_from_spec('MYQ4:4')
                self.assertIn('MYQ4', core.OPAMP4)
                with self.assertRaises(ValueError):
                    core.register_opamp('BAD', halves=3)
            finally:
                for nm in ('MYQ1', 'MYQ2', 'MYQ3', 'MYQ4', 'BAD'):
                    core.OPAMP1.discard(nm)
                    core.OPAMP2.discard(nm)
                    core.OPAMP4.discard(nm)

    def test_ac_and_spice_handle_quad_dip14(self):
        with tempfile.TemporaryDirectory() as td:
            np_ = os.path.join(td, 'q.net')
            with open(np_, 'w', encoding='utf-8') as fh:
                fh.write(QUAD_NET)
            el, open_, _ = ac.elaborate(np_, 'MAIN', {}, [], {'0V'})
            self.assertEqual(open_, [])
            names = [e[1] for e in el if e[0] == 'A']
            self.assertEqual(names, ['U1A', 'U1B', 'U1C', 'U1D'])
            poles, _ = ac.op_poles(np_, 'MAIN', LIB)
            for h in 'ABCD':
                self.assertEqual(poles[f'U1{h}'], (2e5, 3e6))

            deck, sp_open, _ = spice.spice_deck(
                np_, 'MAIN', {}, LIB, {'V+': 15.0, 'V-': -15.0}, {'0V'}, [], 'V1 IN 0 0', '.op',
            )
            self.assertEqual(sp_open, [])
            for h in 'ABCD':
                self.assertIn(f'BU1{h} ', deck)
                self.assertIn(f'EU1{h} ', deck)
            self.assertIn('V_V+ V+ 0 15.0', deck)
            self.assertIn('V_V- V- 0 -15.0', deck)


class TestCurveTypesAndAnchor(unittest.TestCase):
    def test_curve_types_expanded_and_want_map(self):
        for t in ('OPTO', 'VCA', 'OTA', 'NMOS', 'PMOS'):
            self.assertIn(t, core.CURVE_TYPES)
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, 'evidence'))
            csv_p = os.path.join(td, 'd.csv')
            with open(csv_p, 'w', encoding='utf-8') as fh:
                fh.write('# src=test page=1 method=table\n0,0,1\n')
            csv_sha = core.sha(csv_p, 8)
            cases = [
                ('M_OPTO', 'OPTO', 'IS_LED=1e-12 N_LED=2 R_LED=10', 'opto', 'vca'),
                ('M_VCA', 'VCA', 'EC_MV=6.1e-3 R_IN=1 I_MAX=2e-3', 'vca', 'ota'),
                ('M_OTA', 'OTA', 'VT_OTA=0.025864 IS_ABC=1e-12 N_ABC=2', 'ota', 'vca'),
                ('M_NMOS', 'NMOS', 'VTO=2 KP=0.1', 'nmos', 'jfet'),
                ('M_PMOS', 'PMOS', 'VTO=-2 KP=0.1', 'pmos', 'bjt'),
            ]
            for nm, typ, params, good_kind, bad_kind in cases:
                lib_p = os.path.join(td, f'{nm}.lib')
                with open(lib_p, 'w', encoding='utf-8') as fh:
                    fh.write(f'* gmk: VERIFIED src=test\n.MODEL {nm} {typ} ({params})\n')
                csha = core.card_sha(lib_p, nm)
                ev_p = os.path.join(td, 'evidence', f'curve_{nm}.txt')
                with open(ev_p, 'w', encoding='utf-8') as fh:
                    fh.write(
                        f'# curve-check {nm} card sha256 {csha} csv d.csv sha256 {csv_sha} method table\n'
                        f'# kind {good_kind}\n'
                        f'# max_rel_err = 0.10% | median_rel_err = 0.05%\n'
                        f'=> PASS (default max-err 10%: max and median)\n'
                    )
                self.assertIsNone(core.curve_evidence_err(td, lib_p, nm))
                with open(ev_p, 'w', encoding='utf-8') as fh:
                    fh.write(
                        f'# curve-check {nm} card sha256 {csha} csv d.csv sha256 {csv_sha} method table\n'
                        f'# kind {bad_kind}\n'
                        f'# max_rel_err = 0.10% | median_rel_err = 0.05%\n'
                        f'=> PASS (default max-err 10%: max and median)\n'
                    )
                err = core.curve_evidence_err(td, lib_p, nm)
                self.assertIsNotNone(err)
                self.assertIn(f'kind={bad_kind}', err)

    def test_anchor_py_flags_mosfet_uppercase(self):
        with open(os.path.join(TOOLS, 'gmk', 'anchor.py'), encoding='utf-8') as fh:
            anchor_src = fh.read()
        m = re.search(r"if t_ in \(([^)]+)\)", anchor_src)
        self.assertIsNotNone(m)
        self.assertIn("'NMOS'", m.group(1))
        self.assertIn("'PMOS'", m.group(1))


class TestAudioStdModelsAndManifest(unittest.TestCase):
    def setUp(self):
        self.cards = dk.parse_models(LIB)
        self.tags = spice.lib_tags(LIB)
        self.manifest = {}
        with open(MANIFEST, encoding='utf-8') as fh:
            for r in csv.reader(fh, delimiter='\t'):
                if r and not r[0].startswith('#'):
                    self.manifest[r[0]] = r

    def test_all_12_circuit_codex_models_exact_kg1(self):
        for name, want in EXPECTED_TRIODES.items():
            with self.subTest(tube=name):
                self.assertIn(name, self.cards)
                kind, p = self.cards[name]
                self.assertEqual(kind, 'triode')
                for k, v in want.items():
                    self.assertAlmostEqual(p[k], v, places=6, msg=f'{name}.{k}')
                src_id = self.tags[name]['src']
                self.assertIn(src_id, self.manifest)
                self.assertIn('d447cecaf', self.manifest[src_id][2])
        for name, want in EXPECTED_PENTODES.items():
            with self.subTest(tube=name):
                self.assertIn(name, self.cards)
                kind, p = self.cards[name]
                self.assertEqual(kind, 'pentode')
                for k, v in want.items():
                    self.assertAlmostEqual(p[k], v, places=6, msg=f'{name}.{k}')
                src_id = self.tags[name]['src']
                self.assertIn(src_id, self.manifest)
                self.assertIn('d447cecaf', self.manifest[src_id][2])

    def test_manifest_notes_four_dc_anchors(self):
        joined = '\n'.join('\t'.join(r) for r in self.manifest.values() if 'd447cecaf' in r[2])
        for amp in ('5f1', 'ab763', '5d8', '5f6a'):
            self.assertIn(amp, joined)

    def test_tl074_and_dbx202c_cards_and_manifest(self):
        self.assertIn('TL074', self.cards)
        kind, p = self.cards['TL074']
        self.assertEqual(kind, 'opamp')
        self.assertEqual((p['A0'], p['GBW'], p['VHR'], p['SR']), (2e5, 3e6, 1.5, 20e6))
        self.assertEqual(self.tags['TL074']['src'], 'ti_tl072_slos080w')

        self.assertIn('DBX202C', self.cards)
        kind, p = self.cards['DBX202C']
        self.assertEqual(kind, 'vca')
        self.assertAlmostEqual(p['EC_MV'], -50e-3, places=9)
        src_id = self.tags['DBX202C']['src']
        self.assertIn(src_id, self.manifest)
        self.assertEqual(self.tags['DBX202C']['status'], 'UNVERIFIED')


class TestSpiceVcaSoftClamp(unittest.TestCase):
    def test_vca_deck_uses_c30_soft_clamp_and_step_limiter(self):
        with tempfile.TemporaryDirectory() as td:
            np_ = os.path.join(td, 'v.net')
            with open(np_, 'w', encoding='utf-8') as fh:
                fh.write(
                    '.section MAIN 1\n'
                    'RIN R 20k 1=IN 2=NI\n'
                    'U1 VCA THAT2181 IN=NI OUT=OUT ECP=EC ECN=0V GND=0V\n'
                    'RL R 20k 1=OUT 2=0V\n'
                )
            deck, _, _ = spice.spice_deck(
                np_, 'MAIN', {}, LIB, {'EC': 0.0366}, {'0V'}, [], 'V1 IN 0 0', '.op',
            )
            self.assertNotIn(',-10),10))', deck)
            self.assertIn('tanh(', deck)
            self.assertIn('-120', deck)
            self.assertIn('120', deck)

    @unittest.skipUnless(NG, 'ngspice not installed')
    def test_vca_soft_clamp_exact_in_band_and_bounded_extreme(self):
        cards = dk.parse_models(LIB)
        card, _ = dk.matched_card('THAT2181', *cards['THAT2181'])
        ec_vals = np.array([-0.366, -0.183, 0.0, 0.0366, 0.183, 0.366])
        vin = 1e-4
        expected = np.array([
            2e-3 * math.tanh(-(vin / 1.0) * math.exp((math.log(10.0) / (20.0 * 6.1e-3)) * ec) / 2e-3)
            for ec in ec_vals
        ])
        data = np.c_[np.full_like(ec_vals, vin), ec_vals, expected]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = fit_curve.verify_with_ngspice('vca', card, 'THAT2181', data, max_err=1.0, max_cap=1.0)
        self.assertTrue(ok, buf.getvalue())
        self.assertLess(fit_curve.verify_with_ngspice.last_stats['max_rel_err'], 0.05)

        # Extreme EC (+10V / -10V -> alpha*EC ~ +-188) must stay finite and bounded
        ext_data = np.c_[np.array([1e-3, 1e-3, 1e-3, 1e-3, 1e-3]), np.array([-10.0, -5.0, 0.0, 5.0, 10.0]), np.zeros(5)]
        with tempfile.TemporaryDirectory() as td:
            deck = [
                '* vca extreme',
                'VIN in 0 1e-3',
                'VEC ec 0 10',
                'VOUT out 0 0',
                'RIN in 0 1',
                f'BOUT out 0 I={{ 2e-3*tanh(-(V(in,0)/1)*{spice._vca_gain_expr(math.log(10)/(20*6.1e-3), "ec", "0")}/2e-3) }}',
                '.op',
                '.control',
                'run',
                'print -i(VOUT)',
                'quit 0',
                '.endc',
                '.end',
            ]
            cp = os.path.join(td, 'ext.cir')
            with open(cp, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(deck))
            r = core.run_cmd([core.ngspice_bin(), '-b', cp], timeout=30.0)
            self.assertEqual(r.returncode, 0, r.stderr)
            m = re.search(r'-i\(vout\)\s*=\s*([-+0-9.eE]+)', r.stdout, re.I)
            self.assertIsNotNone(m, r.stdout)
            self.assertTrue(math.isfinite(float(m.group(1))))
            self.assertLessEqual(abs(float(m.group(1))), 2.001e-3)


class TestAuditDualTau(unittest.TestCase):
    def _run_small_signal(self, opto_p):
        class _FakeDev:
            def __init__(self, p):
                self.d = [{'kind': 'OPTO', 'k': 0, 'p': p}]

            def eval(self, _v):
                u1 = self.d[0]['p']['U_CELL']
                u2 = self.d[0]['p'].get('U_CELL2', 0.0)
                w2 = self.d[0]['p'].get('W2', 0.0)
                i0 = np.array([1e-3, (1.0 - w2) * u1 + w2 * u2])
                J = np.array([[2.0, 0.0], [0.0, 1.0]])
                return i0, J

        class _FakeModel:
            def __init__(self, p):
                self.dev = _FakeDev(p)
                self.v_dc = np.zeros(2)
                self.dc_ok = True
                self.Ni = np.eye(2)
                self.Nv = np.eye(2)
                self.m = {
                    'G': np.array([[1.0, 0.0], [0.0, 1.0]]),
                    'Cd': np.zeros((2, 2)),
                    'bu': np.array([1.0, 0.0]),
                    'd': np.array([0.0, 1.0]),
                }

            def dc(self):
                pass

        fake_s = {'model': _FakeModel(dict(opto_p)), 'unsup': []}
        with patch.object(audit, 'dk_setup', return_value=fake_s):
            return audit.small_signal_db('dummy.net', {}, [10.0, 100.0, 1000.0])

    def test_single_tau_unchanged_and_dual_tau_adds_second_lag(self):
        p_single = {'U_CELL': 1e-3, 'TAU_A': 0.002, 'TAU_R': 0.02, 'W2': 0.0, 'TAU_A2': 0.05, 'TAU_R2': 0.2, 'U_CELL2': 1e-3}
        p_plain = {'U_CELL': 1e-3, 'TAU_A': 0.002, 'TAU_R': 0.02}
        self.assertEqual(self._run_small_signal(p_single), self._run_small_signal(p_plain))

        p_dual = {'U_CELL': 1e-3, 'TAU_A': 0.002, 'TAU_R': 0.02, 'W2': 0.4, 'TAU_A2': 0.05, 'TAU_R2': 0.2, 'U_CELL2': 1e-3}
        r_single = self._run_small_signal(p_plain)
        r_dual = self._run_small_signal(p_dual)
        # Expected attack magnitude at f=100 Hz for (G + J_lag) x = [1, 0], G=I, J=diag(2,1):
        # x_0 = 1/(1+2) = 1/3, x_1 = -g_lag / ((1+2)*(1+1)) = -g_lag / 6
        s = 2j * math.pi * 100.0
        h_exp_dual = -(1.2 / (1 + s * 0.002) + 0.8 / (1 + s * 0.05)) / 6.0
        self.assertAlmostEqual(r_dual[0][1], 20.0 * math.log10(abs(h_exp_dual)), places=6)
        self.assertNotAlmostEqual(r_dual[0][1], r_single[0][1], places=2)


class TestFitCurveHandlersAndHardening(unittest.TestCase):
    def test_invariants_loss_linear_no_neg_wrdata_no_fit_pentode(self):
        self.assertEqual(inspect.signature(fit_curve.fit_device).parameters['loss'].default, 'linear')
        self.assertEqual(inspect.signature(fit_curve.fit_triode).parameters['loss'].default, 'linear')
        with open(os.path.join(TOOLS, 'fit_curve.py'), encoding='utf-8') as fh:
            src = fh.read()
        self.assertIn("'--loss': 'linear'", src)
        self.assertNotIn('wrdata ver_out.txt -i(VC) -i(VB)', src)
        self.assertIn('wrdata ver_out.txt i(VC) i(VB)', src)
        self.assertNotIn('fit_pentode', src)

    @unittest.skipUnless(NG, 'ngspice not installed')
    def test_verify_vca_dbx202c_and_ota_lm13700(self):
        cards = dk.parse_models(LIB)
        # DBX202C (negative EC_MV = -50mV/dB)
        c_vca, _ = dk.matched_card('DBX202C', *cards['DBX202C'])
        ec = np.array([-2.0, -1.0, 0.0, 1.0, 2.0])
        alpha = math.log(10.0) / (20.0 * -50e-3)
        vin = 1e-4
        iout = -(vin / 1.0) * np.exp(alpha * ec)
        iout = 2e-3 * np.tanh(iout / 2e-3)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = fit_curve.verify_with_ngspice('vca', c_vca, 'DBX202C', np.c_[np.full_like(ec, vin), ec, iout], max_err=1.0, max_cap=1.0)
        self.assertTrue(ok, buf.getvalue())
        self.assertLess(fit_curve.verify_with_ngspice.last_stats['max_rel_err'], 0.05)

        # LM13700 OTA
        c_ota, _ = dk.matched_card('LM13700', *cards['LM13700'])
        vt_ota = cards['LM13700'][1]['VT_OTA']
        is_abc = cards['LM13700'][1]['IS_ABC']
        n_abc = cards['LM13700'][1]['N_ABC']
        vt_a = n_abc * dk.VT
        vid = np.array([-0.02, -0.01, 0.005, 0.01, 0.02])
        vabc = np.full_like(vid, 0.95)
        i_abc = is_abc * (np.exp(vabc / vt_a) - 1.0)
        i_out = -i_abc * np.tanh(vid / (2.0 * vt_ota))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = fit_curve.verify_with_ngspice('ota', c_ota, 'LM13700', np.c_[vid, vabc, i_out], max_err=1.0, max_cap=1.0)
        self.assertTrue(ok, buf.getvalue())
        self.assertLess(fit_curve.verify_with_ngspice.last_stats['max_rel_err'], 0.05)

    def test_zener_low_voltage_uses_df_dr_split(self):
        hdr, _ = fit_curve._zener_verify_lines('Z2V4', '.MODEL Z2V4 D (IS=1e-14 N=1 RS=10 BV=2.2 IBV=20m NBV=8.6)')
        joined = '\n'.join(hdr)
        self.assertIn('D1_F', joined)
        self.assertIn('B1_R', joined)

        hdr5, _ = fit_curve._zener_verify_lines('Z5V1', '.MODEL Z5V1 D (IS=6.5e-12 N=1.456 RS=0.0002 BV=5.1035 IBV=3.5m NBV=8.7)')
        joined5 = '\n'.join(hdr5)
        self.assertIn('D1 a 0 Z5V1', joined5)
        self.assertNotIn('B1_R', joined5)

    def test_read_utd_and_sanitize_hardening(self):
        with self.assertRaises(SystemExit) as cm:
            fit_curve._read_utd('empty.utd', [], 'triode')
        self.assertIn('FAIL', str(cm.exception))

        with self.assertRaises(SystemExit) as cm:
            fit_curve._read_utd('short.utd', ['Point Curve Ia (mA) Is (mA) Vg (V)', '1 1 1 0 -1'], 'triode')
        self.assertIn('FAIL', str(cm.exception))

        with self.assertRaises(SystemExit) as cm:
            fit_curve._read_utd(
                'mixed.utd',
                [
                    'Point Curve Ia (mA) Is (mA) Vg (V) Va (V) Vs (V) Vf (V)',
                    '1 1 1,5 0 -1.0 100 0 6.3',
                ],
                'triode',
            )
        self.assertIn('FAIL', str(cm.exception))

        self.assertEqual(fit_curve.sanitize_tube_subckt('   \n\t '), '')
        with self.assertRaises(SystemExit) as cm:
            fit_curve.sanitize_tube_subckt('.subckt T P G K\n.control\nop\n')
        self.assertIn('FAIL', str(cm.exception))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
