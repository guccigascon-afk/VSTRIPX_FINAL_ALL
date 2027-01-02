#!/usr/bin/env python3
"""Unit tests and mutation proofs for W10-T3: LA-2A Complete Signal-Chain Parity Bench.

Stdlib unittest only (zero pytest). Invoked as:
  python3 -I gearmodkit/rd/w10_la2a_chain_ngspice/test_w10_la2a_chain.py gearmodkit/kit/tools/gmk.py
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bench_la2a_chain as bench  # noqa: E402

FORBIDDEN_PATH_TOKENS = ("/home/", "/tmp/", "/working_dir/", "file://")
FORBIDDEN_EXTS = (".wav", ".mp3", ".flac", ".pdf", ".png", ".jpg", ".jpeg", ".zip", ".bin")


class TestW10LA2AChain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nominal = bench.run_all()

    def test_dc_operating_points_physical(self):
        dc = self.nominal["dc_and_fr"]["dc"]
        self.assertAlmostEqual(dc["v(bplus)"], 275.0, places=1)
        # V1A/V1B 12AX7A plate voltages in active region
        self.assertTrue(80.0 < dc["v(v1a_p)"] < 220.0, f"v1a_p={dc['v(v1a_p)']}")
        self.assertTrue(100.0 < dc["v(v1b_p)"] < 240.0, f"v1b_p={dc['v(v1b_p)']}")
        self.assertTrue(0.2 < dc["ia_v1a_ma"] < 2.0)
        self.assertTrue(0.3 < dc["ia_v1b_ma"] < 2.5)
        # V2 12BH7A White Cathode Follower balanced near B+/2
        self.assertTrue(100.0 < dc["v(v2_out)"] < 180.0, f"v2_out={dc['v(v2_out)']}")
        self.assertAlmostEqual(dc["ia_v2a_ma"], dc["ia_v2b_ma"], delta=0.05)
        self.assertTrue(2.0 < dc["ia_v2a_ma"] < 15.0)
        # Sidechain V3 12AX7A and V4 6AQ5A EL-panel driver active
        self.assertTrue(100.0 < dc["v(v3_p)"] < 240.0)
        self.assertTrue(180.0 < dc["v(v4_p)"] < 275.0)
        self.assertTrue(100.0 < dc["v(v4_g2)"] < 260.0)
        self.assertTrue(5.0 < dc["ia_v4_ma"] < 55.0)
        self.assertTrue(0.5 < dc["ig2_v4_ma"] < 10.0)

    def test_frequency_response_flat_within_spec(self):
        dc_fr = self.nominal["dc_and_fr"]
        self.assertTrue(30.0 <= dc_fr["gain_1khz_db"] <= 42.0, f"gain={dc_fr['gain_1khz_db']}")
        # UA LA-2A spec: +/-1 dB 30 Hz - 15 kHz; bench checks 20 Hz - 20 kHz
        self.assertLessEqual(dc_fr["max_abs_dev_db"], 1.0)
        for freq in ("100Hz", "1000Hz", "10000Hz", "20000Hz"):
            self.assertLessEqual(abs(dc_fr["fr_rel_1khz_db"][freq]), 0.25)

    def test_gr_sweep_monotonic_and_deep(self):
        gr = self.nominal["gr_sweep"]
        self.assertTrue(gr["monotonic_decreasing"])
        self.assertAlmostEqual(gr["steps"][0]["gr_db"], 0.0, places=3)
        self.assertLessEqual(gr["max_gr_db"], -20.0)

    def test_thd_1khz_at_plus10dbu(self):
        thd = self.nominal["thd_1khz"]
        self.assertAlmostEqual(thd["out_dbu_1khz"], 10.0, delta=0.5)
        self.assertLess(thd["thd_pct"], 1.0)
        self.assertGreater(thd["thd_pct"], 0.0)

    def test_mutation_invert_r_cell_fails_gr(self):
        mut = bench.measure_gr_sweep(invert_r_cell=True)
        # Inverted R_cell increases resistance instead of attenuating
        self.assertGreater(mut["max_gr_db"], -1.0)

    def test_mutation_short_nfb_shifts_gain(self):
        mut = bench.measure_dc_and_fr(short_nfb=True)
        nom_gain = self.nominal["dc_and_fr"]["gain_1khz_db"]
        # Breaking NFB loop materially increases open-loop gain
        self.assertGreater(abs(mut["gain_1khz_db"] - nom_gain), 5.0)

    def test_mutation_swap_b_plus_polarity_collapses(self):
        mut = bench.measure_dc_and_fr(b_plus_v=-275.0)
        dc = mut["dc"]
        # With negative B+, tubes are cut off and output gain collapses
        self.assertLess(dc["v(v2_out)"], 1.0)
        self.assertLess(mut["gain_1khz_db"], -20.0)

    def test_hygiene_and_no_forbidden_binaries(self):
        files = sorted(os.listdir(HERE))
        for fn in files:
            low = fn.lower()
            for ext in FORBIDDEN_EXTS:
                self.assertFalse(low.endswith(ext), f"Forbidden binary in locked path: {fn}")
        for doc in ("SOURCES.tsv", "FINDINGS.md", "la2a_chain.lib"):
            path = os.path.join(HERE, doc)
            self.assertTrue(os.path.isfile(path), f"Missing deliverable: {doc}")
            with open(path, "r", encoding="utf-8") as fh:
                txt = fh.read()
            for tok in FORBIDDEN_PATH_TOKENS:
                self.assertNotIn(tok, txt, f"Forbidden token {tok!r} found in {doc}")
            # Ensure no hardcoded pytest imports in test file
        with open(os.path.join(HERE, "test_w10_la2a_chain.py"), "r", encoding="utf-8") as fh:
            self_src = fh.read()
        self.assertIsNone(re.search(r"^\s*(?:import|from)\s+pytest\b", self_src, re.MULTILINE))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
