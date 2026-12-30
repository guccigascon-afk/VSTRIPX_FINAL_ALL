// Portable DK Runtime Adversarial Stress-Test & Stale-State Harness (S1-S6)
// Promoted from gearmodkit/rd/vstripx_stress/stress_harness.cpp.
// Compiles cleanly under C++17 on Linux GCC, macOS Clang, and Windows MSVC
// with strict warnings (-Wall -Wextra -Werror / /W4 /WX).

#ifndef MODEL_HEADER
#error "MODEL_HEADER must be defined"
#endif
#ifndef MODEL_NS
#error "MODEL_NS must be defined"
#endif
#ifndef MODEL_NAME
#error "MODEL_NAME must be defined"
#endif

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <new>
#include <string>
#include <thread>
#include <vector>

#include "gmk_dk_runtime.h"
#include MODEL_HEADER

#if defined(_MSC_VER)
#define GMK_STRESS_NOINLINE __declspec(noinline)
#elif defined(__GNUC__) || defined(__clang__)
#define GMK_STRESS_NOINLINE __attribute__((noinline))
#else
#define GMK_STRESS_NOINLINE
#endif

#if defined(__SANITIZE_ADDRESS__) || defined(__SANITIZE_THREAD__)
#define GMK_STRESS_HAS_SAN 1
#elif defined(__has_feature)
#if __has_feature(address_sanitizer) || __has_feature(thread_sanitizer)
#define GMK_STRESS_HAS_SAN 1
#else
#define GMK_STRESS_HAS_SAN 0
#endif
#else
#define GMK_STRESS_HAS_SAN 0
#endif

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr double kS1NullLimitDb = -130.0;
constexpr double kS3NullLimitDb = -140.0;
constexpr double kS2SpikeWarnDb = 12.0;

// ---- Real-time allocation tracker (disabled under ASan/TSan) ----
std::atomic<bool> g_rt_active{false};
std::atomic<std::int64_t> g_rt_allocs{0};
std::atomic<std::int64_t> g_rt_frees{0};

#if !GMK_STRESS_HAS_SAN
GMK_STRESS_NOINLINE void* tracked_malloc(std::size_t n) {
    if (g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    return std::malloc(n == 0 ? 1 : n);
}

GMK_STRESS_NOINLINE void tracked_free(void* p) noexcept {
    if (!p) {
        return;
    }
    if (g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_frees.fetch_add(1, std::memory_order_relaxed);
    }
    std::free(p);
}
#endif

} // namespace

#if !GMK_STRESS_HAS_SAN
#define GMK_CUSTOM_NEW_GUARD 1

void* operator new(std::size_t n) {
    void* p = tracked_malloc(n);
    if (!p) {
        throw std::bad_alloc();
    }
    return p;
}

void* operator new[](std::size_t n) {
    void* p = tracked_malloc(n);
    if (!p) {
        throw std::bad_alloc();
    }
    return p;
}

void* operator new(std::size_t n, const std::nothrow_t&) noexcept {
    return tracked_malloc(n);
}

void* operator new[](std::size_t n, const std::nothrow_t&) noexcept {
    return tracked_malloc(n);
}

void operator delete(void* p) noexcept {
    tracked_free(p);
}

void operator delete[](void* p) noexcept {
    tracked_free(p);
}

void operator delete(void* p, std::size_t) noexcept {
    tracked_free(p);
}

void operator delete[](void* p, std::size_t) noexcept {
    tracked_free(p);
}

void operator delete(void* p, const std::nothrow_t&) noexcept {
    tracked_free(p);
}

void operator delete[](void* p, const std::nothrow_t&) noexcept {
    tracked_free(p);
}
#else
#define GMK_CUSTOM_NEW_GUARD 0
#endif

namespace {

inline std::uint64_t xorshift64(std::uint64_t& state) noexcept {
    std::uint64_t x = state;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    state = x;
    return x;
}

inline double rand01(std::uint64_t& state) noexcept {
    return static_cast<double>(xorshift64(state) >> 11) * (1.0 / 9007199254740992.0);
}

inline double rmsOf(const std::vector<double>& v) noexcept {
    double acc = 0.0;
    for (double x : v) {
        acc += x * x;
    }
    const std::size_t denom = (std::max)(static_cast<std::size_t>(1), v.size());
    return std::sqrt(acc / static_cast<double>(denom));
}

inline double nullDb(const std::vector<double>& a, const std::vector<double>& b) noexcept {
    const std::size_t n = (std::min)(a.size(), b.size());
    double diff2 = 0.0;
    double ref2 = 0.0;
    for (std::size_t i = 0; i < n; ++i) {
        if (!std::isfinite(a[i]) || !std::isfinite(b[i])) {
            return std::numeric_limits<double>::infinity();
        }
        const double d = a[i] - b[i];
        diff2 += d * d;
        ref2 += b[i] * b[i];
    }
    const std::size_t denom = (std::max)(static_cast<std::size_t>(1), n);
    const double rd = std::sqrt(diff2 / static_cast<double>(denom));
    const double rr = std::sqrt(ref2 / static_cast<double>(denom));
    if (rd == 0.0) {
        return -300.0;
    }
    return 20.0 * std::log10(rd / (rr + 1e-30));
}

inline std::uint64_t fnv1aVec(const std::vector<double>& v) noexcept {
    std::uint64_t h = 14695981039346656037ULL;
    for (double x : v) {
        std::uint64_t bits = 0;
        std::memcpy(&bits, &x, sizeof(bits));
        h ^= bits;
        h *= 1099511628211ULL;
    }
    return h;
}

inline const double* pot0Ptr(const gmkdk::Config& cfg) noexcept {
    return cfg.npotgroups > 0 ? cfg.pot0.data() : nullptr;
}

inline double nowSteadySec() noexcept {
    const auto now = std::chrono::steady_clock::now().time_since_epoch();
    return std::chrono::duration<double>(now).count();
}

inline double jsonSafe(double v) noexcept {
    if (std::isnan(v)) {
        return 999999.0;
    }
    if (std::isinf(v)) {
        return v > 0.0 ? 999999.0 : -999999.0;
    }
    return v;
}

std::vector<double> makeProbeBurst(int n, double sr) {
    std::vector<double> x(static_cast<std::size_t>(n), 0.0);
    for (int i = 0; i < n; ++i) {
        x[static_cast<std::size_t>(i)] = 0.25 * std::sin(2.0 * kPi * 1000.0 * i / sr);
    }
    if (n > 10) {
        x[10] += 0.25;
    }
    return x;
}

std::vector<double> runBuf(gmkdk::Model& m, const std::vector<double>& in, int& nonFinite) {
    std::vector<double> out(in.size(), 0.0);
    for (std::size_t i = 0; i < in.size(); ++i) {
        const double y = m.process(in[i]);
        if (!std::isfinite(y)) {
            ++nonFinite;
        }
        out[i] = y;
    }
    return out;
}

struct S1Result {
    double s1a_db = 0.0;
    double s1b_db = 0.0;
    double s1c_db = -300.0;
    bool has_s1c = false;
    int non_finite = 0;
    bool pass = false;
};

S1Result runS1(double sr) {
    S1Result r;
    const gmkdk::Config& cfg = *MODEL_NS::configs[0];
    gmkdk::Model m;
    m.prepare(cfg, sr, pot0Ptr(cfg));

    const auto probe = makeProbeBurst(2048, sr);
    const std::size_t nSat = 4096;
    std::vector<double> sat(nSat, 0.0);
    for (std::size_t i = 0; i < nSat; ++i) {
        sat[i] = 4.0 * std::sin(2.0 * kPi * 200.0 * static_cast<double>(i) / sr) + 1.0;
    }
    const std::vector<double> silence2s(static_cast<std::size_t>(2.0 * sr), 0.0);

    // Clean baseline probe
    const auto ref1 = runBuf(m, probe, r.non_finite);

    // S1a: overload -> resetStatesToDC -> replay probe
    (void)runBuf(m, sat, r.non_finite);
    m.resetStatesToDC();
    const auto ref2 = runBuf(m, probe, r.non_finite);
    r.s1a_db = nullDb(ref2, ref1);

    // S1b: overload -> 2s silence -> resetStatesToDC -> replay probe
    (void)runBuf(m, sat, r.non_finite);
    (void)runBuf(m, silence2s, r.non_finite);
    m.resetStatesToDC();
    const auto ref3 = runBuf(m, probe, r.non_finite);
    r.s1b_db = nullDb(ref3, ref1);

    // S1c: pot excursion to 1.0 -> overload -> pot return to pot0 -> resetStatesToDC -> replay probe
    if (cfg.npotgroups > 0) {
        r.has_s1c = true;
        std::vector<double> pHi(static_cast<std::size_t>(cfg.npotgroups), 1.0);
        m.setPotsRt(pHi.data());
        (void)runBuf(m, sat, r.non_finite);
        m.setPotsRt(cfg.pot0.data());
        m.resetStatesToDC();
        const auto ref4 = runBuf(m, probe, r.non_finite);
        r.s1c_db = nullDb(ref4, ref1);
    }

    r.pass = (r.non_finite == 0) &&
             (r.s1a_db <= kS1NullLimitDb) &&
             (r.s1b_db <= kS1NullLimitDb) &&
             (!r.has_s1c || r.s1c_db <= kS1NullLimitDb);
    return r;
}

struct S2Result {
    int non_finite = 0;
    long fails = 0;
    double steady_peak = 0.0;
    double max_peak = 0.0;
    double spike_db = 0.0;
    bool spike_flag = false;
    bool cfg_switch_ok = true;
    bool pass = false;
};

S2Result runS2(double sr) {
    S2Result r;
    const gmkdk::Config& cfg = *MODEL_NS::configs[0];
    gmkdk::Model m;
    m.prepare(cfg, sr, pot0Ptr(cfg));

    // Steady-state nominal peak at 0 dBFS (1.0 Vpk) 1 kHz sine
    const int nSteady = 2048;
    for (int i = 0; i < nSteady; ++i) {
        const double u = 1.0 * std::sin(2.0 * kPi * 1000.0 * i / sr);
        const double y = m.process(u);
        if (!std::isfinite(y)) {
            ++r.non_finite;
        }
        if (i >= nSteady / 2) {
            r.steady_peak = (std::max)(r.steady_peak, std::fabs(y));
        }
    }

    const long failsBefore = m.fails;
    std::uint64_t rng = 0xDEADBEEFCAFEBABEULL;
    const int nAuto = 8192;
    const std::size_t potLen = static_cast<std::size_t>((std::max)(1, cfg.npotgroups));
    std::vector<double> pots(potLen, 0.0);
    int nextStep = 1;
    for (int i = 0; i < nAuto; ++i) {
        if (cfg.npotgroups > 0 && i >= nextStep) {
            for (int g = 0; g < cfg.npotgroups; ++g) {
                pots[static_cast<std::size_t>(g)] = rand01(rng);
            }
            m.setPotsRt(pots.data());
            nextStep = i + 1 + static_cast<int>(xorshift64(rng) % 16ULL);
        }
        const double u = 1.0 * std::sin(2.0 * kPi * 1000.0 * i / sr);
        const double y = m.process(u);
        if (!std::isfinite(y)) {
            ++r.non_finite;
        }
        r.max_peak = (std::max)(r.max_peak, std::fabs(y));
    }
    r.fails = m.fails - failsBefore;

    if (r.steady_peak > 1e-12) {
        r.spike_db = 20.0 * std::log10((r.max_peak + 1e-30) / r.steady_peak);
    } else {
        r.spike_db = 0.0;
    }
    r.spike_flag = (r.spike_db > kS2SpikeWarnDb);

    // Config switch stress if nConfigs > 1
    if (MODEL_NS::nConfigs > 1) {
        for (int ci = 0; ci < MODEL_NS::nConfigs; ++ci) {
            const gmkdk::Config& c = *MODEL_NS::configs[ci];
            m.prepare(c, sr, pot0Ptr(c));
            if (!m.dcok) {
                r.cfg_switch_ok = false;
            }
            if (c.npotgroups > 0) {
                std::vector<double> cp(static_cast<std::size_t>(c.npotgroups), 0.5);
                m.setPotsRt(cp.data());
            }
            const long fb = m.fails;
            for (int i = 0; i < 512; ++i) {
                const double u = 1.0 * std::sin(2.0 * kPi * 1000.0 * i / sr);
                const double y = m.process(u);
                if (!std::isfinite(y)) {
                    ++r.non_finite;
                }
            }
            r.fails += (m.fails - fb);
        }
    }

    r.pass = (r.non_finite == 0) && (r.fails == 0) && r.cfg_switch_ok;
    return r;
}

struct S3Result {
    bool all_dcok = true;
    int non_finite = 0;
    double rate_cycle_null_db = 0.0;
    double block_worst_null_db = -300.0;
    bool pass = false;
};

S3Result runS3(double sr) {
    S3Result r;
    const gmkdk::Config& cfg = *MODEL_NS::configs[0];
    const auto probe48 = makeProbeBurst(2048, sr);

    gmkdk::Model fresh;
    fresh.prepare(cfg, sr, pot0Ptr(cfg));
    r.all_dcok = r.all_dcok && fresh.dcok;
    const auto refFresh = runBuf(fresh, probe48, r.non_finite);

    const double rates[] = {44100.0, 192000.0, sr, 96000.0, sr};
    gmkdk::Model m;
    std::vector<double> refCycled;
    for (int idx = 0; idx < 5; ++idx) {
        const double rate = rates[idx];
        m.prepare(cfg, rate, pot0Ptr(cfg));
        r.all_dcok = r.all_dcok && m.dcok;
        const auto p = makeProbeBurst(2048, rate);
        const auto y = runBuf(m, p, r.non_finite);
        if (idx == 4) {
            refCycled = y;
        }
    }
    r.rate_cycle_null_db = nullDb(refCycled, refFresh);

    // Block-size invariance at nominal sr (4096 samples)
    const auto sig = makeProbeBurst(4096, sr);
    gmkdk::Model mCont;
    mCont.prepare(cfg, sr, pot0Ptr(cfg));
    const auto yCont = runBuf(mCont, sig, r.non_finite);

    const int blockSizes[] = {1, 7, 32, 64, 513, 2048};
    for (int bs : blockSizes) {
        gmkdk::Model mBlk;
        mBlk.prepare(cfg, sr, pot0Ptr(cfg));
        std::vector<double> yBlk(sig.size(), 0.0);
        for (std::size_t off = 0; off < sig.size(); off += static_cast<std::size_t>(bs)) {
            const std::size_t end = (std::min)(sig.size(), off + static_cast<std::size_t>(bs));
            for (std::size_t i = off; i < end; ++i) {
                const double y = mBlk.process(sig[i]);
                if (!std::isfinite(y)) ++r.non_finite;
                yBlk[i] = y;
            }
        }
        const double db = nullDb(yBlk, yCont);
        if (db > r.block_worst_null_db) {
            r.block_worst_null_db = db;
        }
    }

    r.pass = r.all_dcok &&
             (r.non_finite == 0) &&
             (r.rate_cycle_null_db <= kS3NullLimitDb) &&
             (r.block_worst_null_db <= kS3NullLimitDb);
    return r;
}

struct S4Result {
    int non_finite = 0;
    double recovery_null_db = 0.0;
    double recovery_rms = 0.0;
    bool pass = false;
};

S4Result runS4(double sr) {
    S4Result r;
    const gmkdk::Config& cfg = *MODEL_NS::configs[0];
    const auto probe = makeProbeBurst(2048, sr);

    // Clean steady-state reference after 1s silence + probe
    const std::vector<double> sil1s(static_cast<std::size_t>(sr), 0.0);
    gmkdk::Model mRef;
    mRef.prepare(cfg, sr, pot0Ptr(cfg));
    (void)runBuf(mRef, sil1s, r.non_finite);
    const auto yRef = runBuf(mRef, probe, r.non_finite);

    gmkdk::Model m;
    m.prepare(cfg, sr, pot0Ptr(cfg));
    // Nyquist square +/-2.0 FS
    for (int i = 0; i < 2048; ++i) {
        const double u = (i & 1) ? -2.0 : 2.0;
        if (!std::isfinite(m.process(u))) {
            ++r.non_finite;
        }
    }
    // DC step +5.0 FS
    for (int i = 0; i < 2048; ++i) {
        if (!std::isfinite(m.process(5.0))) {
            ++r.non_finite;
        }
    }
    // DC step -5.0 FS
    for (int i = 0; i < 2048; ++i) {
        if (!std::isfinite(m.process(-5.0))) {
            ++r.non_finite;
        }
    }
    // Dirac impulse +5.0 FS
    if (!std::isfinite(m.process(5.0))) {
        ++r.non_finite;
    }
    // 1s recovery silence + clean probe
    (void)runBuf(m, sil1s, r.non_finite);
    const auto yRec = runBuf(m, probe, r.non_finite);

    r.recovery_rms = rmsOf(yRec);
    r.recovery_null_db = nullDb(yRec, yRef);
    r.pass = (r.non_finite == 0);
    return r;
}

struct S5Result {
    bool alloc_guard_active = (GMK_CUSTOM_NEW_GUARD != 0);
    std::int64_t allocs = 0;
    std::int64_t frees = 0;
    int non_finite = 0;
    bool pass = false;
};

S5Result runS5(double sr) {
    S5Result r;
    const gmkdk::Config& cfg = *MODEL_NS::configs[0];
    gmkdk::Model mL, mR;
    mL.prepare(cfg, sr, pot0Ptr(cfg));
    mR.prepare(cfg, sr, pot0Ptr(cfg));

    const std::size_t potLen = static_cast<std::size_t>((std::max)(1, cfg.npotgroups));
    std::vector<double> pHi(potLen, 0.75);
    g_rt_allocs.store(0, std::memory_order_relaxed);
    g_rt_frees.store(0, std::memory_order_relaxed);
    g_rt_active.store(true, std::memory_order_seq_cst);

    for (int i = 0; i < 512; ++i) {
        const double u = 0.5 * std::sin(2.0 * kPi * 1000.0 * i / sr);
        const double y = mL.process(u);
        if (!std::isfinite(y)) {
            ++r.non_finite;
        }
    }
    for (int i = 0; i < 512; ++i) {
        const double u = 0.5 * std::sin(2.0 * kPi * 1000.0 * i / sr);
        double yL = 0.0;
        double yR = 0.0;
        mL.processStereo(mR, u, -u, yL, yR);
        if (!std::isfinite(yL) || !std::isfinite(yR)) {
            ++r.non_finite;
        }
    }
    if (cfg.npotgroups > 0) {
        mL.setPotsRt(pHi.data());
        mR.setPotsRt(pHi.data());
        mL.setPotsRt(cfg.pot0.data());
        mR.setPotsRt(cfg.pot0.data());
    }
    mL.resetStatesToDC();
    mR.resetStatesToDC();

    g_rt_active.store(false, std::memory_order_seq_cst);
    r.allocs = g_rt_allocs.load(std::memory_order_relaxed);
    r.frees = g_rt_frees.load(std::memory_order_relaxed);

    r.pass = (r.non_finite == 0) && (!r.alloc_guard_active || (r.allocs == 0 && r.frees == 0));
    return r;
}

struct CpuCase {
    const char* label;
    double freq;
    double amp;
    double us_per_sample;
    double pct_core;
    double avg_iters;
};

struct S6Result {
    CpuCase c_1k_01;
    CpuCase c_15k_05;
    CpuCase c_15k_20;
    double flatness_ratio = 0.0;
};

S6Result runS6(double sr, int benchSamples) {
    S6Result r{};
    r.c_1k_01 = {"1kHz_0.1FS", 1000.0, 0.1, 0.0, 0.0, 0.0};
    r.c_15k_05 = {"15kHz_0.5FS", 15000.0, 0.5, 0.0, 0.0, 0.0};
    r.c_15k_20 = {"15kHz_2.0FS", 15000.0, 2.0, 0.0, 0.0, 0.0};
    CpuCase* cases[3] = {&r.c_1k_01, &r.c_15k_05, &r.c_15k_20};

    const gmkdk::Config& cfg = *MODEL_NS::configs[0];
    const int nSamp = benchSamples > 0 ? benchSamples : static_cast<int>(sr * 0.25);
    double bestSec[3] = {1e30, 1e30, 1e30};
    double itersLast[3] = {0.0, 0.0, 0.0};
    volatile double sink = 0.0;

    // Interleaved best-of-3 to eliminate thermal/frequency drift bias
    for (int round = 0; round < 3; ++round) {
        for (int ci = 0; ci < 3; ++ci) {
            gmkdk::Model m;
            m.prepare(cfg, sr, pot0Ptr(cfg));
            std::vector<double> x(static_cast<std::size_t>(nSamp), 0.0);
            const double w = 2.0 * kPi * cases[ci]->freq / sr;
            for (int i = 0; i < nSamp; ++i) {
                x[static_cast<std::size_t>(i)] = cases[ci]->amp * std::sin(w * i);
            }
            const long it0 = m.iters;
            const long s0 = m.samples;
            const double t0 = nowSteadySec();
            double acc = 0.0;
            for (int i = 0; i < nSamp; ++i) {
                acc += m.process(x[static_cast<std::size_t>(i)]);
            }
            const double dt = nowSteadySec() - t0;
            sink += acc;
            if (dt < bestSec[ci]) {
                bestSec[ci] = dt;
            }
            const long ds = m.samples - s0;
            itersLast[ci] = ds > 0 ? static_cast<double>(m.iters - it0) / static_cast<double>(ds) : 0.0;
        }
    }
    (void)sink;
    const double budgetUs = 1e6 / sr;
    for (int ci = 0; ci < 3; ++ci) {
        cases[ci]->us_per_sample = (bestSec[ci] * 1e6) / static_cast<double>(nSamp);
        cases[ci]->pct_core = (cases[ci]->us_per_sample / budgetUs) * 100.0;
        cases[ci]->avg_iters = itersLast[ci];
    }
    const double base = (std::max)(1e-9, r.c_1k_01.us_per_sample);
    r.flatness_ratio = (std::max)(r.c_15k_05.us_per_sample, r.c_15k_20.us_per_sample) / base;
    return r;
}

int runThreads4(double sr, bool asJson) {
    std::uint64_t hashes[4] = {0, 0, 0, 0};
    int fails[4] = {0, 0, 0, 0};
    std::thread th[4];
    for (int t = 0; t < 4; ++t) {
        th[t] = std::thread([t, sr, &hashes, &fails]() {
            const gmkdk::Config& cfg = *MODEL_NS::configs[0];
            gmkdk::Model m;
            m.prepare(cfg, sr, pot0Ptr(cfg));
            int nf = 0;
            const auto probe = makeProbeBurst(2048, sr);
            const auto y1 = runBuf(m, probe, nf);
            m.resetStatesToDC();
            const auto y2 = runBuf(m, probe, nf);
            const auto s1 = runS1(sr);
            const auto s2 = runS2(sr);
            const auto s3 = runS3(sr);
            const auto s4 = runS4(sr);
            std::vector<double> combined = y1;
            combined.insert(combined.end(), y2.begin(), y2.end());
            hashes[t] = fnv1aVec(combined);
            if (nf != 0 || !s1.pass || !s2.pass || !s3.pass || !s4.pass) {
                fails[t] = 1;
            }
        });
    }
    for (int t = 0; t < 4; ++t) {
        th[t].join();
    }
    bool match = true;
    int totalFail = 0;
    for (int t = 0; t < 4; ++t) {
        if (hashes[t] != hashes[0]) {
            match = false;
        }
        totalFail += fails[t];
    }
    const bool ok = match && (totalFail == 0);
    if (asJson) {
        std::printf(
            "{\"model\":\"%s\",\"mode\":\"threads4\",\"pass\":%s,\"bit_exact\":%s,"
            "\"thread_fails\":%d,\"hash\":\"%016llx\"}\n",
            MODEL_NAME, ok ? "true" : "false", match ? "true" : "false", totalFail,
            static_cast<unsigned long long>(hashes[0]));
    } else {
        std::printf("[%s] threads4: %s (bit_exact=%s, thread_fails=%d, hash=%016llx)\n",
                    MODEL_NAME, ok ? "PASS" : "FAIL", match ? "true" : "false", totalFail,
                    static_cast<unsigned long long>(hashes[0]));
    }
    return ok ? 0 : 1;
}

} // namespace

int main(int argc, char** argv) {
    std::string mode = "single";
    bool asJson = false;
    bool skipBench = false;
    double sr = 48000.0;
    int benchSamples = 0;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--mode") == 0 && i + 1 < argc) {
            mode = argv[++i];
        } else if (std::strcmp(argv[i], "--tsan") == 0) {
            mode = "threads4";
        } else if (std::strcmp(argv[i], "--json") == 0) {
            asJson = true;
        } else if (std::strcmp(argv[i], "--skip-bench") == 0) {
            skipBench = true;
        } else if (std::strcmp(argv[i], "--sr") == 0 && i + 1 < argc) {
            sr = std::atof(argv[++i]);
        } else if (std::strcmp(argv[i], "--bench-samples") == 0 && i + 1 < argc) {
            benchSamples = std::atoi(argv[++i]);
        }
    }

    if (mode == "threads4") {
        return runThreads4(sr, asJson);
    }

    const auto s1 = runS1(sr);
    const auto s2 = runS2(sr);
    const auto s3 = runS3(sr);
    const auto s4 = runS4(sr);
    const auto s5 = runS5(sr);
    const auto s6 = skipBench ? S6Result{} : runS6(sr, benchSamples);

    const bool allPass = s1.pass && s2.pass && s3.pass && s4.pass && s5.pass;
    const gmkdk::Config& cfg0 = *MODEL_NS::configs[0];

    if (asJson) {
        std::printf(
            "{\"model\":\"%s\",\"mode\":\"single\",\"configs\":%d,\"pots\":%d,\"M\":%d,\"NS\":%d,\"NV\":%d,"
            "\"pass\":%s,"
            "\"s1\":{\"pass\":%s,\"s1a_db\":%.2f,\"s1b_db\":%.2f,\"has_s1c\":%s,\"s1c_db\":%.2f,\"non_finite\":%d},"
            "\"s2\":{\"pass\":%s,\"non_finite\":%d,\"fails\":%ld,\"steady_peak\":%.6g,\"max_peak\":%.6g,\"spike_db\":%.2f,\"spike_flag\":%s,\"cfg_switch_ok\":%s},"
            "\"s3\":{\"pass\":%s,\"all_dcok\":%s,\"non_finite\":%d,\"rate_cycle_null_db\":%.2f,\"block_worst_null_db\":%.2f},"
            "\"s4\":{\"pass\":%s,\"non_finite\":%d,\"recovery_null_db\":%.2f,\"recovery_rms\":%.6g},"
            "\"s5\":{\"pass\":%s,\"alloc_guard\":%s,\"allocs\":%lld,\"frees\":%lld,\"non_finite\":%d},"
            "\"s6\":{\"flatness_ratio\":%.3f,"
            "\"c1k_01\":{\"us\":%.4f,\"pct\":%.2f,\"iters\":%.3f},"
            "\"c15k_05\":{\"us\":%.4f,\"pct\":%.2f,\"iters\":%.3f},"
            "\"c15k_20\":{\"us\":%.4f,\"pct\":%.2f,\"iters\":%.3f}}}\n",
            MODEL_NAME, MODEL_NS::nConfigs, cfg0.npotgroups, cfg0.M, cfg0.ns, cfg0.nv,
            allPass ? "true" : "false",
            s1.pass ? "true" : "false", jsonSafe(s1.s1a_db), jsonSafe(s1.s1b_db),
            s1.has_s1c ? "true" : "false", jsonSafe(s1.s1c_db), s1.non_finite,
            s2.pass ? "true" : "false", s2.non_finite, s2.fails,
            jsonSafe(s2.steady_peak), jsonSafe(s2.max_peak), jsonSafe(s2.spike_db),
            s2.spike_flag ? "true" : "false", s2.cfg_switch_ok ? "true" : "false",
            s3.pass ? "true" : "false", s3.all_dcok ? "true" : "false", s3.non_finite,
            jsonSafe(s3.rate_cycle_null_db), jsonSafe(s3.block_worst_null_db),
            s4.pass ? "true" : "false", s4.non_finite,
            jsonSafe(s4.recovery_null_db), jsonSafe(s4.recovery_rms),
            s5.pass ? "true" : "false", s5.alloc_guard_active ? "true" : "false",
            static_cast<long long>(s5.allocs), static_cast<long long>(s5.frees), s5.non_finite,
            jsonSafe(s6.flatness_ratio),
            jsonSafe(s6.c_1k_01.us_per_sample), jsonSafe(s6.c_1k_01.pct_core), jsonSafe(s6.c_1k_01.avg_iters),
            jsonSafe(s6.c_15k_05.us_per_sample), jsonSafe(s6.c_15k_05.pct_core), jsonSafe(s6.c_15k_05.avg_iters),
            jsonSafe(s6.c_15k_20.us_per_sample), jsonSafe(s6.c_15k_20.pct_core), jsonSafe(s6.c_15k_20.avg_iters));
    } else {
        std::printf("[%s] %s | S1:%s(a=%.1f,b=%.1f,c=%.1f dB) S2:%s(nf=%d,fails=%ld,spike=%.1fdB) "
                    "S3:%s(rate=%.1f,blk=%.1f dB) S4:%s(nf=%d,rec=%.1f dB) "
                    "S5:%s(guard=%d,a=%lld,f=%lld) S6:flat=%.2fx (1k=%.3fus,15k2=%.3fus)\n",
                    MODEL_NAME, allPass ? "PASS" : "FAIL",
                    s1.pass ? "P" : "F", s1.s1a_db, s1.s1b_db, s1.s1c_db,
                    s2.pass ? "P" : "F", s2.non_finite, s2.fails, s2.spike_db,
                    s3.pass ? "P" : "F", s3.rate_cycle_null_db, s3.block_worst_null_db,
                    s4.pass ? "P" : "F", s4.non_finite, s4.recovery_null_db,
                    s5.pass ? "P" : "F", s5.alloc_guard_active ? 1 : 0,
                    static_cast<long long>(s5.allocs), static_cast<long long>(s5.frees),
                    s6.flatness_ratio, s6.c_1k_01.us_per_sample, s6.c_15k_20.us_per_sample);
    }
    return allPass ? 0 : 1;
}
