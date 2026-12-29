"""Stdlib unittest suite for W12-T1 SSL G-Bus stereo-linked closed-loop bench.

Runs live ngspice-39 simulations via bench_ssl_gbus_closed_loop.py.
Uses stdlib unittest ONLY (0 pytest, 0 third-party imports).
"""
from __future__ import annotations

import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bench_ssl_gbus_closed_loop as bench  # noqa: E402

BANNED_EXTS = {".pdf", ".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib", ".vst3"}
FORBIDDEN_DOC_TOKENS = ("/working_dir/", "/tmp/", "/home/", "file://", "pytest")


def _assert_ratio_parity_contract(ratios: dict) -> None:
    r2 = ratios["2:1"]
    r4 = ratios["4:1"]
    r10 = ratios["10:1"]
    # Monotonic GR ordering across ratios above threshold (more negative = more GR)
    if not (r10["gr_at_p20_db"] < r4["gr_at_p20_db"] < r2["gr_at_p20_db"] < -5.0):
        raise AssertionError(
            f"Ratio GR ordering broken at +20 dBu: "
            f"10:1={r10['gr_at_p20_db']}, 4:1={r4['gr_at_p20_db']}, 2:1={r2['gr_at_p20_db']}"
        )
    # Effective ratio parity bands
    if not (1.85 <= r2["eff_ratio_p5_to_p20"] <= 2.15):
        raise AssertionError(f"2:1 ratio out of range: {r2['eff_ratio_p5_to_p20']}")
    if not (3.70 <= r4["eff_ratio_p5_to_p20"] <= 4.30):
        raise AssertionError(f"4:1 ratio out of range: {r4['eff_ratio_p5_to_p20']}")
    if not (8.50 <= r10["eff_ratio_p5_to_p20"] <= 11.00):
        raise AssertionError(f"10:1 ratio out of range: {r10['eff_ratio_p5_to_p20']}")


def _assert_single_ratio_monotonic_compress(res: dict) -> None:
    rows = res["rows"]
    grs = [r["gr_l_db"] for r in rows]
    for i in range(1, len(grs)):
        if not (grs[i] < grs[i - 1]):
            raise AssertionError(
                f"Non-monotonic GR at step {i}: {grs[i-1]:.4f} -> {grs[i]:.4f} dB"
            )
    if res["gr_at_m20_db"] < -0.5:
        raise AssertionError(f"Excessive idle GR at -20 dBu: {res['gr_at_m20_db']}")
    if res["gr_at_p20_db"] > -8.0:
        raise AssertionError(f"Insufficient GR at +20 dBu: {res['gr_at_p20_db']}")


def _assert_stereo_link_contract(res: dict) -> None:
    if res["sym_diff_db"] > 0.05:
        raise AssertionError(f"Symmetric stereo-link mismatch: {res['sym_diff_db']} dB > 0.05 dB")
    if res["asym_diff_db"] > 0.05:
        raise AssertionError(f"Asymmetric stereo-link mismatch: {res['asym_diff_db']} dB > 0.05 dB")


class TestW12SSLGBusClosedLoop(unittest.TestCase):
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
            total_bytes += os.path.getsize(path)
        self.assertLessEqual(total_bytes, 50 * 1024, f"Dir exceeds 50 KB cap ({total_bytes} B)")

        with open(os.path.join(HERE, "ssl_gbus_closed_loop.lib"), "r", encoding="utf-8") as fh:
            lib_text = fh.read()
        self.assertIn("MODEL_BEHAVIORAL_FEEDFORWARD", lib_text)
        self.assertIn("SSL_GBUS_CLOSED_LOOP", lib_text)

        findings_path = os.path.join(HERE, "FINDINGS.md")
        self.assertTrue(os.path.isfile(findings_path), "FINDINGS.md missing")
        with open(findings_path, "r", encoding="utf-8") as fh:
            doc = fh.read()
        for tok in FORBIDDEN_DOC_TOKENS:
            self.assertNotIn(tok, doc, f"Forbidden token '{tok}' found in FINDINGS.md")
        self.assertIn("451b3fe84d84125834614da41c7c6d03ed348ca9", doc)

    def test_02_ratio_parity_and_monotonic_gr(self) -> None:
        ratios = self.results["ratios"]
        _assert_ratio_parity_contract(ratios)
        for key in ("2:1", "4:1", "10:1"):
            _assert_single_ratio_monotonic_compress(ratios[key])

    def test_03_bypass_and_threshold_sanity(self) -> None:
        byp = self.results["bypass"]
        self.assertAlmostEqual(byp["gr_l_db"], 0.0, places=4)
        self.assertAlmostEqual(byp["gr_r_db"], 0.0, places=4)
        self.assertAlmostEqual(byp["ec_v"], 0.0, places=5)
        r4 = self.results["ratios"]["4:1"]
        self.assertGreater(r4["gr_at_m20_db"], -0.1)
        self.assertGreater(r4["gr_at_0_db"], -0.5)

    def test_04_stereo_link_symmetry(self) -> None:
        _assert_stereo_link_contract(self.results["stereo_link"])
        asym = self.results["stereo_link"]["asymmetric_l_only"]
        self.assertLess(asym["gr_l_db"], -1.0)
        self.assertAlmostEqual(asym["gr_l_db"], asym["gr_r_db"], delta=0.05)

    def test_05_transient_attack_release_ordering_and_bounds(self) -> None:
        fast = self.results["transients"]["fast"]
        slow = self.results["transients"]["slow"]
        for row in (fast, slow):
            for k in ("attack_tau63_ms", "attack_t10_90_ms", "release_tau63_ms", "release_t90_ms"):
                self.assertIsNotNone(row[k], f"{row['preset']}: missing {k}")
                self.assertTrue(math.isfinite(row[k]), f"{row['preset']}: non-finite {k}")
                self.assertGreater(row[k], 0.0, f"{row['preset']}: non-positive {k}")
            # tau63 tracks analytical R*C within 5%
            self.assertAlmostEqual(
                row["attack_tau63_ms"], row["rc_atk_calc_ms"], delta=0.05 * row["rc_atk_calc_ms"]
            )
            self.assertAlmostEqual(
                row["release_tau63_ms"], row["rc_rel_calc_ms"], delta=0.05 * row["rc_rel_calc_ms"]
            )
        self.assertLess(fast["attack_tau63_ms"], slow["attack_tau63_ms"])
        self.assertLess(fast["attack_t10_90_ms"], slow["attack_t10_90_ms"])
        self.assertLess(fast["release_tau63_ms"], slow["release_tau63_ms"])
        self.assertLess(fast["release_t90_ms"], slow["release_t90_ms"])

    def test_06_mutation_kill_ratio_slope(self) -> None:
        mutated = dict(self.results["ratios"])
        mutated["10:1"] = self.results["mut_ratio_slope"]
        with self.assertRaises(AssertionError):
            _assert_ratio_parity_contract(mutated)

    def test_07_mutation_kill_unlinked_stereo(self) -> None:
        with self.assertRaises(AssertionError):
            _assert_stereo_link_contract(self.results["mut_unlinked_stereo"])

    def test_08_mutation_kill_invert_vca_polarity(self) -> None:
        with self.assertRaises(AssertionError):
            _assert_single_ratio_monotonic_compress(self.results["mut_invert_vca_polarity"])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
