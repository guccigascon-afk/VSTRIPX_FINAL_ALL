#!/usr/bin/env python3
"""CARD-2 [HIGH] DK runtime div0 / NaN guard regression tests.

Verifies against the bundled gmk_dk_runtime.h with ASan + UBSan
(including -fsanitize=float-divide-by-zero -fno-sanitize-recover=all):
  1. chanBias() in 01_preamble_simd.h: guards d.c[2] <= 0 / non-finite and
     d.c[1] == 0 / non-finite before dividing (no div0 / NaN), while preserving
     valid magnetization bias.
  2. gridCurrent() in 01_preamble_simd.h: guards cg <= 0 / non-finite and
     s_ <= 0 / non-finite before dividing dig = xi * ig / s_ * sg (including
     subnormal underflow of log1p(ea) / cg to 0.0).
  3. InnerSteps::prepare() in 04b_inner_steps.h: guards tap sum, sampleRate <= 0
     or non-finite, meanGain(wLo/wHi) == 0, and det == 0 (e.g. extreme
     sampleRate = 1e15) with clean finite fallback, while preserving droop EQ
     at valid sample rates (96 kHz).

Usage: python3 -I gearmodkit/kit/tests/test_card2_dk_rt_div0_guards.py
"""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
RUNTIME_HDR = KIT / "templates" / "gmk_dk_runtime.h"
INNER_STEPS_HDR = KIT / "templates" / "dk_rt" / "04b_inner_steps.h"

CPP_HARNESS = r"""
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstring>
#include <limits>
#include <sstream>
#include <string>
#include <vector>
#if defined(__SSE__)
#include <xmmintrin.h>
#endif

#define private public
#include "gmk_dk_runtime.h"
#undef private

static gmkdk::Dev makeChanDev(double c1, double c2) {
    gmkdk::Dev d{};
    d.kind = 12;
    d.p[0] = 1.5;    // Bs
    d.p[1] = 0.5;    // Br
    d.p[2] = 50.0;   // Hc
    d.p[3] = 1e-4;   // A
    d.p[4] = 0.05;   // Lm
    d.p[5] = 0.0;    // Lg
    d.p[6] = 100.0;  // N
    d.p[7] = 1.0;    // k
    d.c[0] = d.p[2] * (d.p[0] / d.p[1] - 1.0);
    d.c[1] = c1;
    d.c[2] = c2;
    d.c[3] = 0.0;
    return d;
}

static gmkdk::Config makeMiniRcConfig() {
    gmkdk::Config cfg{};
    cfg.name = "mini_rc";
    cfg.M = 1;
    cfg.ns = 1;
    cfg.nv = 0;
    cfg.G0 = {{0, 0, 1e-3}};
    cfg.U = {{0, 0, 1e-7}};
    cfg.Q = {{0, 0, 1.0}};
    cfg.bu = {{0, 0, 1e-3}};
    cfg.d = {{0, 0, 1.0}};
    cfg.npotgroups = 0;
    return cfg;
}

static int test_chan_bias_guards() {
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const double pinf = std::numeric_limits<double>::infinity();

    // 1. d.c[2] == 0.0
    {
        auto d = makeChanDev(100.0, 0.0);
        gmkdk::chanBias(d, 0.05);
        if (!std::isfinite(d.p[9]) || !std::isfinite(d.p[10]) || d.p[9] != 0.0 || d.p[10] != 0.0) {
            std::fprintf(stderr, "FAIL chanBias c2=0: p9=%g p10=%g\n", d.p[9], d.p[10]);
            return 1;
        }
    }
    // 2. d.c[1] == 0.0
    {
        auto d = makeChanDev(0.0, 5e-4);
        gmkdk::chanBias(d, 0.05);
        if (!std::isfinite(d.p[9]) || !std::isfinite(d.p[10]) || d.p[9] != 0.0 || d.p[10] != 0.0) {
            std::fprintf(stderr, "FAIL chanBias c1=0: p9=%g p10=%g\n", d.p[9], d.p[10]);
            return 1;
        }
    }
    // 3. Negative / non-finite c[1], c[2]
    {
        auto d1 = makeChanDev(100.0, -5e-4);
        gmkdk::chanBias(d1, 0.05);
        auto d2 = makeChanDev(qnan, 5e-4);
        gmkdk::chanBias(d2, 0.05);
        auto d3 = makeChanDev(100.0, pinf);
        gmkdk::chanBias(d3, 0.05);
        if (!std::isfinite(d1.p[9]) || !std::isfinite(d2.p[9]) || !std::isfinite(d3.p[9])) {
            std::fprintf(stderr, "FAIL chanBias bad c1/c2 non-finite\n");
            return 1;
        }
    }
    // 4. Valid core still magnetizes cleanly
    {
        auto d = makeChanDev(1.0 / (100.0 * 1e-4), 0.05 / 100.0);
        gmkdk::chanBias(d, 0.05);
        if (!std::isfinite(d.p[9]) || !std::isfinite(d.p[10]) || !(std::fabs(d.p[9]) > 0.0)) {
            std::fprintf(stderr, "FAIL chanBias valid: p9=%g p10=%g\n", d.p[9], d.p[10]);
            return 1;
        }
    }
    std::printf("PASS chan_bias_guards\n");
    return 0;
}

static int test_grid_current_guards() {
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    double ig = -1.0, dig = -1.0;

    // 1. Underflow s_ == 0.0 while a = cg * vgk > -14.0 (e.g. under DAW ScopedNoDenormals FTZ)
#if defined(__SSE__)
    const unsigned int prevFtz = _MM_GET_FLUSH_ZERO_MODE();
    _MM_SET_FLUSH_ZERO_MODE(_MM_FLUSH_ZERO_ON);
#endif
    gmkdk::gridCurrent(-13.0 / 1e308, 1e-4, 1.5, 1e308, ig, dig);
#if defined(__SSE__)
    _MM_SET_FLUSH_ZERO_MODE(prevFtz);
#endif
    if (!std::isfinite(ig) || !std::isfinite(dig) || ig != 0.0 || dig != 0.0) {
        std::fprintf(stderr, "FAIL gridCurrent s_=0 underflow: ig=%g dig=%g\n", ig, dig);
        return 1;
    }

    // 2. cg == 0.0
    ig = -1.0; dig = -1.0;
    gmkdk::gridCurrent(1.0, 1e-4, 1.5, 0.0, ig, dig);
    if (!std::isfinite(ig) || !std::isfinite(dig) || ig != 0.0 || dig != 0.0) {
        std::fprintf(stderr, "FAIL gridCurrent cg=0: ig=%g dig=%g\n", ig, dig);
        return 1;
    }

    // 3. cg < 0.0 with a > 40.0 (vgk < 0) and NaN vgk
    ig = -1.0; dig = -1.0;
    gmkdk::gridCurrent(-50.0, 1e-4, 1.5, -1.0, ig, dig);
    if (!std::isfinite(ig) || !std::isfinite(dig) || ig != 0.0 || dig != 0.0) {
        std::fprintf(stderr, "FAIL gridCurrent cg<0: ig=%g dig=%g\n", ig, dig);
        return 1;
    }
    gmkdk::gridCurrent(qnan, 1e-4, 1.5, 10.0, ig, dig);
    if (!std::isfinite(ig) || !std::isfinite(dig)) {
        std::fprintf(stderr, "FAIL gridCurrent NaN: ig=%g dig=%g\n", ig, dig);
        return 1;
    }

    // 4. Valid operating point still produces positive ig and dig
    gmkdk::gridCurrent(1.0, 1e-4, 1.5, 10.0, ig, dig);
    if (!std::isfinite(ig) || !std::isfinite(dig) || !(ig > 0.0) || !(dig > 0.0)) {
        std::fprintf(stderr, "FAIL gridCurrent valid: ig=%g dig=%g\n", ig, dig);
        return 1;
    }
    std::printf("PASS grid_current_guards\n");
    return 0;
}

static int test_inner_steps_guards() {
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const auto cfg = makeMiniRcConfig();

    // 1. sampleRate == 0.0
    {
        gmkdk::InnerSteps m;
        m.steps = 3;
        m.prepare(cfg, 0.0);
        const double y = m.process(0.25);
        if (!std::isfinite(m.f0) || !std::isfinite(m.f1) || !std::isfinite(m.f2) || !std::isfinite(y)) {
            std::fprintf(stderr, "FAIL InnerSteps sr=0: f=(%g,%g,%g) y=%g\n", m.f0, m.f1, m.f2, y);
            return 1;
        }
    }
    // 2. sampleRate < 0.0 and NaN
    {
        gmkdk::InnerSteps m1, m2;
        m1.steps = 3;
        m1.prepare(cfg, -48000.0);
        m2.steps = 3;
        m2.prepare(cfg, qnan);
        if (!std::isfinite(m1.f0) || !std::isfinite(m1.f1) || !std::isfinite(m1.f2) ||
            !std::isfinite(m2.f0) || !std::isfinite(m2.f1) || !std::isfinite(m2.f2)) {
            std::fprintf(stderr, "FAIL InnerSteps sr<=0/NaN non-finite\n");
            return 1;
        }
    }
    // 3. Extreme sampleRate = 1e15 triggers det == 0.0 -> identity fallback
    {
        gmkdk::InnerSteps m;
        m.steps = 3;
        m.prepare(cfg, 1e15);
        const double y = m.process(0.25);
        if (!std::isfinite(m.f0) || !std::isfinite(m.f1) || !std::isfinite(m.f2) ||
            m.f0 != 1.0 || m.f1 != 0.0 || m.f2 != 0.0 || !std::isfinite(y)) {
            std::fprintf(stderr, "FAIL InnerSteps det=0: f=(%g,%g,%g) y=%g\n", m.f0, m.f1, m.f2, y);
            return 1;
        }
    }
    // 4. Normal 96 kHz keeps droop EQ active (f0 != 1.0) and finite
    {
        gmkdk::InnerSteps m;
        m.steps = 3;
        m.prepare(cfg, 96000.0);
        const double y = m.process(0.25);
        if (!std::isfinite(m.f0) || !std::isfinite(m.f1) || !std::isfinite(m.f2) ||
            !(std::fabs(m.f0 - 1.0) > 1e-6) || !std::isfinite(y)) {
            std::fprintf(stderr, "FAIL InnerSteps 96k: f=(%g,%g,%g) y=%g\n", m.f0, m.f1, m.f2, y);
            return 1;
        }
    }
    std::printf("PASS inner_steps_guards\n");
    return 0;
}

int main() {
    int rc = 0;
    rc |= test_chan_bias_guards();
    rc |= test_grid_current_guards();
    rc |= test_inner_steps_guards();
    if (rc == 0) std::printf("ALL_CARD2_GUARDS_PASS\n");
    return rc;
}
"""


class TestCard2DkRtDiv0Guards(unittest.TestCase):
    def test_div0_and_nan_guards_asan_ubsan(self):
        self.assertTrue(RUNTIME_HDR.is_file(), f"Missing {RUNTIME_HDR}")
        cxx = shutil.which("g++") or shutil.which("clang++")
        self.assertIsNotNone(cxx, "Need g++ or clang++ for CARD-2 C++ regression test")

        with tempfile.TemporaryDirectory(prefix="gmk_card2_") as td:
            td_path = Path(td)
            src = td_path / "card2_harness.cpp"
            exe = td_path / "card2_harness"
            src.write_text(CPP_HARNESS, encoding="utf-8")

            cmd = [
                cxx,
                "-std=c++17",
                "-O1",
                "-DGMK_DK_NV_ONLY=1",
                "-DGMK_DEV_MASK=1u",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fsanitize=address,undefined,float-divide-by-zero",
                "-fno-sanitize-recover=all",
                f"-I{KIT / 'templates'}",
                str(src),
                "-o",
                str(exe),
            ]
            comp = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            self.assertEqual(
                comp.returncode,
                0,
                f"C++ compile failed:\nSTDOUT:\n{comp.stdout}\nSTDERR:\n{comp.stderr}",
            )

            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(
                run.returncode,
                0,
                f"C++ harness failed (rc={run.returncode}):\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}",
            )
            self.assertIn("PASS chan_bias_guards", run.stdout)
            self.assertIn("PASS grid_current_guards", run.stdout)
            self.assertIn("PASS inner_steps_guards", run.stdout)
            self.assertIn("ALL_CARD2_GUARDS_PASS", run.stdout)

    def test_inner_steps_tap_sum_guard_present(self):
        text = INNER_STEPS_HDR.read_text(encoding="utf-8")
        self.assertIn("tap[i][k] /= sum;", text)
        self.assertIn("std::isfinite(sum)", text)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
