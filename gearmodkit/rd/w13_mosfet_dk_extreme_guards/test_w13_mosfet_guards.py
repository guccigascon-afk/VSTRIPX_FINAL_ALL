#!/usr/bin/env python3
"""Stdlib unittest suite for Wave 13 Task W13-T2 MOSFET DK extreme-double guards."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNNER = HERE / "bench_w13_mosfet_guards.py"
FINDINGS = HERE / "FINDINGS.md"
MAX_TOTAL_BYTES = 55_000
FORBIDDEN_LITERALS = ("/tmp/", "/home/", "/working_dir/", "file://")
FORBIDDEN_SUFFIXES = {".out", ".o", ".so", ".dylib", ".exe", ".dll"}


class TestW13MosfetExtremeGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        proc = subprocess.run(
            [sys.executable, str(RUNNER), "--json"],
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        cls.proc = proc
        try:
            cls.payload = json.loads(proc.stdout)
        except json.JSONDecodeError:
            cls.payload = {}

    def test_01_runner_succeeds_and_rt_allocs_zero(self) -> None:
        self.assertEqual(self.proc.returncode, 0, msg=self.proc.stdout + "\n" + self.proc.stderr)
        self.assertTrue(self.payload.get("ok"), msg=self.payload)
        self.assertEqual(self.payload.get("baseline_rc"), 0)
        self.assertEqual(self.payload.get("rt_allocs"), 0)

    def test_02_all_four_edge_cases_pass(self) -> None:
        base = self.payload.get("baseline", {})
        for key in ("eval4Term", "pnjlim", "kp_w_guard", "CapCompanion"):
            self.assertIn(key, base, msg=base)
            self.assertTrue(base[key].get("ok"), msg=f"{key} failed: {base[key]}")
            self.assertEqual(base[key].get("non_finite"), 0, msg=f"{key} produced non-finite output")

    def test_03_three_mutations_killed(self) -> None:
        self.assertEqual(self.payload.get("mutations_killed"), 3, msg=self.payload.get("mutations"))
        self.assertEqual(self.payload.get("mutations_total"), 3)
        muts = self.payload.get("mutations", {})
        for mid in ("1", "2", "3"):
            self.assertTrue(muts.get(mid, {}).get("killed"), msg=f"mutation {mid} survived: {muts}")

    def test_04_findings_hygiene(self) -> None:
        self.assertTrue(FINDINGS.is_file(), msg="FINDINGS.md missing")
        text = FINDINGS.read_text(encoding="utf-8")
        for needle in FORBIDDEN_LITERALS:
            self.assertNotIn(needle, text, msg=f"forbidden literal {needle!r} found in FINDINGS.md")
        for token in ("eval4Term", "pnjlim", "kp/w", "CapCompanion", "rt_allocs=0"):
            self.assertIn(token, text, msg=f"missing {token!r} in FINDINGS.md")

    def test_05_size_budget_and_no_binaries(self) -> None:
        total = 0
        for p in HERE.iterdir():
            if not p.is_file():
                continue
            self.assertNotIn(p.suffix.lower(), FORBIDDEN_SUFFIXES, msg=f"binary artifact committed: {p.name}")
            total += p.stat().st_size
        self.assertLessEqual(total, MAX_TOTAL_BYTES, msg=f"total bytes {total} exceeds {MAX_TOTAL_BYTES}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
