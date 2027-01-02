#!/usr/bin/env python3
"""Unit tests for gmk.dk.symfold helpers and fail-closed fold logic."""
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.join(os.path.dirname(TESTS_DIR), 'tools')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

try:
    import numpy as np
except ImportError:
    np = None

from gmk.dk import symfold


def _pair_mats(ns=2, with_ext=True):
    """Exact symmetric DK matrices for 2 1-port devices (+ optional ext port)."""
    nv = 3 if with_ext else 2
    Pu = np.array([1.2, 1.2, -0.4], dtype=float)[:nv]
    Pdc = np.array([0.5, 0.5, 0.25], dtype=float)[:nv]
    PU = (
        np.array([[0.3, -0.1], [0.3, -0.1], [0.7, 0.2]], dtype=float)[:nv, :ns]
        if ns > 0
        else np.zeros((nv, 0), dtype=float)
    )
    Km = (
        np.array([[2.0, 0.5, -0.25], [0.5, 2.0, -0.25], [-0.25, -0.25, 3.0]], dtype=float)
        if with_ext
        else np.array([[2.0, 0.5], [0.5, 2.0]], dtype=float)
    )
    DN = np.array([0.8, 0.8, -0.6], dtype=float)[:nv]
    SN = (
        np.array([[0.4, 0.4, 0.1], [-0.2, -0.2, 0.9]], dtype=float)[:ns, :nv]
        if ns > 0
        else np.zeros((0, nv), dtype=float)
    )
    return (Pu, Pdc, PU, Km, DN, SN, np.zeros((4, nv), dtype=float))


def _fold_S(G, devs, Nv, Ni, bu=None, d=None):
    """Minimal synthetic S dict compatible with fold_parallel_symmetry."""
    import dk_engine as dk
    n = G.shape[0]
    U = np.zeros((n, 0), dtype=float)
    Q = np.zeros((0, n), dtype=float)
    m = {
        'G': G,
        'U': U,
        'Q': Q,
        'Cd': U @ Q,
        'bu': np.zeros(n, dtype=float) if bu is None else bu,
        'bdc': np.zeros(n, dtype=float),
        'd': np.zeros(n, dtype=float) if d is None else d,
        'ix': lambda name: -1 if name == '0V' else int(name[1:]),
    }
    return {
        'm': m,
        'el': [],
        'devs': devs,
        'model': dk.NLModel(m, Nv, Ni, devs, 48000.0, 27.0),
        'f': 48000.0,
        'ppc': 1,
    }


class TestPureMetadataHelpers(unittest.TestCase):
    def test_foldable_kinds_excludes_stateful_and_unverified(self):
        self.assertEqual(symfold.FOLDABLE_KINDS, frozenset(('D', 'Q', 'J', 'V', 'PENTODE')))
        for k in ('CORE', 'OPTO', 'OPAMP', 'OPAMP_O', 'VCA', 'OTA'):
            self.assertNotIn(k, symfold.FOLDABLE_KINDS)

    def test_dev_bsz_all_classes(self):
        self.assertEqual(symfold._dev_bsz('PENTODE'), 3)
        for k in ('Q', 'J', 'V', 'OPTO', 'VCA', 'OTA'):
            self.assertEqual(symfold._dev_bsz(k), 2, k)
        for k in ('D', 'CORE', 'OPAMP', 'OPAMP_O', 'UNKNOWN'):
            self.assertEqual(symfold._dev_bsz(k), 1, k)

    def test_dev_sig_normalization_and_defaults(self):
        d1 = {'kind': 'V', 'p': {'MU': 100, 'KG1': 1060.0}}
        d2 = {'kind': 'V', 'pol': 1, 'p': {'KG1': 1060, 'MU': 100.0}}
        self.assertEqual(symfold._dev_sig(d1), symfold._dev_sig(d2))
        self.assertEqual(symfold._dev_sig(d1), ('V', 1, (('KG1', 1060.0), ('MU', 100.0))))
        self.assertNotEqual(symfold._dev_sig(d1), symfold._dev_sig({'kind': 'V', 'pol': -1, 'p': d1['p']}))
        self.assertNotEqual(symfold._dev_sig(d1), symfold._dev_sig({'kind': 'Q', 'pol': 1, 'p': d1['p']}))

    def test_build_eval_states_no_active_groups(self):
        states = symfold._build_eval_states([], 2)
        self.assertEqual([s[0] for s in states], [0.0, 2.0 * 48000.0, 2.0 * 192000.0])
        self.assertTrue(all(pv == [0.5, 0.5] for _, pv in states))

    def test_build_eval_states_one_active_group(self):
        keys = [(K, tuple(pv)) for K, pv in symfold._build_eval_states([0], 1)]
        self.assertEqual(len(keys), len(set(keys)))
        for val in (0.0, 0.25, 0.5, 0.75, 1.0):
            self.assertIn((2.0 * 96000.0, (val,)), keys)
            self.assertIn((0.0, (val,)), keys)

    def test_build_eval_states_two_and_five_active_groups(self):
        k_nom = 2.0 * 96000.0
        keys2 = {(K, tuple(pv)) for K, pv in symfold._build_eval_states([0, 1], 2)}
        for bg in (0.13, 0.25, 0.75, 0.89):
            self.assertIn((k_nom, (bg, bg)), keys2)
            self.assertIn((0.0, (bg, bg)), keys2)
        for c in ((0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)):
            self.assertIn((k_nom, c), keys2)
        keys5 = {(K, tuple(pv)) for K, pv in symfold._build_eval_states([0, 1, 2, 3, 4], 5)}
        self.assertIn((k_nom, (0.13,) * 5), keys5)
        self.assertNotIn((k_nom, (1.0, 0.0, 0.0, 0.0, 0.0)), keys5)


@unittest.skipIf(np is None, 'numpy not installed')
class TestPotMatrixHelpers(unittest.TestCase):
    def test_extract_G0_empty_livepots_returns_copy(self):
        G = np.array([[2.0, -1.0], [-1.0, 2.0]], dtype=float)
        G0, pots = symfold._extract_G0_and_pots({'m': {'G': G, 'ix': lambda n: 0}, 'el': []}, {}, [], [])
        self.assertEqual(pots, [])
        np.testing.assert_array_equal(G0, G)
        G0[0, 0] = 999.0
        self.assertEqual(G[0, 0], 2.0)

    def test_extract_and_assemble_roundtrip_and_clamp(self):
        tot = 10000.0
        gh = 1.0 / (0.5 * tot)
        G = np.array([
            [1e-3 + gh, -gh, 0.0],
            [-gh, 1e-3 + 2.0 * gh, 0.0],
            [0.0, 0.0, 1e-3 + gh],
        ], dtype=float)
        ix_map = {'A': 0, 'B': 1, 'C': 2, '0V': -1}
        S = {
            'm': {'G': G, 'ix': lambda n: ix_map[n]},
            'el': [
                ('C', 'C1', 'A', 'B', 1e-6),
                ('R', 'RF', 'A', 'B', 1000.0),
                ('R', 'P1A.HI', 'A', 'B', 0.5 * tot),
                ('R', 'P1A.LO', 'B', '0V', 0.5 * tot),
                ('R', 'P1B.HI', 'C', '0V', 0.5 * tot),
                ('R', 'P1B.LO', '0V', '0V', 0.5 * tot),
            ],
        }
        rows = {'P1A': ['POT', '10k@0.5'], 'P1B': ['POT', '10k@0.5']}
        G0, pots = symfold._extract_G0_and_pots(S, rows, ['P1A', 'P1B'], ['P1'])
        self.assertEqual(pots, [(0, 1, tot, 1, 0), (1, -1, tot, 0, 0), (2, -1, tot, 1, 0)])
        np.testing.assert_allclose(symfold._assemble_G(G0, pots, [0.5]), G, rtol=0.0, atol=1e-15)
        G0_snap = G0.copy()
        G_end = symfold._assemble_G(G0, pots, [1.0])
        np.testing.assert_array_equal(G0, G0_snap)
        self.assertAlmostEqual(G_end[2, 2], G0[2, 2] + 1000.0, places=9)
        self.assertAlmostEqual(symfold._assemble_G(G0, pots, [0.0])[1, 1], G0[1, 1] + 1000.0 + 1.0 / tot, places=9)


@unittest.skipIf(np is None, 'numpy not installed')
class TestEvalDkMats(unittest.TestCase):
    def test_finite_with_states(self):
        A = np.array([[2.0, -0.5], [-0.5, 4.0]], dtype=float)
        bu, bdc = np.array([1.0, 0.0]), np.array([0.0, 2.0])
        U, Q = np.array([[1.0], [0.5]]), np.array([[0.25, -0.5]])
        Nv, Ni = np.eye(2), np.array([[1.0, 0.2], [-0.1, 1.0]])
        d, K = np.array([0.5, 1.5]), 96000.0
        res = symfold._eval_dk_mats(A, bu, bdc, U, Q, Nv, Ni, d, K)
        self.assertIsNotNone(res)
        Pu, Pdc, PU, Km, DN, SN, X_N = res
        Ai = np.linalg.inv(A)
        np.testing.assert_allclose(Pu, Nv @ (Ai @ bu), atol=1e-13)
        np.testing.assert_allclose(Pdc, Nv @ (Ai @ bdc), atol=1e-13)
        np.testing.assert_allclose(PU, Nv @ (Ai @ U), atol=1e-13)
        np.testing.assert_allclose(X_N, Ai @ Ni, atol=1e-13)
        np.testing.assert_allclose(Km, Nv @ (Ai @ Ni), atol=1e-13)
        np.testing.assert_allclose(DN, d @ (Ai @ Ni), atol=1e-13)
        np.testing.assert_allclose(SN, 2.0 * K * (Q @ (Ai @ Ni)), atol=1e-9)

    def test_finite_without_states_ns_zero(self):
        A = np.diag([2.0, 4.0])
        res = symfold._eval_dk_mats(
            A, np.array([1.0, 2.0]), np.zeros(2),
            np.zeros((2, 0)), np.zeros((0, 2)),
            np.eye(2), np.eye(2), np.array([1.0, -1.0]), 0.0,
        )
        Pu, _, PU, Km, DN, SN, X_N = res
        self.assertEqual(PU.shape, (2, 0))
        self.assertEqual(SN.shape, (0, 2))
        np.testing.assert_allclose(Pu, [0.5, 0.5])
        np.testing.assert_allclose(Km, np.diag([0.5, 0.25]))
        np.testing.assert_allclose(DN, [0.5, -0.25])
        np.testing.assert_allclose(X_N, np.diag([0.5, 0.25]))

    def test_non_finite_returns_none(self):
        A_ok, bu_ok, bdc_ok = np.eye(2), np.array([1.0, 0.0]), np.array([0.0, 1.0])
        U_ok, Q_ok, Nv, Ni_ok, d = np.array([[1.0], [0.0]]), np.array([[1.0, 0.0]]), np.eye(2), np.eye(2), np.ones(2)
        cases = [
            ('nan_A', np.array([[np.nan, 0.0], [0.0, 1.0]]), bu_ok, bdc_ok, Ni_ok),
            ('nan_bu', A_ok, np.array([np.nan, 0.0]), bdc_ok, Ni_ok),
            ('inf_bdc', A_ok, bu_ok, np.array([np.inf, 0.0]), Ni_ok),
            ('inf_Ni', A_ok, bu_ok, bdc_ok, np.array([[np.inf, 0.0], [0.0, 1.0]])),
        ]
        for label, A, bu, bdc, Ni in cases:
            with self.subTest(label=label):
                self.assertIsNone(symfold._eval_dk_mats(A, bu, bdc, U_ok, Q_ok, Nv, Ni, d, 1.0))

    def test_singular_matrix_raises_linalg_error(self):
        with self.assertRaises(np.linalg.LinAlgError):
            symfold._eval_dk_mats(
                np.zeros((2, 2)), np.ones(2), np.zeros(2),
                np.zeros((2, 0)), np.zeros((0, 2)),
                np.eye(2), np.eye(2), np.ones(2), 0.0,
            )


@unittest.skipIf(np is None, 'numpy not installed')
class TestPairAndGroupSymmetry(unittest.TestCase):
    def test_pair_symmetric_happy_paths(self):
        self.assertTrue(symfold._pair_symmetric_on_mats([0], [1], [2], _pair_mats(ns=2, with_ext=True)))
        self.assertTrue(symfold._pair_symmetric_on_mats([0], [1], [], _pair_mats(ns=0, with_ext=False)))

    def test_pair_symmetric_rejects_every_asymmetry_channel(self):
        def mut(idx, fn):
            mats = list(_pair_mats(ns=2, with_ext=True))
            arr = mats[idx].copy()
            fn(arr)
            mats[idx] = arr
            return tuple(mats)

        cases = [
            ('Pu', mut(0, lambda a: a.__setitem__(1, a[1] + 2e-11))),
            ('Pdc', mut(1, lambda a: a.__setitem__(1, a[1] - 2e-11))),
            ('PU', mut(2, lambda a: a.__setitem__((1, 0), a[1, 0] + 2e-11))),
            ('Km_self', mut(3, lambda a: a.__setitem__((1, 1), a[1, 1] + 1e-8))),
            ('Km_cross', mut(3, lambda a: a.__setitem__((0, 1), a[0, 1] + 1e-8))),
            ('Km_ext_row', mut(3, lambda a: a.__setitem__((0, 2), a[0, 2] + 1e-8))),
            ('Km_ext_col', mut(3, lambda a: a.__setitem__((2, 1), a[2, 1] + 1e-8))),
            ('DN', mut(4, lambda a: a.__setitem__(1, a[1] + 2e-11))),
            ('SN', mut(5, lambda a: a.__setitem__((1, 0), a[1, 0] + 2e-11))),
        ]
        for label, mats in cases:
            with self.subTest(channel=label):
                self.assertFalse(symfold._pair_symmetric_on_mats([0], [1], [2], mats))

    def test_pair_symmetric_relative_scale_tolerance(self):
        mats = list(_pair_mats(ns=0, with_ext=False))
        mats[3] = np.array([[1e6, 0.0], [0.0, 1e6 + 5e-4]], dtype=float)
        self.assertTrue(symfold._pair_symmetric_on_mats([0], [1], [], tuple(mats)))
        mats[3] = np.array([[1e6, 0.0], [0.0, 1e6 + 2e-3]], dtype=float)
        self.assertFalse(symfold._pair_symmetric_on_mats([0], [1], [], tuple(mats)))

    def test_smw_pot_vec_symmetric(self):
        A = np.array([[2.0, 0.0, -0.5], [0.0, 2.0, -0.5], [-0.5, -0.5, 3.0]])
        Nv = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
        X_N = np.linalg.solve(A, np.array([[1.0, 0.0], [0.0, 1.0], [0.0, 0.0]]))
        self.assertTrue(symfold._smw_pot_vec_symmetric(A, Nv, X_N, [], [0], [1]))
        self.assertTrue(symfold._smw_pot_vec_symmetric(A, Nv, X_N, [(2, -1, 10000.0, 0, 0)], [0], [1]))
        self.assertFalse(symfold._smw_pot_vec_symmetric(A, Nv, X_N, [(0, -1, 10000.0, 0, 0)], [0], [1]))
        ganged = [(0, -1, 10000.0, 0, 0), (1, -1, 10000.0, 0, 0)]
        self.assertTrue(symfold._smw_pot_vec_symmetric(A, Nv, X_N, ganged, [0], [1]))
        A_nan = A.copy()
        A_nan[2, 2] = np.nan
        self.assertFalse(symfold._smw_pot_vec_symmetric(A_nan, Nv, X_N, [(2, -1, 10000.0, 0, 0)], [0], [1]))
        X_asym = np.array([[1.0, 0.0], [0.0, 1.0], [0.5, 0.0]])
        self.assertFalse(symfold._smw_pot_vec_symmetric(A, Nv, X_asym, [(2, -1, 10000.0, 0, 0)], [0], [1]))

    def test_group_exact_on_mats_singleton_and_triple(self):
        self.assertTrue(symfold._group_exact_on_mats([[0]], [], _pair_mats(ns=0, with_ext=False)))
        Km3 = np.array([[2.0, 0.5, 0.5], [0.5, 2.0, 0.5], [0.5, 0.5, 2.0]], dtype=float)
        m3 = (np.ones(3), np.zeros(3), np.zeros((3, 0)), Km3, np.ones(3), np.zeros((0, 3)), np.zeros((3, 3)))
        self.assertTrue(symfold._group_exact_on_mats([[0], [1], [2]], [], m3))
        Km3_bad = Km3.copy()
        Km3_bad[2, 2] = 2.1
        m3_bad = (np.ones(3), np.zeros(3), np.zeros((3, 0)), Km3_bad, np.ones(3), np.zeros((0, 3)), np.zeros((3, 3)))
        self.assertFalse(symfold._group_exact_on_mats([[0], [1], [2]], [], m3_bad))


@unittest.skipIf(np is None, 'numpy not installed')
class TestFoldParallelSymmetry(unittest.TestCase):
    def _two_diodes(self, kind='D', g_diag=(2.0, 2.0), p1=None, p2=None):
        p1 = {'IS': 1e-14, 'N': 1.0} if p1 is None else p1
        p2 = dict(p1) if p2 is None else p2
        devs = [
            {'ref': 'D1', 'kind': kind, 'pol': 1, 'k': 0, 'p': p1},
            {'ref': 'D2', 'kind': kind, 'pol': 1, 'k': 1, 'p': p2},
        ]
        G = np.array([[g_diag[0], -0.25], [-0.25, g_diag[1]]], dtype=float)
        return _fold_S(G, devs, np.eye(2), np.eye(2), bu=np.array([1.0, 1.0]), d=np.array([0.5, 0.5]))

    def test_folds_symmetric_diodes_without_mutating_input(self):
        S = self._two_diodes()
        S_out, notes = symfold.fold_parallel_symmetry(S, {}, [], [])
        self.assertEqual(notes, ['D1+D2 -> D1 (nv 2->1)'])
        self.assertEqual(S_out['model'].Nv.shape, (1, 2))
        self.assertEqual(S_out['model'].Ni.shape, (2, 1))
        np.testing.assert_array_equal(S_out['model'].Ni[:, 0], [1.0, 1.0])
        self.assertEqual(len(S_out['devs']), 1)
        self.assertEqual(len(S['devs']), 2)
        self.assertEqual(S['model'].Nv.shape, (2, 2))

    def test_fail_closed_single_nonfoldable_and_mismatch(self):
        S1 = self._two_diodes()
        S1['devs'] = S1['devs'][:1]
        self.assertEqual(symfold.fold_parallel_symmetry(S1, {}, [], []), (S1, []))
        Sc = self._two_diodes(kind='CORE')
        self.assertEqual(symfold.fold_parallel_symmetry(Sc, {}, [], []), (Sc, []))
        Sm = self._two_diodes(p2={'IS': 2e-14, 'N': 1.0})
        self.assertEqual(symfold.fold_parallel_symmetry(Sm, {}, [], []), (Sm, []))

    def test_fail_closed_asymmetric_nan_and_singular_G(self):
        Sa = self._two_diodes(g_diag=(2.0, 2.5))
        self.assertEqual(symfold.fold_parallel_symmetry(Sa, {}, [], []), (Sa, []))
        Sn = self._two_diodes()
        Sn['m']['G'][0, 0] = np.nan
        self.assertEqual(symfold.fold_parallel_symmetry(Sn, {}, [], []), (Sn, []))
        Ss = self._two_diodes()
        Ss['m']['G'] = np.zeros((2, 2), dtype=float)
        self.assertEqual(symfold.fold_parallel_symmetry(Ss, {}, [], []), (Ss, []))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
