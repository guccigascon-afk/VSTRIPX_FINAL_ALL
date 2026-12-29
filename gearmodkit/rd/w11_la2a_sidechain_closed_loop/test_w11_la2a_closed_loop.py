"""Stdlib unittest suite for W11-T1 LA-2A closed-loop sidechain + T4B bench.

Runs live ngspice-39 simulations via bench_la2a_closed_loop.py.
Uses stdlib unittest ONLY (0 pytest).
"""
from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bench_la2a_closed_loop as bench  # noqa: E402

BANNED_EXTS = {".pdf", ".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib", ".vst3"}
FORBIDDEN_DOC_TOKENS = ("/working_dir/", "/tmp/", "/home/", "file://", "pytest")


def _assert_static_compress_contract(res: dict) -> None:
    rows = res["rows"]
    grs = [r["gr_db"] for r in rows]
    # Strictly monotonic more gain reduction as input rises (-30 -> +20 dBu)
    for i in range(1, len(grs)):
        if not (grs[i] < grs[i - 1]):
            raise AssertionError(
                f"Non-monotonic GR at step {i}: {grs[i-1]:.3f} -> {grs[i]:.3f} dB"
            )
    if res["gr_at_m30_db"] < -1.5:
        raise AssertionError(f"Excessive idle GR at -30 dBu: {res['gr_at_m30_db']:.3f} dB")
    if res["gr_at_p20_db"] > -15.0:
        raise AssertionError(f"Insufficient GR at +20 dBu: {res['gr_at_p20_db']:.3f} dB")
    if res["eff_ratio_p5_to_p20"] < 3.0:
        raise AssertionError(
            f"Effective compression ratio too low: {res['eff_ratio_p5_to_p20']:.3f}:1"
        )


def _assert_dual_stage_release_contract(res: dict) -> None:
    t50 = res["release_t50_ms"]
    t90 = res["release_t90_ms"]
    ratio = res["release_t90_over_t50"]
    if t50 is None or t90 is None or ratio is None:
        raise AssertionError(f"Missing release crossing: t50={t50}, t90={t90}")
    if ratio <= 2.5:
        raise AssertionError(f"Dual-stage ratio too low: {ratio:.3f} <= 2.5")
    # Strict memory tail checks distinguishing dual-stage T4B from single exponential
    # (single exp has t90/t50 = ln(10)/ln(2) ~= 3.322)
    if t90 < 500.0:
        raise AssertionError(f"Slow memory tail too short: t90={t90:.2f} ms < 500 ms")
    if ratio < 5.0:
        raise AssertionError(f"Dual-stage tail ratio too low: {ratio:.3f} < 5.0")
    if res["gr_rel_500ms_db"] > -1.5:
        raise AssertionError(
            f"Slow memory tail collapsed by +500 ms: {res['gr_rel_500ms_db']:.3f} dB"
        )


class TestW11LA2AClosedLoop(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.results = bench.run_all()

    def test_01_repo_hygiene_and_provenance(self) -> None:
        total_bytes = 0
        for name in sorted(os.listdir(HERE)):
            path = os.path.join(HERE, name)
            if not os.path.isfile(path):
                continue
            _, ext = os.path.splitext(name)
            self.assertNotIn(ext.lower(), BANNED_EXTS, f"Banned binary extension: {name}")
            size = os.path.getsize(path)
            self.assertLessEqual(size, 40 * 1024, f"File exceeds 40 KB cap: {name} ({size} B)")
            total_bytes += size
        self.assertLessEqual(total_bytes, 55 * 1024, f"Total dir exceeds 55 KB cap ({total_bytes} B)")

        with open(os.path.join(HERE, "la2a_closed_loop.lib"), "r", encoding="utf-8") as fh:
            lib_text = fh.read()
        self.assertIn("MODEL_BEHAVIORAL_OPTO", lib_text)
        self.assertIn("LA2A_CLOSED_LOOP", lib_text)

        findings_path = os.path.join(HERE, "FINDINGS.md")
        self.assertTrue(os.path.isfile(findings_path), "FINDINGS.md missing")
        with open(findings_path, "r", encoding="utf-8") as fh:
            doc = fh.read()
        for tok in FORBIDDEN_DOC_TOKENS:
            self.assertNotIn(tok, doc, f"Forbidden token '{tok}' found in FINDINGS.md")
        self.assertIn("bc246a1f755ed37a12619fd21933a7d1373f602f", doc)

    def test_02_static_transfer_curve_compress_and_limit(self) -> None:
        comp = self.results["compress_static"]
        lim = self.results["limit_static"]

        _assert_static_compress_contract(comp)
        # Limit must also be strictly monotonic and steeper than Compress above threshold
        lim_grs = [r["gr_db"] for r in lim["rows"]]
        for i in range(1, len(lim_grs)):
            self.assertLess(lim_grs[i], lim_grs[i - 1])

        self.assertGreater(lim["eff_ratio_p5_to_p20"], comp["eff_ratio_p5_to_p20"])
        self.assertLess(lim["gr_at_p10_db"], comp["gr_at_p10_db"])
        self.assertLess(lim["gr_at_p20_db"], comp["gr_at_p20_db"])

    def test_03_step_burst_attack_and_dual_stage_release(self) -> None:
        for key in ("compress_transient", "limit_transient"):
            tran = self.results[key]
            atk_ms = tran["attack_t90_ms"]
            self.assertIsNotNone(atk_ms, f"{key}: missing attack_t90_ms")
            self.assertGreaterEqual(atk_ms, 5.0, f"{key}: attack_t90 too fast ({atk_ms:.2f} ms)")
            self.assertLessEqual(atk_ms, 20.0, f"{key}: attack_t90 too slow ({atk_ms:.2f} ms)")
            _assert_dual_stage_release_contract(tran)

        # Limit transient must achieve deeper peak GR than Compress transient
        self.assertLess(
            self.results["limit_transient"]["gr_peak_db"],
            self.results["compress_transient"]["gr_peak_db"],
        )

    def test_04_mutation_kill_open_feedback_loop(self) -> None:
        with self.assertRaises(AssertionError):
            _assert_static_compress_contract(self.results["mut_open_feedback_loop"])

    def test_05_mutation_kill_invert_cell_polarity(self) -> None:
        with self.assertRaises(AssertionError):
            _assert_static_compress_contract(self.results["mut_invert_cell_polarity"])

    def test_06_mutation_kill_disable_slow_tail(self) -> None:
        with self.assertRaises(AssertionError):
            _assert_dual_stage_release_contract(self.results["mut_disable_slow_tail"])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
