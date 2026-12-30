#!/usr/bin/env python3
"""TDD unit test suite for Wave 12 T2: ChanDcBiasCore + save/restore rollback + ngspice parity."""

import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HEADER = os.path.join(HERE, "chan_dc_bias_substep.hpp")
BENCH_CPP = os.path.join(HERE, "chan_dc_bias_bench.cpp")
RUNNER_PY = os.path.join(HERE, "bench_chan_dc_bias.py")

BASE_FLAGS = [
    "g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
    "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
]


def _compile_and_run(extra_flags=None, args=None):
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "chan_dc_bias_bench")
        cmd = list(BASE_FLAGS)
        if extra_flags:
            cmd.extend(extra_flags)
        cmd.extend(["-I", HERE, BENCH_CPP, "-o", exe])
        comp = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if comp.returncode != 0:
            raise AssertionError(
                f"Compile failed rc={comp.returncode}\nSTDOUT:{comp.stdout}\nSTDERR:{comp.stderr}"
            )
        run_cmd = [exe] + (list(args) if args else [])
        res = subprocess.run(run_cmd, capture_output=True, text=True, check=False)
        return res


class TestW12ChanDcBiasSubstep(unittest.TestCase):
    def test_01_files_exist_and_compile_asan_ubsan_werror(self):
        for path in (HEADER, BENCH_CPP, RUNNER_PY):
            self.assertTrue(os.path.isfile(path), f"Missing required file: {path}")
        res = _compile_and_run(args=["--mode=verify"])
        self.assertEqual(res.returncode, 0, f"stderr={res.stderr}")
        data = json.loads(res.stdout.strip())
        self.assertTrue(data["ok"], f"verify failed: {data}")
        self.assertEqual(data["extreme_finite_ok"], 1)
        self.assertLess(data["extreme_max_abs_B"], data["Bs"])

    def test_02_save_restore_rollback_bit_exact(self):
        res = _compile_and_run(args=["--mode=verify"])
        self.assertEqual(res.returncode, 0, f"stderr={res.stderr}")
        data = json.loads(res.stdout.strip())
        self.assertEqual(data["rollback_exact"], 1, f"rollback mismatch: {data}")
        self.assertEqual(data["rollback_max_abs_diff"], 0.0)
        self.assertEqual(data["rollback_state_diff"], 0.0)

    def test_03_asymmetric_dc_bias_breaks_symmetry_and_generates_h2(self):
        res = _compile_and_run(args=["--mode=verify"])
        self.assertEqual(res.returncode, 0, f"stderr={res.stderr}")
        data = json.loads(res.stdout.strip())
        # Odd-only at H_dc = 0
        self.assertLess(data["sym_h2_over_h1"], 1e-6)
        self.assertGreater(data["sym_h3_over_h1"], 1e-3)
        self.assertLess(data["sym_odd_err"], 1e-12)
        # Asymmetric even harmonic emergence at H_dc > 0
        self.assertGreater(data["asym_h2_over_h1"], 1e-2)
        self.assertGreater(data["asym_odd_err"], 1e-2)
        # Passive hysteresis loop (energy_loss > 0) and substep dt consistency
        self.assertGreater(data["hyst_loop_energy"], 0.0)
        self.assertLess(data["substep_dt_err"], 1e-12)
        self.assertTrue(math.isfinite(data["substep_int_diff"]))
        self.assertLess(data["substep_int_diff"], 1e-12)

    def test_04_ngspice_vs_cpp_parity(self):
        proc = subprocess.run(
            [sys.executable, "-I", RUNNER_PY, "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, f"runner failed:\n{proc.stdout}\n{proc.stderr}")
        report = json.loads(proc.stdout.strip())
        self.assertEqual(report["ngspice_rc"], 0)
        self.assertEqual(report["cpp_rc"], 0)
        self.assertEqual(report["rollback_exact"], 1)
        # Exact anhysteretic ODE parity between C++17 ChanDcBiasCore and ngspice
        self.assertLess(report["sym_max_abs_B_err"], 1e-5)
        self.assertLess(report["asym_max_abs_B_err"], 1e-5)
        self.assertLess(report["asym_h2_ratio_delta"], 1e-4)
        self.assertGreater(report["ngspice_asym_h2_over_h1"], 1e-2)
        self.assertLess(report["ngspice_sym_h2_over_h1"], 1e-5)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
