#!/usr/bin/env python3
"""fit_curve.py closed loop. Usage: test_fit_closed_loop.py [gmk.py].

1. Known card -> ngspice -> 1.5 % noise, 5 seeds -> fit_curve.py -> ngspice -> worst error of the curve
   against the noise-free truth <= 3 %. Judged by the curve, never by one parameter (IS, BV and IBV of a
   zener trade against each other). The 2.4 V zener is soft: it needs NBV.
2. Hypothesis property-based closed-loop tests (stdlib unittest, no external test runner): randomized
   diode and JFET parameters + noise -> ngspice -> fit_curve.fit_device -> ngspice -> physical
   invariants (positivity, monotonicity, finiteness) and curve error <= 3 %.
   Falls back to an explicit NOT RUN banner if hypothesis is not installed.
"""
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ARG1 = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else ''
TOOLS_DIR = os.path.dirname(os.path.abspath(_ARG1)) if _ARG1 else os.path.join(KIT, 'tools')
FIT = os.path.join(TOOLS_DIR, 'fit_curve.py')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import numpy as np  # noqa: E402
from gmk.core import ngspice_bin  # noqa: E402


def _load_fit_curve(path):
    spec = importlib.util.spec_from_file_location('gmk_fit_curve_under_test', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_body(body):
    m = re.match(r'^(\w+) \((.*)\)$', body.strip())
    return (m[1], m[2]) if m else (None, '')


_v = np.linspace
_grid = lambda a, b: [(x, y) for y in b for x in a]
TRUTH = [
    ('diode', 'D', 'N', 'IS=2.5e-9 N=1.75 RS=0.6', [(x,) for x in _v(.35, .9, 24)]),
    ('zener', 'D', 'N', 'IS=1e-11 N=1.4 RS=2 BV=5.1 IBV=5e-3', [(x,) for x in _v(-5.3, -5.0, 24)]),
    ('zener', 'D', 'N', 'IS=1e-14 N=1 RS=10 BV=2.2 IBV=20m NBV=8.6', [(x,) for x in (*_v(-2.4, -.8, 20), *_v(.55, .8, 8))]),
    ('bjt', 'NPN', 'N', 'IS=2e-14 BF=180 IKF=.08 NF=1 RB=20 RE=.3 ISE=5e-14 NE=1.6 VAF=70', _grid(_v(.5, .75, 10), (1, 5, 20))),
    ('bjt', 'PNP', 'P', 'IS=2e-14 BF=180 IKF=.08 NF=1 RB=20 RE=.3 ISE=5e-14 NE=1.6 VAF=70', _grid(_v(-.75, -.5, 10), (-1, -5, -20))),
    ('jfet', 'NJF', 'N', 'VTO=-2.3 BETA=1.1e-3 LAMBDA=.012', _grid(_v(-1.8, 0, 8), (5, 10, 20))),
]

_NG = ngspice_bin()
fit_curve = _load_fit_curve(FIT) if _NG else None

try:
    from hypothesis import example, given, settings, strategies as st
    HAVE_HYPOTHESIS = True
except ImportError:
    HAVE_HYPOTHESIS = False
    print('property tests: NOT RUN (hypothesis not installed: python3 -m pip install hypothesis)', flush=True)


def sim(kind, typ, card, X):
    dev, src = {'bjt': ('Q1 c b 0 M', 'i(vc) i(vb)'), 'jfet': ('J1 c b 0 M', 'i(vc)')}.get(kind, ('D1 c 0 M', 'i(vc)'))
    s = [
        '* truth',
        f'.model M {typ} ({card})',
        dev,
        'VC c 0 0',
        *(['VB b 0 0'] if kind in ('bjt', 'jfet') else []),
        '.options tnom=27 temp=27 reltol=1e-6 abstol=1e-15',
        '.control',
        'set numdgt=9',
    ]
    for x in X:
        s += [f'alter VC={x[-1]:.9g}', *([f'alter VB={x[0]:.9g}'] if len(x) > 1 else []), 'op', f'print {src}']
    with tempfile.TemporaryDirectory(prefix='gmk_fitcl_') as td:
        f = os.path.join(td, 't.cir')
        with open(f, 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(s + ['.endc', '.end', '']))
        o = subprocess.run([_NG, '-b', f], capture_output=True, text=True, timeout=60).stdout
    return -np.array([float(z) for z in re.findall(r'^i\(v[cb]\) = (\S+)', o, re.M)]).reshape(len(X), -1)


def _fit_one_truth(args):
    kind, typ, pol, card, X, Y, seed = args
    noisy = Y * (1.0 + 0.015 * np.random.default_rng(seed).standard_normal(Y.shape))
    data = np.c_[np.array(X), noisy]
    if kind == 'diode' and seed == 0:
        # Keep one full CLI roundtrip check for stdout .MODEL formatting.
        with tempfile.TemporaryDirectory(prefix='gmk_fitcl_cli_') as td:
            f = os.path.join(td, 'd.csv')
            np.savetxt(f, data, delimiter=',', fmt='%.9g')
            r = subprocess.run([sys.executable, '-I', FIT, kind, f, '--name', 'M', '--src', 'synthetic', '--pol', pol], capture_output=True, text=True, timeout=120)
        m = re.search(r'^\.MODEL M (\w+) \((.*)\)', r.stdout, re.M)
        if not m or m[1] != typ:
            return float('inf'), r.stdout + r.stderr
        got_typ, got_card = m[1], m[2]
    else:
        body, _, _ = fit_curve.fit_device(kind, data, pol=pol)
        got_typ, got_card = _parse_body(body)
        if got_typ != typ:
            return float('inf'), body
    e = 100.0 * float(np.max(np.abs(sim(kind, typ, got_card, X) / Y - 1.0)))
    return e, got_card


def _run_truth_suite():
    jobs = []
    truth_y = []
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
        truth_y = list(ex.map(lambda row: sim(row[0], row[1], row[3], row[4]), TRUTH))
        for (kind, typ, pol, card, X), Y in zip(TRUTH, truth_y):
            for seed in range(5):
                jobs.append((kind, typ, pol, card, X, Y, seed))
        results = list(ex.map(_fit_one_truth, jobs))

    fails = 0
    idx = 0
    for kind, typ, pol, card, X in TRUTH:
        slice_res = results[idx:idx + 5]
        idx += 5
        worst, last = max(slice_res, key=lambda pair: pair[0])
        ok = worst <= 3.0
        fails += int(not ok)
        print(
            f'{"PASS" if ok else "FAIL"} {kind} {typ} ({card}): worst curve error {worst:.2f} % <= 3 % over 5 seeds'
            + ('' if ok else f'\n     {last}'),
            flush=True,
        )
    return fails


class TestFitClosedLoopProperties(unittest.TestCase):
    if _NG and HAVE_HYPOTHESIS:
        @settings(max_examples=8, deadline=None)
        @example(is_log=-8.6, n=1.75, rs=0.6, noise_rel=0.0, seed=0)
        @given(
            is_log=st.floats(min_value=-12.0, max_value=-7.0),
            n=st.floats(min_value=1.0, max_value=2.2),
            rs=st.floats(min_value=0.05, max_value=5.0),
            noise_rel=st.floats(min_value=0.0, max_value=0.015),
            seed=st.integers(min_value=0, max_value=10_000),
        )
        def test_diode_closed_loop_property(self, is_log, n, rs, noise_rel, seed):
            is_val = 10.0 ** is_log
            vt = 0.025852  # 27 C thermal voltage (V)
            v_lo = n * vt * np.log(1e-5 / is_val) + 1e-5 * rs
            v_hi = n * vt * np.log(0.05 / is_val) + 0.05 * rs
            X = [(float(x),) for x in np.linspace(v_lo, v_hi, 16)]
            card = f'IS={is_val:.8g} N={n:.6g} RS={rs:.6g}'
            Y = sim('diode', 'D', card, X)
            self.assertEqual(Y.shape, (len(X), 1))
            self.assertTrue(np.all(np.isfinite(Y)))
            self.assertTrue(np.all(Y > 0.0))
            self.assertTrue(np.all(np.diff(Y[:, 0]) > 0.0))

            noisy = Y * (1.0 + noise_rel * np.random.default_rng(seed).standard_normal(Y.shape))
            data = np.c_[np.array(X), np.maximum(noisy, 1e-18)]
            body, _, _ = fit_curve.fit_device('diode', data, pol='N')
            got_typ, got_card = _parse_body(body)
            self.assertEqual(got_typ, 'D', body)

            Y_fit = sim('diode', 'D', got_card, X)
            self.assertEqual(Y_fit.shape, Y.shape)
            self.assertTrue(np.all(np.isfinite(Y_fit)))
            self.assertTrue(np.all(Y_fit > 0.0))
            self.assertTrue(np.all(np.diff(Y_fit[:, 0]) >= 0.0))
            err_pct = 100.0 * float(np.max(np.abs(Y_fit / Y - 1.0)))
            limit_pct = 0.5 if noise_rel == 0.0 else 3.0
            self.assertLessEqual(err_pct, limit_pct, f'diode {card} -> {got_card} err={err_pct:.2f}%')

        @settings(max_examples=8, deadline=None)
        @example(vto=-2.3, beta_log=-2.96, lam=0.012, noise_rel=0.0, seed=0)
        @given(
            vto=st.floats(min_value=-4.5, max_value=-1.0),
            beta_log=st.floats(min_value=-4.0, max_value=-2.5),
            lam=st.floats(min_value=0.002, max_value=0.04),
            noise_rel=st.floats(min_value=0.0, max_value=0.015),
            seed=st.integers(min_value=0, max_value=10_000),
        )
        def test_jfet_closed_loop_property(self, vto, beta_log, lam, noise_rel, seed):
            beta = 10.0 ** beta_log
            vgs_vals = np.linspace(0.75 * vto, 0.0, 6)
            vds_vals = (5.0, 10.0, 20.0)
            X = _grid(vgs_vals, vds_vals)
            card = f'VTO={vto:.6g} BETA={beta:.8g} LAMBDA={lam:.6g}'
            Y = sim('jfet', 'NJF', card, X)
            self.assertEqual(Y.shape, (len(X), 1))
            self.assertTrue(np.all(np.isfinite(Y)))
            self.assertTrue(np.all(Y > 0.0))
            y_grid = Y[:, 0].reshape(len(vds_vals), len(vgs_vals))
            self.assertTrue(np.all(np.diff(y_grid, axis=1) > 0.0))
            self.assertTrue(np.all(np.diff(y_grid, axis=0) >= 0.0))

            noisy = Y * (1.0 + noise_rel * np.random.default_rng(seed).standard_normal(Y.shape))
            data = np.c_[np.array(X), np.maximum(noisy, 1e-18)]
            body, _, _ = fit_curve.fit_device('jfet', data, pol='N')
            got_typ, got_card = _parse_body(body)
            self.assertEqual(got_typ, 'NJF', body)

            Y_fit = sim('jfet', 'NJF', got_card, X)
            self.assertEqual(Y_fit.shape, Y.shape)
            self.assertTrue(np.all(np.isfinite(Y_fit)))
            self.assertTrue(np.all(Y_fit > 0.0))
            yf_grid = Y_fit[:, 0].reshape(len(vds_vals), len(vgs_vals))
            self.assertTrue(np.all(np.diff(yf_grid, axis=1) >= 0.0))
            err_pct = 100.0 * float(np.max(np.abs(Y_fit / Y - 1.0)))
            limit_pct = 0.5 if noise_rel == 0.0 else 3.0
            self.assertLessEqual(err_pct, limit_pct, f'jfet {card} -> {got_card} err={err_pct:.2f}%')


def main():
    if not _NG:
        print('NOT RUN: ngspice not installed')
        return 0
    fails = _run_truth_suite()
    if HAVE_HYPOTHESIS:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestFitClosedLoopProperties)
        res = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
        fails += int(not res.wasSuccessful())
    print('FAIL' if fails else 'PASS', flush=True)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
