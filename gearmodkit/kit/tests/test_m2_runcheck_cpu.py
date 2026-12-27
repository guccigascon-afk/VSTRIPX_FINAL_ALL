#!/usr/bin/env python3
"""M2-RUNCHECK-CPU tests for VDL_COMP_DSP_Base_1_0_4/tests/core_check.cpp.

Verifies:
1. POSIX CPU timer uses clock_gettime(CLOCK_THREAD_CPUTIME_ID, ...) instead of std::clock().
2. _WIN32 keeps std::chrono::steady_clock, and steady_clock is used for wall= timing.
3. Best-of-3 loop (run < 3) with std::min().
4. daw_stress_44k prints wall= and gates strictly on cpuPct >= 100.0 (never wall).
5. Compiles cleanly with -std=c++17 -O2 -Wall -Wextra -Werror and runs (both default and
   with -DGMK_DK_BRIDGE), parsing actual cpu=<num>% and wall=<num>(ms|s) output.

Stdlib-only unittest complying with test_selftest_contract.py.
"""
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(KIT))
BASE_DIR = os.path.join(REPO, "gearmodkit", "VDL_COMP_DSP_Base_1_0_4")
CORE_CHECK_CPP = os.path.join(BASE_DIR, "tests", "core_check.cpp")

CC = shutil.which("g++") or shutil.which("clang++")


class TestM2RuncheckCpu(unittest.TestCase):
    def _read_src(self):
        with open(CORE_CHECK_CPP, "r", encoding="utf-8") as fh:
            return fh.read()

    def test_uses_thread_cputime_on_posix_and_steady_clock_for_win32_and_wall(self):
        src = self._read_src()
        self.assertIn(
            "CLOCK_THREAD_CPUTIME_ID",
            src,
            "core_check.cpp must use CLOCK_THREAD_CPUTIME_ID on POSIX",
        )
        self.assertRegex(
            src,
            r"clock_gettime\s*\(\s*CLOCK_THREAD_CPUTIME_ID\s*,",
            "core_check.cpp must call clock_gettime(CLOCK_THREAD_CPUTIME_ID, ...)",
        )
        self.assertNotIn(
            "std::clock()",
            src,
            "core_check.cpp must replace std::clock() with clock_gettime(CLOCK_THREAD_CPUTIME_ID, ...)",
        )
        self.assertIn("_WIN32", src, "core_check.cpp must guard Windows fallback with _WIN32")
        self.assertIn("steady_clock", src, "core_check.cpp must keep steady_clock for _WIN32 and wall=")

        # Verify clock_gettime sits in the #else (POSIX) branch of #ifdef _WIN32
        win32_else = re.search(
            r"#ifdef\s+_WIN32[\s\S]*?steady_clock[\s\S]*?#else([\s\S]*?)#endif",
            src,
        )
        self.assertIsNotNone(win32_else, "Expected #ifdef _WIN32 ... steady_clock ... #else ... #endif block")
        self.assertIn(
            "clock_gettime(CLOCK_THREAD_CPUTIME_ID",
            re.sub(r"\s+", "", win32_else.group(1)),
            "clock_gettime(CLOCK_THREAD_CPUTIME_ID, ...) must be inside the POSIX #else branch",
        )

    def test_best_of_3_loop_prints_wall_and_gates_only_on_cpu(self):
        src = self._read_src()
        self.assertRegex(
            src,
            r"for\s*\(\s*int\s+\w+\s*=\s*0\s*;\s*\w+\s*<\s*3\s*;",
            "core_check.cpp must run a best-of-3 loop (run < 3)",
        )
        self.assertIn("std::min(", src, "core_check.cpp must select best timing with std::min(")
        self.assertRegex(
            src,
            r'std::printf\s*\(\s*"daw_stress_44k:[^"]*wall=',
            "daw_stress_44k printf must include wall=",
        )
        self.assertIn("cpuPct>=100.0", src, "core_check.cpp must gate on cpuPct>=100.0")
        self.assertNotRegex(
            src,
            r"if\s*\([^)]*[Ww]all[^)]*\)\s*\{[^}]*\+\+failures",
            "core_check.cpp must gate on cpuPct, not wall time",
        )

    def test_compile_and_run_parses_daw_stress_cpu_and_wall(self):
        self.assertIsNotNone(CC, "g++ or clang++ is required")
        with tempfile.TemporaryDirectory(prefix="m2_runcheck_") as td:
            for extra_flags, expect_stress in (([], False), (["-DGMK_DK_BRIDGE"], True)):
                exe = os.path.join(td, "core_check_dk" if expect_stress else "core_check")
                cmd = [
                    CC,
                    "-std=c++17",
                    "-O2",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    *extra_flags,
                    f"-I{os.path.join(BASE_DIR, 'source')}",
                    f"-I{os.path.join(BASE_DIR, 'tests')}",
                    CORE_CHECK_CPP,
                    "-o",
                    exe,
                ]
                res = subprocess.run(cmd, capture_output=True, text=True)
                self.assertEqual(
                    res.returncode,
                    0,
                    f"compile failed ({extra_flags}):\n{res.stdout}\n{res.stderr}",
                )
                run = subprocess.run([exe], capture_output=True, text=True)
                self.assertEqual(
                    run.returncode,
                    0,
                    f"run failed ({extra_flags}):\n{run.stdout}\n{run.stderr}",
                )
                if expect_stress:
                    m = re.search(
                        r"^daw_stress_44k:.*\bcpu=(\d+(?:\.\d+)?)%.*\bwall=(\d+(?:\.\d+)?)(ms|s)\b",
                        run.stdout,
                        re.MULTILINE,
                    )
                    self.assertIsNotNone(
                        m,
                        f"Missing parseable daw_stress_44k cpu=/wall= line in:\n{run.stdout}",
                    )
                    cpu_pct = float(m.group(1))
                    wall_val = float(m.group(2))
                    self.assertTrue(math.isfinite(cpu_pct) and 0.0 <= cpu_pct < 100.0, f"bad cpu={cpu_pct}")
                    self.assertTrue(math.isfinite(wall_val) and wall_val >= 0.0, f"bad wall={wall_val}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
