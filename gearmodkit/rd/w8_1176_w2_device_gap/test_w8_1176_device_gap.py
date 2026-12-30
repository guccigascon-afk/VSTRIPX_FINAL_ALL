"""Stdlib unittest suite for W8-T2: 1176LN W2 Device Gaps (2N3707 & T1_K/T2_K)."""
import copy
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import verify_1176_device_gaps as vg  # noqa: E402

LIB_PATH = os.path.join(HERE, "models_1176_w8.lib")
TSV_PATH = os.path.join(HERE, "device_gap_bounds.tsv")
VERIFIER_PATH = os.path.join(HERE, "verify_1176_device_gaps.py")
FINDINGS_PATH = os.path.join(HERE, "FINDINGS.md")

FORBIDDEN_BIN_EXT = (
    ".pdf", ".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib", ".vst3", ".png", ".jpg",
)
MAX_FILE_BYTES = 55 * 1024


class TestW81176DeviceGap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = vg.run_all_checks(LIB_PATH, TSV_PATH)

    def test_required_files_sizes_and_no_binaries(self):
        for path in (LIB_PATH, TSV_PATH, VERIFIER_PATH, FINDINGS_PATH):
            self.assertTrue(os.path.isfile(path), f"Missing required file: {path}")
        for name in os.listdir(HERE):
            full = os.path.join(HERE, name)
            if not os.path.isfile(full):
                continue
            self.assertFalse(
                name.lower().endswith(FORBIDDEN_BIN_EXT),
                f"Forbidden binary file in deliverable dir: {name}",
            )
            self.assertLessEqual(
                os.path.getsize(full),
                MAX_FILE_BYTES,
                f"File {name} exceeds {MAX_FILE_BYTES} bytes",
            )

    def test_no_forbidden_paths_or_tokens(self):
        banned = (
            chr(47) + "tmp" + chr(47),
            chr(47) + "home" + chr(47),
            chr(47) + "working_dir" + chr(47),
            "file:" + chr(47) + chr(47),
        )
        pt_tok = "py" + "test"
        for name in ("models_1176_w8.lib", "device_gap_bounds.tsv", "verify_1176_device_gaps.py", "FINDINGS.md"):
            with open(os.path.join(HERE, name), "r", encoding="utf-8") as fh:
                text = fh.read()
            if name == "FINDINGS.md":
                for tok in banned:
                    self.assertNotIn(tok, text, f"Forbidden path token {tok!r} in {name}")
            self.assertNotIn(pt_tok, text.lower(), f"Forbidden runner token in {name}")

    def test_tsv_and_lib_clean(self):
        self.assertEqual(self.results["tsv_errors"], [])
        self.assertEqual(self.results["lib_errors"], [])

    def test_live_ngspice_2n3707_and_low_bin(self):
        q = self.results["q2n3707"]
        self.assertTrue(100.0 <= q["hfe_0p1mA"] <= 400.0, f"Q2N3707 hFE@0.1mA out of spec: {q}")
        self.assertTrue(100.0 <= q["hfe_1mA"] <= 400.0, f"Q2N3707 hFE@1mA out of spec: {q}")
        self.assertTrue(0.5 <= q["vbe_on_1mA_v"] <= 1.0, f"Q2N3707 VBE(on) out of spec: {q}")
        self.assertLessEqual(q["vce_sat_10mA_v"], 1.0, f"Q2N3707 VCE(sat) out of spec: {q}")
        self.assertGreater(q["ft_mhz"], 50.0, f"Q2N3707 fT unexpectedly low: {q}")

        ql = self.results["q2n3707_low"]
        self.assertTrue(100.0 <= ql["hfe_0p1mA"] < 250.0, f"Q2N3707_LOW hFE@0.1mA violates R-10743: {ql}")
        self.assertLess(ql["hfe_1mA"], 250.0, f"Q2N3707_LOW hFE@1mA violates R-10743: {ql}")
        self.assertLessEqual(ql["vce_sat_10mA_v"], 1.0, f"Q2N3707_LOW VCE(sat) out of spec: {ql}")

        bfs = [r["hfe_1mA"] for r in self.results["bf_sensitivity"]]
        self.assertEqual(bfs, sorted(bfs), f"hFE@1mA should increase monotonically with BF: {bfs}")

    def test_live_ngspice_transformers_and_k_sensitivity(self):
        t1 = self.results["t1_o12_nominal"]
        self.assertLess(t1["flatness_20_20k_db"], 0.5, f"T1 nominal flatness too wide: {t1}")
        self.assertLess(t1["f3_low_hz"], 10.0, f"T1 nominal LF corner too high: {t1}")
        self.assertIsNone(t1["f3_high_hz"], f"T1 nominal HF corner should exceed 100 kHz: {t1}")

        t1_lp = self.results["t1_o12_lp_3p1h"]
        self.assertGreater(t1_lp["f3_low_hz"], t1["f3_low_hz"])

        t1_bad = next(r for r in self.results["t1_o12_k_sweep"] if r["kcoup"] == 0.5)
        self.assertGreater(t1_bad["flatness_20_20k_db"], 20.0, f"Expected broken K=0.5 failure: {t1_bad}")

        t2 = self.results["t2_5002_nominal"]
        self.assertGreater(t2["rel_20khz_db"], -0.5, f"T2 nominal 20 kHz droop too large: {t2}")
        self.assertLess(t2["f3_low_hz"], 30.0, f"T2 nominal LF corner too high: {t2}")

        t2_bad = next(r for r in self.results["t2_5002_k_sweep"] if r["kcoup"] == 0.5)
        self.assertGreater(t2_bad["flatness_20_20k_db"], 20.0, f"Expected broken K=0.5 failure: {t2_bad}")

    def test_mutation_kills_invalid_bf_low_bin(self):
        with open(LIB_PATH, "r", encoding="utf-8") as fh:
            text = fh.read()
        mutated = re.sub(
            r"(\.MODEL\s+Q2N3707_LOW\s+NPN\(.*?\bBF\s*=\s*)([0-9.eE+-]+)",
            r"\g<1>350.0",
            text,
            count=1,
            flags=re.S | re.I,
        )
        errs = vg.validate_model_lib(mutated)
        self.assertTrue(any("Q2N3707_LOW" in e and "R-10743" in e for e in errs), f"Got {errs}")

    def test_mutation_kills_broken_transformer_coupling(self):
        with open(LIB_PATH, "r", encoding="utf-8") as fh:
            text = fh.read()
        mutated = text.replace("KCOUP=0.99993794", "KCOUP=0.5")
        errs = vg.validate_model_lib(mutated)
        self.assertTrue(any("T1_O12_BOUND" in e and "KCOUP" in e for e in errs), f"Got {errs}")

    def test_mutation_kills_missing_provenance_and_banned_status(self):
        fieldnames, rows = vg.load_bounds_tsv(TSV_PATH)
        bad = copy.deepcopy(rows)
        bad[0]["source_url"] = ""
        bad[1]["status"] = "PROXY"
        errs = vg.validate_bounds_rows(bad, fieldnames=fieldnames)
        self.assertTrue(any("source_url" in e for e in errs), f"Got {errs}")
        self.assertTrue(any("invalid status" in e or "banned" in e for e in errs), f"Got {errs}")

    def test_mutation_kills_out_of_bounds_nominal(self):
        fieldnames, rows = vg.load_bounds_tsv(TSV_PATH)
        bad = copy.deepcopy(rows)
        bad[2]["nominal"] = "9.9"
        errs = vg.validate_bounds_rows(bad, fieldnames=fieldnames)
        self.assertTrue(any("outside" in e for e in errs), f"Got {errs}")

    def test_findings_references_anchors_models_and_urls(self):
        with open(FINDINGS_PATH, "r", encoding="utf-8") as fh:
            text = fh.read()
        for tok in (
            "7d5eff601c5f8013d6235c1f8ba6bd0a4320717a",
            "Q2N3707",
            "Q2N3707_LOW",
            "T1_O12_BOUND",
            "T2_5002_BOUND",
            "R-10743",
            "0.99993794",
            "0.9999",
            "MEASURED_DATASHEET",
            "BOUND",
            "UNVERIFIED",
            "https://www.mouser.com/datasheet/2/68/2n3707-3711-15606.pdf",
            "https://www.rf-microwave.com/resources/products_attachments/5a438725020d4.pdf",
            "https://www.sowter.co.uk/specs/1260.php",
            "https://www.kraft-werk.tech/catalog-page/5002k-600-600",
        ):
            self.assertIn(tok, text, f"Missing token in FINDINGS.md: {tok}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
