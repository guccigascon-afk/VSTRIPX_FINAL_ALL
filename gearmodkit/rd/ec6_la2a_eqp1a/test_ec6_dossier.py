#!/usr/bin/env python3
"""Stdlib unittest suite for S9 ec6_batch6 dossier (D-05, E-06, D-07, F-02).

Validates:
- S5_TOOLS_AUDIT.tsv schema (0 malformed rows, all 6 required tools, verified URLs & SPDX licenses)
- Zero banned tools (e.g. pedalboard) listed as approved
- Dossier integrity (0 /tmp/ ephemeral paths, 0 forbidden binaries, all files <= 60 KB, 0 pytest imports)
"""

import ast
import csv
import pathlib
import sys
import unittest

DIR = pathlib.Path(__file__).resolve().parent
MAX_BYTES = 60 * 1024
EXPECTED_TOOLS = {
    "DawDreamer",
    "universal-netlist",
    "bpts",
    "Tracktion/rtcheck",
    "reaper-harness",
    "sccache-action",
}
EXPECTED_COLUMNS = [
    "tool",
    "repo_url",
    "http_status",
    "spdx_license",
    "license_source",
    "default_branch",
    "latest_tag",
    "latest_commit",
    "commit_date_utc",
    "linux_headless",
    "banned_check",
    "decision",
    "notes",
]
REQUIRED_FILES = [
    "S5_TOOLS_AUDIT.tsv",
    "FINDINGS.md",
    "LA2A_S0_S2.md",
    "EQP1A_S0_S2.md",
    "test_ec6_dossier.py",
]
FORBIDDEN_SUFFIXES = {
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".vst3",
    ".component",
    ".a",
    ".lib",
    ".o",
    ".obj",
    ".pdf",
    ".wav",
}


class TestEc6Dossier(unittest.TestCase):
    def test_required_files_exist_and_size_limit(self):
        for name in REQUIRED_FILES:
            p = DIR / name
            self.assertTrue(p.is_file(), f"Missing required file: {name}")
            size = p.stat().st_size
            self.assertGreater(size, 0, f"Empty file: {name}")
            self.assertLessEqual(size, MAX_BYTES, f"File exceeds 60 KB limit: {name} ({size} B)")

    def test_no_forbidden_binaries_in_dir(self):
        for p in DIR.iterdir():
            if p.is_file():
                self.assertNotIn(
                    p.suffix.lower(),
                    FORBIDDEN_SUFFIXES,
                    f"Forbidden binary/media suffix found: {p.name}",
                )

    def test_no_ephemeral_tmp_paths(self):
        for name in REQUIRED_FILES:
            if name == "test_ec6_dossier.py":
                continue
            txt = (DIR / name).read_text(encoding="utf-8")
            self.assertNotIn("/tmp/", txt, f"Ephemeral /tmp/ path found in {name}")

    def test_no_pytest_in_test_file(self):
        tree = ast.parse((DIR / "test_ec6_dossier.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotEqual(alias.name.split(".")[0], "pytest")
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotEqual(node.module.split(".")[0], "pytest")

    def test_s5_tools_audit_tsv_schema_and_content(self):
        tsv_path = DIR / "S5_TOOLS_AUDIT.tsv"
        with tsv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f, delimiter="\t")
            rows = list(reader)

        self.assertGreaterEqual(len(rows), 2, "TSV must have header and data rows")
        header = rows[0]
        self.assertEqual(header, EXPECTED_COLUMNS, "TSV header mismatch")

        data_rows = rows[1:]
        seen_tools = set()
        for idx, row in enumerate(data_rows, start=2):
            self.assertEqual(
                len(row),
                len(EXPECTED_COLUMNS),
                f"Malformed TSV row {idx}: expected {len(EXPECTED_COLUMNS)} cols, got {len(row)}",
            )
            rec = dict(zip(EXPECTED_COLUMNS, row))
            tool = rec["tool"]
            self.assertNotIn(tool, seen_tools, f"Duplicate tool row: {tool}")
            seen_tools.add(tool)

            # Enforce banned-tool exclusion
            self.assertNotEqual(tool.lower(), "pedalboard", "Banned tool pedalboard in TSV")
            self.assertNotIn("pedalboard", rec["repo_url"].lower(), "Banned repo URL in TSV")
            self.assertTrue(
                rec["banned_check"].startswith("PASS"),
                f"Tool {tool} failed banned_check: {rec['banned_check']}",
            )

            # Enforce verified URL, HTTP 200, non-empty SPDX, non-empty commit
            self.assertTrue(
                rec["repo_url"].startswith("https://github.com/"),
                f"Invalid repo URL for {tool}: {rec['repo_url']}",
            )
            self.assertEqual(rec["http_status"], "HTTP 200", f"Unverified HTTP status for {tool}")
            self.assertTrue(rec["spdx_license"], f"Empty SPDX license for {tool}")
            self.assertTrue(rec["latest_commit"], f"Empty latest_commit for {tool}")
            self.assertTrue(rec["linux_headless"], f"Empty linux_headless for {tool}")

        self.assertEqual(seen_tools, EXPECTED_TOOLS, f"Tool set mismatch: {seen_tools}")

    def test_ef86_and_ec6_anchors_present(self):
        findings = (DIR / "FINDINGS.md").read_text(encoding="utf-8")
        la2a = (DIR / "LA2A_S0_S2.md").read_text(encoding="utf-8")
        eqp1a = (DIR / "EQP1A_S0_S2.md").read_text(encoding="utf-8")

        self.assertIn("EF86", findings)
        self.assertIn("audio_std.lib", findings)
        self.assertIn("EF86_curves.csv", findings)
        self.assertIn("T4B", la2a)
        self.assertIn("UTC A-10", la2a)
        self.assertIn("UTC A-24", la2a)
        self.assertIn("12BH7A", la2a)
        self.assertIn("6AQ5A", la2a)
        self.assertIn("Triad HS-56", eqp1a)
        self.assertIn("Triad HS-29", eqp1a)
        self.assertIn("12AX7", eqp1a)
        self.assertIn("12AU7", eqp1a)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
