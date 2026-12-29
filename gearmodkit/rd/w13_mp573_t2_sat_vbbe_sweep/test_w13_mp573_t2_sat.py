#!/usr/bin/env python3
"""Stdlib unittest suite for MP573DK T2_SAT & VBBE supply-sag parity bench."""
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bench_w13_mp573_t2_sat as bench  # noqa: E402


class TestMP573T2SatVbbeSweep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sweep = bench.run_sweep()
        cls.mut_no_nl = bench.run_sweep(nl_en=0.0)
        cls.mut_no_sag = bench.run_sweep(r_sup=0.0)
        cls.mut_inv_asym = bench.run_sweep(asym_sign=-1.0)

    def test_live_ngspice_sweep_structure(self):
        rows = self.sweep["rows_1khz"]
        self.assertEqual([r["level_dbu"] for r in rows], [4, 10, 16, 20, 24])
        lf = self.sweep["row_60hz_20dbu"]
        self.assertEqual(lf["freq_hz"], 60.0)
        self.assertEqual(lf["level_dbu"], 20)
        for r in rows + [lf]:
            self.assertTrue(math.isfinite(r["spice_thd_pct"]))
            self.assertTrue(math.isfinite(r["py_thd_pct"]))
            self.assertTrue(math.isfinite(r["spice_h2_dbc"]))
            self.assertTrue(math.isfinite(r["spice_h3_dbc"]))
            self.assertTrue(math.isfinite(r["spice_vbbe_sag_mv"]))
            self.assertTrue(math.isfinite(r["py_vbbe_sag_mv"]))

    def test_parity_error_bounds_1khz_and_60hz(self):
        all_rows = self.sweep["rows_1khz"] + [self.sweep["row_60hz_20dbu"]]
        for r in all_rows:
            tag = f"{r['freq_hz']}Hz +{r['level_dbu']}dBu"
            self.assertLessEqual(
                abs(r["thd_err_pct"]),
                0.05,
                f"{tag}: THD err {r['thd_err_pct']:.4f}% exceeds 0.05%",
            )
            self.assertLessEqual(
                abs(r["h2_err_db"]),
                1.5,
                f"{tag}: H2 err {r['h2_err_db']:.2f} dB exceeds 1.5 dB",
            )
            self.assertLessEqual(
                abs(r["h3_err_db"]),
                1.5,
                f"{tag}: H3 err {r['h3_err_db']:.2f} dB exceeds 1.5 dB",
            )
            self.assertLessEqual(
                abs(r["vbbe_sag_err_mv"]),
                5.0,
                f"{tag}: VBBE sag err {r['vbbe_sag_err_mv']:.2f} mV exceeds 5.0 mV",
            )

    def test_monotonic_saturation_and_sag_trends(self):
        rows = self.sweep["rows_1khz"]
        thds = [r["spice_thd_pct"] for r in rows]
        sags = [r["spice_vbbe_vpp_mv"] for r in rows]
        for i in range(len(rows) - 1):
            self.assertGreater(
                thds[i + 1],
                thds[i],
                f"THD not strictly rising: {thds}",
            )
            self.assertGreater(
                sags[i + 1],
                sags[i],
                f"VBBE ripple not strictly rising: {sags}",
            )
        lf = self.sweep["row_60hz_20dbu"]
        row_1k_20 = [r for r in rows if r["level_dbu"] == 20][0]
        # 60 Hz flux is ~16.7x larger than 1 kHz flux -> stronger LF saturation
        self.assertGreater(lf["spice_thd_pct"], row_1k_20["spice_thd_pct"] * 5.0)
        # Positive DC bias flux L0 > 0 produces even-order H2 dominance at 60 Hz
        self.assertGreater(lf["spice_h2_dbc"], lf["spice_h3_dbc"])

    def test_mutation_disable_t2_sat_killed(self):
        lf_nom = self.sweep["row_60hz_20dbu"]
        lf_mut = self.mut_no_nl["row_60hz_20dbu"]
        self.assertFalse(
            lf_mut["spice_thd_pct"] > 0.05 and lf_mut["spice_thd_pct"] > lf_nom["spice_thd_pct"] * 0.5,
            f"disable_t2_sat survived: THD={lf_mut['spice_thd_pct']:.4f}%",
        )

    def test_mutation_zero_vbbe_sag_impedance_killed(self):
        lf_nom = self.sweep["row_60hz_20dbu"]
        lf_mut = self.mut_no_sag["row_60hz_20dbu"]
        self.assertFalse(
            lf_mut["spice_vbbe_vpp_mv"] > 0.5 and lf_mut["spice_vbbe_vpp_mv"] > lf_nom["spice_vbbe_vpp_mv"] * 0.5,
            f"zero_vbbe_sag survived: vpp={lf_mut['spice_vbbe_vpp_mv']:.3f} mV",
        )

    def test_mutation_invert_asymmetry_killed(self):
        lf_nom = self.sweep["row_60hz_20dbu"]
        lf_mut = self.mut_inv_asym["row_60hz_20dbu"]
        # Inverting L0 flips H2 phase by ~180 deg relative to nominal
        dphi = abs(((lf_mut["spice_h2_phase_deg"] - lf_nom["spice_h2_phase_deg"]) + 180.0) % 360.0 - 180.0)
        self.assertGreater(
            dphi,
            120.0,
            f"invert_asymmetry survived: H2 phase delta={dphi:.2f} deg",
        )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
