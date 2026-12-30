#pragma once
// gmk_reset_guard.h - Standalone, header-only, C++17 reset() stale-state guard
// and deterministic reference stage promoted from gearmodkit/rd/w12_rude_tube_stale_state.
// Zero external libraries, zero relative includes, pure ASCII for MSVC/GCC/Clang parity.
// Verifies DAW stop/play quiescent re-initialization across:
//   1. Cold-start vs hot-drive -> reset() -> play parity
//   2. reset() idempotence (reset(); reset(); vs single reset())
//   3. NaN/Inf poisoning recovery
//   4. Single-fault stale-state negative controls (capacitor, sidechain, oversampler, Newton)

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <vector>

namespace gmkguard {

// Bitmask controlling which quiescent state groups are deliberately skipped
// by resetBuggyStale() to reproduce DAW stop/play stale-state defects.
enum BugMask : std::uint32_t {
    BUG_NONE = 0u,
    BUG_STALE_CAPACITOR = 1u << 0,
    BUG_STALE_SIDECHAIN = 1u << 1,
    BUG_STALE_OVERSAMPLER = 1u << 2,
    BUG_STALE_NEWTON = 1u << 3,
    BUG_ALL_STALE = BUG_STALE_CAPACITOR | BUG_STALE_SIDECHAIN |
                    BUG_STALE_OVERSAMPLER | BUG_STALE_NEWTON,
};

struct ResetScenarioResult {
    double maxAbsDiff = 0.0;
    double refPeak = 0.0;
    double nullDb = -std::numeric_limits<double>::infinity();
    bool allFinite = true;
    bool passed = false;
};

struct ResetAuditReport {
    ResetScenarioResult coldVsRestart;
    ResetScenarioResult idempotence;
    ResetScenarioResult nanRecovery;
    bool poisonConfirmed = false;

    bool allPassed() const noexcept {
        return coldVsRestart.passed &&
               idempotence.passed &&
               nanRecovery.passed &&
               poisonConfirmed;
    }
};

namespace detail {

inline constexpr double kPi = 3.14159265358979323846;
inline constexpr double kSafeSampleRateFallback = 48000.0;
inline constexpr double kPeakFloor = 1e-30;
inline constexpr std::size_t kDefaultHotBurstSamples = 2048;
inline constexpr std::size_t kDefaultProbeSamples = 1024;
inline constexpr std::size_t kDefaultNanPoisonSamples = 4;

inline double sanitizeSampleRate(double sampleRate) noexcept {
    return (sampleRate > 1000.0 && std::isfinite(sampleRate))
               ? sampleRate
               : kSafeSampleRateFallback;
}

}  // namespace detail

// Deterministic high-energy asymmetric DC + dual-tone burst intended to charge
// coupling/cathode capacitors, dual-time-constant sidechain envelopes, FIR lines,
// and Newton-Raphson warm-start guesses.
inline void fillHotBurst(std::vector<double>& buf, double sampleRate = 48000.0) {
    const double sr = detail::sanitizeSampleRate(sampleRate);
    const std::size_t n = buf.size();
    for (std::size_t i = 0; i < n; ++i) {
        const double t = static_cast<double>(i) / sr;
        const double dcOffset = (i < n / 2u) ? 1.85 : -1.25;
        buf[i] = dcOffset +
                 3.5 * std::sin(2.0 * detail::kPi * 110.0 * t) +
                 2.1 * std::cos(2.0 * detail::kPi * 997.0 * t);
    }
}

// Deterministic moderate-level dual-tone probe signal run after cold start or reset().
inline void fillProbeSignal(std::vector<double>& buf, double sampleRate = 48000.0) {
    const double sr = detail::sanitizeSampleRate(sampleRate);
    const std::size_t n = buf.size();
    for (std::size_t i = 0; i < n; ++i) {
        const double t = static_cast<double>(i) / sr;
        buf[i] = 0.35 * std::sin(2.0 * detail::kPi * 440.0 * t) +
                 0.12 * std::sin(2.0 * detail::kPi * 1760.0 * t);
    }
}

// Deterministic NaN/+Inf/-Inf poison burst verifying reset() clears non-finite state.
inline void fillNanPoisonBurst(std::vector<double>& buf) noexcept {
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const double posInf = std::numeric_limits<double>::infinity();
    const double negInf = -std::numeric_limits<double>::infinity();
    for (std::size_t i = 0; i < buf.size(); ++i) {
        const std::size_t r = i % 3u;
        if (r == 0u) {
            buf[i] = qnan;
        } else if (r == 1u) {
            buf[i] = posInf;
        } else {
            buf[i] = negInf;
        }
    }
}

// Compute peak absolute difference and relative null level (dB) between ref and test.
// Returns -inf dB when maxAbsDiff == 0.0 and all samples are finite.
inline ResetScenarioResult evaluateDiff(const std::vector<double>& ref,
                                        const std::vector<double>& test,
                                        double thresholdDb = -160.0) noexcept {
    ResetScenarioResult res;
    const std::size_t n = (std::min)(ref.size(), test.size());
    const bool sizeMatch = (ref.size() == test.size());
    double maxDiff = 0.0;
    double refPeak = 0.0;

    for (std::size_t i = 0; i < n; ++i) {
        if (!std::isfinite(ref[i]) || !std::isfinite(test[i])) {
            res.allFinite = false;
        }
        const double diff = std::abs(test[i] - ref[i]);
        if (diff > maxDiff) {
            maxDiff = diff;
        }
        const double absRef = std::abs(ref[i]);
        if (absRef > refPeak) {
            refPeak = absRef;
        }
    }

    res.maxAbsDiff = maxDiff;
    res.refPeak = refPeak;

    if (!res.allFinite) {
        res.nullDb = std::numeric_limits<double>::quiet_NaN();
        res.passed = false;
    } else if (maxDiff == 0.0) {
        res.nullDb = -std::numeric_limits<double>::infinity();
        res.passed = sizeMatch;
    } else {
        const double denom = (std::max)(refPeak, detail::kPeakFloor);
        res.nullDb = 20.0 * std::log10(maxDiff / denom);
        res.passed = sizeMatch && std::isfinite(res.nullDb) && (res.nullDb <= thresholdDb);
    }

    return res;
}

// Generic reusable reset() audit runner for any DSP stage created by makeStage()
// exposing:
//   void prepare(double sampleRate);
//   void reset();
//   double processSample(double x);
template <typename Factory>
ResetAuditReport runResetAudit(Factory makeStage,
                               double sampleRate = 48000.0,
                               double thresholdDb = -160.0) {
    ResetAuditReport report;
    const double sr = detail::sanitizeSampleRate(sampleRate);

    std::vector<double> hot(detail::kDefaultHotBurstSamples, 0.0);
    std::vector<double> probe(detail::kDefaultProbeSamples, 0.0);
    std::vector<double> poison(detail::kDefaultNanPoisonSamples, 0.0);
    fillHotBurst(hot, sr);
    fillProbeSignal(probe, sr);
    fillNanPoisonBurst(poison);

    // Cold-start golden reference.
    auto cold = makeStage();
    cold.prepare(sr);
    std::vector<double> refOut(probe.size(), 0.0);
    for (std::size_t i = 0; i < probe.size(); ++i) {
        refOut[i] = cold.processSample(probe[i]);
    }

    // Scenario A: cold-start vs hot-drive -> stop -> reset() -> play.
    auto restart = makeStage();
    restart.prepare(sr);
    for (double s : hot) {
        (void)restart.processSample(s);
    }
    restart.reset();
    std::vector<double> restartOut(probe.size(), 0.0);
    for (std::size_t i = 0; i < probe.size(); ++i) {
        restartOut[i] = restart.processSample(probe[i]);
    }
    report.coldVsRestart = evaluateDiff(refOut, restartOut, thresholdDb);

    // Scenario B: reset() idempotence (reset(); reset(); vs single reset()).
    auto idem = makeStage();
    idem.prepare(sr);
    for (double s : hot) {
        (void)idem.processSample(s);
    }
    idem.reset();
    idem.reset();
    std::vector<double> idemOut(probe.size(), 0.0);
    for (std::size_t i = 0; i < probe.size(); ++i) {
        idemOut[i] = idem.processSample(probe[i]);
    }
    report.idempotence = evaluateDiff(restartOut, idemOut, thresholdDb);

    // Scenario C: NaN/Inf poisoning recovery.
    auto poisoned = makeStage();
    poisoned.prepare(sr);
    bool poisonConfirmed = false;
    for (double s : poison) {
        const double y = poisoned.processSample(s);
        if (!std::isfinite(y)) {
            poisonConfirmed = true;
        }
    }
    poisoned.reset();
    std::vector<double> poisonOut(probe.size(), 0.0);
    for (std::size_t i = 0; i < probe.size(); ++i) {
        poisonOut[i] = poisoned.processSample(probe[i]);
    }
    report.poisonConfirmed = poisonConfirmed;
    report.nanRecovery = evaluateDiff(refOut, poisonOut, thresholdDb);

    return report;
}

// Standalone deterministic reference model of a tube/vari-mu/DK-nodal compressor
// stage (Rude Tube style) with explicit 2x polyphase FIR oversampling, DK-style
// coupling/cathode capacitor states, dual-time-constant sidechain envelope detector,
// and fixed-budget damped Newton-Raphson warm-start solver.
// Audio-thread methods (reset, resetBuggyStale, processSample) are noexcept and
// perform zero heap allocations.
class RudeTubeReferenceStage {
public:
    static constexpr std::size_t kFirTaps = 8;
    static constexpr int kNewtonMaxIters = 5;
    static constexpr double kSampleRateDefault = 48000.0;
    static constexpr double kQuiescentPlateV = 0.0;
    static constexpr double kQuiescentCathodeV = 0.125;
    static constexpr double kQuiescentCoupleV = 0.0;
    static constexpr double kQuiescentNewtonGuess = 0.125;

    explicit RudeTubeReferenceStage(double sampleRate = kSampleRateDefault) noexcept {
        prepare(sampleRate);
    }

    void prepare(double sampleRate) noexcept {
        sampleRate_ = detail::sanitizeSampleRate(sampleRate);
        const double osRate = sampleRate_ * 2.0;
        const double dt = 1.0 / osRate;

        // Precompute bilinear-style DK conductances and sidechain coefficients.
        const double cCouple = 2.2e-6;
        const double rCouple = 47000.0;
        coupleAlpha_ = dt / (rCouple * cCouple + dt);

        const double cCathode = 47e-6;
        const double rCathode = 1200.0;
        cathodeAlpha_ = dt / (rCathode * cCathode + dt);

        // Fast attack / slower release dual-time-constant vari-mu sidechain.
        scAtkFast_ = 1.0 - std::exp(-1.0 / (0.0025 * osRate));
        scRelFast_ = 1.0 - std::exp(-1.0 / (0.0850 * osRate));
        scAtkSlow_ = 1.0 - std::exp(-1.0 / (0.0250 * osRate));
        scRelSlow_ = 1.0 - std::exp(-1.0 / (0.3500 * osRate));

        reset();
    }

    // Complete deterministic cold-start quiescent re-initialization.
    // Calling reset() once, twice, or after hot-drive / NaN poisoning MUST
    // match a freshly constructed instance bit-for-bit.
    void reset() noexcept {
        // 1. DK-nodal nonlinear capacitor & previous-node states
        vCapCouple_ = kQuiescentCoupleV;
        vCapCathode_ = kQuiescentCathodeV;
        iCapPrev_ = 0.0;
        vPrev_ = kQuiescentPlateV;

        // 2. Sidechain envelope detector & gain-reduction control voltage
        scEnvFast_ = 0.0;
        scEnvSlow_ = 0.0;
        scGrV_ = 0.0;

        // 3. 2x polyphase FIR oversampling delay lines
        osUpHist_.fill(0.0);
        osDownHist_.fill(0.0);

        // 4. Newton-Raphson warm-start guess & diagnostics
        newtonVGuess_ = kQuiescentNewtonGuess;
        lastNewtonIters_ = 0;
        lastNanEvents_ = 0;
    }

    // Deliberately buggy reset() modeling DAW stop/play stale-state defects
    // where selected quiescent states are omitted.
    void resetBuggyStale(std::uint32_t mask = BUG_ALL_STALE) noexcept {
        if ((mask & BUG_STALE_CAPACITOR) == 0u) {
            vCapCouple_ = kQuiescentCoupleV;
            vCapCathode_ = kQuiescentCathodeV;
            iCapPrev_ = 0.0;
            vPrev_ = kQuiescentPlateV;
        }
        if ((mask & BUG_STALE_SIDECHAIN) == 0u) {
            scEnvFast_ = 0.0;
            scEnvSlow_ = 0.0;
            scGrV_ = 0.0;
        }
        if ((mask & BUG_STALE_OVERSAMPLER) == 0u) {
            osUpHist_.fill(0.0);
            osDownHist_.fill(0.0);
        }
        if ((mask & BUG_STALE_NEWTON) == 0u) {
            newtonVGuess_ = kQuiescentNewtonGuess;
        }
        lastNewtonIters_ = 0;
        lastNanEvents_ = 0;
    }

    double processSample(double x) noexcept {
        if (!std::isfinite(x)) {
            ++lastNanEvents_;
        }

        // Shift 2x upsampling FIR history and evaluate two polyphase sub-samples.
        for (std::size_t i = kFirTaps - 1u; i > 0u; --i) {
            osUpHist_[i] = osUpHist_[i - 1u];
        }
        osUpHist_[0] = x;

        double ySub0 = 0.0;
        double ySub1 = 0.0;
        for (std::size_t i = 0u; i < kFirTaps; ++i) {
            ySub0 += kFirUp0_[i] * osUpHist_[i];
            ySub1 += kFirUp1_[i] * osUpHist_[i];
        }

        const double nl0 = processOversampledCore(ySub0);
        const double nl1 = processOversampledCore(ySub1);

        // Decimate back to base rate via 2x downsampling FIR delay line.
        for (std::size_t i = kFirTaps - 1u; i >= 2u; --i) {
            osDownHist_[i] = osDownHist_[i - 2u];
        }
        osDownHist_[1] = nl0;
        osDownHist_[0] = nl1;

        double out = 0.0;
        for (std::size_t i = 0u; i < kFirTaps; ++i) {
            out += kFirDown_[i] * osDownHist_[i];
        }
        return out;
    }

    void processBlock(const std::vector<double>& in, std::vector<double>& out) {
        out.resize(in.size());
        for (std::size_t i = 0u; i < in.size(); ++i) {
            out[i] = processSample(in[i]);
        }
    }

    int lastNewtonIters() const noexcept { return lastNewtonIters_; }
    std::uint64_t lastNanEvents() const noexcept { return lastNanEvents_; }

private:
    double processOversampledCore(double xOs) noexcept {
        // 1. Update dual-stage sidechain envelope detector (rectified feed-forward + soft feedback).
        const double det = std::abs(xOs + 0.15 * vPrev_);
        const double cFast = (det > scEnvFast_) ? scAtkFast_ : scRelFast_;
        const double cSlow = (det > scEnvSlow_) ? scAtkSlow_ : scRelSlow_;
        scEnvFast_ += cFast * (det - scEnvFast_);
        scEnvSlow_ += cSlow * (det - scEnvSlow_);
        scGrV_ = 1.65 * scEnvFast_ + 0.90 * scEnvSlow_;

        // Vari-mu gain reduction factor from control voltage.
        const double gr = 1.0 / (1.0 + 0.85 * scGrV_ + 0.25 * scGrV_ * scGrV_);

        // 2. DK-nodal input coupling capacitor high-pass state.
        const double vGrid = xOs - vCapCouple_;
        vCapCouple_ += coupleAlpha_ * (xOs - vCapCouple_);

        // 3. Fixed-budget Newton-Raphson solve for implicit nonlinear cathode/triode node:
        //    f(v) = (v - vCapCathode_) + 0.35 * tanh(2.2 * (v - gr * vGrid)) = 0
        //    Using a warm-start guess creates observable sensitivity if newtonVGuess_ is stale.
        double v = newtonVGuess_;
        const double target = gr * vGrid;
        int iters = 0;
        for (; iters < kNewtonMaxIters; ++iters) {
            const double u = 2.2 * (v - target);
            const double t = std::tanh(u);
            const double f = (v - vCapCathode_) + 0.35 * t;
            const double sech2 = 1.0 - t * t;
            const double df = 1.0 + 0.35 * 2.2 * sech2;
            const double step = f / df;
            v -= 0.85 * step;
            if (std::abs(step) < 1e-13) {
                ++iters;
                break;
            }
        }
        lastNewtonIters_ = iters;
        newtonVGuess_ = v;

        // 4. Update DK cathode capacitor state & previous node voltage/current.
        const double iCap = (v - vCapCathode_) * 0.5 + 0.25 * iCapPrev_;
        vCapCathode_ += cathodeAlpha_ * (v - vCapCathode_);
        iCapPrev_ = iCap;

        // Asymmetric tube-style saturation output.
        const double drive = 1.45 * target - 0.65 * (v - kQuiescentCathodeV);
        const double y = std::tanh(drive + 0.08 * drive * drive);
        vPrev_ = y;
        return y;
    }

    // Symmetric linear-phase polyphase 2x upsample/downsample FIR weights (sum = 1.0 each).
    static constexpr std::array<double, kFirTaps> kFirUp0_ = {{
        -0.015, 0.045, -0.105, 0.575, 0.575, -0.105, 0.045, -0.015
    }};
    static constexpr std::array<double, kFirTaps> kFirUp1_ = {{
        0.005, -0.030, 0.145, 0.760, 0.145, -0.030, 0.005, 0.000
    }};
    static constexpr std::array<double, kFirTaps> kFirDown_ = {{
        0.025, 0.075, 0.150, 0.250, 0.250, 0.150, 0.075, 0.025
    }};

    double sampleRate_ = kSampleRateDefault;
    double coupleAlpha_ = 0.0;
    double cathodeAlpha_ = 0.0;
    double scAtkFast_ = 0.0;
    double scRelFast_ = 0.0;
    double scAtkSlow_ = 0.0;
    double scRelSlow_ = 0.0;

    // Stateful memory fields (ALL must be reset in reset()).
    double vCapCouple_ = kQuiescentCoupleV;
    double vCapCathode_ = kQuiescentCathodeV;
    double iCapPrev_ = 0.0;
    double vPrev_ = kQuiescentPlateV;
    double scEnvFast_ = 0.0;
    double scEnvSlow_ = 0.0;
    double scGrV_ = 0.0;
    std::array<double, kFirTaps> osUpHist_{};
    std::array<double, kFirTaps> osDownHist_{};
    double newtonVGuess_ = kQuiescentNewtonGuess;
    int lastNewtonIters_ = 0;
    std::uint64_t lastNanEvents_ = 0;
};

}  // namespace gmkguard
