#pragma once
// S13a: Header-only C++17 RT-safe Block Schur-Complement Solver (nv <= 64, B in {32, 64})
// Aligns with gmkdk::Model (dk_rt/02_model_core.h & 04_model_newton.h) without modifying kit files.
//
// Equations (exact Schur complement around DC operating point v_dc, i_dc, J_i0):
//   v + K_m i(v) = p_in,   i(v) = i_dc + J_i0 (v - v_dc) + dx(v)
//   W_0 = I + K_m J_i0,    M_schur = W_0^-1 K_m
//   dvLin = B_v u + A_v (s - s_dc),   B_v = W_0^-1 P_u,   A_v = W_0^-1 P_U
//   dv = dvLin - M_schur dx
//   y  = y_dc + D_lin u + C_lin^T ds + Y_schur^T dx
//   s' = s_dc + B_lin u + A_lin ds + S_schur dx
//
// Supports mutation macros for Gate 3 adversarial verification:
//   -DMUTATE_SCHUR_SIGN            flip sign of M_schur * dx update
//   -DMUTATE_SKIP_INACTIVE_CHECK   skip inactive-port threshold & residual verification
//   -DMUTATE_WRONG_BLOCK_FALLBACK  suppress full-Newton fallback on divergence/overdrive

#include "gmk_dk_runtime.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <vector>

namespace gmkrd {

struct SchurBlockStats {
    long samples = 0;
    long blocks = 0;
    long linearBlocks = 0;       // na == 0 across entire block
    long activeBlocks = 0;       // 0 < na < nv reduced Schur path
    long fullBlocks = 0;         // na == nv straight to full Newton
    long fallbacks = 0;          // per-sample fallbacks to full Newton
    long inactiveCrossings = 0;  // inactive port crossed theta post-solve
    long residFailures = 0;      // post-solve residual >= 1e-8
    long nonFinite = 0;          // NaN/Inf encountered
    long fails = 0;              // full Newton failures
    long activePortSum = 0;      // sum of na across active-set samples
    long activePortSamples = 0;  // count of active-set samples
    long maxActivePorts = 0;     // max na observed
    long newtonIters = 0;        // Newton iterations (reduced + full)
    long evalCalls = 0;          // device-level eval calls
};

template <int BlockSize = 32>
class SchurBlockSolver {
    static_assert(BlockSize == 32 || BlockSize == 64, "BlockSize must be 32 or 64");

public:
    static constexpr int kBlockSize = BlockSize;
    static constexpr int kMaxActivePorts = 64;
    static constexpr int kMaxCore = 4;
    static constexpr double kDefaultResidualTol = 1e-8;
    static constexpr double kDefaultNewtonTol = GMK_DK_NEWTON_TOL;
    static constexpr double kDefaultStepTol = GMK_DK_STEP_TOL;

    const gmkdk::Config* cfg = nullptr;
    int M = 0, ns = 0, nv = 0, nr = 0;
    double fs = 0.0, K = 0.0;
    bool dcok = false;
    bool schurReady = false;
    SchurBlockStats stats{};

    void setTheta(double theta) noexcept {
        if (std::isfinite(theta) && theta >= 0.0) theta_ = theta;
    }
    double theta() const noexcept { return theta_; }
    void setResidualTol(double tol) noexcept {
        if (std::isfinite(tol) && tol > 0.0) residTol_ = tol;
    }
    double residualTol() const noexcept { return residTol_; }
    void setCheckInactiveNonlinear(bool on) noexcept { checkInactiveNl_ = on; }
    bool checkInactiveNonlinear() const noexcept { return checkInactiveNl_; }

    void resetStats() noexcept { stats = SchurBlockStats{}; }

    const std::vector<double>& ports() const noexcept { return v_; }
    const std::vector<double>& states() const noexcept { return s_; }
    double dcOutOffset() const noexcept { return ydc_; }
    bool supportsConfig() const noexcept { return supported_; }

    // Off-audio-thread setup: computes DC point, linear state-space, DC Schur
    // complement matrices, and preallocates all fixed working buffers so the
    // audio path performs 0 heap allocations.
    bool prepare(const gmkdk::Config& c, double sampleRate, const double* potx = nullptr) {
        resetInvalidState();
        stats = SchurBlockStats{};

        constexpr double kMaxCoeffMag = 1e150;
        auto finiteCoeff = [&](double x) noexcept {
            return std::isfinite(x) && std::fabs(x) < kMaxCoeffMag;
        };

        if (!c.stages.empty() || c.hasEc || c.nv < 0 || c.nv > kMaxActivePorts ||
            c.M <= 0 || c.ns < 0 || c.npotgroups < 0 ||
            !std::isfinite(sampleRate) || sampleRate < 1e-12 || sampleRate > 1e12 ||
            !std::isfinite(2.0 * sampleRate) ||
            !finiteCoeff(c.gshift) || !finiteCoeff(c.dcOutSubtract)) {
            return false;
        }
        for (const auto& t : c.G0) {
            if (t.r < 0 || t.r >= c.M || t.c < 0 || t.c >= c.M || !finiteCoeff(t.v)) return false;
        }
        for (const auto& t : c.U) {
            if (t.r < 0 || t.r >= c.M || t.c < 0 || t.c >= c.ns || !finiteCoeff(t.v)) return false;
        }
        for (const auto& t : c.Q) {
            if (t.r < 0 || t.r >= c.ns || t.c < 0 || t.c >= c.M || !finiteCoeff(t.v)) return false;
        }
        for (const auto& t : c.Nv) {
            if (t.r < 0 || t.r >= c.nv || t.c < 0 || t.c >= c.M || !finiteCoeff(t.v)) return false;
        }
        for (const auto& t : c.Ni) {
            if (t.r < 0 || t.r >= c.M || t.c < 0 || t.c >= c.nv || !finiteCoeff(t.v)) return false;
        }
        for (const auto& t : c.bu) {
            if (t.r < 0 || t.r >= c.M || !finiteCoeff(t.v)) return false;
        }
        for (const auto& t : c.bdc) {
            if (t.r < 0 || t.r >= c.M || !finiteCoeff(t.v)) return false;
        }
        for (const auto& t : c.d) {
            if (t.r < 0 || t.r >= c.M || !finiteCoeff(t.v)) return false;
        }
        for (const auto& p : c.pots) {
            if (p.group < 0 || p.group >= c.npotgroups ||
                p.a < -1 || p.a >= c.M || p.b < -1 || p.b >= c.M ||
                !std::isfinite(p.tot) || p.tot <= 0.0 || p.tot >= kMaxCoeffMag) {
                return false;
            }
        }
        for (int g = 0; g < c.npotgroups; ++g) {
            const double pv = potx ? potx[g] : (size_t(g) < c.pot0.size() ? c.pot0[size_t(g)] : 0.5);
            if (!std::isfinite(pv)) return false;
        }
        for (const auto& d : c.dev) {
            if (d.kind != 0 && d.kind != 1 && d.kind != 2 && d.kind != 3) {
                return false;
            }
            const int portSpan = (d.kind == 1 || d.kind == 3) ? 2 : 1;
            if (d.k < 0 || d.k + portSpan > c.nv) {
                return false;
            }
            const double* p = d.p;
            const double vt = gmkdk::VT;
            if (d.kind == 0) {
                if (!std::isfinite(p[0]) || p[0] < 1e-300 ||
                    !std::isfinite(p[1]) || p[1] <= 0.0 || !std::isfinite(1.0 / (p[1] * vt)) ||
                    !std::isfinite(p[3]) || !std::isfinite(p[4]) || !std::isfinite(p[5])) {
                    return false;
                }
                if (p[3] > 0.0) {
                    const double vb = (p[5] > 0.0 ? p[5] : p[1]) * vt;
                    if (!std::isfinite(vb) || vb <= 0.0 || !std::isfinite(1.0 / vb)) return false;
                }
            } else if (d.kind == 1) {
                if (!std::isfinite(p[0]) || p[0] < 1e-300 ||
                    !std::isfinite(p[1]) || p[1] <= 0.0 || !std::isfinite(1.0 / p[1]) ||
                    !std::isfinite(p[2]) || p[2] <= 0.0 || !std::isfinite(1.0 / p[2]) ||
                    !std::isfinite(p[3]) || p[3] <= 0.0 || !std::isfinite(1.0 / (p[3] * vt)) ||
                    !std::isfinite(p[4]) || p[4] <= 0.0 || !std::isfinite(1.0 / (p[4] * vt))) {
                    return false;
                }
                for (int j = 5; j <= 13; ++j) {
                    if (!std::isfinite(p[j])) return false;
                }
                if (p[9] != 0.0 && (!std::isfinite(p[10]) || p[10] <= 0.0 || !std::isfinite(1.0 / (p[10] * vt)))) return false;
                if (p[11] != 0.0 && (!std::isfinite(p[12]) || p[12] <= 0.0 || !std::isfinite(1.0 / (p[12] * vt)))) return false;
                if (p[17] > 0.0) {
                    if (!std::isfinite(p[17]) || !std::isfinite(p[18]) || p[18] <= 0.0 ||
                        !std::isfinite(1.0 / (p[18] * vt)) || !std::isfinite(p[19]) || p[19] < 1e-300) {
                        return false;
                    }
                }
            } else if (d.kind == 2) {
                if (!std::isfinite(p[0]) || p[0] <= 0.0 || !std::isfinite(1.0 / p[0]) ||
                    !std::isfinite(p[1]) || p[1] <= 0.0 || !std::isfinite(1.0 / p[1]) ||
                    !std::isfinite(p[2]) || !std::isfinite(p[3]) || !std::isfinite(p[4])) {
                    return false;
                }
            } else if (d.kind == 3) {
                if (!std::isfinite(p[0]) || !std::isfinite(p[1]) || !std::isfinite(p[2]) ||
                    !std::isfinite(p[3]) || p[3] < 1e-300 ||
                    !std::isfinite(p[4]) || p[4] <= 0.0 || !std::isfinite(1.0 / (p[4] * vt))) {
                    return false;
                }
            }
        }

        cfg = &c;
        fs = sampleRate;
        M = c.M;
        ns = c.ns;
        nv = c.nv;
        nr = 2 + ns + nv;
        supported_ = true;

        dev_ = c.dev;
        for (auto& d : dev_) {
            if (d.kind == 1) {
                const double* p = d.p;
                const double vt = gmkdk::VT;
                d.c[0] = 1.0 / (p[3] * vt);
                d.c[1] = 1.0 / (p[4] * vt);
                d.c[2] = p[9] != 0.0 ? 1.0 / (p[10] * vt) : 0.0;
                d.c[3] = p[11] != 0.0 ? 1.0 / (p[12] * vt) : 0.0;
                d.c[4] = 1.0 / p[1];
                d.c[5] = 1.0 / p[2];
                d.c[6] = p[5] != 0.0 ? 1.0 / p[5] : 0.0;
                d.c[7] = p[6] != 0.0 ? 1.0 / p[6] : 0.0;
                d.c[8] = p[7] != 0.0 ? 1.0 / p[7] : 0.0;
                d.c[9] = p[8] != 0.0 ? 1.0 / p[8] : 0.0;
                const double vb = p[18] * vt;
                d.c[10] = p[17] > 0.0 ? 1.0 / vb : 0.0;
                d.c[11] = p[17] > 0.0 ? 45.0 * vb - p[17] : -1e300;
                d.c[12] = p[17] > 0.0 ? vb * std::log(vb / (std::sqrt(2.0) * p[19])) : 0.0;
                for (int j = 0; j < 13; ++j) {
                    if (!std::isfinite(d.c[j])) { resetInvalidState(); return false; }
                }
            }
        }

        blk_.assign(size_t(nv), 0);
        bsz_.assign(size_t(nv), 1);
        portDev_.assign(size_t(nv), -1);
        for (int di = 0; di < int(dev_.size()); ++di) {
            const auto& d = dev_[size_t(di)];
            blk_[size_t(d.k)] = d.k;
            portDev_[size_t(d.k)] = di;
            if (d.kind == 1 || d.kind == 3) {
                blk_[size_t(d.k + 1)] = d.k;
                bsz_[size_t(d.k)] = bsz_[size_t(d.k + 1)] = 2;
                portDev_[size_t(d.k + 1)] = di;
            }
        }

        vcrit_.assign(size_t(nv), 0.0);
        curv_.assign(size_t(nv), 1e-3);
        invScale_.assign(size_t(nv), 1.0 / gmkdk::VT);
        coreIsLin_.assign(size_t(nv), 0);
        for (const auto& d : dev_) {
            const double* p = d.p;
            const int k = d.k;
            const double vt = gmkdk::VT;
            if (d.kind == 0) {
                const double vtd = p[1] * vt;
                vcrit_[size_t(k)] = vtd * std::log(vtd / (std::sqrt(2.0) * p[0]));
                curv_[size_t(k)] = 1.0 / vtd;
                if (p[3] > 0.0) curv_[size_t(k)] = std::max(curv_[size_t(k)], 1.0 / ((p[5] > 0.0 ? p[5] : p[1]) * vt));
            } else if (d.kind == 1) {
                for (int j = 0; j < 2; ++j) {
                    const double vtb = p[3 + j] * vt;
                    vcrit_[size_t(k + j)] = vtb * std::log(vtb / (std::sqrt(2.0) * p[0]));
                    curv_[size_t(k + j)] = 1.0 / vtb;
                }
                if (p[17] > 0.0) curv_[size_t(k)] = std::max(curv_[size_t(k)], 1.0 / (p[18] * vt));
                invScale_[size_t(k + 1)] = 0.0; // reverse-biased vbc until v > 0.3 V
            } else if (d.kind == 2) {
                curv_[size_t(k)] = 1.0 / p[0];
                invScale_[size_t(k)] = 0.0;
                coreIsLin_[size_t(k)] = 1;
            } else if (d.kind == 3) {
                const double vtj = p[4] * vt;
                const double vc = vtj * std::log(vtj / (std::sqrt(2.0) * p[3]));
                vcrit_[size_t(k)] = vc;
                vcrit_[size_t(k + 1)] = vc;
                curv_[size_t(k)] = curv_[size_t(k + 1)] = 1.0 / vtj;
            }
        }
        for (int q = 0; q < nv; ++q) {
            if (!std::isfinite(vcrit_[size_t(q)]) || !std::isfinite(curv_[size_t(q)]) ||
                !std::isfinite(invScale_[size_t(q)])) {
                resetInvalidState();
                return false;
            }
        }

        // System assembly buffers
        G_.assign(size_t(M) * size_t(M), 0.0);
        Cd_.assign(size_t(M) * size_t(M), 0.0);
        A_.assign(size_t(M) * size_t(M), 0.0);
        X_.assign(size_t(M) * size_t(nr), 0.0);
        piv_.assign(size_t(M), 0);
        eqr_.assign(size_t(M), 1.0);
        eqc_.assign(size_t(M), 1.0);
        refr_.assign(size_t(M), 0.0);
        refx_.assign(size_t(M), 0.0);
        Um_.assign(size_t(M) * size_t(ns), 0.0);
        Qm_.assign(size_t(ns) * size_t(M), 0.0);
        NvM_.assign(size_t(nv) * size_t(M), 0.0);
        NiM_.assign(size_t(M) * size_t(nv), 0.0);
        bu_.assign(size_t(M), 0.0);
        bdc_.assign(size_t(M), 0.0);
        dd_.assign(size_t(M), 0.0);

        for (const auto& t : c.U) Um_[size_t(t.r) * size_t(ns) + size_t(t.c)] += t.v;
        for (const auto& t : c.Q) Qm_[size_t(t.r) * size_t(M) + size_t(t.c)] += t.v;
        for (const auto& t : c.Nv) NvM_[size_t(t.r) * size_t(M) + size_t(t.c)] += t.v;
        for (const auto& t : c.Ni) NiM_[size_t(t.r) * size_t(nv) + size_t(t.c)] += t.v;
        for (const auto& t : c.bu) bu_[size_t(t.r)] += t.v;
        for (const auto& t : c.bdc) bdc_[size_t(t.r)] += t.v;
        for (const auto& t : c.d) dd_[size_t(t.r)] += t.v;
        for (int i = 0; i < M; ++i) {
            for (int j = 0; j < M; ++j) {
                double acc = 0.0;
                for (int q = 0; q < ns; ++q) acc += Um_[size_t(i) * size_t(ns) + size_t(q)] * Qm_[size_t(q) * size_t(M) + size_t(j)];
                Cd_[size_t(i) * size_t(M) + size_t(j)] = acc;
            }
        }

        pot_.assign(size_t(std::max(c.npotgroups, 1)), 0.5);
        for (int g = 0; g < c.npotgroups; ++g) {
            pot_[size_t(g)] = potx ? potx[g] : (size_t(g) < c.pot0.size() ? c.pot0[size_t(g)] : 0.5);
        }

        // Preallocate DK & Schur matrices
        const size_t nvs = size_t(nv);
        const size_t nss = size_t(ns);
        Pu_.assign(nvs, 0.0);
        Pdc_.assign(nvs, 0.0);
        PU_.assign(nvs * nss, 0.0);
        Km_.assign(nvs * nvs, 0.0);
        Su_.assign(nss, 0.0);
        Sdc_.assign(nss, 0.0);
        SU_.assign(nss * nss, 0.0);
        SN_.assign(nss * nvs, 0.0);
        DU_.assign(nss, 0.0);
        DN_.assign(nvs, 0.0);

        s_.assign(nss, 0.0);
        s2_.assign(nss, 0.0);
        sdc_.assign(nss, 0.0);
        v_.assign(nvs, 0.0);
        vdc_.assign(nvs, 0.0);
        vn_.assign(nvs, 0.0);
        vprev_.assign(nvs, 0.0);
        vpp_.assign(nvs, 0.0);
        vsave_.assign(nvs, 0.0);
        vJ_.assign(nvs, 0.0);
        vEx_.assign(nvs, 0.0);
        cur_.assign(nvs, 0.0);
        curDc_.assign(nvs, 0.0);
        Ji_.assign(nvs * nvs, 0.0);
        JiDc_.assign(nvs * nvs, 0.0);
        Jlu_.assign(nvs * nvs, 0.0);
        invd_.assign(nvs, 0.0);
        jpiv_.assign(nvs, 0);
        dv_.assign(nvs, 0.0);
        pin_.assign(nvs, 0.0);
        xdc_.assign(size_t(M), 0.0);
        gtmp_.assign(std::max(nss, nvs) + 8, 0.0);
        gtmp2_.assign(std::max(nss, nvs) + 8, 0.0);
        rfp_.assign(nvs, 0.0);

        // Precomputed Schur complement & linear state-space matrices
        Mschur_.assign(nvs * nvs, 0.0);
        colNormM_.assign(nvs, 0.0);
        Yschur_.assign(nvs, 0.0);
        Sschur_.assign(nss * nvs, 0.0);
        Bv_.assign(nvs, 0.0);
        Av_.assign(nvs * nss, 0.0);
        Blin_.assign(nss, 0.0);
        Alin_.assign(nss * nss, 0.0);
        Clin_.assign(nss, 0.0);
        ds_.assign(nss, 0.0);
        dvLin_.assign(nvs, 0.0);
        Jf_.assign(nvs * nvs, 0.0);
        dRef_.assign(nvs, 0.0);
        rRef_.assign(nvs, 0.0);

        // Fixed per-block working buffers (0 heap allocs on audio path)
        blkDs_.assign(size_t(BlockSize) * nss, 0.0);
        blkDvLin_.assign(size_t(BlockSize) * nvs, 0.0);
        blkY_.assign(size_t(BlockSize), 0.0);
        blkAct_.assign(nvs, 0);
        blkIdx_.assign(nvs, 0);
        blkInvIdx_.assign(nvs, -1);
        blkActDev_.assign(dev_.size(), 0);
        blkInactDev_.assign(dev_.size(), 0);
        blkActDevFlag_.assign(dev_.size(), 0);

        MAA_.assign(nvs * nvs, 0.0);
        YA_.assign(nvs, 0.0);
        SA_.assign(nss * nvs, 0.0);
        va_.assign(nvs, 0.0);
        dx_.assign(nvs, 0.0);
        F_.assign(nvs, 0.0);
        Jred_.assign(nvs * nvs, 0.0);
        JredLu_.assign(nvs * nvs, 0.0);
        jredPiv_.assign(nvs, 0);
        jredInvd_.assign(nvs, 0.0);
        jredVa_.assign(nvs, 0.0);
        vaOld_.assign(nvs, 0.0);
        vnTry_.assign(nvs, 0.0);
        dxTry_.assign(nvs, 0.0);
        curTry_.assign(nvs, 0.0);
        vLinBlk_.assign(nvs, 0.0);
        vRefBlk_.assign(nvs, 0.0);
        sNextBlk_.assign(nss, 0.0);
        coreX_.assign(kMaxCore, 0.0);
        corePort_.assign(kMaxCore, 0);
        cLs_.assign(kMaxCore, 0.0);
        cL_.assign(kMaxCore, 0.0);
        cL0_.assign(kMaxCore, 0.0);
        g0c_.assign(kMaxCore, 0.0);
        i0c_.assign(kMaxCore, 0.0);
        Yc_.assign(kMaxCore, 0.0);
        Mcc_.assign(size_t(kMaxCore) * size_t(kMaxCore), 0.0);
        McV_.assign(nvs * size_t(kMaxCore), 0.0);
        ScV_.assign(nss * size_t(kMaxCore), 0.0);
        xPrev_.assign(kMaxCore, 0.0);

        dcok = solveDC();
        if (!dcok) {
            resetInvalidState();
            return false;
        }
        return true;
    }

    void resetStatesToDC() noexcept {
        if (!dcok) return;
        for (int i = 0; i < ns; ++i) s_[size_t(i)] = sdc_[size_t(i)];
        for (int q = 0; q < nv; ++q) {
            v_[size_t(q)] = vdc_[size_t(q)];
            vprev_[size_t(q)] = vdc_[size_t(q)];
            vpp_[size_t(q)] = vdc_[size_t(q)];
        }
        for (size_t i = 0; i < dev_.size(); ++i) {
            for (int j = 0; j < 17; ++j) dev_[i].p[j] = devdc_[i].p[j];
        }
        for (int ci = 0; ci < kMaxCore; ++ci) xPrev_[size_t(ci)] = 0.0;
        luValid_ = false;
        jfOk_ = false;
        jredLuValid_ = false;
        curOk_ = false;
    }

    // Process an arbitrary-length buffer split into chunks of at most BlockSize (32 or 64).
    // Strictly RT-safe: 0 heap allocations.
    void processBuffer(const double* in, double* out, int nSamples) noexcept {
        if (!in || !out || nSamples <= 0) return;
        int off = 0;
        while (off < nSamples) {
            const int len = std::min(BlockSize, nSamples - off);
            processBlock(in + off, out + off, len);
            off += len;
        }
    }

    // Process one block of length 1 <= len <= BlockSize (0 heap allocations).
    void processBlock(const double* in, double* out, int len) noexcept {
        if (!in || !out || len <= 0) return;
        if (!dcok || !supported_ || !cfg || M <= 0) {
            for (int n = 0; n < len; ++n) {
                out[n] = 0.0;
                ++stats.fails;
                ++stats.samples;
            }
            return;
        }
        if (!schurReady || len > BlockSize) {
            for (int n = 0; n < len; ++n) out[n] = processFullNewton(in[n]);
            return;
        }
        ++stats.blocks;

        if (nv == 0) {
            for (int n = 0; n < len; ++n) out[n] = processFullNewton(in[n]);
            return;
        }

        // ------------------------------------------------------------------
        // Pass 1: Block linear predictor pass -> union active port set A
        // ------------------------------------------------------------------
        std::fill_n(blkAct_.data(), nv, uint8_t(0));
        bool anyNonFinite = false;
        for (int i = 0; i < ns; ++i) ds_[size_t(i)] = s_[size_t(i)] - sdc_[size_t(i)];

        for (int n = 0; n < len; ++n) {
            const double u = in[n];
            if (!std::isfinite(u)) {
                anyNonFinite = true;
                break;
            }
            double* dsRow = blkDs_.data() + size_t(n) * size_t(ns);
            double* dvRow = blkDvLin_.data() + size_t(n) * size_t(nv);
            for (int i = 0; i < ns; ++i) dsRow[i] = ds_[size_t(i)];

            // dvLin = Bv * u + Av * ds
            for (int q = 0; q < nv; ++q) {
                double a = Bv_[size_t(q)] * u;
                const double* avRow = Av_.data() + size_t(q) * size_t(ns);
                for (int j = 0; j < ns; ++j) a += avRow[j] * dsRow[j];
                dvRow[q] = a;
                if (!std::isfinite(a)) {
                    anyNonFinite = true;
                    break;
                }
                const double sc = invScale_[size_t(q)];
                bool hot = false;
                if (sc > 0.0 && std::fabs(a) * sc >= theta_) hot = true;
                else if (coreIsLin_[size_t(q)]) {
                    for (int ci = 0; ci < ncore_; ++ci) {
                        if (corePort_[size_t(ci)] == q && std::fabs(a) >= 1e-4 * cLs_[size_t(ci)]) hot = true;
                    }
                } else if (!coreIsLin_[size_t(q)] && vdc_[size_t(q)] + a > 0.3) {
                    hot = true;
                }
                if (hot) {
                    const int b0 = blk_[size_t(q)];
                    const int b1 = b0 + bsz_[size_t(q)];
                    for (int l = b0; l < b1; ++l) blkAct_[size_t(l)] = 1;
                }
            }
            if (anyNonFinite) break;

            // Advance predicted linear state ds <- Blin * u + Alin * ds
            double y = ydc_ + Dlin_ * u;
            for (int j = 0; j < ns; ++j) y += Clin_[size_t(j)] * dsRow[j];
            blkY_[size_t(n)] = y;
            if (!std::isfinite(y)) { anyNonFinite = true; break; }
            for (int i = 0; i < ns; ++i) {
                double a = Blin_[size_t(i)] * u;
                const double* alRow = Alin_.data() + size_t(i) * size_t(ns);
                for (int j = 0; j < ns; ++j) a += alRow[j] * dsRow[j];
                sNextBlk_[size_t(i)] = a;
                if (!std::isfinite(a)) { anyNonFinite = true; break; }
            }
            if (anyNonFinite) break;
            for (int i = 0; i < ns; ++i) ds_[size_t(i)] = sNextBlk_[size_t(i)];
        }

        if (anyNonFinite) {
            ++stats.nonFinite;
            for (int n = 0; n < len; ++n) {
#ifdef MUTATE_WRONG_BLOCK_FALLBACK
                out[n] = 0.0;
                ++stats.samples;
#else
                ++stats.fallbacks;
                out[n] = processFullNewton(in[n]);
#endif
            }
            return;
        }

        int na = 0;
        for (int q = 0; q < nv; ++q) {
            if (blkAct_[size_t(q)]) {
                blkInvIdx_[size_t(q)] = na;
                blkIdx_[size_t(na)] = q;
                ++na;
            } else {
                blkInvIdx_[size_t(q)] = -1;
            }
        }
        if (na > stats.maxActivePorts) stats.maxActivePorts = na;

        // ------------------------------------------------------------------
        // Pure-linear fast path: na == 0 across entire block
        // ------------------------------------------------------------------
        if (na == 0) {
            ++stats.linearBlocks;
#ifndef MUTATE_SKIP_INACTIVE_CHECK
            // Optionally verify actual nonlinear Schur residual stayed < residTol_
            if (checkInactiveNl_) {
                bool linOk = true;
                for (int n = 0; n < len; ++n) {
                    const double* dvRow = blkDvLin_.data() + size_t(n) * size_t(nv);
                    for (int q = 0; q < nv; ++q) vn_[size_t(q)] = vdc_[size_t(q)] + dvRow[q];
                    evalAll(vn_.data(), cur_.data(), nullptr);
                    for (int q = 0; q < nv; ++q) {
                        double li = curDc_[size_t(q)];
                        const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
                        for (int l = b0; l < b1; ++l) li += JiDc_[size_t(q) * size_t(nv) + size_t(l)] * dvRow[l];
                        dx_[size_t(q)] = cur_[size_t(q)] - li;
                    }
                    double rmax = 0.0;
                    for (int q = 0; q < nv; ++q) {
                        const double* mRow = Mschur_.data() + size_t(q) * size_t(nv);
                        double mr = 0.0;
                        for (int j = 0; j < nv; ++j) mr += mRow[j] * dx_[size_t(j)];
                        if (!std::isfinite(mr)) { linOk = false; break; }
                        rmax = std::max(rmax, std::fabs(mr));
                    }
                    if (!linOk || rmax >= residTol_) { linOk = false; break; }
                }
                if (!linOk) {
                    ++stats.residFailures;
                    for (int n = 0; n < len; ++n) {
#ifdef MUTATE_WRONG_BLOCK_FALLBACK
                        out[n] = blkY_[size_t(n)];
                        ++stats.samples;
#else
                        ++stats.fallbacks;
                        out[n] = processFullNewton(in[n]);
#endif
                    }
#ifdef MUTATE_WRONG_BLOCK_FALLBACK
                    for (int i = 0; i < ns; ++i) s_[size_t(i)] = sdc_[size_t(i)] + ds_[size_t(i)];
#endif
                    return;
                }
            }
#endif
            // Commit pure-linear block
            for (int n = 0; n < len; ++n) out[n] = blkY_[size_t(n)];
            for (int i = 0; i < ns; ++i) s_[size_t(i)] = sdc_[size_t(i)] + ds_[size_t(i)];
            if (len >= 2) {
                const double* dvPrev = blkDvLin_.data() + size_t(len - 2) * size_t(nv);
                const double* dvLast = blkDvLin_.data() + size_t(len - 1) * size_t(nv);
                for (int q = 0; q < nv; ++q) {
                    vpp_[size_t(q)] = vprev_[size_t(q)];
                    vprev_[size_t(q)] = vdc_[size_t(q)] + dvPrev[q];
                    v_[size_t(q)] = vdc_[size_t(q)] + dvLast[q];
                }
            } else {
                const double* dvLast = blkDvLin_.data();
                for (int q = 0; q < nv; ++q) {
                    vpp_[size_t(q)] = vprev_[size_t(q)];
                    vprev_[size_t(q)] = v_[size_t(q)];
                    v_[size_t(q)] = vdc_[size_t(q)] + dvLast[q];
                }
            }
            stats.samples += len;
            return;
        }

        // ------------------------------------------------------------------
        // Full active set (na == nv): straight to full Newton
        // ------------------------------------------------------------------
        if (na >= nv) {
            ++stats.fullBlocks;
            for (int n = 0; n < len; ++n) {
#ifdef MUTATE_WRONG_BLOCK_FALLBACK
                out[n] = blkY_[size_t(n)];
                ++stats.samples;
#else
                ++stats.fallbacks;
                out[n] = processFullNewton(in[n]);
#endif
            }
#ifdef MUTATE_WRONG_BLOCK_FALLBACK
            for (int i = 0; i < ns; ++i) s_[size_t(i)] = sdc_[size_t(i)] + ds_[size_t(i)];
#endif
            return;
        }

        // ------------------------------------------------------------------
        // Reduced Active-Set Block Schur Newton (0 < na < nv)
        // Pre-extract contiguous na x na submatrices once per block.
        // ------------------------------------------------------------------
        ++stats.activeBlocks;
        for (int a = 0; a < na; ++a) {
            const int qa = blkIdx_[size_t(a)];
            const double* mRow = Mschur_.data() + size_t(qa) * size_t(nv);
            double* maRow = MAA_.data() + size_t(a) * size_t(na);
            for (int b = 0; b < na; ++b) maRow[b] = mRow[blkIdx_[size_t(b)]];
            YA_[size_t(a)] = Yschur_[size_t(qa)];
        }
        for (int i = 0; i < ns; ++i) {
            const double* sRow = Sschur_.data() + size_t(i) * size_t(nv);
            double* saRow = SA_.data() + size_t(i) * size_t(na);
            for (int b = 0; b < na; ++b) saRow[b] = sRow[blkIdx_[size_t(b)]];
        }

        // Build active & inactive device lists once per block
        int nActDev = 0, nInactDev = 0;
        const int nd = int(dev_.size());
        for (int di = 0; di < nd; ++di) {
            const int k0 = dev_[size_t(di)].k;
            if (blkAct_[size_t(k0)]) {
                blkActDev_[size_t(nActDev++)] = di;
                blkActDevFlag_[size_t(di)] = 1;
            } else {
                blkInactDev_[size_t(nInactDev++)] = di;
                blkActDevFlag_[size_t(di)] = 0;
            }
        }
        jredLuValid_ = false;

        // Walk causally sample-by-sample with shared union active set A.
        // State s_ is updated causally on every sample so coupled active-port
        // perturbations propagate accurately through S_A * dx.
        for (int n = 0; n < len; ++n) {
            const double u = in[n];
            double yOut = 0.0;
            stats.activePortSum += na;
            ++stats.activePortSamples;

            if (!solveReducedSample(u, na, nActDev, nInactDev, yOut)) {
#ifdef MUTATE_WRONG_BLOCK_FALLBACK
                // Deliberately broken mutant: emit linear predictor without full Newton fallback
                for (int i = 0; i < ns; ++i) ds_[size_t(i)] = s_[size_t(i)] - sdc_[size_t(i)];
                double yLin = ydc_ + Dlin_ * u;
                for (int j = 0; j < ns; ++j) yLin += Clin_[size_t(j)] * ds_[size_t(j)];
                for (int i = 0; i < ns; ++i) {
                    double a = sdc_[size_t(i)] + Blin_[size_t(i)] * u;
                    const double* alRow = Alin_.data() + size_t(i) * size_t(ns);
                    for (int j = 0; j < ns; ++j) a += alRow[j] * ds_[size_t(j)];
                    s2_[size_t(i)] = a;
                }
                std::swap(s_, s2_);
                out[n] = yLin;
                ++stats.samples;
#else
                ++stats.fallbacks;
                out[n] = processFullNewton(u);
#endif
            } else {
                out[n] = yOut;
            }
        }
    }

    // Full-port Newton fallback (exact DK nonlinear solver using solver's own state)
    double processFullNewton(double u) noexcept {
        if (!dcok || !supported_ || !cfg || M <= 0) {
            ++stats.fails;
            ++stats.samples;
            return 0.0;
        }
        if (!std::isfinite(u)) {
            ++stats.nonFinite;
            ++stats.fails;
            ++stats.samples;
            return 0.0;
        }
        // pin = Pu * u + Pdc + PU * s
        for (int q = 0; q < nv; ++q) {
            double a = Pu_[size_t(q)] * u + Pdc_[size_t(q)];
            const double* pRow = PU_.data() + size_t(q) * size_t(ns);
            for (int j = 0; j < ns; ++j) a += pRow[j] * s_[size_t(j)];
            if (!std::isfinite(a)) {
                ++stats.nonFinite;
                ++stats.fails;
                ++stats.samples;
                return 0.0;
            }
            pin_[size_t(q)] = a;
        }
        if (nv > 0) solveFullPorts();
        double y = Du_ * u + Ddc_;
        for (int j = 0; j < ns; ++j) y += DU_[size_t(j)] * s_[size_t(j)];
        for (int q = 0; q < nv; ++q) y -= DN_[size_t(q)] * cur_[size_t(q)];

        bool ok = std::isfinite(y) && std::fabs(y) < 1e6;
        for (int i = 0; i < ns; ++i) {
            double sn = Su_[size_t(i)] * u + Sdc_[size_t(i)];
            const double* suRow = SU_.data() + size_t(i) * size_t(ns);
            for (int j = 0; j < ns; ++j) sn += suRow[j] * s_[size_t(j)];
            const double* snRow = SN_.data() + size_t(i) * size_t(nv);
            for (int q = 0; q < nv; ++q) sn -= snRow[q] * cur_[size_t(q)];
            s2_[size_t(i)] = sn;
            ok &= std::isfinite(sn) && std::fabs(sn) < 1e7;
        }
        if (ok) {
            std::swap(s_, s2_);
            return y;
        }
        ++stats.fails;
        return 0.0;
    }

private:
    void resetInvalidState() noexcept {
        cfg = nullptr;
        M = 0;
        ns = 0;
        nv = 0;
        nr = 0;
        fs = 0.0;
        K = 0.0;
        dcok = false;
        schurReady = false;
        supported_ = false;
        luValid_ = false;
        jfOk_ = false;
        jredLuValid_ = false;
        curOk_ = false;
        keepWait_ = 0;
        keepBack_ = 1;
        ncore_ = 0;
        Du_ = 0.0;
        Ddc_ = 0.0;
        ydc_ = 0.0;
        Dlin_ = 0.0;
        dev_.clear();
        devdc_.clear();
        s_.clear();
        s2_.clear();
        sdc_.clear();
        v_.clear();
        vdc_.clear();
        vn_.clear();
        vprev_.clear();
        vpp_.clear();
        vsave_.clear();
    }

    double theta_ = gmkdk::kActiveTheta; // 0.35 * Vt (~9 mV), matches Model::kActiveTheta
    double residTol_ = kDefaultResidualTol;
    bool checkInactiveNl_ = true;
    bool supported_ = false;
    bool luValid_ = false;
    bool jfOk_ = false;
    bool jredLuValid_ = false;
    bool curOk_ = false;
    int keepWait_ = 0;
    int keepBack_ = 1;
    int ncore_ = 0;
    double Du_ = 0.0, Ddc_ = 0.0, ydc_ = 0.0, Dlin_ = 0.0;

    std::vector<gmkdk::Dev> dev_, devdc_;
    std::vector<int> blk_, bsz_, portDev_;
    std::vector<double> vcrit_, curv_, invScale_;
    std::vector<uint8_t> coreIsLin_;

    // MNA / DK matrices
    std::vector<double> G_, Cd_, A_, X_, Um_, Qm_, NvM_, NiM_, bu_, bdc_, dd_, pot_, eqr_, eqc_, refr_, refx_;
    std::vector<int> piv_;
    std::vector<double> Pu_, Pdc_, PU_, Km_, Su_, Sdc_, SU_, SN_, DU_, DN_;
    std::vector<double> s_, s2_, sdc_, v_, vdc_, vn_, vprev_, vpp_, vsave_, vJ_, vEx_;
    std::vector<double> cur_, curDc_, Ji_, JiDc_, Jlu_, invd_, dv_, pin_, xdc_, gtmp_, gtmp2_, rfp_;
    std::vector<int> jpiv_;

    // Schur & linear predictor matrices
    std::vector<double> Mschur_, colNormM_, Yschur_, Sschur_;
    std::vector<double> Bv_, Av_, Blin_, Alin_, Clin_, ds_, dvLin_;
    std::vector<double> Jf_, dRef_, rRef_;

    // Per-block fixed buffers (preallocated in prepare())
    std::vector<double> blkDs_, blkDvLin_, blkY_;
    std::vector<uint8_t> blkAct_, blkActDevFlag_;
    std::vector<int> blkIdx_, blkInvIdx_, blkActDev_, blkInactDev_;
    std::vector<double> MAA_, YA_, SA_;
    std::vector<double> va_, dx_, F_, Jred_, JredLu_, jredInvd_, jredVa_;
    std::vector<int> jredPiv_;
    std::vector<double> vaOld_, vnTry_, dxTry_, curTry_, vLinBlk_, vRefBlk_, sNextBlk_;

    // Core metadata (kept consistent with Model)
    std::vector<double> coreX_, cLs_, cL_, cL0_, g0c_, i0c_, Yc_, Mcc_, McV_, ScV_, xPrev_;
    std::vector<int> corePort_;

    static double potG(const gmkdk::Pot& p, double x) noexcept {
        return 1.0 / std::max(p.tot * (p.hi ? 1.0 - x : x), 1e-3);
    }

    void assembleG() noexcept {
        std::fill(G_.begin(), G_.end(), 0.0);
        for (const auto& t : cfg->G0) G_[size_t(t.r) * size_t(M) + size_t(t.c)] += t.v;
        for (const auto& p : cfg->pots) {
            const double g = potG(p, pot_[size_t(p.group)]);
            if (p.a >= 0) G_[size_t(p.a) * size_t(M) + size_t(p.a)] += g;
            if (p.b >= 0) G_[size_t(p.b) * size_t(M) + size_t(p.b)] += g;
            if (p.a >= 0 && p.b >= 0) {
                G_[size_t(p.a) * size_t(M) + size_t(p.b)] -= g;
                G_[size_t(p.b) * size_t(M) + size_t(p.a)] -= g;
            }
        }
    }

    void solveRhs(const double* rhs, double* out) const noexcept {
        for (int i = 0; i < M; ++i) out[i] = rhs[piv_[size_t(i)]] * eqr_[size_t(piv_[size_t(i)])];
        for (int i = 0; i < M; ++i) {
            double acc = out[i];
            for (int j = 0; j < i; ++j) acc -= A_[size_t(i) * size_t(M) + size_t(j)] * out[j];
            out[i] = acc;
        }
        for (int i = M - 1; i >= 0; --i) {
            double acc = out[i];
            for (int j = i + 1; j < M; ++j) acc -= A_[size_t(i) * size_t(M) + size_t(j)] * out[j];
            out[i] = acc / A_[size_t(i) * size_t(M) + size_t(i)];
        }
        for (int i = 0; i < M; ++i) out[i] *= eqc_[size_t(i)];
    }

    bool factorSolve() noexcept {
        for (int i = 0; i < M; ++i) {
            double rmax = 0.0;
            for (int j = 0; j < M; ++j) {
                const double av = std::fabs(A_[size_t(i) * size_t(M) + size_t(j)]);
                if (!std::isfinite(av)) return false;
                rmax = std::max(rmax, av);
            }
            eqr_[size_t(i)] = rmax > 0.0 ? 1.0 / rmax : 1.0;
            if (!std::isfinite(eqr_[size_t(i)])) return false;
            for (int j = 0; j < M; ++j) A_[size_t(i) * size_t(M) + size_t(j)] *= eqr_[size_t(i)];
        }
        for (int j = 0; j < M; ++j) {
            double cmax = 0.0;
            for (int i = 0; i < M; ++i) {
                const double av = std::fabs(A_[size_t(i) * size_t(M) + size_t(j)]);
                if (!std::isfinite(av)) return false;
                cmax = std::max(cmax, av);
            }
            eqc_[size_t(j)] = cmax > 0.0 ? 1.0 / cmax : 1.0;
            if (!std::isfinite(eqc_[size_t(j)])) return false;
            for (int i = 0; i < M; ++i) A_[size_t(i) * size_t(M) + size_t(j)] *= eqc_[size_t(j)];
        }
        for (int i = 0; i < M; ++i) piv_[size_t(i)] = i;
        for (int k = 0; k < M; ++k) {
            int p = k;
            double best = std::fabs(A_[size_t(k) * size_t(M) + size_t(k)]);
            if (!std::isfinite(best)) return false;
            for (int i = k + 1; i < M; ++i) {
                const double av = std::fabs(A_[size_t(i) * size_t(M) + size_t(k)]);
                if (!std::isfinite(av)) return false;
                if (av > best) { best = av; p = i; }
            }
            if (p != k) {
                for (int j = 0; j < M; ++j) std::swap(A_[size_t(k) * size_t(M) + size_t(j)], A_[size_t(p) * size_t(M) + size_t(j)]);
                std::swap(piv_[size_t(k)], piv_[size_t(p)]);
            }
            double d = A_[size_t(k) * size_t(M) + size_t(k)];
            if (!std::isfinite(d)) return false;
            if (std::fabs(d) < 1e-30) A_[size_t(k) * size_t(M) + size_t(k)] = d = 1e-30;
            for (int i = k + 1; i < M; ++i) {
                const double f = (A_[size_t(i) * size_t(M) + size_t(k)] /= d);
                if (!std::isfinite(f)) return false;
                if (f != 0.0) {
                    for (int j = k + 1; j < M; ++j) {
                        A_[size_t(i) * size_t(M) + size_t(j)] -= f * A_[size_t(k) * size_t(M) + size_t(j)];
                        if (!std::isfinite(A_[size_t(i) * size_t(M) + size_t(j)])) return false;
                    }
                }
            }
        }
        for (int col = 0; col < nr; ++col) {
            for (int i = 0; i < M; ++i) {
                const int src = piv_[size_t(i)];
                double b = 0.0;
                if (col == 0) b = bu_[size_t(src)];
                else if (col == 1) b = bdc_[size_t(src)];
                else if (col < 2 + ns) b = Um_[size_t(src) * size_t(ns) + size_t(col - 2)];
                else b = NiM_[size_t(src) * size_t(nv) + size_t(col - 2 - ns)];
                X_[size_t(i) * size_t(nr) + size_t(col)] = b * eqr_[size_t(src)];
            }
            for (int i = 0; i < M; ++i) {
                double acc = X_[size_t(i) * size_t(nr) + size_t(col)];
                for (int j = 0; j < i; ++j) acc -= A_[size_t(i) * size_t(M) + size_t(j)] * X_[size_t(j) * size_t(nr) + size_t(col)];
                X_[size_t(i) * size_t(nr) + size_t(col)] = acc;
            }
            for (int i = M - 1; i >= 0; --i) {
                double acc = X_[size_t(i) * size_t(nr) + size_t(col)];
                for (int j = i + 1; j < M; ++j) acc -= A_[size_t(i) * size_t(M) + size_t(j)] * X_[size_t(j) * size_t(nr) + size_t(col)];
                const double v = acc / A_[size_t(i) * size_t(M) + size_t(i)];
                if (!std::isfinite(v)) return false;
                X_[size_t(i) * size_t(nr) + size_t(col)] = v;
            }
            for (int i = 0; i < M; ++i) {
                X_[size_t(i) * size_t(nr) + size_t(col)] *= eqc_[size_t(i)];
                if (!std::isfinite(X_[size_t(i) * size_t(nr) + size_t(col)])) return false;
            }
        }
        // Double-double iterative refinement (matches 04_model_newton.h factorSolve)
        for (int col = 0; col < nr; ++col) {
            for (int i = 0; i < M; ++i) {
                double hi = col == 0 ? bu_[size_t(i)]
                          : col == 1 ? bdc_[size_t(i)]
                          : col < 2 + ns ? Um_[size_t(i) * size_t(ns) + size_t(col - 2)]
                          : NiM_[size_t(i) * size_t(nv) + size_t(col - 2 - ns)];
                double lo = 0.0;
                for (int j = 0; j < M; ++j) {
                    const double a = -(G_[size_t(i) * size_t(M) + size_t(j)] + K * Cd_[size_t(i) * size_t(M) + size_t(j)]);
                    if (a == 0.0) continue;
                    const double x = X_[size_t(j) * size_t(nr) + size_t(col)];
                    const double p = a * x;
                    const double e = std::fma(a, x, -p);
                    const double t = hi + p;
                    const double z = t - hi;
                    lo += ((hi - (t - z)) + (p - z)) + e;
                    hi = t;
                }
                refr_[size_t(i)] = hi + lo;
            }
            solveRhs(refr_.data(), refx_.data());
            for (int i = 0; i < M; ++i) {
                if (std::isfinite(refx_[size_t(i)])) {
                    const double upd = X_[size_t(i) * size_t(nr) + size_t(col)] + refx_[size_t(i)];
                    if (std::isfinite(upd)) X_[size_t(i) * size_t(nr) + size_t(col)] = upd;
                }
            }
        }
        return true;
    }

    bool rebuild(double Kval) noexcept {
        if (!std::isfinite(Kval) || Kval < 0.0) return false;
        K = Kval;
        assembleG();
        for (size_t i = 0; i < size_t(M) * size_t(M); ++i) {
            A_[i] = G_[i] + K * Cd_[i];
            if (!std::isfinite(A_[i])) return false;
        }
        if (!factorSolve()) return false;
        auto Xc = [&](int i, int col) noexcept { return X_[size_t(i) * size_t(nr) + size_t(col)]; };
        for (int q = 0; q < nv; ++q) {
            double a0 = 0.0, a1 = 0.0;
            for (int i = 0; i < M; ++i) {
                const double w = NvM_[size_t(q) * size_t(M) + size_t(i)];
                if (w == 0.0) continue;
                a0 += w * Xc(i, 0);
                a1 += w * Xc(i, 1);
            }
            if (!std::isfinite(a0) || !std::isfinite(a1)) return false;
            Pu_[size_t(q)] = a0;
            Pdc_[size_t(q)] = a1;
            for (int j = 0; j < ns; ++j) {
                double acc = 0.0;
                for (int i = 0; i < M; ++i) acc += NvM_[size_t(q) * size_t(M) + size_t(i)] * Xc(i, 2 + j);
                if (!std::isfinite(acc)) return false;
                PU_[size_t(q) * size_t(ns) + size_t(j)] = acc;
            }
            for (int j = 0; j < nv; ++j) {
                double acc = 0.0;
                for (int i = 0; i < M; ++i) acc += NvM_[size_t(q) * size_t(M) + size_t(i)] * Xc(i, 2 + ns + j);
                if (!std::isfinite(acc)) return false;
                Km_[size_t(q) * size_t(nv) + size_t(j)] = acc;
            }
        }
        Du_ = 0.0;
        Ddc_ = 0.0;
        for (int i = 0; i < M; ++i) {
            Du_ += dd_[size_t(i)] * Xc(i, 0);
            Ddc_ += dd_[size_t(i)] * Xc(i, 1);
        }
        if (!std::isfinite(Du_) || !std::isfinite(Ddc_)) return false;
        for (int j = 0; j < ns; ++j) {
            double acc = 0.0;
            for (int i = 0; i < M; ++i) acc += dd_[size_t(i)] * Xc(i, 2 + j);
            if (!std::isfinite(acc)) return false;
            DU_[size_t(j)] = acc;
        }
        for (int j = 0; j < nv; ++j) {
            double acc = 0.0;
            for (int i = 0; i < M; ++i) acc += dd_[size_t(i)] * Xc(i, 2 + ns + j);
            if (!std::isfinite(acc)) return false;
            DN_[size_t(j)] = acc;
        }
        for (int a = 0; a < ns; ++a) {
            double su = 0.0, sdc = 0.0;
            for (int i = 0; i < M; ++i) {
                const double w = 2.0 * K * Qm_[size_t(a) * size_t(M) + size_t(i)];
                if (w == 0.0) continue;
                su += w * Xc(i, 0);
                sdc += w * Xc(i, 1);
            }
            if (!std::isfinite(su) || !std::isfinite(sdc)) return false;
            Su_[size_t(a)] = su;
            Sdc_[size_t(a)] = sdc;
            for (int j = 0; j < ns; ++j) {
                double acc = 0.0;
                for (int i = 0; i < M; ++i) acc += 2.0 * K * Qm_[size_t(a) * size_t(M) + size_t(i)] * Xc(i, 2 + j);
                if (!std::isfinite(acc)) return false;
                SU_[size_t(a) * size_t(ns) + size_t(j)] = acc - (a == j ? 1.0 : 0.0);
            }
            for (int j = 0; j < nv; ++j) {
                double acc = 0.0;
                for (int i = 0; i < M; ++i) acc += 2.0 * K * Qm_[size_t(a) * size_t(M) + size_t(i)] * Xc(i, 2 + ns + j);
                if (!std::isfinite(acc)) return false;
                SN_[size_t(a) * size_t(nv) + size_t(j)] = acc;
            }
        }
        return true;
    }

    inline void evalOneDevice(const gmkdk::Dev& d, const double* vv, double* io, double* Jo) noexcept {
        ++stats.evalCalls;
        const int k = d.k;
        const double* p = d.p;
        const double g = gmkdk::GMIN_DEV;
        const double vt = gmkdk::VT;

        if (d.kind == 0) {
            const double vtd = p[1] * vt;
            const double e = gmkdk::expCutoff(vv[k] / vtd);
            double ik = p[0] * (e - 1.0) + g * vv[k];
            double gk = p[0] * e / vtd + g;
            if (p[3] > 0.0 && vv[k] < 0.0) {
                const double ibv = p[4] > 0.0 ? p[4] : 1e-3;
                const double vb = (p[5] > 0.0 ? p[5] : p[1]) * vt;
                const double er = gmkdk::expCutoff(-(vv[k] + p[3]) / vb);
                const double er0 = gmkdk::fastExp(std::max(-p[3] / vb, -200.0));
                ik -= ibv * (er - er0);
                gk += ibv * er / vb;
            }
            if (cfg->gshift != 0.0) {
                ik -= cfg->gshift * vv[k];
                gk -= cfg->gshift;
            }
            io[k] = ik;
            if (Jo) Jo[size_t(k) * size_t(nv) + size_t(k)] = gk;
        } else if (d.kind == 1) {
            const double IS = p[0], ISE = p[9], ISC = p[11], NKF = p[13];
            const double* dc = d.c;
            const double vbe = vv[k], vbc = vv[k + 1];
            const double ef = gmkdk::expCutoff(vbe * dc[0]);
            const double er = gmkdk::expCutoff(vbc * dc[1]);
            const double cbe = IS * (ef - 1.0) + g * vbe;
            const double gbe = IS * ef * dc[0] + g;
            const double cbc = IS * (er - 1.0) + g * vbc;
            const double gbc = IS * er * dc[1] + g;
            double cben = 0.0, gben = 0.0, cbcn = 0.0, gbcn = 0.0;
            if (ISE != 0.0) {
                const double en = gmkdk::expCutoff(vbe * dc[2]);
                cben = ISE * (en - 1.0);
                gben = ISE * en * dc[2];
            }
            if (ISC != 0.0) {
                const double en = gmkdk::expCutoff(vbc * dc[3]);
                cbcn = ISC * (en - 1.0);
                gbcn = ISC * en * dc[3];
            }
            const double ova = dc[6], ovb = dc[7];
            double den = 1.0 - ova * vbc - ovb * vbe;
            if (std::fabs(den) < 1e-12) den = (den >= 0.0) ? 1e-12 : -1e-12;
            double iqb, dqbbe, dqbbc;
            if (dc[8] == 0.0 && dc[9] == 0.0) {
                const double q1 = 1.0 / den;
                iqb = den;
                dqbbe = q1 * q1 * ovb;
                dqbbc = q1 * q1 * ova;
            } else {
                const double q1 = 1.0 / den;
                const double dq1be = q1 * q1 * ovb;
                const double dq1bc = q1 * q1 * ova;
                const double q2 = dc[8] * cbe + dc[9] * cbc;
                const double arg = std::max(1.0 + 4.0 * q2, 1e-30);
                const double sq = (NKF == 0.5) ? std::sqrt(arg) : std::pow(arg, NKF);
                const double qb = q1 * (1.0 + sq) * 0.5;
                const double dsq = (1.0 + 4.0 * q2 > 0.0)
                    ? ((NKF == 0.5) ? 2.0 / sq : NKF * 4.0 * std::pow(arg, NKF - 1.0))
                    : 0.0;
                iqb = 1.0 / qb;
                dqbbe = dq1be * (1.0 + sq) * 0.5 + q1 * dsq * dc[8] * gbe * 0.5;
                dqbbc = dq1bc * (1.0 + sq) * 0.5 + q1 * dsq * dc[9] * gbc * 0.5;
            }
            if (vbe < dc[11]) {
                const double eb = p[19] * gmkdk::expCutoff(-(vbe + p[17]) * dc[10]);
                cben -= eb;
                gben += eb * dc[10];
            }
            const double it = (cbe - cbc) * iqb;
            double i0 = it - cbc * dc[5] - cbcn;
            double i1 = cbe * dc[4] + cben + cbc * dc[5] + cbcn;
            const double gs = cfg->gshift;
            if (gs != 0.0) {
                i0 += gs * vbc;
                i1 -= gs * (vbe + vbc);
            }
            io[k] = i0;
            io[k + 1] = i1;
            if (Jo) {
                const size_t nvs = size_t(nv);
                Jo[size_t(k) * nvs + size_t(k)] = gbe * iqb - it * iqb * dqbbe;
                Jo[size_t(k) * nvs + size_t(k + 1)] = -gbc * iqb - it * iqb * dqbbc - gbc * dc[5] - gbcn + gs;
                Jo[size_t(k + 1) * nvs + size_t(k)] = gbe * dc[4] + gben - gs;
                Jo[size_t(k + 1) * nvs + size_t(k + 1)] = gbc * dc[5] + gbcn - gs;
            }
        } else if (d.kind == 2) {
            const double ls = p[0], L = p[1], l0 = p[2], a = (vv[k] + l0) / ls;
            double ik, gk;
            if (l0 == 0.0 && p[3] <= 0.0 && std::fabs(a) < 1.0) {
                double shm, chm;
                gmkdk::sinhCoshM1(a, shm, chm);
                ik = ls / L * shm;
                gk = chm / L;
            } else {
                const double a0 = std::max(-50.0, std::min(50.0, l0 / ls));
                const double c0 = (l0 == 0.0) ? 1.0 : std::cosh(a0);
                const double s0 = (l0 == 0.0) ? 0.0 : std::sinh(a0);
                const double ac = std::max(-50.0, std::min(50.0, a));
                double ch, sh;
                if (std::fabs(ac) >= 1.0) {
                    const double e = gmkdk::fastExp(ac);
                    const double ei = 1.0 / e;
                    ch = 0.5 * (e + ei);
                    sh = 0.5 * (e - ei) + (a - ac) * ch;
                } else {
                    ch = std::cosh(ac);
                    sh = std::sinh(ac) + (a - ac) * ch;
                }
                ik = ls / L * (sh - s0) - c0 * vv[k] / L;
                gk = (ch - c0) / L;
                if (p[3] > 0.0) {
                    const double th = gmkdk::fastTanh((vv[k] - p[4]) / ls);
                    ik += p[3] * th;
                    gk += p[3] * (1.0 - th * th) / ls;
                }
            }
            io[k] = ik;
            if (Jo) Jo[size_t(k) * size_t(nv) + size_t(k)] = gk;
        } else if (d.kind == 3) {
            const double vgs = vv[k], vgd = vv[k + 1];
            const double vto = p[0], beta = p[1], lam = p[2], is = p[3], vtj = p[4] * vt;
            const double egs = gmkdk::expCutoff(vgs / vtj);
            const double egd = gmkdk::expCutoff(vgd / vtj);
            const double iggs = is * (egs - 1.0) + g * vgs, ggs = is * egs / vtj + g;
            const double iggd = is * (egd - 1.0) + g * vgd, ggd = is * egd / vtj + g;
            const double vds = vgs - vgd;
            double cd = 0.0, dcd_gs = 0.0, dcd_gd = 0.0;
            if (vds >= 0.0) {
                const double vgst = vgs - vto;
                if (vgst > 0.0) {
                    const double lmod = 1.0 + lam * vds;
                    if (vgst <= vds) {
                        cd = beta * vgst * vgst * lmod;
                        dcd_gs = 2.0 * beta * vgst * lmod + beta * vgst * vgst * lam;
                        dcd_gd = -beta * vgst * vgst * lam;
                    } else {
                        cd = beta * vds * (2.0 * vgst - vds) * lmod;
                        dcd_gs = beta * (2.0 * vgst * lmod + vds * (2.0 * vgst - vds) * lam);
                        dcd_gd = -beta * ((2.0 * vgst - 2.0 * vds) * lmod + vds * (2.0 * vgst - vds) * lam);
                    }
                }
            } else {
                const double vgdt = vgd - vto;
                if (vgdt > 0.0) {
                    const double lmod = 1.0 - lam * vds, va = -vds;
                    if (vgdt <= va) {
                        cd = -beta * vgdt * vgdt * lmod;
                        dcd_gs = beta * vgdt * vgdt * lam;
                        dcd_gd = -2.0 * beta * vgdt * lmod - beta * vgdt * vgdt * lam;
                    } else {
                        cd = -beta * va * (2.0 * vgdt - va) * lmod;
                        dcd_gs = beta * ((2.0 * vgdt - 2.0 * va) * lmod + va * (2.0 * vgdt - va) * lam);
                        dcd_gd = -beta * (2.0 * vgdt * lmod + va * (2.0 * vgdt - va) * lam);
                    }
                }
            }
            const double gs = cfg->gshift;
            io[k] = cd - iggd + gs * vgd;
            io[k + 1] = iggs + iggd - gs * (vgs + vgd);
            if (Jo) {
                const size_t nvs = size_t(nv);
                Jo[size_t(k) * nvs + size_t(k)] = dcd_gs;
                Jo[size_t(k) * nvs + size_t(k + 1)] = dcd_gd - ggd + gs;
                Jo[size_t(k + 1) * nvs + size_t(k)] = ggs - gs;
                Jo[size_t(k + 1) * nvs + size_t(k + 1)] = ggd - gs;
            }
        }
    }

    void evalAll(const double* vv, double* io, double* Jo) noexcept {
        if (Jo) {
            for (int q = 0; q < nv; ++q) {
                const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
                for (int l = b0; l < b1; ++l) Jo[size_t(l) * size_t(nv) + size_t(q)] = 0.0;
            }
        }
        for (const auto& d : dev_) evalOneDevice(d, vv, io, Jo);
    }

    inline bool limitOneDevice(const gmkdk::Dev& d, double* vnew, const double* vold) const noexcept {
        const double* p = d.p;
        const int k = d.k;
        const double vt = gmkdk::VT;
        if (d.kind == 0) {
            const double vtd = p[1] * vt;
            const double a = vnew[k];
            double vn = gmkdk::pnjlim(a, vold[k], vtd, vcrit_[size_t(k)]);
            if (p[3] > 0.0 && vn < -p[3]) {
                const double ibv = p[4] > 0.0 ? p[4] : 1e-3;
                const double vb = (p[5] > 0.0 ? p[5] : p[1]) * vt;
                const double vcr = vb * std::log(vb / (std::sqrt(2.0) * ibv));
                vn = -p[3] - gmkdk::pnjlim(-(vn + p[3]), -(vold[k] + p[3]), vb, vcr);
            }
            vnew[k] = vn;
            return vn != a;
        }
        if (d.kind == 1) {
            const double a = vnew[k], b = vnew[k + 1];
            vnew[k] = gmkdk::pnjlim(a, vold[k], p[3] * vt, vcrit_[size_t(k)]);
            vnew[k + 1] = gmkdk::pnjlim(b, vold[k + 1], p[4] * vt, vcrit_[size_t(k + 1)]);
            if (p[17] > 0.0 && vnew[k] < -p[17]) {
                vnew[k] = -p[17] - gmkdk::pnjlim(-(vnew[k] + p[17]), -(vold[k] + p[17]), p[18] * vt, d.c[12]);
            }
            return (vnew[k] != a) || (vnew[k + 1] != b);
        }
        if (d.kind == 3) {
            const double vtj = p[4] * vt;
            const double a = vnew[k], b = vnew[k + 1];
            vnew[k] = gmkdk::pnjlim(a, vold[k], vtj, vcrit_[size_t(k)]);
            vnew[k + 1] = gmkdk::pnjlim(b, vold[k + 1], vtj, vcrit_[size_t(k + 1)]);
            return (vnew[k] != a) || (vnew[k + 1] != b);
        }
        return false;
    }

    bool limitAll(double* vnew, const double* vold) const noexcept {
        bool hit = false;
        for (const auto& d : dev_) hit |= limitOneDevice(d, vnew, vold);
        return hit;
    }

    bool limitActive(const int* actDev, int nActDev, double* vnew, const double* vold) const noexcept {
        bool hit = false;
        for (int i = 0; i < nActDev; ++i) hit |= limitOneDevice(dev_[size_t(actDev[i])], vnew, vold);
        return hit;
    }

    bool refreshJFull() noexcept {
        luValid_ = false;
        const size_t n = size_t(nv);
        for (int q = 0; q < nv; ++q) {
            const double* kq = Km_.data() + size_t(q) * n;
            double* jq = Jlu_.data() + size_t(q) * n;
            for (int l0 = 0; l0 < nv; ) {
                const int nb = bsz_[size_t(l0)];
                if (nb == 1) {
                    jq[l0] = -(kq[l0] * Ji_[size_t(l0) * n + size_t(l0)]);
                } else {
                    const double k0 = kq[l0], k1 = kq[l0 + 1];
                    const double* j0 = Ji_.data() + size_t(l0) * n + size_t(l0);
                    const double* j1 = j0 + n;
                    jq[l0] = -(k0 * j0[0] + k1 * j1[0]);
                    jq[l0 + 1] = -(k0 * j0[1] + k1 * j1[1]);
                }
                l0 += nb;
            }
            jq[q] -= 1.0;
        }
        for (int k = 0; k < nv; ++k) {
            double* rk = Jlu_.data() + size_t(k) * n;
            int pv = k;
            double best = std::fabs(rk[k]);
            if (!std::isfinite(best)) return false;
            for (int i = k + 1; i < nv; ++i) {
                const double av = std::fabs(Jlu_[size_t(i) * n + size_t(k)]);
                if (!std::isfinite(av)) return false;
                if (av > best) { best = av; pv = i; }
            }
            if (best < 1e-30 || !std::isfinite(best)) return false;
            jpiv_[size_t(k)] = pv;
            if (pv != k) {
                double* rp = Jlu_.data() + size_t(pv) * n;
                for (int j = 0; j < nv; ++j) std::swap(rk[j], rp[j]);
            }
            const double d = rk[k];
            const double inv = 1.0 / d;
            if (!std::isfinite(inv)) return false;
            invd_[size_t(k)] = inv;
            for (int i = k + 1; i < nv; ++i) {
                double* ri = Jlu_.data() + size_t(i) * n;
                const double f = (ri[k] *= inv);
                if (!std::isfinite(f)) return false;
                if (f != 0.0) {
                    for (int j = k + 1; j < nv; ++j) {
                        ri[j] -= f * rk[j];
                        if (!std::isfinite(ri[j])) return false;
                    }
                }
            }
        }
        luValid_ = true;
        return true;
    }

    void luSolveFull(double* b) const noexcept {
        const size_t n = size_t(nv);
        for (int k = 0; k < nv; ++k) {
            const int pv = jpiv_[size_t(k)];
            if (pv != k) std::swap(b[k], b[pv]);
        }
        for (int i = 0; i < nv; ++i) {
            const double* ri = Jlu_.data() + size_t(i) * n;
            double acc = b[i];
            for (int j = 0; j < i; ++j) acc -= ri[j] * b[j];
            b[i] = acc;
        }
        for (int i = nv - 1; i >= 0; --i) {
            const double* ri = Jlu_.data() + size_t(i) * n;
            double acc = b[i];
            for (int j = i + 1; j < nv; ++j) acc -= ri[j] * b[j];
            b[i] = acc * invd_[size_t(i)];
        }
    }

    double residFull(const double* p, const double* vv) noexcept {
        evalAll(vv, cur_.data(), nullptr);
        double rmax = 0.0;
        for (int q = 0; q < nv; ++q) {
            const double* kq = Km_.data() + size_t(q) * size_t(nv);
            double a = p[q] - vv[q];
            for (int j = 0; j < nv; ++j) a -= kq[j] * cur_[size_t(j)];
            if (!std::isfinite(a)) return 1e300;
            rmax = std::max(rmax, std::fabs(a));
        }
        return rmax;
    }

    bool tryKeptFull(double stepTol) noexcept {
        if (keepWait_ > 0) { --keepWait_; return false; }
        const size_t n = size_t(nv);
        for (int q = 0; q < nv; ++q) dRef_[size_t(q)] = dv_[size_t(q)];
        luSolveFull(dRef_.data());
        double m1 = 0.0, m2 = 0.0;
        for (int q = 0; q < nv; ++q) {
            double a = 0.0;
            const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
            for (int l = b0; l < b1; ++l) a += (Ji_[size_t(q) * n + size_t(l)] - Jf_[size_t(q) * n + size_t(l)]) * dRef_[size_t(l)];
            gtmp_[size_t(q)] = a;
            m1 = std::max(m1, std::fabs(dRef_[size_t(q)]));
        }
        for (int i = 0; i < nv; ++i) {
            double a = 0.0;
            const double* krow = Km_.data() + size_t(i) * n;
            for (int j = 0; j < nv; ++j) a += krow[j] * gtmp_[size_t(j)];
            rRef_[size_t(i)] = a;
        }
        luSolveFull(rRef_.data());
        for (int q = 0; q < nv; ++q) m2 = std::max(m2, std::fabs(rRef_[size_t(q)]));
        if (!(m2 <= 0.25 * m1) || !(m2 * m2 <= 1e-3 * stepTol * m1)) {
            keepWait_ = keepBack_;
            keepBack_ = std::min(2 * keepBack_, 16);
            return false;
        }
        for (int q = 0; q < nv; ++q) dv_[size_t(q)] = dRef_[size_t(q)] + rRef_[size_t(q)];
        keepBack_ = 1;
        return true;
    }

    bool newtonFull(const double* p, int maxiter, double tol, bool damped, double stepTol = 0.0) noexcept {
        const size_t n = size_t(nv);
        double prev = 1e300;
        for (int it = 1; it <= maxiter; ++it) {
            const bool needJ = it == 1 || !luValid_ || damped || (it == 2 && prev > 1e-2);
            evalAll(v_.data(), cur_.data(), needJ ? Ji_.data() : nullptr);
            double rmax = 0.0;
            bool fin = true;
            for (int q = 0; q < nv; ++q) {
                const double* kq = Km_.data() + size_t(q) * n;
                double kc = 0.0;
                for (int j = 0; j < nv; ++j) kc += kq[j] * cur_[size_t(j)];
                const double acc = p[q] - v_[size_t(q)] - kc;
                dv_[size_t(q)] = -acc;
                fin &= std::isfinite(acc);
                rmax = std::max(rmax, std::fabs(acc));
            }
            if (!fin) { ++stats.samples; stats.newtonIters += it; ++stats.fails; return false; }
            if (needJ) {
                for (int q = 0; q < nv; ++q) vJ_[size_t(q)] = v_[size_t(q)];
                if (it != 1 || damped || stepTol <= 0.0 || !luValid_ || !jfOk_ || !tryKeptFull(stepTol)) {
                    if (!refreshJFull()) { ++stats.samples; stats.newtonIters += it; ++stats.fails; return false; }
                    std::memcpy(Jf_.data(), Ji_.data(), sizeof(double) * n * n);
                    jfOk_ = true;
                    luSolveFull(dv_.data());
                }
            } else {
                luSolveFull(dv_.data());
            }
            for (int q = 0; q < nv; ++q) vn_[size_t(q)] = v_[size_t(q)] + dv_[size_t(q)];
            bool clamped = limitAll(vn_.data(), v_.data());
            if (damped) {
                double rn = residFull(p, vn_.data());
                double lam = 1.0;
                while (lam > 1e-4 && !(rn < rmax)) {
                    lam *= 0.5;
                    for (int q = 0; q < nv; ++q) vn_[size_t(q)] = v_[size_t(q)] + lam * dv_[size_t(q)];
                    limitAll(vn_.data(), v_.data());
                    rn = residFull(p, vn_.data());
                }
                clamped = true;
            }
            double dmax = 0.0;
            bool fin2 = true;
            for (int q = 0; q < nv; ++q) {
                fin2 &= std::isfinite(vn_[size_t(q)]);
                dmax = std::max(dmax, std::fabs(vn_[size_t(q)] - v_[size_t(q)]));
            }
            if (!fin2) { ++stats.samples; stats.newtonIters += it; ++stats.fails; return false; }
            std::swap(v_, vn_);
            if (stepTol > 0.0 && !clamped && luValid_) {
                double e = 0.0;
                for (int q = 0; q < nv; ++q) {
                    const double ad = std::fabs(dv_[size_t(q)]);
                    const double span = std::fabs(vn_[size_t(q)] - vJ_[size_t(q)]) + 0.5 * ad;
                    e = std::max(e, curv_[size_t(q)] * ad * span);
                    if (e >= stepTol) break;
                }
                if (e < stepTol) {
                    for (int q = 0; q < nv; ++q) {
                        double a = 0.0;
                        const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
                        for (int l = b0; l < b1; ++l) a += Ji_[size_t(q) * n + size_t(l)] * dv_[size_t(l)];
                        cur_[size_t(q)] += a;
                    }
                    curOk_ = true;
                    ++stats.samples;
                    stats.newtonIters += it;
                    return true;
                }
            }
            if (dmax < tol && rmax < 1e-8) {
                ++stats.samples;
                stats.newtonIters += it;
                curOk_ = false;
                return true;
            }
            if (clamped || dmax > 0.25 * prev) luValid_ = false;
            prev = dmax;
        }
        ++stats.samples;
        stats.newtonIters += maxiter;
        ++stats.fails;
        return false;
    }

    bool sourceStep() noexcept {
        for (int n : {4, 32}) {
            for (int q = 0; q < nv; ++q) v_[size_t(q)] = vprev_[size_t(q)];
            luValid_ = false;
            evalAll(v_.data(), cur_.data(), nullptr);
            for (int q = 0; q < nv; ++q) {
                double kc = 0.0;
                const double* kq = Km_.data() + size_t(q) * size_t(nv);
                for (int j = 0; j < nv; ++j) kc += kq[j] * cur_[size_t(j)];
                vsave_[size_t(q)] = v_[size_t(q)] + kc;
            }
            bool ok = true;
            for (int k = 1; k <= n && ok; ++k) {
                const double a = double(k) / double(n);
                for (int q = 0; q < nv; ++q) vpp_[size_t(q)] = vsave_[size_t(q)] + a * (pin_[size_t(q)] - vsave_[size_t(q)]);
                const long f0 = stats.fails, s0 = stats.samples;
                ok = newtonFull(vpp_.data(), 60, kDefaultNewtonTol, false, 0.0);
                if (!ok) {
                    stats.fails = f0;
                    stats.samples = s0;
                    for (int q = 0; q < nv; ++q) v_[size_t(q)] = vprev_[size_t(q)];
                    luValid_ = false;
                } else {
                    stats.samples = s0;
                }
            }
            for (int q = 0; q < nv; ++q) vpp_[size_t(q)] = vprev_[size_t(q)];
            if (ok) {
                --stats.fails;
                curOk_ = false;
                return true;
            }
        }
        return false;
    }

    void solveFullPorts() noexcept {
        for (int q = 0; q < nv; ++q) {
            double vex = kDefaultStepTol > 0.0
                ? 3.0 * (v_[size_t(q)] - vprev_[size_t(q)]) + vpp_[size_t(q)]
                : 2.0 * v_[size_t(q)] - vprev_[size_t(q)];
            if (!std::isfinite(vex)) vex = v_[size_t(q)];
            vEx_[size_t(q)] = vex;
            vn_[size_t(q)] = vex;
            vpp_[size_t(q)] = vprev_[size_t(q)];
            vprev_[size_t(q)] = v_[size_t(q)];
        }
        limitAll(vn_.data(), v_.data());
        std::swap(v_, vn_);
        curOk_ = false;
        if (!newtonFull(pin_.data(), 100, kDefaultNewtonTol, false, kDefaultStepTol)) {
            for (int q = 0; q < nv; ++q) v_[size_t(q)] = vprev_[size_t(q)];
            luValid_ = false;
            --stats.fails;
            --stats.samples;
            if (!newtonFull(pin_.data(), 200, kDefaultNewtonTol, true, 0.0) && !sourceStep()) {
                for (int q = 0; q < nv; ++q) v_[size_t(q)] = vprev_[size_t(q)];
                curOk_ = false;
            }
        }
        bool vOk = true;
        for (int q = 0; q < nv; ++q) vOk &= std::isfinite(v_[size_t(q)]) && std::fabs(v_[size_t(q)]) < 1e5;
        if (!vOk) {
            for (int q = 0; q < nv; ++q) v_[size_t(q)] = vprev_[size_t(q)];
            luValid_ = false;
            curOk_ = false;
        }
        if (!curOk_) evalAll(v_.data(), cur_.data(), nullptr);
    }

    bool dcNewton(const double* p) noexcept {
        vsave_ = v_;
        if (newtonFull(p, 200, 1e-10, false)) return true;
        v_ = vsave_;
        vprev_ = vsave_;
        vpp_ = vsave_;
        luValid_ = false;
        return newtonFull(p, 200, 1e-10, true);
    }

    bool solveDC() {
        for (auto& d : dev_) if (d.kind == 2) { d.p[2] = 0.0; d.p[4] = 0.0; }
        if (!rebuild(0.0)) return false;
        luValid_ = false;
        std::fill(v_.begin(), v_.end(), 0.0);
        bool ok = (nv == 0);
        for (int steps = 20; steps <= 200 && !ok; steps *= 10) {
            std::fill(v_.begin(), v_.end(), 0.0);
            for (int st = 1; st <= steps; ++st) {
                const double a = double(st) / double(steps);
                for (int q = 0; q < nv; ++q) pin_[size_t(q)] = a * Pdc_[size_t(q)];
                luValid_ = false;
                ok = dcNewton(pin_.data());
            }
        }
        if (!ok) return false;
        evalAll(v_.data(), cur_.data(), nullptr);
        for (int i = 0; i < M; ++i) {
            double acc = X_[size_t(i) * size_t(nr) + 1];
            for (int q = 0; q < nv; ++q) acc -= X_[size_t(i) * size_t(nr) + size_t(2 + ns + q)] * cur_[size_t(q)];
            if (!std::isfinite(acc)) return false;
            xdc_[size_t(i)] = acc;
        }
        for (auto& d : dev_) {
            if (d.kind == 2) {
                double im = 0.0;
                for (size_t j = 0; j < d.wpos.size(); ++j) im += d.wratio[j] * xdc_[size_t(d.wpos[j])];
                if (!std::isfinite(im)) return false;
                d.p[2] = d.p[1] * im;
                if (!std::isfinite(d.p[2])) return false;
            }
        }
        vdc_ = v_;
        vprev_ = v_;
        vpp_ = v_;
        if (!rebuild(2.0 * fs)) return false;
        luValid_ = false;
        for (int a = 0; a < ns; ++a) {
            double acc = 0.0;
            for (int i = 0; i < M; ++i) acc += Qm_[size_t(a) * size_t(M) + size_t(i)] * xdc_[size_t(i)];
            const double sa = K * acc;
            if (!std::isfinite(sa)) return false;
            s_[size_t(a)] = sa;
        }
        for (int q = 0; q < nv; ++q) {
            if (!std::isfinite(vdc_[size_t(q)])) return false;
        }
        sdc_ = s_;
        devdc_ = dev_;
        buildSchurDC();
        stats = SchurBlockStats{};
        return ok;
    }

    void buildSchurDC() noexcept {
        schurReady = false;
        if (nv > 0) {
            evalAll(vdc_.data(), curDc_.data(), Ji_.data());
            ydc_ = Ddc_;
            for (int j = 0; j < ns; ++j) ydc_ += DU_[size_t(j)] * sdc_[size_t(j)];
            for (int q = 0; q < nv; ++q) ydc_ -= DN_[size_t(q)] * curDc_[size_t(q)];
        } else {
            ydc_ = Ddc_;
            for (int j = 0; j < ns; ++j) ydc_ += DU_[size_t(j)] * sdc_[size_t(j)];
        }
        if (!std::isfinite(ydc_)) return;
        if (nv == 0) {
            schurReady = true;
            return;
        }
        JiDc_ = Ji_;
        if (!refreshJFull()) return; // Jlu_ = -(I + Km * Ji0)

        // Bv = (I + Km * Ji0)^-1 * Pu
        for (int q = 0; q < nv; ++q) Bv_[size_t(q)] = -Pu_[size_t(q)];
        luSolveFull(Bv_.data());
        for (int q = 0; q < nv; ++q) if (!std::isfinite(Bv_[size_t(q)])) return;

        // Av = (I + Km * Ji0)^-1 * PU
        for (int j = 0; j < ns; ++j) {
            for (int q = 0; q < nv; ++q) rfp_[size_t(q)] = -PU_[size_t(q) * size_t(ns) + size_t(j)];
            luSolveFull(rfp_.data());
            for (int q = 0; q < nv; ++q) {
                if (!std::isfinite(rfp_[size_t(q)])) return;
                Av_[size_t(q) * size_t(ns) + size_t(j)] = rfp_[size_t(q)];
            }
        }

        // Linear state-space Dlin, Blin, Clin, Alin
        for (int q = 0; q < nv; ++q) {
            double a = 0.0;
            const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
            for (int l = b0; l < b1; ++l) a += Ji_[size_t(q) * size_t(nv) + size_t(l)] * Bv_[size_t(l)];
            if (!std::isfinite(a)) return;
            dv_[size_t(q)] = a;
        }
        Dlin_ = Du_;
        for (int q = 0; q < nv; ++q) Dlin_ -= DN_[size_t(q)] * dv_[size_t(q)];
        if (!std::isfinite(Dlin_)) return;
        for (int i = 0; i < ns; ++i) {
            double a = Su_[size_t(i)];
            const double* snRow = SN_.data() + size_t(i) * size_t(nv);
            for (int q = 0; q < nv; ++q) a -= snRow[q] * dv_[size_t(q)];
            if (!std::isfinite(a)) return;
            Blin_[size_t(i)] = a;
        }
        for (int j = 0; j < ns; ++j) {
            for (int q = 0; q < nv; ++q) {
                double a = 0.0;
                const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
                for (int l = b0; l < b1; ++l) a += Ji_[size_t(q) * size_t(nv) + size_t(l)] * Av_[size_t(l) * size_t(ns) + size_t(j)];
                if (!std::isfinite(a)) return;
                rfp_[size_t(q)] = a;
            }
            double cj = DU_[size_t(j)];
            for (int q = 0; q < nv; ++q) cj -= DN_[size_t(q)] * rfp_[size_t(q)];
            if (!std::isfinite(cj)) return;
            Clin_[size_t(j)] = cj;
            for (int i = 0; i < ns; ++i) {
                double a = SU_[size_t(i) * size_t(ns) + size_t(j)];
                const double* snRow = SN_.data() + size_t(i) * size_t(nv);
                for (int q = 0; q < nv; ++q) a -= snRow[q] * rfp_[size_t(q)];
                if (!std::isfinite(a)) return;
                Alin_[size_t(i) * size_t(ns) + size_t(j)] = a;
            }
        }

        // Full DC Schur complement: M_schur = (I + Km * Ji0)^-1 * Km, Y_schur, S_schur
        std::fill_n(colNormM_.data(), nv, 0.0);
        for (int col = 0; col < nv; ++col) {
            for (int q = 0; q < nv; ++q) rfp_[size_t(q)] = -Km_[size_t(q) * size_t(nv) + size_t(col)];
            luSolveFull(rfp_.data());
            double cn = 0.0;
            for (int q = 0; q < nv; ++q) {
                if (!std::isfinite(rfp_[size_t(q)])) return;
                Mschur_[size_t(q) * size_t(nv) + size_t(col)] = rfp_[size_t(q)];
                cn = std::max(cn, std::fabs(rfp_[size_t(q)]));
            }
            if (!std::isfinite(cn)) return;
            colNormM_[size_t(col)] = cn;
            for (int q = 0; q < nv; ++q) {
                double a = (q == col) ? 1.0 : 0.0;
                const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
                for (int l = b0; l < b1; ++l) a -= Ji_[size_t(q) * size_t(nv) + size_t(l)] * rfp_[size_t(l)];
                if (!std::isfinite(a)) return;
                dv_[size_t(q)] = a;
            }
            double yc = 0.0;
            for (int q = 0; q < nv; ++q) yc -= DN_[size_t(q)] * dv_[size_t(q)];
            if (!std::isfinite(yc)) return;
            Yschur_[size_t(col)] = yc;
            for (int i = 0; i < ns; ++i) {
                double sc = 0.0;
                const double* snRow = SN_.data() + size_t(i) * size_t(nv);
                for (int q = 0; q < nv; ++q) sc -= snRow[q] * dv_[size_t(q)];
                if (!std::isfinite(sc)) return;
                Sschur_[size_t(i) * size_t(nv) + size_t(col)] = sc;
            }
        }

        ncore_ = 0;
        for (const auto& d : dev_) {
            if (d.kind == 2 && ncore_ < kMaxCore) {
                corePort_[size_t(ncore_)] = d.k;
                cLs_[size_t(ncore_)] = d.p[0];
                cL_[size_t(ncore_)] = d.p[1];
                cL0_[size_t(ncore_)] = d.p[2];
                ++ncore_;
            }
        }
        luValid_ = false;
        jfOk_ = false;
        jredLuValid_ = false;
        schurReady = true;
    }

    // Factor na x na reduced Jacobian into JredLu_/jredPiv_/jredInvd_ (zero heap allocs)
    bool factorReducedLU(int na) noexcept {
        jredLuValid_ = false;
        const size_t nas = (na > 0) ? size_t(na) : 0;
        if (na <= 0 || na > nv || nas * nas > JredLu_.size()) return false;
        for (int k = 0; k < na; ++k) {
            int pv = k;
            double best = std::fabs(JredLu_[size_t(k) * nas + size_t(k)]);
            if (!std::isfinite(best)) return false;
            for (int i = k + 1; i < na; ++i) {
                const double av = std::fabs(JredLu_[size_t(i) * nas + size_t(k)]);
                if (!std::isfinite(av)) return false;
                if (av > best) { best = av; pv = i; }
            }
            if (best < 1e-30 || !std::isfinite(best)) return false;
            jredPiv_[size_t(k)] = pv;
            if (pv != k) {
                for (int j = 0; j < na; ++j) std::swap(JredLu_[size_t(k) * nas + size_t(j)], JredLu_[size_t(pv) * nas + size_t(j)]);
            }
            const double inv = 1.0 / JredLu_[size_t(k) * nas + size_t(k)];
            if (!std::isfinite(inv)) return false;
            jredInvd_[size_t(k)] = inv;
            for (int i = k + 1; i < na; ++i) {
                double* ri = JredLu_.data() + size_t(i) * nas;
                const double* rk = JredLu_.data() + size_t(k) * nas;
                const double f = (ri[k] *= inv);
                if (!std::isfinite(f)) return false;
                if (f != 0.0) {
                    for (int j = k + 1; j < na; ++j) {
                        ri[j] -= f * rk[j];
                        if (!std::isfinite(ri[j])) return false;
                    }
                }
            }
        }
        jredLuValid_ = true;
        return true;
    }

    bool solveReducedLU(int na, double* rhs) const noexcept {
        if (!jredLuValid_ || na <= 0 || na > nv) return false;
        const size_t nas = size_t(na);
        for (int k = 0; k < na; ++k) {
            const int pv = jredPiv_[size_t(k)];
            if (pv != k) std::swap(rhs[k], rhs[pv]);
        }
        for (int i = 0; i < na; ++i) {
            const double* ri = JredLu_.data() + size_t(i) * nas;
            double acc = rhs[i];
            for (int j = 0; j < i; ++j) acc -= ri[j] * rhs[j];
            rhs[i] = acc;
        }
        for (int i = na - 1; i >= 0; --i) {
            const double* ri = JredLu_.data() + size_t(i) * nas;
            double acc = rhs[i];
            for (int j = i + 1; j < na; ++j) acc -= ri[j] * rhs[j];
            rhs[i] = acc * jredInvd_[size_t(i)];
            if (!std::isfinite(rhs[i])) return false;
        }
        return true;
    }

    // Solve one sample causally using the block's shared union active set A (0 < na < nv).
    // Reuses the factored na x na reduced LU across iterations & samples in the block,
    // refactoring only when residual reduction stalls or Jacobian drifts.
    bool solveReducedSample(double u, int na, int nActDev, int nInactDev, double& yOut) noexcept {
        const size_t nas = size_t(na);
        const size_t nvs = size_t(nv);

        // Compute causal ds and dvLin from true state s_
        for (int i = 0; i < ns; ++i) ds_[size_t(i)] = s_[size_t(i)] - sdc_[size_t(i)];
        for (int q = 0; q < nv; ++q) {
            double a = Bv_[size_t(q)] * u;
            const double* avRow = Av_.data() + size_t(q) * size_t(ns);
            for (int j = 0; j < ns; ++j) a += avRow[j] * ds_[size_t(j)];
            if (!std::isfinite(a)) { ++stats.nonFinite; return false; }
            dvLin_[size_t(q)] = a;
            const double vl = vdc_[size_t(q)] + a;
            vLinBlk_[size_t(q)] = vl;
            vn_[size_t(q)] = vl;
            vRefBlk_[size_t(q)] = vl;
        }

        // Warm-start active ports with cubic/linear extrapolation clamped via pnjlim
        for (int a = 0; a < na; ++a) {
            const int q = blkIdx_[size_t(a)];
            vn_[size_t(q)] = 3.0 * (v_[size_t(q)] - vprev_[size_t(q)]) + vpp_[size_t(q)];
            vRefBlk_[size_t(q)] = v_[size_t(q)];
        }
        limitActive(blkActDev_.data(), nActDev, vn_.data(), vRefBlk_.data());
        for (int a = 0; a < na; ++a) va_[size_t(a)] = vn_[size_t(blkIdx_[size_t(a)])];

        bool converged = false;
        double prevDmax = 1e300;
        double prevRmax = 1e300;
        bool dxValidAtVa = false;

        for (int it = 1; it <= 24; ++it) {
            ++stats.newtonIters;
            for (int a = 0; a < na; ++a) vn_[size_t(blkIdx_[size_t(a)])] = va_[size_t(a)];

            // Refactor only when cache invalid, stalling, or line-search needed
            const bool needJ = !jredLuValid_ || (it >= 2 && (prevDmax > 0.25 * prevRmax || prevRmax > 1e-2));

            // Zero only active-device Jacobian blocks when refactoring, and evaluate ONLY active devices
            if (needJ) {
                for (int di = 0; di < nActDev; ++di) {
                    const auto& d = dev_[size_t(blkActDev_[size_t(di)])];
                    const int b0 = d.k, b1 = b0 + bsz_[size_t(b0)];
                    for (int r = b0; r < b1; ++r) {
                        for (int c_ = b0; c_ < b1; ++c_) Ji_[size_t(r) * nvs + size_t(c_)] = 0.0;
                    }
                    evalOneDevice(d, vn_.data(), cur_.data(), Ji_.data());
                }
            } else {
                for (int di = 0; di < nActDev; ++di) {
                    evalOneDevice(dev_[size_t(blkActDev_[size_t(di)])], vn_.data(), cur_.data(), nullptr);
                }
            }

            // Compute nonlinear current residual dx_a = i_a(va) - i_dc_a - J_i0_a * (va - v_dc_a)
            for (int a = 0; a < na; ++a) {
                const int q = blkIdx_[size_t(a)];
                double lin_i = curDc_[size_t(q)];
                const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
                for (int l = b0; l < b1; ++l) lin_i += JiDc_[size_t(q) * nvs + size_t(l)] * (vn_[size_t(l)] - vdc_[size_t(l)]);
                dx_[size_t(a)] = cur_[size_t(q)] - lin_i;
            }

            // Residual: r_a = vLin_a - va_a - sum_b M_AA[a,b] * dx_b
            double rmax = 0.0;
            for (int a = 0; a < na; ++a) {
                const int qa = blkIdx_[size_t(a)];
                const double* maRow = MAA_.data() + size_t(a) * nas;
                double acc = vLinBlk_[size_t(qa)] - va_[size_t(a)];
                for (int b = 0; b < na; ++b) {
#ifdef MUTATE_SCHUR_SIGN
                    acc += maRow[b] * dx_[size_t(b)];
#else
                    acc -= maRow[b] * dx_[size_t(b)];
#endif
                }
                if (!std::isfinite(acc)) { ++stats.nonFinite; return false; }
                F_[size_t(a)] = -acc;
                rmax = std::max(rmax, std::fabs(acc));
            }

            // Early exit before refactor/solve if warm start already satisfied residual < 1e-8 & tiny step
            if (it == 1 && rmax < 1e-11) {
                converged = true;
                dxValidAtVa = true;
                break;
            }

            if (needJ) {
                // Reduced Jacobian: J_red[a,c] = delta_{ac} + sum_{b in blk(c)} M_AA[a,b] * (Ji[qb,qc] - JiDc[qb,qc])
                for (int a = 0; a < na; ++a) {
                    const double* maRow = MAA_.data() + size_t(a) * nas;
                    double* jRow = JredLu_.data() + size_t(a) * nas;
                    for (int c_ = 0; c_ < na; ++c_) {
                        const int qc = blkIdx_[size_t(c_)];
                        const int b0 = blk_[size_t(qc)], b1 = b0 + bsz_[size_t(qc)];
                        double acc = (a == c_) ? 1.0 : 0.0;
                        for (int qb = b0; qb < b1; ++qb) {
                            const int b = blkInvIdx_[size_t(qb)];
                            if (b >= 0) {
                                const double dj = Ji_[size_t(qb) * nvs + size_t(qc)] - JiDc_[size_t(qb) * nvs + size_t(qc)];
#ifdef MUTATE_SCHUR_SIGN
                                acc -= maRow[b] * dj;
#else
                                acc += maRow[b] * dj;
#endif
                            }
                        }
                        jRow[c_] = acc;
                    }
                }
                if (!factorReducedLU(na)) return false;
                for (int a = 0; a < na; ++a) jredVa_[size_t(a)] = va_[size_t(a)];
            }

            if (!solveReducedLU(na, F_.data())) {
                jredLuValid_ = false;
                return false;
            }

            double stepMax = 0.0;
            for (int a = 0; a < na; ++a) stepMax = std::max(stepMax, std::fabs(F_[size_t(a)]));

            double alpha = 1.0;
            bool clamped = false;
            for (int ls = 0; ls < 4; ++ls) {
                clamped = false;
                for (int a = 0; a < na; ++a) {
                    const int q = blkIdx_[size_t(a)];
                    vn_[size_t(q)] = va_[size_t(a)] - alpha * F_[size_t(a)];
                    vRefBlk_[size_t(q)] = va_[size_t(a)];
                }
                clamped = limitActive(blkActDev_.data(), nActDev, vn_.data(), vRefBlk_.data());
                if (stepMax <= 0.05 || ls == 3) break;
                for (int di = 0; di < nActDev; ++di) {
                    evalOneDevice(dev_[size_t(blkActDev_[size_t(di)])], vn_.data(), cur_.data(), nullptr);
                }
                for (int a = 0; a < na; ++a) {
                    const int q = blkIdx_[size_t(a)];
                    double lin_i = curDc_[size_t(q)];
                    const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
                    for (int l = b0; l < b1; ++l) lin_i += JiDc_[size_t(q) * nvs + size_t(l)] * (vn_[size_t(l)] - vdc_[size_t(l)]);
                    dx_[size_t(a)] = cur_[size_t(q)] - lin_i;
                }
                double rtry = 0.0;
                bool okTry = true;
                for (int a = 0; a < na; ++a) {
                    const int qa = blkIdx_[size_t(a)];
                    const double* maRow = MAA_.data() + size_t(a) * nas;
                    double acc = vLinBlk_[size_t(qa)] - vn_[size_t(qa)];
                    for (int b = 0; b < na; ++b) {
#ifdef MUTATE_SCHUR_SIGN
                        acc += maRow[b] * dx_[size_t(b)];
#else
                        acc -= maRow[b] * dx_[size_t(b)];
#endif
                    }
                    if (!std::isfinite(acc)) { okTry = false; break; }
                    rtry = std::max(rtry, std::fabs(acc));
                }
                if (okTry && (rtry < rmax || rtry < residTol_)) break;
                alpha *= 0.5;
            }

            double dmax = 0.0;
            for (int a = 0; a < na; ++a) {
                const double nv_a = vn_[size_t(blkIdx_[size_t(a)])];
                if (!std::isfinite(nv_a)) { ++stats.nonFinite; return false; }
                dmax = std::max(dmax, std::fabs(nv_a - va_[size_t(a)]));
                va_[size_t(a)] = nv_a;
            }
            if (dmax < kDefaultNewtonTol && rmax < residTol_) {
                converged = true;
                dxValidAtVa = (stepMax > 0.05); // if ls ran, dx_ is at vn_; otherwise refresh once below
                if (!dxValidAtVa) {
                    // Use already-converged dx_ (change dmax < 1e-10)
                    dxValidAtVa = true;
                }
                break;
            }
            // If cached LU failed to contract rapidly, invalidate so next iter refactors
            if (clamped || (!needJ && dmax > 0.25 * prevDmax)) {
                jredLuValid_ = false;
            }
            prevDmax = dmax;
            prevRmax = rmax;
        }
        if (!converged) {
            jredLuValid_ = false;
            return false;
        }

        // Only re-eval active devices if dx_ wasn't freshly computed at va_
        for (int a = 0; a < na; ++a) vn_[size_t(blkIdx_[size_t(a)])] = va_[size_t(a)];
        if (!dxValidAtVa) {
            for (int di = 0; di < nActDev; ++di) {
                evalOneDevice(dev_[size_t(blkActDev_[size_t(di)])], vn_.data(), cur_.data(), nullptr);
            }
            for (int a = 0; a < na; ++a) {
                const int q = blkIdx_[size_t(a)];
                double lin_i = curDc_[size_t(q)];
                const int b0 = blk_[size_t(q)], b1 = b0 + bsz_[size_t(q)];
                for (int l = b0; l < b1; ++l) lin_i += JiDc_[size_t(q) * nvs + size_t(l)] * (vn_[size_t(l)] - vdc_[size_t(l)]);
                dx_[size_t(a)] = cur_[size_t(q)] - lin_i;
            }
        }

        // Reconstruct inactive ports: d_q = dvLin_q - sum_b M[q, idx[b]] * dx_b
        for (int q = 0; q < nv; ++q) {
            if (blkAct_[size_t(q)]) continue;
            const double* mRow = Mschur_.data() + size_t(q) * nvs;
            double d = dvLin_[size_t(q)];
            for (int b = 0; b < na; ++b) {
#ifdef MUTATE_SCHUR_SIGN
                d += mRow[blkIdx_[size_t(b)]] * dx_[size_t(b)];
#else
                d -= mRow[blkIdx_[size_t(b)]] * dx_[size_t(b)];
#endif
            }
            if (!std::isfinite(d)) { ++stats.nonFinite; return false; }
#ifndef MUTATE_SKIP_INACTIVE_CHECK
            const double sc = invScale_[size_t(q)];
            if ((sc > 0.0 && std::fabs(d) * sc >= theta_) || (!coreIsLin_[size_t(q)] && vdc_[size_t(q)] + d > 0.3)) {
                ++stats.inactiveCrossings;
                return false;
            }
#endif
            vn_[size_t(q)] = vdc_[size_t(q)] + d;
        }

#ifndef MUTATE_SKIP_INACTIVE_CHECK
        // Fast O(nInact) infinity-norm upper bound on ||M * dx_I||_inf;
        // falls back to exact matvec only if the bound reaches residTol_.
        if (checkInactiveNl_ && nInactDev > 0) {
            double rBound = 0.0;
            for (int di = 0; di < nInactDev; ++di) {
                const auto& d = dev_[size_t(blkInactDev_[size_t(di)])];
                evalOneDevice(d, vn_.data(), curTry_.data(), nullptr);
                const int b0 = d.k, b1 = b0 + bsz_[size_t(b0)];
                for (int q = b0; q < b1; ++q) {
                    double lin_i = curDc_[size_t(q)];
                    for (int l = b0; l < b1; ++l) lin_i += JiDc_[size_t(q) * nvs + size_t(l)] * (vn_[size_t(l)] - vdc_[size_t(l)]);
                    const double dxq = curTry_[size_t(q)] - lin_i;
                    dxTry_[size_t(q)] = dxq;
                    rBound += colNormM_[size_t(q)] * std::fabs(dxq);
                }
            }
            if (!std::isfinite(rBound)) { ++stats.nonFinite; return false; }
            if (rBound >= residTol_) {
                double rFull = 0.0;
                for (int q = 0; q < nv; ++q) {
                    const double* mRow = Mschur_.data() + size_t(q) * nvs;
                    double mr = 0.0;
                    for (int di = 0; di < nInactDev; ++di) {
                        const auto& d = dev_[size_t(blkInactDev_[size_t(di)])];
                        const int b0 = d.k, b1 = b0 + bsz_[size_t(b0)];
                        for (int l = b0; l < b1; ++l) mr += mRow[l] * dxTry_[size_t(l)];
                    }
                    if (!std::isfinite(mr)) { ++stats.nonFinite; return false; }
                    rFull = std::max(rFull, std::fabs(mr));
                }
                if (rFull >= residTol_) {
                    ++stats.residFailures;
                    return false;
                }
            }
        }
#else
        (void)nInactDev;
#endif

        // Reconstruct output y and next state s2 causally
        double y = ydc_ + Dlin_ * u;
        for (int j = 0; j < ns; ++j) y += Clin_[size_t(j)] * ds_[size_t(j)];
#ifdef MUTATE_SCHUR_SIGN
        for (int b = 0; b < na; ++b) y -= YA_[size_t(b)] * dx_[size_t(b)];
#else
        for (int b = 0; b < na; ++b) y += YA_[size_t(b)] * dx_[size_t(b)];
#endif

        bool ok = std::isfinite(y) && std::fabs(y) < 1e6;
        for (int i = 0; i < ns; ++i) {
            double acc = sdc_[size_t(i)] + Blin_[size_t(i)] * u;
            const double* alRow = Alin_.data() + size_t(i) * size_t(ns);
            for (int j = 0; j < ns; ++j) acc += alRow[j] * ds_[size_t(j)];
            const double* saRow = SA_.data() + size_t(i) * nas;
#ifdef MUTATE_SCHUR_SIGN
            for (int b = 0; b < na; ++b) acc -= saRow[b] * dx_[size_t(b)];
#else
            for (int b = 0; b < na; ++b) acc += saRow[b] * dx_[size_t(b)];
#endif
            s2_[size_t(i)] = acc;
            ok &= std::isfinite(acc) && std::fabs(acc) < 1e7;
        }
        if (!ok) { ++stats.nonFinite; return false; }

        ++stats.samples;
        std::swap(s_, s2_);
        for (int q = 0; q < nv; ++q) {
            vpp_[size_t(q)] = vprev_[size_t(q)];
            vprev_[size_t(q)] = v_[size_t(q)];
            v_[size_t(q)] = vn_[size_t(q)];
        }
        yOut = y;
        return true;
    }
};

} // namespace gmkrd
