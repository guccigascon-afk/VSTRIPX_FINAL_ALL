"""Stdlib unittest suite for W8-T3: LA-2A & EQP-1A live ngspice-39 verification bench."""
import csv
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bench_la2a_eqp1a_ngspice as bench  # noqa: E402

BENCH_PY = os.path.join(HERE, "bench_la2a_eqp1a_ngspice.py")
METRICS_TSV = os.path.join(HERE, "metrics_w8.tsv")
FINDINGS_MD = os.path.join(HERE, "FINDINGS.md")
FORBIDDEN_BIN_EXT = (".pdf", ".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib", ".vst3")
MAX_FILE_BYTES = 55 * 1024


class TestW8La2aEqp1aNgspice(unittest.TestCase):
    # Gate 1: Deliverables, size cap, forbidden binaries, and clean FINDINGS.md literals
    def test_gate1_files_sizes_and_no_forbidden_binaries(self):
        for p in (BENCH_PY, METRICS_TSV, FINDINGS_MD, __file__):
            self.assertTrue(os.path.isfile(p), f"Missing deliverable: {p}")
            self.assertLessEqual(os.path.getsize(p), MAX_FILE_BYTES, f"File exceeds 55 KB: {p}")
        for name in os.listdir(HERE):
            full = os.path.join(HERE, name)
            if os.path.isfile(full):
                self.assertFalse(
                    name.lower().endswith(FORBIDDEN_BIN_EXT),
                    f"Forbidden binary file found: {name}",
                )

    def test_gate1_no_forbidden_literals_in_findings(self):
        forbidden = (
            chr(47) + "tmp" + chr(47),
            chr(47) + "home" + chr(47),
            chr(47) + "working_dir" + chr(47),
            "file" + "://",
            "py" + "test",
        )
        with open(FINDINGS_MD, "r", encoding="utf-8") as fh:
            text = fh.read()
        for tok in forbidden:
            self.assertNotIn(tok, text, f"Forbidden literal found in FINDINGS.md: {tok}")
        self.assertIn("7d5eff601c5f8013d6235c1f8ba6bd0a4320717a", text)
        self.assertIn("ngspice-39", text)

    def test_gate1_metrics_tsv_schema_and_all_pass(self):
        with open(METRICS_TSV, "r", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        self.assertGreaterEqual(len(rows), 20)
        for r in rows:
            self.assertIn(r["status"], ("PASS", "INFO"), f"Non-passing metric row: {r}")

    # Gate 2: Live ngspice verification (EQP-1A passive + makeup, LA-2A T4B)
    def test_gate2_eqp1a_passive_pultec_trick_and_hf_bell(self):
        res = bench.run_eqp1a_passive_bench()
        # Flat passive insertion loss ~ -20 dB
        self.assertGreaterEqual(res["flat_1k_db"], -22.0)
        self.assertLessEqual(res["flat_1k_db"], -18.0)
        self.assertLessEqual(res["flat_ripple_db"], 0.5)
        # Standalone LF boost & LF cut
        self.assertGreaterEqual(res["lf_boost_40hz_rel_db"], 8.0)
        self.assertLessEqual(res["lf_cut_40hz_rel_db"], -8.0)
        # Simultaneous LF boost + cut ("Pultec trick"): low-mid dip + bass bump above dip
        self.assertLessEqual(res["pultec_trick_dip_rel_db"], -1.5)
        self.assertGreaterEqual(res["pultec_trick_bump_above_dip_db"], 2.0)
        # HF bell peak around 5 kHz + bandwidth control (sharp narrower than broad)
        self.assertGreaterEqual(res["hf_boost_sharp_peak_rel_db"], 8.0)
        self.assertGreaterEqual(res["hf_boost_sharp_peak_hz"], 3500.0)
        self.assertLessEqual(res["hf_boost_sharp_peak_hz"], 6500.0)
        self.assertLess(res["hf_boost_sharp_bw_hz"], res["hf_boost_broad_bw_hz"])
        # HF cut shelf
        self.assertLessEqual(res["hf_cut_20khz_rel_db"], -6.0)

    def test_gate2_eqp1a_tube_makeup_bias_and_gain_restoration(self):
        res = bench.run_eqp1a_makeup_bench()
        self.assertGreaterEqual(res["v_p1_v"], 100.0)
        self.assertLessEqual(res["v_p1_v"], 190.0)
        self.assertGreaterEqual(res["ia1_ma"], 0.5)
        self.assertLessEqual(res["ia1_ma"], 2.0)
        self.assertGreaterEqual(res["v_k2_v"], 5.0)
        self.assertLessEqual(res["v_k2_v"], 50.0)
        # Restores ~ -20.5 dB passive insertion loss with headroom
        self.assertGreaterEqual(res["gain_1khz_db"], 20.0)
        self.assertIn("12BH7A", res["missing_kit_models"])
        self.assertIn("6AQ5A", res["missing_kit_models"])

    def test_gate2_la2a_t4b_gr_attack_and_dual_stage_release(self):
        res = bench.run_la2a_t4b_bench()
        self.assertGreaterEqual(res["gr_dark_db"], -0.2)
        self.assertLessEqual(res["gr_dark_db"], 0.0)
        self.assertLessEqual(res["gr_full_drive_db"], -20.0)
        # Strictly monotonic DC GR sweep across drive levels
        sweep_vals = [v for _, v in sorted(res["dc_sweep_gr_db"].items(), key=lambda kv: float(kv[0]))]
        for i in range(len(sweep_vals) - 1):
            self.assertGreater(sweep_vals[i], sweep_vals[i + 1], f"Non-monotonic T4B GR: {sweep_vals}")
        # Transient peak GR, ~10 ms class attack, dual-stage release tail
        self.assertLessEqual(res["peak_tran_gr_db"], -15.0)
        self.assertIsNotNone(res["attack_90pct_ms"])
        self.assertGreaterEqual(res["attack_90pct_ms"], 5.0)
        self.assertLessEqual(res["attack_90pct_ms"], 20.0)
        # Fast initial recovery + slow memory tail still active at 400 ms
        self.assertLess(res["state_frac_80ms"], 0.6)
        self.assertGreater(res["state_frac_400ms"], 0.05)
        self.assertLess(res["state_frac_400ms"], 0.35)
        self.assertLess(res["state_frac_1200ms"], res["state_frac_400ms"])

    # Gate 3: Negative / mutation kills (>= 3 required; 4 implemented)
    def test_gate3_mutation_short_lf_boost_cap_kills_pultec_trick(self):
        bad = bench.run_eqp1a_passive_bench(short_lf_boost_cap=True)
        self.assertLess(bad["lf_boost_40hz_rel_db"], 2.0)
        self.assertLess(bad["pultec_trick_bump_above_dip_db"], 2.0)

    def test_gate3_mutation_short_hf_inductor_kills_hf_bell(self):
        bad = bench.run_eqp1a_passive_bench(short_hf_inductor=True)
        # Without L_hf, the 5 kHz resonant bell collapses into a monotonic high shelf peaking at 20 kHz
        self.assertGreaterEqual(bad["hf_boost_sharp_peak_hz"], 18000.0)

    def test_gate3_mutation_zero_tube_bplus_kills_makeup_bias_and_gain(self):
        bad = bench.run_eqp1a_makeup_bench(b_plus_volts=0.0)
        self.assertAlmostEqual(bad["v_p1_v"], 0.0, delta=0.5)
        self.assertLess(bad["gain_1khz_db"], 0.0)

    def test_gate3_mutation_invert_t4b_resistance_kills_gr(self):
        bad = bench.run_la2a_t4b_bench(invert_resistance=True)
        self.assertGreater(bad["gr_full_drive_db"], -1.0)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
