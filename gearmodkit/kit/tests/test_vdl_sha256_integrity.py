"""Integrity tests for VDL base FILES_SHA256.json manifests."""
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
SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")


def _load_manifest_no_duplicates(manifest_path: Path) -> dict:
    """Parse a JSON object while failing on duplicate keys."""
    duplicates = []

    def _pairs_hook(pairs):
        seen = {}
        for key, value in pairs:
            if key in seen:
                duplicates.append(key)
            seen[key] = value
        return seen

    data = json.loads(
        manifest_path.read_text(encoding="utf-8"),
        object_pairs_hook=_pairs_hook,
    )
    if duplicates:
        raise ValueError(f"Duplicate keys in {manifest_path}: {duplicates}")
    return data


class TestVdlSha256Integrity(unittest.TestCase):
    def test_manifests_parse_without_duplicate_keys_and_have_valid_digests(self):
        for base in VDL_BASES:
            with self.subTest(base=base):
                manifest_path = GEARMODKIT_DIR / base / "FILES_SHA256.json"
                self.assertTrue(manifest_path.is_file(), f"Missing {manifest_path}")
                manifest = _load_manifest_no_duplicates(manifest_path)
                self.assertIsInstance(
                    manifest,
                    dict,
                    f"{manifest_path} must be a JSON object mapping paths to digests",
                )
                self.assertGreater(len(manifest), 0, f"{manifest_path} must not be empty")
                invalid_entries = [
                    (rel_path, digest)
                    for rel_path, digest in manifest.items()
                    if not isinstance(rel_path, str)
                    or not isinstance(digest, str)
                    or not SHA256_HEX_RE.match(digest)
                ]
                self.assertEqual(
                    invalid_entries,
                    [],
                    f"Invalid SHA-256 entries in {base}/FILES_SHA256.json: {invalid_entries}",
                )

    def test_all_recorded_files_exist_and_match_sha256(self):
        for base in VDL_BASES:
            with self.subTest(base=base):
                base_dir = GEARMODKIT_DIR / base
                manifest_path = base_dir / "FILES_SHA256.json"
                self.assertTrue(manifest_path.is_file(), f"Missing {manifest_path}")
                manifest = _load_manifest_no_duplicates(manifest_path)
                missing = []
                mismatches = []
                for rel_path, expected in manifest.items():
                    target = base_dir / rel_path
                    if not target.is_file():
                        missing.append(rel_path)
                        continue
                    actual = hashlib.sha256(target.read_bytes()).hexdigest()
                    if actual != expected:
                        mismatches.append(
                            f"  {rel_path}: expected={expected} actual={actual}"
                        )
                self.assertEqual(
                    missing,
                    [],
                    f"Missing files listed in {base}/FILES_SHA256.json: {missing}",
                )
                self.assertEqual(
                    mismatches,
                    [],
                    f"SHA-256 mismatches in {base}/FILES_SHA256.json ({len(mismatches)}):\n"
                    + "\n".join(mismatches),
                )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
