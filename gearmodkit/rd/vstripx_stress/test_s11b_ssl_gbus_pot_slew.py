#!/usr/bin/env python3
"""S11b (E-11): RT-safe pot smoother + slew-rate limiter for ssl_gbus RV2 (+20 dB makeup).

Stdlib unittest ONLY (zero pytest). Compiles C++17 drivers into /tmp with:
  - -std=c++17 -O3 -Wall -Wextra -Werror
  - -std=c++17 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-omit-frame-pointer

Verifies:
  1. RED baseline: raw stepped setPotsRt() slamming RV2 produces >12 dB spike on EC7 S2
     and large sample-to-sample jump discontinuity |y[i] - y[i-1]|.
  2. GREEN with gmkdk::PotSmoother:
     - zero NaN/Inf, zero Newton fails, zero RT heap allocations (operator new/delete guard)
     - per-sample pot delta strictly bounded <= maxSlewPerSec / sr + 1e-12
     - NaN/Inf targets ignored safely (no corrupted pot state)
     - EC7 S2 random step automation spike <= 12.0 dB and dramatic |Δy| reduction vs raw
     - RV2 0->1->0 slam eliminates click discontinuity vs raw and converges cleanly to 1.0 and 0.0
     - peak overshoot above current-pot steady-state gain is small and reported verbatim
     - ASan + UBSan (+ LSan) lane passes with rc=0
  3. bridge.py emits CompModel::smoothPots() with slew-rate clamping (potMaxStep_).
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
KIT_TEMPLATES = os.path.join(REPO, 'gearmodkit', 'kit', 'templates')
SSL_SRC = os.path.join(REPO, 'gearmodkit', 'evidence', 'exam_ssl_gbus', 'project', 'dsp', 'source')
KIT_TOOLS = os.path.join(REPO, 'gearmodkit', 'kit', 'tools')
if KIT_TOOLS not in sys.path:
    sys.path.insert(0, KIT_TOOLS)

CPP_DRIVER = r'''
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <new>
#include <vector>

#include "gmk_pot_smoother.h"
#include "ssl_gbus_dk.h"

// Global allocation counter for RT heap-alloc guard
static bool g_rt_guard = false;
static long g_rt_allocs = 0;

#if !defined(__SANITIZE_ADDRESS__) && !defined(__SANITIZE_THREAD__)
__attribute__((noinline)) void* operator new(std::size_t n) {
    if (g_rt_guard) ++g_rt_allocs;
    void* p = std::malloc(n ? n : 1);
    if (!p) throw std::bad_alloc();
    return p;
}
__attribute__((noinline)) void* operator new[](std::size_t n) {
    if (g_rt_guard) ++g_rt_allocs;
    void* p = std::malloc(n ? n : 1);
    if (!p) throw std::bad_alloc();
    return p;
}
__attribute__((noinline)) void operator delete(void* p) noexcept { std::free(p); }
__attribute__((noinline)) void operator delete[](void* p) noexcept { std::free(p); }
__attribute__((noinline)) void operator delete(void* p, std::size_t) noexcept { std::free(p); }
__attribute__((noinline)) void operator delete[](void* p, std::size_t) noexcept { std::free(p); }
#endif

static constexpr double kPi = 3.14159265358979323846;

static uint64_t xorshift64(uint64_t& s) noexcept {
    s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s;
}
static double rand01(uint64_t& s) noexcept {
    return static_cast<double>(xorshift64(s) >> 11) * (1.0 / 9007199254740992.0);
}

struct Metrics {
    double steady_peak = 0.0;
    double max_peak = 0.0;
    double spike_db = 0.0;
    double max_dy = 0.0;
    double max_dpot = 0.0;
    double max_overshoot_db = -300.0;
    double final_pot0 = 0.0;
    double final_pot1 = 0.0;
    int non_finite = 0;
    long fails = 0;
    long rt_allocs = 0;
};

static double steadyGainAt(double sr, double rv1, double rv2) {
    const gmkdk::Config& cfg = *ssl_gbus::configs[0];
    gmkdk::Model m;
    double p[2] = {rv1, rv2};
    m.prepare(cfg, sr, p);
    double pk = 0.0;
    for (int i = 0; i < 2048; ++i) {
        const double u = std::sin(2.0 * kPi * 1000.0 * i / sr);
        const double y = m.process(u);
        if (i >= 1024) pk = std::max(pk, std::fabs(y));
    }
    return pk;
}

static Metrics runAutomation(double sr, bool useSmoother, bool slamMode, double tauSec, double maxSlew) {
    const gmkdk::Config& cfg = *ssl_gbus::configs[0];
    gmkdk::Model m;
    double p0[2] = {cfg.pot0[0], cfg.pot0[1]};
    m.prepare(cfg, sr, p0);

    Metrics out;
    for (int i = 0; i < 2048; ++i) {
        const double u = std::sin(2.0 * kPi * 1000.0 * i / sr);
        const double y = m.process(u);
        if (!std::isfinite(y)) ++out.non_finite;
        if (i >= 1024) out.steady_peak = std::max(out.steady_peak, std::fabs(y));
    }

    // Approximate steady peak for current RV2 (log-linear gain table from actual circuit)
    const double g0 = steadyGainAt(sr, 0.25, 0.0);
    const double g1 = steadyGainAt(sr, 0.25, 1.0);
    auto estGain = [&](double rv2) {
        const double logG = std::log(g0 + 1e-30) + rv2 * (std::log(g1 + 1e-30) - std::log(g0 + 1e-30));
        return std::exp(logG);
    };

    gmkdk::PotSmoother<2> sm;
    sm.prepare(sr, 2, p0, tauSec, maxSlew);

    double cur[2] = {p0[0], p0[1]};
    double prevPots[2] = {p0[0], p0[1]};
    uint64_t rng = 0xDEADBEEFCAFEBABEULL;
    const int nAuto = 8192;
    int nextStep = 1;
    double prev_y = 0.0;
    bool have_prev = false;

    const long failsBefore = m.fails;
    g_rt_allocs = 0;
    g_rt_guard = true;

    for (int i = 0; i < nAuto; ++i) {
        if (slamMode) {
            if (i == 500) {
                if (useSmoother) sm.setTarget(1, 1.0);
                else { cur[1] = 1.0; m.setPotsRt(cur); }
            }
            if (i == 4500) {
                if (useSmoother) sm.setTarget(1, 0.0);
                else { cur[1] = 0.0; m.setPotsRt(cur); }
            }
        } else if (i >= nextStep) {
            double tgt[2] = {rand01(rng), rand01(rng)};
            if (useSmoother) {
                sm.setTargets(tgt);
            } else {
                cur[0] = tgt[0];
                cur[1] = tgt[1];
                m.setPotsRt(cur);
            }
            nextStep = i + 1 + static_cast<int>(xorshift64(rng) % 16ULL);
        }

        if (useSmoother) {
            if (sm.step(cur)) {
                m.setPotsRt(cur);
            }
        }

        for (int g = 0; g < 2; ++g) {
            out.max_dpot = std::max(out.max_dpot, std::fabs(cur[g] - prevPots[g]));
            prevPots[g] = cur[g];
        }

        const double u = std::sin(2.0 * kPi * 1000.0 * i / sr);
        const double y = m.process(u);
        if (!std::isfinite(y)) ++out.non_finite;
        out.max_peak = std::max(out.max_peak, std::fabs(y));
        if (have_prev) out.max_dy = std::max(out.max_dy, std::fabs(y - prev_y));
        prev_y = y;
        have_prev = true;

        const double curRef = estGain(cur[1]);
        if (curRef > 1e-12) {
            const double ov = 20.0 * std::log10((std::fabs(y) + 1e-30) / curRef);
            out.max_overshoot_db = std::max(out.max_overshoot_db, ov);
        }
    }

    g_rt_guard = false;
    out.rt_allocs = g_rt_allocs;
    out.fails = m.fails - failsBefore;
    out.spike_db = 20.0 * std::log10((out.max_peak + 1e-30) / (out.steady_peak + 1e-30));
    out.final_pot0 = cur[0];
    out.final_pot1 = cur[1];
    return out;
}

static bool testSmootherUnit(double sr, double tauSec, double maxSlew) {
    gmkdk::PotSmoother<4> sm;
    const double init[2] = {0.25, 0.0};
    sm.prepare(sr, 2, init, tauSec, maxSlew);

    double out[2] = {-1.0, -1.0};
    if (sm.step(out)) { std::fprintf(stderr, "FAIL: initially moving\n"); return false; }
    if (std::fabs(out[0] - 0.25) > 1e-12 || std::fabs(out[1] - 0.0) > 1e-12) {
        std::fprintf(stderr, "FAIL: initial values mismatch\n"); return false;
    }

    // NaN / Inf safety guard
    g_rt_allocs = 0;
    g_rt_guard = true;
    sm.setTarget(1, std::numeric_limits<double>::quiet_NaN());
    sm.setTarget(1, std::numeric_limits<double>::infinity());
    sm.setTarget(1, -std::numeric_limits<double>::infinity());
    sm.setTarget(99, 0.9);
    sm.setTarget(-1, 0.9);
    bool moving = sm.step(out);
    g_rt_guard = false;
    if (g_rt_allocs != 0) { std::fprintf(stderr, "FAIL: heap alloc in NaN guard\n"); return false; }
    if (moving || !std::isfinite(out[1]) || std::fabs(out[1] - 0.0) > 1e-12) {
        std::fprintf(stderr, "FAIL: NaN/Inf corrupted target (out1=%.6f moving=%d)\n", out[1], moving ? 1 : 0);
        return false;
    }

    // Clamping outside [0, 1]
    sm.setTarget(1, 2.5);
    const double maxAllowed = sm.maxDeltaPerSample() + 1e-12;
    double prev = 0.0;
    int stepsTo1 = 0;
    int stepsTo1e3 = -1;
    const int maxIters = static_cast<int>(sr * 1.0);
    double maxDelta = 0.0;
    g_rt_allocs = 0;
    g_rt_guard = true;
    for (int i = 1; i <= maxIters; ++i) {
        const bool m = sm.step(out);
        const double d = std::fabs(out[1] - prev);
        maxDelta = std::max(maxDelta, d);
        prev = out[1];
        if (stepsTo1e3 < 0 && std::fabs(1.0 - out[1]) <= 1e-3) stepsTo1e3 = i;
        if (!m) { stepsTo1 = i; break; }
    }
    g_rt_guard = false;
    if (g_rt_allocs != 0) { std::fprintf(stderr, "FAIL: heap alloc during sweep\n"); return false; }
    if (stepsTo1 == 0 || std::fabs(out[1] - 1.0) > 1e-12) {
        std::fprintf(stderr, "FAIL: did not converge to 1.0 (out1=%.9f steps=%d)\n", out[1], stepsTo1);
        return false;
    }
    if (maxDelta > maxAllowed) {
        std::fprintf(stderr, "FAIL: delta %.9e > maxAllowed %.9e\n", maxDelta, maxAllowed);
        return false;
    }

    // Downward sweep back to 0.0
    sm.setTarget(1, -5.0);
    int stepsTo0 = 0;
    prev = 1.0;
    double maxDeltaDown = 0.0;
    for (int i = 1; i <= maxIters; ++i) {
        const bool m = sm.step(out);
        const double d = std::fabs(out[1] - prev);
        maxDeltaDown = std::max(maxDeltaDown, d);
        prev = out[1];
        if (!m) { stepsTo0 = i; break; }
    }
    if (stepsTo0 == 0 || std::fabs(out[1] - 0.0) > 1e-12 || maxDeltaDown > maxAllowed) {
        std::fprintf(stderr, "FAIL: downward sweep (out1=%.9f steps=%d d=%.9e)\n", out[1], stepsTo0, maxDeltaDown);
        return false;
    }

    // snap() test
    sm.setTarget(0, 0.8);
    sm.snap();
    if (sm.step(out) || std::fabs(out[0] - 0.8) > 1e-12) {
        std::fprintf(stderr, "FAIL: snap() failed\n");
        return false;
    }

    std::printf("UNIT OK | sr=%.0f maxStep=%.9e maxUp=%.9e maxDown=%.9e settle1e3_ms=%.2f settleUp_ms=%.2f settleDown_ms=%.2f\n",
                sr, sm.maxDeltaPerSample(), maxDelta, maxDeltaDown,
                1000.0 * stepsTo1e3 / sr, 1000.0 * stepsTo1 / sr, 1000.0 * stepsTo0 / sr);
    return true;
}

static bool testUltraHighSrSnapBound() {
    // Verify single-sample delta never exceeds maxStep even when maxStep < 1e-6 (e.g. sr=10MHz, maxSlew=4.0)
    gmkdk::PotSmoother<1> sm;
    const double init[1] = {0.0};
    sm.prepare(10000000.0, 1, init, 0.015, 4.0);
    const double maxAllowed = sm.maxDeltaPerSample() + 1e-15;
    sm.setTarget(0, 5e-6);
    double out[1] = {0.0};
    double prev = 0.0;
    for (int i = 0; i < 1000; ++i) {
        sm.step(out);
        if (std::fabs(out[0] - prev) > maxAllowed) {
            std::fprintf(stderr, "FAIL: high-SR snap exceeded maxStep: %.9e > %.9e\n", std::fabs(out[0] - prev), maxAllowed);
            return false;
        }
        prev = out[0];
    }
    std::printf("HIGH_SR_BOUND OK | maxStep=%.9e\n", sm.maxDeltaPerSample());
    return true;
}

static void printMetrics(const char* tag, const Metrics& r) {
    std::printf("%s | steady=%.4f max=%.4f spike_db=%.4f max_dy=%.4f max_dpot=%.9e ov_db=%.4f pot0=%.6f pot1=%.6f nf=%d fails=%ld allocs=%ld\n",
                tag, r.steady_peak, r.max_peak, r.spike_db, r.max_dy, r.max_dpot, r.max_overshoot_db,
                r.final_pot0, r.final_pot1, r.non_finite, r.fails, r.rt_allocs);
}

int main() {
    const double sr = 48000.0;
    const double tauSec = 0.015;
    const double maxSlew = 4.0;

    if (!testSmootherUnit(sr, tauSec, maxSlew)) return 2;
    if (!testSmootherUnit(96000.0, tauSec, maxSlew)) return 2;
    if (!testUltraHighSrSnapBound()) return 2;

    const Metrics rawS2 = runAutomation(sr, false, false, tauSec, maxSlew);
    const Metrics smS2 = runAutomation(sr, true, false, tauSec, maxSlew);
    const Metrics rawSlam = runAutomation(sr, false, true, tauSec, maxSlew);
    const Metrics smSlam = runAutomation(sr, true, true, tauSec, maxSlew);

    printMetrics("RED_RAW_S2", rawS2);
    printMetrics("GREEN_SM_S2", smS2);
    printMetrics("RED_RAW_SLAM", rawSlam);
    printMetrics("GREEN_SM_SLAM", smSlam);

    // Confirm NaN-safe prepare defaults
    gmkdk::PotSmoother<2> bad;
    bad.prepare(std::numeric_limits<double>::quiet_NaN(), 2, nullptr,
                std::numeric_limits<double>::quiet_NaN(), std::numeric_limits<double>::infinity());
    double out[2] = {-1.0, -1.0};
    bad.step(out);
    if (!std::isfinite(out[0]) || !std::isfinite(out[1]) || !std::isfinite(bad.maxDeltaPerSample())) {
        std::fprintf(stderr, "FAIL: NaN prepare inputs produced non-finite state\n");
        return 3;
    }
    std::printf("NAN_PREPARE OK | out0=%.3f out1=%.3f maxStep=%.6f\n", out[0], out[1], bad.maxDeltaPerSample());
    return 0;
}
'''


def _parse_kv(line):
    kv = {}
    for tok in re.findall(r'([A-Za-z0-9_]+)=([-+0-9.eE]+)', line):
        kv[tok[0]] = float(tok[1])
    return kv


def _write_comp_base(dsp_dir):
    src = os.path.join(dsp_dir, 'source')
    os.makedirs(src, exist_ok=True)
    with open(os.path.join(src, 'Params.h'), 'w', encoding='utf-8') as f:
        f.write('#pragma once\ninline constexpr int kParamCount=1;\nstatic_assert(kParamCount>0,"ok");\n')
    with open(os.path.join(src, 'Block.h'), 'w', encoding='utf-8') as f:
        f.write('#pragma once\n')
    with open(os.path.join(src, 'Transport.h'), 'w', encoding='utf-8') as f:
        f.write('#pragma once\n')
    return src


class TestS11bSslGbusPotSlew(unittest.TestCase):
    def _compile_and_run(self, extra_flags, label):
        with tempfile.TemporaryDirectory(prefix=f'gmk_s11b_{label}_') as td:
            src = os.path.join(td, 's11b_driver.cpp')
            exe = os.path.join(td, f's11b_driver_{label}')
            with open(src, 'w', encoding='utf-8') as f:
                f.write(CPP_DRIVER)
            cmd_cc = [
                'g++', '-std=c++17', *extra_flags,
                '-Wall', '-Wextra', '-Werror',
                f'-I{KIT_TEMPLATES}', f'-I{SSL_SRC}',
                src, '-o', exe,
            ]
            cc = subprocess.run(cmd_cc, capture_output=True, text=True)
            self.assertEqual(
                cc.returncode, 0,
                f'compile ({label}) failed rc={cc.returncode}\nSTDOUT:\n{cc.stdout}\nSTDERR:\n{cc.stderr}',
            )
            env = dict(os.environ)
            if 'asan' in label:
                env['ASAN_OPTIONS'] = 'detect_leaks=1:halt_on_error=1'
                env['UBSAN_OPTIONS'] = 'print_stacktrace=1:halt_on_error=1'
            run = subprocess.run([exe], capture_output=True, text=True, env=env, timeout=120)
            self.assertEqual(
                run.returncode, 0,
                f'run ({label}) failed rc={run.returncode}\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}',
            )
            return run.stdout

    def test_01_o3_red_baseline_and_green_smoother(self):
        out = self._compile_and_run(['-O3'], 'o3')
        print('\n' + out.strip(), flush=True)
        lines = {ln.split()[0]: _parse_kv(ln) for ln in out.splitlines() if '|' in ln}
        for key in ('RED_RAW_S2', 'GREEN_SM_S2', 'RED_RAW_SLAM', 'GREEN_SM_SLAM'):
            self.assertIn(key, lines, f'missing {key} in output:\n{out}')

        raw_s2 = lines['RED_RAW_S2']
        sm_s2 = lines['GREEN_SM_S2']
        raw_slam = lines['RED_RAW_SLAM']
        sm_slam = lines['GREEN_SM_SLAM']

        # RED baseline confirmation (raw unsmoothed setPotsRt spikes > 12 dB)
        self.assertGreater(raw_s2['spike_db'], 12.0)
        self.assertGreater(raw_slam['spike_db'], 12.0)
        self.assertGreater(raw_s2['max_dy'], 2.0)
        self.assertGreater(raw_slam['max_dy'], 2.0)

        # GREEN checks on EC7 S2 random step automation
        self.assertEqual(sm_s2['nf'], 0.0)
        self.assertEqual(sm_s2['fails'], 0.0)
        self.assertEqual(sm_s2['allocs'], 0.0)
        self.assertLessEqual(sm_s2['max_dpot'], 4.0 / 48000.0 + 1e-12)
        self.assertLessEqual(sm_s2['spike_db'], 12.0)
        self.assertLess(sm_s2['spike_db'], raw_s2['spike_db'] - 6.0)
        self.assertLess(sm_s2['max_dy'], raw_s2['max_dy'] * 0.25)

        # GREEN checks on single RV2 0->1->0 slam
        self.assertEqual(sm_slam['nf'], 0.0)
        self.assertEqual(sm_slam['fails'], 0.0)
        self.assertEqual(sm_slam['allocs'], 0.0)
        self.assertLessEqual(sm_slam['max_dpot'], 4.0 / 48000.0 + 1e-12)
        self.assertLess(sm_slam['max_dy'], raw_slam['max_dy'] * 0.20)
        self.assertLess(sm_slam['ov_db'], 6.0)
        self.assertLess(sm_s2['ov_db'], raw_s2['ov_db'] - 6.0)

    def test_02_asan_ubsan_lsan(self):
        out = self._compile_and_run(
            ['-O1', '-g', '-fsanitize=address,undefined', '-fno-omit-frame-pointer'],
            'asan',
        )
        self.assertIn('UNIT OK', out)
        self.assertIn('HIGH_SR_BOUND OK', out)
        self.assertIn('NAN_PREPARE OK', out)

    def test_03_bridge_emits_slew_clamp(self):
        from gmk.dk.bridge import dk_bridge
        with tempfile.TemporaryDirectory(prefix='gmk_s11b_bridge_') as td:
            net = os.path.join(td, 'd.net')
            lib = os.path.join(td, 'd.lib')
            with open(net, 'w', encoding='utf-8') as f:
                f.write('R1 R 1k 1=IN 2=OUT\nD1 D DTEST A=OUT K=0V\n')
            with open(lib, 'w', encoding='utf-8') as f:
                f.write('* gmk: UNVERIFIED src=test\n.MODEL DTEST D (IS=1e-14 N=1.2 RS=0.5)\n')
            dsp = os.path.join(td, 'dsp')
            src = _write_comp_base(dsp)
            opt = {
                '--board': None, '--set': '', '--close': '', '--gnd': '0V,GND', '--map': '',
                '--models': lib, '--load': '', '--in': 'IN', '--out': 'OUT', '--f': '1000',
                '--levels': '0', '--per': '30', '--ana': '10', '--ppc': 'auto', '--csv': None,
                '--print': '', '--rs': '0', '--core': 'on', '--at': '', '--linearize': '',
                '--param': None, '--target': None, '--fit': '', '--config': 'MAIN=',
                '--outdir': dsp, '--name': 'tmod', '--table': '', '--table-fs': '',
                '--table-vin': '', '--opamp': '', '--os': '4', '--os-max': None,
                '--inner-steps': '0', '--stereo-link': '', '--vfs-in': '1', '--vfs-out': '1',
                '--names': '', '--cut': '', '--no-sym-fold': True, '--temp': '27',
            }
            dk_bridge(net, opt)
            with open(os.path.join(src, 'CompModel.h'), encoding='utf-8') as f:
                cm = f.read()
            self.assertIn('potMaxStep_', cm)
            self.assertIn('kPotMaxSlewPerSec', cm)
            self.assertIn('kPotTauSec', cm)
            m = re.search(r'void smoothPots\(\) noexcept \{(.+?)\n    \}', cm, re.S)
            self.assertIsNotNone(m)
            body = m.group(1)
            self.assertIn('potMaxStep_', body)
            self.assertNotIn('recomputeDC', body)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
