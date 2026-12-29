#!/usr/bin/env python3
"""W6-T1 stdlib unittest suite for tube 96kHz 15kHz_loud profile & A/B mitigation."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bench_w6_tube_15khz as bench


def check_mitigation_contract(variant_data: dict, stim_name: str = "15kHz_loud") -> None:
    """Assert strict W6-T1 mitigation acceptance contract on a variant result dict."""
    s = variant_data[stim_name]
    if s["nan_inf"] != 0:
        raise AssertionError(f"nan_inf={s['nan_inf']} != 0")
    if s["fails"] != 0:
        raise AssertionError(f"fails={s['fails']} != 0")
    if s["hits_ge_100"] != 0:
        raise AssertionError(f"hits_ge_100={s['hits_ge_100']} != 0")
    if s["mean_it"] >= 9.0:
        raise AssertionError(f"mean_it={s['mean_it']} >= 9.0")
    if variant_data["iter_ratio_15k_over_1k"] >= 5.0:
        raise AssertionError(f"iter_ratio={variant_data['iter_ratio_15k_over_1k']} >= 5.0")
    if s["null_vs_base_rms_db"] > -120.0:
        raise AssertionError(f"null_vs_base_rms_db={s['null_vs_base_rms_db']} > -120.0")
    if s["null_vs_ref_rms_db"] > -120.0:
        raise AssertionError(f"null_vs_ref_rms_db={s['null_vs_ref_rms_db']} > -120.0")


class TestW6Tube15kHzProfile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = bench.run_benchmark(trials=5)

    def test_gate1_asan_ubsan_clean_compile_and_run(self):
        with open(bench.RUNTIME_H, "r", encoding="utf-8") as f:
            orig_src = f.read()
        for var in ("BASE", "MIT_D_early_damp_only", "MIT_B_bt_early_damp"):
            with tempfile.TemporaryDirectory() as td:
                hdr = os.path.join(td, "gmk_dk_runtime.h")
                with open(hdr, "w", encoding="utf-8") as f:
                    f.write(bench.patch_runtime(orig_src, var))
                cpp = os.path.join(td, "bench.cpp")
                with open(cpp, "w", encoding="utf-8") as f:
                    f.write(bench.BENCH_MAIN_CPP)
                out_bin = os.path.join(td, "bench_san")
                bench.compile_bin(
                    td,
                    cpp,
                    out_bin,
                    [
                        "-O1",
                        "-DGMK_DK_STEP_TOL=1e-7",
                        "-fsanitize=address,undefined",
                        "-fno-omit-frame-pointer",
                    ],
                )
                r = subprocess.run([out_bin, "1", "", "1"], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{var} ASan/UBSan failed:\n{r.stderr}")
                self.assertEqual(r.stderr.strip(), "", f"{var} ASan/UBSan stderr:\n{r.stderr}")
                data = json.loads(r.stdout)
                self.assertEqual(data["nan_inf"], 0)
                self.assertEqual(data["fails"], 0)

    def test_gate2_root_cause_reproduced(self):
        rc = self.results["root_cause"]["telemetry"]
        nom = rc["1kHz_nom"]
        loud = rc["15kHz_loud"]
        self.assertLess(nom["mean_it"], 2.0)
        self.assertGreater(loud["mean_it"], 10.0)
        self.assertGreaterEqual(loud["hits_ge_100"], 200)
        self.assertEqual(loud["fail100"], loud["damped_entries"])
        self.assertGreater(loud["vgk_clamps"], 0)
        self.assertEqual(loud["nan_inf"], 0)
        self.assertGreater(self.results["root_cause"]["iter_ratio_15k_over_1k"], 7.0)
        # Verify 4-cycle orbit trace on s=13 captures negative-going unclamped step
        undamped = [r for r in self.results["root_cause"]["orbit_trace_s13"] if r["pass"] == "undamped"]
        self.assertGreaterEqual(len(undamped), 4)
        self.assertLess(undamped[2]["post_gk"], -100.0)
        self.assertEqual(undamped[2]["clamped"], 0)

    def test_gate2_ab_mitigations_strict_improvement_and_fidelity(self):
        base = self.results["variants"]["BASE"]
        for var in ("MIT_D_early_damp_only", "MIT_B_bt_early_damp"):
            vd = self.results["variants"][var]
            check_mitigation_contract(vd, "15kHz_loud")
            self.assertLess(vd["15kHz_loud"]["mean_it"], base["15kHz_loud"]["mean_it"] * 0.65)
            self.assertLess(vd["iter_ratio_15k_over_1k"], base["iter_ratio_15k_over_1k"] * 0.65)
            self.assertEqual(vd["1kHz_nom"]["null_vs_base_rms_db"], -300.0)
            self.assertLessEqual(vd["step_clip"]["null_vs_ref_rms_db"], -180.0)
            self.assertEqual(vd["step_clip"]["nan_inf"], 0)
            self.assertEqual(vd["step_clip"]["fails"], 0)

    def test_gate3_negative_mutation_proof(self):
        # Unpatched BASE must be rejected by the mitigation contract
        base = self.results["variants"]["BASE"]
        with self.assertRaises(AssertionError):
            check_mitigation_contract(base, "15kHz_loud")
        # Synthetic broken mitigation (poor fidelity / NaN) must be rejected
        broken = {
            "iter_ratio_15k_over_1k": 3.0,
            "15kHz_loud": {
                "nan_inf": 0,
                "fails": 0,
                "hits_ge_100": 0,
                "mean_it": 5.0,
                "null_vs_base_rms_db": -40.0,
                "null_vs_ref_rms_db": -40.0,
            },
        }
        with self.assertRaises(AssertionError):
            check_mitigation_contract(broken, "15kHz_loud")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
