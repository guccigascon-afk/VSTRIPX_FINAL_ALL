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
