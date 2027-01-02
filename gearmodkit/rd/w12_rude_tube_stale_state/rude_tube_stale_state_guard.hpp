#ifndef GMK_RD_W12_RUDE_TUBE_STALE_STATE_GUARD_HPP
#define GMK_RD_W12_RUDE_TUBE_STALE_STATE_GUARD_HPP

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

namespace gmk::rd::w12 {

// Bitmask controlling which quiescent state groups are deliberately skipped
// by reset_buggy_stale() to reproduce DAW stop/play stale-state defects.
enum BugMask : uint32_t {
    BUG_NONE = 0u,
    BUG_STALE_CAPACITOR = 1u << 0,
    BUG_STALE_SIDECHAIN = 1u << 1,
    BUG_STALE_OVERSAMPLER = 1u << 2,
    BUG_STALE_NEWTON = 1u << 3,
    BUG_ALL_STALE = BUG_STALE_CAPACITOR | BUG_STALE_SIDECHAIN |
                    BUG_STALE_OVERSAMPLER | BUG_STALE_NEWTON,
};

// Standalone deterministic model of a tube/vari-mu/DK-nodal compressor stage
// (Rude Tube style) with explicit 2x polyphase FIR oversampling, DK-style
// coupling/cathode capacitor states, sidechain envelope detector, and
// fixed-budget damped Newton-Raphson warm-start solver.
class RudeTubeCompressorStage {
public:
    static constexpr size_t kFirTaps = 8;
    static constexpr int kNewtonMaxIters = 5;
    static constexpr double kSampleRateDefault = 48000.0;
    static constexpr double kQuiescentPlateV = 0.0;
    static constexpr double kQuiescentCathodeV = 0.125;
    static constexpr double kQuiescentCoupleV = 0.0;
    static constexpr double kQuiescentNewtonGuess = 0.125;

    explicit RudeTubeCompressorStage(double sample_rate = kSampleRateDefault) {
        prepare(sample_rate);
    }

    void prepare(double sample_rate) {
        sample_rate_ = (sample_rate > 1000.0 && std::isfinite(sample_rate))
                           ? sample_rate
                           : kSampleRateDefault;
        const double os_rate = sample_rate_ * 2.0;
        const double dt = 1.0 / os_rate;

        // Precompute bilinear-style DK conductances and sidechain coefficients.
        const double c_couple = 2.2e-6;
        const double r_couple = 47000.0;
        couple_alpha_ = dt / (r_couple * c_couple + dt);

        const double c_cathode = 47e-6;
        const double r_cathode = 1200.0;
        cathode_alpha_ = dt / (r_cathode * c_cathode + dt);

        // Fast attack / slower release dual-time-constant vari-mu sidechain.
        sc_atk_fast_ = 1.0 - std::exp(-1.0 / (0.0025 * os_rate));
        sc_rel_fast_ = 1.0 - std::exp(-1.0 / (0.0850 * os_rate));
        sc_atk_slow_ = 1.0 - std::exp(-1.0 / (0.0250 * os_rate));
        sc_rel_slow_ = 1.0 - std::exp(-1.0 / (0.3500 * os_rate));

        reset();
    }

    // Complete deterministic cold-start quiescent re-initialization.
    // Calling reset() once, twice, or after hot-drive / NaN poisoning MUST
    // match a freshly constructed instance bit-for-bit.
    void reset() {
        // 1. DK-nodal nonlinear capacitor & previous-node states
        v_cap_couple_ = kQuiescentCoupleV;
        v_cap_cathode_ = kQuiescentCathodeV;
        i_cap_prev_ = 0.0;
        v_prev_ = kQuiescentPlateV;

        // 2. Sidechain envelope detector & gain-reduction control voltage
        sc_env_fast_ = 0.0;
        sc_env_slow_ = 0.0;
        sc_gr_v_ = 0.0;

        // 3. 2x polyphase FIR oversampling delay lines
        os_up_hist_.fill(0.0);
        os_down_hist_.fill(0.0);

        // 4. Newton-Raphson warm-start guess & diagnostics
        newton_v_guess_ = kQuiescentNewtonGuess;
        last_newton_iters_ = 0;
        last_nan_events_ = 0;
    }

    // Deliberately buggy reset() modeling DAW stop/play stale-state defects
    // where selected quiescent states are omitted.
    void reset_buggy_stale(uint32_t mask = BUG_ALL_STALE) {
        if ((mask & BUG_STALE_CAPACITOR) == 0u) {
            v_cap_couple_ = kQuiescentCoupleV;
            v_cap_cathode_ = kQuiescentCathodeV;
            i_cap_prev_ = 0.0;
            v_prev_ = kQuiescentPlateV;
        }
        if ((mask & BUG_STALE_SIDECHAIN) == 0u) {
            sc_env_fast_ = 0.0;
            sc_env_slow_ = 0.0;
            sc_gr_v_ = 0.0;
        }
        if ((mask & BUG_STALE_OVERSAMPLER) == 0u) {
            os_up_hist_.fill(0.0);
            os_down_hist_.fill(0.0);
        }
        if ((mask & BUG_STALE_NEWTON) == 0u) {
            newton_v_guess_ = kQuiescentNewtonGuess;
        }
        last_newton_iters_ = 0;
        last_nan_events_ = 0;
    }

    double process_sample(double x) {
        if (!std::isfinite(x)) {
            ++last_nan_events_;
        }

        // Shift 2x upsampling FIR history and evaluate two polyphase sub-samples.
        for (size_t i = kFirTaps - 1; i > 0; --i) {
            os_up_hist_[i] = os_up_hist_[i - 1];
        }
        os_up_hist_[0] = x;

        double y_sub0 = 0.0;
        double y_sub1 = 0.0;
        for (size_t i = 0; i < kFirTaps; ++i) {
            y_sub0 += kFirUp0_[i] * os_up_hist_[i];
            y_sub1 += kFirUp1_[i] * os_up_hist_[i];
        }

        const double nl0 = process_oversampled_core(y_sub0);
        const double nl1 = process_oversampled_core(y_sub1);

        // Decimate back to base rate via 2x downsampling FIR delay line.
        for (size_t i = kFirTaps - 1; i >= 2; --i) {
            os_down_hist_[i] = os_down_hist_[i - 2];
        }
        os_down_hist_[1] = nl0;
        os_down_hist_[0] = nl1;

        double out = 0.0;
        for (size_t i = 0; i < kFirTaps; ++i) {
            out += kFirDown_[i] * os_down_hist_[i];
        }
        return out;
    }

    void process_block(const std::vector<double>& in, std::vector<double>& out) {
        out.resize(in.size());
        for (size_t i = 0; i < in.size(); ++i) {
            out[i] = process_sample(in[i]);
        }
    }

    int last_newton_iters() const { return last_newton_iters_; }
    uint64_t last_nan_events() const { return last_nan_events_; }

private:
    double process_oversampled_core(double x_os) {
        // 1. Update dual-stage sidechain envelope detector (rectified feed-forward + soft feedback).
        const double det = std::abs(x_os + 0.15 * v_prev_);
        const double c_fast = (det > sc_env_fast_) ? sc_atk_fast_ : sc_rel_fast_;
        const double c_slow = (det > sc_env_slow_) ? sc_atk_slow_ : sc_rel_slow_;
        sc_env_fast_ += c_fast * (det - sc_env_fast_);
        sc_env_slow_ += c_slow * (det - sc_env_slow_);
        sc_gr_v_ = 1.65 * sc_env_fast_ + 0.90 * sc_env_slow_;

        // Vari-mu gain reduction factor from control voltage.
        const double gr = 1.0 / (1.0 + 0.85 * sc_gr_v_ + 0.25 * sc_gr_v_ * sc_gr_v_);

        // 2. DK-nodal input coupling capacitor high-pass state.
        const double v_grid = x_os - v_cap_couple_;
        v_cap_couple_ += couple_alpha_ * (x_os - v_cap_couple_);

        // 3. Fixed-budget Newton-Raphson solve for implicit nonlinear cathode/triode node:
        //    f(v) = (v - v_cap_cathode_) + 0.35 * tanh(2.2 * (v - gr * v_grid)) = 0
        //    Using a warm-start guess creates observable sensitivity if newton_v_guess_ is stale.
        double v = newton_v_guess_;
        const double target = gr * v_grid;
        int iters = 0;
        for (; iters < kNewtonMaxIters; ++iters) {
            const double u = 2.2 * (v - target);
            const double t = std::tanh(u);
            const double f = (v - v_cap_cathode_) + 0.35 * t;
            const double sech2 = 1.0 - t * t;
            const double df = 1.0 + 0.35 * 2.2 * sech2;
            const double step = f / df;
            v -= 0.85 * step;
            if (std::abs(step) < 1e-13) {
                ++iters;
                break;
            }
        }
        last_newton_iters_ = iters;
        newton_v_guess_ = v;

        // 4. Update DK cathode capacitor state & previous node voltage/current.
        const double i_cap = (v - v_cap_cathode_) * 0.5 + 0.25 * i_cap_prev_;
        v_cap_cathode_ += cathode_alpha_ * (v - v_cap_cathode_);
        i_cap_prev_ = i_cap;

        // Asymmetric tube-style saturation output.
        const double drive = 1.45 * target - 0.65 * (v - kQuiescentCathodeV);
        const double y = std::tanh(drive + 0.08 * drive * drive);
        v_prev_ = y;
        return y;
    }

    // Symmetric linear-phase polyphase 2x upsample/downsample FIR weights (sum = 1.0 each).
    static constexpr std::array<double, kFirTaps> kFirUp0_ = {
        -0.015, 0.045, -0.105, 0.575, 0.575, -0.105, 0.045, -0.015
    };
    static constexpr std::array<double, kFirTaps> kFirUp1_ = {
        0.005, -0.030, 0.145, 0.760, 0.145, -0.030, 0.005, 0.000
    };
    static constexpr std::array<double, kFirTaps> kFirDown_ = {
        0.025, 0.075, 0.150, 0.250, 0.250, 0.150, 0.075, 0.025
    };

    double sample_rate_ = kSampleRateDefault;
    double couple_alpha_ = 0.0;
    double cathode_alpha_ = 0.0;
    double sc_atk_fast_ = 0.0;
    double sc_rel_fast_ = 0.0;
    double sc_atk_slow_ = 0.0;
    double sc_rel_slow_ = 0.0;

    // Stateful memory fields (ALL must be reset in reset()).
    double v_cap_couple_ = kQuiescentCoupleV;
    double v_cap_cathode_ = kQuiescentCathodeV;
    double i_cap_prev_ = 0.0;
    double v_prev_ = kQuiescentPlateV;
    double sc_env_fast_ = 0.0;
    double sc_env_slow_ = 0.0;
    double sc_gr_v_ = 0.0;
    std::array<double, kFirTaps> os_up_hist_{};
    std::array<double, kFirTaps> os_down_hist_{};
    double newton_v_guess_ = kQuiescentNewtonGuess;
    int last_newton_iters_ = 0;
    uint64_t last_nan_events_ = 0;
};

}  // namespace gmk::rd::w12

#endif  // GMK_RD_W12_RUDE_TUBE_STALE_STATE_GUARD_HPP
