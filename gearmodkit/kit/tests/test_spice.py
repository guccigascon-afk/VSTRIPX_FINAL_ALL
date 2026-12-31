#!/usr/bin/env python3
"""Unit tests for core gates and helpers in gmk.spice (no numpy or ngspice required)."""
import math
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import spice  # noqa: E402


class _TmpDirMixin:
    def _tmp(self):
        td = tempfile.TemporaryDirectory(prefix='gmk_spice_test_')
        self.addCleanup(td.cleanup)
        return pathlib.Path(td.name)


class TestFixturesAndHeatWarn(_TmpDirMixin, unittest.TestCase):
    def test_fixtures_parses_numeric_rows_and_skips_missing(self):
        d = self._tmp()
        p = d / 'sync_map.tsv'
        p.write_text(
            '\n'.join([
                '# comment\t-\tsrc\tVERIFIED\t10',
                'VPP\t-\tdatasheet\tVERIFIED\t15.0',
                'R_LOAD\t-\tbench\tUNVERIFIED\t10k',
                'C_BYP\tC1\tdatasheet\tVERIFIED\t100n',
                'EMPTY_VAL\t-\tdatasheet\tVERIFIED\t',
                'SHORT\t-\tsrc',
                'BAD_COMMENT',
            ]) + '\n',
            encoding='utf-8',
        )
        fx, st = spice.fixtures(['', None, str(d / 'missing.tsv'), str(p)])
        self.assertEqual(fx, {'VPP': 15.0, 'R_LOAD': 10000.0})
        self.assertEqual(st, {'VPP': 'VERIFIED', 'R_LOAD': 'UNVERIFIED'})

    def test_fixtures_rejects_non_numeric_value(self):
        p = self._tmp() / 'bad.tsv'
        p.write_text('FOO\t-\tdatasheet\tVERIFIED\tnotanumber\n', encoding='utf-8')
        with self.assertRaisesRegex(SystemExit, 'not a number'):
            spice.fixtures([str(p)])

    def test_heat_warn_threshold_and_ordering(self):
        self.assertEqual(spice.heat_warn({}), '')
        self.assertEqual(spice.heat_warn({'Q1': 0.099, 'D1': 0.0}), '')
        msg = spice.heat_warn({'Q1': 0.1, 'Q2': 0.456, 'Q3': 0.05})
        self.assertTrue(msg.startswith('# WARN hot part'))
        self.assertIn('Q2 0.46 W, Q1 0.10 W', msg)
        self.assertNotIn('Q3', msg)


class TestSubcktsAndLibGate(_TmpDirMixin, unittest.TestCase):
    def test_subckts_parses_models_and_ports_without_params(self):
        self.assertEqual(spice.subckts(None), (set(), {}))
        p = self._tmp() / 'parts.lib'
        p.write_text(
            '.model 2n3904 npn (IS=1e-14 BF=200)\n'
            '.MODEL d1n4148 D(IS=2.5e-9)\n'
            '.subckt opamp_x in_p in_n vp vn out gain=1e5 bw=10meg\n'
            '.ends\n',
            encoding='utf-8',
        )
        mods, subs = spice.subckts(str(p))
        self.assertEqual(mods, {'2N3904', 'D1N4148'})
        self.assertEqual(subs, {'OPAMP_X': ['in_p', 'in_n', 'vp', 'vn', 'out']})

    def test_subckts_missing_file_returns_empty(self):
        self.assertEqual(spice.subckts(str(self._tmp() / 'nope.lib')), (set(), {}))

    def test_lib_tags_handles_statuses_continuations_and_untagged(self):
        p = self._tmp() / 'm.lib'
        p.write_text(
            '* gmk: VERIFIED src=datasheet_p4\n'
            '.model Q1 NPN (IS=1e-14\n'
            '+ BF=200)\n'
            '\n'
            '* gmk: proxy src=fit_2026\n'
            '* ordinary comment after tag\n'
            '.subckt X1 1 2 3\n'
            '.ends\n'
            '* gmk: UNVERIFIED\n'
            '.model D_NOSRC D (IS=1e-14)\n'
            '.model D_UNTAG D (IS=1e-14)\n',
            encoding='utf-8',
        )
        tags = spice.lib_tags(str(p))
        self.assertEqual(tags['Q1']['status'], 'VERIFIED')
        self.assertEqual(tags['Q1']['src'], 'datasheet_p4')
        self.assertEqual(tags['X1']['status'], 'PROXY')
        self.assertEqual(tags['X1']['src'], 'fit_2026')
        self.assertEqual(tags['D_NOSRC']['status'], 'UNVERIFIED')
        self.assertIsNone(tags['D_NOSRC']['src'])
        self.assertEqual(tags['D_UNTAG'], {'status': None, 'src': None, 'line': None})

    def test_lib_gate_passes_verified_warns_soft_and_blocks_bad(self):
        p = self._tmp() / 'g.lib'
        p.write_text(
            '* gmk: VERIFIED src=ds1\n'
            '.model QOK NPN (IS=1e-14)\n'
            '* gmk: PROXY src=fit1\n'
            '.model QPRX NPN (IS=1e-14)\n'
            '* gmk: UNVERIFIED src=est1\n'
            '.model QUNV NPN (IS=1e-14)\n'
            '* gmk: VERIFIED\n'
            '.model QNOSRC NPN (IS=1e-14)\n'
            '.model QRAW NPN (IS=1e-14)\n',
            encoding='utf-8',
        )
        self.assertIsNone(spice.lib_gate(str(p), {'QOK', 'UNKNOWN'}))
        note = spice.lib_gate(str(p), {'QOK', 'QPRX', 'QUNV'})
        self.assertIn('QPRX PROXY', note)
        self.assertIn('QUNV UNVERIFIED', note)
        self.assertNotIn('QOK', note)
        with self.assertRaisesRegex(SystemExit, 'QNOSRC.*QRAW|QRAW.*QNOSRC'):
            spice.lib_gate(str(p), {'QOK', 'QNOSRC', 'QRAW'})


class TestCardAndG3Gates(unittest.TestCase):
    def test_card_gate_ignores_unknown_model_or_type(self):
        spice.card_gate('U1', 'NPN', 'MISSING', {}, {'C': '1', 'B': '2', 'E': '0'}, {'0'})
        spice.card_gate('R1', 'R', '10K', {'10K': ('d', {})}, {'1': 'a', '2': 'b'}, {'0'})

    def test_card_gate_type_kind_mismatch(self):
        cards = {
            'Q2': ('pnp', {'IS': 1e-14}),
            'VT': ('triode', {'MU': 100, 'EX': 1.4, 'KG1': 1000, 'KP': 600, 'KVB': 300}),
        }
        with self.assertRaisesRegex(SystemExit, 'part type NPN.*PNP'):
            spice.card_gate('Q1', 'NPN', 'Q2', cards, {'C': '1', 'B': '2', 'E': '0'}, {'0'})
        with self.assertRaisesRegex(SystemExit, 'part type ZENER.*TRIODE'):
            spice.card_gate('D1', 'ZENER', 'VT', cards, {'A': '1', 'K': '0'}, {'0'})
        # Generic BJT accepts both npn and pnp; JFET accepts njf and pjf
        spice.card_gate('Q3', 'BJT', 'q2', cards, {'C': '1', 'B': '2', 'E': '0'}, {'0'})
        spice.card_gate('J1', 'JFET', 'JMOD', {'JMOD': ('pjf', {})}, {'D': '1', 'G': '2', 'S': '0'}, {'0'})

    def test_card_gate_zener_requires_bv(self):
        # Required mutant kill for spice.py:100
        with self.assertRaisesRegex(SystemExit, 'ZENER.*without BV'):
            spice.card_gate('D1', 'ZENER', 'DZ', {'DZ': ('d', {'IS': 1e-14})}, {'A': '1', 'K': '0'}, {'0'})
        with self.assertRaisesRegex(SystemExit, 'ZENER.*without BV'):
            spice.card_gate('D1', 'ZENER', 'DZ', {'DZ': ('d', {'IS': 1e-14, 'BV': 0})}, {'A': '1', 'K': '0'}, {'0'})
        spice.card_gate('D1', 'ZENER', 'DZ', {'DZ': ('d', {'IS': 1e-14, 'BV': 5.1})}, {'A': '1', 'K': '0'}, {'0'})

    def test_card_gate_tube_requires_core_keys(self):
        tri_ok = {'MU': 100, 'EX': 1.4, 'KG1': 1060, 'KP': 600, 'KVB': 300}
        pen_ok = {**tri_ok, 'KG2': 4500}
        spice.card_gate('V1', 'TRIODE', '12AX7', {'12AX7': ('triode', tri_ok)}, {'P': '1', 'G': '2', 'K': '0'}, {'0'})
        spice.card_gate('V2', 'PENTODE', 'EL34', {'EL34': ('pentode', pen_ok)}, {'P': '1', 'G2': '2', 'G': '3', 'K': '0'}, {'0'})
        bad_tri = dict(tri_ok)
        del bad_tri['KVB']
        with self.assertRaisesRegex(SystemExit, 'lacks KVB'):
            spice.card_gate('V1', 'TRIODE', '12AX7', {'12AX7': ('triode', bad_tri)}, {'P': '1', 'G': '2', 'K': '0'}, {'0'})
        bad_pen = dict(pen_ok)
        del bad_pen['KG2']
        with self.assertRaisesRegex(SystemExit, 'lacks KG2'):
            spice.card_gate('V2', 'PENTODE', 'EL34', {'EL34': ('pentode', bad_pen)}, {'P': '1', 'G2': '2', 'G': '3', 'K': '0'}, {'0'})

    def test_g3_gate_separate_suppressor_tubes(self):
        for tube in ('6AS6', '6AS6W', '5725', '6187', 'JAN-5725_MOD'):
            with self.subTest(tube=tube):
                with self.assertRaisesRegex(SystemExit, 'separate suppressor grid'):
                    spice.g3_gate('V1', tube, {'P': '1', 'G2': '2', 'G': '3', 'K': '4'}, {'0', 'GND'})
        # Non-7CM pentode without G3 pin is allowed
        spice.g3_gate('V1', 'EF86', {'P': '1', 'G2': '2', 'G': '3', 'K': '4'}, {'0'})
        # G3 tied to K (same node or both ground) passes
        spice.g3_gate('V1', '6AS6W', {'P': '1', 'G2': '2', 'G': '3', 'G3': '4', 'K': '4'}, {'0'})
        spice.g3_gate('V1', '5725', {'P': '1', 'G2': '2', 'G': '3', 'g3': '0', 'K': 'GND'}, {'0', 'GND'})
        # Floating or separate G3 fails
        with self.assertRaisesRegex(SystemExit, 'not connected'):
            spice.g3_gate('V1', '6187', {'P': '1', 'G2': '2', 'G': '3', 'G3': '-', 'K': '4'}, {'0'})
        with self.assertRaisesRegex(SystemExit, 'on node 5'):
            spice.g3_gate('V1', '6AS6', {'P': '1', 'G2': '2', 'G': '3', 'G3': '5', 'K': '4'}, {'0'})
        # card_gate dispatches PENTODE to g3_gate
        pen_ok = {'MU': 30, 'EX': 1.3, 'KG1': 1200, 'KG2': 4000, 'KP': 200, 'KVB': 100}
        with self.assertRaisesRegex(SystemExit, 'separate suppressor grid'):
            spice.card_gate('V1', 'PENTODE', '5725', {'5725': ('pentode', pen_ok)}, {'P': '1', 'G2': '2', 'G': '3', 'K': '4'}, {'0'})


class TestVcaGainExpr(unittest.TestCase):
    @staticmethod
    def _eval_expr(expr, v):
        env = {'v': v, 'min': min, 'max': max, 'exp': math.exp, 'tanh': math.tanh}
        assert expr.startswith('exp((') and expr.endswith('))')
        inner = expr.replace('V(ECP,ECN)', 'v')[5:-2]
        m_cond, rest = inner.split(')?(', 1)
        pos_part, neg_branch = rest.split('):((', 1)
        neg_cond, neg_rest = neg_branch[:-1].split(')?(', 1)
        neg_part, mid_part = neg_rest.split('):(', 1)
        g = {'__builtins__': {}}
        if eval(m_cond + ')', g, env):
            return math.exp(eval(pos_part, g, env))
        if eval('(' + neg_cond + ')', g, env):
            return math.exp(eval(neg_part, g, env))
        return math.exp(eval(mid_part[:-1], g, env))

    def test_vca_gain_expr_linear_soft_clamp_and_bounds(self):
        expr = spice._vca_gain_expr(1.0, 'ECP', 'ECN', c=30.0, lin=20.0, step_lim=120.0)
        self.assertIn('V(ECP,ECN)', expr)
        self.assertIn('tanh', expr)
        self.assertIn('exp(', expr)
        # Exact inside [-lin, lin]
        for x in (-20.0, -5.0, 0.0, 5.0, 20.0):
            self.assertAlmostEqual(math.log(self._eval_expr(expr, x)), x, places=11)
        # Smooth continuation just past +/-lin and bounded strictly inside (-c, c)
        y_hi = math.log(self._eval_expr(expr, 1000.0))
        y_lo = math.log(self._eval_expr(expr, -1000.0))
        self.assertLess(y_hi, 30.0)
        self.assertGreater(y_hi, 29.9)
        self.assertGreater(y_lo, -30.0)
        self.assertLess(y_lo, -29.9)
        eps = 1e-4
        slope_l = (math.log(self._eval_expr(expr, 20.0)) - math.log(self._eval_expr(expr, 20.0 - eps))) / eps
        slope_r = (math.log(self._eval_expr(expr, 20.0 + eps)) - math.log(self._eval_expr(expr, 20.0))) / eps
        self.assertAlmostEqual(slope_l, slope_r, places=3)


class TestControlPath(unittest.TestCase):
    def test_control_path_accepts_valid_and_spaces(self):
        with mock.patch.object(spice, 'is_windows', return_value=False):
            self.assertEqual(spice.control_path('/tmp/my dir/model.lib'), '/tmp/my dir/model.lib')
            self.assertEqual(spice.control_path(pathlib.Path('/tmp/café/m.lib')), '/tmp/café/m.lib')

    def test_control_path_rejects_bad_types_empty_tilde_ctrl_and_metachars(self):
        for bad in (None, 123, '', '~', '~/lib.cir', '  ~/x', 'a\nb', 'a\tb', 'a\x00b', 'a\x7fb'):
            with self.subTest(bad=bad), self.assertRaises(SystemExit):
                spice.control_path(bad)
        for ch in ("'", '"', '$', '`', '\\', '{', '}'):
            with self.subTest(ch=ch), self.assertRaisesRegex(SystemExit, 'forbidden character'):
                spice.control_path(f'/tmp/a{ch}b.lib')

    def test_control_path_non_ascii_windows_rejected(self):
        with mock.patch.object(spice, 'is_windows', return_value=True):
            self.assertEqual(spice.control_path('C:/Users/ascii/m.lib'), 'C:/Users/ascii/m.lib')
            with self.assertRaisesRegex(SystemExit, 'non-ASCII path'):
                spice.control_path('C:/Users/café/m.lib')


class TestParseOverrides(unittest.TestCase):
    def test_parse_overrides_valid_forms(self):
        self.assertEqual(spice.parse_overrides(None), {})
        self.assertEqual(spice.parse_overrides('R1=2k, C1=10n'), {'R1': '2k', 'C1': '10n'})
        self.assertEqual(spice.parse_overrides(['R1=2k', 'P1=10k@3k']), {'R1': '2k', 'P1': '10k@3k'})
        self.assertEqual(spice.parse_overrides({'R1': '4.7k'}), {'R1': '4.7k'})

    def test_parse_overrides_rejects_invalid_inputs(self):
        cases = [
            '',
            '   ',
            'R1=1k,,C1=1n',
            'R1',
            '=1k',
            'R1=',
            'R1=1k,r1=2k',
            'P1=10k@3k@1k',
            'R1=0',
            'R1=-1k',
            'P1=10k@0',
            'R1=nan',
            'R1=inf',
            'R1=abc',
        ]
        for bad in cases:
            with self.subTest(bad=bad), self.assertRaises(SystemExit):
                spice.parse_overrides(bad)


class TestReviewJobTightAndHarm(unittest.TestCase):
    def test_review_job_clean_and_ignored_prefixes(self):
        self.assertEqual(spice.review_job(''), [])
        self.assertEqual(spice.review_job(None), [])
        log = (
            'Circuit: * singular matrix test deck\n'
            'Note: failed to converge? no\n'
            '* timestep too small in comment\n'
            'No. of Data Rows : 100\n'
        )
        self.assertEqual(spice.review_job(log), [])

    def test_review_job_fails_on_fatal_solver_lines(self):
        fatals = [
            'Error: timestep too small',
            'run simulation(s) aborted',
            'run simulations aborted',
            'Error: failed to converge',
            'no convergence in operating point',
            'Warning: singular matrix: check node n1',
            'simulation aborted',
            'analysis aborted',
            'internal error in bsim',
            'doAnalyses: TRAN:  failed',
        ]
        for line in fatals:
            with self.subTest(line=line), self.assertRaisesRegex(SystemExit, 'review_job'):
                spice.review_job(line)
        with self.assertRaises(SystemExit) as cm:
            spice.review_job('\n'.join(fatals + ['extra singular matrix']))
        # Capped at 10 entries separated by ' | '
        self.assertEqual(len(str(cm.exception.code).split(' | ')), 10)

    def test_tight_replaces_first_occurrence_only(self):
        src = '.options reltol=1e-4 vntol=1e-7\n* keep reltol=1e-4 vntol=1e-7\n'
        out = spice.tight(src)
        self.assertEqual(out, '.options reltol=1e-7 vntol=1e-9\n* keep reltol=1e-4 vntol=1e-7\n')

    def test_harm_res_dbc_and_harm_ok(self):
        # Floor at 1e-15 -> -300 dBc
        self.assertAlmostEqual(spice._harm_res_dbc(-40.0, -40.0), -300.0, places=9)
        expected = 20.0 * math.log10(abs(10 ** (-60.0 / 20.0) - 10 ** (-66.0 / 20.0)))
        self.assertAlmostEqual(spice._harm_res_dbc(-60.0, -66.0), expected, places=9)
        # Required mutant kill for spice.py:787
        self.assertTrue(spice._harm_ok(-80.0, -90.0))
        self.assertTrue(spice._harm_ok(-20.0, -21.0))
        self.assertFalse(spice._harm_ok(-20.0, -21.5))
        self.assertFalse(spice._harm_ok(-55.0, -57.0))
        self.assertTrue(spice._harm_ok(-71.0, -90.0))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
