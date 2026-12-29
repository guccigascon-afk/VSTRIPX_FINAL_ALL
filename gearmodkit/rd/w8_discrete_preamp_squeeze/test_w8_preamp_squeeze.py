#!/usr/bin/env python3
"""W8-T4: Stdlib unittest suite for discrete_preamp (E-10) CPU squeeze.

Gates:
  - Gate 1: -Wall -Wextra -Werror + ASan/UBSan/LSan clean (0 UB / 0 leaks).
  - Gate 2: Interleaved ABABAB x5 A/B benchmark confirming RMS null <= -150 dB
            vs unmodified reference on 15 kHz @ 2.0 FS and 1 kHz @ 0.5 FS,
            0 NaN/Inf, 0 failures, and combined beats col20.
  - Gate 3: 3/3 mutation kills (MUTATE_BJT_SIGN, MUTATE_SKIP_RESID_GUARD,
            MUTATE_BAD_CHORD_FALLBACK).
  - Hygiene: zero forbidden literal path prefixes in FINDINGS.md.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench_w8_preamp_squeeze as bench  # noqa: E402

FINDINGS_MD = HERE / "FINDINGS.md"
FORBIDDEN_PATTERNS = ["/home/", "/tmp/", "/working_dir/", "file://"]


def check_accuracy_contract(result: dict, variant: str, max_null_db: float = -150.0) -> tuple[bool, str]:
    data = result["variants"][variant]
    if data["nan_inf"] != 0:
        return False, f"{variant} nan_inf={data['nan_inf']}"
    for case in ("c15k_20", "c1k_05"):
        c = data[case]
        if c["fails"] != 0:
            return False, f"{variant} {case} fails={c['fails']}"
        if c["null_db"] > max_null_db:
            return False, f"{variant} {case} null_db={c['null_db']:.2f} > {max_null_db:.2f}"
    return True, "ok"


class TestW8PreampSqueeze(unittest.TestCase):
    def test_01_gate1_asan_ubsan_clean(self) -> None:
        # Run full -O1 -g -fsanitize=address,undefined + LSan on our patched combined binary
        res = bench.run_benchmark(
            trials=1,
            variants=["combined"],
            sanitizer=True,
            n_samples=4096,
        )
        ok, msg = check_accuracy_contract(res, "combined", max_null_db=-150.0)
        self.assertTrue(ok, msg)

    def test_02_gate2_interleaved_ab_and_accuracy(self) -> None:
        res = bench.run_benchmark(
            trials=5,
            flags_mode="avx2",
            variants=["base_unmod", "col20", "w1_avx2_bjt", "w2_chord_newton", "combined"],
            sanitizer=False,
            n_samples=48000,
        )
        for v in ("col20", "w1_avx2_bjt", "w2_chord_newton", "combined"):
            ok, msg = check_accuracy_contract(res, v, max_null_db=-150.0)
            self.assertTrue(ok, msg)

        base_med = res["variants"]["base_unmod"]["c15k_20"]["median_us"]
        col20_med = res["variants"]["col20"]["c15k_20"]["median_us"]
        comb_med = res["variants"]["combined"]["c15k_20"]["median_us"]
        self.assertLess(comb_med, base_med, f"combined {comb_med} not faster than base {base_med}")
        self.assertLess(comb_med, col20_med, f"combined {comb_med} not faster than col20 {col20_med}")

    def test_03_gate3_mutation_kills(self) -> None:
        mutations = [
            ("MUTATE_BJT_SIGN", "w1_avx2_bjt"),
            ("MUTATE_SKIP_RESID_GUARD", "w2_chord_newton"),
            ("MUTATE_BAD_CHORD_FALLBACK", "w2_chord_newton"),
        ]
        for mut_name, target_var in mutations:
            with self.subTest(mutation=mut_name):
                res = bench.run_benchmark(
                    trials=1,
                    flags_mode="avx2",
                    variants=["base_unmod", target_var],
                    mutation=mut_name,
                    n_samples=1024,
                )
                ok, msg = check_accuracy_contract(res, target_var, max_null_db=-150.0)
                self.assertFalse(ok, f"Mutation {mut_name} survived! ({msg})")

    def test_04_findings_hygiene(self) -> None:
        self.assertTrue(FINDINGS_MD.is_file(), "Missing FINDINGS.md")
        text = FINDINGS_MD.read_text(encoding="utf-8")
        for pat in FORBIDDEN_PATTERNS:
            self.assertNotIn(pat, text, f"Forbidden literal path {pat!r} found in FINDINGS.md")
        self.assertIn("7d5eff601c5f8013d6235c1f8ba6bd0a4320717a", text)


if __name__ == "__main__":
    # Preserve CLI compatibility with `python3 -I test_...py dummy_gmk_path`
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        os.environ["GMK_PATH_ARG"] = sys.argv[1]
    unittest.main(argv=[sys.argv[0]])
