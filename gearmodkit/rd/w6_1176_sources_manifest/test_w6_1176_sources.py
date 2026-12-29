"""Stdlib unittest suite for W6-T2: S10 1176LN sources manifest & W2 gap dossier."""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import verify_1176_sources as v1176  # noqa: E402

MANIFEST = os.path.join(HERE, "SOURCES_MANIFEST.tsv")
FINDINGS = os.path.join(HERE, "FINDINGS.md")
VERIFIER = os.path.join(HERE, "verify_1176_sources.py")
FORBIDDEN_BIN_EXT = (".pdf", ".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib", ".vst3", ".png", ".jpg")
MAX_DIR_BYTES = 60_000


class TestW61176Sources(unittest.TestCase):
    def test_required_files_and_no_forbidden_binaries(self):
        for path in (MANIFEST, FINDINGS, VERIFIER):
            self.assertTrue(os.path.isfile(path), f"Missing required file: {path}")
        total = 0
        for name in os.listdir(HERE):
            full = os.path.join(HERE, name)
            if not os.path.isfile(full):
                continue
            self.assertFalse(
                name.lower().endswith(FORBIDDEN_BIN_EXT),
                f"Forbidden binary file in deliverable dir: {name}",
            )
            total += os.path.getsize(full)
        self.assertLessEqual(total, MAX_DIR_BYTES, f"Dir size {total} B exceeds {MAX_DIR_BYTES} B")

    def test_no_forbidden_paths_or_tokens(self):
        tmp_tok = chr(47) + "tmp" + chr(47)
        pt_tok = "py" + "test"
        for name in ("SOURCES_MANIFEST.tsv", "FINDINGS.md", "verify_1176_sources.py"):
            with open(os.path.join(HERE, name), "r", encoding="utf-8") as fh:
                text = fh.read()
            self.assertNotIn(tmp_tok, text, f"Forbidden temp path in {name}")
            self.assertNotIn(pt_tok, text.lower(), f"Forbidden runner token in {name}")

    def test_manifest_offline_valid_11_of_11(self):
        fieldnames, rows = v1176.load_manifest(MANIFEST)
        self.assertEqual(len(rows), 11)
        errors = v1176.validate_manifest_rows(rows, fieldnames=fieldnames, require_exact_ids=True)
        self.assertEqual(errors, [], f"Manifest validation errors: {errors}")

    def test_findings_cross_references_all_sources_and_blockers(self):
        _, rows = v1176.load_manifest(MANIFEST)
        with open(FINDINGS, "r", encoding="utf-8") as fh:
            text = fh.read()

        # Commit anchors
        self.assertIn("8c02c3bc6975862f445332f6f30333d80751b78d", text)
        self.assertIn("124a57dd24c8f2707bc54d98434eb046e67ff5b6", text)

        # Every source ID, byte count, SHA-256, and URL must appear in FINDINGS.md
        for row in rows:
            for key in ("id", "expected_bytes", "expected_sha256", "verified_url"):
                self.assertIn(row[key], text, f"Missing {key} for {row['id']} in FINDINGS.md")

        # Key W2 gap blockers and reconciled manifest entries
        for token in (
            "T1_K",
            "T2_K",
            "PLACEHOLDER",
            "UNVERIFIED",
            "BOUND",
            "2N3707",
            "2N3707_LOW",
            "PROXY",
            "Q8",
            "urei_r10743",
            "ds_mmbd1501",
            "sowter_1260_plot",
            "FDH333-1295027.pdf",
        ):
            self.assertIn(token, text, f"Missing blocker/ref token in FINDINGS.md: {token}")

    def test_mutation_rejects_corrupted_sha256(self):
        fieldnames, rows = v1176.load_manifest(MANIFEST)
        bad = copy.deepcopy(rows)
        bad[0]["expected_sha256"] = "z" * 64
        errs = v1176.validate_manifest_rows(bad, fieldnames=fieldnames)
        self.assertTrue(any("sha256" in e for e in errs), f"Expected sha256 error, got {errs}")

    def test_mutation_rejects_short_sha256(self):
        fieldnames, rows = v1176.load_manifest(MANIFEST)
        bad = copy.deepcopy(rows)
        bad[3]["expected_sha256"] = bad[3]["expected_sha256"][:32]
        errs = v1176.validate_manifest_rows(bad, fieldnames=fieldnames)
        self.assertTrue(any("sha256" in e for e in errs), f"Expected sha256 error, got {errs}")

    def test_mutation_rejects_missing_source_id(self):
        fieldnames, rows = v1176.load_manifest(MANIFEST)
        bad = copy.deepcopy(rows[:-1])
        errs = v1176.validate_manifest_rows(bad, fieldnames=fieldnames)
        self.assertTrue(any("Missing expected source IDs" in e for e in errs), f"Got {errs}")

    def test_mutation_rejects_wrong_byte_count(self):
        fieldnames, rows = v1176.load_manifest(MANIFEST)
        bad = copy.deepcopy(rows)
        bad[1]["expected_bytes"] = "123"
        errs = v1176.validate_manifest_rows(bad, fieldnames=fieldnames)
        self.assertTrue(any("byte mismatch" in e for e in errs), f"Got {errs}")

    def test_mutation_rejects_invalid_url_scheme(self):
        fieldnames, rows = v1176.load_manifest(MANIFEST)
        bad = copy.deepcopy(rows)
        bad[2]["verified_url"] = "http://example.com/file.pdf"
        errs = v1176.validate_manifest_rows(bad, fieldnames=fieldnames)
        self.assertTrue(any("HTTPS URL" in e for e in errs), f"Got {errs}")

    def test_mutation_rejects_non_200_status(self):
        fieldnames, rows = v1176.load_manifest(MANIFEST)
        bad = copy.deepcopy(rows)
        bad[4]["live_http_status"] = "404"
        errs = v1176.validate_manifest_rows(bad, fieldnames=fieldnames)
        self.assertTrue(any("live_http_status" in e for e in errs), f"Got {errs}")

    def test_mutation_rejects_duplicate_source_id(self):
        fieldnames, rows = v1176.load_manifest(MANIFEST)
        bad = copy.deepcopy(rows)
        bad[5]["id"] = bad[0]["id"]
        errs = v1176.validate_manifest_rows(bad, fieldnames=fieldnames)
        self.assertTrue(any("duplicate" in e for e in errs), f"Got {errs}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
