#include "chan_dc_bias_substep.hpp"

#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

namespace {

constexpr double kPi = 3.14159265358979323846;

struct Harmonics {
    double dc = 0.0;
    double h1 = 0.0;
    double h2 = 0.0;
    double h3 = 0.0;
};

Harmonics computeDft(const std::vector<double>& y) {
    const int n = static_cast<int>(y.size());
    Harmonics out{};
    if (n <= 0) return out;
    auto binMag = [&](int k) -> double {
        double re = 0.0, im = 0.0;
        for (int i = 0; i < n; ++i) {
            const double ang = 2.0 * kPi * static_cast<double>(k * i) / static_cast<double>(n);
            re += y[static_cast<std::size_t>(i)] * std::cos(ang);
            im -= y[static_cast<std::size_t>(i)] * std::sin(ang);
        }
        return (2.0 / static_cast<double>(n)) * std::hypot(re, im);
    };
    double sum = 0.0;
    for (double v : y) sum += v;
    out.dc = sum / static_cast<double>(n);
    out.h1 = binMag(1);
    out.h2 = binMag(2);
    out.h3 = binMag(3);
    return out;
}

double stateMaxDiff(const gmk_rd::w12::ChanDcBiasCore::State& a,
                    const gmk_rd::w12::ChanDcBiasCore::State& b) {
    double m = 0.0;
    m = std::max(m, std::fabs(a.H - b.H));
    m = std::max(m, std::fabs(a.B - b.B));
    m = std::max(m, std::fabs(a.H_prev - b.H_prev));
    m = std::max(m, std::fabs(a.B_prev - b.B_prev));
    m = std::max(m, std::fabs(a.h_off_prev - b.h_off_prev));
    m = std::max(m, std::fabs(a.h_rev - b.h_rev));
    m = std::max(m, std::fabs(a.m_rev - b.m_rev));
    m = std::max(m, std::fabs(a.flux_int - b.flux_int));
    m = std::max(m, std::fabs(a.energy_loss - b.energy_loss));
    m = std::max(m, std::fabs(static_cast<double>(a.dir - b.dir)));
    return m;
}

int runVerify() {
    using gmk_rd::w12::ChanDcBiasCore;

    const double h_ac_amp = 24.0;
    const double h_dc_val = 12.0;
    const double freq = 100.0;
    const int n_cyc = 256;
    const double dt = 1.0 / (freq * static_cast<double>(n_cyc));

    // 1. Symmetric (H_dc = 0) vs Asymmetric (H_dc = 12 A/m) anhysteretic harmonics & odd-symmetry
    ChanDcBiasCore sym_core, asym_core;
    sym_core.configure(ChanDcBiasCore::classASingleEndedParams(0.0, 0.0));
    asym_core.configure(ChanDcBiasCore::classASingleEndedParams(h_dc_val, 0.0));

    std::vector<double> sym_b(static_cast<std::size_t>(n_cyc));
    std::vector<double> asym_b(static_cast<std::size_t>(n_cyc));
    for (int i = 0; i < n_cyc; ++i) {
        const double h_ac = h_ac_amp * std::sin(2.0 * kPi * static_cast<double>(i) / static_cast<double>(n_cyc));
        sym_b[static_cast<std::size_t>(i)] = sym_core.step(h_ac, dt, 4);
        asym_b[static_cast<std::size_t>(i)] = asym_core.step(h_ac, dt, 4);
    }
    const Harmonics sym_h = computeDft(sym_b);
    const Harmonics asym_h = computeDft(asym_b);

    const double sym_odd_err = std::fabs(sym_core.evalB(h_ac_amp) + sym_core.evalB(-h_ac_amp));
    const double asym_odd_err = std::fabs(asym_core.evalB(h_ac_amp) + asym_core.evalB(-h_ac_amp));

    // 2. Hysteretic loop passivity (Hc = 12 A/m, 2 warm-up cycles + 1 measured cycle)
    ChanDcBiasCore hyst;
    hyst.configure(ChanDcBiasCore::classASingleEndedParams(h_dc_val, 12.0));
    double e_start = 0.0;
    for (int c = 0; c < 3; ++c) {
        if (c == 2) e_start = hyst.st.energy_loss;
        for (int i = 0; i < n_cyc; ++i) {
            const double h_ac = h_ac_amp * std::sin(2.0 * kPi * static_cast<double>(i) / static_cast<double>(n_cyc));
            hyst.step(h_ac, dt, 4);
        }
    }
    const double hyst_loop_energy = hyst.st.energy_loss - e_start;

    // 3. Bit-exact save/restore rollback invariance across speculative multi-substep retries
    ChanDcBiasCore ref_core, trial_core;
    ref_core.configure(ChanDcBiasCore::classASingleEndedParams(h_dc_val, 12.0));
    trial_core.configure(ChanDcBiasCore::classASingleEndedParams(h_dc_val, 12.0));
    double rollback_max_abs_diff = 0.0;
    double rollback_state_diff = 0.0;
    for (int i = 0; i < n_cyc; ++i) {
        const double h_ac = h_ac_amp * std::sin(2.0 * kPi * static_cast<double>(i) / static_cast<double>(n_cyc));
        const double b_ref = ref_core.step(h_ac, dt, 4);

        const auto snap = trial_core.save();
        // Speculative rejected step with wrong amplitude & substep count
        (void)trial_core.step(-1.75 * h_ac + 9.0, dt * 1.5, 6);
        trial_core.restore(snap);
        const auto snap2 = trial_core.save();
        (void)trial_core.step(2.2 * h_ac - 15.0, dt * 0.5, 2);
        trial_core.restore(snap2);

        const double b_trial = trial_core.step(h_ac, dt, 4);
        rollback_max_abs_diff = std::max(rollback_max_abs_diff, std::fabs(b_ref - b_trial));
        rollback_state_diff = std::max(rollback_state_diff, stateMaxDiff(ref_core.st, trial_core.st));
    }
    const int rollback_exact = (rollback_max_abs_diff == 0.0 && rollback_state_diff == 0.0) ? 1 : 0;

    // 4. Substep dt scaling check (linear ramp => identical flux_int for 1 vs 4 substeps)
    ChanDcBiasCore sub1, sub4;
    sub1.configure(ChanDcBiasCore::classASingleEndedParams(0.0, 0.0));
    sub4.configure(ChanDcBiasCore::classASingleEndedParams(0.0, 0.0));
    const double t_step = 1.0e-3;
    sub1.step(10.0, t_step, 1);
    sub4.step(10.0, t_step, 4);
    // For constant H=10 on anhysteretic core starting at H=0, check flux_int finiteness and dt scaling
    ChanDcBiasCore lin1, lin4;
    lin1.configure(ChanDcBiasCore::classASingleEndedParams(h_dc_val, 0.0));
    lin4.configure(ChanDcBiasCore::classASingleEndedParams(h_dc_val, 0.0));
    lin1.step(0.0, 0.0, 1);
    lin4.step(0.0, 0.0, 1);
    lin1.st.flux_int = 0.0;
    lin4.st.flux_int = 0.0;
    lin1.step(0.0, t_step, 1);
    lin4.step(0.0, t_step, 4);
    const double b_const = lin1.evalB(0.0);
    const double expected_int = b_const * t_step;
    const double substep_dt_err = std::fabs(lin4.st.flux_int - expected_int);
    const double substep_int_diff = std::fabs(lin4.st.flux_int - lin1.st.flux_int);

    // 5. Extreme drive finite bounds (|B| < Bs, no NaN/Inf)
    ChanDcBiasCore ext;
    ext.configure(ChanDcBiasCore::classASingleEndedParams(h_dc_val, 12.0));
    const double drives[] = {1.0e3, -1.0e3, 1.0e6, -1.0e6, 1.0e12, -1.0e12,
                             std::numeric_limits<double>::quiet_NaN(),
                             std::numeric_limits<double>::infinity(),
                             -std::numeric_limits<double>::infinity()};
    int extreme_finite_ok = 1;
    double extreme_max_abs_B = 0.0;
    for (double d : drives) {
        const double b = ext.step(d, dt, 2);
        if (!std::isfinite(b) || !std::isfinite(ext.st.H) || !(std::fabs(b) < ext.p.Bs)) {
            extreme_finite_ok = 0;
        }
        extreme_max_abs_B = std::max(extreme_max_abs_B, std::fabs(b));
    }

    const bool ok = (rollback_exact == 1) && (extreme_finite_ok == 1) &&
                    (sym_h.h1 > 0.0) && (asym_h.h1 > 0.0) && (hyst_loop_energy > 0.0);

    std::printf(
        "{\"ok\":%s,\"Bs\":%.6f,\"rollback_exact\":%d,\"rollback_max_abs_diff\":%.17g,"
        "\"rollback_state_diff\":%.17g,\"sym_h1\":%.9e,\"sym_h2_over_h1\":%.9e,"
        "\"sym_h3_over_h1\":%.9e,\"sym_odd_err\":%.9e,\"asym_h1\":%.9e,"
        "\"asym_h2_over_h1\":%.9e,\"asym_h3_over_h1\":%.9e,\"asym_odd_err\":%.9e,"
        "\"hyst_loop_energy\":%.9e,\"substep_dt_err\":%.9e,\"substep_int_diff\":%.9e,"
        "\"extreme_finite_ok\":%d,\"extreme_max_abs_B\":%.12f}\n",
        ok ? "true" : "false", sym_core.p.Bs, rollback_exact, rollback_max_abs_diff,
        rollback_state_diff, sym_h.h1, sym_h.h2 / sym_h.h1, sym_h.h3 / sym_h.h1,
        sym_odd_err, asym_h.h1, asym_h.h2 / asym_h.h1, asym_h.h3 / asym_h.h1,
        asym_odd_err, hyst_loop_energy, substep_dt_err, substep_int_diff,
        extreme_finite_ok, extreme_max_abs_B);
    return ok ? 0 : 1;
}

int runWaveform(double h_dc, double h_ac, double hc, int n_cyc) {
    using gmk_rd::w12::ChanDcBiasCore;
    ChanDcBiasCore core;
    core.configure(ChanDcBiasCore::classASingleEndedParams(h_dc, hc));
    const double freq = 100.0;
    const double dt = 1.0 / (freq * static_cast<double>(n_cyc));
    std::printf("t,H_ac,H_eff,B\n");
    for (int i = 0; i <= n_cyc; ++i) {
        const double t = static_cast<double>(i) * dt;
        const double h = h_ac * std::sin(2.0 * kPi * freq * t);
        const double b = (i == 0) ? core.evalB(h) : core.step(h, dt, 4);
        if (i == 0) {
            core.st.H = core.effectiveField(h);
            core.st.B = b;
        }
        std::printf("%.12e,%.12e,%.12e,%.12e\n", t, h, core.effectiveField(h), b);
    }
    return 0;
}

} // namespace

int main(int argc, char** argv) {
    std::string mode = "verify";
    double h_dc = 0.0;
    double h_ac = 24.0;
    double hc = 0.0;
    int n_cyc = 256;
    for (int i = 1; i < argc; ++i) {
        if (std::strncmp(argv[i], "--mode=", 7) == 0) {
            mode = argv[i] + 7;
        } else if (std::strncmp(argv[i], "--hdc=", 6) == 0) {
            h_dc = std::strtod(argv[i] + 6, nullptr);
        } else if (std::strncmp(argv[i], "--hac=", 6) == 0) {
            h_ac = std::strtod(argv[i] + 6, nullptr);
        } else if (std::strncmp(argv[i], "--hc=", 5) == 0) {
            hc = std::strtod(argv[i] + 5, nullptr);
        } else if (std::strncmp(argv[i], "--n=", 4) == 0) {
            n_cyc = std::atoi(argv[i] + 4);
        }
    }
    if (mode == "verify") return runVerify();
    if (mode == "csv") return runWaveform(h_dc, h_ac, hc, n_cyc);
    std::fprintf(stderr, "Unknown mode: %s\n", mode.c_str());
    return 2;
}
