#!/usr/bin/env python3
"""tools/gmk/dk/sensitivity.py: which nonlinear part the output needs, and the NV bucket of the runtime without the others (stdlib unittest)."""
import contextlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT, 'tools'))
from gmk.dk import dk_setup
from gmk.dk import sensitivity as sen

SCRIPT = os.path.join(KIT, 'tools', 'gmk', 'dk', 'sensitivity.py')
SUITE = os.path.join(os.path.dirname(KIT), 'fixtures', 'bridge_suite')
LIB = '* gmk: UNVERIFIED src=test\n.MODEL DX D (IS=2.52e-9 N=1.752 RS=0.568)\n* gmk: UNVERIFIED src=test\n.MODEL QX NPN (IS=1e-14 BF=200 VAF=80)\n'
# D1, D2 clip the signal; D3 sees a thousandth of it and leads to the output through 1M
CLIP = ('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nD1 D DX A=OUT K=0V\nD2 D DX A=0V K=OUT\nRL R 100k 1=OUT 2=0V\n'
        'R3 R 1k 1=IN 2=T\nR4 R 1 1=T 2=0V\nD3 D DX A=T K=X\nR5 R 1M 1=X 2=0V\n')
# a diode charges C1 through R2 until Q1 shunts the output: at 30 ms nothing has happened yet
SLOW = ('.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nRL R 100k 1=OUT 2=0V\nD1 D DX A=IN K=DR\nR2 R 47k 1=DR 2=CV\nC1 C {c} 1=CV 2=0V\nR3 R 100M 1=CV 2=0V\nR4 R 10k 1=CV 2=B\n'
        'R5 R 100k 1=B 2=0V\nQ1 NPN QX C=OUT2 B=B E=0V\nC2 C 10u 1=OUT 2=OUT2\nR6 R 47k 1=OUT2 2=VCC\n')
LINEAR = '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\n'


def _write(path, txt):
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(txt)
    return path


def sine(opt):
    return np.sin(np.arange(int(opt['--per']) * int(opt['--ppc'])) * 2 * np.pi / int(opt['--ppc']))


class Bucket(unittest.TestCase):
    def test_edges(self):
        want = {0: 'linear', 1: 'stride 8', 8: 'stride 8', 9: 'stride 16', 16: 'stride 16', 17: '17..20', 20: '17..20', 21: 'over 20', 32: 'over 20', 33: 'over 32'}
        for nv, word in want.items():
            self.assertIn(word, sen.bucket(nv)[1], nv)
        self.assertEqual([sen.bucket(n)[0] for n in (0, 1, 8, 9, 16, 17, 20, 21, 32, 33)], [0, 1, 1, 2, 2, 3, 3, 4, 4, 5])
        for bad in (-1, 2.5, None):
            with self.assertRaises(ValueError):
                sen.bucket(bad)

    def test_edges_are_those_of_the_runtime(self):
        rt = os.path.join(KIT, 'templates', 'dk_rt')
        src = {}
        for f in ('01_preamble_simd.h', '02_model_core.h'):
            with open(os.path.join(rt, f), encoding='utf-8') as fh:
                src[f] = fh.read()
        self.assertIn('(nv <= 8) ? 8 : 16', src['02_model_core.h'])
        self.assertIn('static_assert(N >= 17 && N <= 20', src['01_preamble_simd.h'])
        self.assertIn('static_assert(N >= 9 && N <= 16', src['01_preamble_simd.h'])
        self.assertRegex(src['02_model_core.h'], r'kMaxActive = 32;')
        self.assertEqual(sen.EDGES, (0, 8, 16, 20, 32))


class Residual(unittest.TestCase):
    def test_known_error(self):
        y = np.sin(np.arange(4096) * 2 * np.pi / 64)
        self.assertAlmostEqual(sen.residual_db(y, y * 1.01, 1024), -40.0, places=6)
        self.assertEqual(sen.residual_db(y, y, 1024), sen.FLOOR_DB)

    def test_the_worse_of_the_last_two_windows_counts(self):
        y = np.sin(np.arange(4096) * 2 * np.pi / 64)
        z = y.copy(); z[2048:3072] *= 1.1
        self.assertAlmostEqual(sen.residual_db(y, z, 1024), -20.0, places=6)

    def test_what_cannot_be_measured_is_an_error(self):
        y = np.sin(np.arange(4096) * 2 * np.pi / 64)
        nan = y.copy(); nan[-3] = np.nan; early = y.copy(); early[5] = np.nan      # early: outside the two windows
        for a, b in ((y, early), (early, y), (1 + 1e-12 * y, 1 + 2e-12 * y), (nan, y), (y, nan), (y, y[:-1]), (y[:100], y[:100]), (0 * y, y), (0 * y + 1.0, y), (y, np.full(4096, np.inf))):
            with self.assertRaises(ValueError), np.errstate(all='ignore'):
                sen.residual_db(a, b, 1024)


class Measure(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(); self.addCleanup(self._td.cleanup); self.td = self._td.name
        self.lib = _write(os.path.join(self.td, 'm.lib'), LIB); self.net = _write(os.path.join(self.td, 'clip.net'), CLIP)

    def opt(self, **kw):
        return {**sen.DEFAULTS, '--models': self.lib, '--in': 'IN', '--out': 'OUT', **kw}

    def test_clipping_diodes_matter_and_the_quiet_one_does_not(self):
        r = sen.measure(self.net, self.opt(**{'--levels': '-20,10', '--per': '30'}))
        self.assertEqual((r['nv'], r['bucket']), (3, sen.bucket(3)[1]))
        by = {p['ref']: p for p in r['parts']}
        self.assertEqual([p['ref'] for p in r['parts']][0], 'D3', 'least needed first')
        self.assertLess(by['D3']['worst_db'], -100)
        for d in ('D1', 'D2'):
            self.assertGreater(by[d]['worst_db'], -20)
            self.assertLess(by[d]['db'][0], by[d]['db'][1], 'a clipper matters more when it is driven harder')
        self.assertEqual((r['linearize'], r['nv_after']), (['D3'], 2))
        self.assertLessEqual(r['joint_db'], r['limit_db'])

    def test_numbers_are_those_of_dk_setup(self):
        r = sen.measure(self.net, self.opt(**{'--levels': '0', '--per': '30'}))
        got = {p['ref']: p['db'][0] for p in r['parts']}['D1']
        o = self.opt(); ppc = 256; n = 30 * ppc; u = math.sqrt(2) * 0.7745966692414834 * np.sin(2 * np.pi * np.arange(n) / ppc); ys = []
        for lin in ('', 'D1'):
            S = dk_setup(self.net, {**o, '--linearize': lin}); ys.append(S['model'].run(u))
        w = 10 * ppc; d = max(np.sqrt(np.mean((ys[1] - ys[0])[s] ** 2) / np.var(ys[0][s])) for s in (slice(n - w, n), slice(n - 2 * w, n - w)))
        self.assertAlmostEqual(got, 20 * math.log10(d), places=6)

    def test_a_pair_is_judged_together(self):
        """Each part alone is under the limit, both together are not: the sum of single results is no answer."""
        err = {'': 0.0, 'D1': 8e-4, 'D2': 8e-4, 'D3': 1.0}
        def fake(net, opt, lin, amps, watch=None):
            y = sine(opt); return [y * (1 + sum(err[q] for q in lin))] * len(amps), 3 - len(lin), {'D1': 1, 'D2': 1, 'D3': 1}
        with mock.patch.object(sen, 'render', side_effect=fake):
            r = sen.measure(self.net, self.opt())
        self.assertEqual(len(r['linearize']), 1); self.assertEqual(r['nv_after'], 2); self.assertLessEqual(r['joint_db'], -60)

    def test_a_smaller_set_after_a_failing_one_is_still_tried(self):
        def fake(net, opt, lin, amps, watch=None):      # D1 and D2 hate each other, D3 goes with either
            e = 0.5 if {'D1', 'D2'} <= set(lin) else {'D1': 1e-5, 'D2': 2e-5, 'D3': 3e-5}.get(''.join(lin), 1e-4 if lin else 0.0)
            y = sine(opt); return [y * (1 + e)] * len(amps), 3 - len(lin), {'D1': 1, 'D2': 1, 'D3': 1}
        with mock.patch.object(sen, 'render', side_effect=fake):
            self.assertEqual(sen.measure(self.net, self.opt())['linearize'], ['D1', 'D3'])

    def test_a_part_that_does_not_solve_is_kept(self):
        real = sen.render
        def fake(net, opt, lin, amps, watch=None):
            if 'D3' in lin: raise ValueError('lost')
            return real(net, opt, lin, amps, watch)
        with mock.patch.object(sen, 'render', side_effect=fake):
            r = sen.measure(self.net, self.opt(**{'--per': '30'}))
        self.assertEqual(r['linearize'], [])
        self.assertEqual({p['ref']: p['worst_db'] for p in r['parts']}['D3'], None); self.assertEqual(r['parts'][-1]['ref'], 'D3')
        self.assertIn('NOT SOLVED', '\n'.join(sen.report(r)))
        json.dumps(r, allow_nan=False)

    def test_full_circuit_that_cannot_be_measured_fails(self):
        for kw, txt in (({}, LINEAR), ({}, CLIP.replace('1=IN 2=OUT', '1=IN 2=Y') + 'R9 R 1k 1=Y 2=0V\n')):
            with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stderr(io.StringIO()):
                sen.measure(_write(os.path.join(self.td, 'x.net'), txt), self.opt(**kw, **{'--per': '30'}))
            self.assertIn('FAIL', str(ctx.exception.code))

    def test_solver_failures_are_not_a_result(self):
        S = dk_setup(self.net, self.opt()); S['model'].stats['fail'] = 3
        with mock.patch.object(sen, 'dk_setup', return_value=S), self.assertRaises(ValueError) as ctx:
            sen.render(self.net, self.opt(), [], [0.1])
        self.assertIn('3 sample', str(ctx.exception))

    def test_no_dc_point_or_an_unmodelled_part_is_not_a_result(self):
        for change, word in ((lambda S: setattr(S['model'], 'dc_ok', False), 'DC'), (lambda S: S['unsup'].append('X1'), 'X1')):
            S = dk_setup(self.net, self.opt())
            real = S['model'].run
            def run(u, S=S, change=change, real=real):
                y = real(u); change(S); return y
            if word == 'X1': change(S)
            with mock.patch.object(S['model'], 'run', side_effect=run), mock.patch.object(sen, 'dk_setup', return_value=S), self.assertRaises(ValueError) as ctx:
                sen.render(self.net, self.opt(), [], [0.1])
            self.assertIn(word, str(ctx.exception))

    def test_parts_already_linearised_are_part_of_the_result(self):
        r = sen.measure(self.net, self.opt(**{'--linearize': 'D3', '--levels': '-40', '--limit': '-20', '--per': '30'}))
        self.assertEqual((r['already'], r['nv'], sorted(r['linearize']), r['nv_after']), (['D3'], 3, ['D1', 'D2', 'D3'], 0)); self.assertNotIn('D3', [p['ref'] for p in r['parts']])
        r = sen.measure(self.net, self.opt(**{'--linearize': 'D[12]', '--levels': '0', '--per': '30'}))      # the clippers: what is measured is their loss, not the circuit without them
        self.assertEqual((r['already'], r['nv'], r['linearize']), (['D1', 'D2'], 3, [])); self.assertGreater(r['already_db'], -20); self.assertGreater(r['parts'][0]['worst_db'], -20)
        self.assertIn('D1,D2 alone', '\n'.join(sen.report(r)))

    def test_a_name_that_fits_no_part_is_refused(self):
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stderr(io.StringIO()) as err:
            sen.measure(self.net, self.opt(**{'--linearize': 'D3,NOPE'}))
        self.assertEqual(ctx.exception.code, 2); self.assertIn('NOPE', err.getvalue())

    def test_slow_circuit_is_run_until_it_works(self):
        net = _write(os.path.join(self.td, 'slow.net'), SLOW.replace('{c}', '1u')); smap = _write(os.path.join(self.td, 'map.tsv'), 'VCC\t-\tx\tUNVERIFIED\t9\n')
        r = sen.measure(net, self.opt(**{'--map': smap, '--levels': '10'}))
        self.assertEqual(r['linearize'], []); self.assertGreaterEqual(r['seconds'], 1.5)
        for p in r['parts']:
            self.assertGreater(p['worst_db'], -20, p)
        _write(net, SLOW.replace('{c}', '10u'))      # slower than 1.5 s: no answer, and how to get one
        with self.assertRaises(SystemExit) as ctx:
            sen.measure(net, self.opt(**{'--map': smap, '--levels': '10'}))
        self.assertIn('not settled', str(ctx.exception.code))

    def test_a_circuit_still_moving_gives_no_answer(self):
        def fake(net, opt, lin, amps, watch=None):
            y = sine(opt); return [y * np.linspace(1, 2, len(y))] * len(amps), 3 - len(lin), {'D1': 1, 'D2': 1, 'D3': 1}
        with mock.patch.object(sen, 'render', side_effect=fake), self.assertRaises(SystemExit) as ctx:
            sen.measure(self.net, self.opt())
        self.assertIn('--per', str(ctx.exception.code))

    def test_a_set_that_drifts_away_later_is_not_advised(self):
        def fake(net, opt, lin, amps, watch=None):
            y = sine(opt); late = int(opt['--per']) > 30
            return [y * (2 if lin and late else 1)] * len(amps), 3 - len(lin), {'D1': 1, 'D2': 1, 'D3': 1}
        with mock.patch.object(sen, 'render', side_effect=fake):
            r = sen.measure(self.net, self.opt())
        self.assertEqual(r['linearize'], []); self.assertGreater(r['parts'][0]['worst_db'], -20)

    def test_joint_figure_is_the_worst_level(self):
        for step, want in ((1e-4, 3), (3e-4, 1)):             # 3e-4: two parts fit at the lowest level only
            def fake(net, opt, lin, amps, watch=None):
                y = sine(opt); return [y * (1 + (len(lin) * step * (i + 1))) for i in range(len(amps))], 3 - len(lin), {'D1': 1, 'D2': 1, 'D3': 1}
            with mock.patch.object(sen, 'render', side_effect=fake):
                r = sen.measure(self.net, self.opt(**{'--per': '30'}))
            self.assertEqual(len(r['linearize']), want); self.assertAlmostEqual(r['joint_db'], 20 * math.log10(3 * want * step), places=3); self.assertEqual(r['nv_after'], 3 - want)

    def test_joint_figure_counts_the_long_run(self):
        def fake(net, opt, lin, amps, watch=None):
            y = sine(opt); return [y * (1 + len(lin) * (2e-4 if int(opt['--per']) > 30 else 1e-4))] * len(amps), 3 - len(lin), {'D1': 1, 'D2': 1, 'D3': 1}
        with mock.patch.object(sen, 'render', side_effect=fake):
            r = sen.measure(self.net, self.opt())
        self.assertEqual(len(r['linearize']), 3); self.assertAlmostEqual(r['joint_db'], 20 * math.log10(6e-4), places=3)

    def test_figures_of_a_circuit_that_changes_come_from_the_long_run(self):
        def fake(net, opt, lin, amps, watch=None):                        # after 100 periods the level doubles; every part is needed before and after
            y = sine(opt); k = 100 * int(opt['--ppc']); y[k:] *= 2; e = 0.5 if len(y) < k else 0.1
            return [y * (1 + e * len(lin))] * len(amps), 3 - len(lin), {'D1': 1, 'D2': 1, 'D3': 1}
        with mock.patch.object(sen, 'render', side_effect=fake):
            r = sen.measure(self.net, self.opt())
        self.assertEqual((r['linearize'], r['seconds']), ([], 1.5)); self.assertAlmostEqual(r['parts'][0]['worst_db'], -20.0, places=3)

    def test_a_part_still_waking_up_behind_a_steady_output(self):
        """C1 charges for ten seconds, Q1 is off until then: the output shows nothing, the base does."""
        net = _write(os.path.join(self.td, 'late.net'), SLOW.replace('{c}', '10u').replace('R2 R 47k', 'R2 R 1M').replace('R4 R 10k', 'R4 R 1M').replace('R5 R 100k', 'R5 R 100M'))
        smap = _write(os.path.join(self.td, 'map.tsv'), 'VCC\t-\tx\tUNVERIFIED\t9\n')
        with self.assertRaises(SystemExit) as ctx:
            sen.measure(net, self.opt(**{'--map': smap, '--levels': '10'}))
        self.assertIn('Q1', str(ctx.exception.code)); self.assertIn('--per', str(ctx.exception.code))

    def test_the_time_seen_is_told(self):
        r = sen.measure(self.net, self.opt(**{'--per': '30', '--levels': '0'})); self.assertEqual(r['checked_seconds'], 0.03)
        self.assertRegex('\n'.join(sen.report(r)), r'later than 0\.03 s .*not seen')

    def test_ground_leg_is_the_same_input(self):
        a, b = (sen.measure(self.net, self.opt(**{'--levels': '0', '--in': i, '--per': '30'})) for i in ('IN', 'IN,0V'))
        self.assertEqual(a['parts'], b['parts'])

    def test_core_is_never_offered(self):
        with open(os.path.join(SUITE, 'sync_map.tsv'), encoding='utf-8') as fh:
            smap = _write(os.path.join(self.td, 'map.tsv'), fh.read().rstrip('\n') + '\nT1_SAT\t-\ttest\tPLACEHOLDER\t0.05\n')
        r = sen.measure(os.path.join(SUITE, 'xfmr_amp.net'), {**sen.DEFAULTS, '--models': os.path.join(SUITE, 'models.lib'), '--map': smap, '--in': 'IN', '--out': 'SEC', '--levels': '-10', '--per': '30', '--limit': '-40'})
        self.assertEqual((r['core'], r['core_ports']), (['T1'], 1)); self.assertFalse(set(r['core']) & {p['ref'] for p in r['parts']})
        self.assertEqual(r['nv'], sum(p['ports'] for p in r['parts']) + r['core_ports'])


class Cli(unittest.TestCase):
    def run_cli(self, *a):
        r = subprocess.run([sys.executable, '-I', SCRIPT, *a], capture_output=True, text=True, encoding='utf-8', timeout=300)
        return r.returncode, r.stdout, r.stderr

    def test_isolated_run_text_and_json(self):
        with tempfile.TemporaryDirectory() as td:
            lib = _write(os.path.join(td, 'm.lib'), LIB); net = _write(os.path.join(td, 'clip.net'), CLIP); a = (net, '--models', lib, '--in', 'IN', '--out', 'OUT', '--levels', '0', '--per', '30')
            rc, out, err = self.run_cli(*a)
            self.assertEqual(rc, 0, err); self.assertRegex(out, r'(?m)^D3 '); self.assertIn('--linearize D3', out); self.assertIn('os-pick', out)
            self.assertNotRegex(out, r'(?m)^=> PASS')
            rc, out, err = self.run_cli(*a, '--json')
            o = json.loads(out); self.assertEqual((rc, o['linearize'], o['nv'], o['command']), (0, ['D3'], 3, 'dk-sensitivity')); self.assertEqual(o['status'], 'MEASURED')

    def test_gmk_dk_sensitivity_is_the_same_tool(self):
        with tempfile.TemporaryDirectory() as td:
            lib = _write(os.path.join(td, 'm.lib'), LIB); net = _write(os.path.join(td, 'clip.net'), CLIP); a = [net, '--models', lib, '--in', 'IN', '--out', 'OUT', '--levels', '0', '--per', '30', '--json']
            gmk = [sys.executable, '-I', os.path.join(KIT, 'tools', 'gmk.py'), 'dk', 'sensitivity']
            r = subprocess.run([*gmk, *a], capture_output=True, text=True, encoding='utf-8', timeout=300)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(json.loads(r.stdout), json.loads(self.run_cli(*a)[1]))
            r = subprocess.run([*gmk, *a, '--limit', 'nan'], capture_output=True, text=True, encoding='utf-8', timeout=300)
            self.assertEqual((r.returncode, r.stdout), (2, '')); self.assertIn('--limit', r.stderr)

    def test_bad_input_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            lib = _write(os.path.join(td, 'm.lib'), LIB); net = _write(os.path.join(td, 'clip.net'), CLIP); a = [net, '--models', lib, '--in', 'IN', '--out', 'OUT']
            for bad in (['--limit', 'nan'], ['--limit', '3'], ['--levels', ''], ['--levels', 'nan'], ['--f', '0'], ['--f', 'inf'], ['--ana', '0'], ['--per', '5'], ['--bogus', '1'], ['--rs', '-5'], ['--rs', 'abc'], ['--core', 'maybe'], ['--in', '0V'], ['--set', 'P1'], ['--levels']):
                rc, out, err = self.run_cli(*a, *bad)
                self.assertNotEqual(rc, 0, bad); self.assertNotIn('Traceback', err, bad); self.assertNotIn('=>', out, bad); self.assertEqual(rc, 2, f'{bad}: {err}')
            for miss in ([], a[:-2], a[1:], [os.path.join(td, 'none.net'), *a[1:]]):
                rc, out, err = self.run_cli(*miss)
                self.assertNotEqual(rc, 0, miss); self.assertNotIn('Traceback', err, miss)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
