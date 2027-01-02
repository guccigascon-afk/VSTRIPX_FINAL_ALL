#!/usr/bin/env python3
"""Regression tests for MP566 Blind Exam Kit bugs (Bus #272 #8303452596):

1. BUG #1 [HIGH] daw_torture.cpp settle() early-exited after 1 block (42.7 ms)
   on AC-coupled silent circuits while CompModel::pots_ was still slewing
   (kPotMaxSlewPerSec = 4.0, kPotTauSec = 0.015 -> ~0.40 s), causing false
   knobs > 1e-3 failures when switching modes.
2. BUG #2 [CRITICAL] Cold reset()/setPotsRt()/setPots()/recomputeDC() before
   prepare() (triggered by pluginval / Open plugin (cold) calling
   releaseResources() -> engine.reset() before prepareToPlay()) dereferenced
   gmkdk::Model::c == nullptr -> SIGSEGV.

Usage: test_mp566_kit_bugs.py [gmk.py]
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT = pathlib.Path(__file__).resolve().parents[1]
DK_RT = KIT / "templates" / "gmk_dk_runtime.h"
DAW_TORTURE_CPP = KIT / "tools" / "extra" / "daw_torture.cpp"
EXTRA_DIR = KIT / "tools" / "extra"
TOOLS_DIR = KIT / "tools"

if str(EXTRA_DIR) not in sys.path:
    sys.path.insert(0, str(EXTRA_DIR))
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import daw_torture  # noqa: E402


_MOCK_AC_POT_SLEW_DSPCORE = r"""#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>

namespace vdl_comp {
static constexpr int kParamCount = 2;
static constexpr const char* kId[kParamCount] = {"config", "pot_gain"};
static constexpr float kMin[kParamCount] = {0.0f, 0.0f};
static constexpr float kMax[kParamCount] = {1.0f, 1.0f};
static constexpr float kDefault[kParamCount] = {0.0f, 0.0f};

struct FakeModel {
    long fails = 0;
};

struct CompModel {
    static constexpr double kVfsIn = 1.0;
    static constexpr double kPotTauSec = 0.015;
    static constexpr double kPotMaxSlewPerSec = 4.0;
    std::array<std::array<FakeModel, 2>, 2> dk_{};
    double rate_ = 48000.0;
    double pot_ = 0.5, potTarget_ = 0.5;
    double potCoeff_ = 0.0, potMaxStep_ = 0.0;
    int cfg_ = 0;
    bool primed_ = false, potsMoving_ = false;
    double modePot_[2] = {0.5, 0.5};

    void prepare(double sr) noexcept {
        rate_ = std::max(sr, 1.0);
        potCoeff_ = 1.0 - std::exp(-1.0 / (kPotTauSec * rate_));
        potMaxStep_ = kPotMaxSlewPerSec / rate_;
        pot_ = potTarget_ = 0.5;
        modePot_[0] = modePot_[1] = 0.5;
        cfg_ = 0;
        primed_ = false;
        potsMoving_ = false;
    }

    void reset() noexcept {
        pot_ = potTarget_;
        modePot_[0] = modePot_[1] = pot_;
        primed_ = false;
        potsMoving_ = false;
    }

    void process(float* const* ch, int nch, int n, const float* p, bool) noexcept {
        const int wantCfg = std::clamp(int(std::lround(p[0])), 0, 1);
        const double target = std::isfinite(p[1]) ? std::clamp(double(p[1]), 0.0, 1.0) : 0.5;
        if (std::abs(target - potTarget_) > 1e-6) {
            potTarget_ = target;
            potsMoving_ = true;
        }
        if (!primed_) {
            pot_ = potTarget_;
            potsMoving_ = false;
            cfg_ = wantCfg;
            modePot_[0] = modePot_[1] = pot_;
        } else if (wantCfg != cfg_) {
            cfg_ = wantCfg;
#ifndef SIMULATE_STALE_MODE_POT_BUG
            modePot_[cfg_] = pot_;
#endif
        }
        for (int i = 0; i < n; ++i) {
            primed_ = true;
            if (potsMoving_) {
                double delta = potCoeff_ * (potTarget_ - pot_);
                delta = std::clamp(delta, -potMaxStep_, potMaxStep_);
                double nxt = std::clamp(pot_ + delta, 0.0, 1.0);
                if (std::abs(potTarget_ - nxt) < 1e-6 && std::abs(potTarget_ - pot_) <= potMaxStep_) {
                    nxt = potTarget_;
                    potsMoving_ = false;
                }
                pot_ = nxt;
#ifndef SIMULATE_STALE_MODE_POT_BUG
                modePot_[cfg_] = pot_;
#endif
            }
            // AC-coupled: zero input -> exact zero output even while pot_ is slewing
            const double gain = 0.1 + 10.0 * modePot_[cfg_];
            for (int c = 0; c < nch; ++c) {
                const float x = ch[c][i];
                ch[c][i] = (std::isfinite(x) && std::abs(x) <= 1e6f) ? std::clamp(float(double(x) * gain), -16.0f, 16.0f) : 0.0f;
            }
        }
    }
};

struct Runtime { CompModel model; };
struct Block { Runtime runtime; };

struct Engine {
    Block block;
    void prepare(double sr) noexcept { block.runtime.model.prepare(sr); }
    void reset() noexcept { block.runtime.model.reset(); }
    void process(float* const* ch, int nch, int n, const float* p, bool bypass) noexcept {
        block.runtime.model.process(ch, nch, n, p, bypass);
    }
};
}
"""


_COLD_RESET_DRIVER_CPP = r"""#include <cmath>
#include <cstdio>
#include "gmk_dk_runtime.h"

int main() {
    // 1. Direct gmkdk::Model cold calls before prepare() (c == nullptr)
    gmkdk::Model m;
    double pots[2] = {0.25, 0.75};
    m.setPotsRt(pots);
    m.setPotsRt(nullptr);
    m.setPots(pots, true);
    m.setPots(nullptr, true);
    if (m.recomputeDC()) {
        std::fprintf(stderr, "FAIL: recomputeDC() returned true on unprepared Model\n");
        return 1;
    }
    m.resetStatesToDC();
    if (m.fails != 0) {
        std::fprintf(stderr, "FAIL: unprepared Model calls incremented fails=%ld\n", m.fails);
        return 1;
    }
    std::printf("COLD_MODEL_OK\n");
    return 0;
}
"""


class TestMp566KitBugs(unittest.TestCase):
    def _compile_and_run(self, cpp_path, exe_path, includes, extra_flags=(), args=()):
        cmd = [
            "g++", "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
            *[f"-I{inc}" for inc in includes],
            *extra_flags,
            str(cpp_path), "-o", str(exe_path),
        ]
        build = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        self.assertEqual(build.returncode, 0, f"Compile failed:\n{build.stderr}")
        return subprocess.run([str(exe_path), *args], capture_output=True, text=True, timeout=30)

    def test_bug1_daw_torture_ac_coupled_pot_slew_settle(self):
        td = tempfile.mkdtemp(prefix="gmk_mp566_bug1_")
        try:
            td_path = pathlib.Path(td)
            (td_path / "DspCore.h").write_text(_MOCK_AC_POT_SLEW_DSPCORE, encoding="utf-8")

            # Clean AC-coupled model with CompModel pot slew (4.0/s, tau=15ms): must PASS all 4 seeds
            exe_ok = td_path / "daw_torture_ok"
            for seed in range(4):
                run = self._compile_and_run(
                    DAW_TORTURE_CPP, exe_ok, [td_path], args=(str(seed),)
                ) if seed == 0 else subprocess.run(
                    [str(exe_ok), str(seed)], capture_output=True, text=True, timeout=30
                )
                self.assertEqual(run.returncode, 0, f"seed {seed} crashed:\n{run.stderr}")
                errs = daw_torture.judge(run.stdout)
                self.assertEqual(errs, [], f"seed {seed} false FAIL on AC-coupled pot slew:\n{errs}\n{run.stdout}")

            # Stale-mode-pot bug MUST still be caught (fix must not weaken daw_torture)
            exe_bad = td_path / "daw_torture_bad"
            run_bad = self._compile_and_run(
                DAW_TORTURE_CPP, exe_bad, [td_path],
                extra_flags=("-DSIMULATE_STALE_MODE_POT_BUG=1",),
                args=("0",),
            )
            self.assertEqual(run_bad.returncode, 0, run_bad.stderr)
            errs_bad = daw_torture.judge(run_bad.stdout)
            self.assertTrue(
                any("mode switched on after a knob had moved" in e for e in errs_bad),
                f"Expected daw_torture to catch stale-mode-pot bug, got: {errs_bad}\n{run_bad.stdout}",
            )
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_bug2_cold_reset_and_unprepared_dk_no_segfault(self):
        td = tempfile.mkdtemp(prefix="gmk_mp566_bug2_")
        try:
            td_path = pathlib.Path(td)
            # 1. Direct gmkdk::Model cold calls under ASan/UBSan
            driver = td_path / "cold_model.cpp"
            driver.write_text(_COLD_RESET_DRIVER_CPP, encoding="utf-8")
            run = self._compile_and_run(driver, td_path / "cold_model", [DK_RT.parent])
            self.assertEqual(run.returncode, 0, f"Cold gmkdk::Model crashed:\n{run.stdout}\n{run.stderr}")
            self.assertIn("COLD_MODEL_OK", run.stdout)

            # 2. Verify bridge.py emitted CompModel guards lastOsRate_ <= 0.0 on reset/setPot/setTargets/processFrame
            bridge_src = (KIT / "tools" / "gmk" / "dk" / "bridge.py").read_text(encoding="utf-8")
            self.assertIn("if (lastOsRate_ <= 0.0)", bridge_src, "bridge.py missing cold lastOsRate_ <= 0.0 guard")
            # Check specifically inside CompModel::reset() before applyPots()
            reset_idx = bridge_src.index("void reset() noexcept {{")
            # Find the CompModel::reset() (the one containing applyPots())
            cm_reset_idx = bridge_src.index("applyPots();", reset_idx)
            cm_reset_hdr = bridge_src.rfind("void reset() noexcept {{", 0, cm_reset_idx)
            reset_snippet = bridge_src[cm_reset_hdr:cm_reset_idx]
            self.assertIn(
                "if (lastOsRate_ <= 0.0) return;",
                reset_snippet,
                "CompModel::reset() must guard lastOsRate_ <= 0.0 before applyPots()",
            )
        finally:
            shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
