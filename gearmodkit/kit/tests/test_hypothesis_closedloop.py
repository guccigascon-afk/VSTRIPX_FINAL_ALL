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
    from hypothesis import given, settings, strategies as st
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
            self.assertEqual(spice.parse_ngbehavior('Compatibility modes selected: ps\n'), frozenset({'ps'}))


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
