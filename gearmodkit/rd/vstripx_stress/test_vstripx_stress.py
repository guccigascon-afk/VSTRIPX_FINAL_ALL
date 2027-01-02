#!/usr/bin/env python3
"""EC7: Stdlib unittest suite for gearmodkit/rd/vstripx_stress/."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RUN_STRESS = HERE / "run_stress.py"
MUT_PROOF = HERE / "mutation_proof.py"

sys.path.insert(0, str(HERE))
import run_stress  # noqa: E402


class TestVstripxStressSuite(unittest.TestCase):
    def test_isolation_no_repo_modifications(self) -> None:
        r = subprocess.run(
            ["git", "diff", "--name-only"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "", f"Existing repo files modified:\n{r.stdout}")

    def test_no_forbidden_artifacts_in_rd_dir(self) -> None:
        bad_suffixes = {".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib"}
        for p in HERE.rglob("*"):
            if p.is_file():
                self.assertNotIn(p.suffix.lower(), bad_suffixes, f"Forbidden binary artifact: {p}")
                self.assertLessEqual(p.stat().st_size, 60 * 1024, f"File exceeds 60 KB limit: {p}")

    def test_manifest_contains_expected_models(self) -> None:
        names = {m["name"] for m in run_stress.MODELS}
        required = {
            "ssl_gbus",
            "discrete_preamp",
            "triode_12ax7",
            "ce_bjt",
            "jfet_cs",
            "opto_comp",
            "xfmr_amp",
            "vdl_jfetdi",
        }
        self.assertTrue(required.issubset(names), f"Missing models: {required - names}")

    def test_release_json_schema_on_ce_bjt_and_ssl_gbus(self) -> None:
        r = subprocess.run(
            [sys.executable, "-I", str(RUN_STRESS), "--models", "ce_bjt,ssl_gbus", "--skip-sanitizers", "--json"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(r.returncode, 0, f"run_stress failed:\n{r.stdout}\n{r.stderr}")
        payload = json.loads(r.stdout)
        self.assertTrue(payload["pass"])
        self.assertEqual(payload["count"], 2)
        for m in payload["models"]:
            rel = m["lanes"]["release"]
            self.assertTrue(rel["pass"], f"{m['name']} failed release lane")
            for key in ("s1", "s2", "s3", "s4", "s5", "s6"):
                self.assertIn(key, rel, f"Missing {key} in {m['name']} JSON")
            self.assertEqual(rel["s5"]["allocs"], 0)
            self.assertEqual(rel["s5"]["frees"], 0)
            self.assertTrue(rel["s5"]["alloc_guard"])

    def test_mutation_proof_kills_all_4(self) -> None:
        r = subprocess.run(
            [sys.executable, "-I", str(MUT_PROOF)],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=300,
        )
        self.assertEqual(r.returncode, 0, f"mutation_proof failed:\n{r.stdout}\n{r.stderr}")
        self.assertIn("MUTATION SCORE: 4/4 KILLED", r.stdout)


    def test_unknown_model_fails_closed(self) -> None:
        r = subprocess.run(
            [sys.executable, "-I", str(RUN_STRESS), "--models", "does_not_exist"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertNotEqual(r.returncode, 0, f"Expected non-zero rc, got 0:\n{r.stdout}\n{r.stderr}")

    def test_mixed_unknown_model_fails_closed(self) -> None:
        r = subprocess.run(
            [sys.executable, "-I", str(RUN_STRESS), "--models", "ce_bjt,does_not_exist", "--skip-sanitizers"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertNotEqual(r.returncode, 0, f"Expected non-zero rc, got 0:\n{r.stdout}\n{r.stderr}")

    def test_empty_targets_fails_closed(self) -> None:
        report = run_stress.run_suite([], skip_sanitizers=True)
        self.assertFalse(report["pass"], f"Expected pass=False for empty targets, got: {report}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
