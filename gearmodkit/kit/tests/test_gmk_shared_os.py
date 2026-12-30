"""Standalone contract, C++17 compile/runtime, and mutation-kill tests for templates/gmk_shared_os.h."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
HEADER_PATH = KIT_DIR / "templates" / "gmk_shared_os.h"

FORBIDDEN_TOKENS = (
    "/working_dir/",
    "/tmp/",
    "/home/",
    "file://",
    "pytest",
)

CPP_HARNESS = r'''
// Simulate <windows.h> min/max macros before including the header under test.
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))

#include "gmk_shared_os.h"

#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <new>
#include <vector>

namespace {

std::atomic<bool> g_track_alloc{false};
std::atomic<std::int64_t> g_alloc_count{0};
std::atomic<std::int64_t> g_free_count{0};

#if defined(_MSC_VER)
#define GMK_TEST_NOINLINE __declspec(noinline)
#elif defined(__GNUC__) || defined(__clang__)
#define GMK_TEST_NOINLINE __attribute__((noinline))
#else
#define GMK_TEST_NOINLINE
#endif

GMK_TEST_NOINLINE void* tracked_malloc(std::size_t n) {
    if (g_track_alloc.load(std::memory_order_relaxed)) {
        g_alloc_count.fetch_add(1, std::memory_order_relaxed);
    }
    return std::malloc(n == 0 ? 1 : n);
}

GMK_TEST_NOINLINE void tracked_free(void* p) noexcept {
    if (!p) return;
    if (g_track_alloc.load(std::memory_order_relaxed)) {
        g_free_count.fetch_add(1, std::memory_order_relaxed);
    }
    std::free(p);
}

void reset_alloc_counters() noexcept {
    g_alloc_count.store(0, std::memory_order_relaxed);
    g_free_count.store(0, std::memory_order_relaxed);
}

} // namespace

void* operator new(std::size_t n) {
    void* p = tracked_malloc(n);
    if (!p) throw std::bad_alloc();
    return p;
}
void* operator new[](std::size_t n) {
    void* p = tracked_malloc(n);
    if (!p) throw std::bad_alloc();
    return p;
}
void* operator new(std::size_t n, const std::nothrow_t&) noexcept {
    return tracked_malloc(n);
}
void* operator new[](std::size_t n, const std::nothrow_t&) noexcept {
    return tracked_malloc(n);
}
void operator delete(void* p) noexcept { tracked_free(p); }
void operator delete[](void* p) noexcept { tracked_free(p); }
void operator delete(void* p, std::size_t) noexcept { tracked_free(p); }
void operator delete[](void* p, std::size_t) noexcept { tracked_free(p); }
void operator delete(void* p, const std::nothrow_t&) noexcept { tracked_free(p); }
void operator delete[](void* p, const std::nothrow_t&) noexcept { tracked_free(p); }

namespace {

static_assert(gmkos::kTotalLatency == 79, "kTotalLatency must be 79");

struct TestParams {
    double drive = 1.0;
    bool nonlinear = false;
};

// Lightweight stereo test chain with exact 2-sample intrinsic inner delay.
struct TestChain {
    double d1L = 0.0, d2L = 0.0;
    double d1R = 0.0, d2R = 0.0;
    double slowEnv = 0.0;
    double hostRate = 48000.0;
    int os = 4;

    void precomputeRates(double sr) noexcept { hostRate = sr; }
    void selectRateRt(int osFactor) noexcept {
        os = osFactor;
        resetRt();
    }
    void prepareRt(double sr, int osFactor) noexcept {
        hostRate = sr;
        os = osFactor;
        resetRt();
    }
    void resetRt() noexcept {
        d1L = d2L = d1R = d2R = 0.0;
        slowEnv = 0.0;
    }
    void seedSlowStateFrom(const TestChain& other) noexcept {
        slowEnv = other.slowEnv;
    }
    void advancePreampFade(const TestParams&) noexcept {}
    double processPreamp(int, double x, const TestParams& p) noexcept {
        return p.nonlinear ? std::tanh(x * p.drive) : x;
    }
    void processInnerStereo(double xL, double xR, double& yL, double& yR, const TestParams& p) noexcept {
        const double outL = d2L;
        const double outR = d2R;
        d2L = d1L;
        d2R = d1R;
        double inL = xL;
        double inR = xR;
        if (p.nonlinear) {
            const double env = 0.5 * (std::fabs(xL) + std::fabs(xR));
            slowEnv += 0.001 * (env - slowEnv);
            const double gain = 1.0 / (1.0 + 0.5 * slowEnv);
            inL = std::tanh(xL * gain * p.drive);
            inR = std::tanh(xR * gain * p.drive);
        }
        d1L = inL;
        d1R = inR;
        yL = outL;
        yR = outR;
    }
    void advanceDriverFade(const TestParams&) noexcept {}
    double processDriver(int, double x, const TestParams& p) noexcept {
        return p.nonlinear ? std::tanh(x * 0.9) : x;
    }
};

using Strip = gmkos::ZeroClickSharedStrip<TestChain, TestParams>;

double db_from_lin(double x) {
    return 20.0 * std::log10(x > 1e-15 ? x : 1e-15);
}

bool check_alloc_zero(const char* stage) {
    const std::int64_t a = g_alloc_count.load(std::memory_order_relaxed);
    const std::int64_t f = g_free_count.load(std::memory_order_relaxed);
    if (a != 0 || f != 0) {
        std::fprintf(stderr, "[FAIL:RT_ALLOC] %s: allocs=%lld frees=%lld\n",
                     stage, static_cast<long long>(a), static_cast<long long>(f));
        return false;
    }
    return true;
}

bool check_pdc_all_modes() {
    constexpr int kOsModes[4] = {1, 2, 4, 8};
    constexpr int kLen = 512;
    Strip strip;
    TestParams p{};

    for (int os : kOsModes) {
        strip.prepare(48000.0, os);
        if (strip.latencySamples() != 79) {
            std::fprintf(stderr, "[FAIL:PDC] os=%d latencySamples=%d != 79\n",
                         os, strip.latencySamples());
            return false;
        }
        std::vector<float> L(kLen, 0.0f);
        std::vector<float> R(kLen, 0.0f);
        L[0] = 1.0f;
        R[0] = 1.0f;

        reset_alloc_counters();
        g_track_alloc.store(true, std::memory_order_relaxed);
        strip.processBlock(L.data(), R.data(), kLen, p, false);
        g_track_alloc.store(false, std::memory_order_relaxed);
        if (!check_alloc_zero("pdc_impulse")) return false;

        int peakIdxL = 0, peakIdxR = 0;
        double peakL = -1.0, peakR = -1.0;
        double eSumL = 0.0, nSumL = 0.0;
        double eSumR = 0.0, nSumR = 0.0;
        for (int n = 0; n < kLen; ++n) {
            if (!std::isfinite(L[n]) || !std::isfinite(R[n])) {
                std::fprintf(stderr, "[FAIL:PDC] os=%d non-finite at n=%d\n", os, n);
                return false;
            }
            const double al = std::fabs(static_cast<double>(L[n]));
            const double ar = std::fabs(static_cast<double>(R[n]));
            if (al > peakL) { peakL = al; peakIdxL = n; }
            if (ar > peakR) { peakR = ar; peakIdxR = n; }
            const double el = static_cast<double>(L[n]) * static_cast<double>(L[n]);
            const double er = static_cast<double>(R[n]) * static_cast<double>(R[n]);
            eSumL += el; nSumL += static_cast<double>(n) * el;
            eSumR += er; nSumR += static_cast<double>(n) * er;
        }
        const double centL = (eSumL > 0.0) ? (nSumL / eSumL) : -1.0;
        const double centR = (eSumR > 0.0) ? (nSumR / eSumR) : -1.0;
        if (peakIdxL != 79 || peakIdxR != 79 ||
            std::fabs(centL - 79.0) >= 1e-3 || std::fabs(centR - 79.0) >= 1e-3) {
            std::fprintf(stderr,
                         "[FAIL:PDC] os=%d peakL=%d peakR=%d centL=%.6f centR=%.6f\n",
                         os, peakIdxL, peakIdxR, centL, centR);
            return false;
        }
    }
    return true;
}

bool check_all_12_transitions() {
    constexpr int kOsModes[4] = {1, 2, 4, 8};
    constexpr double kSr = 48000.0;
    constexpr int kWarm = 512;
    constexpr int kBody = 2048;
    constexpr int kTotal = kWarm + kBody;
    constexpr double kPi = 3.14159265358979323846;
    constexpr double kResidualLinMax = 3.1622776601683795e-5; // -90 dBFS

    Strip strip;
    TestParams linP{1.0, false};
    TestParams nlP{1.8, true};

    double worstDcResid = 0.0;
    double worstSweepResid = 0.0;

    for (int src : kOsModes) {
        for (int dst : kOsModes) {
            if (src == dst) continue;

            // 1) DC step (0.5f steady DC, measure linear residual across full transition).
            {
                std::vector<float> L(kTotal, 0.5f);
                std::vector<float> R(kTotal, 0.5f);
                strip.prepare(kSr, src);
                strip.processBlock(L.data(), R.data(), kWarm, linP, false);

                reset_alloc_counters();
                g_track_alloc.store(true, std::memory_order_relaxed);
                strip.requestOs(dst);
                strip.processBlock(L.data() + kWarm, R.data() + kWarm, kBody, linP, false);
                g_track_alloc.store(false, std::memory_order_relaxed);
                if (!check_alloc_zero("transition_dc")) return false;

                if (strip.isTransitioning() || strip.currentOs() != dst) {
                    std::fprintf(stderr, "[FAIL:STATE] DC %d->%d did not settle (active=%d trans=%d)\n",
                                 src, dst, strip.currentOs(), strip.isTransitioning() ? 1 : 0);
                    return false;
                }
                double maxErr = 0.0;
                for (int n = kWarm; n < kTotal; ++n) {
                    if (!std::isfinite(L[n]) || !std::isfinite(R[n])) {
                        std::fprintf(stderr, "[FAIL:NAN] DC %d->%d non-finite at n=%d\n", src, dst, n);
                        return false;
                    }
                    const double el = std::fabs(static_cast<double>(L[n]) - 0.5);
                    const double er = std::fabs(static_cast<double>(R[n]) - 0.5);
                    if (el > maxErr) maxErr = el;
                    if (er > maxErr) maxErr = er;
                }
                if (maxErr > worstDcResid) worstDcResid = maxErr;
                if (maxErr > kResidualLinMax) {
                    std::fprintf(stderr,
                                 "[FAIL:CLICK_DC] %d->%d max residual=%.3e (%.2f dBFS > -90 dBFS)\n",
                                 src, dst, maxErr, db_from_lin(maxErr));
                    return false;
                }
            }

            // 2) Bandlimited sine sweep (40 Hz -> 6 kHz), linear residual vs steady reference.
            {
                std::vector<float> inL(kTotal, 0.0f);
                std::vector<float> inR(kTotal, 0.0f);
                const double f0 = 40.0;
                const double f1 = 6000.0;
                double phase = 0.0;
                for (int n = 0; n < kTotal; ++n) {
                    const double u = static_cast<double>(n) / static_cast<double>(kTotal - 1);
                    const double freq = f0 * std::pow(f1 / f0, u);
                    phase += 2.0 * kPi * freq / kSr;
                    const float s = static_cast<float>(0.5 * std::sin(phase));
                    inL[n] = s;
                    inR[n] = s;
                }

                std::vector<float> L = inL;
                std::vector<float> R = inR;
                strip.prepare(kSr, src);
                strip.processBlock(L.data(), R.data(), kWarm, linP, false);

                reset_alloc_counters();
                g_track_alloc.store(true, std::memory_order_relaxed);
                strip.requestOs(dst);
                strip.processBlock(L.data() + kWarm, R.data() + kWarm, kBody, linP, false);
                g_track_alloc.store(false, std::memory_order_relaxed);
                if (!check_alloc_zero("transition_sweep")) return false;

                double maxErr = 0.0;
                for (int n = kWarm; n < kTotal; ++n) {
                    if (!std::isfinite(L[n]) || !std::isfinite(R[n])) {
                        std::fprintf(stderr, "[FAIL:NAN] sweep %d->%d non-finite at n=%d\n", src, dst, n);
                        return false;
                    }
                    const double ref = static_cast<double>(inL[n - 79]);
                    const double el = std::fabs(static_cast<double>(L[n]) - ref);
                    const double er = std::fabs(static_cast<double>(R[n]) - ref);
                    if (el > maxErr) maxErr = el;
                    if (er > maxErr) maxErr = er;
                }
                if (maxErr > worstSweepResid) worstSweepResid = maxErr;
                if (maxErr > kResidualLinMax) {
                    std::fprintf(stderr,
                                 "[FAIL:CLICK_SWEEP] %d->%d max residual=%.3e (%.2f dBFS > -90 dBFS)\n",
                                 src, dst, maxErr, db_from_lin(maxErr));
                    return false;
                }
            }

            // 3) Impulse train (linear) -> finite, clean output, settled state.
            {
                std::vector<float> L(kTotal, 0.0f);
                std::vector<float> R(kTotal, 0.0f);
                for (int n = 0; n < kTotal; n += 128) {
                    L[n] = 0.5f;
                    R[n] = -0.5f;
                }
                strip.prepare(kSr, src);
                strip.processBlock(L.data(), R.data(), kWarm, linP, false);
                strip.requestOs(dst);
                strip.processBlock(L.data() + kWarm, R.data() + kWarm, kBody, linP, false);
                for (int n = 0; n < kTotal; ++n) {
                    if (!std::isfinite(L[n]) || !std::isfinite(R[n])) {
                        std::fprintf(stderr, "[FAIL:NAN] impulse_train %d->%d non-finite at n=%d\n",
                                     src, dst, n);
                        return false;
                    }
                    if (std::fabs(L[n]) > 2.0f || std::fabs(R[n]) > 2.0f) {
                        std::fprintf(stderr, "[FAIL:BOUND] impulse_train %d->%d out=%.3f/%.3f at n=%d\n",
                                     src, dst, L[n], R[n], n);
                        return false;
                    }
                }
            }

            // 4) Nonlinear mode transition -> finite, clean output.
            {
                std::vector<float> L(kTotal, 0.0f);
                std::vector<float> R(kTotal, 0.0f);
                for (int n = 0; n < kTotal; ++n) {
                    const double s = 0.6 * std::sin(2.0 * kPi * 1000.0 * static_cast<double>(n) / kSr);
                    L[n] = static_cast<float>(s);
                    R[n] = static_cast<float>(s);
                }
                strip.prepare(kSr, src);
                strip.processBlock(L.data(), R.data(), kWarm, nlP, false);
                strip.requestOs(dst);
                strip.processBlock(L.data() + kWarm, R.data() + kWarm, kBody, nlP, false);
                for (int n = 0; n < kTotal; ++n) {
                    if (!std::isfinite(L[n]) || !std::isfinite(R[n])) {
                        std::fprintf(stderr, "[FAIL:NAN] nonlinear %d->%d non-finite at n=%d\n",
                                     src, dst, n);
                        return false;
                    }
                    if (std::fabs(L[n]) > 1.5f || std::fabs(R[n]) > 1.5f) {
                        std::fprintf(stderr, "[FAIL:BOUND] nonlinear %d->%d out=%.3f at n=%d\n",
                                     src, dst, L[n], n);
                        return false;
                    }
                }
            }
        }
    }

    std::printf("OK transitions worstDc=%.2f dBFS worstSweep=%.2f dBFS\n",
                db_from_lin(worstDcResid), db_from_lin(worstSweepResid));
    return true;
}

bool check_rapid_automation() {
    Strip strip;
    TestParams p{1.0, false};
    strip.prepare(48000.0, 4);

    std::vector<float> L(128, 0.25f);
    std::vector<float> R(128, 0.25f);

    reset_alloc_counters();
    g_track_alloc.store(true, std::memory_order_relaxed);

    // Start 4 -> 8, latch 2 then 1 during Warming.
    strip.requestOs(8);
    strip.processBlock(L.data(), R.data(), 64, p, false); // still Warming
    if (strip.state != Strip::State::Warming) {
        g_track_alloc.store(false, std::memory_order_relaxed);
        std::fprintf(stderr, "[FAIL:AUTOMATION] expected Warming after 64 samples\n");
        return false;
    }
    strip.requestOs(2);
    strip.requestOs(1);
    if (strip.state != Strip::State::Warming || strip.pendingOs != 1) {
        g_track_alloc.store(false, std::memory_order_relaxed);
        std::fprintf(stderr, "[FAIL:AUTOMATION] warming request aborted or lost pendingOs=%d\n",
                     strip.pendingOs);
        return false;
    }

    // Advance into Fading (256 warmup total + 100 fade samples).
    for (int i = 0; i < 4; ++i) {
        std::fill(L.begin(), L.end(), 0.25f);
        std::fill(R.begin(), R.end(), 0.25f);
        strip.processBlock(L.data(), R.data(), 80, p, false);
    }
    if (strip.state != Strip::State::Fading) {
        g_track_alloc.store(false, std::memory_order_relaxed);
        std::fprintf(stderr, "[FAIL:AUTOMATION] expected Fading mid-flight\n");
        return false;
    }
    // Latch 8 mid-fade: must NOT abort current fade.
    const int fadeBefore = strip.fadePos;
    strip.requestOs(8);
    if (strip.state != Strip::State::Fading || strip.fadePos != fadeBefore || strip.pendingOs != 8) {
        g_track_alloc.store(false, std::memory_order_relaxed);
        std::fprintf(stderr, "[FAIL:AUTOMATION] mid-fade request corrupted fadePos=%d pending=%d\n",
                     strip.fadePos, strip.pendingOs);
        return false;
    }

    // Finish both the in-flight fade and the latched pending transition to 8x.
    for (int i = 0; i < 40; ++i) {
        std::fill(L.begin(), L.end(), 0.25f);
        std::fill(R.begin(), R.end(), 0.25f);
        strip.processBlock(L.data(), R.data(), 128, p, false);
    }

    g_track_alloc.store(false, std::memory_order_relaxed);
    if (!check_alloc_zero("rapid_automation")) return false;

    if (strip.isTransitioning() || strip.currentOs() != 8) {
        std::fprintf(stderr, "[FAIL:AUTOMATION] did not settle at final pendingOs=8 (got %d trans=%d)\n",
                     strip.currentOs(), strip.isTransitioning() ? 1 : 0);
        return false;
    }
    return true;
}

bool check_bypass_sameptr_sanitize() {
    constexpr double kSr = 48000.0;
    constexpr int kLen = 3000;
    constexpr double kPi = 3.14159265358979323846;

    // 1) hostBypass crossfade smoothness + exact 79-sample dry-delay alignment.
    {
        Strip strip;
        TestParams nlP{2.5, true};
        strip.prepare(kSr, 4);

        std::vector<float> in(kLen, 0.0f);
        for (int n = 0; n < kLen; ++n) {
            in[n] = static_cast<float>(0.4 * std::sin(2.0 * kPi * 440.0 * n / kSr));
        }
        std::vector<float> L = in, R = in;
        strip.processBlock(L.data(), R.data(), 512, nlP, false);
        strip.processBlock(L.data() + 512, R.data() + 512, kLen - 512, nlP, true);

        // After 25 ms (1200 samples @ 48 kHz) bypass fade completes, dry delay must be exact 79 samples.
        double maxDryErr = 0.0;
        for (int n = 512 + 1300; n < kLen; ++n) {
            const double err = std::fabs(static_cast<double>(L[n]) - static_cast<double>(in[n - 79]));
            if (err > maxDryErr) maxDryErr = err;
        }
        if (maxDryErr > 1e-6) {
            std::fprintf(stderr, "[FAIL:BYPASS] dry-delay alignment error=%.3e > 1e-6\n", maxDryErr);
            return false;
        }
        // Smoothness check around bypass engagement (n=512).
        double maxStep = 0.0;
        for (int n = 512; n < 560; ++n) {
            const double step = std::fabs(static_cast<double>(L[n] - L[n - 1]));
            if (step > maxStep) maxStep = step;
        }
        if (!std::isfinite(maxStep) || maxStep > 0.2) {
            std::fprintf(stderr, "[FAIL:BYPASS] click step=%.3f\n", maxStep);
            return false;
        }
    }

    // 2) L == R same-pointer safety.
    {
        Strip sSame, sSep;
        TestParams p{1.2, true};
        sSame.prepare(kSr, 4);
        sSep.prepare(kSr, 4);

        std::vector<float> bufSame(256, 0.0f);
        std::vector<float> bufL(256, 0.0f);
        std::vector<float> bufR(256, 0.0f);
        for (int n = 0; n < 256; ++n) {
            const float v = static_cast<float>(0.3 * std::sin(2.0 * kPi * 1000.0 * n / kSr));
            bufSame[n] = bufL[n] = bufR[n] = v;
        }
        sSame.processBlock(bufSame.data(), bufSame.data(), 256, p, false);
        sSep.processBlock(bufL.data(), bufR.data(), 256, p, false);
        for (int n = 0; n < 256; ++n) {
            if (!std::isfinite(bufSame[n]) || std::fabs(bufSame[n] - bufL[n]) > 1e-6f) {
                std::fprintf(stderr, "[FAIL:SAMEPTR] mismatch at n=%d same=%.6f sep=%.6f\n",
                             n, bufSame[n], bufL[n]);
                return false;
            }
        }
    }

    // 3) Input sanitization (NaN, +Inf, -Inf, +1e6f, -1e6f) + subnormal flush.
    {
        Strip strip;
        TestParams p{1.0, false};
        strip.prepare(kSr, 4);

        std::vector<float> L(256, 0.1f);
        std::vector<float> R(256, 0.1f);
        L[10] = std::numeric_limits<float>::quiet_NaN();
        R[11] = std::numeric_limits<float>::infinity();
        L[12] = -std::numeric_limits<float>::infinity();
        R[13] = 1.0e6f;
        L[14] = -1.0e6f;
        strip.processBlock(L.data(), R.data(), 256, p, false);
        for (int n = 0; n < 256; ++n) {
            if (!std::isfinite(L[n]) || !std::isfinite(R[n])) {
                std::fprintf(stderr, "[FAIL:SANITIZE] non-finite output at n=%d\n", n);
                return false;
            }
        }
        if (gmkos::flushSubnormal(1.0e-35) != 0.0 || gmkos::flushSubnormal(1.0e-35f) != 0.0f) {
            std::fprintf(stderr, "[FAIL:SANITIZE] flushSubnormal failed\n");
            return false;
        }
    }

    return true;
}

} // namespace

int main() {
    if (!check_pdc_all_modes()) return 2;
    if (!check_all_12_transitions()) return 3;
    if (!check_rapid_automation()) return 4;
    if (!check_bypass_sameptr_sanitize()) return 5;
    std::printf("ALL_CHECKS_PASSED\n");
    return 0;
}
'''


def _find_cpp17_compiler():
    """Return (kind, exe) for available C++17 compiler, or (None, None)."""
    for name in ("g++", "clang++"):
        exe = shutil.which(name)
        if exe:
            return ("posix", exe)
    cl_exe = shutil.which("cl")
    if cl_exe:
        return ("msvc", cl_exe)
    return (None, None)


def _compile_and_run_harness(header_dir: Path, tmp_dir: Path) -> subprocess.CompletedProcess:
    kind, exe = _find_cpp17_compiler()
    if kind is None:
        raise unittest.SkipTest("No C++17 compiler (g++, clang++, cl) available")

    src = tmp_dir / "harness.cpp"
    src.write_text(CPP_HARNESS, encoding="utf-8")

    if kind == "msvc":
        out_exe = tmp_dir / "harness.exe"
        obj_file = tmp_dir / "harness.obj"
        cmd = [
            exe, "/nologo", "/std:c++17", "/O2", "/W4", "/WX", "/EHsc",
            f"/I{header_dir}", str(src), f"/Fo:{obj_file}", f"/Fe:{out_exe}",
        ]
    else:
        out_exe = tmp_dir / "harness"
        cmd = [
            exe, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
            f"-I{header_dir}", str(src), "-o", str(out_exe),
        ]

    comp = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    if comp.returncode != 0:
        raise AssertionError(
            f"C++17 strict compile failed (rc={comp.returncode}, cmd={cmd}):\n"
            f"STDOUT:\n{comp.stdout}\nSTDERR:\n{comp.stderr}"
        )

    return subprocess.run(
        [str(out_exe)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


class TestGmkSharedOs(unittest.TestCase):
    def test_static_header_hygiene(self) -> None:
        self.assertTrue(HEADER_PATH.is_file(), f"Missing header template: {HEADER_PATH}")
        size = HEADER_PATH.stat().st_size
        self.assertGreater(size, 2_000, f"Header unexpectedly small: {size} bytes")
        self.assertLessEqual(size, 30_000, f"Header exceeds 30 KB budget: {size} bytes")

        text = HEADER_PATH.read_text(encoding="utf-8")
        self.assertIn("#pragma once", text)
        self.assertIn("namespace gmkos", text)
        self.assertNotIn('#include "..', text, "Header must be standalone with no relative '..' includes")
        self.assertIsNone(re.search(r"\bM_PI\b", text), "Header must not rely on non-standard M_PI")
        for tok in FORBIDDEN_TOKENS:
            self.assertNotIn(tok, text, f"Header contains forbidden token: {tok!r}")
        self.assertIsNone(
            re.search(r"\bstd::max\s*\(", text),
            "Bare std::max( found; wrap as (std::max)(...) for <windows.h> macro safety",
        )
        self.assertIsNone(
            re.search(r"\bstd::min\s*\(", text),
            "Bare std::min( found; wrap as (std::min)(...) for <windows.h> macro safety",
        )

    def test_cpp17_strict_compile_pdc_zero_click_rt_safety(self) -> None:
        self.assertTrue(HEADER_PATH.is_file(), f"Missing header template: {HEADER_PATH}")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            run = _compile_and_run_harness(HEADER_PATH.parent, tmp)
            self.assertEqual(
                run.returncode,
                0,
                f"Harness failed (rc={run.returncode}):\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}",
            )
            self.assertIn("ALL_CHECKS_PASSED", run.stdout)

    def _run_mutant(self, old_snippet: str, new_snippet: str, expected_diag: str) -> None:
        self.assertTrue(HEADER_PATH.is_file(), f"Missing header template: {HEADER_PATH}")
        orig = HEADER_PATH.read_text(encoding="utf-8")
        count = orig.count(old_snippet)
        self.assertEqual(
            count,
            1,
            f"Expected exactly 1 match for mutant target {old_snippet!r}, got {count}",
        )
        mutated = orig.replace(old_snippet, new_snippet, 1)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "gmk_shared_os.h").write_text(mutated, encoding="utf-8")
            run = _compile_and_run_harness(tmp, tmp)
            combined = run.stdout + "\n" + run.stderr
            self.assertNotEqual(
                run.returncode,
                0,
                f"Mutant survived! Expected {expected_diag!r} failure.\nOUTPUT:\n{combined}",
            )
            self.assertIn(
                expected_diag,
                combined,
                f"Mutant failed with wrong diagnostic (expected {expected_diag!r}):\n{combined}",
            )

    def test_mutation_kill_pdc_pad_off_by_one(self) -> None:
        self._run_mutant(
            "return kTotalLatency - 70;",
            "return kTotalLatency - 69;",
            "[FAIL:PDC]",
        )

    def test_mutation_kill_broken_hann_crossfade(self) -> None:
        self._run_mutant(
            "const float wOld = 1.0f - wNew;",
            "const float wOld = 0.0f;",
            "[FAIL:CLICK_DC]",
        )

    def test_mutation_kill_rt_heap_alloc(self) -> None:
        self._run_mutant(
            "ScopedNoDenormals noDenormals;",
            "ScopedNoDenormals noDenormals; volatile int* tmp = new int(1); *tmp = 2; delete tmp;",
            "[FAIL:RT_ALLOC]",
        )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
