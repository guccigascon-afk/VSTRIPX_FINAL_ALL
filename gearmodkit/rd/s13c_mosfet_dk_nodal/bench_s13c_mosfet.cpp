// bench_s13c_mosfet.cpp — Gate 1/2/3 verification, waveform null, and interleaved A/B CPU benchmark
// for S13c enhanced Level-1 MOSFET nodal DK kernel vs baseline gmk_dk_runtime.h kind==11.

#define GMK_DEV_MASK (1u << 11)
#include "gmk_dk_runtime.h"
#include "mosfet_dk_nodal.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <new>
#include <string>
#include <vector>

// Global RT allocation counter (active only while g_count_allocs == true).
static bool g_count_allocs = false;
static std::size_t g_alloc_count = 0;

__attribute__((noinline)) void* operator new(std::size_t sz) {
    if (g_count_allocs) ++g_alloc_count;
    void* p = std::malloc(sz ? sz : 1);
    if (!p) throw std::bad_alloc();
    return p;
}
__attribute__((noinline)) void operator delete(void* p) noexcept { std::free(p); }
__attribute__((noinline)) void operator delete(void* p, std::size_t) noexcept { std::free(p); }
__attribute__((noinline)) void* operator new[](std::size_t sz) {
    if (g_count_allocs) ++g_alloc_count;
    void* p = std::malloc(sz ? sz : 1);
    if (!p) throw std::bad_alloc();
    return p;
}
__attribute__((noinline)) void operator delete[](void* p) noexcept { std::free(p); }
__attribute__((noinline)) void operator delete[](void* p, std::size_t) noexcept { std::free(p); }

namespace {

constexpr double kPi = 3.14159265358979323846;

// Fixed-size stack-only Gaussian elimination with partial pivoting (0 heap allocs).
template <int N>
bool solveLinear(double A[N][N], const double b[N], double x[N]) noexcept {
    double M[N][N + 1];
    for (int r = 0; r < N; ++r) {
        for (int c = 0; c < N; ++c) M[r][c] = A[r][c];
        M[r][N] = b[r];
    }
    for (int k = 0; k < N; ++k) {
        int piv = k;
        double best = std::fabs(M[k][k]);
        for (int r = k + 1; r < N; ++r) {
            const double v = std::fabs(M[r][k]);
            if (v > best) { best = v; piv = r; }
        }
        if (best < 1e-30 || !std::isfinite(best)) return false;
        if (piv != k) {
            for (int c = k; c <= N; ++c) std::swap(M[k][c], M[piv][c]);
        }
        const double diag = M[k][k];
        for (int r = k + 1; r < N; ++r) {
            const double f = M[r][k] / diag;
            M[r][k] = 0.0;
            for (int c = k + 1; c <= N; ++c) M[r][c] -= f * M[k][c];
        }
    }
    for (int r = N - 1; r >= 0; --r) {
        double acc = M[r][N];
        for (int c = r + 1; c < N; ++c) acc -= M[r][c] * x[c];
        x[r] = acc / M[r][r];
    }
    return true;
}

double relErr(double ana, double fd) noexcept {
    const double denom = std::max({std::fabs(ana), std::fabs(fd), 1e-12});
    return std::fabs(ana - fd) / denom;
}

double checkIntrinsicFD(const gmk_s13c::MosfetParams& p,
                        double vds, double vgs, double vsb, double vbd,
                        double h_ch = 1e-6, double h_bd = 1e-7) noexcept {
    const auto e0 = gmk_s13c::evalIntrinsic(p, vds, vgs, vsb, vbd);
    const auto ep_ds = gmk_s13c::evalIntrinsic(p, vds + h_ch, vgs, vsb, vbd);
    const auto em_ds = gmk_s13c::evalIntrinsic(p, vds - h_ch, vgs, vsb, vbd);
    const double fd_gds = (ep_ds.id_ch - em_ds.id_ch) / (2.0 * h_ch);

    const auto ep_gs = gmk_s13c::evalIntrinsic(p, vds, vgs + h_ch, vsb, vbd);
    const auto em_gs = gmk_s13c::evalIntrinsic(p, vds, vgs - h_ch, vsb, vbd);
    const double fd_gm = (ep_gs.id_ch - em_gs.id_ch) / (2.0 * h_ch);

    const auto ep_sb = gmk_s13c::evalIntrinsic(p, vds, vgs, vsb + h_ch, vbd);
    const auto em_sb = gmk_s13c::evalIntrinsic(p, vds, vgs, vsb - h_ch, vbd);
    const double fd_gmb = -(ep_sb.id_ch - em_sb.id_ch) / (2.0 * h_ch);

    const auto ep_bd = gmk_s13c::evalIntrinsic(p, vds, vgs, vsb, vbd + h_bd);
    const auto em_bd = gmk_s13c::evalIntrinsic(p, vds, vgs, vsb, vbd - h_bd);
    const double fd_gbd = -(ep_bd.i_bd - em_bd.i_bd) / (2.0 * h_bd);

    return std::max({
        relErr(e0.gds, fd_gds),
        relErr(e0.gm, fd_gm),
        relErr(e0.gmb, fd_gmb),
        relErr(e0.g_bd, fd_gbd),
    });
}

double check4TermFD(const gmk_s13c::MosfetParams& p,
                    double vD, double vG, double vS, double vB,
                    double h = 1e-6) noexcept {
    const double v[4] = {vD, vG, vS, vB};
    const auto ev0 = gmk_s13c::eval4Term(p, v[0], v[1], v[2], v[3]);
    double max_err = 0.0;
    for (int col = 0; col < 4; ++col) {
        double vp[4] = {v[0], v[1], v[2], v[3]};
        double vm[4] = {v[0], v[1], v[2], v[3]};
        vp[col] += h;
        vm[col] -= h;
        const auto ep = gmk_s13c::eval4Term(p, vp[0], vp[1], vp[2], vp[3]);
        const auto em = gmk_s13c::eval4Term(p, vm[0], vm[1], vm[2], vm[3]);
        for (int row = 0; row < 4; ++row) {
            const double fd = (ep.i[row] - em.i[row]) / (2.0 * h);
            const double ana = ev0.J[row][col];
            const double fd_noise = 2.220446049250313e-16 * std::fabs(ev0.i[row]) / h;
            if (std::max(std::fabs(ana), std::fabs(fd)) < 1e3 * fd_noise) continue;
            max_err = std::max(max_err, relErr(ana, fd));
        }
    }
    return max_err;
}

// ================================================================
// Stack-allocated nodal DK solver mirroring mosfet_dk_nodal.py
// ================================================================
template <int N, int N_VSRC, int N_MOS>
struct StackCircuit {
    struct Res { int a, b; double R; };
    struct Vsrc { int node; double Rser; };
    struct Mos { gmk_s13c::MosfetParams p; int nodes[4]; gmk_s13c::MosfetCapBank caps; };

    int n_res = 0;
    Res res[8] = {};
    Vsrc vsrc[N_VSRC] = {};
    Mos mos[N_MOS] = {};
    bool has_caps = false;

    void prepareCaps(double fs, gmk_s13c::CapMethod m = gmk_s13c::CapMethod::Trapezoidal) noexcept {
        has_caps = false;
        for (int i = 0; i < N_MOS; ++i) {
            mos[i].caps.prepare(mos[i].p, fs, mos[i].nodes[0], mos[i].nodes[1], mos[i].nodes[2], mos[i].nodes[3], m);
            if (mos[i].p.cgso > 0.0 || mos[i].p.cgdo > 0.0 || mos[i].p.cbd > 0.0 || mos[i].p.cbs > 0.0) {
                has_caps = true;
            }
        }
    }

    void resetCapsDC(const double x[N]) noexcept {
        for (int i = 0; i < N_MOS; ++i) mos[i].caps.resetDC(x, N);
    }

    void commitCaps(const double x[N]) noexcept {
        for (int i = 0; i < N_MOS; ++i) mos[i].caps.commit(x, N);
    }

    void assembleLinear(const double v_vals[N_VSRC], bool use_caps,
                        double G[N * N], double rhs[N]) const noexcept {
        std::fill(G, G + N * N, 0.0);
        std::fill(rhs, rhs + N, 0.0);
        for (int i = 0; i < n_res; ++i) {
            gmk_s13c::stampResistor(G, N, res[i].a, res[i].b, res[i].R);
        }
        for (int i = 0; i < N_VSRC; ++i) {
            const double g = 1.0 / vsrc[i].Rser;
            G[vsrc[i].node * N + vsrc[i].node] += g;
            rhs[vsrc[i].node] += g * v_vals[i];
        }
        if (use_caps) {
            for (int i = 0; i < N_MOS; ++i) mos[i].caps.stamp(G, rhs, N);
        }
    }

    void evalNL(const double x[N], double F[N], double J[N * N]) const noexcept {
        std::fill(F, F + N, 0.0);
        std::fill(J, J + N * N, 0.0);
        for (int i = 0; i < N_MOS; ++i) {
            gmk_s13c::stampMosfet4Term(mos[i].p, mos[i].nodes, x, F, J, N);
        }
    }

    bool solveStep(double x[N], const double v_vals[N_VSRC], bool use_caps,
                   double tol = 1e-12, int max_iter = 100) const noexcept {
        double G_lin[N * N];
        double rhs_lin[N];
        assembleLinear(v_vals, use_caps, G_lin, rhs_lin);

        double F_nl[N];
        double J_nl[N * N];
        double J[N][N];
        double dx[N];
        double negF[N];
        double x_cand[N];
        double x_try[N];
        double F_try[N];
        double J_dummy[N * N];

        for (int it = 0; it < max_iter; ++it) {
            evalNL(x, F_nl, J_nl);
            double maxF = 0.0;
            double r0_sq = 0.0;
            for (int r = 0; r < N; ++r) {
                double acc = -rhs_lin[r] + F_nl[r];
                for (int c = 0; c < N; ++c) acc += G_lin[r * N + c] * x[c];
                negF[r] = -acc;
                maxF = std::max(maxF, std::fabs(acc));
                r0_sq += acc * acc;
                for (int c = 0; c < N; ++c) J[r][c] = G_lin[r * N + c] + J_nl[r * N + c];
            }
            if (maxF < tol) return true;
            if (!solveLinear<N>(J, negF, dx)) return false;

            double maxDx = 0.0;
            for (int r = 0; r < N; ++r) {
                x_cand[r] = x[r] + dx[r];
                maxDx = std::max(maxDx, std::fabs(dx[r]));
            }
            // Body-diode pnjlim
            for (int i = 0; i < N_MOS; ++i) {
                const auto& p = mos[i].p;
                if (!(p.is_bd > 0.0)) continue;
                const double pol = p.effectivePol();
                const int nD = mos[i].nodes[0];
                const int nB = mos[i].nodes[3];
                const double vDo = (nD >= 0) ? x[nD] : 0.0;
                const double vBo = (nB >= 0) ? x[nB] : 0.0;
                const double vDn = (nD >= 0) ? x_cand[nD] : 0.0;
                const double vBn = (nB >= 0) ? x_cand[nB] : 0.0;
                const double vbd_o = pol * (vBo - vDo);
                const double vbd_n = pol * (vBn - vDn);
                const double vbd_l = gmk_s13c::limitBodyDiodeVoltage(p, vbd_n, vbd_o);
                if (vbd_l != vbd_n && nD >= 0) {
                    x_cand[nD] -= pol * (vbd_l - vbd_n);
                }
            }

            const double r0 = std::sqrt(r0_sq);
            double alpha = 1.0;
            bool accepted = false;
            while (alpha > 1e-4) {
                for (int r = 0; r < N; ++r) x_try[r] = x[r] + alpha * (x_cand[r] - x[r]);
                evalNL(x_try, F_try, J_dummy);
                double r1_sq = 0.0;
                for (int r = 0; r < N; ++r) {
                    double acc = -rhs_lin[r] + F_try[r];
                    for (int c = 0; c < N; ++c) acc += G_lin[r * N + c] * x_try[c];
                    r1_sq += acc * acc;
                }
                const double r1 = std::sqrt(r1_sq);
                if (std::isfinite(r1) && (r1 < r0 || r1 < 1e-9)) {
                    for (int r = 0; r < N; ++r) x[r] = x_try[r];
                    accepted = true;
                    break;
                }
                alpha *= 0.5;
            }
            if (!accepted) {
                for (int r = 0; r < N; ++r) x[r] = x_cand[r];
            }
            if (maxDx < tol) return true;
        }
        return false;
    }

    void solveDC(double x[N], const double v_vals[N_VSRC]) const noexcept {
        std::fill(x, x + N, 0.0);
        if (solveStep(x, v_vals, false, 1e-12, 120)) return;
        std::fill(x, x + N, 0.0);
        const double steps[5] = {0.1, 0.25, 0.5, 0.75, 1.0};
        double vs[N_VSRC];
        for (double s : steps) {
            for (int i = 0; i < N_VSRC; ++i) vs[i] = s * v_vals[i];
            solveStep(x, vs, false, 1e-12, 120);
        }
    }
};

// Circuit builders (exact match to mosfet_dk_nodal.py)
auto makeNmosCS(double fs, bool smooth_cap_bench = false) {
    StackCircuit<4, 2, 1> ckt;
    auto p = gmk_s13c::MosfetParams::fromSpiceCard(
        1.2e-3, 100e-6, 10e-6, 2.0, 0.015,
        1e-14, 1.0, 1.5, 0.8,
        0.0, 0.6, smooth_cap_bench ? 1.5 : 0.0,
        30e-6, 12e-6, smooth_cap_bench ? 200e-12 : 0.0, smooth_cap_bench ? 200e-12 : 0.0,
        1.0);
    ckt.vsrc[0] = {0, 1000.0};
    ckt.vsrc[1] = {1, 470.0};
    ckt.n_res = 2;
    ckt.res[0] = {1, 2, p.rd};
    ckt.res[1] = {3, -1, p.rs};
    ckt.mos[0].p = p;
    ckt.mos[0].nodes[0] = 2; ckt.mos[0].nodes[1] = 0; ckt.mos[0].nodes[2] = 3; ckt.mos[0].nodes[3] = 3;
    ckt.prepareCaps(fs, gmk_s13c::CapMethod::Trapezoidal);
    return ckt;
}

auto makePmosCS(double fs) {
    StackCircuit<5, 2, 1> ckt;
    auto p = gmk_s13c::MosfetParams::fromSpiceCard(
        1.5e-3, 100e-6, 10e-6, -2.0, 0.02,
        1e-14, 1.0, 2.0, 1.0,
        0.0, 0.6, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0);
    ckt.vsrc[0] = {0, 1000.0};
    ckt.vsrc[1] = {3, 1e-3};
    ckt.n_res = 3;
    ckt.res[0] = {1, -1, 470.0};
    ckt.res[1] = {1, 2, p.rd};
    ckt.res[2] = {3, 4, p.rs};
    ckt.mos[0].p = p;
    ckt.mos[0].nodes[0] = 2; ckt.mos[0].nodes[1] = 0; ckt.mos[0].nodes[2] = 4; ckt.mos[0].nodes[3] = 4;
    ckt.prepareCaps(fs, gmk_s13c::CapMethod::Trapezoidal);
    return ckt;
}

auto makePushPull(double fs, bool smooth_cap = false) {
    StackCircuit<4, 3, 2> ckt;
    auto pn = gmk_s13c::MosfetParams::fromSpiceCard(
        2.0e-3, 100e-6, 10e-6, 2.0, 0.01, 1e-14, 1.0, 0.0, 0.0,
        0.0, 0.6, smooth_cap ? 1.5 : 0.0,
        smooth_cap ? 20e-6 : 0.0, smooth_cap ? 10e-6 : 0.0,
        smooth_cap ? 100e-12 : 0.0, smooth_cap ? 100e-12 : 0.0, 1.0);
    auto pp = gmk_s13c::MosfetParams::fromSpiceCard(
        2.0e-3, 100e-6, 10e-6, -2.0, 0.01, 1e-14, 1.0, 0.0, 0.0,
        0.0, 0.6, smooth_cap ? 1.5 : 0.0,
        smooth_cap ? 20e-6 : 0.0, smooth_cap ? 10e-6 : 0.0,
        smooth_cap ? 100e-12 : 0.0, smooth_cap ? 100e-12 : 0.0, -1.0);
    ckt.vsrc[0] = {0, 100.0};
    ckt.vsrc[1] = {2, 1e-3};
    ckt.vsrc[2] = {3, 1e-3};
    ckt.n_res = 1;
    ckt.res[0] = {1, -1, 100.0};
    ckt.mos[0].p = pn;
    ckt.mos[0].nodes[0] = 2; ckt.mos[0].nodes[1] = 0; ckt.mos[0].nodes[2] = 1; ckt.mos[0].nodes[3] = 1;
    ckt.mos[1].p = pp;
    ckt.mos[1].nodes[0] = 3; ckt.mos[1].nodes[1] = 0; ckt.mos[1].nodes[2] = 1; ckt.mos[1].nodes[3] = 1;
    ckt.prepareCaps(fs, gmk_s13c::CapMethod::Trapezoidal);
    return ckt;
}

auto makeNegVdsBodyDiode(double fs) {
    StackCircuit<3, 1, 1> ckt;
    auto p = gmk_s13c::MosfetParams::fromSpiceCard(
        5.0e-3, 100e-6, 10e-6, 2.0, 0.01,
        1e-12, 1.0, 1.0, 0.5,
        0.0, 0.6, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0);
    ckt.vsrc[0] = {0, 100.0};
    ckt.n_res = 2;
    ckt.res[0] = {0, 1, p.rd};
    ckt.res[1] = {2, -1, p.rs};
    ckt.mos[0].p = p;
    ckt.mos[0].nodes[0] = 1; ckt.mos[0].nodes[1] = -1; ckt.mos[0].nodes[2] = 2; ckt.mos[0].nodes[3] = -1;
    ckt.prepareCaps(fs, gmk_s13c::CapMethod::Trapezoidal);
    return ckt;
}

// Baseline gmk_dk_runtime.h kind==11 configs for interleaved A/B benchmark.
gmkdk::Config makeBaselineCSConfig() {
    gmkdk::Config cfg;
    cfg.name = "baseline_nmos_cs";
    cfg.M = 2; cfg.ns = 0; cfg.nv = 2; cfg.npotgroups = 0;
    cfg.G0 = {{0, 0, 1.0 / 1000.0}, {1, 1, 1.0 / 470.0}};
    cfg.bu = {{0, 0, 1.0 / 1000.0}};
    cfg.bdc = {{0, 0, 2.8 / 1000.0}, {1, 0, 12.0 / 470.0}};
    cfg.d = {{1, 0, 1.0}};
    cfg.Nv = {{0, 1, 1.0}, {1, 0, 1.0}};
    cfg.Ni = {{1, 0, 1.0}, {0, 1, 1.0}};
    gmkdk::Dev d;
    d.kind = 11; d.k = 0;
    std::fill(d.p, d.p + 20, 0.0);
    d.p[0] = 1.2e-2; d.p[1] = 2.0; d.p[2] = 0.015; d.p[3] = 1e-14; d.p[4] = 1.0;
    cfg.dev.push_back(d);
    return cfg;
}

gmkdk::Config makeBaselinePushPullConfig() {
    gmkdk::Config cfg;
    cfg.name = "baseline_push_pull";
    cfg.M = 4; cfg.ns = 0; cfg.nv = 4; cfg.npotgroups = 0;
    cfg.G0 = {{0, 0, 1.0 / 100.0}, {1, 1, 1.0 / 100.0}, {2, 2, 1000.0}, {3, 3, 1000.0}};
    cfg.bu = {{0, 0, 1.0 / 100.0}};
    cfg.bdc = {{2, 0, 12.0 * 1000.0}, {3, 0, -12.0 * 1000.0}};
    cfg.d = {{1, 0, 1.0}};
    // NMOS (k=0): D=2, G=0, S=1, pol=+1
    // PMOS (k=2): D=3, G=0, S=1, pol=-1 (unsigned VTO=+2.0 for legacy baseline!)
    cfg.Nv = {
        {0, 2, 1.0}, {0, 1, -1.0},
        {1, 0, 1.0}, {1, 1, -1.0},
        {2, 3, -1.0}, {2, 1, 1.0},
        {3, 0, -1.0}, {3, 1, 1.0},
    };
    cfg.Ni = {
        {2, 0, 1.0}, {1, 0, -1.0},
        {0, 1, 1.0}, {1, 1, -1.0},
        {3, 2, -1.0}, {1, 2, 1.0},
        {0, 3, -1.0}, {1, 3, 1.0},
    };
    gmkdk::Dev dn;
    dn.kind = 11; dn.k = 0;
    std::fill(dn.p, dn.p + 20, 0.0);
    dn.p[0] = 2.0e-2; dn.p[1] = 2.0; dn.p[2] = 0.01; dn.p[3] = 1e-14; dn.p[4] = 1.0;
    gmkdk::Dev dp;
    dp.kind = 11; dp.k = 2;
    std::fill(dp.p, dp.p + 20, 0.0);
    dp.p[0] = 2.0e-2; dp.p[1] = 2.0; dp.p[2] = 0.01; dp.p[3] = 1e-14; dp.p[4] = 1.0;
    cfg.dev.push_back(dn);
    cfg.dev.push_back(dp);
    return cfg;
}

int runVerify() {
    double max_jac = 0.0;
    gmk_s13c::MosfetParams pn;
    pn.kp = 1.2e-3; pn.w = 100e-6; pn.l = 10e-6; pn.vto = 2.0; pn.lambda = 0.02;
    pn.is_bd = 0.0; pn.n_bd = 1.0; pn.pol = 1.0;

    // 1. Cutoff
    const auto e_cut = gmk_s13c::evalIntrinsic(pn, 5.0, 0.5, 0.0, -5.0);
    const bool ok_cut = (e_cut.region == gmk_s13c::MosRegion::Cutoff) && (e_cut.id_ch == 0.0);
    max_jac = std::max(max_jac, checkIntrinsicFD(pn, 5.0, 0.5, 0.0, -5.0));

    // 2. Triode
    const auto e_tri = gmk_s13c::evalIntrinsic(pn, 0.5, 4.0, 0.0, -0.5);
    const bool ok_tri = (e_tri.region == gmk_s13c::MosRegion::Triode) && (e_tri.id_ch > 0.0);
    max_jac = std::max(max_jac, checkIntrinsicFD(pn, 0.5, 4.0, 0.0, -0.5));

    // 3. Saturation
    const auto e_sat = gmk_s13c::evalIntrinsic(pn, 5.0, 3.5, 0.0, -5.0);
    const bool ok_sat = (e_sat.region == gmk_s13c::MosRegion::Saturation) && (e_sat.id_ch > 0.0);
    max_jac = std::max(max_jac, checkIntrinsicFD(pn, 5.0, 3.5, 0.0, -5.0));

    // 4. Reverse triode
    const auto e_rtri = gmk_s13c::evalIntrinsic(pn, -0.4, 3.5, 0.0, 0.4);
    const bool ok_rtri = (e_rtri.region == gmk_s13c::MosRegion::ReverseTriode) && (e_rtri.id_ch < 0.0);
    max_jac = std::max(max_jac, checkIntrinsicFD(pn, -0.4, 3.5, 0.0, 0.4));

    // 5. Reverse saturation
    const auto e_rsat = gmk_s13c::evalIntrinsic(pn, -4.0, 0.0, 0.0, 4.0);
    const bool ok_rsat = (e_rsat.region == gmk_s13c::MosRegion::ReverseSaturation) && (e_rsat.id_ch < 0.0);
    max_jac = std::max(max_jac, checkIntrinsicFD(pn, -4.0, 0.0, 0.0, 4.0));

    // 6. Body diode forward
    auto pbd = pn;
    pbd.is_bd = 1e-12;
    pbd.n_bd = 1.05;
    const auto e_bd = gmk_s13c::evalIntrinsic(pbd, -0.75, 0.0, 0.0, 0.75);
    const bool ok_bd = (e_bd.i_bd < -1e-4) && (e_bd.g_bd > 1e-3);
    max_jac = std::max(max_jac, checkIntrinsicFD(pbd, -0.75, 0.0, 0.0, 0.75));
    max_jac = std::max(max_jac, check4TermFD(pbd, -0.75, 0.0, 0.0, 0.0, 1e-6));

    // 7. Body effect (vsb > 0, vsb < 0, and reverse mode)
    auto pbe = pn;
    pbe.gamma = 0.5;
    pbe.phi = 0.3; // 2*phi = 0.6
    const double j_be1 = checkIntrinsicFD(pbe, 5.0, 4.0, 2.0, -5.0);
    const double j_be2 = checkIntrinsicFD(pbe, 5.0, 4.0, -0.3, -5.0);
    const double j_be3 = checkIntrinsicFD(pbe, -3.5, 1.5, 1.0, 3.5);
    const double j_be4 = check4TermFD(pbe, 5.0, 4.0, 2.0, 0.0);
    const double expected_vth = 2.0 + 0.5 * (std::sqrt(0.6 + 2.0) - std::sqrt(0.6));
    const auto e_be = gmk_s13c::evalIntrinsic(pbe, 5.0, 4.0, 2.0, -5.0);
    const bool ok_be = (std::fabs(e_be.vth_eff - expected_vth) < 1e-12) &&
                       (e_be.gmb > 0.0) &&
                       (std::max({j_be1, j_be2, j_be3, j_be4}) < 1e-5);
    max_jac = std::max({max_jac, j_be1, j_be2, j_be3, j_be4});

    // 8. Smooth subthreshold (forward, triode, reverse)
    auto psub = pn;
    psub.n_sub = 1.5;
    double j_sub = 0.0;
    for (double dv = -0.3; dv <= 0.3001; dv += 0.05) {
        j_sub = std::max(j_sub, checkIntrinsicFD(psub, 3.0, psub.vto + dv, 0.0, -3.0));
        j_sub = std::max(j_sub, checkIntrinsicFD(psub, 0.05, psub.vto + dv, 0.0, -0.05));
        j_sub = std::max(j_sub, checkIntrinsicFD(psub, -3.0, dv, 0.0, 3.0));
    }
    const auto e_sub_l = gmk_s13c::evalIntrinsic(psub, 3.0, psub.vto - 1e-12, 0.0, -3.0);
    const auto e_sub_r = gmk_s13c::evalIntrinsic(psub, 3.0, psub.vto + 1e-12, 0.0, -3.0);
    const double subth_kink_gm_jump = std::fabs(e_sub_r.gm - e_sub_l.gm);
    const bool ok_sub = (j_sub < 1e-5) && (subth_kink_gm_jump < 1e-9);
    max_jac = std::max(max_jac, j_sub);

    // 9. PMOS polarity (ngspice signed VTO = -2.0)
    auto pp = gmk_s13c::MosfetParams::fromSpiceCard(
        1.5e-3, 100e-6, 10e-6, -2.0, 0.02, 1e-14, 1.0, 0.0, 0.0, 0.0, 0.6, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0);
    const auto ep = gmk_s13c::eval4Term(pp, 0.0, 9.0, 12.0, 12.0);
    const double expected_id_p = -0.5 * 0.015 * (3.0 - 2.0) * (3.0 - 2.0) * (1.0 + 0.02 * 12.0)
                                 - pp.gmin * 12.0 + pp.is_bd;
    const double j_pmos = check4TermFD(pp, 0.0, 9.0, 12.0, 12.0);
    const bool ok_pmos = (std::fabs(ep.i[0] - expected_id_p) < 1e-12) && (ep.i[0] < -1e-3) && (j_pmos < 1e-5);
    max_jac = std::max(max_jac, j_pmos);

    // Pinch-off continuity (vgst = vds +/- 1e-14)
    const double eps = 1e-14;
    const auto e_po_l = gmk_s13c::evalIntrinsic(pn, 1.5, 3.5 - eps, 0.0, -1.5);
    const auto e_po_r = gmk_s13c::evalIntrinsic(pn, 1.5, 3.5 + eps, 0.0, -1.5);
    const double po_id_jump = std::fabs(e_po_r.id_ch - e_po_l.id_ch);
    const double po_gm_jump = std::fabs(e_po_r.gm - e_po_l.gm);
    const double po_gds_jump = std::fabs(e_po_r.gds - e_po_l.gds);

    // vds = 0 continuity (with smooth subthreshold)
    const auto e_z_l = gmk_s13c::evalIntrinsic(psub, -1e-14, 2.5, 0.5, 1e-14);
    const auto e_z_r = gmk_s13c::evalIntrinsic(psub, +1e-14, 2.5, 0.5, -1e-14);
    const double z_id_jump = std::fabs(e_z_r.id_ch - e_z_l.id_ch);
    const double z_gds_jump = std::fabs(e_z_r.gds - e_z_l.gds);

    // IS_BD == 0 disabled cleanly
    const auto e_no_bd = gmk_s13c::evalIntrinsic(pn, -10.0, 0.0, 0.0, 10.0);
    const double is_bd_zero_leak = std::fabs(e_no_bd.i_bd) + std::fabs(e_no_bd.g_bd);

    // CapCompanion Trapezoidal & Backward Euler check
    gmk_s13c::CapCompanion c_trap, c_be;
    c_trap.prepare(1e-9, 48000.0, 0, -1, gmk_s13c::CapMethod::Trapezoidal);
    c_trap.resetDC(2.0);
    const bool ok_trap_dc = (std::fabs(c_trap.current(2.0)) < 1e-18);
    const double i_t0 = c_trap.current(3.0);
    c_trap.commit(3.0);
    const double i_t1 = c_trap.current(3.0);
    const bool ok_trap = ok_trap_dc && (std::fabs(i_t0 - 2.0 * 48000.0 * 1e-9) < 1e-15) && (std::fabs(i_t1 + i_t0) < 1e-15);

    c_be.prepare(1e-9, 48000.0, 0, -1, gmk_s13c::CapMethod::BackwardEuler);
    c_be.resetDC(2.0);
    const bool ok_be_dc = (std::fabs(c_be.current(2.0)) < 1e-18);
    const double i_b0 = c_be.current(3.0);
    c_be.commit(3.0);
    const double i_b1 = c_be.current(3.0);
    const bool ok_cap_be = ok_be_dc && (std::fabs(i_b0 - 48000.0 * 1e-9) < 1e-15) && (std::fabs(i_b1) < 1e-18);

    // RT allocation check on hot path
    auto ckt_rt = makeNmosCS(192000.0, true);
    double x_rt[4] = {2.8, 6.0, 6.0, 0.1};
    double v_rt[2] = {2.8, 12.0};
    ckt_rt.solveDC(x_rt, v_rt);
    ckt_rt.resetCapsDC(x_rt);
    g_alloc_count = 0;
    g_count_allocs = true;
    for (int i = 0; i < 256; ++i) {
        v_rt[0] = 2.8 + 0.1 * std::sin(2.0 * kPi * 1000.0 * i / 192000.0);
        ckt_rt.solveStep(x_rt, v_rt, true, 1e-12, 40);
        ckt_rt.commitCaps(x_rt);
    }
    g_count_allocs = false;
    const std::size_t rt_allocs = g_alloc_count;

    const bool verify_pass =
        ok_cut && ok_tri && ok_sat && ok_rtri && ok_rsat && ok_bd && ok_be && ok_sub && ok_pmos &&
        (max_jac < 1e-5) &&
        (po_id_jump < 1e-12) && (po_gm_jump < 1e-12) && (po_gds_jump < 1e-12) &&
        (z_id_jump < 1e-12) && (z_gds_jump < 1e-12) &&
        (subth_kink_gm_jump < 1e-9) &&
        (is_bd_zero_leak == 0.0) &&
        (rt_allocs == 0) &&
        ok_trap && ok_cap_be;

    std::cout << std::setprecision(16)
              << "{"
              << "\"verify_pass\":" << (verify_pass ? "true" : "false") << ","
              << "\"max_jac_rel_err\":" << max_jac << ","
              << "\"regions_covered\":{"
              << "\"cutoff\":" << (ok_cut ? "true" : "false") << ","
              << "\"triode\":" << (ok_tri ? "true" : "false") << ","
              << "\"saturation\":" << (ok_sat ? "true" : "false") << ","
              << "\"reverse_triode\":" << (ok_rtri ? "true" : "false") << ","
              << "\"reverse_saturation\":" << (ok_rsat ? "true" : "false") << ","
              << "\"body_diode_forward\":" << (ok_bd ? "true" : "false") << ","
              << "\"body_effect\":" << (ok_be ? "true" : "false") << ","
              << "\"smooth_subthreshold\":" << (ok_sub ? "true" : "false") << ","
              << "\"pmos\":" << (ok_pmos ? "true" : "false")
              << "},"
              << "\"pinchoff_id_jump\":" << po_id_jump << ","
              << "\"pinchoff_gm_jump\":" << po_gm_jump << ","
              << "\"pinchoff_gds_jump\":" << po_gds_jump << ","
              << "\"vds0_id_jump\":" << z_id_jump << ","
              << "\"vds0_gds_jump\":" << z_gds_jump << ","
              << "\"subth_kink_gm_jump\":" << subth_kink_gm_jump << ","
              << "\"is_bd_zero_leak\":" << is_bd_zero_leak << ","
              << "\"rt_allocs\":" << rt_allocs << ","
              << "\"cap_trap_ok\":" << (ok_trap ? "true" : "false") << ","
              << "\"cap_be_ok\":" << (ok_cap_be ? "true" : "false")
              << "}\n";

    return verify_pass ? 0 : 1;
}

template <typename Ckt, int NV>
void emitWave(const char* name, Ckt& ckt, const double v_dc[NV], int out_node,
              double amp, double freq, double fs, int n_samples, bool comma) {
    constexpr int N = sizeof(decltype(ckt.mos[0].p)) ? 0 : 0; // unused
    (void)N;
    double x[8] = {};
    ckt.solveDC(x, v_dc);
    ckt.resetCapsDC(x);
    std::cout << (comma ? "," : "") << "\"" << name << "\":[";
    double v[NV];
    for (int i = 0; i < n_samples; ++i) {
        const double t = static_cast<double>(i) / fs;
        for (int k = 0; k < NV; ++k) v[k] = v_dc[k];
        v[0] = v_dc[0] + amp * std::sin(2.0 * kPi * freq * t);
        ckt.solveStep(x, v, ckt.has_caps, 1e-12, 100);
        ckt.commitCaps(x);
        std::cout << (i ? "," : "") << std::setprecision(17) << x[out_node];
    }
    std::cout << "]";
}

int runWaveforms() {
    std::cout << "{";
    {
        auto ckt = makeNmosCS(384000.0, false);
        const double vdc[2] = {2.8, 12.0};
        emitWave<decltype(ckt), 2>("nmos_cs", ckt, vdc, 1, 0.1, 1000.0, 384000.0, 768, false);
    }
    {
        auto ckt = makePmosCS(192000.0);
        const double vdc[2] = {9.2, 12.0};
        emitWave<decltype(ckt), 2>("pmos_cs", ckt, vdc, 1, 0.15, 1000.0, 192000.0, 384, true);
    }
    {
        auto ckt = makePushPull(192000.0, false);
        const double vdc[3] = {0.0, 12.0, -12.0};
        emitWave<decltype(ckt), 3>("push_pull", ckt, vdc, 1, 6.0, 1000.0, 192000.0, 384, true);
    }
    {
        auto ckt = makeNegVdsBodyDiode(192000.0);
        const double vdc[1] = {0.0};
        emitWave<decltype(ckt), 1>("neg_vds_body_diode", ckt, vdc, 0, -2.0, 1000.0, 192000.0, 384, true);
    }
    std::cout << "}\n";
    return 0;
}

double median(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    const size_t n = v.size();
    return (n % 2) ? v[n / 2] : 0.5 * (v[n / 2 - 1] + v[n / 2]);
}

template <typename FnBase, typename FnEnh>
void runInterleavedCase(const char* name, int trials, int n_samples,
                        FnBase&& runBase, FnEnh&& runEnh, bool comma) {
    // Warmup
    volatile double sink = 0.0;
    sink += runBase(2000);
    sink += runEnh(2000);

    std::vector<double> t_base(trials), t_enh(trials);
    for (int t = 0; t < trials; ++t) {
        if ((t % 2) == 0) {
            const auto a0 = std::chrono::steady_clock::now();
            sink += runBase(n_samples);
            const auto a1 = std::chrono::steady_clock::now();
            const auto b0 = std::chrono::steady_clock::now();
            sink += runEnh(n_samples);
            const auto b1 = std::chrono::steady_clock::now();
            t_base[t] = std::chrono::duration<double, std::nano>(a1 - a0).count() / n_samples;
            t_enh[t] = std::chrono::duration<double, std::nano>(b1 - b0).count() / n_samples;
        } else {
            const auto b0 = std::chrono::steady_clock::now();
            sink += runEnh(n_samples);
            const auto b1 = std::chrono::steady_clock::now();
            const auto a0 = std::chrono::steady_clock::now();
            sink += runBase(n_samples);
            const auto a1 = std::chrono::steady_clock::now();
            t_base[t] = std::chrono::duration<double, std::nano>(a1 - a0).count() / n_samples;
            t_enh[t] = std::chrono::duration<double, std::nano>(b1 - b0).count() / n_samples;
        }
    }
    const double mb = median(t_base);
    const double me = median(t_enh);
    std::cout << (comma ? "," : "") << "\"" << name << "\":{"
              << "\"baseline_ns_per_sample\":" << mb << ","
              << "\"enhanced_ns_per_sample\":" << me << ","
              << "\"ratio\":" << (me / mb) << ","
              << "\"sink\":" << static_cast<double>(sink) * 0.0 << "}";
}

int runBench() {
    constexpr int kTrials = 7;
    constexpr int kSamples = 20000;
    constexpr double kFs = 192000.0;

    // Pre-generate input buffer (shared across A/B)
    std::vector<double> sig(kSamples);
    for (int i = 0; i < kSamples; ++i) {
        sig[i] = std::sin(2.0 * kPi * 1000.0 * static_cast<double>(i) / kFs);
    }

    // Baseline models (gmk_dk_runtime.h kind==11)
    auto base_cs_cfg = makeBaselineCSConfig();
    gmkdk::Model base_cs;
    base_cs.prepare(base_cs_cfg, kFs, nullptr);

    auto base_pp_cfg = makeBaselinePushPullConfig();
    gmkdk::Model base_pp;
    base_pp.prepare(base_pp_cfg, kFs, nullptr);

    // Enhanced kernels (mosfet_dk_nodal.h)
    auto enh_cs_exact = makeNmosCS(kFs, false);
    enh_cs_exact.mos[0].p.cgso = 0.0; enh_cs_exact.mos[0].p.cgdo = 0.0;
    enh_cs_exact.prepareCaps(kFs);

    auto enh_cs_sc = makeNmosCS(kFs, true);
    auto enh_pp_exact = makePushPull(kFs, false);
    auto enh_pp_sc = makePushPull(kFs, true);

    std::cout << "{\"trials\":" << kTrials << ",\"samples_per_trial\":" << kSamples << ",\"cases\":{";

    // 1. cs_exact
    runInterleavedCase("cs_exact", kTrials, kSamples,
        [&](int n) {
            base_cs.resetToDC();
            double acc = 0.0;
            for (int i = 0; i < n; ++i) acc += base_cs.processSample(0.1 * sig[i]);
            return acc;
        },
        [&](int n) {
            double x[4] = {};
            const double vdc[2] = {2.8, 12.0};
            enh_cs_exact.solveDC(x, vdc);
            double acc = 0.0;
            double v[2] = {2.8, 12.0};
            for (int i = 0; i < n; ++i) {
                v[0] = 2.8 + 0.1 * sig[i];
                enh_cs_exact.solveStep(x, v, false, 1e-10, 40);
                acc += x[1];
            }
            return acc;
        }, false);

    // 2. cs_smooth_cap
    runInterleavedCase("cs_smooth_cap", kTrials, kSamples,
        [&](int n) {
            base_cs.resetToDC();
            double acc = 0.0;
            for (int i = 0; i < n; ++i) acc += base_cs.processSample(0.1 * sig[i]);
            return acc;
        },
        [&](int n) {
            double x[4] = {};
            const double vdc[2] = {2.8, 12.0};
            enh_cs_sc.solveDC(x, vdc);
            enh_cs_sc.resetCapsDC(x);
            double acc = 0.0;
            double v[2] = {2.8, 12.0};
            for (int i = 0; i < n; ++i) {
                v[0] = 2.8 + 0.1 * sig[i];
                enh_cs_sc.solveStep(x, v, true, 1e-10, 40);
                enh_cs_sc.commitCaps(x);
                acc += x[1];
            }
            return acc;
        }, true);

    // 3. pp_exact
    runInterleavedCase("pp_exact", kTrials, kSamples,
        [&](int n) {
            base_pp.resetToDC();
            double acc = 0.0;
            for (int i = 0; i < n; ++i) acc += base_pp.processSample(6.0 * sig[i]);
            return acc;
        },
        [&](int n) {
            double x[4] = {};
            const double vdc[3] = {0.0, 12.0, -12.0};
            enh_pp_exact.solveDC(x, vdc);
            double acc = 0.0;
            double v[3] = {0.0, 12.0, -12.0};
            for (int i = 0; i < n; ++i) {
                v[0] = 6.0 * sig[i];
                enh_pp_exact.solveStep(x, v, false, 1e-10, 40);
                acc += x[1];
            }
            return acc;
        }, true);

    // 4. pp_smooth_cap
    runInterleavedCase("pp_smooth_cap", kTrials, kSamples,
        [&](int n) {
            base_pp.resetToDC();
            double acc = 0.0;
            for (int i = 0; i < n; ++i) acc += base_pp.processSample(6.0 * sig[i]);
            return acc;
        },
        [&](int n) {
            double x[4] = {};
            const double vdc[3] = {0.0, 12.0, -12.0};
            enh_pp_sc.solveDC(x, vdc);
            enh_pp_sc.resetCapsDC(x);
            double acc = 0.0;
            double v[3] = {0.0, 12.0, -12.0};
            for (int i = 0; i < n; ++i) {
                v[0] = 6.0 * sig[i];
                enh_pp_sc.solveStep(x, v, true, 1e-10, 40);
                enh_pp_sc.commitCaps(x);
                acc += x[1];
            }
            return acc;
        }, true);

    std::cout << "}}\n";
    return 0;
}

} // namespace

int main(int argc, char** argv) {
    std::string mode = "verify";
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a.rfind("--mode=", 0) == 0) mode = a.substr(7);
    }
    if (mode == "verify") return runVerify();
    if (mode == "waveforms") return runWaveforms();
    if (mode == "bench") return runBench();
    std::cerr << "Unknown mode: " << mode << "\n";
    return 2;
}
