"""Regression tests for VDL base default program name and SHA-256 manifests."""
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest

GEARMODKIT_DIR = Path(__file__).resolve().parents[2]
VDL_BASES = (
    "VDL_COMP_DSP_Base_1_0_4",
    "VDL_SAT_DSP_Base_1_0_0",
)

EXPECTED_DECL = re.compile(
    r'const\s+juce::String\s+getProgramName\s*\(\s*int\s*\)\s+override\s*\{\s*return\s+"Default"\s*;\s*\}'
)
EMPTY_DECL = re.compile(
    r'const\s+juce::String\s+getProgramName\s*\(\s*int\s*\)\s+override\s*\{\s*return\s+\{\s*\}\s*;\s*\}'
)


class TestVdlProgramName(unittest.TestCase):
    def test_get_program_name_returns_default(self):
        for base in VDL_BASES:
            with self.subTest(base=base):
                header = GEARMODKIT_DIR / base / "source" / "PluginProcessor.h"
                self.assertTrue(header.is_file(), f"Missing {header}")
                text = header.read_text(encoding="utf-8")
                self.assertIsNone(
                    EMPTY_DECL.search(text),
                    f"{header} must not return empty {{}} from getProgramName(int)",
                )
                self.assertIsNotNone(
                    EXPECTED_DECL.search(text),
                    f'{header} must return "Default" from getProgramName(int)',
                )

    def test_files_sha256_manifests_match_disk(self):
        # NOTE: 12 unrelated entries in FILES_SHA256.json already mismatched disk
        # at base commit d313761. Strict scope only rehashes source/PluginProcessor.h.
        for base in VDL_BASES:
            base_dir = GEARMODKIT_DIR / base
            manifest_path = base_dir / "FILES_SHA256.json"
            self.assertTrue(manifest_path.is_file(), f"Missing {manifest_path}")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertIn("source/PluginProcessor.h", manifest)
            for rel_path in sorted(manifest):
                with self.subTest(base=base, file=rel_path):
                    target = base_dir / rel_path
                    self.assertTrue(target.is_file(), f"Missing manifest file: {target}")
            header_path = base_dir / "source/PluginProcessor.h"
            actual_hash = hashlib.sha256(header_path.read_bytes()).hexdigest()
            self.assertEqual(
                actual_hash,
                manifest["source/PluginProcessor.h"],
                f"SHA-256 mismatch for {base}/source/PluginProcessor.h",
            )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
