#!/usr/bin/env python3
"""Hypothesis property-based closed-loop tests for fit_curve (Koren triode) and gmk.spice ngbehavior."""
import os
import subprocess
import sys
import unittest

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import fit_curve  # noqa: E402
from gmk import spice  # noqa: E402

try:
    from hypothesis import assume, given, settings, strategies as st
    HAVE_HYPOTHESIS = True
except ImportError:
    HAVE_HYPOTHESIS = False
    print('property tests: NOT RUN (hypothesis not installed: python3 -m pip install hypothesis)', flush=True)


class TestClosedLoopProperties(unittest.TestCase):
    if HAVE_HYPOTHESIS:
        @settings(max_examples=40, deadline=None)
        @given(
            mu=st.floats(min_value=10.0, max_value=120.0),
            ex=st.floats(min_value=1.1, max_value=2.0),
            kg1=st.floats(min_value=200.0, max_value=5000.0),
            kp=st.floats(min_value=100.0, max_value=1500.0),
            kvb=st.floats(min_value=50.0, max_value=5000.0),
            vg=st.floats(min_value=-3.0, max_value=0.0),
            va=st.floats(min_value=50.0, max_value=400.0),
        )
        def test_koren_ia_monotonic_and_positive(self, mu, ex, kg1, kp, kvb, vg, va):
            p = (mu, ex, kg1, kp, kvb)
            ia0 = float(fit_curve.koren_ia(p, np.array([vg]), np.array([va]))[0])
            ia_va = float(fit_curve.koren_ia(p, np.array([vg]), np.array([va + 5.0]))[0])
            ia_vg = float(fit_curve.koren_ia(p, np.array([vg + 0.1]), np.array([va]))[0])
            self.assertGreaterEqual(ia0, 0.0)
            self.assertTrue(np.isfinite(ia0))
            self.assertGreaterEqual(ia_va + 1e-15, ia0)
            self.assertGreaterEqual(ia_vg + 1e-15, ia0)

        @settings(max_examples=25, deadline=None)
        @given(
            modes=st.lists(
                st.sampled_from(['ps', 'ltpsa', 'hs', 'ki', 'mc', 'all']),
                min_size=1,
                max_size=3,
                unique=True,
            )
        )
        def test_ngbehavior_roundtrip_guard(self, modes):
            log = f'Note: Compatibility modes selected: {" ".join(modes)}\n'
            parsed = spice.parse_ngbehavior(log)
            self.assertEqual(parsed, frozenset(modes))
            # Disallowed by default
            with self.assertRaises(SystemExit):
                spice.guard_ngbehavior(log)
            # Allowed when explicitly allowlisted
            self.assertEqual(spice.guard_ngbehavior(log, allowed=frozenset(modes)), frozenset(modes))
            # Deck guard roundtrip
            deck = f'* property test\n.control\nset ngbehavior={" ".join(modes)}\n.endc\n.end\n'
            with self.assertRaises(SystemExit):
                spice.check_deck_ngbehavior(deck)
            self.assertEqual(spice.check_deck_ngbehavior(deck, allowed=frozenset(modes)), frozenset(modes))

        @settings(max_examples=12, deadline=None)
        @given(
            slope=st.floats(min_value=0.5, max_value=5.0),
            intercept=st.floats(min_value=-3.0, max_value=3.0),
        )
        def test_profile_chi2_ci_brackets_true_optimum(self, slope, intercept):
            x = np.linspace(0.0, 6.0, 15)
            y = slope * x + intercept

            def res(p):
                return p[0] * x + p[1] - y

            ci = fit_curve.profile_chi2_ci(
                res,
                np.array([slope, intercept]),
                bounds=([-10.0, -10.0], [10.0, 10.0]),
                names=('m', 'b'),
                sigma=0.2,
            )
            self.assertTrue(ci['m']['identifiable'])
            self.assertTrue(ci['b']['identifiable'])
            self.assertLessEqual(ci['m']['lo'], slope)
            self.assertGreaterEqual(ci['m']['hi'], slope)
            self.assertLessEqual(ci['b']['lo'], intercept)
            self.assertGreaterEqual(ci['b']['hi'], intercept)

        @settings(max_examples=60, deadline=None)
        @given(
            vals=st.lists(
                st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
                min_size=1,
                max_size=200,
            )
        )
        def test_welford_stats_matches_numpy(self, vals):
            arr = np.asarray(vals, dtype=np.float64)
            n, mean, var = fit_curve.welford_stats(vals)
            np_mean = float(np.mean(arr))
            np_var = float(np.var(arr, ddof=0))
            self.assertEqual(n, len(vals))
            self.assertTrue(np.isfinite(mean) and np.isfinite(var))
            self.assertGreaterEqual(var, 0.0)
            self.assertAlmostEqual(mean, np_mean, delta=max(1e-10, 1e-10 * max(1.0, abs(np_mean))))
            self.assertAlmostEqual(var, np_var, delta=max(1e-9, 1e-9 * max(1.0, np_var)))

        @settings(max_examples=40, deadline=None)
        @given(
            offset=st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
            perturb=st.lists(
                st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
                min_size=2,
                max_size=100,
            ),
        )
        def test_welford_stats_offset_invariance_and_edge_cases(self, offset, perturb):
            shifted = [offset + p for p in perturb]
            n, mean, var = fit_curve.welford_stats(shifted)
            arr_s = np.asarray(shifted, dtype=np.float64)
            arr_p = np.asarray(perturb, dtype=np.float64)
            self.assertEqual(n, len(shifted))
            self.assertGreaterEqual(var, 0.0)
            self.assertTrue(np.isfinite(mean) and np.isfinite(var))
            self.assertAlmostEqual(mean, float(np.mean(arr_s)), delta=max(1e-9, 1e-10 * max(1.0, abs(offset))))
            self.assertAlmostEqual(var, float(np.var(arr_s, ddof=0)), delta=1e-7)
            self.assertAlmostEqual(var, float(np.var(arr_p, ddof=0)), delta=1e-6)
            self.assertEqual(fit_curve.welford_stats([]), (0, 0.0, 0.0))
            n1, m1, v1 = fit_curve.welford_stats([offset])
            self.assertEqual((n1, m1, v1), (1, float(offset), 0.0))

        @settings(max_examples=40, deadline=None)
        @given(
            r_dark=st.floats(min_value=1e5, max_value=1e7, allow_nan=False, allow_infinity=False),
            r_on=st.floats(min_value=50.0, max_value=5e4, allow_nan=False, allow_infinity=False),
            r_min=st.floats(min_value=1.0, max_value=500.0, allow_nan=False, allow_infinity=False),
            gamma=st.floats(min_value=0.3, max_value=2.5, allow_nan=False, allow_infinity=False),
            i_led=st.floats(min_value=0.0, max_value=0.05, allow_nan=False, allow_infinity=False),
        )
        def test_opto_r_bounds_and_monotonicity(self, r_dark, r_on, r_min, gamma, i_led):
            r0 = float(fit_curve.opto_r(0.0, r_dark, r_on, r_min, gamma))
            r_neg = float(fit_curve.opto_r(-1e-3, r_dark, r_on, r_min, gamma))
            r1 = float(fit_curve.opto_r(i_led, r_dark, r_on, r_min, gamma))
            r2 = float(fit_curve.opto_r(i_led + 1e-4, r_dark, r_on, r_min, gamma))
            r_floor = 1.0 / (1.0 / r_dark + 1.0 / r_min)
            self.assertAlmostEqual(r0, r_dark, places=6)
            self.assertEqual(r_neg, r0)
            self.assertTrue(np.isfinite(r1) and r1 > 0.0)
            self.assertLessEqual(r1, r_dark + 1e-9)
            self.assertGreaterEqual(r1 + 1e-9, r_floor)
            self.assertLessEqual(r2, r1 + 1e-9)

        @settings(max_examples=30, deadline=None)
        @given(
            mu=st.floats(min_value=15.0, max_value=120.0),
            ex=st.floats(min_value=1.15, max_value=2.0),
            kg1=st.floats(min_value=200.0, max_value=5000.0),
            kp=st.floats(min_value=100.0, max_value=1500.0),
            kvb=st.floats(min_value=50.0, max_value=5000.0),
            vg=st.floats(min_value=-2.5, max_value=-0.1),
            va=st.floats(min_value=80.0, max_value=350.0),
        )
        def test_koren_small_signal_matches_finite_diff(self, mu, ex, kg1, kp, kvb, vg, va):
            p = (mu, ex, kg1, kp, kvb)
            ia = float(fit_curve.koren_ia(p, np.array([vg]), np.array([va]))[0])
            assume(ia > 1e-8)
            gm, mu_eff = fit_curve._koren_small_signal(p, np.array([va]), np.array([ia]))
            gm, mu_eff = float(gm[0]), float(mu_eff[0])
            h_g = 1e-5
            h_a = 1e-3
            dia_dvg = float(
                (fit_curve.koren_ia(p, np.array([vg + h_g]), np.array([va]))[0]
                 - fit_curve.koren_ia(p, np.array([vg - h_g]), np.array([va]))[0]) / (2.0 * h_g)
            )
            dia_dva = float(
                (fit_curve.koren_ia(p, np.array([vg]), np.array([va + h_a]))[0]
                 - fit_curve.koren_ia(p, np.array([vg]), np.array([va - h_a]))[0]) / (2.0 * h_a)
            )
            self.assertTrue(np.isfinite(gm) and np.isfinite(mu_eff))
            self.assertGreater(gm, 0.0)
            self.assertGreater(mu_eff, 0.0)
            self.assertGreater(dia_dva, 0.0)
            self.assertAlmostEqual(gm, dia_dvg, delta=max(1e-8, 1e-4 * abs(dia_dvg)))
            self.assertAlmostEqual(mu_eff, dia_dvg / dia_dva, delta=max(1e-5, 1e-4 * abs(dia_dvg / dia_dva)))

        def test_missing_hypothesis_is_reported_as_not_run(self):
            code = "import runpy, sys; sys.modules['hypothesis'] = None; f = sys.argv[1]; sys.argv = [f]; runpy.run_path(f, run_name='__main__')"
            r = subprocess.run([sys.executable, '-I', '-c', code, os.path.abspath(__file__)], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-500:])
            self.assertRegex(r.stdout, r'(?m)^property tests: NOT RUN \(hypothesis not installed')
    else:
        def test_deterministic_fallback_when_hypothesis_unavailable(self):
            p = (100.0, 1.4, 1060.0, 600.0, 300.0)
            ia0 = float(fit_curve.koren_ia(p, np.array([-1.0]), np.array([200.0]))[0])
            self.assertGreater(ia0, 0.0)
            self.assertEqual(fit_curve.welford_stats([]), (0, 0.0, 0.0))
            n, mean, var = fit_curve.welford_stats([1.0, 2.0, 3.0, 4.0])
            self.assertEqual(n, 4)
            self.assertAlmostEqual(mean, 2.5)
            self.assertAlmostEqual(var, 1.25)
            self.assertEqual(spice.parse_ngbehavior('Compatibility modes selected: ps\n'), frozenset({'ps'}))


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
