// mosfet_dk_extreme_bench.cpp — W13-T2 extreme-double & rt_allocs=0 guard bench (C++17).

#include "mosfet_dk_extreme_guards.hpp"

#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <new>

namespace {

std::atomic<bool> g_rt_tracking{false};
std::atomic<std::size_t> g_rt_allocs{0};

} // namespace

void* operator new(std::size_t sz) {
    if (g_rt_tracking.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    void* p = std::malloc(sz ? sz : 1);
    if (!p) throw std::bad_alloc();
    return p;
}

void* operator new[](std::size_t sz) {
    if (g_rt_tracking.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    void* p = std::malloc(sz ? sz : 1);
    if (!p) throw std::bad_alloc();
    return p;
}

void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }

namespace {

using namespace gmk_w13_mosfet;

struct CheckStats {
    int passed = 0;
    int total = 0;
    int non_finite = 0;
    bool ok() const noexcept { return passed == total && non_finite == 0; }
};

bool approxEq(double a, double b, double rtol = 1e-12, double atol = 1e-15) noexcept {
    if (!std::isfinite(a) || !std::isfinite(b)) return false;
    return std::fabs(a - b) <= (atol + rtol * std::max(std::fabs(a), std::fabs(b)));
}

CheckStats testKpW(int mutate_id) {
    CheckStats st;
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const double inf = std::numeric_limits<double>::infinity();
    const double dmax = std::numeric_limits<double>::max();

    auto check = [&](double kp, double w, double l, double expect, bool exact, double rtol = 1e-9) {
        ++st.total;
        const double got = kp_w_guard(kp, w, l, mutate_id);
        if (!std::isfinite(got)) {
            ++st.non_finite;
            return;
        }
        if (got < 0.0) return;
        if (exact ? approxEq(got, expect, rtol, 0.0) : (got == expect)) {
            ++st.passed;
        }
    };

    // Nominal & representable extreme-scaling cases (where naive w/l or kp*w overflows).
    check(2e-5, 10e-6, 1e-6, 2e-4, true);
    check(1e-200, 1e308, 1e-10, 1e118, true);
    check(1e200, 1e200, 1e200, 1e200, true);
    check(1e308, 1e-315, 1e-315, 1e308, true);
    // 1e-315 is subnormal (~27.6 bits significand -> ~1.52e-9 relative rounding error).
    check(1e-315, 1e308, 1.0, 1e-7, true, 1e-8);

    // Invalid / overflow / non-positive vectors must fail closed to 0.0.
    check(dmax, dmax, 1.0, 0.0, false);
    check(1e308, 1e308, 1e-308, 0.0, false);
    check(-1.0, 1.0, 1.0, 0.0, false);
    check(1.0, -0.0, 1.0, 0.0, false);
    check(1.0, 1.0, 0.0, 0.0, false);
    check(qnan, 1.0, 1.0, 0.0, false);
    check(inf, 1.0, 1.0, 0.0, false);
    check(1.0, -inf, 1.0, 0.0, false);
    return st;
}

CheckStats testPnjlim(int mutate_id) {
    CheckStats st;
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const double inf = std::numeric_limits<double>::infinity();
    const double dmax = std::numeric_limits<double>::max();

    // Nominal SPICE3 parity (vold > 0).
    {
        ++st.total;
        const double vnew = 1.0, vold = 0.5, vt = kVt27, vcrit = 0.6;
        const double got = pnjlim(vnew, vold, vt, vcrit, mutate_id);
        const double exp = vold + vt * std::log(1.0 + (vnew - vold) / vt);
        if (!std::isfinite(got)) ++st.non_finite;
        else if (approxEq(got, exp, 1e-12, 1e-15)) ++st.passed;
    }
    // Nominal passthrough when below vcrit.
    {
        ++st.total;
        const double got = pnjlim(0.2, 0.1, kVt27, 0.6, mutate_id);
        if (!std::isfinite(got)) ++st.non_finite;
        else if (approxEq(got, 0.2)) ++st.passed;
    }
    // Residual s13c bug: vt=1e308 overflows two_vt, MUST clamp vnew=1e308 > vcrit to vcrit.
    {
        ++st.total;
        const double got = pnjlim(1e308, 0.0, 1e308, 0.6, mutate_id);
        if (!std::isfinite(got)) ++st.non_finite;
        else if (approxEq(got, 0.6)) ++st.passed;
    }

    struct Vec { double vn, vo, vt, vc; };
    const Vec vecs[] = {
        {1e308, -1e308, kVt27, 0.6},
        {dmax, 0.0, 1e-315, 0.6},
        {-dmax, dmax, kVt27, 0.6},
        {1e-315, -1e-315, 1e-315, 0.6},
        {0.0, -0.0, kVt27, 0.6},
        {qnan, 0.5, kVt27, 0.6},
        {0.5, qnan, kVt27, 0.6},
        {0.5, 0.5, qnan, 0.6},
        {0.5, 0.5, -1.0, 0.6},
        {inf, 0.0, kVt27, 0.6},
        {-inf, 0.0, kVt27, 0.6},
        {1.0, 0.5, inf, 0.6},
    };
    for (const auto& v : vecs) {
        ++st.total;
        const double got = pnjlim(v.vn, v.vo, v.vt, v.vc, mutate_id);
        if (!std::isfinite(got)) ++st.non_finite;
        else ++st.passed;
    }
    return st;
}

CheckStats testEval4Term(int mutate_id) {
    CheckStats st;
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const double inf = std::numeric_limits<double>::infinity();
    const double dmax = std::numeric_limits<double>::max();

    auto allFinite = [](const Mosfet4TermEval& ev) noexcept {
        for (int r = 0; r < 4; ++r) {
            if (!std::isfinite(ev.i[r])) return false;
            for (int c = 0; c < 4; ++c) {
                if (!std::isfinite(ev.J[r][c])) return false;
            }
        }
        return true;
    };

    MosfetParams nmos;
    nmos.kp = 1e-3; nmos.w = 10.0; nmos.l = 1.0; nmos.vto = 1.0;
    nmos.lambda = 0.02; nmos.is_bd = 1e-14; nmos.gamma = 0.4; nmos.phi = 0.35;
    nmos.n_sub = 1.5; nmos.pol = 1.0;

    // Nominal saturation + KCL conservation.
    {
        ++st.total;
        const auto ev = eval4Term(nmos, 5.0, 3.0, 0.0, 0.0, mutate_id);
        const double kcl = ev.i[0] + ev.i[1] + ev.i[2] + ev.i[3];
        if (!allFinite(ev)) ++st.non_finite;
        else if (ev.core.id_ch > 0.0 && std::fabs(kcl) < 1e-12) ++st.passed;
    }
    // Nominal PMOS symmetry.
    {
        ++st.total;
        MosfetParams pmos = nmos;
        pmos.pol = -1.0; pmos.vto = -1.0;
        const auto ev = eval4Term(pmos, -5.0, -3.0, 0.0, 0.0, mutate_id);
        const double kcl = ev.i[0] + ev.i[1] + ev.i[2] + ev.i[3];
        if (!allFinite(ev)) ++st.non_finite;
        else if (ev.core.id_ch > 0.0 && ev.i[0] < 0.0 && std::fabs(kcl) < 1e-12) ++st.passed;
    }
    // Extreme terminal voltages & subnormals.
    const double vals[] = {1e308, -1e308, dmax, -dmax, 1e-315, -1e-315, 0.0, -0.0, inf, -inf, qnan};
    for (double x : vals) {
        ++st.total;
        const auto ev = eval4Term(nmos, x, 2.0, -x, 0.0, mutate_id);
        if (!allFinite(ev)) ++st.non_finite;
        else ++st.passed;
    }
    // Extreme gmin overflow guard (2.0 * gmin overflows).
    {
        ++st.total;
        MosfetParams pg = nmos;
        pg.gmin = dmax;
        const auto ev = eval4Term(pg, 1.0, 2.0, 0.0, 0.0, mutate_id);
        if (!allFinite(ev)) ++st.non_finite;
        else ++st.passed;
    }
    // Extreme representable kp/w scaling inside eval4Term.
    {
        ++st.total;
        MosfetParams px = nmos;
        px.kp = 1e-200; px.w = 1e308; px.l = 1e-10; px.lambda = 0.0; px.is_bd = 0.0;
        const auto ev = eval4Term(px, 5.0, 3.0, 0.0, 0.0, mutate_id);
        if (!allFinite(ev)) ++st.non_finite;
        else ++st.passed;
    }
    return st;
}

CheckStats testCapCompanion(int mutate_id) {
    CheckStats st;
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const double inf = std::numeric_limits<double>::infinity();
    const double dmax = std::numeric_limits<double>::max();

    // Nominal Trapezoidal & BackwardEuler checks.
    {
        ++st.total;
        CapCompanion cap;
        cap.prepare(1e-9, 48000.0, 0, 1, CapMethod::Trapezoidal);
        cap.resetDC(2.0);
        const double ic0 = cap.current(2.0);
        cap.commit(2.5, mutate_id);
        if (!std::isfinite(ic0) || !std::isfinite(cap.hist)) ++st.non_finite;
        else if (approxEq(ic0, 0.0, 1e-12, 1e-15)) ++st.passed;
    }
    {
        ++st.total;
        CapCompanion cap;
        cap.prepare(1e-9, 48000.0, 0, 1, CapMethod::BackwardEuler);
        cap.resetDC(2.0);
        cap.commit(3.0, mutate_id);
        if (!std::isfinite(cap.hist)) ++st.non_finite;
        else if (approxEq(cap.hist, 48000.0 * 1e-9 * 3.0)) ++st.passed;
    }
    // Extreme vectors must never poison hist/current with NaN/Inf.
    const double extremes[] = {1e308, -1e308, dmax, -dmax, 1e-315, -1e-315, 0.0, -0.0, inf, -inf, qnan};
    for (double x : extremes) {
        ++st.total;
        CapCompanion cap;
        cap.prepare(1.0, 1.0, 0, 1, CapMethod::Trapezoidal);
        cap.resetDC(x);
        const double ic = cap.current(x);
        cap.commit(x, mutate_id);
        double J[4] = {};
        double rhs[2] = {};
        cap.stamp(J, rhs, 2);
        const bool ok = std::isfinite(cap.hist) && std::isfinite(ic) &&
                        std::isfinite(J[0]) && std::isfinite(rhs[0]);
        if (!ok) ++st.non_finite;
        else ++st.passed;
    }
    // Prepare overflow guard.
    {
        ++st.total;
        CapCompanion cap;
        cap.prepare(1e308, 1e308, 0, 1, CapMethod::Trapezoidal);
        if (!std::isfinite(cap.c) || !std::isfinite(cap.geq) || !std::isfinite(cap.hist)) {
            ++st.non_finite;
        } else if (cap.geq == 0.0 && cap.c == 0.0) {
            ++st.passed;
        }
    }
    return st;
}

std::size_t runRtAllocLoop(int mutate_id) {
    MosfetParams p;
    p.kp = 1e-3; p.w = 10.0; p.l = 1.0; p.vto = 1.0; p.lambda = 0.02;
    p.is_bd = 1e-14; p.gamma = 0.4; p.phi = 0.35; p.n_sub = 1.5;
    CapCompanion cap;
    cap.prepare(1e-9, 48000.0, 0, 1, CapMethod::Trapezoidal);
    cap.resetDC(0.0);

    volatile double sink = 0.0;
    double J[4] = {};
    double rhs[2] = {};
    g_rt_allocs.store(0, std::memory_order_relaxed);
    g_rt_tracking.store(true, std::memory_order_relaxed);

    for (int i = 0; i < 10000; ++i) {
        const double v = 0.001 * static_cast<double>(i % 5000);
        const double b = kp_w_guard(p.kp, p.w, p.l, mutate_id);
        const double vl = pnjlim(v, 0.5 * v, kVt27, 0.6, mutate_id);
        const auto ev = eval4Term(p, v, 0.5 * v, 0.0, -0.1 * v, mutate_id);
        cap.commit(v, mutate_id);
        cap.stamp(J, rhs, 2);
        sink += b + vl + ev.i[0] + cap.current(v);
    }

    g_rt_tracking.store(false, std::memory_order_relaxed);
    (void)sink;
    return g_rt_allocs.load(std::memory_order_relaxed);
}

} // namespace

int main(int argc, char** argv) {
    bool as_json = false;
    int mutate_id = 0;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--json") == 0) {
            as_json = true;
        } else if (std::strncmp(argv[i], "--mutate=", 9) == 0) {
            mutate_id = std::atoi(argv[i] + 9);
        }
    }

    const CheckStats s_ev = testEval4Term(mutate_id);
    const CheckStats s_pj = testPnjlim(mutate_id);
    const CheckStats s_kp = testKpW(mutate_id);
    const CheckStats s_cp = testCapCompanion(mutate_id);
    const std::size_t rt_allocs = runRtAllocLoop(mutate_id);

    const bool ok = s_ev.ok() && s_pj.ok() && s_kp.ok() && s_cp.ok() && (rt_allocs == 0);

    if (as_json) {
        std::printf(
            "{\n"
            "  \"ok\": %s,\n"
            "  \"mutate_id\": %d,\n"
            "  \"rt_allocs\": %zu,\n"
            "  \"eval4Term\": {\"ok\": %s, \"passed\": %d, \"total\": %d, \"non_finite\": %d},\n"
            "  \"pnjlim\": {\"ok\": %s, \"passed\": %d, \"total\": %d, \"non_finite\": %d},\n"
            "  \"kp_w_guard\": {\"ok\": %s, \"passed\": %d, \"total\": %d, \"non_finite\": %d},\n"
            "  \"CapCompanion\": {\"ok\": %s, \"passed\": %d, \"total\": %d, \"non_finite\": %d}\n"
            "}\n",
            ok ? "true" : "false",
            mutate_id,
            rt_allocs,
            s_ev.ok() ? "true" : "false", s_ev.passed, s_ev.total, s_ev.non_finite,
            s_pj.ok() ? "true" : "false", s_pj.passed, s_pj.total, s_pj.non_finite,
            s_kp.ok() ? "true" : "false", s_kp.passed, s_kp.total, s_kp.non_finite,
            s_cp.ok() ? "true" : "false", s_cp.passed, s_cp.total, s_cp.non_finite);
    } else {
        std::printf(
            "ok=%d mutate=%d rt_allocs=%zu eval4Term=%d/%d pnjlim=%d/%d kp_w=%d/%d cap=%d/%d\n",
            ok ? 1 : 0, mutate_id, rt_allocs,
            s_ev.passed, s_ev.total,
            s_pj.passed, s_pj.total,
            s_kp.passed, s_kp.total,
            s_cp.passed, s_cp.total);
    }
    return ok ? 0 : 1;
}
