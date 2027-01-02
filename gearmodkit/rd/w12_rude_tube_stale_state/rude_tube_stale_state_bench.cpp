#include "rude_tube_stale_state_guard.hpp"

#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

namespace {

using gmk::rd::w12::BUG_ALL_STALE;
using gmk::rd::w12::BUG_STALE_CAPACITOR;
using gmk::rd::w12::BUG_STALE_NEWTON;
using gmk::rd::w12::BUG_STALE_OVERSAMPLER;
using gmk::rd::w12::BUG_STALE_SIDECHAIN;
using gmk::rd::w12::RudeTubeCompressorStage;

constexpr double kSampleRate = 48000.0;
constexpr double kPi = 3.14159265358979323846;
constexpr double kParityThresholdDb = -160.0;
constexpr double kBuggyFireThresholdDb = -60.0;

struct NullMetrics {
    double max_abs_diff = 0.0;
    double null_db = -std::numeric_limits<double>::infinity();
    bool is_neg_inf = true;
    bool all_finite = true;
};

std::vector<double> make_hot_burst(size_t n) {
    std::vector<double> buf(n, 0.0);
    for (size_t i = 0; i < n; ++i) {
        const double t = static_cast<double>(i) / kSampleRate;
        const double dc_offset = (i < n / 2) ? 1.85 : -1.25;
        buf[i] = dc_offset + 3.5 * std::sin(2.0 * kPi * 110.0 * t) +
                 2.1 * std::cos(2.0 * kPi * 997.0 * t);
    }
    return buf;
}

std::vector<double> make_probe_signal(size_t n) {
    std::vector<double> buf(n, 0.0);
    for (size_t i = 0; i < n; ++i) {
        const double t = static_cast<double>(i) / kSampleRate;
        buf[i] = 0.35 * std::sin(2.0 * kPi * 440.0 * t) +
                 0.12 * std::sin(2.0 * kPi * 1760.0 * t);
    }
    return buf;
}

NullMetrics compute_null(const std::vector<double>& ref,
                         const std::vector<double>& test) {
    NullMetrics m;
    const size_t n = std::min(ref.size(), test.size());
    double max_diff = 0.0;
    double peak_ref = 0.0;
    for (size_t i = 0; i < n; ++i) {
        if (!std::isfinite(ref[i]) || !std::isfinite(test[i])) {
            m.all_finite = false;
        }
        const double d = std::abs(test[i] - ref[i]);
        if (d > max_diff) max_diff = d;
        const double a = std::abs(ref[i]);
        if (a > peak_ref) peak_ref = a;
    }
    m.max_abs_diff = max_diff;
    if (!m.all_finite) {
        m.null_db = std::numeric_limits<double>::quiet_NaN();
        m.is_neg_inf = false;
    } else if (max_diff == 0.0) {
        m.null_db = -std::numeric_limits<double>::infinity();
        m.is_neg_inf = true;
    } else {
        const double denom = (peak_ref > 1e-12) ? peak_ref : 1.0;
        m.null_db = 20.0 * std::log10(max_diff / denom);
        m.is_neg_inf = false;
    }
    return m;
}

std::string json_null_db(const NullMetrics& m) {
    if (m.is_neg_inf) return "-1e9";
    if (!std::isfinite(m.null_db)) return "null";
    std::ostringstream oss;
    oss << std::setprecision(10) << m.null_db;
    return oss.str();
}

void print_scenario_json(const std::string& name, const NullMetrics& m,
                         bool passed, double threshold_db,
                         const std::string& extra = "") {
    std::cout << "    \"" << name << "\": {"
              << "\"max_abs_diff\": " << std::setprecision(12) << m.max_abs_diff << ", "
              << "\"null_db\": " << json_null_db(m) << ", "
              << "\"is_neg_inf\": " << (m.is_neg_inf ? "true" : "false") << ", "
              << "\"all_finite\": " << (m.all_finite ? "true" : "false") << ", "
              << "\"threshold_db\": " << threshold_db << ", "
              << "\"passed\": " << (passed ? "true" : "false");
    if (!extra.empty()) {
        std::cout << ", " << extra;
    }
    std::cout << "}";
}

}  // namespace

int main(int argc, char** argv) {
    std::string scenario = "all";
    bool json_mode = false;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--scenario" && i + 1 < argc) {
            scenario = argv[++i];
        } else if (arg == "--json") {
            json_mode = true;
        }
    }

    const auto hot = make_hot_burst(2048);
    const auto probe = make_probe_signal(1024);

    // Cold-start golden reference.
    RudeTubeCompressorStage cold(kSampleRate);
    std::vector<double> ref_out;
    cold.process_block(probe, ref_out);

    // Scenario A: cold-start vs hot-drive -> stop -> reset() -> play.
    RudeTubeCompressorStage restart(kSampleRate);
    std::vector<double> hot_out;
    restart.process_block(hot, hot_out);
    restart.reset();
    std::vector<double> restart_out;
    restart.process_block(probe, restart_out);
    const auto m_cold_restart = compute_null(ref_out, restart_out);
    const bool pass_cold_restart =
        m_cold_restart.all_finite &&
        (m_cold_restart.is_neg_inf || m_cold_restart.null_db <= kParityThresholdDb);

    // Scenario B: reset() idempotence (reset(); reset(); vs single reset()).
    RudeTubeCompressorStage idem(kSampleRate);
    idem.process_block(hot, hot_out);
    idem.reset();
    idem.reset();
    std::vector<double> idem_out;
    idem.process_block(probe, idem_out);
    const auto m_idem = compute_null(restart_out, idem_out);
    const bool pass_idem =
        m_idem.all_finite &&
        (m_idem.is_neg_inf || m_idem.null_db <= kParityThresholdDb);

    // Scenario C: NaN/Inf poisoning recovery.
    RudeTubeCompressorStage poison(kSampleRate);
    const double nan_val = std::numeric_limits<double>::quiet_NaN();
    const double inf_val = std::numeric_limits<double>::infinity();
    const double y_nan = poison.process_sample(nan_val);
    const double y_inf = poison.process_sample(inf_val);
    const bool poison_confirmed = (!std::isfinite(y_nan) || !std::isfinite(y_inf));
    poison.reset();
    std::vector<double> poison_out;
    poison.process_block(probe, poison_out);
    const auto m_nan = compute_null(ref_out, poison_out);
    const bool pass_nan =
        poison_confirmed && m_nan.all_finite &&
        (m_nan.is_neg_inf || m_nan.null_db <= kParityThresholdDb);

    // Scenario D: buggy-reset negative control (must fire loudly > -60 dB).
    RudeTubeCompressorStage buggy(kSampleRate);
    buggy.process_block(hot, hot_out);
    buggy.reset_buggy_stale(BUG_ALL_STALE);
    std::vector<double> buggy_out;
    buggy.process_block(probe, buggy_out);
    const auto m_buggy = compute_null(ref_out, buggy_out);
    const bool detector_fired =
        !m_buggy.is_neg_inf && std::isfinite(m_buggy.null_db) &&
        (m_buggy.null_db > kBuggyFireThresholdDb);

    // Individual stale-mask breakdown (informational diagnostics).
    auto run_mask = [&](uint32_t mask) {
        RudeTubeCompressorStage st(kSampleRate);
        std::vector<double> tmp;
        st.process_block(hot, tmp);
        st.reset_buggy_stale(mask);
        st.process_block(probe, tmp);
        return compute_null(ref_out, tmp);
    };
    const auto m_cap = run_mask(BUG_STALE_CAPACITOR);
    const auto m_sc = run_mask(BUG_STALE_SIDECHAIN);
    const auto m_os = run_mask(BUG_STALE_OVERSAMPLER);
    const auto m_nr = run_mask(BUG_STALE_NEWTON);

    const bool overall_pass =
        pass_cold_restart && pass_idem && pass_nan && detector_fired;

    if (json_mode) {
        std::cout << "{\n";
        std::cout << "  \"scenario_filter\": \"" << scenario << "\",\n";
        std::cout << "  \"overall_pass\": " << (overall_pass ? "true" : "false") << ",\n";
        std::cout << "  \"scenarios\": {\n";
        print_scenario_json("cold_vs_restart", m_cold_restart, pass_cold_restart, kParityThresholdDb);
        std::cout << ",\n";
        print_scenario_json("idempotence", m_idem, pass_idem, kParityThresholdDb);
        std::cout << ",\n";
        print_scenario_json(
            "nan_recovery", m_nan, pass_nan, kParityThresholdDb,
            std::string("\"poison_confirmed\": ") + (poison_confirmed ? "true" : "false"));
        std::cout << ",\n";
        print_scenario_json(
            "buggy_stale", m_buggy, detector_fired, kBuggyFireThresholdDb,
            std::string("\"detector_fired\": ") + (detector_fired ? "true" : "false"));
        std::cout << "\n  },\n";
        std::cout << "  \"single_fault_probes\": {\n";
        print_scenario_json("stale_capacitor_only", m_cap, !m_cap.is_neg_inf, kParityThresholdDb);
        std::cout << ",\n";
        print_scenario_json("stale_sidechain_only", m_sc, !m_sc.is_neg_inf, kParityThresholdDb);
        std::cout << ",\n";
        print_scenario_json("stale_oversampler_only", m_os, !m_os.is_neg_inf, kParityThresholdDb);
        std::cout << ",\n";
        print_scenario_json("stale_newton_only", m_nr, !m_nr.is_neg_inf, kParityThresholdDb);
        std::cout << "\n  }\n";
        std::cout << "}\n";
    } else {
        auto show = [](const char* label, const NullMetrics& m, bool ok) {
            std::cout << label << ": max_abs_diff=" << m.max_abs_diff
                      << " null_db=" << (m.is_neg_inf ? "-inf" : std::to_string(m.null_db))
                      << " pass=" << (ok ? "YES" : "NO") << "\n";
        };
        show("cold_vs_restart", m_cold_restart, pass_cold_restart);
        show("idempotence", m_idem, pass_idem);
        show("nan_recovery", m_nan, pass_nan);
        show("buggy_stale (detector)", m_buggy, detector_fired);
        show("stale_capacitor_only", m_cap, !m_cap.is_neg_inf);
        show("stale_sidechain_only", m_sc, !m_sc.is_neg_inf);
        show("stale_oversampler_only", m_os, !m_os.is_neg_inf);
        show("stale_newton_only", m_nr, !m_nr.is_neg_inf);
    }

    return overall_pass ? 0 : 1;
}
