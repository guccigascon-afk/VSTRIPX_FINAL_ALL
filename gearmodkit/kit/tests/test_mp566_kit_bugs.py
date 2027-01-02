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
    gmkdk::Model mR;
    double pots[2] = {0.25, 0.75};
    double yL = 1.0, yR = 1.0;

    m.setEc(0.1);
    if (m.dcOutOffset() != 0.0 || m.portBlocks() != 0 || m.tubeKernelIters() != 0) {
        std::fprintf(stderr, "FAIL: unprepared Model metadata getters non-zero\n");
        return 1;
    }
    m.setRtMode(true);
    m.prepareGainAt();
    if (m.tableOn()) {
        std::fprintf(stderr, "FAIL: unprepared Model tableOn() returned true\n");
        return 1;
    }
    m.setTable(true);
    if (m.tableOn()) {
        std::fprintf(stderr, "FAIL: setTable(true) enabled table on unprepared Model\n");
        return 1;
    }
    m.setPotsRt(pots);
    m.setPotsRt(nullptr);
    m.setPots(pots, true);
    m.setPots(nullptr, true);
    m.setPots(pots, false);
    if (m.recomputeDC()) {
        std::fprintf(stderr, "FAIL: recomputeDC() returned true on unprepared Model\n");
        return 1;
    }
    m.resetStatesToDC();
    m.resetToDC();
    if (m.gainAt(1000.0) != 0.0) {
        std::fprintf(stderr, "FAIL: gainAt(1000.0) returned non-zero on unprepared Model\n");
        return 1;
    }
    if (m.tubeStep(mR, 0.5, -0.5, yL, yR)) {
        std::fprintf(stderr, "FAIL: tubeStep() returned true on unprepared Model\n");
        return 1;
    }
    if (m.process(0.5) != 0.0 || m.processSample(0.5) != 0.0) {
        std::fprintf(stderr, "FAIL: process()/processSample() returned non-zero on unprepared Model\n");
        return 1;
    }
    m.processStereo(mR, 0.5, -0.5, yL, yR);
    if (yL != 0.0 || yR != 0.0) {
        std::fprintf(stderr, "FAIL: processStereo() returned non-zero on unprepared Model\n");
        return 1;
    }
    if (m.fails != 0) {
        std::fprintf(stderr, "FAIL: unprepared Model non-newton calls incremented fails=%ld\n", m.fails);
        return 1;
    }

    const double yfn = m.processFullNewton(0.5);
    if (yfn != 0.0 || m.fails != 1) {
        std::fprintf(stderr, "FAIL: processFullNewton(0.5) on unprepared Model returned %.6g with fails=%ld (expected 0.0 and 1)\n", yfn, m.fails);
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
        build = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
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

            # 2. Emit, compile, and run a real generated CompModel.h (cold calls before prepare(), then after prepare())
            from gmk.dk.bridge import dk_bridge  # noqa: E402
            net_path = td_path / "mp566_cold.net"
            lib_path = td_path / "mp566_cold.lib"
            dsp_dir = td_path / "dsp"
            src_dir = dsp_dir / "source"
            src_dir.mkdir(parents=True, exist_ok=True)
            net_path.write_text("R1 R 1k 1=IN 2=OUT\nD1 D DTEST A=OUT K=0V\n", encoding="utf-8")
            lib_path.write_text(
                "* gmk: UNVERIFIED src=test\n.MODEL DTEST D (IS=1e-14 N=1.2 RS=0.5 EG=1.11 XTI=3.0 TNOM=27.0)\n",
                encoding="utf-8",
            )
            (src_dir / "Params.h").write_text(
                "#pragma once\ninline constexpr int kParamCount=1;\nstatic_assert(kParamCount>0,\"ok\");\n",
                encoding="utf-8",
            )
            (src_dir / "Block.h").write_text("#pragma once\n", encoding="utf-8")
            (src_dir / "Transport.h").write_text(
                "#pragma once\n"
                "namespace vdl {\n"
                "inline constexpr int kBM = 2;\n"
                "inline constexpr int kBE = 1;\n"
                "template<int A, int B> struct Up2 {\n"
                "    explicit Up2(int) {}\n"
                "    void reset() noexcept {}\n"
                "    void process(float x, float& y0, float& y1) noexcept { y0 = x; y1 = x; }\n"
                "};\n"
                "template<int A, int B> struct Down2 {\n"
                "    explicit Down2(int) {}\n"
                "    void reset() noexcept {}\n"
                "    float process(float x0, float x1) noexcept { return 0.5f * (x0 + x1); }\n"
                "};\n"
                "}\n",
                encoding="utf-8",
            )
            opt = {
                "--board": None, "--set": "", "--close": "", "--gnd": "0V,GND", "--map": "",
                "--models": str(lib_path), "--load": "", "--in": "IN", "--out": "OUT", "--f": "1000",
                "--levels": "0", "--per": "30", "--ana": "10", "--ppc": "auto", "--csv": None,
                "--print": "", "--rs": "0", "--core": "on", "--at": "", "--linearize": "",
                "--param": None, "--target": None, "--fit": "", "--config": "MAIN=",
                "--outdir": str(dsp_dir), "--name": "tmod", "--table": "", "--table-fs": "",
                "--table-vin": "", "--opamp": "", "--os": "4", "--os-max": None,
                "--inner-steps": "0", "--stereo-link": "", "--vfs-in": "1", "--vfs-out": "1",
                "--names": "", "--cut": "", "--no-sym-fold": True, "--temp": "27",
                "--knob-report": "off",
            }
            dk_bridge(str(net_path), opt)
            cm_driver = td_path / "cold_comp_model.cpp"
            cm_driver.write_text(
                "#include <cmath>\n"
                "#include <cstdio>\n"
                "#include <limits>\n"
                "#include \"CompModel.h\"\n"
                "int main() {\n"
                "    vdl_comp::CompModel cm;\n"
                "    vdl_comp::ModelTargets mt;\n"
                "    mt.config = 0;\n"
                "    mt.usePots = true;\n"
                "    mt.pot[0] = 0.25f;\n"
                "    float in[2] = {0.25f, -0.25f};\n"
                "    float out[2] = {9.0f, 9.0f};\n"
                "    cm.reset();\n"
                "    cm.setPot(0, 0.25);\n"
                "    cm.setTargets(mt);\n"
                "    cm.processFrame(in, nullptr, out, 2);\n"
                "    if (out[0] != 0.0f || out[1] != 0.0f) {\n"
                "        std::fprintf(stderr, \"FAIL: cold CompModel::processFrame returned %g %g\\n\", out[0], out[1]);\n"
                "        return 1;\n"
                "    }\n"
                "    cm.prepare(96000.0);\n"
                "    cm.reset();\n"
                "    cm.setPot(0, 0.75);\n"
                "    mt.pot[0] = 0.75f;\n"
                "    cm.setTargets(mt);\n"
                "    cm.processFrame(in, nullptr, out, 2);\n"
                "    if (!std::isfinite(out[0]) || !std::isfinite(out[1])) {\n"
                "        std::fprintf(stderr, \"FAIL: warm CompModel::processFrame returned non-finite %g %g\\n\", out[0], out[1]);\n"
                "        return 1;\n"
                "    }\n"
                "    {\n"
                "        auto& m = cm.dk_[0][0];\n"
                "        const long f0 = m.fails;\n"
                "        const long it0 = m.iters;\n"
                "        const double yHi = m.processFullNewton(1e12);\n"
                "        const double yNan = m.processFullNewton(std::numeric_limits<double>::quiet_NaN());\n"
                "        const double yInf = m.processFullNewton(std::numeric_limits<double>::infinity());\n"
                "        if (yHi != 0.0 || yNan != 0.0 || yInf != 0.0 || m.fails != f0 + 3 || m.iters != it0) {\n"
                "            std::fprintf(stderr, \"FAIL: processFullNewton kMaxIn guard failed (y=%.6g,%.6g,%.6g fails=%ld->%ld iters=%ld->%ld)\\n\", yHi, yNan, yInf, f0, m.fails, it0, m.iters);\n"
                "            return 1;\n"
                "        }\n"
                "    }\n"
                "    std::printf(\"COLD_COMP_MODEL_OK\\n\");\n"
                "    return 0;\n"
                "}\n",
                encoding="utf-8",
            )
            cm_run = self._compile_and_run(cm_driver, td_path / "cold_comp_model", [src_dir])
            self.assertEqual(cm_run.returncode, 0, f"Cold CompModel crashed:\n{cm_run.stdout}\n{cm_run.stderr}")
            self.assertIn("COLD_COMP_MODEL_OK", cm_run.stdout)
        finally:
            shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
