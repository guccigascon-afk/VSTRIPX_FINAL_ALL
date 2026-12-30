// Verification & benchmark harness for V-STRIP X Shared Resampling + Zero-Click Per-Config OS
// Measures:
//   1. RT-safety (alloc=0, free=0 via rt_guard.h + --wrap=malloc/free)
//   2. Exact group-delay alignment error (samples) for 1x, 2x, 4x, 8x & dry/wet null
//   3. Peak click (dBFS) for ALL 12 directed transitions (1x <-> 2x <-> 4x <-> 8x)
//      on sine sweep, step, and impulse (both linear-identity & active nonlinear V-STRIP X)
//   4. Interleaved CPU benchmark: Shared Resampling vs Per-Stage Independent Resampling
//   5. DAW stress tests: rapid automation, sample-rate change, per-module bypass during switch
#include "rt_guard.h"
#include "SharedOversampler.h"
#include "VStripXChain.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <ctime>
#include <limits>
#include <vector>

using Strip = vsx_os::ZeroClickSharedStrip<vsx_proto::VStripXChain, vsx_proto::StripParams>;
using Params = vsx_proto::StripParams;

static double toDb(double v) {
    return 20.0 * std::log10(std::max(v, 1e-12));
}

static double cpuNow() {
    return static_cast<double>(std::clock()) / static_cast<double>(CLOCKS_PER_SEC);
}

// Compute exact peak & energy-weighted centroid lag of an impulse response
static void measureImpulseLag(int os, double sr, int& peakIdx, double& centroid, double& peakVal) {
    Strip s;
    s.prepare(sr, os);
    Params p;
    p.linearIdentity = true;
    const int N = 512;
    std::vector<float> L(N, 0.0f), R(N, 0.0f);
    const int impAt = 64;
    L[impAt] = 1.0f;
    R[impAt] = 1.0f;
    s.processBlock(L.data(), R.data(), N, p, false);

    peakIdx = 0;
    peakVal = 0.0;
    for (int i = 0; i < N; ++i) {
        if (std::abs(L[i]) > peakVal) {
            peakVal = std::abs(L[i]);
            peakIdx = i;
        }
    }
    // Parabolic / energy-weighted centroid around peak (+/- 32 samples)
    double num = 0.0, den = 0.0;
    for (int i = std::max(0, peakIdx - 32); i < std::min(N, peakIdx + 32); ++i) {
        const double e = static_cast<double>(L[i]) * static_cast<double>(L[i]);
        num += static_cast<double>(i - impAt) * e;
        den += e;
    }
    centroid = (den > 0.0) ? (num / den) : -1.0;
    peakIdx -= impAt;
}

enum class Stimulus { SineSweep, Step, Impulse };

static void genStimulus(Stimulus st, double sr, int N, std::vector<float>& L, std::vector<float>& R) {
    L.assign(static_cast<size_t>(N), 0.0f);
    R.assign(static_cast<size_t>(N), 0.0f);
    constexpr double kTwoPi = 6.28318530717958647692;
    if (st == Stimulus::SineSweep) {
        // Log sine sweep 40 Hz -> 12 kHz at -6 dBFS (0.5 FS)
        const double f0 = 40.0, f1 = 12000.0;
        const double T = static_cast<double>(N) / sr;
        const double k = std::log(f1 / f0) / T;
        for (int i = 0; i < N; ++i) {
            const double t = static_cast<double>(i) / sr;
            const double ph = kTwoPi * f0 * (std::exp(k * t) - 1.0) / k;
            L[static_cast<size_t>(i)] = static_cast<float>(0.5 * std::sin(ph));
            R[static_cast<size_t>(i)] = static_cast<float>(0.5 * std::cos(ph));
        }
    } else if (st == Stimulus::Step) {
        // Smooth step onset at i=256 to 0.5 FS plateau (so switch at N/2 happens on live DC step)
        for (int i = 0; i < N; ++i) {
            const float v = (i >= 256) ? 0.5f : 0.0f;
            L[static_cast<size_t>(i)] = v;
            R[static_cast<size_t>(i)] = -0.5f * v;
        }
    } else {
        // Periodic impulse train (every 512 samples) — switch hits right across active impulses
        for (int i = 512; i < N; i += 512) {
            L[static_cast<size_t>(i)] = 0.75f;
            R[static_cast<size_t>(i)] = 0.75f;
        }
    }
}

// Measure peak click (dBFS) during switch from osA -> osB.
// Method:
//   - Linear mode: exact difference |y_switch[n] - y_ref_osB[n]| inside [swAt, swAt + warm + fade + 128]
//     (Wait: for sine sweep near Nyquist, 1x has no brickwall while 2x/4x/8x have UpA/DownA,
//      so we measure BOTH 2nd-order finite-difference click excess over steady-state max(d2_refA, d2_refB)
//      AND direct residual for bandlimited signals!)
struct ClickMetrics {
    double residualDb;    // max |y_sw - y_ref| in linear mode (bandlimited)
    double d2ExcessDb;    // max excess 2nd-diff discontinuity in active nonlinear V-STRIP X mode
    bool finiteOk;
};

static ClickMetrics measureSwitch(int osA, int osB, Stimulus st, double sr) {
    const int N = 8192;
    const int swAt = 4096;
    const int block = 64;

    std::vector<float> inL, inR;
    genStimulus(st, sr, N, inL, inR);

    // 1. Linear-identity residual test (isolates resampler/alignment/crossfade clicks)
    auto runMode = [&](bool linear, bool doSwitch, int startOs, int endOs) {
        Strip s;
        s.prepare(sr, startOs);
        Params p;
        p.linearIdentity = linear;
        p.drive = 1.6;
        p.compAmount = 0.45;
        p.tapeDrive = 1.4;
        p.outGain = 1.0;

        std::vector<float> oL = inL, oR = inR;
        rt_armed = true;
        for (int i = 0; i < N; i += block) {
            if (doSwitch && i == swAt) s.requestOs(endOs);
            s.processBlock(oL.data() + i, oR.data() + i, block, p, false);
        }
        rt_armed = false;
        return oL;
    };

    const auto linSw = runMode(true, true, osA, osB);
    const auto linRefA = runMode(true, false, osA, osA);
    const auto linRefB = runMode(true, false, osB, osB);

    const int wStart = swAt;
    const int wEnd = std::min(N - 2, swAt + vsx_os::kWarmupSamples + static_cast<int>(0.020 * sr) + 128);

    // For linear identity: during warmup output must match linRefA; during fade output is convex combination of linRefA & linRefB;
    // after fade output must match linRefB. Any click/misalignment creates error outside the [linRefA, linRefB] envelope!
    double maxLinErr = 0.0;
    for (int i = wStart; i < wEnd; ++i) {
        const double y = linSw[static_cast<size_t>(i)];
        const double a = linRefA[static_cast<size_t>(i)];
        const double b = linRefB[static_cast<size_t>(i)];
        const double lo = std::min(a, b);
        const double hi = std::max(a, b);
        const double dist = (y < lo) ? (lo - y) : ((y > hi) ? (y - hi) : 0.0);
        maxLinErr = std::max(maxLinErr, dist);
    }

    // 2. Active nonlinear V-STRIP X 2nd-difference click excess test (PR #84 style)
    const auto nlSw = runMode(false, true, osA, osB);
    const auto nlRefA = runMode(false, false, osA, osA);
    const auto nlRefB = runMode(false, false, osB, osB);

    bool finiteOk = true;
    double maxD2Excess = 0.0;
    for (int i = wStart; i < wEnd; ++i) {
        const size_t k = static_cast<size_t>(i);
        if (!std::isfinite(nlSw[k])) finiteOk = false;
        const double d2Sw = std::abs(nlSw[k] - 2.0 * nlSw[k - 1] + nlSw[k - 2]);
        const double d2A  = std::abs(nlRefA[k] - 2.0 * nlRefA[k - 1] + nlRefA[k - 2]);
        const double d2B  = std::abs(nlRefB[k] - 2.0 * nlRefB[k - 1] + nlRefB[k - 2]);
        const double excess = std::max(0.0, d2Sw - std::max(d2A, d2B));
        maxD2Excess = std::max(maxD2Excess, excess);
    }

    return {toDb(maxLinErr), toDb(maxD2Excess), finiteOk};
}

int main() {
    bool allPass = true;
    constexpr double kSr = 48000.0;
    const int rates[4] = {1, 2, 4, 8};

    std::printf("=== 1. GROUP-DELAY ALIGNMENT (target PDC = %d host samples @ 48 kHz) ===\n", vsx_os::kTotalLatency);
    for (int os : rates) {
        int pk = 0; double cent = 0.0, val = 0.0;
        measureImpulseLag(os, kSr, pk, cent, val);
        const double err = std::abs(cent - static_cast<double>(vsx_os::kTotalLatency));
        std::printf("  OS=%dx | peak_lag=%d samples | centroid=%.6f samples | error=%.6f samples | peak=%.6f\n",
                    os, pk, cent, err, val);
        if (pk != vsx_os::kTotalLatency || err > 1e-3) allPass = false;
    }

    // Dry vs Wet bypass null test at 4x (linearIdentity)
    {
        Strip s;
        s.prepare(kSr, 4);
        Params p; p.linearIdentity = true;
        const int N = 4096;
        std::vector<float> wL(N), wR(N), dL(N), dR(N);
        for (int i = 0; i < N; ++i) {
            const float x = static_cast<float>(0.5 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * i / kSr));
            wL[i] = dL[i] = x; wR[i] = dR[i] = -x;
        }
        s.processBlock(wL.data(), wR.data(), N, p, false);
        Strip sb; sb.prepare(kSr, 4);
        sb.processBlock(dL.data(), dR.data(), N, p, true);
        double maxDiff = 0.0;
        for (int i = 512; i < N; ++i) maxDiff = std::max(maxDiff, std::abs(static_cast<double>(wL[i]) - static_cast<double>(dL[i])));
        std::printf("  Dry/Wet 1 kHz null @ 4x (after settle): %.2f dBFS\n", toDb(maxDiff));
        if (toDb(maxDiff) > -90.0) allPass = false;
    }

    std::printf("\n=== 2. ZERO-CLICK SWITCH MATRIX (ALL 12 PAIRS, 48 kHz & 96 kHz) ===\n");
    const double matrixSrs[2] = {48000.0, 96000.0};
    for (double msr : matrixSrs) {
        std::printf("  --- Sample Rate: %.0f Hz ---\n", msr);
        std::printf("  Pair    | Sweep linErr / NL d2Ex | Step  linErr / NL d2Ex | Imp   linErr / NL d2Ex | Status\n");
        double worstLinDb = -240.0, worstNlDb = -240.0;
        for (int a : rates) {
            for (int b : rates) {
                if (a == b) continue;
                const auto sw = measureSwitch(a, b, Stimulus::SineSweep, msr);
                const auto st = measureSwitch(a, b, Stimulus::Step, msr);
                const auto im = measureSwitch(a, b, Stimulus::Impulse, msr);
                const double pairLin = std::max({sw.residualDb, st.residualDb, im.residualDb});
                const double pairNl  = std::max({sw.d2ExcessDb, st.d2ExcessDb, im.d2ExcessDb});
                worstLinDb = std::max(worstLinDb, pairLin);
                worstNlDb  = std::max(worstNlDb, pairNl);
                const bool ok = sw.finiteOk && st.finiteOk && im.finiteOk && (pairLin < -95.0) && (pairNl < -70.0);
                if (!ok) allPass = false;
                std::printf("  %dx -> %dx | %7.2f / %7.2f dBFS | %7.2f / %7.2f dBFS | %7.2f / %7.2f dBFS | %s\n",
                            a, b, sw.residualDb, sw.d2ExcessDb, st.residualDb, st.d2ExcessDb, im.residualDb, im.d2ExcessDb,
                            ok ? "PASS" : "FAIL");
            }
        }
        std::printf("  WORST @ %.0f Hz: linear_residual=%.2f dBFS | nonlinear_d2_excess=%.2f dBFS\n", msr, worstLinDb, worstNlDb);
    }

    std::printf("\n=== 3. RT-SAFETY AUDIT (alloc=0, free=0) ===\n");
    std::printf("  rt_allocations=%lu rt_frees=%lu -> %s\n",
                rt_allocations, rt_frees, (rt_allocations == 0 && rt_frees == 0) ? "PASS" : "FAIL");
    if (rt_allocations != 0 || rt_frees != 0) allPass = false;

    std::printf("\n=== 4. DAW STRESS & REGRESSION TESTS (M6/M7/M10/C-1/H-1/H-2/Multi-SR) ===\n");
    {
        // 4a. Rapid automation every 32 samples (0.67 ms) + M7 maxD2 assertion
        Strip s; s.prepare(kSr, 1);
        Params p; p.drive = 1.5; p.compAmount = 0.4; p.tapeDrive = 1.3;
        const int N = 16384;
        std::vector<float> L(N), R(N);
        for (int i = 0; i < N; ++i) {
            L[i] = static_cast<float>(0.4 * std::sin(2.0 * 3.14159265358979323846 * 440.0 * i / kSr));
            R[i] = static_cast<float>(0.4 * std::cos(2.0 * 3.14159265358979323846 * 440.0 * i / kSr));
        }
        const int seq[6] = {8, 2, 4, 1, 8, 4};
        rt_armed = true;
        for (int i = 0; i < N; i += 32) {
            s.requestOs(seq[(i / 32) % 6]);
            if (i == 4096) p.byTs500 = true;
            if (i == 8192) p.byTs500 = false;
            s.processBlock(L.data() + i, R.data() + i, 32, p, false);
        }
        rt_armed = false;
        double maxAbs = 0.0, maxD2 = 0.0;
        bool fin = true;
        for (int i = 512; i < N; ++i) {
            if (!std::isfinite(L[i]) || !std::isfinite(R[i])) fin = false;
            maxAbs = std::max(maxAbs, static_cast<double>(std::abs(L[i])));
            maxD2 = std::max(maxD2, std::abs(L[i] - 2.0 * L[i - 1] + L[i - 2]));
        }
        const bool m7D2Ok = (toDb(maxD2) < -48.0);
        std::printf("  Rapid automation (0.67 ms) + TS500 bypass: finite=%d maxAbs=%.4f maxD2=%.2f dBFS alloc=%lu free=%lu -> %s\n",
                    fin ? 1 : 0, maxAbs, toDb(maxD2), rt_allocations, rt_frees,
                    (fin && maxAbs <= 2.0 && m7D2Ok && rt_allocations == 0 && rt_frees == 0) ? "PASS" : "FAIL");
        if (!fin || maxAbs > 2.0 || !m7D2Ok || rt_allocations != 0 || rt_frees != 0) allPass = false;

        // 4b. Sample-rate sweep (44.1k/48k/88.2k/96k/192k @ 8x) alignment check
        const double srs[5] = {44100.0, 48000.0, 88200.0, 96000.0, 192000.0};
        bool srOk = true;
        for (double sr : srs) {
            int pk = 0; double cent = 0.0, val = 0.0;
            measureImpulseLag(8, sr, pk, cent, val);
            if (pk != vsx_os::kTotalLatency || std::abs(cent - vsx_os::kTotalLatency) > 1e-3) srOk = false;
        }
        std::printf("  Sample-rate sweep (44.1k/48k/88.2k/96k/192k @ 8x): constant PDC=%d -> %s\n",
                    vsx_os::kTotalLatency, srOk ? "PASS" : "FAIL");
        if (!srOk) allPass = false;

        // 4c. M6: Mid-fade requestOs(2) during 1x -> 8x must NOT abort fade, must hit 8x first, then settle to 2x
        {
            Strip m6; m6.prepare(kSr, 1);
            Params mp; mp.drive = 1.4; mp.compAmount = 0.35; mp.tapeDrive = 1.2;
            const int M = 8192;
            std::vector<float> mL(M), mR(M);
            for (int i = 0; i < M; ++i) {
                mL[i] = static_cast<float>(0.4 * std::sin(2.0 * 3.14159265358979323846 * 440.0 * i / kSr));
                mR[i] = mL[i];
            }
            bool sawFadingLatch = false;
            bool stayedFadingAfterReq = false;
            bool hit8First = false;
            int firstTransitionOs = 0;
            double m6MaxD2 = 0.0;
            bool m6Fin = true;

            m6.requestOs(8);
            for (int i = 0; i < M; ++i) {
                m6.processBlock(&mL[static_cast<size_t>(i)], &mR[static_cast<size_t>(i)], 1, mp, false);
                if (!sawFadingLatch && m6.state == Strip::State::Fading && m6.fadePos > 0) {
                    sawFadingLatch = true;
                    m6.requestOs(2);
                    stayedFadingAfterReq = (m6.state == Strip::State::Fading);
                }
                if (firstTransitionOs == 0 && m6.currentOs() != 1) {
                    firstTransitionOs = m6.currentOs();
                    hit8First = (firstTransitionOs == 8);
                }
                if (i >= 512) {
                    if (!std::isfinite(mL[static_cast<size_t>(i)])) m6Fin = false;
                    m6MaxD2 = std::max(m6MaxD2, std::abs(mL[static_cast<size_t>(i)] - 2.0 * mL[static_cast<size_t>(i - 1)] + mL[static_cast<size_t>(i - 2)]));
                }
            }
            const bool settledTo2 = (m6.currentOs() == 2 && !m6.isTransitioning());
            const bool m6Ok = sawFadingLatch && stayedFadingAfterReq && hit8First && settledTo2 && m6Fin && (toDb(m6MaxD2) < -48.0);
            std::printf("  M6 mid-fade latch (1x->8x, req 2x mid-fade): stayedFading=%d hit8First=%d finalOs=%dx maxD2=%.2f dBFS -> %s\n",
                        stayedFadingAfterReq ? 1 : 0, hit8First ? 1 : 0, m6.currentOs(), toDb(m6MaxD2), m6Ok ? "PASS" : "FAIL");
            if (!m6Ok) allPass = false;
        }

        // 4d. M7: Impulse lag with linearIdentity=false, byTs500=true across 1x/2x/4x/8x
        {
            bool m7LagOk = true;
            for (int os : rates) {
                Strip m7; m7.prepare(kSr, os);
                Params mp; mp.linearIdentity = false; mp.byTs500 = true; mp.byMp573 = true; mp.byDyn = true; mp.byDriver = true;
                const int Nimp = 512;
                const int impAt = 64;
                std::vector<float> iL(Nimp, 0.0f), iR(Nimp, 0.0f);
                iL[impAt] = 0.5f; iR[impAt] = 0.5f;
                m7.processBlock(iL.data(), iR.data(), Nimp, mp, false);
                int pk = 0; float pv = 0.0f;
                for (int i = 0; i < Nimp; ++i) {
                    if (std::abs(iL[static_cast<size_t>(i)]) > pv) {
                        pv = std::abs(iL[static_cast<size_t>(i)]);
                        pk = i;
                    }
                }
                if ((pk - impAt) != vsx_os::kTotalLatency) m7LagOk = false;
            }
            std::printf("  M7 nonlinear byTs500=true impulse PDC across 1x/2x/4x/8x (target %d) -> %s\n",
                        vsx_os::kTotalLatency, m7LagOk ? "PASS" : "FAIL");
            if (!m7LagOk) allPass = false;
        }

        // 4e. M10: Inject NaN, +Inf, -Inf, 1e9f right at switch sample
        {
            Strip m10; m10.prepare(kSr, 1);
            Params mp; mp.drive = 1.6; mp.compAmount = 0.45; mp.tapeDrive = 1.4; mp.outGain = 1.0;
            const int M = 4096;
            std::vector<float> mL(M, 0.0f), mR(M, 0.0f);
            for (int i = 0; i < M; ++i) {
                mL[static_cast<size_t>(i)] = static_cast<float>(0.3 * std::sin(2.0 * 3.14159265358979323846 * 440.0 * i / kSr));
                mR[static_cast<size_t>(i)] = mL[static_cast<size_t>(i)];
            }
            mL[1024] = std::numeric_limits<float>::quiet_NaN();
            mR[1024] = std::numeric_limits<float>::infinity();
            mL[1025] = -std::numeric_limits<float>::infinity();
            mR[1025] = 1e9f;
            for (int i = 0; i < M; i += 64) {
                if (i == 1024) m10.requestOs(8);
                m10.processBlock(mL.data() + i, mR.data() + i, 64, mp, false);
            }
            bool finOk = true;
            double m10Max = 0.0;
            for (int i = 0; i < M; ++i) {
                if (!std::isfinite(mL[static_cast<size_t>(i)]) || !std::isfinite(mR[static_cast<size_t>(i)])) finOk = false;
                m10Max = std::max(m10Max, static_cast<double>(std::max(std::abs(mL[static_cast<size_t>(i)]), std::abs(mR[static_cast<size_t>(i)]))));
            }
            const bool m10Ok = finOk && (m10Max < 2.0);
            std::printf("  M10 NaN/+Inf/-Inf/1e9f at switch sample: finite=%d maxAbs=%.4f -> %s\n",
                        finOk ? 1 : 0, m10Max, m10Ok ? "PASS" : "FAIL");
            if (!m10Ok) allPass = false;
        }

        // 4f. C-1: Negative & NaN tapeDrive with byDriver=true
        {
            bool c1Ok = true;
            double worstC1 = 0.0;
            const double badDrives[3] = {-1.0, 0.0, std::numeric_limits<double>::quiet_NaN()};
            for (double bd : badDrives) {
                Strip c1; c1.prepare(kSr, 4);
                Params cp; cp.drive = 1.5; cp.compAmount = 0.3; cp.tapeDrive = bd; cp.outGain = 1.0; cp.byDriver = true;
                const int M = 1024;
                std::vector<float> cL(M), cR(M);
                for (int i = 0; i < M; ++i) {
                    cL[static_cast<size_t>(i)] = static_cast<float>(0.5 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * i / kSr));
                    cR[static_cast<size_t>(i)] = cL[static_cast<size_t>(i)];
                }
                c1.processBlock(cL.data(), cR.data(), M, cp, false);
                for (int i = 0; i < M; ++i) {
                    if (!std::isfinite(cL[static_cast<size_t>(i)]) || !std::isfinite(cR[static_cast<size_t>(i)])) c1Ok = false;
                    worstC1 = std::max(worstC1, static_cast<double>(std::max(std::abs(cL[static_cast<size_t>(i)]), std::abs(cR[static_cast<size_t>(i)]))));
                }
            }
            c1Ok = c1Ok && (worstC1 < 2.0);
            std::printf("  C-1 bad tapeDrive (-1, 0, NaN) w/ byDriver=true: maxAbs=%.4f -> %s\n",
                        worstC1, c1Ok ? "PASS" : "FAIL");
            if (!c1Ok) allPass = false;
        }

        // 4g. H-1: Bit-exact L/R symmetry when toggling byDriver at 4x & 8x + L==R aliasing check
        {
            bool h1Ok = true;
            double maxAsym = 0.0;
            for (int os : {4, 8}) {
                Strip h1; h1.prepare(kSr, os);
                Params hp; hp.drive = 1.6; hp.compAmount = 0.4; hp.tapeDrive = 1.3; hp.outGain = 1.0;
                const int M = 2048;
                std::vector<float> hL(M), hR(M);
                for (int i = 0; i < M; ++i) {
                    const float v = static_cast<float>(0.45 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * i / kSr));
                    hL[static_cast<size_t>(i)] = v;
                    hR[static_cast<size_t>(i)] = v;
                }
                for (int i = 0; i < M; i += 64) {
                    hp.byDriver = ((i / 64) % 4) >= 2;
                    hp.byMp573 = ((i / 64) % 6) >= 3;
                    h1.processBlock(hL.data() + i, hR.data() + i, 64, hp, false);
                }
                for (int i = 0; i < M; ++i) {
                    maxAsym = std::max(maxAsym, std::abs(static_cast<double>(hL[static_cast<size_t>(i)]) - static_cast<double>(hR[static_cast<size_t>(i)])));
                }
            }
            // L == R pointer aliasing check
            Strip aliasStrip; aliasStrip.prepare(kSr, 8);
            Strip refStrip; refStrip.prepare(kSr, 8);
            Params ap; ap.drive = 1.5; ap.compAmount = 0.3; ap.tapeDrive = 1.2; ap.outGain = 1.0;
            std::vector<float> mono(1024), refL(1024), refR(1024);
            for (int i = 0; i < 1024; ++i) {
                const float v = static_cast<float>(0.4 * std::sin(2.0 * 3.14159265358979323846 * 440.0 * i / kSr));
                mono[static_cast<size_t>(i)] = refL[static_cast<size_t>(i)] = refR[static_cast<size_t>(i)] = v;
            }
            aliasStrip.processBlock(mono.data(), mono.data(), 1024, ap, false);
            refStrip.processBlock(refL.data(), refR.data(), 1024, ap, false);
            double aliasErr = 0.0;
            for (int i = 0; i < 1024; ++i) {
                aliasErr = std::max(aliasErr, std::abs(static_cast<double>(mono[static_cast<size_t>(i)]) - static_cast<double>(refL[static_cast<size_t>(i)])));
            }
            h1Ok = (maxAsym == 0.0) && (aliasErr == 0.0);
            std::printf("  H-1 stereo L/R symmetry @ 4x/8x (max|L-R|=%.17g) & L==R alias (err=%.17g) -> %s\n",
                        maxAsym, aliasErr, h1Ok ? "PASS" : "FAIL");
            if (!h1Ok) allPass = false;
        }

        // 4h. H-2: 1 s of 1e-35f subnormal tail at 8x -> 0 subnormal outputs & 0 subnormal states
        {
            Strip h2; h2.prepare(kSr, 8);
            Params hp; hp.drive = 1.5; hp.compAmount = 0.4; hp.tapeDrive = 1.3; hp.outGain = 1.0;
            const int M = 48000;
            std::vector<float> sL(M, 1e-35f), sR(M, 1e-35f);
            for (int i = 0; i < M; i += 64) {
                h2.processBlock(sL.data() + i, sR.data() + i, 64, hp, false);
            }
            int subOut = 0;
            for (int i = 0; i < M; ++i) {
                if (std::fpclassify(sL[static_cast<size_t>(i)]) == FP_SUBNORMAL) ++subOut;
                if (std::fpclassify(sR[static_cast<size_t>(i)]) == FP_SUBNORMAL) ++subOut;
            }
            int subState = 0;
            const auto& ch = h2.lanes[static_cast<size_t>(h2.activeLane)].chain;
            for (int c = 0; c < 2; ++c) {
                if (std::fpclassify(ch.preLp[c]) == FP_SUBNORMAL) ++subState;
                if (std::fpclassify(ch.env[c]) == FP_SUBNORMAL) ++subState;
                if (std::fpclassify(ch.grSmooth[c]) == FP_SUBNORMAL) ++subState;
                if (std::fpclassify(ch.tapeHyst[c]) == FP_SUBNORMAL) ++subState;
                if (std::fpclassify(ch.drvState[c]) == FP_SUBNORMAL) ++subState;
            }
            const bool h2Ok = (subOut == 0 && subState == 0);
            std::printf("  H-2 subnormal tail (1 s @ 8x, 1e-35f): subnormal_outputs=%d subnormal_states=%d -> %s\n",
                        subOut, subState, h2Ok ? "PASS" : "FAIL");
            if (!h2Ok) allPass = false;
        }

        // 4i. M5: Rate-scaling coefficient check (1x/2x/4x/8x) + behavioral compressor attack step response (1x vs 8x)
        {
            constexpr double kTwoPi = 6.28318530717958647692;
            bool m5CoeffOk = true;
            double maxCoeffErr = 0.0;
            double pre1x = 0.0, atk1x = 0.0, rel1x = 0.0, tape1x = 0.0, drv1x = 0.0;
            float fDyn1x = 0.0f;

            for (int rIdx = 0; rIdx < 4; ++rIdx) {
                const int os = rates[rIdx];
                Strip m5s;
                m5s.prepare(kSr, os);
                const auto& ch = m5s.lanes[static_cast<size_t>(m5s.activeLane)].chain;

                const double preRate = (os == 1) ? kSr : (2.0 * kSr);
                const double innerRate = kSr * static_cast<double>(os);
                const double drvRate = preRate;

                const double expPre  = 1.0 - std::exp(-kTwoPi * 32000.0 / preRate);
                const double expAtk  = 1.0 - std::exp(-1.0 / (0.005 * innerRate));
                const double expRel  = 1.0 - std::exp(-1.0 / (0.080 * innerRate));
                const double expTape = 1.0 - std::exp(-kTwoPi * 24000.0 / innerRate);
                const double expDrv  = 1.0 - std::exp(-kTwoPi * 35000.0 / drvRate);

                maxCoeffErr = std::max(maxCoeffErr, std::abs(ch.preA - expPre));
                maxCoeffErr = std::max(maxCoeffErr, std::abs(ch.atkA - expAtk));
                maxCoeffErr = std::max(maxCoeffErr, std::abs(ch.relA - expRel));
                maxCoeffErr = std::max(maxCoeffErr, std::abs(ch.tapeA - expTape));
                maxCoeffErr = std::max(maxCoeffErr, std::abs(ch.drvA - expDrv));

                if (os == 1) {
                    pre1x = ch.preA;
                    atk1x = ch.atkA;
                    rel1x = ch.relA;
                    tape1x = ch.tapeA;
                    drv1x = ch.drvA;
                    fDyn1x = ch.fDyn.step;
                } else {
                    if (!(ch.preA < pre1x && ch.atkA < atk1x && ch.relA < rel1x &&
                          ch.tapeA < tape1x && ch.drvA < drv1x && ch.fDyn.step < fDyn1x)) {
                        m5CoeffOk = false;
                    }
                }
            }
            if (maxCoeffErr > 1e-9) m5CoeffOk = false;

            // Behavioral compressor attack step response: 1x vs 8x
            auto runCompStep = [&](int os) {
                Strip cs;
                cs.prepare(kSr, os);
                Params cp;
                cp.linearIdentity = false;
                cp.byMp573 = true;
                cp.byDyn = false;
                cp.byTs500 = true;
                cp.byDriver = true;
                cp.compAmount = 0.8;
                const int M = 1024;
                std::vector<float> cL(static_cast<size_t>(M), 0.8f);
                std::vector<float> cR(static_cast<size_t>(M), 0.8f);
                for (int i = 0; i < M; i += 64) {
                    cs.processBlock(cL.data() + i, cR.data() + i, 64, cp, false);
                }
                return cL;
            };
            const auto step1x = runCompStep(1);
            const auto step8x = runCompStep(8);
            double maxStepDiff = 0.0;
            for (int i = 160; i < 640; ++i) {
                maxStepDiff = std::max(maxStepDiff, std::abs(static_cast<double>(step1x[static_cast<size_t>(i)]) -
                                                             static_cast<double>(step8x[static_cast<size_t>(i)])));
            }
            const bool m5BehOk = (maxStepDiff < 0.02);
            const bool m5Ok = m5CoeffOk && m5BehOk;
            std::printf("  M5 rate-scaling (1x/2x/4x/8x): maxCoeffErr=%.3e maxCompStepDiff(1x vs 8x)=%.5f -> %s\n",
                        maxCoeffErr, maxStepDiff, m5Ok ? "PASS" : "FAIL");
            if (!m5Ok) allPass = false;
        }

        // 4j. M13: Small-positive tapeDrive latch-up regression test (DC 0.5f & sine, byDriver=true)
        {
            const double smallDrives[5] = {0.001, 0.0015, 0.005, 0.01, 0.05};
            bool m13Fin = true;
            double m13MaxAbs = 0.0;
            for (double td : smallDrives) {
                for (int mode = 0; mode < 2; ++mode) {
                    Strip m13;
                    m13.prepare(kSr, 4);
                    Params mp;
                    mp.drive = 1.0;
                    mp.compAmount = 0.0;
                    mp.tapeDrive = td;
                    mp.outGain = 1.0;
                    mp.byDriver = true;
                    const int M = 4096;
                    std::vector<float> mL(static_cast<size_t>(M), 0.0f);
                    std::vector<float> mR(static_cast<size_t>(M), 0.0f);
                    for (int i = 0; i < M; ++i) {
                        const float v = (mode == 0)
                            ? 0.5f
                            : static_cast<float>(0.5 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * static_cast<double>(i) / kSr));
                        mL[static_cast<size_t>(i)] = v;
                        mR[static_cast<size_t>(i)] = v;
                    }
                    for (int i = 0; i < M; i += 64) {
                        m13.processBlock(mL.data() + i, mR.data() + i, 64, mp, false);
                    }
                    for (int i = 0; i < M; ++i) {
                        const float oL = mL[static_cast<size_t>(i)];
                        const float oR = mR[static_cast<size_t>(i)];
                        if (!std::isfinite(oL) || !std::isfinite(oR)) m13Fin = false;
                        m13MaxAbs = std::max(m13MaxAbs, static_cast<double>(std::max(std::abs(oL), std::abs(oR))));
                    }
                }
            }
            const bool m13Ok = m13Fin && (m13MaxAbs < 2.0);
            std::printf("  M13 small-positive tapeDrive latch-up (0.001..0.05, DC/sine, byDriver=true): finite=%d maxAbs=%.4f -> %s\n",
                        m13Fin ? 1 : 0, m13MaxAbs, m13Ok ? "PASS" : "FAIL");
            if (!m13Ok) allPass = false;
        }
    }

    std::printf("\n=== 5. CPU BENCHMARK: SHARED RESAMPLING vs PER-STAGE INDEPENDENT RESAMPLING ===\n");
    std::printf("  (Stereo 48 kHz, 1.0 s audio per round, interleaved best-of-8 CPU time)\n");
    {
        const int durSamples = 48000;
        const int block = 64;
        const int rounds = 8;
        std::vector<float> srcL(durSamples), srcR(durSamples);
        for (int i = 0; i < durSamples; ++i) {
            srcL[i] = static_cast<float>(0.5 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * i / kSr));
            srcR[i] = static_cast<float>(0.5 * std::cos(2.0 * 3.14159265358979323846 * 1000.0 * i / kSr));
        }
        Params p; p.drive = 1.6; p.compAmount = 0.45; p.tapeDrive = 1.4; p.outGain = 1.0;
        volatile float sink = 0.0f;

        for (int os : rates) {
            double bestShared = 1e9, bestNaive = 1e9;
            for (int r = 0; r < rounds; ++r) {
                {
                    Strip shared; shared.prepare(kSr, os);
                    std::vector<float> L = srcL, R = srcR;
                    const double t0 = cpuNow();
                    for (int i = 0; i < durSamples; i += block)
                        shared.processBlock(L.data() + i, R.data() + i, block, p, false);
                    bestShared = std::min(bestShared, cpuNow() - t0);
                    sink += L[durSamples - 1];
                }
                {
                    vsx_proto::PerStageResampledStrip naive; naive.prepare(kSr, os);
                    std::vector<float> L = srcL, R = srcR;
                    const double t0 = cpuNow();
                    for (int i = 0; i < durSamples; i += block)
                        naive.processBlock(L.data() + i, R.data() + i, block, p);
                    bestNaive = std::min(bestNaive, cpuNow() - t0);
                    sink += L[durSamples - 1];
                }
            }
            const double savedPct = (bestNaive > 0.0) ? (100.0 * (bestNaive - bestShared) / bestNaive) : 0.0;
            const double speedup = (bestShared > 0.0) ? (bestNaive / bestShared) : 1.0;
            std::printf("  OS=%dx | Shared=%6.2f ms (%.2f%% RT) | Per-Stage=%6.2f ms (%.2f%% RT) | Saved=%5.1f%% (%.2fx)\n",
                        os, bestShared * 1000.0, bestShared * 100.0, bestNaive * 1000.0, bestNaive * 100.0, savedPct, speedup);
        }
        (void)sink;
    }

    std::printf("\nOVERALL VERDICT: %s\n", allPass ? "PASS" : "FAIL");
    return allPass ? 0 : 1;
}
