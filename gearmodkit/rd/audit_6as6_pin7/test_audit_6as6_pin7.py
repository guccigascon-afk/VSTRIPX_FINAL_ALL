"""Stdlib unittest suite for F-01: 6AS6 / 5725 pin 7 datasheet & model audit."""
import csv
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FINDINGS = os.path.join(HERE, "FINDINGS.md")
SOURCES = os.path.join(HERE, "SOURCES.tsv")
MAX_DIR_BYTES = 45_000
FORBIDDEN_BIN_EXT = (".pdf", ".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib", ".vst3")


class TestAudit6AS6Pin7(unittest.TestCase):
    def test_required_files_and_size_budget(self):
        self.assertTrue(os.path.isfile(FINDINGS), "Missing FINDINGS.md")
        self.assertTrue(os.path.isfile(SOURCES), "Missing SOURCES.tsv")
        total = 0
        for name in os.listdir(HERE):
            path = os.path.join(HERE, name)
            if not os.path.isfile(path):
                continue
            self.assertFalse(
                name.lower().endswith(FORBIDDEN_BIN_EXT),
                f"Forbidden binary file in audit dir: {name}",
            )
            total += os.path.getsize(path)
        self.assertLessEqual(total, MAX_DIR_BYTES, f"Audit dir {total} B exceeds {MAX_DIR_BYTES} B")

    def test_no_forbidden_paths_or_tokens(self):
        tmp_tok = chr(47) + "tmp" + chr(47)
        pt_tok = "py" + "test"
        for name in ("FINDINGS.md", "SOURCES.tsv"):
            with open(os.path.join(HERE, name), "r", encoding="utf-8") as fh:
                text = fh.read()
            self.assertNotIn(tmp_tok, text, f"Forbidden temp path in {name}")
            self.assertNotIn(pt_tok, text.lower(), f"Forbidden test runner token in {name}")

    def test_sources_tsv_schema_and_http_200(self):
        with open(SOURCES, "r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        self.assertGreaterEqual(len(rows), 4)
        required = {"id", "source", "url", "http_status", "content_type", "doc_date", "key_facts"}
        for row in rows:
            self.assertTrue(required.issubset(row.keys()), f"Missing columns in {row}")
            self.assertEqual(row["http_status"], "200", f"Non-200 URL: {row['url']}")
            self.assertTrue(row["url"].startswith("https://"), f"Non-HTTPS URL: {row['url']}")
            self.assertTrue(row["key_facts"].strip(), f"Empty key_facts for {row['id']}")

    def test_findings_pinout_and_dual_control_facts(self):
        with open(FINDINGS, "r", encoding="utf-8") as fh:
            text = fh.read()
        for token in (
            "6AS6",
            "5725",
            "7CM",
            "Pin 1",
            "Pin 2",
            "Pin 3",
            "Pin 4",
            "Pin 5",
            "Pin 6",
            "Pin 7",
            "g3",
            "suppressor",
            "1,850",
            "3,200",
            "810",
            "470",
            "3.6 mA",
            "5.2 mA",
            "4.8 mA",
            "3.5 mA",
            "6AK5",
            "EF95",
        ):
            self.assertIn(token, text, f"Missing required fact token: {token}")

    def test_cited_repo_files_match_audit_claims(self):
        checks = [
            ("gearmodkit/refs/groupdiy_dossier_20261218.md", ("6AS6", "G3")),
            ("gearmodkit/kit/TOOLS.md", ("6AS6 Tung-Sol",)),
            ("gearmodkit/kit/tools.tsv", ("6AS6",)),
            ("gearmodkit/docs/AGENT_ERRORS.md", ("6AS6",)),
            ("gearmodkit/kit/tools/dk_engine.py", ("PENTODE_KEYS", "PENTODE=('Vpk', 'Vg2k', 'Vgk')")),
            ("gearmodkit/kit/tools/gmk/dk/setup.py", ("{'P', 'G2', 'G', 'K'} <= set(P)",)),
            ("gearmodkit/kit/tools/gmk/spice.py", ("{'P', 'G2', 'G', 'K'} <= set(P)",)),
        ]
        for rel, patterns in checks:
            full = os.path.join(REPO, rel)
            self.assertTrue(os.path.isfile(full), f"Cited file missing: {rel}")
            with open(full, "r", encoding="utf-8") as fh:
                body = fh.read()
            for pat in patterns:
                self.assertIn(pat, body, f"Pattern {pat!r} missing from {rel}")

        # Verify absence of 6AS6 / 5725 cards in audio_std.lib
        std_lib = os.path.join(REPO, "gearmodkit/kit/models/audio_std.lib")
        self.assertTrue(os.path.isfile(std_lib))
        with open(std_lib, "r", encoding="utf-8") as fh:
            lib_text = fh.read().upper()
        self.assertNotIn("6AS6", lib_text, "Unexpected 6AS6 card found in audio_std.lib")
        self.assertNotIn("5725", lib_text, "Unexpected 5725 card found in audio_std.lib")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
