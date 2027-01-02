#!/usr/bin/env python3
"""TDD tests for Phase 2.2a upgrades to fit_curve.py:
  1. loss='soft_l1' robustness to digitized curve outliers (proves RED with linear -> GREEN with soft_l1)
  2. European decimal comma parser for .utd / semicolon / tab files
  3. sanitize_tube_subckt helper
  4. Batched wrdata verify_with_ngspice for diode/bjt/jfet/triode
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
sys.path.insert(0, TOOLS)

import fit_curve  # noqa: E402
from gmk.core import ngspice_bin  # noqa: E402


class TestFitCurveEuropeanParser(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_eu_')

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_semicolon_european_decimal_comma(self):
        p = os.path.join(self.td, 'eu.utd')
        with open(p, 'w', encoding='utf-8') as f:
            f.write('# uTracer export\n')
            f.write('v_v; i_a\n')
            f.write('1,234; 5,678\n')
            f.write('2,50; 0,0125\n')
            f.write('3,0; -1,5e-3;\n')
        arr = fit_curve._read_csv(p, 2, kind='diode')
        self.assertEqual(arr.shape, (3, 2))
        np.testing.assert_allclose(arr[0], [1.234, 5.678])
        np.testing.assert_allclose(arr[1], [2.5, 0.0125])
        np.testing.assert_allclose(arr[2], [3.0, -0.0015])

    def test_tab_european_decimal_comma(self):
        p = os.path.join(self.td, 'eu_tab.utd')
        with open(p, 'w', encoding='utf-8') as f:
            f.write('* comment line\n')
            f.write('1,234\t5,678\n')
            f.write('10,5\t20,25\n')
        arr = fit_curve._read_csv(p, 2, kind='diode')
        self.assertEqual(arr.shape, (2, 2))
        np.testing.assert_allclose(arr[0], [1.234, 5.678])
        np.testing.assert_allclose(arr[1], [10.5, 20.25])

    def test_standard_csv_still_works(self):
        p = os.path.join(self.td, 'std.csv')
        with open(p, 'w', encoding='utf-8') as f:
            f.write('v_v, i_a\n')
            f.write('0.5, 1e-4\n')
            f.write('0.7, 1e-2\n')
        arr = fit_curve._read_csv(p, 2, kind='diode')
        self.assertEqual(arr.shape, (2, 2))
        np.testing.assert_allclose(arr[0], [0.5, 1e-4])
        np.testing.assert_allclose(arr[1], [0.7, 1e-2])

    def _read(self, text, cols=2, kind='diode', name='x.tsv'):
        p = os.path.join(self.td, name)
        with open(p, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        return fit_curve._read_csv(p, cols, kind=kind)

    def test_tab_file_with_dot_decimals_and_comma_thousands(self):
        # One dot decimal anywhere proves the comma is a thousands mark: 1,250 is 1250 and not 1.25
        arr = self._read('0.5\t1,250\n0.7\t2,500\n')
        np.testing.assert_allclose(arr, [[0.5, 1250.0], [0.7, 2500.0]])

    def test_european_dot_thousands(self):
        arr = self._read('0,5;1.250,5\n0,7;2.500,25\n', name='x.csv')
        np.testing.assert_allclose(arr, [[0.5, 1250.5], [0.7, 2500.25]])

    def test_undecidable_comma_is_refused(self):
        # 1,250 alone is 1.25 or 1250: refuse instead of guessing a factor of 1000
        with self.assertRaises(SystemExit) as cm:
            self._read('1\t1,250\n2\t2,500\n')
        self.assertIn('decimal', str(cm.exception.code))

    def test_mixed_decimal_marks_are_refused(self):
        with self.assertRaises(SystemExit) as cm:
            self._read('0,51\t1.25\n0,72\t2.55\n')
        self.assertIn('decimal', str(cm.exception.code))

    def test_comma_csv_padded_with_tabs_is_still_a_comma_csv(self):
        np.testing.assert_allclose(self._read('v_v,\ti_a\n0.5,\t1e-4\n0.7,\t1e-2\n'), [[0.5, 1e-4], [0.7, 1e-2]])

    UTD = ('Point    Curve     Ia (mA)        Is (mA)       Vg (V)          Va (V)         Vs (V)         Vf (V)\r\n'
           '1        1          0.05           0.4           -1.5            48.78          199.08         12.59 \r\n'
           '2        1          1.25           0.3           -1.5            155.94         199.08         12.59 \r\n')

    def test_utracer_measurement_matrix(self):
        # Layout of the uTracer GUI "Save Measurement Matrix" (.utd): 8 space-padded columns, currents in mA
        want = [[-1.5, 48.78, 0.05e-3], [-1.5, 155.94, 1.25e-3]]
        np.testing.assert_allclose(self._read(self.UTD, 3, 'triode', 'a.utd'), want)
        np.testing.assert_allclose(self._read(self.UTD.replace('.', ','), 3, 'triode', 'b.utd'), want)

    def test_utracer_pentode_takes_screen_voltage(self):
        np.testing.assert_allclose(self._read(self.UTD, 5, 'pentode', 'c.utd')[0], [-1.5, 199.08, 0.0, 48.78, 0.05e-3])


class TestSanitizeTubeSubckt(unittest.TestCase):
    def test_strips_unsafe_and_converts_pspice_syntax(self):
        raw = (
            '.SUBCKT 12AX7 P G K\r\n'
            '; inline comment line\r\n'
            '.LIB external.lib\r\n'
            '.INC other.cir\r\n'
            '.TRAN 1u 10m\r\n'
            '.SHELL rm -rf /\r\n'
            'E1 1 0 VALUE={V(P,K)^1.5 + URAMP(V(G,K)) + LIMIT(V(P,K),0,300)}\r\n'
            '.CONTROL\r\n'
            'echo pwned\r\n'
            '.ENDC\r\n'
            '.ENDS 12AX7\r\n'
            '*$\r\n'
            '.END\r\n'
        )
        out = fit_curve.sanitize_tube_subckt(raw)
        self.assertNotIn('\r', out)
        self.assertNotIn('.SHELL', out.upper())
        self.assertNotIn('.LIB', out.upper())
        self.assertNotIn('.INC', out.upper())
        self.assertNotIn('.TRAN', out.upper())
        self.assertNotIn('.CONTROL', out.upper())
        self.assertNotIn('.ENDC', out.upper())
        self.assertNotIn('echo pwned', out)
        # Standalone .END must be stripped, while .ENDS stays
        lines_upper = [l.strip().upper() for l in out.splitlines()]
        self.assertNotIn('.END', lines_upper)
        self.assertTrue(any(l.startswith('.ENDS') for l in lines_upper))
        # PSpice conversions
        self.assertIn('**', out)
        self.assertNotIn('^', out)
        self.assertIn('max(', out.lower())
        self.assertNotIn('uramp(', out.lower())
        self.assertIn('min(max(', out.lower())
        self.assertNotIn('limit(', out.lower())
        # Leading ; comment converted to *
        self.assertTrue(any(l.startswith('* inline comment line') for l in out.splitlines()))
        self.assertNotIn('*$', out)


    # Same syntax as public PSpice/LTspice tube libraries: `+` in the pin/PARAMS list and inside expressions, PWR/PWRS, LIMIT with braces,
    # LIMIT with swapped bounds, IF, a dropped card that has its own `+` lines.
    KOREN = ('.SUBCKT T12AX7 P G K ; triode\n'
             '+ PARAMS: MU=100 EX=1.4\n'
             '+ KG1=1060 KP=600 KVB=300\n'
             '.OPTIONS RELTOL=1e-3\n'
             '+ ABSTOL=1n\n'
             'E1 7 0 VALUE={V(P,K)/KP*LOG(1+EXP(LIMIT{KP*(1/MU+V(G,K)\n'
             '+ /SQRT(KVB+V(P,K)*V(P,K))),\n'
             '+ -80,80}))}\n'
             'G1 P K VALUE={IF(V(P,K)>0,(PWR(V(7),EX)+\n'
             '+ PWRS(V(7),EX))/KG1,0)}\n'
             'R1 7 0 1G\n'
             '.ENDS\n')

    def _op(self, sub, exprs, inst):
        with tempfile.TemporaryDirectory(prefix='gmk_sub_') as td:
            with open(os.path.join(td, 'd.cir'), 'w', encoding='utf-8') as f:
                f.write('\n'.join(['* t', sub, inst, '.control', 'op', *(f'print {e}' for e in exprs), 'quit 0', '.endc', '.end', '']))
            r = subprocess.run([ngspice_bin(), '-b', 'd.cir'], capture_output=True, text=True, cwd=td, timeout=60)
        return [float(l.split('=')[1]) for l in r.stdout.splitlines() if l.startswith(tuple(e.lower() for e in exprs))], r

    def test_real_syntax_runs_in_ngspice_and_equals_closed_form(self):
        if not ngspice_bin():
            self.skipTest('ngspice not installed')
        dropped = []
        out = fit_curve.sanitize_tube_subckt(self.KOREN, dropped)
        self.assertNotIn('ABSTOL', out.upper())
        self.assertEqual(len(dropped), 1, dropped)
        v, r = self._op(out, ['i(VP)'], 'VP p 0 250\nVG g 0 -2\nX1 p g 0 T12AX7')
        self.assertEqual(len(v), 1, r.stdout + r.stderr)
        want = float(fit_curve.koren_ia([100.0, 1.4, 1060.0, 600.0, 300.0], np.array([-2.0]), np.array([250.0]))[0])
        self.assertAlmostEqual(-v[0] / want, 1.0, delta=1e-4)

    def test_function_semantics(self):
        if not ngspice_bin():
            self.skipTest('ngspice not installed')
        cases = [('PWR(-2,2)', 4.0), ('PWRS(-2,2)', -4.0), ('PWRS(-2,3)', -8.0), ('LIMIT(5,0,3)', 3.0), ('LIMIT(-5,0,3)', 0.0), ('LIMIT(-5,0,-9)', -5.0),
                 ('LIMIT(5,0,-9)', 0.0), ('URAMP(-3)', 0.0), ('IF(1>2,5,7)', 7.0), ('PWR(LIMIT(9,0,3),2)', 9.0), ('1+PWRS(-2,2)*2', -7.0)]
        body = '\n'.join(f'E{i} n{i} 0 VALUE={{{c}}}\nR{i} n{i} 0 1' for i, (c, _) in enumerate(cases))
        v, r = self._op(fit_curve.sanitize_tube_subckt(body), [f'v(n{i})' for i in range(len(cases))], '')
        self.assertEqual(len(v), len(cases), r.stdout + r.stderr)
        for (c, w), g in zip(cases, v):
            self.assertAlmostEqual(g, w, places=6, msg=c)

    def test_ltspice_params_card_and_single_and_or(self):
        out = fit_curve.sanitize_tube_subckt('.SUBCKT T P K\n.PARAMS KG=1060\nB1 P K I=IF(V(P)>0 & V(K)<1 | V(P)>9, KG, 0)\n.ENDS\n')
        self.assertIn('.PARAM KG=1060', out); self.assertNotIn('.PARAMS', out)
        self.assertIn('V(P)>0 && V(K)<1 || V(P)>9', out)
        self.assertIn('a && b', fit_curve.sanitize_tube_subckt('B1 1 0 I=IF(a && b, 1, 0)\n'))

    def test_dropped_cards_are_named_with_out_dash_too(self):
        td = tempfile.mkdtemp(prefix='gmk_sd_'); self.addCleanup(shutil.rmtree, td, True)
        with open(os.path.join(td, 'a.sub'), 'w') as f: f.write('.SUBCKT T P K\nR1 P K 1k\n.ENDS\n.LIB x.lib\n')
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'fit_curve.py'), 'sanitize', 'a.sub', '--out', '-'], cwd=td, capture_output=True, text=True, encoding='utf-8')
        self.assertIn('dropped: .LIB x.lib', r.stderr); self.assertNotIn('dropped', r.stdout)

    def test_only_model_directives_survive(self):
        src = '.include "x"\n.INCLUDE"y"\n.csparam a=1\n.PARAM K=2\n.FUNC f(x) {x}\n.MODEL DX D(IS=1n)\n.SUBCKT A 1 2\nR1 1 2 1k\n.ENDS\n.GLOBAL z\n'
        out = [l.split()[0].upper() for l in fit_curve.sanitize_tube_subckt(src).splitlines()]
        self.assertEqual(out, ['.PARAM', '.FUNC', '.MODEL', '.SUBCKT', 'R1', '.ENDS'])

    def test_cli_writes_file_and_names_what_it_dropped(self):
        with tempfile.TemporaryDirectory(prefix='gmk_san_') as td:
            a, b = os.path.join(td, 'a.sub'), os.path.join(td, 'b.lib')
            with open(a, 'w', encoding='utf-8') as f:
                f.write(self.KOREN)
            r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'fit_curve.py'), 'sanitize', a, '--out', b], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('.OPTIONS', r.stdout)
            with open(b, encoding='utf-8') as f:
                self.assertIn('.SUBCKT T12AX7', f.read())


class TestSoftL1OutlierRobustness(unittest.TestCase):
    def test_default_loss_keeps_the_max_error_the_gate_judges(self):
        # curve-check judges max AND median (10 %). On kit/models/curves soft_l1 lowers the median and raises the max: it is an option for bad points, not the default.
        if not ngspice_bin():
            self.skipTest('ngspice not installed')
        d = fit_curve._read_csv(os.path.join(KIT, 'models', 'curves', 'BAT54_if_vf.csv'), 2, kind='diode')
        self.assertEqual(fit_curve.fit_device('diode', d)[0], fit_curve.fit_device('diode', d, loss='linear')[0])
        self.assertLess(fit_curve.fit_device('diode', d)[1], fit_curve.fit_device('diode', d, loss='soft_l1')[1])

    def test_cli_default_is_linear_and_the_option_reaches_the_fit(self):
        # one bad point: linear and soft_l1 must give different cards, so equal output means the default really is linear
        td = tempfile.mkdtemp(prefix='gmk_loss_'); self.addCleanup(shutil.rmtree, td, True)
        vg, va = np.repeat([-0.5, -1.0, -1.5], 6), np.tile(np.linspace(100.0, 300.0, 6), 3)
        ia = fit_curve.koren_ia([100.0, 1.4, 1060.0, 600.0, 300.0], vg, va); ia[4] *= 1.6
        vs = np.linspace(0.45, 0.75, 10); i = 2.5e-9 * (np.exp(vs / (1.75 * 0.02585)) - 1); i[4] *= 1.6
        for kind, rows in (('triode', zip(vg, va, ia)), ('diode', zip(vs, i))):
            if kind == 'diode' and not ngspice_bin(): continue
            with open(os.path.join(td, 'd.csv'), 'w', encoding='utf-8') as f: f.write(''.join(','.join(f'{x:.6g}' for x in r) + '\n' for r in rows))
            def cli(*a): return subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'fit_curve.py'), kind, 'd.csv', '--name', 'X', '--src', 't', *a], cwd=td, capture_output=True, text=True, encoding='utf-8').stdout
            lin = cli('--loss', 'linear'); self.assertIn('.MODEL X', lin)
            self.assertEqual(cli(), lin, kind); self.assertNotEqual(cli('--loss', 'soft_l1'), lin, kind)
        self.assertEqual(fit_curve.fit_triode(vg, va, ia), fit_curve.fit_triode(vg, va, ia, loss='linear'))

    def test_cli_rejects_unknown_loss(self):
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'fit_curve.py'), 'diode', os.path.join(KIT, 'models', 'curves', 'BAT54_if_vf.csv'), '--loss', 'l1'],
                           capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertNotIn('Traceback', r.stderr)

    def test_triode_soft_l1_beats_linear_on_outlier(self):
        # True 12AX7-like Koren parameters
        true_p = [100.0, 1.4, 1060.0, 600.0, 300.0]
        vg = np.repeat(np.array([0.0, -0.5, -1.0, -1.5, -2.0]), 8)
        va = np.tile(np.linspace(60.0, 260.0, 8), 5)
        ia_true = fit_curve.koren_ia(true_p, vg, va)
        ia_corrupt = ia_true.copy()
        # Inject one bad digitized outlier (10x spike)
        ia_corrupt[15] *= 10.0

        res_lin = fit_curve.fit_triode(vg, va, ia_corrupt, loss='linear')
        res_rob = fit_curve.fit_triode(vg, va, ia_corrupt, loss='soft_l1')

        p_lin = [res_lin[k] for k in ('MU', 'EX', 'KG1', 'KP', 'KVB')]
        p_rob = [res_rob[k] for k in ('MU', 'EX', 'KG1', 'KP', 'KVB')]
        err_lin = float(np.max(np.abs(fit_curve.koren_ia(p_lin, vg, va) / ia_true - 1.0)) * 100.0)
        err_rob = float(np.max(np.abs(fit_curve.koren_ia(p_rob, vg, va) / ia_true - 1.0)) * 100.0)

        self.assertGreater(err_lin, 5.0, f'Expected linear loss to be broken by outlier, got {err_lin:.2f}%')
        self.assertLess(err_rob, 1.0, f'Expected soft_l1 loss to reject outlier, got {err_rob:.2f}%')

    def test_diode_soft_l1_beats_linear_on_outlier(self):
        if not ngspice_bin():
            self.skipTest('ngspice not installed')
        ng = ngspice_bin()
        vs = np.linspace(0.4, 0.85, 20)
        with tempfile.TemporaryDirectory(prefix='gmk_outl_') as td:
            deck = ['* truth', '.model M D (IS=2.5e-9 N=1.75 RS=0.6)', 'D1 c 0 M', 'VC c 0 0',
                    '.options tnom=27 temp=27 reltol=1e-6 abstol=1e-15', '.control', 'set numdgt=9',
                    'set wr_singlescale', 'set appendwrite']
            for v in vs:
                deck += [f'alter VC={v:.9g}', 'op', 'wrdata y.txt i(vc)', 'destroy all']
            deck += ['quit 0', '.endc', '.end', '']
            with open(os.path.join(td, 't.cir'), 'w') as f:
                f.write('\n'.join(deck))
            subprocess.run([ng, '-b', 't.cir'], capture_output=True, text=True, cwd=td, check=True)
            ia_true = np.abs(np.loadtxt(os.path.join(td, 'y.txt'))[:, 1])

        ia_corrupt = ia_true.copy()
        ia_corrupt[10] *= 50.0  # massive digitizer glitch
        d_bad = np.c_[vs, ia_corrupt]
        card_lin, _, _ = fit_curve.fit_device('diode', d_bad, loss='linear')
        card_rob, _, _ = fit_curve.fit_device('diode', d_bad, loss='soft_l1')

        def eval_err(card):
            with tempfile.TemporaryDirectory(prefix='gmk_ev_') as td:
                deck = ['* eval', f'.model M {card}', 'D1 c 0 M', 'VC c 0 0',
                        '.options tnom=27 temp=27 reltol=1e-6 abstol=1e-15', '.control', 'set numdgt=9',
                        'set wr_singlescale', 'set appendwrite']
                for v in vs:
                    deck += [f'alter VC={v:.9g}', 'op', 'wrdata y.txt i(vc)', 'destroy all']
                deck += ['quit 0', '.endc', '.end', '']
                with open(os.path.join(td, 't.cir'), 'w') as f:
                    f.write('\n'.join(deck))
                subprocess.run([ng, '-b', 't.cir'], capture_output=True, text=True, cwd=td, check=True)
                ia_sim = np.abs(np.loadtxt(os.path.join(td, 'y.txt'))[:, 1])
                return float(np.max(np.abs(ia_sim / ia_true - 1.0)) * 100.0)

        err_lin = eval_err(card_lin)
        err_rob = eval_err(card_rob)
        self.assertGreater(err_lin, 15.0, f'Expected linear loss to fail on 50x outlier, got {err_lin:.2f}%')
        self.assertLess(err_rob, 3.0, f'Expected soft_l1 loss to stay accurate, got {err_rob:.2f}%')


class TestVerifyBatchedWrdata(unittest.TestCase):
    def test_verify_diode_batched(self):
        if not ngspice_bin():
            self.skipTest('ngspice not installed')
        vs = np.linspace(0.4, 0.85, 16)
        with tempfile.TemporaryDirectory(prefix='gmk_vb_') as td:
            deck = ['* truth', '.model M D (IS=2.5e-9 N=1.75 RS=0.6)', 'D1 c 0 M', 'VC c 0 0',
                    '.options tnom=27 temp=27 reltol=1e-6 abstol=1e-15', '.control', 'set numdgt=9',
                    'set wr_singlescale', 'set appendwrite']
            for v in vs:
                deck += [f'alter VC={v:.9g}', 'op', 'wrdata y.txt i(vc)', 'destroy all']
            deck += ['quit 0', '.endc', '.end', '']
            with open(os.path.join(td, 't.cir'), 'w') as f:
                f.write('\n'.join(deck))
            subprocess.run([ngspice_bin(), '-b', 't.cir'], capture_output=True, text=True, cwd=td, check=True)
            ia = np.abs(np.loadtxt(os.path.join(td, 'y.txt'))[:, 1])
        ok = fit_curve.verify_with_ngspice(
            'diode', '.MODEL M D (IS=2.5e-9 N=1.75 RS=0.6)', 'M', np.c_[vs, ia], max_err=1.0, max_cap=1.0
        )
        self.assertTrue(ok)
        self.assertLess(fit_curve.verify_with_ngspice.last_stats['max_rel_err'], 0.05)

    def test_every_shipped_bjt_card_still_has_ic_and_hfe(self):
        # Two currents per row: `wrdata f -i(VC) -i(VB)` is ONE expression (a difference), which made every BJT curve-check fail
        if not ngspice_bin():
            self.skipTest('ngspice not installed')
        import dk_engine
        cards = dk_engine.parse_models(os.path.join(KIT, 'models', 'audio_std.lib'))
        names = sorted(f[:-len('_vbe_hfe.csv')] for f in os.listdir(os.path.join(KIT, 'models', 'curves')) if f.endswith('_vbe_hfe.csv'))
        self.assertGreaterEqual(len(names), 11)
        for name in names:
            pol = 'P' if cards[name][0].upper() == 'PNP' else 'N'
            d = fit_curve._read_csv(os.path.join(KIT, 'models', 'curves', f'{name}_vbe_hfe.csv'), 3, 4, kind='bjt')
            card, _ = dk_engine.matched_card(name, *cards[name])
            fit_curve.verify_with_ngspice.last_stats = {}
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf): self.assertTrue(fit_curve.verify_with_ngspice('bjt', card, name, d, pol))
            shown = [float(l.split()[5]) for l in buf.getvalue().splitlines() if l.startswith('Vbe=')]
            np.testing.assert_allclose(shown, np.abs(d[:, 2] / d[:, 3]), atol=0.051)     # the hFE column is Ic / Ib of the CSV
            st = fit_curve.verify_with_ngspice.last_stats
            self.assertEqual(st['points'], len(d))
            self.assertLess(st['median_rel_err'], 25.0, name)
            self.assertLess(st['hfe_median_rel_err'], 25.0, name)

    def test_missing_row_never_shifts_values_onto_other_points(self):
        # ngspice writes no row for a point that does not converge: the rows after it must not be read as the next points
        full = fit_curve._run_wrdata_batch
        vs = np.linspace(0.4, 0.8, 5)
        def lose_row_2(*a, **k):
            r, m = full(*a, **k)
            return r, np.delete(m, 1, axis=0)
        fit_curve._run_wrdata_batch = lose_row_2
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ok = fit_curve.verify_with_ngspice('diode', '.MODEL M D (IS=2.5e-9 N=1.75 RS=0.6)', 'M', np.c_[vs, vs])
        finally:
            fit_curve._run_wrdata_batch = full
        self.assertFalse(ok)
        rows = [l for l in buf.getvalue().splitlines() if l.startswith('V=')]
        self.assertEqual(len(rows), 5)
        self.assertTrue(all('nan' in l for l in rows), buf.getvalue())


class TestCurrentFloor(unittest.TestCase):
    """A tracer prints currents in steps (uTracer: 0.01 mA). A point printed as 0 has no relative error: 178345100 % came out for a good ECC81 table."""
    P = [100.0, 1.4, 1060.0, 600.0, 300.0]
    CARD = '.MODEL TX TRIODE (MU=100 EX=1.4 KG1=1060 KP=600 KVB=300)\n'

    def setUp(self):
        if not ngspice_bin():
            self.skipTest('ngspice not installed')
        self.td = tempfile.mkdtemp(prefix='gmk_fl_'); self.addCleanup(shutil.rmtree, self.td, True)
        with open(os.path.join(self.td, 'm.lib'), 'w', encoding='utf-8') as f:
            f.write('* gmk: UNVERIFIED src=t range="t"\n' + self.CARD)

    def table(self, extra=()):
        vg, va = np.repeat([-0.5, -1.0, -1.5, -2.0], 6), np.tile(np.linspace(40.0, 250.0, 6), 4)
        ma = np.round(fit_curve.koren_ia(self.P, vg, va) * 1e3, 2)                     # 0.01 mA steps, as printed
        self.zeros = int((ma == 0).sum()); self.assertGreater(self.zeros, 0); self.total = len(ma) + len(extra)
        rows = [(g, v, i * 1e-3) for g, v, i in zip(vg, va, ma)] + list(extra)
        with open(os.path.join(self.td, 'd.csv'), 'w', encoding='utf-8') as f:
            f.write('# src=t page=1 method=plot tool=uTracer\nvg_v,va_v,ia_a\n' + ''.join(f'{g:g},{v:g},{i:g}\n' for g, v, i in rows))

    def cli(self, *a):
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'fit_curve.py'), *a], capture_output=True, text=True, encoding='utf-8', cwd=self.td)
        return r.returncode, r.stdout + r.stderr

    def maxerr(self, o):
        return float(o.split('max_rel_err = ')[1].split('%')[0])

    def test_zero_current_points_are_dropped_and_counted(self):
        self.table()
        rc, o = self.cli('verify', 'm.lib', 'TX', 'd.csv', '--kind', 'triode', '--max-err', '50', '--out', 'e.txt')
        self.assertEqual(rc, 0, o)
        self.assertLess(self.maxerr(o), 60.0)
        msg = f'dropped {self.zeros} of {self.total} points'
        self.assertIn(msg, o)
        with open(os.path.join(self.td, 'e.txt'), encoding='utf-8') as f:
            self.assertIn(msg, f.read())                                                # the evidence says it too

    def test_ia_min_drops_the_coarse_points(self):
        self.table()
        rc, o = self.cli('verify', 'm.lib', 'TX', 'd.csv', '--kind', 'triode', '--ia-min', '2e-4', '--out', '-')
        self.assertEqual(rc, 0, o)
        self.assertLess(self.maxerr(o), 5.0)

    def test_a_dropped_point_where_the_card_conducts_is_a_FAIL(self):
        # table says 0 mA, card gives about 2 mA: dropping it would hide a wrong card
        self.table([(-0.5, 251.0, 0.0)])
        rc, o = self.cli('verify', 'm.lib', 'TX', 'd.csv', '--kind', 'triode', '--ia-min', '2e-4', '--out', '-')
        self.assertEqual(rc, 1, o)
        self.assertIn('Va=251', [l for l in o.splitlines() if l.startswith('FAIL')][0])

    def test_dropping_almost_everything_is_a_FAIL(self):
        self.table()
        rc, o = self.cli('verify', 'm.lib', 'TX', 'd.csv', '--kind', 'triode', '--ia-min', '1', '--out', '-')
        self.assertEqual(rc, 1, o)

    def test_bad_value_is_refused(self):
        self.table()
        for v in ('x', '-1', 'nan'):
            rc, o = self.cli('verify', 'm.lib', 'TX', 'd.csv', '--kind', 'triode', '--ia-min', v, '--out', '-')
            self.assertEqual(rc, 2, v + o); self.assertNotIn('Traceback', o)

    def diode(self, rows, head='# src=t page=1 method=table\n', card='IS=2.5e-9 N=1.75 RS=0.5'):
        with open(os.path.join(self.td, 'd.csv'), 'w', encoding='utf-8') as f: f.write(head + 'v_v,i_a\n' + ''.join(f'{v:g},{i:g}\n' if isinstance(i, float) else f'{v:g},{i}\n' for v, i in rows))
        with open(os.path.join(self.td, 'd.lib'), 'w', encoding='utf-8') as f: f.write(f'* gmk: VERIFIED src=t range="t"\n.MODEL DX D ({card})\n')

    def true_diode(self, vs):       # RS = 0 so the closed form is exact
        return [(float(v), float(f'{2.5e-9 * (np.exp(v / (1.75 * 0.025865)) - 1):.6g}')) for v in vs]

    def test_ia_min_can_not_hide_a_wrong_card_from_VERIFIED(self):
        # reviewer's case: the card is good at the top and 80 % low below, `--ia-min` drops exactly the bad points
        from gmk.core import curve_evidence_err
        rows = [(v, i * (5.0 if v < 0.65 else 1.0)) for v, i in self.true_diode(np.linspace(0.5, 0.8, 16))]
        self.diode(rows, card='IS=2.5e-9 N=1.75 RS=0')
        rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--ia-min', '0.02', '--out', 'evidence/curve_DX.txt')
        cwd = os.getcwd(); self.addCleanup(os.chdir, cwd); os.chdir(self.td)
        self.assertIsNotNone(curve_evidence_err('.', 'd.lib', 'DX'), o)
        # the same evidence without left-out readings is accepted: the refusal is about --ia-min
        self.diode(self.true_diode(np.linspace(0.5, 0.8, 16)), card='IS=2.5e-9 N=1.75 RS=0')
        rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--out', 'evidence/curve_DX.txt')
        self.assertIsNone(curve_evidence_err('.', 'd.lib', 'DX'), o)

    def test_a_dropped_reading_far_from_the_card_is_a_FAIL_on_either_side(self):
        # card gives 0 at a point read as 0.19 mA and the floor is 0.15 mA below... the difference is larger than the floor
        rows = self.true_diode(np.linspace(0.5, 0.8, 16)); self.diode(rows, card='IS=2.5e-9 N=1.75 RS=0')
        rows[0] = (0.45, -0.0009); self.diode(rows, card='IS=2.5e-9 N=1.75 RS=0')          # |reading| under the floor, sign wrong
        rows[1] = (0.62, 1e-6); self.diode(rows, card='IS=2.5e-9 N=1.75 RS=0')             # card conducts 2.2 mA there
        rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--ia-min', '1.5e-3', '--out', '-')
        self.assertEqual(rc, 1, o); self.assertIn('0.62', [l for l in o.splitlines() if l.startswith('FAIL')][0])

    def test_nan_and_inf_readings_are_refused(self):
        for bad in ('nan', 'inf', '-inf', '1e999'):
            rows = self.true_diode(np.linspace(0.5, 0.8, 10)); rows[3] = (rows[3][0], bad); self.diode(rows, card='IS=2.5e-9 N=1.75 RS=0')
            rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--out', '-')
            self.assertEqual(rc, 1, bad + o); self.assertNotIn('Traceback', o)

    def test_a_zero_reading_is_judged_against_the_printed_step_not_the_smallest_reading(self):
        rows = [(0.70, 0.0)] + [(v, round(i, 3)) for v, i in self.true_diode([0.76, 0.78, 0.80, 0.82, 0.84])]
        self.diode(rows, card='IS=2.5e-9 N=1.75 RS=0')                                     # card: 13 mA at 0.70 V, table steps 1 mA
        rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--out', '-')
        self.assertEqual(rc, 1, o); self.assertIn('0.7', [l for l in o.splitlines() if l.startswith('FAIL')][0])

    def test_origin_row_does_not_fail_a_good_small_table(self):
        self.diode([(0.0, 0.0)] + self.true_diode([0.6, 0.65, 0.7, 0.75]), card='IS=2.5e-9 N=1.75 RS=0')
        rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--out', '-')
        self.assertEqual(rc, 0, o)

    def test_origin_row_does_not_stand_in_for_real_points(self):
        for zeros, n in (([(0.0, 0.0)], 1), ([(0.0, 0.0)], 3), ([(0.0, 0.0), (0.01, 0.0)], 3)):
            self.diode(zeros + self.true_diode([0.6, 0.65, 0.7][:n]), card='IS=2.5e-9 N=1.75 RS=0')
            rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--out', '-')
            self.assertEqual(rc, 1, o); self.assertIn(f'only {n} of', o)

    def test_printed_step_comes_from_the_text_of_the_table(self):
        # `0.0100 ... 0.2000` is printed in 0.1 mA steps: `0.0000` where the card gives 9 mA is a wrong card, not rounding
        i = dict(self.true_diode([0.68, 0.70, 0.72, 0.74, 0.76, 0.78])); self.assertGreater(i[0.68], 0.008)
        for sep, dec in ((',', '.'), (';', ',')):
            t = f'0.68{sep}0.0000\n' + ''.join(f'{v:g}{sep}{round(x, 2):.4f}\n' for v, x in list(i.items())[1:])
            with open(os.path.join(self.td, 'd.csv'), 'w', encoding='utf-8') as f: f.write('# src=t page=1 method=table\n' + t.replace('.', dec))
            with open(os.path.join(self.td, 'd.lib'), 'w', encoding='utf-8') as f: f.write('* gmk: VERIFIED src=t range="t"\n.MODEL DX D (IS=2.5e-9 N=1.75 RS=0)\n')
            rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--max-err', '60', '--out', '-')
            self.assertEqual(rc, 1, o); self.assertIn('far from the card', o)

    def test_one_bjt_row_without_ib_is_refused(self):
        # it used to switch the hFE check off for the whole table
        with open(os.path.join(KIT, 'models', 'curves', '2N3904_vbe_hfe.csv'), encoding='utf-8') as f: L = [l for l in f.read().splitlines() if l[:1] != '#']
        with open(os.path.join(self.td, 'q.csv'), 'w', encoding='utf-8') as f: f.write('\n'.join(L[:-1] + [L[-1].rsplit(',', 1)[0]]) + '\n')
        rc, o = self.cli('verify', os.path.join(KIT, 'models', 'audio_std.lib'), '2N3904', 'q.csv', '--kind', 'bjt', '--max-err', '50', '--out', '-')
        self.assertEqual(rc, 1, o); self.assertIn('1 malformed', o)

    def test_bom_file_is_read_by_every_reader(self):
        from gmk.core import csv_method, digitizer_error
        p = os.path.join(self.td, 'b.csv')
        with open(p, 'w', encoding='utf-8-sig') as f: f.write('# src=t page=1 method=table\nv_v,i_a\n0.6,1e-3\n')
        self.assertEqual(csv_method(p), 'table')
        with open(p, 'w', encoding='utf-8-sig') as f: f.write('# src=t page=1 method=plot tool=eye\nv_v,i_a\n0.6,1e-3\n')
        self.assertIsNotNone(digitizer_error(p))
        with open(os.path.join(self.td, 'b.sub'), 'w', encoding='utf-8-sig') as f: f.write('.SUBCKT T P K\nR1 P K 1k\n.ENDS\n')
        rc, o = self.cli('sanitize', 'b.sub', '--out', '-'); self.assertTrue(o.startswith('.SUBCKT'), repr(o[:20]))

    def test_one_to_four_points_left_is_a_FAIL(self):
        for left in (1, 4):
            rows = self.true_diode(np.linspace(0.5, 0.8, 12)); self.diode(rows, card='IS=2.5e-9 N=1.75 RS=0')
            rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--ia-min', f'{rows[-left][1] * 0.999:.6g}', '--out', '-')
            self.assertEqual(rc, 1, o); self.assertIn(f'only {left} of 12', o)

    def test_utracer_row_with_a_missing_cell_is_refused(self):
        with open(os.path.join(self.td, 'm.utd'), 'w', encoding='utf-8') as f:
            f.write(TestFitCurveEuropeanParser.UTD + '9        1          0.40          -20            200.0          200.0         12.59\r\n')
        rc, o = self.cli('triode', 'm.utd', '--name', 'F', '--src', 't')
        self.assertEqual(rc, 1, o); self.assertIn('1 malformed row', o)

    def test_missing_or_odd_files_give_a_FAIL_line(self):
        for a in (('triode', 'none.csv', '--name', 'F'), ('sanitize', 'none.sub', '--out', '-')):
            rc, o = self.cli(*a); self.assertNotEqual(rc, 0); self.assertIn('FAIL', o); self.assertNotIn('Traceback', o)
        head = TestFitCurveEuropeanParser.UTD.split('\r\n')[0].encode() + b'\r\n'; rnd = np.random.default_rng(3)      # G7d: a binary file named .utd, alone and behind the real head line
        for b in (b'', b'\x00' * 500, bytes(range(256)) * 8, rnd.bytes(3000), head + rnd.bytes(3000), head + b'\xff\xfe;\t1,2\x00', head.decode().encode('utf-16')):
            with open(os.path.join(self.td, 'bin.utd'), 'wb') as f: f.write(b)
            rc, o = self.cli('triode', 'bin.utd', '--name', 'F', '--src', 't'); self.assertEqual(rc, 1, o); self.assertRegex(o, r'^FAIL bin\.utd: '); self.assertEqual(len(o.strip().splitlines()), 1, o)
        rows = self.true_diode(np.linspace(0.5, 0.8, 10)); self.diode(rows, card='IS=2.5e-9 N=1.75 RS=0')
        with open(os.path.join(self.td, 'd.csv'), 'rb') as f: b = f.read()
        for enc in (b'# 20 \xb5A\n' + b, b'\xef\xbb\xbf' + b):                            # cp1252 comment, UTF-8 BOM (Excel)
            with open(os.path.join(self.td, 'd.csv'), 'wb') as f: f.write(enc)
            rc, o = self.cli('verify', 'd.lib', 'DX', 'd.csv', '--kind', 'diode', '--out', '-'); self.assertEqual(rc, 0, o)

    def test_fit_header_states_an_error_that_means_something(self):
        self.table()
        rc, o = self.cli('triode', 'd.csv', '--name', 'F', '--src', 't')
        self.assertEqual(rc, 0, o)
        self.assertLess(float(o.split('max_err=')[1].split('%')[0]), 100.0)
        self.assertIn(f'dropped {self.zeros} of {self.total} points', o)

    def test_diode_fit_survives_zero_rows(self):
        vs = np.linspace(0.4, 0.8, 12); i = 2.5e-9 * (np.exp(vs / (1.75 * 0.02585)) - 1)
        with open(os.path.join(self.td, 'z.csv'), 'w', encoding='utf-8') as f:
            f.write('v_v,i_a\n0.1,0\n0.2,0\n' + ''.join(f'{v:g},{x:.6g}\n' for v, x in zip(vs, i)))
        rc, o = self.cli('diode', 'z.csv', '--name', 'D', '--src', 't')
        self.assertEqual(rc, 0, o)
        self.assertLess(float(o.split('max_err=')[1].split('%')[0]), 5.0, o)

    def test_curve_check_passes_the_option_on(self):
        self.table()
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'gmk.py'), 'curve-check', '--ia-min', '2e-4', 'm.lib', 'TX', 'd.csv', '--kind', 'triode', '--out', '-'],
                           capture_output=True, text=True, encoding='utf-8', cwd=self.td)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestGmkTimeoutParsing(unittest.TestCase):
    def _with_env(self, val):
        from unittest import mock
        env = dict(os.environ)
        if val is None:
            env.pop('GMK_TIMEOUT', None)
        else:
            env['GMK_TIMEOUT'] = val
        return mock.patch.dict(os.environ, env, clear=True)

    def test_unset_and_blank_return_default_60(self):
        for val in (None, '', '   '):
            with self.subTest(GMK_TIMEOUT=val):
                with self._with_env(val):
                    self.assertEqual(fit_curve._gmk_timeout(), 60.0)

    def test_valid_values_return_float(self):
        for raw, expected in (('12.5', 12.5), ('60', 60.0), ('86400', 86400.0)):
            with self.subTest(GMK_TIMEOUT=raw):
                with self._with_env(raw):
                    self.assertEqual(fit_curve._gmk_timeout(), expected)

    def test_invalid_values_fail_closed(self):
        for bad in ('abc', '0', '-5', 'nan', 'inf', '-inf', '1e400', '86401'):
            with self.subTest(GMK_TIMEOUT=bad):
                with self._with_env(bad):
                    with self.assertRaises(ValueError) as ctx:
                        fit_curve._gmk_timeout()
                    msg = str(ctx.exception)
                    self.assertIn('FAIL', msg)
                    self.assertIn('GMK_TIMEOUT', msg)


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)      # selftest passes the path of gmk.py: it is not a test name
