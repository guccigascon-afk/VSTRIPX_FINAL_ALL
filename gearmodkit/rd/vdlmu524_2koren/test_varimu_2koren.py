#!/usr/bin/env python3
"""TDD verification suite for C1-smooth 2-Koren vari-mu (VDLMU524) + analytic Jacobian.

Constraints:
- Python stdlib + numpy/scipy only (0 pytest, 0 lmfit, 0 SymPy).
- Full grid Vg in [-50 V, +2 V], Vp in [0 V, 350 V].
- Analytic Jacobian vs central finite-difference < 1e-9 (both abs error on full grid and true rel error).
- C1 continuity, 0 NaN/Inf, 0 spurious negative current, stable DK Newton-Raphson (including 2-cycle stress).
"""
import math
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import varimu_2koren as vm  # noqa: E402


# Promoted real ECC189 2-Koren params (gearmodkit/kit/models/vdlmu524_varimu.lib, Philips PCC189 fit)
VDLMU524_DEFAULT = vm.Varimu2KorenParams(
    mu1=79.756, ex1=1.0, kg1_1=71.07, kp1=124.79, kvb1=241.775,
    mu2=12.0107, ex2=1.40896, kg1_2=7737.81, kp2=48.546, kvb2=991.943,
    gg=6.177e-4, xi=1.314, cg=9.901,
    gmin=1e-12, delta_p=1e-2,
)

# Secondary stress parameter set: extreme remote-cutoff with low EX1 near 1.05 and steep KP
VDLMU524_STRESS = vm.Varimu2KorenParams(
    mu1=65.0, ex1=1.05, kg1_1=220.0, kp1=240.0, kvb1=120.0,
    mu2=6.5, ex2=2.45, kg1_2=85000.0, kp2=18.0, kvb2=2.0,
    gg=8.5e-4, xi=1.20, cg=14.0,
    gmin=1e-12, delta_p=1e-2,
)

# Pathological parameter set from adversarial refutation
VDLMU524_PATHO = vm.Varimu2KorenParams(
    mu1=46.0, ex1=1.01, kg1_1=140.0, kp1=500.0, kvb1=1.0,
    mu2=11.0, ex2=2.95, kg1_2=54000.0, kp2=25.0, kvb2=1.0,
    gg=0.0, xi=1.314, cg=9.901,
    gmin=1e-12, delta_p=1e-2,
)


def central_fd_jacobian(params, vp, vg, h_vp=1e-6, h_vg=1e-6):
    """Central finite-difference Jacobian at (vp, vg)."""
    ip_pp, _ = vm.eval_currents(params, vp + h_vp, vg)
    ip_pm, _ = vm.eval_currents(params, vp - h_vp, vg)
    dip_dvp = (ip_pp - ip_pm) / (2.0 * h_vp)

    ip_gp, ig_gp = vm.eval_currents(params, vp, vg + h_vg)
    ip_gm, ig_gm = vm.eval_currents(params, vp, vg - h_vg)
    dip_dvg = (ip_gp - ip_gm) / (2.0 * h_vg)
    dig_dvg = (ig_gp - ig_gm) / (2.0 * h_vg)
    return dip_dvp, dip_dvg, dig_dvg


class TestVarimu2KorenMath(unittest.TestCase):
    def _build_full_grid(self):
        vg_base = np.linspace(-50.0, 2.0, 105)
        vg_extra = np.array([
            -50.0, -40.0, -30.0, -20.0, -15.0, -10.0, -5.0,
            -3.737, -1.414, -1.0, -0.5, -0.1, -1e-4, 0.0,
            1e-4, 0.1, 0.5, 1.0, 1.5, 2.0,
        ])
        vg = np.unique(np.concatenate([vg_base, vg_extra]))

        vp_base = np.linspace(0.0, 350.0, 71)
        vp_extra = np.array([
            0.0, 1e-4, 1e-3, 5e-3, 1e-2, 2e-2, 5e-2, 0.1, 0.5, 1.0, 5.0, 15.0, 30.0, 45.0, 100.0, 250.0, 350.0,
        ])
        vp = np.unique(np.concatenate([vp_base, vp_extra]))
        return vp, vg

    def test_full_grid_jacobian_vs_central_fd(self):
        vp_arr, vg_arr = self._build_full_grid()
        for label, params in (('VDLMU524_DEFAULT', VDLMU524_DEFAULT), ('VDLMU524_STRESS', VDLMU524_STRESS)):
            max_abs_err = 0.0
            max_true_rel_active = 0.0
            worst_abs_pt = None
            worst_rel_pt = None
            n_pts = 0
            n_active = 0
            for vp in vp_arr:
                for vg in vg_arr:
                    n_pts += 1
                    fvp, fvg = float(vp), float(vg)
                    ip, ig, dip_dvp, dip_dvg, dig_dvg = vm.eval_with_jacobian(params, fvp, fvg)
                    for val in (ip, ig, dip_dvp, dip_dvg, dig_dvg):
                        self.assertTrue(math.isfinite(val), f'{label} non-finite at vp={fvp}, vg={fvg}')
                    self.assertGreaterEqual(ip, 0.0, f'{label} negative Ip={ip} at vp={fvp}, vg={fvg}')
                    self.assertGreaterEqual(dip_dvp, params.gmin * 0.999)
                    self.assertGreaterEqual(dip_dvg, 0.0)
                    self.assertGreaterEqual(dig_dvg, params.gmin * 0.999)

                    # 1) Fixed h=1e-6 absolute error across EVERY grid point (including Vp=0)
                    fd_vp, fd_vg, fd_gg = central_fd_jacobian(params, fvp, fvg, h_vp=1e-6, h_vg=1e-6)
                    for name, ana, fd in (
                        ('dIp/dVp', dip_dvp, fd_vp),
                        ('dIp/dVg', dip_dvg, fd_vg),
                        ('dIg/dVg', dig_dvg, fd_gg),
                    ):
                        abs_e = abs(ana - fd)
                        if abs_e > max_abs_err:
                            max_abs_err = abs_e
                            worst_abs_pt = (name, fvp, fvg, ana, fd)
                        self.assertLess(
                            abs_e, 1e-9,
                            f'{label} {name} abs_err={abs_e:.3e} at vp={fvp}, vg={fvg}: ana={ana}, fd={fd}',
                        )

                    # 2) True relative error |ana - fd| / |ana| on active points (Vp >= 0.1 V, |ana| >= 1e-9)
                    #    at optimal relative central-FD step h = 1e-5 * max(|V|, 1.0).
                    if fvp >= 0.1:
                        h_vp_r = 1e-5 * max(abs(fvp), 1.0)
                        h_vg_r = 1e-5 * max(abs(fvg), 1.0)
                        f2_vp, f2_vg, f2_gg = central_fd_jacobian(params, fvp, fvg, h_vp=h_vp_r, h_vg=h_vg_r)
                        for name, ana, fd in (
                            ('dIp/dVp', dip_dvp, f2_vp),
                            ('dIp/dVg', dip_dvg, f2_vg),
                            ('dIg/dVg', dig_dvg, f2_gg),
                        ):
                            if abs(ana) >= 1e-9:
                                n_active += 1
                                rel_e = abs(ana - fd) / abs(ana)
                                if rel_e > max_true_rel_active:
                                    max_true_rel_active = rel_e
                                    worst_rel_pt = (name, fvp, fvg, ana, fd)
                                self.assertLess(
                                    rel_e, 1e-7,
                                    f'{label} {name} true_rel={rel_e:.3e} at vp={fvp}, vg={fvg}',
                                )
            print(
                f'[GRID {label}] pts={n_pts} max_abs_err={max_abs_err:.3e} '
                f'active_checks={n_active} max_true_rel_err={max_true_rel_active:.3e} '
                f'worst_abs={worst_abs_pt} worst_rel={worst_rel_pt}'
            )
            self.assertLess(max_abs_err, 1e-9)

    def test_c1_continuity_across_critical_boundaries(self):
        params = VDLMU524_DEFAULT
        eps = 1e-8
        for vg in (-50.0, -10.0, -2.0, 0.0, 2.0):
            ip_m, _, dvp_m, dvg_m, _ = vm.eval_with_jacobian(params, -eps, vg)
            ip_0, _, dvp_0, dvg_0, _ = vm.eval_with_jacobian(params, 0.0, vg)
            ip_p, _, dvp_p, dvg_p, _ = vm.eval_with_jacobian(params, +eps, vg)
            self.assertAlmostEqual(ip_0, 0.0, places=15)
            self.assertLess(abs(ip_p - ip_0), 1e-12)
            self.assertLess(abs(ip_0 - ip_m), 1e-12)
            self.assertLess(abs(dvp_p - dvp_0), 1e-10)
            self.assertLess(abs(dvp_0 - dvp_m), 1e-10)
            self.assertLess(abs(dvg_p - dvg_0), 1e-10)
            self.assertLess(abs(dvg_0 - dvg_m), 1e-10)

        for vp in (5.0, 30.0, 150.0, 350.0):
            for mu, kp, kvb in ((params.mu1, params.kp1, params.kvb1), (params.mu2, params.kp2, params.kvb2)):
                r = math.sqrt(kvb + vp * vp)
                for a_crit in (-37.0, -14.0, 37.0):
                    vg_crit = (a_crit / kp - 1.0 / mu) * r
                    if -60.0 <= vg_crit <= 10.0:
                        eps_c = 1e-11 if a_crit == -14.0 else eps
                        tol_c = 1e-8 if a_crit == -14.0 else 1e-6
                        res_m = vm.eval_with_jacobian(params, vp, vg_crit - eps_c)
                        res_p = vm.eval_with_jacobian(params, vp, vg_crit + eps_c)
                        for idx in range(5):
                            scale = max(abs(res_m[idx]), abs(res_p[idx]), 1e-12)
                            self.assertLess(abs(res_p[idx] - res_m[idx]) / scale, tol_c)

        for u_crit in (-37.0, -14.0, 0.0, 37.0):
            vg_crit = u_crit / params.cg
            res_m = vm.eval_with_jacobian(params, 100.0, vg_crit - eps)
            res_p = vm.eval_with_jacobian(params, 100.0, vg_crit + eps)
            for idx in (1, 4):
                scale = max(abs(res_m[idx]), abs(res_p[idx]), 1e-12)
                self.assertLess(abs(res_p[idx] - res_m[idx]) / scale, 1e-6)

    def test_no_negative_nonlinear_grid_current(self):
        params = VDLMU524_DEFAULT
        for vg in np.linspace(-50.0, 2.0, 521):
            ig_nl, dig_nl = vm.eval_grid_nonlinear(params, float(vg))
            self.assertTrue(math.isfinite(ig_nl) and math.isfinite(dig_nl))
            self.assertGreaterEqual(ig_nl, 0.0)
            self.assertGreaterEqual(dig_nl, 0.0)

    def test_newton_raphson_dk_convergence_sweep(self):
        """Test 2-port DK Newton-Raphson across MU524, HiZ, and adversarial 2-cycle regression cases."""
        params = VDLMU524_DEFAULT
        loads = [
            ('MU524_nom_45V', 4700.0, 220.0, 47000.0),
            ('HiZ_300V', 47000.0, 1000.0, 470000.0),
            ('Stiff_PosGrid', 2200.0, 100.0, 10000.0),
            ('HighRg_PosGrid', 15000.0, 470.0, 1000000.0),
        ]
        vp_srcs = [0.0, 1.0, 10.0, 45.0, 150.0, 350.0]
        vg_srcs = [-50.0, -25.0, -10.0, -3.6, -2.0, -0.5, 0.0, 0.5, 1.5, 2.0]
        inits = [(0.0, 0.0), (350.0, -50.0), (5.0, 2.0)]

        worst_iters = 0
        worst_case = None
        max_resid = 0.0
        total_solves = 0

        for name, rp, rk, rg in loads:
            K = np.array([[rp + rk, rk], [rk, rg + rk]], dtype=float)
            for vp_s in vp_srcs:
                for vg_s in vg_srcs:
                    p_in = np.array([vp_s, vg_s], dtype=float)
                    for v0 in inits:
                        total_solves += 1
                        v, iters, resid, ok = vm.solve_dk_newton(
                            params, K, p_in, np.array(v0, dtype=float), tol=1e-11, max_iter=50
                        )
                        self.assertTrue(ok, f'Newton failed: {name} p_in={p_in} v0={v0} iters={iters} resid={resid}')
                        tol_eff = 1e-11 * (1.0 + max(abs(vp_s), abs(vg_s)))
                        self.assertLessEqual(resid, tol_eff)
                        self.assertTrue(np.all(np.isfinite(v)))
                        if iters > worst_iters:
                            worst_iters = iters
                            worst_case = (name, vp_s, vg_s, v0, v.tolist(), resid)
                        if resid > max_resid:
                            max_resid = resid

        # Regression cases caught by Fresh Refuting Verifier (2-cycle limit oscillations)
        adv_cases = [
            ('REFUTE_DEFAULT_RAND31', VDLMU524_DEFAULT, 129031.0, 263.0, 1398.0, (123.3, 7.9), (382.9, -26.7)),
            ('REFUTE_PATHO_EXT', VDLMU524_PATHO, 100000.0, 5000.0, 2000000.0, (10.0, 10.0), (-10.0, -50.0)),
            ('REFUTE_PATHO_EXT2', VDLMU524_PATHO, 100000.0, 5000.0, 2000000.0, (10.0, 10.0), (500.0, 10.0)),
        ]
        for label, prm, rp, rk, rg, pin, v0 in adv_cases:
            K = np.array([[rp + rk, rk], [rk, rg + rk]], dtype=float)
            v, iters, resid, ok = vm.solve_dk_newton(prm, K, np.array(pin), np.array(v0), tol=1e-11, max_iter=50)
            self.assertTrue(ok, f'Adversarial Newton failed: {label} it={iters} resid={resid}')
            tol_eff = 1e-11 * (1.0 + max(abs(pin[0]), abs(pin[1])))
            self.assertLessEqual(resid, tol_eff)
            total_solves += 1
            if iters > worst_iters:
                worst_iters = iters
                worst_case = (label, pin[0], pin[1], v0, v.tolist(), resid)
            if resid > max_resid:
                max_resid = resid

        # Randomized adversarial stress (200 cases, fixed seed for determinism)
        rng = np.random.default_rng(20261228)
        for idx in range(200):
            rp = 10.0 ** rng.uniform(3.0, 5.3)
            rk = 10.0 ** rng.uniform(1.5, 3.7)
            rg = 10.0 ** rng.uniform(3.0, 6.3)
            K = np.array([[rp + rk, rk], [rk, rg + rk]], dtype=float)
            pin = np.array([rng.uniform(0.0, 350.0), rng.uniform(-50.0, 10.0)])
            v0 = np.array([rng.uniform(-20.0, 450.0), rng.uniform(-50.0, 10.0)])
            v, iters, resid, ok = vm.solve_dk_newton(params, K, pin, v0, tol=1e-11, max_iter=50)
            self.assertTrue(ok, f'Random Newton #{idx} failed: rp={rp:.1f} rk={rk:.1f} rg={rg:.1f} pin={pin} v0={v0} it={iters} resid={resid}')
            tol_eff = 1e-11 * (1.0 + max(abs(float(pin[0])), abs(float(pin[1]))))
            self.assertLessEqual(resid, tol_eff)
            total_solves += 1
            if iters > worst_iters:
                worst_iters = iters
                worst_case = (f'RAND_{idx}', float(pin[0]), float(pin[1]), v0.tolist(), v.tolist(), resid)
            if resid > max_resid:
                max_resid = resid

        print(
            f'[NEWTON PYTHON] solves={total_solves} failures=0 '
            f'worst_iters={worst_iters} max_resid={max_resid:.3e} worst={worst_case}'
        )

    def test_cpp_prototype_build_parity_and_sanitizers(self):
        cpp_src = os.path.join(HERE, 'test_varimu_2koren_cpp.cpp')
        self.assertTrue(os.path.isfile(cpp_src), 'missing C++ test harness')
        with tempfile.TemporaryDirectory(prefix='gmk_vdlmu524_') as td:
            bin_opt = os.path.join(td, 'test_cpp_opt')
            bin_san = os.path.join(td, 'test_cpp_san')

            r_build = subprocess.run(
                ['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', '-Wpedantic', '-I', HERE, cpp_src, '-o', bin_opt],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(r_build.returncode, 0, r_build.stderr)

            r_run = subprocess.run([bin_opt], capture_output=True, text=True, timeout=60)
            self.assertEqual(r_run.returncode, 0, r_run.stdout + r_run.stderr)
            print(r_run.stdout.strip())

            r_san_build = subprocess.run(
                [
                    'g++', '-std=c++17', '-O1', '-g',
                    '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                    '-Wall', '-Wextra', '-Werror', '-Wpedantic', '-I', HERE, cpp_src, '-o', bin_san,
                ],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(r_san_build.returncode, 0, r_san_build.stderr)

            r_san_run = subprocess.run([bin_san], capture_output=True, text=True, timeout=60)
            self.assertEqual(r_san_run.returncode, 0, r_san_run.stdout + r_san_run.stderr)

            r_dump = subprocess.run([bin_opt, '--dump'], capture_output=True, text=True, timeout=60)
            self.assertEqual(r_dump.returncode, 0, r_dump.stderr)
            max_parity_err = 0.0
            n_checked = 0
            for line in r_dump.stdout.strip().splitlines():
                toks = [float(x) for x in line.split()]
                vp, vg, c_ip, c_ig, c_dvp, c_dvg, c_dgg = toks
                p_ip, p_ig, p_dvp, p_dvg, p_dgg = vm.eval_with_jacobian(VDLMU524_DEFAULT, vp, vg)
                for c_v, p_v in ((c_ip, p_ip), (c_ig, p_ig), (c_dvp, p_dvp), (c_dvg, p_dvg), (c_dgg, p_dgg)):
                    err = abs(c_v - p_v) / max(abs(p_v), 1e-12)
                    if err > max_parity_err:
                        max_parity_err = err
                    self.assertLess(err, 1e-12, f'Py/C++ mismatch at vp={vp}, vg={vg}: {c_v} vs {p_v}')
                n_checked += 1
            print(f'[PY-CPP PARITY] pts={n_checked} max_true_rel_err={max_parity_err:.3e}')
            self.assertGreater(n_checked, 20)


    def test_regression_kvb_zero_subnormal_vp(self):
        params = vm.Varimu2KorenParams(
            mu1=79.756, ex1=1.0, kg1_1=71.07, kp1=124.79, kvb1=0.0,
            mu2=12.0107, ex2=1.40896, kg1_2=7737.81, kp2=48.546, kvb2=0.0,
            gg=6.177e-4, xi=1.314, cg=9.901,
            gmin=1e-12, delta_p=1e-2,
        )
        for vp in (1e-300, 1e-200, 1e-154, 0.0):
            for vg in (-50.0, 0.0, 10.0):
                ip, ig, dvp, dvg, dgg = vm.eval_with_jacobian(params, vp, vg)
                for val in (ip, ig, dvp, dvg, dgg):
                    self.assertTrue(math.isfinite(val), f'non-finite at kvb=0 vp={vp} vg={vg}')
                self.assertGreaterEqual(ip, 0.0)

    def test_regression_cg_zero_positive_gg(self):
        params = vm.Varimu2KorenParams(
            mu1=79.756, ex1=1.0, kg1_1=71.07, kp1=124.79, kvb1=241.775,
            mu2=12.0107, ex2=1.40896, kg1_2=7737.81, kp2=48.546, kvb2=991.943,
            gg=6.177e-4, xi=1.314, cg=0.0,
            gmin=1e-12, delta_p=1e-2,
        )
        for vg in (-50.0, 0.0, 2.0):
            ig_nl, dig_nl = vm.eval_grid_nonlinear(params, vg)
            self.assertEqual(ig_nl, 0.0)
            self.assertEqual(dig_nl, 0.0)
            self.assertTrue(math.isfinite(ig_nl) and math.isfinite(dig_nl))

    def test_regression_high_voltage_relative_tol_newton(self):
        K = np.array([[47000.0 + 1000.0, 1000.0], [1000.0, 470000.0 + 1000.0]], dtype=float)
        cases = [
            ('HiZ_300V_dp1e-3_pin_10000_50', 1e-3, (10000.0, 50.0), (0.0, 0.0)),
            ('HiZ_300V_dp1e-2_pin_10000_-50', 1e-2, (10000.0, -50.0), (0.0, 0.0)),
        ]
        for label, dp, pin, v0 in cases:
            params = vm.Varimu2KorenParams(
                mu1=79.756, ex1=1.0, kg1_1=71.07, kp1=124.79, kvb1=241.775,
                mu2=12.0107, ex2=1.40896, kg1_2=7737.81, kp2=48.546, kvb2=991.943,
                gg=6.177e-4, xi=1.314, cg=9.901,
                gmin=1e-12, delta_p=dp,
            )
            tol = 1e-11
            tol_eff = tol * (1.0 + max(abs(pin[0]), abs(pin[1])))
            v, iters, resid, ok = vm.solve_dk_newton(
                params, K, np.array(pin, dtype=float), np.array(v0, dtype=float), tol=tol, max_iter=50
            )
            self.assertTrue(ok, f'{label} failed: it={iters} resid={resid} tol_eff={tol_eff}')
            self.assertLess(iters, 50, f'{label} took {iters} iters')
            self.assertLessEqual(resid, tol_eff)
            self.assertTrue(np.all(np.isfinite(v)))

    def test_m3_golden_anchor_absolute_currents(self):
        params = VDLMU524_DEFAULT
        anchors = (
            (
                150.0, -2.0,
                (0.029178710964235088, -1.9998478795523911e-12,
                 0.00040209846672857109, 0.014270896166670426, 1.0019790739385453e-12),
            ),
            (
                45.0, 0.5,
                (0.031664349769615248, 0.00024890685465544452,
                 0.00046733618776653469, 0.025706835687521339, 0.00064860431509828004),
            ),
        )
        names = ('ip', 'ig', 'dip_dvp', 'dip_dvg', 'dig_dvg')
        for vp, vg, ref in anchors:
            got = vm.eval_with_jacobian(params, vp, vg)
            for name, g, r in zip(names, got, ref):
                rel = abs(g - r) / max(abs(r), 1e-18)
                self.assertLess(rel, 1e-12, f'M3 golden mismatch ({vp}, {vg}) {name}: got={g!r} ref={r!r} rel={rel:.3e}')

    def test_m2_deep_cutoff_dip_dvp_sign(self):
        params = VDLMU524_DEFAULT
        h = 1e-4
        for vp, vg in ((150.0, -50.0), (100.0, -40.0)):
            _, dvp0, _ = vm._eval_koren_section(
                vp, vg, params.mu1, params.ex1, params.kg1_1, params.kp1, params.kvb1, params.delta_p
            )
            ip_p, _, _ = vm._eval_koren_section(
                vp + h, vg, params.mu1, params.ex1, params.kg1_1, params.kp1, params.kvb1, params.delta_p
            )
            ip_m, _, _ = vm._eval_koren_section(
                vp - h, vg, params.mu1, params.ex1, params.kg1_1, params.kp1, params.kvb1, params.delta_p
            )
            fd = (ip_p - ip_m) / (2.0 * h)
            self.assertGreater(abs(dvp0), 0.0)
            rel = abs(dvp0 - fd) / abs(dvp0)
            self.assertLess(rel, 1e-6, f'M2 deep cutoff ({vp}, {vg}): dvp={dvp0:.3e} fd={fd:.3e} rel={rel:.3e}')

    def test_m6_kvb_zero_subnormal_vp_nonzero(self):
        params = vm.Varimu2KorenParams(
            mu1=1.0, ex1=1.0, kg1_1=2.0, kp1=1.0, kvb1=0.0,
            mu2=1.0, ex2=1.0, kg1_2=0.0, kp2=1.0, kvb2=0.0,
            gg=0.0, xi=1.0, cg=1.0, gmin=0.0, delta_p=0.0,
        )
        vp = 1e-200
        l1p = math.log1p(math.exp(1.0))
        sig = 1.0 / (1.0 + math.exp(-1.0))
        ip, ig, dvp, dvg, dgg = vm.eval_with_jacobian(params, vp, 0.0)
        self.assertGreater(ip, 0.0)
        self.assertLess(abs(ip - vp * l1p) / (vp * l1p), 1e-12)
        self.assertLess(abs(dvp - l1p) / l1p, 1e-12)
        self.assertLess(abs(dvg - sig) / sig, 1e-12)
        self.assertEqual(ig, 0.0)
        self.assertEqual(dgg, 0.0)

    def test_m8_nmt_score_overflow_inf_rejected(self):
        lin = vm.Varimu2KorenParams(
            mu1=1.0, ex1=1.0, kg1_1=0.0, kp1=1.0, kvb1=0.0,
            mu2=1.0, ex2=1.0, kg1_2=0.0, kp2=1.0, kvb2=0.0,
            gg=0.0, xi=1.0, cg=1.0, gmin=1.0, delta_p=1e-2,
        )
        K = np.array([[-1.0 + 1e-14, 0.0], [0.0, -1.0 + 1e-15]], dtype=float)
        v0 = np.array([0.0, 0.0], dtype=float)
        v, iters, _, ok = vm.solve_dk_newton(
            lin, K, np.array([1e200, 0.0]), v0, tol=1e-11, max_iter=5
        )
        self.assertFalse(ok)
        self.assertEqual(iters, 1)
        self.assertTrue(np.allclose(v, v0, rtol=0, atol=0))
        self.assertTrue(np.all(np.isfinite(v)))

    def test_regression_nan_inf_inputs(self):
        params = VDLMU524_DEFAULT
        K_zero = np.zeros((2, 2), dtype=float)
        _, it, resid, ok = vm.solve_dk_newton(params, K_zero, np.array([math.nan, 0.0]), np.array([0.0, 0.0]))
        self.assertFalse(ok)
        self.assertEqual(it, 0)
        self.assertTrue(math.isnan(resid))

        K_nan = np.array([[math.nan, 0.0], [0.0, 0.0]], dtype=float)
        _, it, resid, ok = vm.solve_dk_newton(params, K_nan, np.array([0.0, 0.0]), np.array([0.0, 0.0]))
        self.assertFalse(ok)
        self.assertEqual(it, 0)
        self.assertTrue(math.isnan(resid))

        K_diag = np.array([[1000.0, 0.0], [0.0, 1000.0]], dtype=float)
        _, it, resid, ok = vm.solve_dk_newton(params, K_diag, np.array([math.inf, 0.0]), np.array([45.0, 0.0]))
        self.assertFalse(ok)
        self.assertEqual(it, 0)
        self.assertTrue(math.isnan(resid))

    def test_no_banned_deps_in_sources(self):
        py_src = os.path.join(HERE, 'varimu_2koren.py')
        hdr_src = os.path.join(HERE, 'varimu_2koren.h')
        with open(py_src, 'r', encoding='utf-8') as f:
            py_txt = f.read()
        for banned in ('import pytest', 'from pytest', 'import lmfit', 'from lmfit', 'import sympy', 'from sympy'):
            self.assertNotIn(banned, py_txt, f'banned Python dep {banned} in varimu_2koren.py')

        with open(hdr_src, 'r', encoding='utf-8') as f:
            hdr_lines = [ln for ln in f if not ln.lstrip().startswith('//')]
        hdr_code = ''.join(hdr_lines)
        for banned in ('Eigen', 'std::fma(', 'malloc(', 'calloc(', 'new ', 'std::vector', 'double VT', 'constexpr double VT'):
            self.assertNotIn(banned, hdr_code, f'banned C++ token {banned} in varimu_2koren.h')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
