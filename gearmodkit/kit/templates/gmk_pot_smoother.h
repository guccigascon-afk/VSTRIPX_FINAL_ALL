#pragma once
// gmk_pot_smoother.h — Header-only, RT-safe 1-pole exponential pot smoother with per-sample slew-rate limiter.
// Zero heap allocations, all noexcept, NaN/Inf safe. Intended to prevent transient clicks/spikes when host
// automation steps high-gain controls (e.g. SSL G-Bus RV2 +20 dB makeup gain).

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>

namespace gmkdk {

template <int MaxPots>
struct PotSmoother {
    static_assert(MaxPots > 0, "PotSmoother MaxPots must be > 0");

    static constexpr double kDefaultTauSec = 0.015;
    static constexpr double kDefaultMaxSlewPerSec = 4.0;
    static constexpr double kSnapEps = 1e-6;

    void prepare(double sampleRate,
                 int nPots,
                 const double* initialPots,
                 double tauSec = kDefaultTauSec,
                 double maxSlewPerSec = kDefaultMaxSlewPerSec) noexcept {
        const double sr = (std::isfinite(sampleRate) && sampleRate > 1.0) ? sampleRate : 1.0;
        nPots_ = std::clamp(nPots, 0, MaxPots);

        const double tau = (std::isfinite(tauSec) && tauSec >= 0.0) ? tauSec : kDefaultTauSec;
        coeff_ = (tau > 0.0) ? (1.0 - std::exp(-1.0 / (tau * sr))) : 1.0;

        const double slew = (std::isfinite(maxSlewPerSec) && maxSlewPerSec > 0.0)
            ? maxSlewPerSec
            : kDefaultMaxSlewPerSec;
        maxStep_ = slew / sr;

        cur_.fill(0.0);
        target_.fill(0.0);
        for (int i = 0; i < nPots_; ++i) {
            const double v = initialPots ? sanitize01(initialPots[i], 0.5) : 0.5;
            cur_[static_cast<std::size_t>(i)] = v;
            target_[static_cast<std::size_t>(i)] = v;
        }
        moving_ = false;
    }

    void setTarget(int idx, double val01) noexcept {
        if (idx < 0 || idx >= nPots_) return;
        const std::size_t k = static_cast<std::size_t>(idx);
        const double v = sanitize01(val01, target_[k]);
        target_[k] = v;
        if (std::fabs(v - cur_[k]) > kSnapEps) moving_ = true;
    }

    void setTargets(const double* targets) noexcept {
        if (!targets) return;
        for (int i = 0; i < nPots_; ++i) setTarget(i, targets[i]);
    }

    void snap() noexcept {
        for (int i = 0; i < nPots_; ++i) {
            const std::size_t k = static_cast<std::size_t>(i);
            cur_[k] = target_[k];
        }
        moving_ = false;
    }

    bool step(double* outPots) noexcept {
        if (moving_) {
            bool any = false;
            for (int i = 0; i < nPots_; ++i) {
                const std::size_t k = static_cast<std::size_t>(i);
                const double prev = cur_[k];
                const double err = target_[k] - prev;
                double delta = coeff_ * err;
                if (delta > maxStep_) delta = maxStep_;
                else if (delta < -maxStep_) delta = -maxStep_;
                double nxt = std::clamp(prev + delta, 0.0, 1.0);
                // Enforce |nxt - prev| <= maxStep_ even on the final snap at ultra-high sample rates.
                if (std::fabs(target_[k] - nxt) < kSnapEps && std::fabs(target_[k] - prev) <= maxStep_) {
                    nxt = target_[k];
                }
                cur_[k] = nxt;
                if (cur_[k] != target_[k]) any = true;
            }
            moving_ = any;
        }
        if (outPots) {
            for (int i = 0; i < nPots_; ++i) outPots[i] = cur_[static_cast<std::size_t>(i)];
        }
        return moving_;
    }

    double maxDeltaPerSample() const noexcept { return maxStep_; }
    double coeff() const noexcept { return coeff_; }
    bool isMoving() const noexcept { return moving_; }
    int size() const noexcept { return nPots_; }
    double value(int idx) const noexcept {
        return (idx >= 0 && idx < nPots_) ? cur_[static_cast<std::size_t>(idx)] : 0.0;
    }
    double target(int idx) const noexcept {
        return (idx >= 0 && idx < nPots_) ? target_[static_cast<std::size_t>(idx)] : 0.0;
    }

private:
    static constexpr double sanitize01(double v, double fallback) noexcept {
        return std::isfinite(v) ? std::clamp(v, 0.0, 1.0) : fallback;
    }

    std::array<double, static_cast<std::size_t>(MaxPots)> cur_{};
    std::array<double, static_cast<std::size_t>(MaxPots)> target_{};
    int nPots_ = 0;
    double coeff_ = 1.0;
    double maxStep_ = kDefaultMaxSlewPerSec / 48000.0;
    bool moving_ = false;
};

} // namespace gmkdk
