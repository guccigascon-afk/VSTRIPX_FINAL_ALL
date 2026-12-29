#!/usr/bin/env python3
"""Stdlib unittest suite for Wave 12 Task W12-T3: Rude Tube stale-state guard."""

from __future__ import annotations

import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BENCH_SCRIPT = HERE / "bench_rude_tube_stale_state.py"

FORBIDDEN_SUFFIXES = {".out", ".bin", ".exe", ".o", ".a", ".so", ".dll", ".dylib", ".wav"}
MAX_TOTAL_BYTES = 50 * 1024


class TestW12RudeTubeStaleState(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not BENCH_SCRIPT.exists():
            raise FileNotFoundError(f"Missing bench runner: {BENCH_SCRIPT}")
        r = subprocess.run(
            [sys.executable, "-I", str(BENCH_SCRIPT), "--json"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=120,
        )
        cls.bench_rc = r.returncode
        cls.bench_stdout = r.stdout
        cls.bench_stderr = r.stderr
        cls.payload = json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}

    def test_asan_ubsan_compile_and_run_ok(self) -> None:
        self.assertEqual(
            self.bench_rc,
            0,
            f"bench failed (rc={self.bench_rc}):\nSTDOUT:\n{self.bench_stdout}\nSTDERR:\n{self.bench_stderr}",
        )
        self.assertTrue(self.payload.get("compile_ok"), "Expected compile_ok=True")
        self.assertTrue(self.payload.get("sanitizers"), "Expected ASan/UBSan flags recorded")
        self.assertTrue(self.payload.get("overall_pass"), "Expected overall_pass=True")

    def test_cold_start_vs_hot_restart_null(self) -> None:
        s = self.payload["scenarios"]["cold_vs_restart"]
        self.assertTrue(s["all_finite"], "Output contains NaN/Inf")
        self.assertTrue(s["passed"], f"cold_vs_restart failed: {s}")
        self.assertEqual(s["max_abs_diff"], 0.0, f"Expected bit-exact cold parity, got {s['max_abs_diff']}")
        self.assertLessEqual(s["null_db"], -160.0)

    def test_reset_idempotence(self) -> None:
        s = self.payload["scenarios"]["idempotence"]
        self.assertTrue(s["all_finite"], "Output contains NaN/Inf")
        self.assertTrue(s["passed"], f"idempotence failed: {s}")
        self.assertEqual(s["max_abs_diff"], 0.0, f"Expected bit-exact reset() idempotence, got {s['max_abs_diff']}")
        self.assertLessEqual(s["null_db"], -160.0)

    def test_nan_inf_poisoning_recovery(self) -> None:
        s = self.payload["scenarios"]["nan_recovery"]
        self.assertTrue(s["poison_confirmed"], "Expected NaN/Inf poisoning to actually affect state before reset()")
        self.assertTrue(s["all_finite"], "Output still contains NaN/Inf after reset()")
        self.assertTrue(s["passed"], f"nan_recovery failed: {s}")
        self.assertEqual(s["max_abs_diff"], 0.0, f"Expected bit-exact recovery, got {s['max_abs_diff']}")
        self.assertLessEqual(s["null_db"], -160.0)

    def test_buggy_stale_negative_control_detected(self) -> None:
        s = self.payload["scenarios"]["buggy_stale"]
        self.assertTrue(s["detector_fired"], f"Negative control did not fire: {s}")
        self.assertGreater(s["null_db"], -60.0, f"Expected loud stale residual > -60 dB, got {s['null_db']}")
        self.assertFalse(s["null_db"] <= -160.0, "buggy_stale must fail the -160 dB parity threshold")
        self.assertTrue(math.isfinite(s["null_db"]) or s["null_db"] > -60.0)

    def test_size_budget_and_no_binaries(self) -> None:
        total = 0
        for p in HERE.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                self.assertNotIn(p.suffix.lower(), FORBIDDEN_SUFFIXES, f"Forbidden binary artifact: {p}")
                total += p.stat().st_size
        self.assertLessEqual(total, MAX_TOTAL_BYTES, f"Directory size {total} exceeds {MAX_TOTAL_BYTES} bytes")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
