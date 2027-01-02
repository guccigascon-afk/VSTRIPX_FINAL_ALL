#!/usr/bin/env python3
"""TDD tests for fit_curve.profile_chi2_ci and fit_triode(check_profile=..., sigma=...)."""
import os
import sys
import unittest

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import fit_curve  # noqa: E402


class TestProfileChi2CI(unittest.TestCase):
    def test_delta_chi2_constant(self):
        self.assertAlmostEqual(fit_curve.DELTA_CHI2_95_1DOF, 3.841, places=3)

    def test_well_determined_linear_params_identifiable(self):
        x = np.linspace(0.0, 10.0, 25)
        y = 2.0 * x + 1.0
        sigma = 0.2

        def res(p):
            return p[0] * x + p[1] - y

        ci = fit_curve.profile_chi2_ci(
            res,
            np.array([2.0, 1.0]),
            bounds=([-10.0, -10.0], [10.0, 10.0]),
            names=('slope', 'intercept'),
            sigma=sigma,
        )
        self.assertTrue(ci['slope']['identifiable'], ci)
        self.assertTrue(ci['intercept']['identifiable'], ci)
        self.assertLess(ci['slope']['lo'], 2.0)
        self.assertGreater(ci['slope']['hi'], 2.0)
        self.assertLess(ci['intercept']['lo'], 1.0)
        self.assertGreater(ci['intercept']['hi'], 1.0)
        self.assertLess(ci['slope']['rel_width'], 0.2)

    def test_linear_width_is_the_exact_one_for_any_search_range(self):
        # Straight line with known sigma: the 95 % profile interval is exactly estimate +- 1.96 sd, however wide the bounds are.
        x = np.linspace(0.0, 10.0, 25)
        X = np.c_[x, np.ones(25)]
        noise = np.random.default_rng(7).standard_normal(25)
        for sigma in (0.2, 0.02):
            y = 2.0 * x + 1.0 + sigma * noise
            best = np.linalg.lstsq(X, y, rcond=None)[0]
            half = 1.96 * sigma * np.sqrt(np.diag(np.linalg.inv(X.T @ X)))
            for b in (10.0, 100.0, 1000.0, None):
                ci = fit_curve.profile_chi2_ci(
                    lambda p: X @ p - y,
                    best,
                    bounds=None if b is None else ([-b, -b], [b, b]),
                    names=('slope', 'intercept'),
                    sigma=sigma,
                )
                for i, k in enumerate(('slope', 'intercept')):
                    with self.subTest(sigma=sigma, bounds=b, param=k):
                        width = ci[k]['hi'] - ci[k]['lo']
                        self.assertLess(abs(width / (2.0 * half[i]) - 1.0), 0.01, f'width / exact width = {width / (2.0 * half[i]):.3f}')
                        self.assertLess(abs((ci[k]['hi'] - best[i]) / half[i] - 1.0), 0.01)

    def test_collinear_degenerate_params_flagged_unidentifiable_despite_high_r2(self):
        # y = (a + b) * x: R^2 = 1.0, yet neither `a` nor `b` is individually identifiable
        x = np.linspace(1.0, 10.0, 20)
        y = 5.0 * x

        def res(p):
            return (p[0] + p[1]) * x - y

        y_pred = 5.0 * x
        r2 = 1.0 - np.sum((y - y_pred) ** 2) / np.sum((y - np.mean(y)) ** 2)
        self.assertGreater(r2, 0.999)

        ci = fit_curve.profile_chi2_ci(
            res,
            np.array([2.5, 2.5]),
            bounds=([0.0, 0.0], [5.0, 5.0]),
            names=('a', 'b'),
            sigma=0.1,
        )
        self.assertFalse(ci['a']['identifiable'], ci)
        self.assertFalse(ci['b']['identifiable'], ci)
        self.assertTrue(ci['a']['hit_lo_bound'] or ci['a']['hit_hi_bound'])

    def test_insensitive_parameter_flagged_unidentifiable(self):
        # y = a * x + 0 * b -> b has no effect on residuals
        x = np.linspace(1.0, 5.0, 15)
        y = 3.0 * x

        def res(p):
            return p[0] * x - y

        ci = fit_curve.profile_chi2_ci(
            res,
            np.array([3.0, 1.0]),
            bounds=([0.1, 0.01], [10.0, 100.0]),
            names=('a', 'b'),
            sigma=0.1,
        )
        self.assertTrue(ci['a']['identifiable'], ci)
        self.assertFalse(ci['b']['identifiable'], ci)
        self.assertTrue(ci['b']['hit_lo_bound'])
        self.assertTrue(ci['b']['hit_hi_bound'])
        self.assertEqual(ci['b']['rel_width'], float('inf'))

    def test_fit_triode_default_omits_profile_ci(self):
        true_p = [100.0, 1.4, 1060.0, 600.0, 300.0]
        vg = np.repeat([-0.5, -1.0, -1.5, -2.0], 6)
        va = np.tile(np.linspace(80.0, 260.0, 6), 4)
        ia = fit_curve.koren_ia(true_p, vg, va)
        res = fit_curve.fit_triode(vg, va, ia)
        self.assertNotIn('profile_ci', res)
        self.assertNotIn('unidentifiable', res)

    def test_fit_triode_constant_sigma_profiles_from_the_weighted_minimum(self):
        # fit_triode minimizes the relative error; with a constant sigma that point is far from the minimum of the profiled chi2.
        true_p = np.array([100.0, 1.4, 1060.0, 600.0, 300.0])
        names = ('MU', 'EX', 'KG1', 'KP', 'KVB')
        vg = np.repeat([0.0, -0.5, -1.0, -1.5, -2.0], 8)
        va = np.tile(np.linspace(60.0, 350.0, 8), 5)
        ia = fit_curve.koren_ia(true_p, vg, va)
        sigma = 0.01 * ia.max()
        rng = np.random.default_rng(2)
        covered = 0
        for _ in range(12):
            y = np.maximum(ia + sigma * rng.standard_normal(len(ia)), 1e-7)

            def res(p):
                return (fit_curve.koren_ia(p, vg, va) - y) / sigma

            best = fit_curve.least_squares(res, true_p, bounds=(fit_curve.TRIODE_LO, fit_curve.TRIODE_HI), x_scale='jac')
            ci = fit_curve.fit_triode(vg, va, y, check_profile=True, sigma=sigma)['profile_ci']
            self.assertLess(np.sum(res([ci[k]['value'] for k in names]) ** 2) - 2.0 * best.cost, 0.01)
            covered += sum((ci[k]['lo'] is None or ci[k]['lo'] <= t) and (ci[k]['hi'] is None or t <= ci[k]['hi']) for k, t in zip(names, true_p))
        self.assertGreaterEqual(covered, 51, f'{covered} of 60 intervals hold the true value, 57 expected')

    def test_refuses_when_the_profile_finds_a_lower_chi2(self):
        # Two valleys: the start sits in the shallow one at -1 (chi2 0.36), the deep one at +1 has chi2 0.
        with self.assertRaisesRegex(ValueError, 'not the minimum'):
            fit_curve.profile_chi2_ci(lambda p: np.array([p[0] ** 2 - 1.0, 0.3 * (p[0] - 1.0)]), np.array([-1.0]), bounds=([-4.0], [4.0]), sigma=1.0)

    def test_fit_triode_check_profile_refuses_what_it_cannot_judge(self):
        true_p = [100.0, 1.4, 1060.0, 600.0, 300.0]
        vg = np.repeat([-0.5, -1.0, -1.5, -2.0], 6)
        va = np.tile(np.linspace(80.0, 260.0, 6), 4)
        ia = fit_curve.koren_ia(true_p, vg, va)
        with self.assertRaisesRegex(ValueError, 'check_profile needs sigma'):       # 3.841 has a meaning only for residuals in units of sigma
            fit_curve.fit_triode(vg, va, ia, check_profile=True)
        sva, sia = np.full(3, 200.0), np.array([5e-4, 1e-3, 1.5e-3])
        small = np.c_[sva, sia, np.c_[fit_curve._koren_small_signal(true_p, sva, sia)]]
        with self.assertRaisesRegex(ValueError, 'small.*sigma'):                    # sigma is for Ia only: the gm and mu rows would be left out
            fit_curve.fit_triode(vg, va, ia, small=small, check_profile=True, sigma=0.05 * ia)
        self.assertNotIn('profile_ci', fit_curve.fit_triode(vg, va, ia, small=small))

    def test_fit_triode_check_profile_reports_ci_and_flags_narrow_range(self):
        # Very narrow Va range makes KVB nearly unidentifiable despite tiny Ia fit error
        true_p = [100.0, 1.4, 1060.0, 600.0, 300.0]
        vg = np.repeat([-1.0, -1.5], 5)
        va = np.tile(np.linspace(240.0, 260.0, 5), 2)
        ia = fit_curve.koren_ia(true_p, vg, va)
        res = fit_curve.fit_triode(vg, va, ia, check_profile=True, sigma=0.05 * np.maximum(ia, 1e-5))
        self.assertIn('profile_ci', res)
        self.assertIn('unidentifiable', res)
        self.assertEqual(set(res['profile_ci'].keys()), {'MU', 'EX', 'KG1', 'KP', 'KVB'})
        self.assertLess(res['max_rel_pct'], 1.0)
        self.assertIn('KVB', res['unidentifiable'], res['profile_ci'])



class TestProfileChi2EdgeCasesAndComparison(unittest.TestCase):
    def test_covariance_ci_matches_profile_on_linear_ground_truth(self):
        x = np.linspace(0.0, 10.0, 30)
        X = np.c_[x, np.ones_like(x)]
        sigma = 0.25
        y = 2.0 * x + 1.0 + sigma * np.random.default_rng(11).standard_normal(len(x))
        best = np.linalg.lstsq(X, y, rcond=None)[0]
        exact_se = sigma * np.sqrt(np.diag(np.linalg.inv(X.T @ X)))
        z = float(np.sqrt(fit_curve.DELTA_CHI2_95_1DOF))

        ci = fit_curve.profile_chi2_ci(
            lambda p: X @ p - y,
            best,
            bounds=([-1e4, -1e4], [1e4, 1e4]),
            names=('slope', 'intercept'),
            sigma=sigma,
        )
        for i, k in enumerate(('slope', 'intercept')):
            row = ci[k]
            self.assertEqual(row['lo_status'], 'crossed')
            self.assertEqual(row['hi_status'], 'crossed')
            self.assertFalse(row['at_bound'])
            self.assertFalse(row['one_sided'])
            self.assertAlmostEqual(row['cov_se'], exact_se[i], delta=1e-4 * exact_se[i])
            self.assertAlmostEqual(row['cov_lo'], best[i] - z * exact_se[i], delta=1e-4)
            self.assertAlmostEqual(row['cov_hi'], best[i] + z * exact_se[i], delta=1e-4)
            self.assertAlmostEqual(row['asymmetry'], 1.0, delta=0.02)
            self.assertLess(row['n_evals'], 30, f'too many profile evals on linear model: {row["n_evals"]}')

    def test_nonlinear_asymmetric_profile_hits_exact_delta_chi2(self):
        # Michaelis-Menten y = Vmax * x / (K + x) with narrow x range -> strongly asymmetric K profile
        x = np.linspace(0.5, 4.0, 18)
        true_p = np.array([10.0, 3.0])
        sigma = 0.35
        y = true_p[0] * x / (true_p[1] + x)

        def res(p):
            return p[0] * x / (p[1] + x) - y

        ci = fit_curve.profile_chi2_ci(
            res,
            true_p,
            bounds=([0.1, 0.05], [100.0, 50.0]),
            names=('Vmax', 'K'),
            sigma=sigma,
        )
        k_row = ci['K']
        self.assertTrue(k_row['identifiable'], k_row)
        self.assertGreater(k_row['asymmetry'], 1.15, f'expected right-skewed profile for K, got {k_row}')
        # Verify profile chi2 at lo and hi equals delta_chi2 independently (chi2_0 == 0)
        for bound_val in (k_row['lo'], k_row['hi']):
            sol = fit_curve.least_squares(
                lambda vf: res(np.array([vf[0], bound_val])) / sigma,
                np.array([true_p[0]]),
                bounds=([0.1], [100.0]),
            )
            chi2_at_bound = float(np.sum(sol.fun ** 2))
            self.assertAlmostEqual(chi2_at_bound, fit_curve.DELTA_CHI2_95_1DOF, delta=0.05)

    def test_boundary_hitting_parameter_distinguished_from_unidentifiable(self):
        # True unconstrained optimum is at a = -0.05, clamped to physical lower bound a >= 0.0
        x = np.linspace(1.0, 5.0, 20)
        y = -0.05 * x + 2.0
        sigma = 0.5

        def res(p):
            return p[0] * x + p[1] - y

        ci = fit_curve.profile_chi2_ci(
            res,
            np.array([1e-15, 2.0]),  # float jitter right at lower bound 0.0
            bounds=([0.0, -10.0], [10.0, 10.0]),
            names=('a', 'b'),
            sigma=sigma,
        )
        a_row = ci['a']
        self.assertEqual(a_row['lo_status'], 'at_bound', a_row)
        self.assertEqual(a_row['hi_status'], 'crossed', a_row)
        self.assertTrue(a_row['at_lo_bound'])
        self.assertFalse(a_row['at_hi_bound'])
        self.assertTrue(a_row['at_bound'])
        self.assertTrue(a_row['one_sided'])
        self.assertIsNone(a_row['lo'])
        self.assertIsNotNone(a_row['hi'])
        self.assertGreater(a_row['hi'], 0.0)
        # Linear covariance CI blindly crosses below the physical lower bound 0.0
        self.assertLess(a_row['cov_lo'], 0.0)

    def test_one_sided_flat_profile_unidentifiable_upper_bound(self):
        # Saturating exponential y = a * (1 - exp(-k * x)) with large k:
        # k has a well-defined lower CI bound (too small k breaks the rise),
        # but as k -> inf the curve is flat (y -> a), so upper bound is unidentifiable.
        x = np.linspace(1.0, 10.0, 20)
        true_p = np.array([5.0, 6.0])
        sigma = 0.1
        y = true_p[0] * (1.0 - np.exp(-true_p[1] * x))

        def res(p):
            return p[0] * (1.0 - np.exp(-p[1] * x)) - y

        # Case A: finite upper bound -> hi_status == 'hit_bound'
        ci_b = fit_curve.profile_chi2_ci(
            res, true_p, bounds=([0.1, 0.05], [20.0, 50.0]), names=('a', 'k'), sigma=sigma
        )
        self.assertEqual(ci_b['k']['lo_status'], 'crossed', ci_b['k'])
        self.assertEqual(ci_b['k']['hi_status'], 'hit_bound', ci_b['k'])
        self.assertTrue(ci_b['k']['one_sided'])
        self.assertFalse(ci_b['k']['identifiable'])
        self.assertIsNotNone(ci_b['k']['lo'])
        self.assertIsNone(ci_b['k']['hi'])

        # Case B: unbounded upper -> hi_status == 'unbounded'
        ci_u = fit_curve.profile_chi2_ci(
            res, true_p, bounds=([0.1, 0.05], [20.0, np.inf]), names=('a', 'k'), sigma=sigma
        )
        self.assertEqual(ci_u['k']['lo_status'], 'crossed', ci_u['k'])
        self.assertEqual(ci_u['k']['hi_status'], 'unbounded', ci_u['k'])
        self.assertTrue(ci_u['k']['one_sided'])

    def test_tiny_scale_unbounded_parameter_does_not_explode(self):
        # Diode-like scale IS = 2.5e-9 with bounds=None
        v = np.linspace(0.5, 0.75, 15)
        vt = 0.02585
        true_is = 2.5e-9
        y = true_is * np.exp(v / (1.5 * vt))
        sigma = 0.05 * y

        ci = fit_curve.profile_chi2_ci(
            lambda p: p[0] * np.exp(v / (1.5 * vt)) - y,
            np.array([true_is]),
            bounds=None,
            names=('IS',),
            sigma=sigma,
        )
        row = ci['IS']
        self.assertTrue(row['identifiable'], row)
        self.assertAlmostEqual(row['lo'], row['cov_lo'], delta=1e-2 * abs(row['cov_lo']))
        self.assertAlmostEqual(row['hi'], row['cov_hi'], delta=1e-2 * abs(row['cov_hi']))

    def test_zero_residual_emits_no_runtime_warning(self):
        import warnings
        x = np.linspace(0.0, 6.0, 15)
        y = 2.5 * x - 1.0
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always', RuntimeWarning)
            ci = fit_curve.profile_chi2_ci(
                lambda p: p[0] * x + p[1] - y,
                np.array([2.5, -1.0]),
                bounds=([-10.0, -10.0], [10.0, 10.0]),
                names=('m', 'b'),
                sigma=0.2,
            )
        rt_warns = [w for w in caught if issubclass(w.category, RuntimeWarning)]
        self.assertEqual(rt_warns, [], f'Unexpected RuntimeWarnings: {[str(w.message) for w in rt_warns]}')
        self.assertTrue(ci['m']['identifiable'])

    def test_real_12ax7_datasheet_profile_ci_and_table(self):
        import time
        csv_p = os.path.join(KIT, 'models', 'curves', '12AX7_ia_va.csv')
        d = fit_curve._read_csv(csv_p, 3, kind='triode')
        vg, va, ia = d[:, 0], d[:, 1], d[:, 2]
        sigma = np.sqrt((0.033 * ia) ** 2 + (2.5e-5) ** 2)
        t0 = time.perf_counter()
        res = fit_curve.fit_triode(vg, va, ia, check_profile=True, sigma=sigma)
        elapsed = time.perf_counter() - t0
        ci = res['profile_ci']
        self.assertLess(elapsed, 3.0, f'Profile CI on 12AX7_ia_va.csv too slow: {elapsed:.2f}s')
        # EX hits lower bound 1.0 on GE 12AX7 plate lines, while its upper CI is tightly crossed
        self.assertEqual(ci['EX']['lo_status'], 'at_bound', ci['EX'])
        self.assertEqual(ci['EX']['hi_status'], 'crossed', ci['EX'])
        self.assertTrue(ci['EX']['at_bound'])
        self.assertTrue(ci['EX']['one_sided'])
        self.assertLess(ci['EX']['cov_lo'], fit_curve.TRIODE_LO[1])
        for k in ('MU', 'KG1', 'KP', 'KVB'):
            self.assertTrue(ci[k]['identifiable'], (k, ci[k]))
            self.assertIsNotNone(ci[k]['asymmetry'])
        table = fit_curve.format_profile_ci_table(ci)
        self.assertIn('Cov CI', table)
        self.assertIn('Profile', table)
        self.assertIn('at_bound', table)

    def test_nonfinite_domain_wall_does_not_crash_or_fake_identifiable(self):
        # Finding #1: multi-param log(p[0]) hitting p[0] <= 0 mid-search must not crash
        t = np.linspace(1.0, 5.0, 20)
        y = np.log(2.0) + 0.1 * t
        ci = fit_curve.profile_chi2_ci(
            lambda p: np.log(p[0]) + p[1] * t - y,
            np.array([2.0, 0.1]),
            names=('p0', 'p1'),
            sigma=0.2,
        )
        self.assertTrue(ci['p0']['identifiable'], ci['p0'])
        self.assertGreater(ci['p0']['lo'], 0.0)

        # Finding #2a: flat profile hitting NaN wall must NOT be reported as identifiable=True
        def flat_wall(p):
            if abs(p[0]) > 0.5:
                return np.array([np.nan, np.nan])
            return np.array([0.01 * p[0], 0.0])

        ci_wall = fit_curve.profile_chi2_ci(flat_wall, np.array([0.0]), names=('p0',), sigma=1.0)
        self.assertFalse(ci_wall['p0']['identifiable'], ci_wall['p0'])
        self.assertEqual(ci_wall['p0']['lo_status'], 'domain_error')
        self.assertEqual(ci_wall['p0']['hi_status'], 'domain_error')
        self.assertIsNone(ci_wall['p0']['lo'])
        self.assertIsNone(ci_wall['p0']['hi'])

        # Finding #2b: NaN at x0 must raise ValueError
        with self.assertRaisesRegex(ValueError, 'non-finite'):
            fit_curve.profile_chi2_ci(lambda p: np.array([np.nan, 0.0]), np.array([1.0]), sigma=1.0)

    def test_tiny_box_interior_parameter_not_flagged_at_bound(self):
        # Finding #3: parameter strictly interior to [0, 1e-9] must not be misclassified as at_bound
        ci = fit_curve.profile_chi2_ci(
            lambda p: np.array([(p[0] - 5e-10) / 1e-10, p[1] - 2.0]),
            np.array([5e-10, 2.0]),
            bounds=([0.0, 0.0], [1e-9, 10.0]),
            names=('a', 'b'),
            sigma=1.0,
        )
        self.assertFalse(ci['a']['at_bound'], ci['a'])
        self.assertEqual(ci['a']['lo_status'], 'crossed', ci['a'])
        self.assertEqual(ci['a']['hi_status'], 'crossed', ci['a'])
        self.assertTrue(ci['a']['identifiable'], ci['a'])

    def test_input_validation_and_pinned_bounds_and_2d_residuals(self):
        # Finding #4: delta_chi2 <= 0, lo > hi, pinned lo == hi, and 2D res_fn
        res_lin = lambda p: np.array([p[0] - 1.0, p[1] - 2.0])
        for bad_dchi2 in (0.0, -1.0, float('nan'), float('inf')):
            with self.assertRaisesRegex(ValueError, 'delta_chi2'):
                fit_curve.profile_chi2_ci(res_lin, np.array([1.0, 2.0]), delta_chi2=bad_dchi2)
        with self.assertRaisesRegex(ValueError, 'lower bounds'):
            fit_curve.profile_chi2_ci(res_lin, np.array([1.0, 2.0]), bounds=([5.0, 0.0], [1.0, 10.0]))

        # Pinned parameter lo == hi must not crash
        ci_pin = fit_curve.profile_chi2_ci(
            res_lin, np.array([1.0, 2.0]), bounds=([1.0, -5.0], [1.0, 10.0]), names=('pin', 'free'), sigma=0.5
        )
        self.assertEqual(ci_pin['pin']['lo_status'], 'at_bound')
        self.assertEqual(ci_pin['pin']['hi_status'], 'at_bound')
        self.assertTrue(ci_pin['free']['identifiable'])

        # 2D residual array flattened cleanly
        ci_2d = fit_curve.profile_chi2_ci(
            lambda p: np.array([[p[0] - 1.0, 0.0], [0.0, p[1] - 2.0]]),
            np.array([1.0, 2.0]),
            names=('a', 'b'),
            sigma=0.5,
        )
        self.assertTrue(ci_2d['a']['identifiable'])
        self.assertTrue(ci_2d['b']['identifiable'])

class TestProfileChi2AuditFixes(unittest.TestCase):
    def test_sub_1e12_is_param_bisection_and_rel_width(self):
        # Diode/BJT IS = 5e-15 with 1-sigma uncertainty 1e-15 -> exact rel_width = 2*sqrt(3.841)*1e-15 / 5e-15 = 0.78394
        is_val = 5e-15
        sigma = 1e-15
        z = float(np.sqrt(fit_curve.DELTA_CHI2_95_1DOF))
        ci = fit_curve.profile_chi2_ci(
            lambda p: np.array([p[0] - is_val]),
            np.array([is_val]),
            bounds=([1e-16], [1e-12]),
            names=('IS',),
            sigma=sigma,
        )
        row = ci['IS']
        self.assertTrue(row['identifiable'], row)
        expected_lo = is_val - z * sigma
        expected_hi = is_val + z * sigma
        expected_rw = (expected_hi - expected_lo) / is_val
        self.assertLess(abs(row['lo'] - expected_lo) / sigma, 0.005, f'lo={row["lo"]}, expected={expected_lo}')
        self.assertLess(abs(row['hi'] - expected_hi) / sigma, 0.005, f'hi={row["hi"]}, expected={expected_hi}')
        self.assertAlmostEqual(row['rel_width'], expected_rw, delta=0.005)
        self.assertAlmostEqual(row['rel_width'], 0.784, delta=0.005)

    def test_plateau_then_cliff_hits_delta_chi2_within_0_1_pct(self):
        # JFET-like profile: wide nearly-flat plateau followed by an abrupt exponential cliff
        def res_cliff(p):
            x = p[0]
            return np.array([np.exp(25.0 * (x - 1.0)) if x > 0.0 else 0.0])

        ci = fit_curve.profile_chi2_ci(
            res_cliff,
            np.array([-2.0]),
            bounds=([-5.0], [3.0]),
            names=('log10_BETA',),
            sigma=1.0,
            tol=1e-3,
        )
        row = ci['log10_BETA']
        self.assertEqual(row['hi_status'], 'crossed', row)
        self.assertIsNotNone(row['hi'])
        chi2_hi = float(np.sum(res_cliff([row['hi']]) ** 2))
        chi2_0 = float(np.sum(res_cliff([row['value']]) ** 2))
        dchi2_actual = chi2_hi - chi2_0
        rel_err = abs(dchi2_actual - fit_curve.DELTA_CHI2_95_1DOF) / fit_curve.DELTA_CHI2_95_1DOF
        self.assertLess(rel_err, 1e-3, f'plateau-cliff delta_chi2={dchi2_actual:.6f} vs {fit_curve.DELTA_CHI2_95_1DOF} (err={rel_err*100:.3f}%)')

    def test_covariance_se_column_equilibrated_scale_invariance(self):
        J = np.array([[1e12, 0.0], [1e12, 1e-6], [1e12, 2e-6]], dtype=float)
        # Analytic inverse of J^T J:
        # J^T J = [[3e24, 3e6], [3e6, 5e-12]]
        # det = 15e12 - 9e12 = 6e12
        # diag((J^T J)^-1) = [5e-12 / 6e12, 3e24 / 6e12] = [5/6 * 1e-24, 0.5e12]
        exact_se = np.array([np.sqrt(5.0 / 6.0) * 1e-12, np.sqrt(0.5) * 1e6])
        se = fit_curve._covariance_se(J)
        for i in range(2):
            self.assertTrue(np.isfinite(se[i]), se)
            rel_err = abs(se[i] - exact_se[i]) / exact_se[i]
            self.assertLess(rel_err, 1e-10, f'col {i}: got {se[i]}, exact {exact_se[i]}, rel_err={rel_err}')

        # Zero-norm column yields inf
        J_zero = np.array([[1.0, 0.0], [2.0, 0.0]], dtype=float)
        se_z = fit_curve._covariance_se(J_zero)
        self.assertTrue(np.isfinite(se_z[0]))
        self.assertEqual(se_z[1], float('inf'))

    def test_extreme_param_scale_disparity_profile_and_cov_ci(self):
        # p = [1e-12, 1e6] linear model
        X = np.array([[1e12, 0.0], [1e12, 1e-6], [1e12, 2e-6], [1e12, 3e-6]], dtype=float)
        true_p = np.array([1e-12, 1e6])
        y = X @ true_p
        sigma = 0.5
        exact_se = sigma * np.sqrt(np.diag(np.linalg.inv(X.T @ X)))
        z = float(np.sqrt(fit_curve.DELTA_CHI2_95_1DOF))
        ci = fit_curve.profile_chi2_ci(
            lambda p: X @ p - y,
            true_p,
            bounds=None,
            names=('tiny', 'huge'),
            sigma=sigma,
        )
        for i, k in enumerate(('tiny', 'huge')):
            row = ci[k]
            self.assertTrue(row['identifiable'], row)
            self.assertLess(abs(row['cov_se'] - exact_se[i]) / exact_se[i], 1e-6)
            self.assertLess(abs((row['hi'] - true_p[i]) - z * exact_se[i]) / (z * exact_se[i]), 1e-2)
            self.assertLess(abs((true_p[i] - row['lo']) - z * exact_se[i]) / (z * exact_se[i]), 1e-2)

    def test_numeric_jac_unbounded_small_x0_does_not_cross_zero(self):
        # If step size is max(|x0|, 1.0) * eps = 1.49e-8, x0 - h < 0 triggers NaN from log(x)
        def w_res(x):
            if x[0] <= 0.0:
                return np.array([np.nan])
            return np.array([np.log(x[0])])

        x0 = np.array([1e-12])
        lo_b = np.array([-np.inf])
        hi_b = np.array([np.inf])
        J = fit_curve._numeric_jac(w_res, x0, lo_b, hi_b)
        self.assertTrue(np.all(np.isfinite(J)), f'Jacobian not finite: {J}')
        exact = 1.0 / 1e-12
        self.assertLess(abs(J[0, 0] - exact) / exact, 1e-5, f'got {J[0, 0]}, expected {exact}')

    def test_sigma_2d_and_wrong_length_rejected(self):
        res_fn = lambda p: np.array([p[0] - 1.0, p[0] - 1.0, p[0] - 1.0])
        with self.assertRaisesRegex(ValueError, 'sigma'):
            fit_curve.profile_chi2_ci(res_fn, np.array([1.0]), sigma=np.array([[1.0], [2.0], [3.0]]))
        with self.assertRaisesRegex(ValueError, 'sigma'):
            fit_curve.profile_chi2_ci(res_fn, np.array([1.0]), sigma=np.array([1.0, 2.0]))
        # Scalar, length-1 1D, and matching-length 1D are accepted
        for sig in (0.5, np.array([0.5]), np.array([0.5, 0.5, 0.5])):
            ci = fit_curve.profile_chi2_ci(res_fn, np.array([1.0]), sigma=sig)
            self.assertTrue(ci['p0']['identifiable'])

    def test_input_validation_max_factor_tol_n_steps_names(self):
        res_lin = lambda p: np.array([p[0] - 1.0, p[1] - 2.0])
        x0 = np.array([1.0, 2.0])
        for bad in (0.0, -1.0, float('nan'), float('inf')):
            with self.assertRaisesRegex(ValueError, 'max_factor'):
                fit_curve.profile_chi2_ci(res_lin, x0, max_factor=bad)
            with self.assertRaisesRegex(ValueError, 'tol'):
                fit_curve.profile_chi2_ci(res_lin, x0, tol=bad)
        for bad_steps in (0, -3):
            with self.assertRaisesRegex(ValueError, 'n_steps'):
                fit_curve.profile_chi2_ci(res_lin, x0, n_steps=bad_steps)
        with self.assertRaisesRegex(ValueError, 'names'):
            fit_curve.profile_chi2_ci(res_lin, x0, names=('only_one',))

    def test_format_profile_ci_table_all_status_markers(self):
        ci = {
            'a': {
                'value': 1.0,
                'lo': None,
                'hi': None,
                'lo_status': 'hit_bound',
                'hi_status': 'domain_error',
                'cov_lo': float('-inf'),
                'cov_hi': float('inf'),
                'asymmetry': None,
                'n_evals': 5,
            },
            'b': {
                'value': 2.0,
                'lo': None,
                'hi': None,
                'lo_status': 'unbounded',
                'hi_status': 'unbounded',
                'cov_lo': float('-inf'),
                'cov_hi': float('inf'),
                'asymmetry': None,
                'n_evals': 10,
            },
        }
        table = fit_curve.format_profile_ci_table(ci)
        self.assertIn('HIT_BND', table)
        self.assertIn('DOM_ERR', table)
        self.assertIn('-inf', table)
        self.assertIn('+inf', table)
        self.assertIn('[unidentifiable]', table)

    def test_pinned_param_with_nonzero_chi2_0(self):
        # Pinned parameter with chi2_0 > 0 must not crash and still classify pinned as at_bound
        def res_fn(p):
            return np.array([p[0] - 1.0, p[1] - 2.0, 1.5])  # irreducible residual 1.5 -> chi2_0 = 2.25

        ci = fit_curve.profile_chi2_ci(
            res_fn,
            np.array([1.0, 2.0]),
            bounds=([1.0, -5.0], [1.0, 10.0]),
            names=('pin', 'free'),
            sigma=1.0,
        )
        self.assertEqual(ci['pin']['lo_status'], 'at_bound')
        self.assertEqual(ci['pin']['hi_status'], 'at_bound')
        self.assertTrue(ci['free']['identifiable'])
        z = float(np.sqrt(fit_curve.DELTA_CHI2_95_1DOF))
        self.assertAlmostEqual(ci['free']['lo'], 2.0 - z, delta=0.02)
        self.assertAlmostEqual(ci['free']['hi'], 2.0 + z, delta=0.02)


class TestProfileChi2ExtremeAuditAndMutants(unittest.TestCase):
    def test_covariance_se_no_overflow_on_extreme_scale_jacobian(self):
        # Bug 1: J >= 1e155 overflows np.linalg.norm(J, axis=0) without column max pre-scaling
        for scale in (1e200, 1e305):
            J = np.array([[scale, 0.0], [scale, scale], [scale, 2.0 * scale]], dtype=float)
            exact_se = np.array([np.sqrt(5.0 / 6.0) / scale, np.sqrt(0.5) / scale])
            se = fit_curve._covariance_se(J)
            for i in range(2):
                self.assertTrue(np.isfinite(se[i]), f'scale={scale}, se={se}')
                rel_err = abs(se[i] - exact_se[i]) / exact_se[i]
                self.assertLess(rel_err, 1e-10, f'scale={scale}, col={i}, rel_err={rel_err}')

    def test_m18_covariance_se_rank_deficient_columns_are_inf(self):
        # M18: collinear columns [0, 1] must have se == inf; independent column [2] has se == 1.0
        J = np.array([[1.0, 1.0, 0.0], [0.0, 0.0, 1.0]], dtype=float)
        se = fit_curve._covariance_se(J)
        self.assertEqual(se[0], float('inf'))
        self.assertEqual(se[1], float('inf'))
        self.assertAlmostEqual(se[2], 1.0, places=12)

    def test_m02_sub_1e15_parameter_asymmetry_and_accuracy(self):
        # Bug 2 & 3 + M02: IS = 5e-16, sig = 1e-16 -> identifiable, exact asymmetry = 1.0, accurate lo/hi
        is_val = 5e-16
        sig = 1e-16
        z = float(np.sqrt(fit_curve.DELTA_CHI2_95_1DOF))
        ci = fit_curve.profile_chi2_ci(
            lambda p: np.array([p[0] - is_val]),
            np.array([is_val]),
            bounds=([1e-17], [1e-13]),
            names=('IS',),
            sigma=sig,
        )
        row = ci['IS']
        self.assertTrue(row['identifiable'], row)
        self.assertAlmostEqual(row['lo'], is_val - z * sig, delta=1e-2 * sig)
        self.assertAlmostEqual(row['hi'], is_val + z * sig, delta=1e-2 * sig)
        self.assertIsNotNone(row['asymmetry'], row)
        self.assertAlmostEqual(row['asymmetry'], 1.0, delta=1e-3)

    def test_m03_steep_exponential_cliff_with_loose_tol(self):
        # M03: steep exponential cliff r(x) = [exp(10*(x-1)) - 1] with tol=0.05
        def res_exp(p):
            return np.array([np.exp(10.0 * (p[0] - 1.0)) - 1.0])

        ci = fit_curve.profile_chi2_ci(
            res_exp,
            np.array([1.0]),
            bounds=([0.0], [3.0]),
            names=('x',),
            sigma=1.0,
            tol=0.05,
        )
        row = ci['x']
        self.assertEqual(row['hi_status'], 'crossed', row)
        chi2_0 = float(np.sum(res_exp([row['value']]) ** 2))
        chi2_hi = float(np.sum(res_exp([row['hi']]) ** 2))
        target = chi2_0 + fit_curve.DELTA_CHI2_95_1DOF
        self.assertLessEqual(
            abs(chi2_hi - target),
            0.05 * fit_curve.DELTA_CHI2_95_1DOF,
            f'chi2_hi={chi2_hi}, target={target}',
        )

    def test_m04_quadratic_loose_tol_uses_sqrt_secant_interpolation(self):
        # M04: r(x) = [x] with loose tol=0.3 -> hi matches exact sqrt(DELTA_CHI2_95_1DOF) within < 1e-4
        exact_z = float(np.sqrt(fit_curve.DELTA_CHI2_95_1DOF))
        ci = fit_curve.profile_chi2_ci(
            lambda p: np.array([p[0]]),
            np.array([0.0]),
            bounds=([-5.0], [5.0]),
            names=('x',),
            sigma=1.0,
            tol=0.3,
        )
        row = ci['x']
        self.assertEqual(row['hi_status'], 'crossed', row)
        self.assertLess(
            abs(row['hi'] - exact_z),
            1e-4,
            f'hi={row["hi"]}, exact={exact_z} (naive midpoint fails this)',
        )

    def test_m10_exact_zero_chi2_skips_initial_preopt(self):
        # M10: when chi2_0 == 0.0, initial pre-optimization least_squares must be skipped
        from unittest.mock import patch

        calls = []
        orig_ls = fit_curve.least_squares

        def spy_ls(*args, **kwargs):
            calls.append((args, kwargs))
            return orig_ls(*args, **kwargs)

        with patch.object(fit_curve, 'least_squares', side_effect=spy_ls):
            ci = fit_curve.profile_chi2_ci(
                lambda p: np.array([p[0] - 1.0]),
                np.array([1.0]),
                bounds=([-5.0], [5.0]),
                names=('x',),
                sigma=1.0,
            )
        self.assertTrue(ci['x']['identifiable'])
        self.assertEqual(len(calls), 0, f'Expected 0 least_squares calls for 1D exact chi2_0==0, got {len(calls)}')

    def test_m14_rosenbrock_warm_start_eval_budget(self):
        # M14: correlated Rosenbrock [1 - x, 10*(y - x**2)] eval budget stays tight
        res_calls = [0]

        def rosen_res(p):
            res_calls[0] += 1
            return np.array([1.0 - p[0], 10.0 * (p[1] - p[0] ** 2)])

        ci = fit_curve.profile_chi2_ci(
            rosen_res,
            np.array([1.0, 1.0]),
            bounds=([-2.0, -2.0], [4.0, 16.0]),
            names=('x', 'y'),
            sigma=1.0,
        )
        self.assertTrue(ci['x']['identifiable'], ci['x'])
        self.assertTrue(ci['y']['identifiable'], ci['y'])
        self.assertLessEqual(ci['y']['n_evals'], 22, f"ci['y']['n_evals']={ci['y']['n_evals']} > 22")
        self.assertLess(res_calls[0], 800, f'total res_fn calls={res_calls[0]} too high')

    def test_near_xi_domain_error_eval_budget(self):
        # Bug 4: near-xi domain wall must not burn 40 halving iterations (n_evals <= 25)
        def wall_near_xi(p):
            if p[0] > 1e-12:
                return np.array([np.nan, np.nan])
            return np.array([0.001 * p[0], 0.0])

        ci = fit_curve.profile_chi2_ci(
            wall_near_xi,
            np.array([0.0]),
            bounds=([-10.0], [10.0]),
            names=('x',),
            sigma=1.0,
        )
        self.assertEqual(ci['x']['hi_status'], 'domain_error', ci['x'])
        self.assertLessEqual(ci['x']['n_evals'], 25, f"n_evals={ci['x']['n_evals']} > 25")

    def test_strict_type_and_nan_bounds_validation(self):
        # Bug 5: reject bool for delta_chi2/max_factor/tol/n_steps, float for n_steps, NaN in bounds
        res_lin = lambda p: np.array([p[0] - 1.0, p[1] - 2.0])
        x0 = np.array([1.0, 2.0])
        for b in (True, False):
            with self.assertRaisesRegex(ValueError, 'delta_chi2'):
                fit_curve.profile_chi2_ci(res_lin, x0, delta_chi2=b)
            with self.assertRaisesRegex(ValueError, 'max_factor'):
                fit_curve.profile_chi2_ci(res_lin, x0, max_factor=b)
            with self.assertRaisesRegex(ValueError, 'tol'):
                fit_curve.profile_chi2_ci(res_lin, x0, tol=b)
            with self.assertRaisesRegex(ValueError, 'n_steps'):
                fit_curve.profile_chi2_ci(res_lin, x0, n_steps=b)
        with self.assertRaisesRegex(ValueError, 'n_steps'):
            fit_curve.profile_chi2_ci(res_lin, x0, n_steps=1.5)
        with self.assertRaisesRegex(ValueError, 'NaN'):
            fit_curve.profile_chi2_ci(res_lin, x0, bounds=([float('nan'), 0.0], [5.0, 5.0]))
        with self.assertRaisesRegex(ValueError, 'NaN'):
            fit_curve.profile_chi2_ci(res_lin, x0, bounds=([0.0, 0.0], [5.0, float('nan')]))

    def test_m02_sub_1e12_step_profile_bisection_floor(self):
        # M02: sub-1e-12 step where cb == target disables need_c so stopping relies purely on x_tol floor.
        import math
        step_half = 2e-16
        center = 5e-16
        jump = math.sqrt(fit_curve.DELTA_CHI2_95_1DOF)
        ci = fit_curve.profile_chi2_ci(
            lambda p: np.array([0.0 if abs(p[0] - center) <= step_half else jump]),
            np.array([center]),
            bounds=([0.0], [2e-15]),
            names=('x',),
            sigma=1.0,
            tol=1e-3,
        )
        row = ci['x']
        self.assertEqual(row['lo_status'], 'crossed', row)
        self.assertEqual(row['hi_status'], 'crossed', row)
        expected_lo = center - step_half
        expected_hi = center + step_half
        self.assertLess(abs(row['lo'] - expected_lo) / expected_lo, 0.005, f"lo={row['lo']:.6e}, expected={expected_lo:.6e}")
        self.assertLess(abs(row['hi'] - expected_hi) / expected_hi, 0.005, f"hi={row['hi']:.6e}, expected={expected_hi:.6e}")

    def test_m03_flat_plateau_kink_requires_need_c_guard(self):
        # M03: piecewise flat-then-steep-kink with loose tol=0.05 fails chi2 accuracy when need_c is disabled.
        def res_kink(p):
            ax = abs(p[0])
            return np.array([0.0 if ax <= 1.0 else 500.0 * (ax - 1.0)])

        ci = fit_curve.profile_chi2_ci(
            res_kink,
            np.array([0.0]),
            bounds=([-2.0], [2.0]),
            names=('x',),
            sigma=1.0,
            tol=0.05,
        )
        row = ci['x']
        self.assertEqual(row['lo_status'], 'crossed', row)
        self.assertEqual(row['hi_status'], 'crossed', row)
        target = fit_curve.DELTA_CHI2_95_1DOF
        for side in ('lo', 'hi'):
            chi2_val = float(np.sum(res_kink([row[side]]) ** 2))
            self.assertLessEqual(
                abs(chi2_val - target),
                0.05 * target,
                f'{side}={row[side]}, chi2={chi2_val:.6f}, target={target:.6f}',
            )

    def test_m14_banana3d_warm_start_res_eval_budget(self):
        # M14: strongly curved 3D banana needs tangent/continuation warm-start to keep res_fn calls low.
        # Baseline with warm-start: 1450 calls; without warm-start (M14): 2276 calls (1.57x).
        res_calls = [0]

        def banana3d_res(p):
            res_calls[0] += 1
            return np.array([1.0 - p[0], 10.0 * (p[1] - p[0] ** 2), 10.0 * (p[2] - p[1] ** 2)])

        ci = fit_curve.profile_chi2_ci(
            banana3d_res,
            np.array([1.0, 1.0, 1.0]),
            bounds=([-2.0, -2.0, -2.0], [4.0, 16.0, 256.0]),
            names=('x0', 'x1', 'x2'),
            sigma=1.0,
        )
        for k in ('x0', 'x1', 'x2'):
            self.assertTrue(ci[k]['identifiable'], ci[k])
        self.assertLess(res_calls[0], 1850, f'total res_fn calls={res_calls[0]} >= 1850 (warm-start regression)')


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
