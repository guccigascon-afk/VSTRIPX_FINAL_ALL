// S13b Chan (1991) Ferromagnetic Hysteresis Core — Verification, Null Dump, & A/B Benchmark.
//
// Modes:
//   --mode=verify     Run all Gate 2/3 checks (Jacobian FD, B-H invariants, reversal continuity,
//                     120-cycle DC ratchet, anhysteretic limit, pure eval(), reset(), 0 RT allocs).
//   --mode=dump_wave  Emit 512-sample (lambda, i, di_dlam) waveform at full double precision
//                     for < -200 dB Python-vs-C++ null verification.
//   --mode=bench      Interleaved ABABAB... CPU benchmark (7 trials x 200k samples) comparing
//                     ChanCore vs baseline kind==2 (sinh + 1-pole HYST from 04_model_newton.h:572-582).

#include "chan_core.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <new>
#include <string>
#include <vector>

// ---------------------------------------------------------------------------
// Global operator new/delete counter for strict 0-RT-alloc verification.
// ---------------------------------------------------------------------------
namespace {
std::atomic<bool> g_count_allocs{false};
std::atomic<uint64_t> g_rt_allocs{0};
constexpr double kPi = 3.1415926535897932384626433832795;
} // namespace

#if defined(__GNUC__) && !defined(__clang__)
#define S13B_NOINLINE_NOIPA __attribute__((noinline, noipa))
#elif defined(__clang__)
#define S13B_NOINLINE_NOIPA __attribute__((noinline))
#else
#define S13B_NOINLINE_NOIPA
#endif

S13B_NOINLINE_NOIPA void* operator new(std::size_t sz) {
    if (g_count_allocs.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    if (sz == 0) sz = 1;
    void* p = std::malloc(sz);
    if (!p) throw std::bad_alloc();
    return p;
}

S13B_NOINLINE_NOIPA void* operator new[](std::size_t sz) {
    if (g_count_allocs.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    if (sz == 0) sz = 1;
    void* p = std::malloc(sz);
    if (!p) throw std::bad_alloc();
    return p;
}

S13B_NOINLINE_NOIPA void operator delete(void* p) noexcept { std::free(p); }
S13B_NOINLINE_NOIPA void operator delete[](void* p) noexcept { std::free(p); }
S13B_NOINLINE_NOIPA void operator delete(void* p, std::size_t) noexcept { std::free(p); }
S13B_NOINLINE_NOIPA void operator delete[](void* p, std::size_t) noexcept { std::free(p); }

// ---------------------------------------------------------------------------
// Baseline kind == 2 (sinh + 1-pole HYST) matching:
//   gearmodkit/kit/templates/dk_rt/01_preamble_simd.h:131-217
//   gearmodkit/kit/templates/dk_rt/04_model_newton.h:572-582
//   gearmodkit/kit/templates/dk_rt/02_model_core.h:760
// ---------------------------------------------------------------------------
namespace baseline_kind2 {

inline void sinhCoshM1(double a, double& shm, double& chm) noexcept {
    const double a2 = a * a;
    shm = a * a2 * (1.0 / 6 + a2 * (1.0 / 120 + a2 * (1.0 / 5040 + a2 * (1.0 / 362880 + a2 * (1.0 / 39916800 + a2 * (1.0 / 6227020800.0 + a2 * (1.0 / 1307674368000.0 + a2 * (1.0 / 355687428096000.0 + a2 * (1.0 / 121645100408832000.0)))))))));
    chm = a2 * (0.5 + a2 * (1.0 / 24 + a2 * (1.0 / 720 + a2 * (1.0 / 40320 + a2 * (1.0 / 3628800 + a2 * (1.0 / 479001600 + a2 * (1.0 / 87178291200.0 + a2 * (1.0 / 20922789888000.0 + a2 * (1.0 / 6402373705728000.0)))))))));
}

inline double fastExp(double x) noexcept {
    if (!(x >= -708.0)) return (x < -708.0) ? 0.0 : x;
    if (x > 709.78271289338397) return std::numeric_limits<double>::infinity();
    constexpr double kInvLn2 = 1.44269504088896340736;
    constexpr double kLn2Hi  = 6.93147180369123816490e-01;
    constexpr double kLn2Lo  = 1.90821492927058770002e-10;
    constexpr double kShift  = 6755399441055744.0;
    const double t  = x * kInvLn2 + kShift;
    const double kd = t - kShift;
    uint64_t ti = 0;
    std::memcpy(&ti, &t, sizeof(ti));
    double r = x - kd * kLn2Hi;
    r -= kd * kLn2Lo;
    const double r2  = r * r;
    const double r4  = r2 * r2;
    const double r8  = r4 * r4;
    const double p01 = 1.0 + r;
    const double p23 = 5.00000000000001887e-01 + 1.66666666666666796e-01 * r;
    const double p45 = 4.16666666664880989e-02 + 8.33333333331960115e-03 * r;
    const double p67 = 1.38888889523147751e-03 + 1.98412698900471131e-04 * r;
    const double p89 = 2.48014854823284939e-05 + 2.75572409185789696e-06 * r;
    const double pAB = 2.76326396390410286e-07 + 2.51100376059637769e-08 * r;
    const double p03 = p01 + p23 * r2;
    const double p47 = p45 + p67 * r2;
    const double p8B = p89 + pAB * r2;
    const double p   = (p03 + p47 * r4) + p8B * r8;
    const int64_t k = static_cast<int64_t>(ti - 0x4338000000000000ULL);
    if (k > 1023) {
        const uint64_t b1 = static_cast<uint64_t>(1023 + 1023) << 52;
        const uint64_t b2 = static_cast<uint64_t>((k - 1023) + 1023) << 52;
        double s1 = 0.0, s2 = 0.0;
        std::memcpy(&s1, &b1, sizeof(s1));
        std::memcpy(&s2, &b2, sizeof(s2));
        return (p * s2) * s1;
    }
    const uint64_t bits = (ti + 1023ULL) << 52;
    double scale = 0.0;
    std::memcpy(&scale, &bits, sizeof(scale));
    return p * scale;
}

inline double fastTanh(double x) noexcept {
    const double ax = std::fabs(x);
    if (!(ax < 19.0)) return (x >= 19.0) ? 1.0 : ((x <= -19.0) ? -1.0 : x);
    if (ax < 0.4) {
        const double z = x * x;
        const double p = (((((-1.72550251475548050e-03 * z + 3.84156986350153457e-03) * z
            - 8.92412375916298850e-03) * z + 2.18763330326579436e-02) * z
            - 5.39686342559174415e-02) * z + 1.33333342954016498e-01) * z
            - 3.33333333414137567e-01;
        return x + x * z * p;
    }
    const double e = fastExp(-2.0 * ax);
    const double t = (1.0 - e) / (1.0 + e);
    return std::copysign(t, x);
}

struct CoreKind2 {
    double ls = 0.081;      // N*A*Bs = 900 * 1.2e-4 * 0.75
    double L = 22.7;        // unsaturated effective inductance [H]
    double l0 = 0.0;
    double hyst = 3.77e-4;  // Hc*Lm/N = 4*0.085/900
    double l_hist = 0.0;
    double alpha = 1.0 - std::exp(-1.0 / (48000.0 * 0.002));

    inline void eval(double lam, double& ik, double& gk) const noexcept {
        const double a = (lam + l0) / ls;
        if (l0 == 0.0 && hyst <= 0.0 && std::fabs(a) < 1.0) {
            double shm = 0.0, chm = 0.0;
            sinhCoshM1(a, shm, chm);
            ik = ls / L * shm;
            gk = chm / L;
            return;
        }
        const double a0 = std::max(-50.0, std::min(50.0, l0 / ls));
        const double c0 = (l0 == 0.0) ? 1.0 : std::cosh(a0);
        const double s0 = (l0 == 0.0) ? 0.0 : std::sinh(a0);
        const double ac = std::max(-50.0, std::min(50.0, a));
        double ch = 0.0, sh = 0.0;
        if (std::fabs(ac) >= 1.0) {
            const double e_ = fastExp(ac);
            const double ei_ = 1.0 / e_;
            ch = 0.5 * (e_ + ei_);
            sh = 0.5 * (e_ - ei_) + (a - ac) * ch;
        } else {
            ch = std::cosh(ac);
            sh = std::sinh(ac) + (a - ac) * ch;
        }
        ik = ls / L * (sh - s0) - c0 * lam / L;
        gk = (ch - c0) / L;
        if (hyst > 0.0) {
            const double th = fastTanh((lam - l_hist) / ls);
            ik += hyst * th;
            gk += hyst * (1.0 - th * th) / ls;
        }
    }

    inline void commit(double lam) noexcept {
        if (hyst > 0.0) {
            l_hist += alpha * (lam - l_hist);
        }
    }
};

} // namespace baseline_kind2

namespace {

double checkJacobianFD(const gmk_rd::ChanCore& core, double lam) noexcept {
    double i0 = 0.0, di = 0.0;
    core.eval(lam, i0, di);
    const double full_lam = core.p.N * core.p.A * core.p.Bs;
    const double h = (lam == 0.0) ? (1.0e-9 * full_lam) : (1.0e-7 * std::max(std::fabs(lam), 0.1 * full_lam));
    double ip = 0.0, im = 0.0, dip = 0.0, dim = 0.0;
    core.eval(lam + h, ip, dip);
    core.eval(lam - h, im, dim);
    const double fd = (ip - im) / (2.0 * h);
    return std::fabs(di - fd) / std::max(std::fabs(fd), 1.0e-18);
}

double loopArea(const std::vector<double>& H, const std::vector<double>& B) noexcept {
    double area = 0.0;
    for (size_t k = 0; k + 1 < H.size(); ++k) {
        area += 0.5 * (H[k] + H[k + 1]) * (B[k + 1] - B[k]);
    }
    return area;
}

double medianOf(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    const size_t n = v.size();
    return (n % 2 == 1) ? v[n / 2] : 0.5 * (v[n / 2 - 1] + v[n / 2]);
}

double iqrOf(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    const size_t n = v.size();
    if (n < 4) return v.back() - v.front();
    return v[(3 * n) / 4] - v[n / 4];
}

int runVerify() {
    using gmk_rd::ChanCore;
    using gmk_rd::ChanParams;

    ChanParams p = ChanCore::sowterLineParams();
    ChanCore core{};
    if (!core.configure(p)) {
        std::printf("{\"ok\":false,\"error\":\"configure_failed\"}\n");
        return 1;
    }
    const double NA = p.N * p.A;

    // 1. Analytic Jacobian vs central FD across virgin B==0, ascending, descending, saturation, anhyst, air-gapped, minor loops.
    double max_jac_err = 0.0;
    double virgin_jac_err = 0.0;
    {
        auto checkVirginZero = [&](double hc_val, double lg_val) {
            ChanParams pv = p;
            pv.Hc = hc_val;
            pv.Lg = lg_val;
            pv.a_override = (hc_val == 0.0) ? core.a_eff : 0.0;
            ChanCore cv{};
            if (!cv.configure(pv)) return;
            // Winding eval(0) FD check
            const double err_eval = checkJacobianFD(cv, 0.0);
            // Intrinsic evalH(0) FD check (1e-9 step: C^1 odd function with C^2 sign flip at virgin origin)
            double h0 = 0.0, dh0 = 0.0, hp = 0.0, hm = 0.0, dhp = 0.0, dhm = 0.0;
            cv.evalH(0.0, h0, dh0);
            const double eps_b = 1.0e-9 * pv.Bs;
            cv.evalH(+eps_b, hp, dhp);
            cv.evalH(-eps_b, hm, dhm);
            const double fd_h = (hp - hm) / (2.0 * eps_b);
            const double err_h = std::fabs(dh0 - fd_h) / std::max(std::fabs(fd_h), 1.0e-18);
            virgin_jac_err = std::max(virgin_jac_err, std::max(err_eval, err_h));
            max_jac_err = std::max(max_jac_err, std::max(err_eval, err_h));
        };
        checkVirginZero(p.Hc, p.Lg);
        checkVirginZero(p.Hc, 0.0);
        checkVirginZero(0.0, p.Lg);
        checkVirginZero(0.0, 0.0);

        // Deep sweep starting at k = 0 (includes virgin B == 0!)
        ChanCore c{};
        c.configure(p);
        const int n_steps = 400;
        const double b_sat = 1.6 * p.Bs;
        for (int k = 0; k < n_steps; ++k) {
            const double b = b_sat * std::sin(2.0 * kPi * k / n_steps);
            const double lam = b * NA;
            // Avoid sampling exactly on non-virgin reversal point (where left/right branch slopes differ)
            const double dB = std::fabs(b - c.st.B_prev);
            if (k == 0 || dB > 1.0e-3 * p.Bs) {
                max_jac_err = std::max(max_jac_err, checkJacobianFD(c, lam));
            }
            c.commit(lam);
        }
        // Check interior points explicitly after reversals on both ascending and descending branches
        const double revs[] = {0.5 * p.Bs, -0.3 * p.Bs, 0.7 * p.Bs, -0.8 * p.Bs};
        for (double br : revs) {
            c.commit(br * NA);
            const double test_offs[] = {0.02, 0.08, 0.25, -0.02, -0.08, -0.25};
            for (double off : test_offs) {
                const double bt = br + off * p.Bs;
                max_jac_err = std::max(max_jac_err, checkJacobianFD(c, bt * NA));
            }
        }
        // Check anhysteretic limit Hc = 0
        ChanParams pa = p;
        pa.Hc = 0.0;
        pa.a_override = core.a_eff;
        ChanCore ca{};
        ca.configure(pa);
        for (double bf : {-1.8, -0.9, -0.3, 0.0, 0.3, 0.9, 1.8}) {
            max_jac_err = std::max(max_jac_err, checkJacobianFD(ca, bf * p.Bs * NA));
        }
    }

    // 1b. M1: Extreme |B| = 1e200 overflow guard & non-finite (NaN / +/-Inf) input safety.
    int extreme_ok = 1;
    {
        ChanCore ce{};
        ce.configure(p);
        for (double b_big : {1.0e200, -1.0e200}) {
            double h_v = 0.0, dh_v = 0.0;
            ce.evalH(b_big, h_v, dh_v);
            if (!std::isfinite(h_v) || !std::isfinite(dh_v) || !(dh_v > 0.0)) extreme_ok = 0;
            // Slope in extreme saturation must approach 1 / mu0
            if (std::fabs(dh_v - 1.0 / ChanCore::kMu0) / (1.0 / ChanCore::kMu0) > 1.0e-6) extreme_ok = 0;
            double i_v = 0.0, di_v = 0.0;
            ce.eval(b_big * NA, i_v, di_v);
            if (!std::isfinite(i_v) || !std::isfinite(di_v) || !(di_v > 0.0)) extreme_ok = 0;
        }
        // Commit a known state, then probe NaN / +Inf / -Inf
        const double lam_ref = 0.25 * p.Bs * NA;
        ce.commit(lam_ref);
        const auto st_before = ce.st;
        const double non_fin[] = {
            std::numeric_limits<double>::quiet_NaN(),
            std::numeric_limits<double>::infinity(),
            -std::numeric_limits<double>::infinity(),
        };
        for (double bad : non_fin) {
            double h_v = 123.0, dh_v = -1.0, i_v = 123.0, di_v = -1.0;
            ce.evalH(bad, h_v, dh_v);
            if (!std::isfinite(h_v) || !std::isfinite(dh_v) || !(dh_v > 0.0)) extreme_ok = 0;
            ce.eval(bad, i_v, di_v);
            if (!std::isfinite(i_v) || !std::isfinite(di_v) || !(di_v > 0.0)) extreme_ok = 0;
            ce.commit(bad);
            if (ce.st.B_prev != st_before.B_prev || ce.st.dir != st_before.dir ||
                ce.st.h_prev != st_before.h_prev || ce.st.x_prev != st_before.x_prev) {
                extreme_ok = 0;
            }
        }
    }

    // 1c. M2: C++ ChanCore::isValid() and configure(invalid) preservation tests.
    int config_valid_ok = 1;
    {
        auto reject = [](const ChanParams& q) { return !ChanCore::isValid(q); };
        ChanParams q = p; q.Bs = 0.40; q.Br = 0.45; if (!reject(q)) config_valid_ok = 0; // Bs < Br
        q = p; q.Bs = 0.45; q.Br = 0.45; if (!reject(q)) config_valid_ok = 0;            // Bs == Br
        q = p; q.Bs = std::numeric_limits<double>::quiet_NaN(); if (!reject(q)) config_valid_ok = 0;
        q = p; q.Hc = -0.1; if (!reject(q)) config_valid_ok = 0;
        q = p; q.k_minor = 0.0; if (!reject(q)) config_valid_ok = 0;
        q = p; q.k_minor = -5.0; if (!reject(q)) config_valid_ok = 0;

        // Accepted edge configs: (Hc=0, Br=0) and (Lg=0)
        ChanParams q_anh = p; q_anh.Hc = 0.0; q_anh.Br = 0.0;
        if (!ChanCore::isValid(q_anh)) config_valid_ok = 0;
        ChanParams q_ng = p; q_ng.Lg = 0.0;
        if (!ChanCore::isValid(q_ng)) config_valid_ok = 0;

        // Failed configure() must preserve prior valid params and state
        ChanCore cc{};
        cc.configure(p);
        cc.commit(0.3 * p.Bs * NA);
        const auto saved_st = cc.st;
        const auto saved_p = cc.p;
        const double saved_a = cc.a_eff;
        ChanParams bad_p = p;
        bad_p.Bs = 0.1;
        if (cc.configure(bad_p)) config_valid_ok = 0;
        if (cc.p.Bs != saved_p.Bs || cc.a_eff != saved_a ||
            cc.st.B_prev != saved_st.B_prev || cc.st.dir != saved_st.dir ||
            cc.st.h_prev != saved_st.h_prev || cc.st.x_prev != saved_st.x_prev) {
            config_valid_ok = 0;
        }
    }

    // 2. Major loop area (passive: oint H dB > 0)
    double major_area = 0.0;
    {
        ChanParams pc = p;
        pc.Lg = 0.0;
        ChanCore cc{};
        cc.configure(pc);
        const double h_peak = 60.0 * p.Hc;
        const double b_peak = cc.bLowerMajor(h_peak);
        const int total = 1600;
        std::vector<double> Hs, Bs;
        Hs.reserve(total + 1);
        Bs.reserve(total + 1);
        for (int cyc = 0; cyc < 2; ++cyc) {
            if (cyc == 1) { Hs.clear(); Bs.clear(); }
            for (int s = 0; s <= total; ++s) {
                const double b = b_peak * std::sin(2.0 * kPi * s / total);
                double h = 0.0, dh = 0.0;
                cc.evalH(b, h, dh);
                cc.commit(b * NA);
                if (cyc == 1) { Hs.push_back(h); Bs.push_back(b); }
            }
        }
        major_area = loopArea(Hs, Bs);
    }

    // 3. Minor loop area, strict major-loop containment, and reversal continuity
    double minor_area = 0.0;
    double minor_max_viol = 0.0;
    double reversal_cont_err = 0.0;
    {
        ChanCore cc{};
        cc.configure(p);
        const double b_peak = 0.35 * p.Bs;
        const int spc = 256;
        std::vector<double> Hs, Bs;
        Hs.reserve(spc + 1);
        Bs.reserve(spc + 1);
        for (int cyc = 0; cyc < 20; ++cyc) {
            if (cyc == 19) { Hs.clear(); Bs.clear(); }
            for (int s = 0; s <= spc; ++s) {
                const double b = b_peak * std::sin(2.0 * kPi * s / spc);
                double h = 0.0, dh = 0.0;
                cc.evalH(b, h, dh);
                cc.commit(b * NA);
                const double b_core = b - ChanCore::kMu0 * h;
                const double h_hi = cc.hAscMajorFromBCore(b_core);
                const double h_lo = cc.hDescMajorFromBCore(b_core);
                if (h > h_hi) minor_max_viol = std::max(minor_max_viol, h - h_hi);
                if (h < h_lo) minor_max_viol = std::max(minor_max_viol, h_lo - h);
                if (cyc == 19) { Hs.push_back(h); Bs.push_back(b); }
            }
        }
        minor_area = loopArea(Hs, Bs);

        // Reversal continuity: measure true C^0 jump at last committed B_prev
        // by comparing extrapolated left/right limits H(b_rev + eps) - dh_up*eps vs H(b_rev - eps) + dh_dn*eps.
        const double b_rev = cc.st.B_prev;
        const double eps = 1.0e-10 * p.Bs;
        double h_up = 0.0, h_dn = 0.0, dh_up = 0.0, dh_dn = 0.0;
        cc.evalH(b_rev + eps, h_up, dh_up);
        cc.evalH(b_rev - eps, h_dn, dh_dn);
        reversal_cont_err = std::fabs((h_up - dh_up * eps) - (h_dn + dh_dn * eps));
    }

    // 4. Zero DC ratcheting over 120 symmetric cycles
    double dc_ratchet = 0.0;
    {
        ChanCore cc{};
        cc.configure(p);
        const double b_peak = 0.55 * p.Bs;
        const int spc = 256;
        double mean_20 = 0.0, mean_120 = 0.0;
        double peak_20 = 0.0, peak_120 = 0.0;
        for (int cyc = 1; cyc <= 120; ++cyc) {
            double sum_i = 0.0;
            double max_i = 0.0;
            for (int s = 0; s < spc; ++s) {
                const double b = b_peak * std::sin(2.0 * kPi * s / spc);
                const double lam = b * NA;
                double iv = 0.0, di = 0.0;
                cc.eval(lam, iv, di);
                cc.commit(lam);
                sum_i += iv;
                max_i = std::max(max_i, std::fabs(iv));
            }
            if (cyc == 20) { mean_20 = sum_i / spc; peak_20 = max_i; }
            if (cyc == 120) { mean_120 = sum_i / spc; peak_120 = max_i; }
        }
        dc_ratchet = std::max(std::fabs(mean_120 - mean_20), std::fabs(peak_120 - peak_20));
    }

    // 5. Anhysteretic limit (Hc = 0)
    double anhyst_area = 0.0;
    {
        ChanParams pa = p;
        pa.Hc = 0.0;
        pa.a_override = core.a_eff;
        ChanCore ca{};
        ca.configure(pa);
        const int spc = 256;
        std::vector<double> Hs, Bs;
        Hs.reserve(spc + 1);
        Bs.reserve(spc + 1);
        for (int s = 0; s <= spc; ++s) {
            const double b = 0.6 * p.Bs * std::sin(2.0 * kPi * s / spc);
            double h = 0.0, dh = 0.0;
            ca.evalH(b, h, dh);
            ca.commit(b * NA);
            Hs.push_back(h);
            Bs.push_back(b);
        }
        anhyst_area = std::fabs(loopArea(Hs, Bs));
    }

    // 6. Pure eval() & reset() check + 0 RT heap allocation check
    int eval_pure_ok = 1;
    int reset_ok = 1;
    uint64_t rt_allocs = 0;
    {
        ChanCore c1{}, c2{};
        c1.configure(p);
        c2.configure(p);
        double i_check = 0.0, di_check = 0.0;
        c1.eval(0.0, i_check, di_check);
        if (i_check != 0.0) reset_ok = 0;

        g_rt_allocs.store(0, std::memory_order_relaxed);
        g_count_allocs.store(true, std::memory_order_relaxed);
        for (int k = 0; k < 100000; ++k) {
            const double b = 0.5 * p.Bs * std::sin(2.0 * kPi * k / 128.0);
            const double lam = b * NA;
            double i1 = 0.0, d1 = 0.0, i2 = 0.0, d2 = 0.0, tmpi = 0.0, tmpd = 0.0;
            c1.eval(lam, i1, d1);
            c1.commit(lam);

            // Wild Newton probes before evaluating c2
            c2.eval(+0.95 * p.Bs * NA, tmpi, tmpd);
            c2.eval(-0.95 * p.Bs * NA, tmpi, tmpd);
            c2.eval(0.0, tmpi, tmpd);
            c2.eval(lam, i2, d2);
            c2.commit(lam);

            if (i1 != i2 || d1 != d2) eval_pure_ok = 0;
        }
        g_count_allocs.store(false, std::memory_order_relaxed);
        rt_allocs = g_rt_allocs.load(std::memory_order_relaxed);

        // Verify reset() restores exact virgin state
        c1.reset();
        c2.reset();
        c1.eval(0.0, i_check, di_check);
        if (i_check != 0.0) reset_ok = 0;
        double a1 = 0.0, a2 = 0.0, da = 0.0;
        c1.eval(0.25 * p.Bs * NA, a1, da);
        c1.commit(0.25 * p.Bs * NA);
        c2.eval(0.25 * p.Bs * NA, a2, da);
        c2.commit(0.25 * p.Bs * NA);
        if (a1 != a2) reset_ok = 0;
    }

    const bool pass =
        (rt_allocs == 0) &&
        (max_jac_err < 1.0e-6) &&
        (virgin_jac_err < 1.0e-6) &&
        (extreme_ok == 1) &&
        (config_valid_ok == 1) &&
        (major_area > 0.0) &&
        (minor_area > 0.0) &&
        (minor_max_viol <= 1.0e-12) &&
        (reversal_cont_err < 1.0e-12) &&
        (dc_ratchet < 1.0e-12) &&
        (anhyst_area < 1.0e-15) &&
        (eval_pure_ok == 1) &&
        (reset_ok == 1);

    std::printf(
        "{\"ok\":%s,\"rt_allocs\":%llu,\"jacobian_max_rel_err\":%.6e,"
        "\"virgin_jacobian_max_rel_err\":%.6e,\"extreme_ok\":%d,\"config_valid_ok\":%d,"
        "\"major_loop_area\":%.6e,\"minor_loop_area\":%.6e,"
        "\"minor_max_major_violation\":%.6e,\"reversal_continuity_err\":%.6e,"
        "\"dc_ratchet_120_cycles\":%.6e,\"anhyst_loop_area\":%.6e,"
        "\"eval_pure_ok\":%d,\"reset_ok\":%d}\n",
        pass ? "true" : "false",
        static_cast<unsigned long long>(rt_allocs),
        max_jac_err, virgin_jac_err, extreme_ok, config_valid_ok,
        major_area, minor_area,
        minor_max_viol, reversal_cont_err,
        dc_ratchet, anhyst_area,
        eval_pure_ok, reset_ok);
    return pass ? 0 : 1;
}

int runDumpWave() {
    using gmk_rd::ChanCore;
    using gmk_rd::ChanParams;
    ChanParams p = ChanCore::sowterLineParams();
    ChanCore core{};
    if (!core.configure(p)) return 1;
    const double NA = p.N * p.A;
    constexpr int kN = 512;
    for (int k = 0; k < kN; ++k) {
        const double env = 0.25 + 0.70 * std::sin(kPi * k / static_cast<double>(kN - 1));
        const double b = env * p.Bs * std::sin(2.0 * kPi * 6.0 * k / static_cast<double>(kN));
        const double lam = b * NA;
        double i_val = 0.0, di_dlam = 0.0;
        core.eval(lam, i_val, di_dlam);
        core.commit(lam);
        std::printf("%.17g,%.17g,%.17g\n", lam, i_val, di_dlam);
    }
    return 0;
}

int runBench() {
    using gmk_rd::ChanCore;
    using gmk_rd::ChanParams;
    using Clock = std::chrono::steady_clock;

    constexpr int kTrials = 7;
    constexpr int kSamples = 200000;

    ChanParams p = ChanCore::sowterLineParams();
    const double NA = p.N * p.A;
    std::vector<double> lams(kSamples);
    for (int k = 0; k < kSamples; ++k) {
        const double env = 0.35 + 0.55 * std::sin(2.0 * kPi * k / 1600.0);
        lams[k] = env * p.Bs * NA * std::sin(2.0 * kPi * k / 128.0);
    }

    std::vector<double> chan_ns;
    std::vector<double> base_ns;
    chan_ns.reserve(kTrials);
    base_ns.reserve(kTrials);
    volatile double sink = 0.0;

    ChanCore chan{};
    chan.configure(p);
    baseline_kind2::CoreKind2 base{};

    auto benchChan = [&]() -> double {
        chan.reset();
        double acc = 0.0;
        const auto t0 = Clock::now();
        for (int k = 0; k < kSamples; ++k) {
            double i_v = 0.0, g_v = 0.0;
            chan.eval(lams[k], i_v, g_v);
            chan.commit(lams[k]);
            acc += i_v + g_v * 1.0e-6;
        }
        const auto t1 = Clock::now();
        sink += acc;
        return std::chrono::duration<double, std::nano>(t1 - t0).count() / static_cast<double>(kSamples);
    };

    auto benchBase = [&]() -> double {
        base.l_hist = 0.0;
        double acc = 0.0;
        const auto t0 = Clock::now();
        for (int k = 0; k < kSamples; ++k) {
            double i_v = 0.0, g_v = 0.0;
            base.eval(lams[k], i_v, g_v);
            base.commit(lams[k]);
            acc += i_v + g_v * 1.0e-6;
        }
        const auto t1 = Clock::now();
        sink += acc;
        return std::chrono::duration<double, std::nano>(t1 - t0).count() / static_cast<double>(kSamples);
    };

    // Warmup
    (void)benchChan();
    (void)benchBase();

    // Interleaved ABABAB... trials
    for (int t = 0; t < kTrials; ++t) {
        if ((t & 1) == 0) {
            base_ns.push_back(benchBase());
            chan_ns.push_back(benchChan());
        } else {
            chan_ns.push_back(benchChan());
            base_ns.push_back(benchBase());
        }
    }

    const double base_med = medianOf(base_ns);
    const double base_iqr = iqrOf(base_ns);
    const double chan_med = medianOf(chan_ns);
    const double chan_iqr = iqrOf(chan_ns);
    const double ratio = chan_med / base_med;

    std::printf(
        "{\"trials\":%d,\"samples_per_trial\":%d,"
        "\"baseline_median_ns\":%.3f,\"baseline_iqr_ns\":%.3f,"
        "\"chan_median_ns\":%.3f,\"chan_iqr_ns\":%.3f,"
        "\"ratio_chan_over_baseline\":%.3f,\"sink\":%.6e}\n",
        kTrials, kSamples,
        base_med, base_iqr,
        chan_med, chan_iqr,
        ratio, static_cast<double>(sink));
    return 0;
}

} // namespace

int main(int argc, char** argv) {
    std::string mode = "verify";
    for (int i = 1; i < argc; ++i) {
        const std::string arg(argv[i]);
        if (arg.rfind("--mode=", 0) == 0) {
            mode = arg.substr(7);
        }
    }
    if (mode == "verify") return runVerify();
    if (mode == "dump_wave") return runDumpWave();
    if (mode == "bench") return runBench();
    std::fprintf(stderr, "Unknown mode: %s\n", mode.c_str());
    return 2;
}
