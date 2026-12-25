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


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
