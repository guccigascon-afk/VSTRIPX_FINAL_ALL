"""Stdlib unittest suite for W8-T1: SSL G-Bus live ngspice timing sweep."""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import run_ssl_timing_sweep as sweep  # noqa: E402

SCRIPT = os.path.join(HERE, "run_ssl_timing_sweep.py")
TSV = os.path.join(HERE, "timing_w8.tsv")
FINDINGS = os.path.join(HERE, "FINDINGS.md")
BASE_SHA = "7d5eff601c5f8013d6235c1f8ba6bd0a4320717a"
FORBIDDEN_BIN_EXT = (".pdf", ".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib", ".vst3")
MAX_FILE_BYTES = 55 * 1024


class TestW8SslTimingSweep(unittest.TestCase):
    # Gate 1: deliverables, size limits, no forbidden binaries, hygiene
    def test_gate1_required_files_sizes_and_no_binaries(self):
        for path in (SCRIPT, TSV, FINDINGS, os.path.abspath(__file__)):
            self.assertTrue(os.path.isfile(path), f"Missing required file: {path}")
            self.assertLessEqual(os.path.getsize(path), MAX_FILE_BYTES, f"File exceeds 55 KB: {path}")
        for name in os.listdir(HERE):
            full = os.path.join(HERE, name)
            if os.path.isfile(full):
                self.assertFalse(
                    name.lower().endswith(FORBIDDEN_BIN_EXT),
                    f"Forbidden binary file in deliverable dir: {name}",
                )

    def test_gate1_hygiene_findings_md(self):
        bad_tokens = (
            chr(47) + "tmp" + chr(47),
            chr(47) + "home" + chr(47),
            chr(47) + "working_dir" + chr(47),
            "file:" + chr(47) + chr(47),
            "py" + "test",
        )
        with open(FINDINGS, "r", encoding="utf-8") as fh:
            text = fh.read()
        lower = text.lower()
        for tok in bad_tokens:
            self.assertNotIn(tok, lower, f"Forbidden literal {tok!r} found in FINDINGS.md")
        self.assertIn(BASE_SHA, text, "FINDINGS.md must cite exact Base SHA")
        self.assertIn("ngspice-39", text, "FINDINGS.md must cite ngspice version")

    def test_gate1_tsv_schema_and_anchor_parity(self):
        cols, rows = sweep.load_tsv(TSV)
        self.assertEqual(tuple(cols), sweep.TSV_COLUMNS)
        self.assertEqual(len(rows), 5)
        self.assertEqual(sweep.validate_timing_rows(rows, fieldnames=cols), [])

        by_setting = {r["setting"]: r for r in rows}
        # Exact parity vs gearmodkit/evidence/exam_ssl_gbus/project/evidence/timing_r4.txt
        self.assertAlmostEqual(float(by_setting["atk_1ms"]["gr_ss_db"]), -16.555, delta=0.01)
        self.assertAlmostEqual(float(by_setting["atk_1ms"]["tau63_atk_ms"]), 1.50, delta=0.01)
        self.assertAlmostEqual(float(by_setting["atk_1ms"]["tau63_rel_ms"]), 82.50, delta=0.01)
        self.assertAlmostEqual(float(by_setting["atk_3ms"]["gr_ss_db"]), -15.871, delta=0.01)
        self.assertAlmostEqual(float(by_setting["atk_3ms"]["tau63_atk_ms"]), 4.50, delta=0.01)
        self.assertAlmostEqual(float(by_setting["atk_3ms"]["tau63_rel_ms"]), 79.50, delta=0.01)

    # Gate 2: live ngspice transient verification (deterministic, < 60s at ppc=64)
    def test_gate2_live_ngspice_targets_and_anchor(self):
        cols, tsv_rows = sweep.load_tsv(TSV)
        tsv_by_setting = {r["setting"]: r for r in tsv_rows}
        ver = sweep.get_ngspice_version()

        target_settings = ("atk_1ms", "atk_10ms", "atk_30ms", "rel_0.6s")
        for case in sweep.SWEEP_CASES:
            if case["setting"] not in target_settings:
                continue
            live = sweep.run_single_case(case, ppc=64, ngspice_version=ver)
            ref = tsv_by_setting[case["setting"]]
            self.assertEqual(live["status"], "MEASURED_NGSPICE")
            self.assertAlmostEqual(float(live["tau63_atk_ms"]), float(ref["tau63_atk_ms"]), delta=0.5)
            self.assertAlmostEqual(float(live["tau63_rel_ms"]), float(ref["tau63_rel_ms"]), delta=1.5)
            self.assertAlmostEqual(float(live["gr_ss_db"]), float(ref["gr_ss_db"]), delta=0.05)

    # Gate 3: mutation / negative proofs (>= 3 mutants all killed)
    def test_gate3_mutant_wrong_r104_attack_resistor_killed(self):
        cols, rows = sweep.load_tsv(TSV)
        by_setting = {r["setting"]: copy.deepcopy(r) for r in rows}
        # Run live ngspice with wrong R104 value (8.2k instead of 82k)
        bad_case = copy.deepcopy([c for c in sweep.SWEEP_CASES if c["setting"] == "atk_10ms"][0])
        bad_case["r_atk_val"] = "8.2k"
        bad_case["r_atk_ohms"] = 8200.0
        bad_live = sweep.run_single_case(bad_case, ppc=64)
        mutated = [bad_live if r["setting"] == "atk_10ms" else r for r in rows]
        errs = sweep.validate_timing_rows(mutated, fieldnames=cols)
        self.assertTrue(
            any("r_atk_ohms" in e or "Non-monotonic attack" in e for e in errs),
            f"Expected wrong R104 mutant to be killed, got {errs}",
        )
        self.assertLess(float(bad_live["tau63_atk_ms"]), float(by_setting["atk_10ms"]["tau63_atk_ms"]))

    def test_gate3_mutant_wrong_r112_release_resistor_killed(self):
        cols, rows = sweep.load_tsv(TSV)
        by_setting = {r["setting"]: copy.deepcopy(r) for r in rows}
        # Run live ngspice with wrong R112 value (180k instead of 560k)
        bad_case = copy.deepcopy([c for c in sweep.SWEEP_CASES if c["setting"] == "rel_0.6s"][0])
        bad_case["r_rel_val"] = "180k"
        bad_case["r_rel_ohms"] = 180000.0
        bad_live = sweep.run_single_case(bad_case, ppc=64)
        mutated = [bad_live if r["setting"] == "rel_0.6s" else r for r in rows]
        errs = sweep.validate_timing_rows(mutated, fieldnames=cols)
        self.assertTrue(
            any("r_rel_ohms" in e or "Non-monotonic release" in e or "263.2" in e for e in errs),
            f"Expected wrong R112 mutant to be killed, got {errs}",
        )
        self.assertLess(float(bad_live["tau63_rel_ms"]), float(by_setting["rel_0.6s"]["tau63_rel_ms"]))

    def test_gate3_mutant_corrupted_tsv_nan_and_status_killed(self):
        cols, rows = sweep.load_tsv(TSV)

        bad_nan = copy.deepcopy(rows)
        bad_nan[2]["gr_ss_db"] = "NaN"
        errs_nan = sweep.validate_timing_rows(bad_nan, fieldnames=cols)
        self.assertTrue(any("non-finite" in e for e in errs_nan), f"Expected NaN guard failure, got {errs_nan}")

        bad_status = copy.deepcopy(rows)
        bad_status[3]["status"] = "DERIVED_NOT_MEASURED"
        errs_status = sweep.validate_timing_rows(bad_status, fieldnames=cols)
        self.assertTrue(any("status" in e for e in errs_status), f"Expected status failure, got {errs_status}")

        bad_mono = copy.deepcopy(rows)
        bad_mono[2]["tau63_atk_ms"] = "30.00"
        bad_mono[3]["tau63_atk_ms"] = "10.00"
        errs_mono = sweep.validate_timing_rows(bad_mono, fieldnames=cols)
        self.assertTrue(any("Non-monotonic attack" in e for e in errs_mono), f"Expected mono failure, got {errs_mono}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
