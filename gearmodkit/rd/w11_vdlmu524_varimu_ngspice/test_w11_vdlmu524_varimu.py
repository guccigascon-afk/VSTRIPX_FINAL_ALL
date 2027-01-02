#!/usr/bin/env python3
"""Stdlib unittest suite for VDLMU524 ECC189 Vari-Mu Push-Pull ngspice parity bench.

Verifies gearmodkit/rd/w11_vdlmu524_varimu_ngspice/vdlmu524_varimu.lib synced to the
promoted real ECC189 card in gearmodkit/kit/models/vdlmu524_varimu.lib (Philips PCC189 fit).
"""
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bench_vdlmu524_varimu as bench  # noqa: E402


class TestVDLMU524VarimuNgspice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dc = bench.run_dc_parity()
        cls.ac = bench.run_ac_gr_sweep()
        cls.fft_matched = bench.run_transient_fft(scale1=1.0, scale2=1.0)
        cls.fft_mismatched = bench.run_transient_fft(scale1=1.0, scale2=1.15)

    def test_ecc189_promoted_params(self):
        p = bench.VDLMU524_DEFAULT
        self.assertEqual((p.mu1, p.ex1, p.kg1_1, p.kp1, p.kvb1), (79.756, 1.0, 71.07, 124.79, 241.775))
        self.assertEqual((p.mu2, p.ex2, p.kg1_2, p.kp2, p.kvb2), (12.0107, 1.40896, 7737.81, 48.546, 991.943))
        self.assertEqual((p.gg, p.xi, p.cg), (6.177e-4, 1.314, 9.901))

    def test_dc_plate_current_parity_2koren(self):
        self.assertEqual(self.dc["n_points"], 30)
        self.assertLessEqual(self.dc["max_ip_rel_err"], 1e-6)
        self.assertLessEqual(self.dc["max_ip_abs_err"], 1e-9)
        self.assertLessEqual(self.dc["max_ig_abs_err"], 1e-12)

    def test_ac_gr_sweep_monotonic_and_ss072_calibration(self):
        ac = self.ac
        self.assertAlmostEqual(ac["bplus_v"], 46.5, places=3)
        self.assertGreater(ac["vp1_idle_v"], 10.0)
        self.assertAlmostEqual(ac["vp1_idle_v"], ac["vp2_idle_v"], places=4)
        self.assertGreater(ac["gain_ref_lin"], 1.0)
        self.assertTrue(ac["monotonic"])
        self.assertLessEqual(ac["gr_min_db"], -15.0)
        self.assertIsNotNone(ac["vg_3db_v"])
        self.assertIsNotNone(ac["vg_6db_v"])
        # Monotonic negative-going control voltage: Vg_6dB more negative than Vg_3dB
        self.assertLess(ac["vg_6db_v"], ac["vg_3db_v"])
        self.assertTrue(-5.0 < ac["vg_3db_v"] < -0.5)
        self.assertTrue(-6.0 < ac["vg_6db_v"] < -0.5)

    def test_balanced_push_pull_h2_cancellation(self):
        fm = self.fft_matched
        fu = self.fft_mismatched
        self.assertGreater(fm["h1_peak_v"], 1.0)
        self.assertGreaterEqual(fm["h2_below_h3_db"], 40.0)
        # Under 15% triode-pair mismatch, H2 must jump sharply vs matched pair
        self.assertGreater(fu["h2_rel_h1_db"] - fm["h2_rel_h1_db"], 30.0)
        self.assertLess(fu["h2_below_h3_db"], 40.0)

    def test_mutation_mismatch_triode_pair_killed(self):
        mut = bench.run_transient_fft(scale1=1.0, scale2=1.25)
        self.assertFalse(
            mut["h2_below_h3_db"] >= 40.0,
            f"mismatch_triode_pair survived: H2_below_H3={mut['h2_below_h3_db']:.2f} dB",
        )

    def test_mutation_invert_vg_sign_killed(self):
        mut = bench.run_dc_parity(invert_vg_sign=True)
        self.assertFalse(
            mut["max_ip_rel_err"] <= 1e-6,
            f"invert_vg_sign survived: max_ip_rel_err={mut['max_ip_rel_err']:.3e}",
        )

    def test_mutation_zero_b_plus_killed(self):
        mut = bench.run_ac_gr_sweep(bplus=0.0)
        self.assertFalse(
            mut["gain_ref_lin"] > 1.0 and mut["gr_min_db"] <= -15.0 and math.isfinite(mut["gain_ref_db"]),
            f"zero_b_plus survived: gain_ref={mut['gain_ref_lin']:.3e}, gr_min={mut['gr_min_db']:.2f} dB",
        )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
