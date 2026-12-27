#!/usr/bin/env python3
"""M2 Item 2 (SMW-POTS bounds guard) & Item 4 (WALLCLOCK best-of-3 thread CPU time) tests.

Stdlib-only, unittest-based, complies with test_selftest_contract.py.
"""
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
RUNTIME_H = os.path.join(KIT, "templates", "gmk_dk_runtime.h")
BASE_DIR = os.path.join(REPO, "gearmodkit", "VDL_COMP_DSP_Base_1_0_4")
CORE_CHECK_CPP = os.path.join(BASE_DIR, "tests", "core_check.cpp")

CC = shutil.which("g++") or shutil.which("clang++")


SMW_TEST_CPP = r"""
#include <cmath>
#include <cstdio>
#include <vector>
#include "gmk_dk_runtime.h"

int main() {
    gmkdk::Config cfg;
    cfg.name = "smw33";
    cfg.M = 1;
    cfg.ns = 0;
    cfg.nv = 0;
    cfg.G0 = {{0, 0, 1.0}};
    cfg.bu = {{0, 0, 1.0}};
    cfg.d = {{0, 0, 1.0}};
    cfg.npotgroups = 33;
    cfg.pot0.assign(33, 0.5);
    for (int g = 0; g < 33; ++g) {
        cfg.pots.push_back({0, -1, 1000.0, 0, g});
    }

    // Build without accessing private members via pot[] check through second Config with 33 groups and 0 pots
    gmkdk::Config cfgNoPots;
    cfgNoPots.name = "smw33_grp";
    cfgNoPots.M = 1;
    cfgNoPots.ns = 0;
    cfgNoPots.nv = 0;
    cfgNoPots.G0 = {{0, 0, 1.0}};
    cfgNoPots.bu = {{0, 0, 1.0}};
    cfgNoPots.d = {{0, 0, 1.0}};
    cfgNoPots.npotgroups = 33;
    cfgNoPots.pot0.assign(33, 0.5);
    // Single pot on group 32 so anyChanged triggers even when only pot[32] moves
    cfgNoPots.pots.push_back({0, -1, 1000.0, 0, 32});

    int failures = 0;
    {
        std::vector<double> init(33, 0.5), moved(33, 0.5);
        moved[32] = 0.8;
        gmkdk::Model m;
        m.prepare(cfgNoPots, 48000.0, init.data());
        const long f0 = m.fails;
        m.setPotsRt(moved.data());
        if (m.fails <= f0) {
            std::printf("FAIL: npotgroups=33 did not increment fails (before=%ld after=%ld)\n", f0, m.fails);
            ++failures;
        }
        // Check pot[32] stayed at 0.5 by running a second setPotsRt with moved[32]=0.5 and verifying no spurious change?
        // Actually use private access check in test_smw_priv.cpp too.
    }
    {
        std::vector<double> init(33, 0.5), moved(33, 0.7);
        gmkdk::Model m;
        m.prepare(cfg, 48000.0, init.data());
        const long f0 = m.fails;
        m.setPotsRt(moved.data());
        if (m.fails <= f0) {
            std::printf("FAIL: npe=33 did not increment fails (before=%ld after=%ld)\n", f0, m.fails);
            ++failures;
        }
    }
    return failures ? 1 : 0;
}
"""

SMW_PRIV_CPP = r"""
#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdio>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>
#define private public
#include "gmk_dk_runtime.h"
#undef private

int main() {
    gmkdk::Config cfg;
    cfg.name = "smw33_priv";
    cfg.M = 1;
    cfg.ns = 0;
    cfg.nv = 0;
    cfg.G0 = {{0, 0, 1.0}};
    cfg.bu = {{0, 0, 1.0}};
    cfg.d = {{0, 0, 1.0}};
    cfg.npotgroups = 33;
    cfg.pot0.assign(33, 0.5);
    cfg.pots.push_back({0, -1, 1000.0, 0, 32});

    std::vector<double> init(33, 0.5), moved(33, 0.9);
    gmkdk::Model m;
    m.prepare(cfg, 48000.0, init.data());
    const std::vector<double> beforePot = m.pot;
    const long f0 = m.fails;
    m.setPotsRt(moved.data());

    int failures = 0;
    if (m.fails != f0 + 1) {
        std::printf("FAIL: expected fails=%ld got %ld\n", f0 + 1, m.fails);
        ++failures;
    }
    for (int g = 0; g < 33; ++g) {
        if (m.pot[size_t(g)] != beforePot[size_t(g)]) {
            std::printf("FAIL: pot[%d] mutated from %.6f to %.6f\n", g, beforePot[size_t(g)], m.pot[size_t(g)]);
            ++failures;
            break;
        }
    }
    // Also test npe=33 with npotgroups=1 (would overflow double D[kMaxSmwPots] if unguarded)
    gmkdk::Config cfgNpe;
    cfgNpe.name = "npe33";
    cfgNpe.M = 1;
    cfgNpe.ns = 0;
    cfgNpe.nv = 0;
    cfgNpe.G0 = {{0, 0, 1.0}};
    cfgNpe.bu = {{0, 0, 1.0}};
    cfgNpe.d = {{0, 0, 1.0}};
    cfgNpe.npotgroups = 1;
    cfgNpe.pot0 = {0.5};
    for (int i = 0; i < 33; ++i) cfgNpe.pots.push_back({0, -1, 1000.0, 0, 0});
    double p0 = 0.5, p1 = 0.8;
    gmkdk::Model m2;
    m2.prepare(cfgNpe, 48000.0, &p0);
    const long f2 = m2.fails;
    m2.setPotsRt(&p1);
    if (m2.fails != f2 + 1) {
        std::printf("FAIL: npe=33 expected fails=%ld got %ld\n", f2 + 1, m2.fails);
        ++failures;
    }
    if (m2.pot[0] != 0.5) {
        std::printf("FAIL: npe=33 mutated pot[0] to %.6f\n", m2.pot[0]);
        ++failures;
    }
    return failures ? 1 : 0;
}
"""


class TestM2SmwAndWallclock(unittest.TestCase):
    def test_set_pots_rt_rejects_exceeding_max_smw_pots(self):
        self.assertIsNotNone(CC, "g++ or clang++ required")
        with tempfile.TemporaryDirectory(prefix="m2_smw_") as td:
            inc = os.path.dirname(RUNTIME_H)
            for name, code in (("smw_pub.cpp", SMW_TEST_CPP), ("smw_priv.cpp", SMW_PRIV_CPP)):
                src = os.path.join(td, name)
                exe = os.path.join(td, name[:-4])
                with open(src, "w", encoding="utf-8") as f:
                    f.write(code)
                res = subprocess.run(
                    [CC, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{inc}", src, "-o", exe],
                    capture_output=True, text=True,
                )
                self.assertEqual(res.returncode, 0, f"compile failed for {name}:\n{res.stdout}\n{res.stderr}")
                run = subprocess.run([exe], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, f"{name} failed:\n{run.stdout}\n{run.stderr}")

    def test_core_check_wallclock_uses_best_of_3_thread_cpu_time(self):
        self.assertIsNotNone(CC, "g++ or clang++ required")
        with open(CORE_CHECK_CPP, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("CLOCK_THREAD_CPUTIME_ID", src, "core_check.cpp must use CLOCK_THREAD_CPUTIME_ID on POSIX")
        self.assertIn("clock_gettime", src, "core_check.cpp must call clock_gettime on POSIX")
        self.assertIn("_WIN32", src, "core_check.cpp must keep steady_clock fallback on _WIN32")
        self.assertIn("steady_clock", src, "core_check.cpp must keep steady_clock on _WIN32 and for wall=")
        # Must run best-of-3 loop
        self.assertRegex(src, r"for\s*\(\s*int\s+\w+\s*=\s*0\s*;\s*\w+\s*<\s*3\s*;", "core_check.cpp must run best-of-3 timing")
        self.assertIn("std::min(", src, "core_check.cpp must take best (minimum) timing across runs")
        self.assertIn("wall=", src, "core_check.cpp must print wall= on daw_stress_44k line")
        self.assertIn("cpuPct>=100.0", src, "core_check.cpp must keep cpuPct >= 100.0 check")
        self.assertIn("16.01f", src, "core_check.cpp must keep maxPk <= 16.01f check")
        self.assertRegex(src, r"armed\s*=\s*true;[\s\S]{0,200}e\.process\(", "armed=true must wrap e.process")

        # Compile and run core_check.cpp with -Wall -Wextra -Werror
        with tempfile.TemporaryDirectory(prefix="m2_wc_") as td:
            exe = os.path.join(td, "core_check")
            res = subprocess.run(
                [
                    CC, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                    f"-I{os.path.join(BASE_DIR, 'source')}",
                    f"-I{os.path.join(BASE_DIR, 'tests')}",
                    CORE_CHECK_CPP, "-o", exe,
                ],
                capture_output=True, text=True,
            )
            self.assertEqual(res.returncode, 0, f"core_check compile failed:\n{res.stdout}\n{res.stderr}")
            run = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, f"core_check run failed:\n{run.stdout}\n{run.stderr}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
