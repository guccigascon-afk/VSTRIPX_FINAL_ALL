// S13a Benchmark & Verification Harness for SchurBlockSolver (B=32, B=64)
// Tests:
//   1. Real emitted circuit: discrete_preamp (NV=18, NS=6, M=49, diodes + BJTs)
//   2. Synthetic NV=36 nonlinear diode-resistor ladder (NV=36 > kMaxActive=32, NS=6, M=36)
//   3. 0 RT heap allocations on audio path (custom global operator new/new[] counter)
//   4. Active-set partition correctness, overdrive fallback, NaN/Inf == 0
//   5. Interleaved A/B CPU benchmark (ABABAB..., >= 5 trials) for B=32 & B=64 vs gmkdk::Model::process
//   6. Waveform null RMS dB vs baseline full Newton at 0.05 FS, 0.5 FS, 2.0 FS
//
// Compile ONLY into a temporary directory (no committed binaries).

#include "gmk_dk_runtime.h"
#include "discrete_preamp_dk.h"
#include "schur_block_solver.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <new>
#include <numeric>
#include <string>
#include <vector>

#ifndef S13A_DISABLE_ALLOC_HOOK
#if defined(__GNUC__) || defined(__clang__)
#define S13A_NOINLINE __attribute__((noinline))
#else
#define S13A_NOINLINE
#endif
static std::atomic<bool> gTrackAllocs{false};
static std::atomic<long> gAllocCount{0};

S13A_NOINLINE void* operator new(std::size_t sz) {
    if (gTrackAllocs.load(std::memory_order_relaxed)) {
        gAllocCount.fetch_add(1, std::memory_order_relaxed);
    }
    void* p = std::malloc(sz == 0 ? 1 : sz);
    if (!p) throw std::bad_alloc();
    return p;
}
S13A_NOINLINE void* operator new[](std::size_t sz) {
    if (gTrackAllocs.load(std::memory_order_relaxed)) {
        gAllocCount.fetch_add(1, std::memory_order_relaxed);
    }
    void* p = std::malloc(sz == 0 ? 1 : sz);
    if (!p) throw std::bad_alloc();
    return p;
}
S13A_NOINLINE void operator delete(void* p) noexcept { std::free(p); }
S13A_NOINLINE void operator delete[](void* p) noexcept { std::free(p); }
S13A_NOINLINE void operator delete(void* p, std::size_t) noexcept { std::free(p); }
S13A_NOINLINE void operator delete[](void* p, std::size_t) noexcept { std::free(p); }
#else
static std::atomic<bool> gTrackAllocs{false};
static std::atomic<long> gAllocCount{0};
#endif

namespace {

constexpr double kPi = 3.14159265358979323846;

gmkdk::Config makeNv36DiodeLadder() {
    gmkdk::Config c{};
    c.name = "NV36_DIODE_LADDER";
    c.M = 36;
    c.ns = 6;
    c.nv = 36;
    c.npotgroups = 0;
    c.dcOutSubtract = 0.0;
    c.gshift = 0.0;
    c.hasEc = false;

    constexpr double gSeries = 1.0 / 100.0;   // 100 ohm series ladder
    constexpr double gShunt = 1.0 / 10000.0;  // 10 kOhm shunt to ground
    constexpr double gIn = 1.0 / 100.0;       // 100 ohm input feed

    c.G0.push_back({0, 0, gIn});
    c.bu.push_back({0, 0, gIn});
    c.d.push_back({5, 0, 1.0}); // observe stage 1 output (strongly shaped by ladder)

    for (int k = 0; k < 36; ++k) {
        c.G0.push_back({k, k, gShunt});
        if (k + 1 < 36) {
            c.G0.push_back({k, k, gSeries});
            c.G0.push_back({k + 1, k + 1, gSeries});
            c.G0.push_back({k, k + 1, -gSeries});
            c.G0.push_back({k + 1, k, -gSeries});
        }
        // Alternating polarity 1N4148-class diodes -> symmetric clipping on both half-cycles
        const double sgn = (k % 2 == 0) ? 1.0 : -1.0;
        c.Nv.push_back({k, k, sgn});
        c.Ni.push_back({k, k, sgn});
        gmkdk::Dev d{};
        d.kind = 0;
        d.k = k;
        d.p[0] = 2.52e-9; // IS
        d.p[1] = 1.752;   // N
        d.p[2] = 0.0;     // RS
        d.p[3] = 0.0;     // BV off
        c.dev.push_back(d);
    }

    // 6 grounded capacitors (nodes 5, 11, 17, 23, 29, 35)
    constexpr double kCap = 2.2e-8; // 22 nF
    for (int s = 0; s < 6; ++s) {
        const int node = s * 6 + 5;
        c.U.push_back({node, s, 1.0});
        c.Q.push_back({s, node, kCap});
    }
    return c;
}

// Tiny coupled 2-diode circuit (M=2, NS=1, NV=2) designed so that moderate input
// leaves port 1 below theta in the linear predictor while nonlinear coupling /
// residual breaches 1e-8 (or theta). Deterministically exercises the inactive-port
// guard and kills MUTATE_SKIP_INACTIVE_CHECK.
gmkdk::Config makeInactiveCrossConfig() {
    gmkdk::Config c{};
    c.name = "INACTIVE_CROSS_2P";
    c.M = 2;
    c.ns = 1;
    c.nv = 2;
    c.npotgroups = 0;
    c.dcOutSubtract = 0.0;
    c.gshift = 0.0;
    c.hasEc = false;

    constexpr double gIn = 1.0 / 100.0;
    constexpr double gC = 1.0 / 1000.0;   // couples node 0 -> node 1
    constexpr double gSh = 1.0 / 1000.0;  // keeps node 1 below theta in linear predictor
    c.G0.push_back({0, 0, gIn + gC});
    c.G0.push_back({1, 1, gC + gSh});
    c.G0.push_back({0, 1, -gC});
    c.G0.push_back({1, 0, -gC});
    c.bu.push_back({0, 0, gIn});
    c.d.push_back({1, 0, 1.0});
    c.U.push_back({0, 0, 1.0});
    c.Q.push_back({0, 0, 1e-8});

    c.Nv.push_back({0, 0, 1.0});
    c.Ni.push_back({0, 0, 1.0});
    c.Nv.push_back({1, 1, 1.0});
    c.Ni.push_back({1, 1, 1.0});

    gmkdk::Dev d0{}; d0.kind = 0; d0.k = 0; d0.p[0] = 1e-5; d0.p[1] = 1.0; d0.p[2] = 0.0; d0.p[3] = 0.0;
    gmkdk::Dev d1{}; d1.kind = 0; d1.k = 1; d1.p[0] = 1e-5; d1.p[1] = 1.0; d1.p[2] = 0.0; d1.p[3] = 0.0;
    c.dev.push_back(d0);
    c.dev.push_back(d1);
    return c;
}

// Strongly nonlinear 4-port active-set circuit (M=4, NS=1, NV=4):
// Nodes 0-1 carry strong conducting diodes (IS=1e-5, anti-parallel) so na=2 < nv=4
// with large ||M_schur * dx|| (~50 mV). Nodes 2-3 are heavily attenuated inactive
// diodes (IS=1e-15). Verifies exact reduced Schur math with 0 fallbacks and
// deterministically kills MUTATE_SCHUR_SIGN.
gmkdk::Config makeStrongActiveConfig() {
    gmkdk::Config c{};
    c.name = "STRONG_ACTIVE_4P";
    c.M = 4;
    c.ns = 1;
    c.nv = 4;
    c.npotgroups = 0;
    c.dcOutSubtract = 0.0;
    c.gshift = 0.0;
    c.hasEc = false;

    constexpr double gIn = 1.0 / 100.0;
    constexpr double g01 = 1.0 / 100.0;
    constexpr double g12 = 1.0 / 100000.0; // attenuates nodes 2-3 strictly below theta
    constexpr double g23 = 1.0 / 10000.0;
    constexpr double gSh = 1.0 / 1000.0;
    c.G0.push_back({0, 0, gIn + g01 + gSh});
    c.G0.push_back({1, 1, g01 + g12 + gSh});
    c.G0.push_back({0, 1, -g01}); c.G0.push_back({1, 0, -g01});
    c.G0.push_back({2, 2, g12 + g23 + gSh});
    c.G0.push_back({1, 2, -g12}); c.G0.push_back({2, 1, -g12});
    c.G0.push_back({3, 3, g23 + gSh});
    c.G0.push_back({2, 3, -g23}); c.G0.push_back({3, 2, -g23});
    c.bu.push_back({0, 0, gIn});
    c.d.push_back({1, 0, 1.0});
    c.U.push_back({0, 0, 1.0});
    c.Q.push_back({0, 0, 1e-8});

    const double sgns[4] = {1.0, -1.0, 1.0, -1.0};
    const double iss[4]  = {1e-5, 1e-5, 1e-15, 1e-15};
    for (int k = 0; k < 4; ++k) {
        c.Nv.push_back({k, k, sgns[k]});
        c.Ni.push_back({k, k, sgns[k]});
        gmkdk::Dev d{};
        d.kind = 0; d.k = k; d.p[0] = iss[k]; d.p[1] = 1.0; d.p[2] = 0.0; d.p[3] = 0.0;
        c.dev.push_back(d);
    }
    return c;
}

struct LevelSpec {
    const char* name;
    double amp;
    double freq;
};

struct TimingStats {
    double medianUs = 0.0;
    double meanUs = 0.0;
    double minUs = 0.0;
    double maxUs = 0.0;
};

TimingStats summarizeUs(std::vector<double> vals) {
    TimingStats st{};
    if (vals.empty()) return st;
    std::sort(vals.begin(), vals.end());
    st.minUs = vals.front();
    st.maxUs = vals.back();
    const size_t n = vals.size();
    st.medianUs = (n % 2 == 1) ? vals[n / 2] : 0.5 * (vals[n / 2 - 1] + vals[n / 2]);
    st.meanUs = std::accumulate(vals.begin(), vals.end(), 0.0) / double(n);
    return st;
}

double computeNullRmsDb(const std::vector<double>& ref, const std::vector<double>& test, int& nanInfCount) {
    double e2 = 0.0;
    double r2 = 0.0;
    const size_t n = ref.size();
    for (size_t i = 0; i < n; ++i) {
        const double a = ref[i];
        const double b = test[i];
        if (!std::isfinite(a) || !std::isfinite(b)) {
            ++nanInfCount;
            continue;
        }
        const double d = b - a;
        e2 += d * d;
        r2 += a * a;
    }
    if (r2 <= 1e-30) return (e2 <= 1e-30) ? -300.0 : 0.0;
    if (e2 <= 1e-30) return -300.0;
    return 10.0 * std::log10(e2 / r2);
}

struct LevelResult {
    TimingStats base;
    TimingStats b32;
    TimingStats b64;
    double delta32Pct = 0.0;
    double delta64Pct = 0.0;
    double null32Db = 0.0;
    double null64Db = 0.0;
    double maxAbs32 = 0.0;
    double maxAbs64 = 0.0;
    gmkrd::SchurBlockStats st32{};
    gmkrd::SchurBlockStats st64{};
};

void preventOpt(double x) {
    volatile double sink = x;
    (void)sink;
}

LevelResult benchLevel(
    const gmkdk::Config& cfg,
    double fs,
    const LevelSpec& lvl,
    int nSamples,
    int trials,
    int& nanInfCount,
    long& rtAllocs
) {
    std::vector<double> input(size_t(nSamples), 0.0);
    for (int n = 0; n < nSamples; ++n) {
        input[size_t(n)] = lvl.amp * std::sin(2.0 * kPi * lvl.freq * double(n) / fs);
    }

    std::vector<double> outBase(size_t(nSamples), 0.0);
    std::vector<double> out32(size_t(nSamples), 0.0);
    std::vector<double> out64(size_t(nSamples), 0.0);

    gmkdk::Model mBase;
    mBase.prepare(cfg, fs, nullptr);
    gmkrd::SchurBlockSolver<32> s32;
    s32.prepare(cfg, fs, nullptr);
    gmkrd::SchurBlockSolver<64> s64;
    s64.prepare(cfg, fs, nullptr);

    // Warmup & capture reference/test waveforms + stats + RT alloc count
    mBase.resetStatesToDC();
    for (int n = 0; n < nSamples; ++n) outBase[size_t(n)] = mBase.process(input[size_t(n)]);

    s32.resetStatesToDC();
    s32.resetStats();
    gAllocCount.store(0, std::memory_order_relaxed);
    gTrackAllocs.store(true, std::memory_order_relaxed);
    s32.processBuffer(input.data(), out32.data(), nSamples);
    gTrackAllocs.store(false, std::memory_order_relaxed);
    rtAllocs += gAllocCount.load(std::memory_order_relaxed);
    const auto st32 = s32.stats;

    s64.resetStatesToDC();
    s64.resetStats();
    gAllocCount.store(0, std::memory_order_relaxed);
    gTrackAllocs.store(true, std::memory_order_relaxed);
    s64.processBuffer(input.data(), out64.data(), nSamples);
    gTrackAllocs.store(false, std::memory_order_relaxed);
    rtAllocs += gAllocCount.load(std::memory_order_relaxed);
    const auto st64 = s64.stats;

    LevelResult res{};
    res.st32 = st32;
    res.st64 = st64;
    res.null32Db = computeNullRmsDb(outBase, out32, nanInfCount);
    res.null64Db = computeNullRmsDb(outBase, out64, nanInfCount);
    for (int n = 0; n < nSamples; ++n) {
        if (std::isfinite(outBase[size_t(n)]) && std::isfinite(out32[size_t(n)])) {
            res.maxAbs32 = std::max(res.maxAbs32, std::fabs(out32[size_t(n)] - outBase[size_t(n)]));
        }
        if (std::isfinite(outBase[size_t(n)]) && std::isfinite(out64[size_t(n)])) {
            res.maxAbs64 = std::max(res.maxAbs64, std::fabs(out64[size_t(n)] - outBase[size_t(n)]));
        }
    }

    // Interleaved A/B/C trials (rotate order each trial to cancel thermal/cache drift)
    std::vector<double> tBase, t32, t64;
    tBase.reserve(size_t(trials));
    t32.reserve(size_t(trials));
    t64.reserve(size_t(trials));

    for (int tr = 0; tr < trials; ++tr) {
        const int order = tr % 3;
        auto runBase = [&]() {
            mBase.resetStatesToDC();
            const auto t0 = std::chrono::steady_clock::now();
            for (int n = 0; n < nSamples; ++n) outBase[size_t(n)] = mBase.process(input[size_t(n)]);
            const auto t1 = std::chrono::steady_clock::now();
            preventOpt(outBase[size_t(nSamples - 1)]);
            tBase.push_back(std::chrono::duration<double, std::micro>(t1 - t0).count() / double(nSamples));
        };
        auto run32 = [&]() {
            s32.resetStatesToDC();
            const auto t0 = std::chrono::steady_clock::now();
            s32.processBuffer(input.data(), out32.data(), nSamples);
            const auto t1 = std::chrono::steady_clock::now();
            preventOpt(out32[size_t(nSamples - 1)]);
            t32.push_back(std::chrono::duration<double, std::micro>(t1 - t0).count() / double(nSamples));
        };
        auto run64 = [&]() {
            s64.resetStatesToDC();
            const auto t0 = std::chrono::steady_clock::now();
            s64.processBuffer(input.data(), out64.data(), nSamples);
            const auto t1 = std::chrono::steady_clock::now();
            preventOpt(out64[size_t(nSamples - 1)]);
            t64.push_back(std::chrono::duration<double, std::micro>(t1 - t0).count() / double(nSamples));
        };

        if (order == 0) { runBase(); run32(); run64(); }
        else if (order == 1) { run32(); run64(); runBase(); }
        else { run64(); runBase(); run32(); }
    }

    res.base = summarizeUs(std::move(tBase));
    res.b32 = summarizeUs(std::move(t32));
    res.b64 = summarizeUs(std::move(t64));
    res.delta32Pct = 100.0 * (res.b32.medianUs - res.base.medianUs) / res.base.medianUs;
    res.delta64Pct = 100.0 * (res.b64.medianUs - res.base.medianUs) / res.base.medianUs;
    return res;
}

void printLevelJson(std::ostream& os, const char* name, const LevelResult& r, bool comma) {
    auto emitT = [&](const char* k, const TimingStats& t, double* delta, double* nullDb, double* maxAbs, const gmkrd::SchurBlockStats* st, bool c) {
        os << "      \"" << k << "\": {\n";
        os << "        \"median_us_per_smp\": " << std::fixed << std::setprecision(4) << t.medianUs << ",\n";
        os << "        \"mean_us_per_smp\": " << t.meanUs << ",\n";
        os << "        \"min_us_per_smp\": " << t.minUs << ",\n";
        os << "        \"max_us_per_smp\": " << t.maxUs;
        if (delta) os << ",\n        \"delta_pct\": " << std::setprecision(2) << *delta;
        if (nullDb) os << ",\n        \"null_rms_db\": " << std::setprecision(2) << *nullDb;
        if (maxAbs) os << ",\n        \"max_abs_err\": " << std::scientific << std::setprecision(3) << *maxAbs << std::fixed;
        if (st) {
            const double avgNa = st->activePortSamples > 0
                ? double(st->activePortSum) / double(st->activePortSamples)
                : 0.0;
            os << ",\n        \"blocks\": " << st->blocks
               << ",\n        \"linear_blocks\": " << st->linearBlocks
               << ",\n        \"active_blocks\": " << st->activeBlocks
               << ",\n        \"full_blocks\": " << st->fullBlocks
               << ",\n        \"fallbacks\": " << st->fallbacks
               << ",\n        \"inactive_crossings\": " << st->inactiveCrossings
               << ",\n        \"resid_failures\": " << st->residFailures
               << ",\n        \"avg_active_ports\": " << std::setprecision(2) << avgNa
               << ",\n        \"max_active_ports\": " << st->maxActivePorts
               << ",\n        \"newton_iters\": " << st->newtonIters
               << ",\n        \"eval_calls\": " << st->evalCalls
               << ",\n        \"fails\": " << st->fails;
        }
        os << "\n      }" << (c ? "," : "") << "\n";
    };
    os << "    \"" << name << "\": {\n";
    emitT("baseline", r.base, nullptr, nullptr, nullptr, nullptr, true);
    emitT("b32", r.b32, const_cast<double*>(&r.delta32Pct), const_cast<double*>(&r.null32Db), const_cast<double*>(&r.maxAbs32), &r.st32, true);
    emitT("b64", r.b64, const_cast<double*>(&r.delta64Pct), const_cast<double*>(&r.null64Db), const_cast<double*>(&r.maxAbs64), &r.st64, false);
    os << "    }" << (comma ? "," : "") << "\n";
}

} // namespace

int main() {
    constexpr double kFs = 96000.0; // 48 kHz * 2x OS
#ifdef S13A_QUICK_BENCH
    constexpr int kTrials = 1;
    constexpr int kSamples = 1024;
#else
    constexpr int kTrials = 7;
    constexpr int kSamples = 4096;
#endif

    const LevelSpec levels[3] = {
        {"quiet_0p05", 0.05, 1000.0},
        {"moderate_0p5", 0.50, 1000.0},
        {"overdrive_2p0", 2.00, 1000.0},
    };

    const gmkdk::Config& cfg18 = discrete_preamp::cfg_MAIN;
    const gmkdk::Config cfg36 = makeNv36DiodeLadder();

    gmkdk::Model m18;
    m18.prepare(cfg18, kFs, nullptr);
    gmkdk::Model m36;
    m36.prepare(cfg36, kFs, nullptr);

    gmkrd::SchurBlockSolver<32> s18chk;
    const bool nv18DcOk = m18.dcok && s18chk.prepare(cfg18, kFs, nullptr);
    gmkrd::SchurBlockSolver<32> s36chk;
    const bool nv36DcOk = m36.dcok && s36chk.prepare(cfg36, kFs, nullptr);

    int nanInfCount = 0;
    long rtAllocs = 0;

    LevelResult r18[3], r36[3];
    for (int i = 0; i < 3; ++i) {
        r18[i] = benchLevel(cfg18, kFs, levels[i], kSamples, kTrials, nanInfCount, rtAllocs);
        r36[i] = benchLevel(cfg36, kFs, levels[i], kSamples, kTrials, nanInfCount, rtAllocs);
    }

    // Strict verification checks
    const bool nv36ActiveSetUsed = (r36[0].st32.activeBlocks > 0 || r36[1].st32.activeBlocks > 0) &&
                                   (r36[0].st64.activeBlocks > 0 || r36[1].st64.activeBlocks > 0);
    const bool partitionOk = (r36[0].st32.maxActivePorts < 36) && (r36[1].st32.maxActivePorts <= 36) &&
                             (r18[0].st32.maxActivePorts <= 18);
    const bool overdriveFallbackTriggered =
        (r18[2].st32.fallbacks > 0) || (r18[2].st64.fallbacks > 0) ||
        (r36[2].st32.fallbacks > 0) || (r36[2].st64.fallbacks > 0);

    // Accuracy gate inside binary so mutants fail with explicit non-zero exit code
    bool accuracyOk = true;
    double worstNullDb = -300.0;
    for (int i = 0; i < 3; ++i) {
        const double vals[4] = {r18[i].null32Db, r18[i].null64Db, r36[i].null32Db, r36[i].null64Db};
        for (double v : vals) {
            worstNullDb = std::max(worstNullDb, v);
            if (!std::isfinite(v) || v > -90.0) accuracyOk = false;
        }
    }

    // Dedicated inactive-port residual/crossing guard test (kills MUTATE_SKIP_INACTIVE_CHECK)
    const gmkdk::Config cfgCross = makeInactiveCrossConfig();
    gmkdk::Model mCross;
    mCross.prepare(cfgCross, kFs, nullptr);
    gmkrd::SchurBlockSolver<32> sCross;
    sCross.prepare(cfgCross, kFs, nullptr);
    std::vector<double> uCross(256, 0.0), yCrossBase(256, 0.0), yCrossSchur(256, 0.0);
    // Input 0.015 V gives linear predictor v0 ~ 0.013 V (> 0.35*Vt=9mV, active) and v1 ~ 0.0065 V (< 9mV, inactive!)
    // With IS=1e-5, port 1 nonlinear residual strongly exceeds 1e-8.
    for (int n = 0; n < 256; ++n) uCross[size_t(n)] = 0.015 * std::sin(2.0 * kPi * 1000.0 * double(n) / kFs);
    mCross.resetStatesToDC();
    for (int n = 0; n < 256; ++n) yCrossBase[size_t(n)] = mCross.process(uCross[size_t(n)]);
    sCross.resetStatesToDC();
    sCross.resetStats();
    sCross.processBuffer(uCross.data(), yCrossSchur.data(), 256);
    const double crossNullDb = computeNullRmsDb(yCrossBase, yCrossSchur, nanInfCount);
    const bool inactiveGuardOk =
        (sCross.stats.residFailures > 0 || sCross.stats.inactiveCrossings > 0) &&
        (crossNullDb <= -100.0);

    // Strongly nonlinear active-set Schur check (na=2 < nv=4, 0 fallbacks, large M_schur*dx; kills MUTATE_SCHUR_SIGN)
    const gmkdk::Config cfgStrong = makeStrongActiveConfig();
    gmkdk::Model mStrong;
    mStrong.prepare(cfgStrong, kFs, nullptr);
    gmkrd::SchurBlockSolver<32> sStrong;
    sStrong.prepare(cfgStrong, kFs, nullptr);
    std::vector<double> uStrong(256, 0.0), yStrongBase(256, 0.0), yStrongSchur(256, 0.0);
    for (int n = 0; n < 256; ++n) uStrong[size_t(n)] = 0.20 * std::sin(2.0 * kPi * 1000.0 * double(n) / kFs);
    mStrong.resetStatesToDC();
    for (int n = 0; n < 256; ++n) yStrongBase[size_t(n)] = mStrong.process(uStrong[size_t(n)]);
    sStrong.resetStatesToDC();
    sStrong.resetStats();
    sStrong.processBuffer(uStrong.data(), yStrongSchur.data(), 256);
    const double strongNullDb = computeNullRmsDb(yStrongBase, yStrongSchur, nanInfCount);
    const bool schurStrongOk = (sStrong.stats.activeBlocks > 0) &&
                               (sStrong.stats.fallbacks == 0) &&
                               (strongNullDb <= -100.0);

    // Pure-linear fast-path check (na == 0 across entire block)
    std::vector<double> uLin(256, 0.0), yLinBase(256, 0.0), yLinSchur(256, 0.0);
    for (int n = 0; n < 256; ++n) uLin[size_t(n)] = 1e-5 * std::sin(2.0 * kPi * 1000.0 * double(n) / kFs);
    m36.resetStatesToDC();
    for (int n = 0; n < 256; ++n) yLinBase[size_t(n)] = m36.process(uLin[size_t(n)]);
    s36chk.resetStatesToDC();
    s36chk.resetStats();
    s36chk.processBuffer(uLin.data(), yLinSchur.data(), 256);
    const double linNullDb = computeNullRmsDb(yLinBase, yLinSchur, nanInfCount);
    const bool linFastPathOk = (s36chk.stats.linearBlocks > 0) && (linNullDb <= -100.0);

    // Dedicated quiet accuracy check
    bool quietExactOk = (r36[0].null32Db <= -100.0) && (r36[0].null64Db <= -100.0) &&
                        (r18[0].null32Db <= -100.0) && (r18[0].null64Db <= -100.0);

    std::cout << "JSON_BEGIN\n{\n";
    std::cout << "  \"checks\": {\n";
    std::cout << "    \"nv18_dc_ok\": " << (nv18DcOk ? "true" : "false") << ",\n";
    std::cout << "    \"nv36_dc_ok\": " << (nv36DcOk ? "true" : "false") << ",\n";
    std::cout << "    \"nv18_nv\": " << cfg18.nv << ",\n";
    std::cout << "    \"nv36_nv\": " << cfg36.nv << ",\n";
    std::cout << "    \"nv36_active_set_used\": " << (nv36ActiveSetUsed ? "true" : "false") << ",\n";
    std::cout << "    \"active_set_partition_ok\": " << (partitionOk ? "true" : "false") << ",\n";
    std::cout << "    \"overdrive_fallback_triggered\": " << (overdriveFallbackTriggered ? "true" : "false") << ",\n";
    std::cout << "    \"inactive_guard_ok\": " << (inactiveGuardOk ? "true" : "false") << ",\n";
    std::cout << "    \"inactive_guard_null_db\": " << std::fixed << std::setprecision(2) << crossNullDb << ",\n";
    std::cout << "    \"inactive_guard_resid_fails\": " << sCross.stats.residFailures << ",\n";
    std::cout << "    \"inactive_guard_crossings\": " << sCross.stats.inactiveCrossings << ",\n";
    std::cout << "    \"schur_strong_ok\": " << (schurStrongOk ? "true" : "false") << ",\n";
    std::cout << "    \"schur_strong_active_blocks\": " << sStrong.stats.activeBlocks << ",\n";
    std::cout << "    \"schur_strong_fallbacks\": " << sStrong.stats.fallbacks << ",\n";
    std::cout << "    \"schur_strong_null_db\": " << std::fixed << std::setprecision(2) << strongNullDb << ",\n";
    std::cout << "    \"linear_fast_path_ok\": " << (linFastPathOk ? "true" : "false") << ",\n";
    std::cout << "    \"linear_fast_path_blocks\": " << s36chk.stats.linearBlocks << ",\n";
    std::cout << "    \"linear_fast_path_null_db\": " << std::fixed << std::setprecision(2) << linNullDb << ",\n";
    std::cout << "    \"rt_allocs\": " << rtAllocs << ",\n";
    std::cout << "    \"nan_inf_count\": " << nanInfCount << ",\n";
    std::cout << "    \"accuracy_ok\": " << (accuracyOk ? "true" : "false") << ",\n";
    std::cout << "    \"quiet_exact_ok\": " << (quietExactOk ? "true" : "false") << ",\n";
    std::cout << "    \"worst_null_db\": " << std::fixed << std::setprecision(2) << worstNullDb << "\n";
    std::cout << "  },\n";
    std::cout << "  \"bench\": {\n";
    std::cout << "    \"fs\": " << std::setprecision(1) << kFs << ",\n";
    std::cout << "    \"samples\": " << kSamples << ",\n";
    std::cout << "    \"trials\": " << kTrials << ",\n";
    std::cout << "    \"nv18_discrete_preamp\": {\n";
    for (int i = 0; i < 3; ++i) printLevelJson(std::cout, levels[i].name, r18[i], i < 2);
    std::cout << "    },\n";
    std::cout << "    \"nv36_diode_ladder\": {\n";
    for (int i = 0; i < 3; ++i) printLevelJson(std::cout, levels[i].name, r36[i], i < 2);
    std::cout << "    }\n";
    std::cout << "  }\n";
    std::cout << "}\nJSON_END\n";

    bool allPass = nv18DcOk && nv36DcOk && nv36ActiveSetUsed && partitionOk &&
                   overdriveFallbackTriggered && inactiveGuardOk && schurStrongOk && linFastPathOk &&
                   (rtAllocs == 0) && (nanInfCount == 0) && accuracyOk && quietExactOk;
    if (!allPass) {
        std::cout << "FAIL s13a_schur checks failed:"
                  << " dc18=" << nv18DcOk
                  << " dc36=" << nv36DcOk
                  << " act36=" << nv36ActiveSetUsed
                  << " part=" << partitionOk
                  << " fb=" << overdriveFallbackTriggered
                  << " iguard=" << inactiveGuardOk
                  << " ig_null=" << crossNullDb
                  << " strong=" << schurStrongOk
                  << " st_fb=" << sStrong.stats.fallbacks
                  << " st_null=" << strongNullDb
                  << " lfp=" << linFastPathOk
                  << " alloc=" << rtAllocs
                  << " nan=" << nanInfCount
                  << " acc=" << accuracyOk
                  << " qexact=" << quietExactOk
                  << " worst_null_db=" << worstNullDb
                  << "\n";
        return 1;
    }
    return 0;
}
