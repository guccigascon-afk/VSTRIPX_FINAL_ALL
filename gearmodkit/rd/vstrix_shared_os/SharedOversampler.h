// Shared multi-rate resampling ladder + zero-click per-config OS switcher (1x <-> 2x <-> 4x <-> 8x)
// Designed for V-STRIP X (MP573 -> DynamicsX -> TS500 -> OutputDriver), zero external libraries,
// strictly RT-safe (alloc=0, free=0, lock-free on audio thread), exact integer PDC alignment.
#pragma once

#ifndef VSX_TRANSPORT_HEADER
#define VSX_TRANSPORT_HEADER "../../VDL_COMP_DSP_Base_1_0_4/source/Transport.h"
#endif
#include VSX_TRANSPORT_HEADER
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

#if defined(__SSE__) || defined(__x86_64__) || defined(_M_X64)
#include <xmmintrin.h>
#if defined(__SSE2__) || defined(__x86_64__) || defined(_M_X64)
#include <pmmintrin.h>
#endif
#endif

namespace vsx_os {

struct ScopedNoDenormals {
#if defined(__SSE__) || defined(__x86_64__) || defined(_M_X64)
    unsigned int prevMxcsr = 0;
    ScopedNoDenormals() noexcept {
        prevMxcsr = _mm_getcsr();
        _MM_SET_FLUSH_ZERO_MODE(_MM_FLUSH_ZERO_ON);
#if defined(__SSE2__) || defined(__x86_64__) || defined(_M_X64)
        _MM_SET_DENORMALS_ZERO_MODE(_MM_DENORMALS_ZERO_ON);
#endif
    }
    ~ScopedNoDenormals() noexcept {
        _mm_setcsr(prevMxcsr);
    }
#elif defined(__aarch64__)
    uint64_t prevFpcr = 0;
    ScopedNoDenormals() noexcept {
        uint64_t fpcr = 0;
        __asm__ __volatile__("mrs %0, fpcr" : "=r"(fpcr));
        prevFpcr = fpcr;
        fpcr |= (1ull << 24);
        __asm__ __volatile__("msr fpcr, %0" : : "r"(fpcr));
    }
    ~ScopedNoDenormals() noexcept {
        __asm__ __volatile__("msr fpcr, %0" : : "r"(prevFpcr));
    }
#else
    ScopedNoDenormals() noexcept = default;
    ~ScopedNoDenormals() noexcept = default;
#endif
    ScopedNoDenormals(const ScopedNoDenormals&) = delete;
    ScopedNoDenormals& operator=(const ScopedNoDenormals&) = delete;
};

inline double flushSubnormal(double x) noexcept {
    return (std::abs(x) < 1e-30) ? 0.0 : x;
}

inline float flushSubnormal(float x) noexcept {
    return (std::abs(x) < 1e-30f) ? 0.0f : x;
}

inline constexpr int kMaxOs = 8;
inline constexpr int kRingCap = 128;  // power of 2 > kTotalLatency
inline constexpr int kRingMask = kRingCap - 1;

// Exact linear-phase half-band FIR round-trip group delays using VDL Transport.h filters:
//   Stage A (1x <-> 2x, kAM=34, NE=70): 2*34 + 1 = 69.00 host samples
//   Stage B (2x <-> 4x, kBM=6,  NE=14): (2*6 + 1)/2 = 6.50 host samples
//   Stage C (4x <-> 8x, kCM=6,  NE=14): (2*6 + 1)/4 = 3.25 host samples
//   Inner module intrinsic delay = 2 samples @ active inner rate R (matches TS500 RawBlock ADAA2+Fir3):
//     R=8: 69.00 + 6.50 + 3.25 + 2/8 (0.25) = 79.000 host samples  -> hostPad = 0
//     R=4: 69.00 + 6.50 + 2/4 (0.50)        = 76.000 host samples  -> hostPad = 3
//     R=2: 69.00 + 2/2 (1.00)               = 70.000 host samples  -> hostPad = 9
//     R=1:  0.00 + 2/1 (2.00)               =  2.000 host samples  -> hostPad = 77
// Every mode R in {1,2,4,8} hits EXACTLY 79.000000 host samples with ZERO fractional-delay error.
inline constexpr int kTotalLatency = 2 * vdl::kAM + 1 + vdl::kBM + 1 + 3;  // 69 + 7 + 3 = 79
static_assert(kTotalLatency == 79, "Expected exact 79-sample constant PDC across 1x/2x/4x/8x");
static_assert(kTotalLatency < kRingCap, "Ring buffer must hold kTotalLatency");

// Full impulse support of UpA+UpB+UpC+DownC+DownB+DownA is 140 + 14 + 7 = 161 host samples.
// Warmup of 256 host samples (5.33 ms @ 48 kHz) guarantees every FIR tap and compensation
// delay buffer in the incoming lane is 100% populated before crossfade begins.
inline constexpr int kWarmupSamples = 256;
inline constexpr double kFadeMs = 15.0;

inline constexpr int sanitizeOs(int os) noexcept {
    if (os >= 8) return 8;
    if (os >= 4) return 4;
    if (os >= 2) return 2;
    return 1;
}

inline constexpr int hostPadForOs(int os) noexcept {
    switch (sanitizeOs(os)) {
        case 1:  return kTotalLatency - 2;   // 77
        case 2:  return kTotalLatency - 70;  // 9
        case 4:  return kTotalLatency - 76;  // 3
        default: return 0;                   // 8x = 79 exact
    }
}

struct HostDelay {
    std::array<float, kRingCap> buf{};
    int pos = 0;

    void reset() noexcept {
        buf.fill(0.0f);
        pos = 0;
    }

    float process(float x, int delaySamples) noexcept {
        buf[static_cast<size_t>(pos)] = x;
        const float y = (delaySamples <= 0)
            ? x
            : buf[static_cast<size_t>((pos - delaySamples) & kRingMask)];
        pos = (pos + 1) & kRingMask;
        return y;
    }
};

struct ChannelResampler {
    vdl::Up2<2 * vdl::kAM + 2, vdl::kAM> upA{vdl::kAE};
    vdl::Up2<2 * vdl::kBM + 2, vdl::kBM> upB{vdl::kBE};
    vdl::Up2<2 * vdl::kBM + 2, vdl::kBM> upC{vdl::kBE};
    vdl::Down2<2 * vdl::kBM + 2, vdl::kBM> downC{vdl::kBE};
    vdl::Down2<2 * vdl::kBM + 2, vdl::kBM> downB{vdl::kBE};
    vdl::Down2<2 * vdl::kAM + 2, vdl::kAM> downA{vdl::kAE};
    HostDelay hostPad;

    void reset() noexcept {
        upA.reset(); upB.reset(); upC.reset();
        downC.reset(); downB.reset(); downA.reset();
        hostPad.reset();
    }
};

// One complete shared-resampling stereo lane owning its own filter ladder + chain DSP state.
// Concept requirements on Chain:
//   void precomputeRates(double hostRate) noexcept;          // off-thread (alloc=0, lock=0)
//   void selectRateRt(int osFactor) noexcept;                // audio-thread: 0 exp(), 0 div
//   void prepareRt(double hostRate, int osFactor) noexcept;  // alloc=0, lock=0
//   void resetRt() noexcept;                                 // alloc=0, lock=0
//   void advancePreampFade(const Params& p) noexcept;
//   double processPreamp(int ch, double x, const Params& p) noexcept;
//   void processInnerStereo(double xL, double xR, double& yL, double& yR, const Params& p) noexcept; // 2-sample latency at inner rate
//   void advanceDriverFade(const Params& p) noexcept;
//   double processDriver(int ch, double x, const Params& p) noexcept;
template <typename Chain, typename Params>
struct SharedResamplingLane {
    std::array<ChannelResampler, 2> res;
    Chain chain;
    int osFactor = 4;
    int padSamples = hostPadForOs(4);

    void precomputeRates(double hostRate) noexcept {
        chain.precomputeRates(hostRate);
    }

    void selectRateRt(int os) noexcept {
        osFactor = sanitizeOs(os);
        padSamples = hostPadForOs(osFactor);
        for (auto& r : res) r.reset();
        chain.selectRateRt(osFactor);
    }

    void prepareRt(double hostRate, int os) noexcept {
        osFactor = sanitizeOs(os);
        padSamples = hostPadForOs(osFactor);
        for (auto& r : res) r.reset();
        chain.prepareRt(hostRate, osFactor);
    }

    void resetRt() noexcept {
        for (auto& r : res) r.reset();
        chain.resetRt();
    }

    // Shared resampling across all 4 V-STRIP X stages in one stereo frame:
    //   1x: preamp(1x) -> inner(1x) -> driver(1x)  [0 half-band filters]
    //   2x: UpA -> preamp(2x) -> inner(2x) -> driver(2x) -> DownA
    //   4x: UpA -> preamp(2x) -> UpB -> inner(4x) -> DownB -> driver(2x) -> DownA
    //   8x: UpA -> preamp(2x) -> UpB -> UpC -> inner(8x) -> DownC -> DownB -> driver(2x) -> DownA
    void processStereoFrame(float inL, float inR, float& outL, float& outR, const Params& p) noexcept {
        if (osFactor == 1) {
            chain.advancePreampFade(p);
            const double pL = chain.processPreamp(0, static_cast<double>(inL), p);
            const double pR = chain.processPreamp(1, static_cast<double>(inR), p);
            double iL = 0.0, iR = 0.0;
            chain.processInnerStereo(pL, pR, iL, iR, p);
            chain.advanceDriverFade(p);
            const float dL = static_cast<float>(chain.processDriver(0, iL, p));
            const float dR = static_cast<float>(chain.processDriver(1, iR, p));
            outL = flushSubnormal(res[0].hostPad.process(dL, padSamples));
            outR = flushSubnormal(res[1].hostPad.process(dR, padSamples));
            return;
        }

        // Stage A upsample (1x -> 2x) + Preamp at 2x (shared across 2x/4x/8x!)
        float a[2][2]{};
        res[0].upA.process(inL, a[0][0], a[0][1]);
        res[1].upA.process(inR, a[1][0], a[1][1]);
        for (int j = 0; j < 2; ++j) {
            chain.advancePreampFade(p);
            a[0][j] = static_cast<float>(chain.processPreamp(0, static_cast<double>(a[0][j]), p));
            a[1][j] = static_cast<float>(chain.processPreamp(1, static_cast<double>(a[1][j]), p));
        }

        float post2x[2][2]{};
        if (osFactor == 2) {
            for (int j = 0; j < 2; ++j) {
                double yL = 0.0, yR = 0.0;
                chain.processInnerStereo(static_cast<double>(a[0][j]), static_cast<double>(a[1][j]), yL, yR, p);
                chain.advanceDriverFade(p);
                post2x[0][j] = static_cast<float>(chain.processDriver(0, yL, p));
                post2x[1][j] = static_cast<float>(chain.processDriver(1, yR, p));
            }
        } else if (osFactor == 4) {
            // Stage B upsample (2x -> 4x)
            float b[2][4]{};
            for (int c = 0; c < 2; ++c) {
                res[static_cast<size_t>(c)].upB.process(a[c][0], b[c][0], b[c][1]);
                res[static_cast<size_t>(c)].upB.process(a[c][1], b[c][2], b[c][3]);
            }
            float y4[2][4]{};
            for (int j = 0; j < 4; ++j) {
                double yL = 0.0, yR = 0.0;
                chain.processInnerStereo(static_cast<double>(b[0][j]), static_cast<double>(b[1][j]), yL, yR, p);
                y4[0][j] = static_cast<float>(yL);
                y4[1][j] = static_cast<float>(yR);
            }
            // Stage B downsample (4x -> 2x) + OutputDriver at 2x (time-major for bit-exact L/R symmetry)
            float d2[2][2]{};
            for (int c = 0; c < 2; ++c) {
                d2[c][0] = res[static_cast<size_t>(c)].downB.process(y4[c][0], y4[c][1]);
                d2[c][1] = res[static_cast<size_t>(c)].downB.process(y4[c][2], y4[c][3]);
            }
            for (int j = 0; j < 2; ++j) {
                chain.advanceDriverFade(p);
                post2x[0][j] = static_cast<float>(chain.processDriver(0, static_cast<double>(d2[0][j]), p));
                post2x[1][j] = static_cast<float>(chain.processDriver(1, static_cast<double>(d2[1][j]), p));
            }
        } else {
            // 8x: Stage B (2x -> 4x) -> Stage C (4x -> 8x)
            float b[2][4]{};
            float u8[2][8]{};
            for (int c = 0; c < 2; ++c) {
                auto& r = res[static_cast<size_t>(c)];
                r.upB.process(a[c][0], b[c][0], b[c][1]);
                r.upB.process(a[c][1], b[c][2], b[c][3]);
                for (int k = 0; k < 4; ++k) {
                    r.upC.process(b[c][k], u8[c][2 * k], u8[c][2 * k + 1]);
                }
            }
            float y8[2][8]{};
            for (int j = 0; j < 8; ++j) {
                double yL = 0.0, yR = 0.0;
                chain.processInnerStereo(static_cast<double>(u8[0][j]), static_cast<double>(u8[1][j]), yL, yR, p);
                y8[0][j] = static_cast<float>(yL);
                y8[1][j] = static_cast<float>(yR);
            }
            // Stage C (8x -> 4x) -> Stage B (4x -> 2x) + OutputDriver at 2x (time-major for bit-exact L/R symmetry)
            float d2[2][2]{};
            for (int c = 0; c < 2; ++c) {
                auto& r = res[static_cast<size_t>(c)];
                float y4[4];
                for (int k = 0; k < 4; ++k) {
                    y4[k] = r.downC.process(y8[c][2 * k], y8[c][2 * k + 1]);
                }
                d2[c][0] = r.downB.process(y4[0], y4[1]);
                d2[c][1] = r.downB.process(y4[2], y4[3]);
            }
            for (int j = 0; j < 2; ++j) {
                chain.advanceDriverFade(p);
                post2x[0][j] = static_cast<float>(chain.processDriver(0, static_cast<double>(d2[0][j]), p));
                post2x[1][j] = static_cast<float>(chain.processDriver(1, static_cast<double>(d2[1][j]), p));
            }
        }

        // Stage A downsample (2x -> 1x) + exact integer host pad
        const float wL = res[0].downA.process(post2x[0][0], post2x[0][1]);
        const float wR = res[1].downA.process(post2x[1][0], post2x[1][1]);
        outL = flushSubnormal(res[0].hostPad.process(wL, padSamples));
        outR = flushSubnormal(res[1].hostPad.process(wR, padSamples));
    }
};

// Zero-click dual-lane oversampling controller supporting live 1x <-> 2x <-> 4x <-> 8x switches.
template <typename Chain, typename Params>
struct ZeroClickSharedStrip {
    enum class State : uint8_t { Steady, Warming, Fading };

    std::array<SharedResamplingLane<Chain, Params>, 2> lanes;
    std::array<HostDelay, 2> dryDelay;
    double hostRate = 48000.0;
    int activeLane = 0;
    int activeOs = 4;
    int pendingOs = 4;
    State state = State::Steady;
    int warmLeft = 0;
    int fadePos = 0;
    int fadeLen = 720;  // 15 ms @ 48 kHz
    vdl::Fade bypassFade;
    bool firstBlock = true;

    void prepare(double sr, int initialOs = 4) noexcept {
        hostRate = (std::isfinite(sr) && sr >= 8000.0 && sr <= 384000.0) ? sr : 48000.0;
        activeLane = 0;
        activeOs = sanitizeOs(initialOs);
        pendingOs = activeOs;
        state = State::Steady;
        warmLeft = 0;
        fadePos = 0;
        fadeLen = std::max(64, static_cast<int>(std::lround(0.001 * kFadeMs * hostRate)));
        bypassFade.setTime(vdl::kBypassFadeMs, hostRate);
        firstBlock = true;
        for (auto& d : dryDelay) d.reset();
        lanes[0].precomputeRates(hostRate);
        lanes[1].precomputeRates(hostRate);
        lanes[0].selectRateRt(activeOs);
        lanes[1].selectRateRt(activeOs);
    }

    void resetRt() noexcept {
        state = State::Steady;
        pendingOs = activeOs;
        warmLeft = 0;
        fadePos = 0;
        firstBlock = true;
        for (auto& d : dryDelay) d.reset();
        lanes[0].resetRt();
        lanes[1].resetRt();
    }

    int latencySamples() const noexcept { return kTotalLatency; }
    int currentOs() const noexcept { return activeOs; }
    bool isTransitioning() const noexcept { return state != State::Steady; }

    // Audio-thread safe (alloc=0, lock=0). If already Warming or Fading, latches pendingOs
    // so rapid DAW automation never aborts a crossfade mid-flight.
    void requestOs(int targetOs) noexcept {
        const int want = sanitizeOs(targetOs);
        pendingOs = want;
        if (state == State::Steady && want != activeOs) {
            beginTransition(want);
        }
    }

    void processBlock(float* L, float* R, int nSamples, const Params& p, bool hostBypass = false) noexcept {
        if (nSamples <= 0 || !L || !R) return;
        ScopedNoDenormals noDenormals;
        const bool samePtr = (L == R);
        const float bpTarget = hostBypass ? 1.0f : 0.0f;
        if (firstBlock) {
            bypassFade.pos = bpTarget;
            firstBlock = false;
        }
        const double invFadeLen = 1.0 / static_cast<double>(fadeLen);
        constexpr double kPi = 3.14159265358979323846;

        for (int i = 0; i < nSamples; ++i) {
            const float rawL = L[i];
            const float rawR = samePtr ? rawL : R[i];
            const float xL = (std::isfinite(rawL) && std::abs(rawL) <= vdl::kInputLimit) ? flushSubnormal(rawL) : 0.0f;
            const float xR = (std::isfinite(rawR) && std::abs(rawR) <= vdl::kInputLimit) ? flushSubnormal(rawR) : 0.0f;
            const float dL = dryDelay[0].process(xL, kTotalLatency);
            const float dR = dryDelay[1].process(xR, kTotalLatency);
            const float bp = bypassFade.next(bpTarget);

            float yL = 0.0f, yR = 0.0f;
            const int cur = activeLane;
            const int nxt = activeLane ^ 1;

            if (state == State::Steady) {
                lanes[static_cast<size_t>(cur)].processStereoFrame(xL, xR, yL, yR, p);
            } else if (state == State::Warming) {
                float dummyL = 0.0f, dummyR = 0.0f;
                lanes[static_cast<size_t>(cur)].processStereoFrame(xL, xR, yL, yR, p);
                lanes[static_cast<size_t>(nxt)].processStereoFrame(xL, xR, dummyL, dummyR, p);
                if (--warmLeft <= 0) {
                    state = State::Fading;
                    fadePos = 0;
                }
            } else {
                // Fading: coherent complementary Hann crossfade (wOld + wNew == 1.0 exactly, zero C1 kink)
                float oldL = 0.0f, oldR = 0.0f, newL = 0.0f, newR = 0.0f;
                lanes[static_cast<size_t>(cur)].processStereoFrame(xL, xR, oldL, oldR, p);
                lanes[static_cast<size_t>(nxt)].processStereoFrame(xL, xR, newL, newR, p);
                const double t = static_cast<double>(fadePos) * invFadeLen;
                const float wNew = static_cast<float>(0.5 * (1.0 - std::cos(kPi * t)));
                const float wOld = 1.0f - wNew;
                yL = wOld * oldL + wNew * newL;
                yR = wOld * oldR + wNew * newR;
                if (++fadePos >= fadeLen) {
                    activeLane = nxt;
                    activeOs = lanes[static_cast<size_t>(activeLane)].osFactor;
                    state = State::Steady;
                    if (pendingOs != activeOs) {
                        beginTransition(pendingOs);
                    }
                }
            }

            L[i] = flushSubnormal((bp >= 1.0f) ? dL : (yL + bp * (dL - yL)));
            if (!samePtr) {
                R[i] = flushSubnormal((bp >= 1.0f) ? dR : (yR + bp * (dR - yR)));
            }
        }
    }

private:
    void beginTransition(int want) noexcept {
        const int nxt = activeLane ^ 1;
        lanes[static_cast<size_t>(nxt)].selectRateRt(want);
        // Seed slow dynamics envelope from active lane so compressor gain doesn't step on switch
        lanes[static_cast<size_t>(nxt)].chain.seedSlowStateFrom(lanes[static_cast<size_t>(activeLane)].chain);
        warmLeft = kWarmupSamples;
        fadePos = 0;
        state = State::Warming;
    }
};

} // namespace vsx_os
