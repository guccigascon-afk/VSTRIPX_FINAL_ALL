// mosfet_dk_extreme_guards.hpp — W13-T2 hardened MOSFET DK guards (C++17, header-only, RT-safe).
// Closes the 4 residual extreme-double edge cases from PR #137 (s13c_mosfet_dk_nodal):
//   1. eval4Term     — terminal/gmin/Jacobian overflow & subnormal sanitization (fail-closed finite)
//   2. pnjlim        — two_vt overflow bypass fix + dv/ratio/log guards (finite SPICE3 limiting)
//   3. kp_w_guard    — overflow/underflow-safe kp * w / l scaling with log-domain fallback
//   4. CapCompanion  — guarded prepare/resetDC/current/commit/stamp (prevents hist poisoning)
//
// Zero heap allocations (rt_allocs = 0), noexcept throughout.

#ifndef GMK_W13_MOSFET_DK_EXTREME_GUARDS_H
#define GMK_W13_MOSFET_DK_EXTREME_GUARDS_H

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>

namespace gmk_w13_mosfet {

inline constexpr double kVt27 = 1.38064852e-23 / 1.6021766208e-19 * 300.15;
inline constexpr double kGminDefault = 1e-12;
inline constexpr double kSqrt2 = 1.41421356237309504880;
inline constexpr double kMinNormal = std::numeric_limits<double>::min();
inline constexpr double kMaxFinite = std::numeric_limits<double>::max();

enum class CapMethod : int {
    Trapezoidal = 0,
    BackwardEuler = 1,
};

enum class MosRegion : int {
    Cutoff = 0,
    Triode = 1,
    Saturation = 2,
    ReverseTriode = 3,
    ReverseSaturation = 4,
    BodyDiodeForward = 5,
};

inline double sanitizeFinite(double x, double fallback = 0.0) noexcept {
    return std::isfinite(x) ? x : fallback;
}

// Guarded kp * (w / l) scaling.
// Avoids spurious 0.0 when intermediate (w / l) or (kp * w) overflows/underflows
// while the true mathematical product kp * w / l is finite and representable.
inline double kp_w_guard(double kp, double w, double l, int mutate_id = 0) noexcept {
    if (mutate_id == 1) {
        // Mutation 1: remove overflow/NaN/sign guards (naive w / l then * kp).
        return (w / l) * kp;
    }
    if (!std::isfinite(kp) || !(kp > 0.0) ||
        !std::isfinite(w) || !(w > 0.0) ||
        !std::isfinite(l) || !(l > 0.0)) {
        return 0.0;
    }
    const double wl = w / l;
    if (std::isfinite(wl) && wl >= kMinNormal) {
        const double beta = kp * wl;
        if (std::isfinite(beta) && beta > 0.0) {
            return beta;
        }
    }
    const double kw = kp * w;
    if (std::isfinite(kw) && kw >= kMinNormal) {
        const double beta = kw / l;
        if (std::isfinite(beta) && beta > 0.0) {
            return beta;
        }
    }
    // Log-domain fallback for extreme magnitudes (e.g. kp=1e-200, w=1e308, l=1e-10).
    const double log_beta = std::log(kp) + std::log(w) - std::log(l);
    if (!std::isfinite(log_beta)) {
        return 0.0;
    }
    if (log_beta > std::log(kMaxFinite)) {
        return 0.0;
    }
    if (log_beta < std::log(std::numeric_limits<double>::denorm_min())) {
        return 0.0;
    }
    const double beta = std::exp(log_beta);
    return (std::isfinite(beta) && beta > 0.0) ? beta : 0.0;
}

// Hardened SPICE3/ngspice pnjlim.
// Fixes residual s13c bug where vt=1e308 overflowed two_vt=2*vt and skipped clamping vnew.
inline double pnjlim(double vnew, double vold, double vt, double vcrit,
                     int mutate_id = 0) noexcept {
    if (mutate_id == 2) {
        // Mutation 2: restore unguarded two_vt overflow bypass on extreme vt.
        if (!std::isfinite(vnew) || !std::isfinite(vold) ||
            !std::isfinite(vt) || !(vt > 0.0) || !std::isfinite(vcrit)) {
            return 0.0;
        }
        const double dv = vnew - vold;
        const double two_vt = 2.0 * vt;
        if (vnew > vcrit && std::isfinite(two_vt) && std::fabs(dv) > two_vt) {
            return vcrit;
        }
        return vnew;
    }
    if (!std::isfinite(vnew) || !std::isfinite(vold) ||
        !std::isfinite(vt) || !(vt > 0.0) || !std::isfinite(vcrit)) {
        return 0.0;
    }
    const double dv = vnew - vold;
    if (!std::isfinite(dv)) {
        return (vnew > vcrit) ? vcrit : sanitizeFinite(vold, 0.0);
    }
    const double two_vt = 2.0 * vt;
    if (vnew > vcrit) {
        if (!std::isfinite(two_vt)) {
            return vcrit;
        }
        if (std::fabs(dv) > two_vt) {
            if (vold > 0.0) {
                const double ratio = dv / vt;
                if (!std::isfinite(ratio)) {
                    return vcrit;
                }
                const double arg = 1.0 + ratio;
                if (!std::isfinite(arg) || !(arg > 0.0)) {
                    return vcrit;
                }
                const double res = vold + vt * std::log(arg);
                return std::isfinite(res) ? res : vcrit;
            }
            const double ratio = vnew / vt;
            if (!std::isfinite(ratio) || !(ratio > 0.0)) {
                return vcrit;
            }
            const double res = std::min(vcrit, vt * std::log(ratio));
            return std::isfinite(res) ? res : vcrit;
        }
    }
    return vnew;
}

inline double expCutoff(double x) noexcept {
    if (!std::isfinite(x)) return 0.0;
    if (x <= -45.0) return 0.0;
    return std::exp((x < 200.0) ? x : 200.0);
}

inline double expm1Cutoff(double x) noexcept {
    if (!std::isfinite(x)) return 0.0;
    if (x <= -45.0) return -1.0;
    return std::expm1((x < 200.0) ? x : 200.0);
}

struct MosfetParams {
    double kp = 2e-5;
    double w = 1.0;
    double l = 1.0;
    double vto = 1.0;
    double lambda = 0.0;
    double is_bd = 0.0;
    double n_bd = 1.0;
    double gamma = 0.0;
    double phi = 0.3;
    double n_sub = 0.0;
    double pol = 1.0;
    double gmin = kGminDefault;
    bool vto_already_unsigned = false;

    bool isValid(int mutate_id = 0) const noexcept {
        if (!(std::isfinite(kp) && kp > 0.0 &&
              std::isfinite(w) && w > 0.0 &&
              std::isfinite(l) && l > 0.0 &&
              std::isfinite(phi) && phi > 0.0 &&
              std::isfinite(n_bd) && n_bd > 0.0 &&
              std::isfinite(lambda) && lambda >= 0.0 &&
              std::isfinite(is_bd) && is_bd >= 0.0 &&
              std::isfinite(gamma) && gamma >= 0.0 &&
              std::isfinite(n_sub) && n_sub >= 0.0 &&
              std::isfinite(gmin) && gmin >= 0.0 &&
              std::isfinite(vto) &&
              std::isfinite(pol))) {
            return false;
        }
        const double beta = kp_w_guard(kp, w, l, mutate_id);
        return std::isfinite(beta) && beta > 0.0;
    }

    double effectivePol() const noexcept {
        if (!std::isfinite(pol)) return 1.0;
        return (pol < 0.0) ? -1.0 : 1.0;
    }

    double effectiveBeta(int mutate_id = 0) const noexcept {
        return kp_w_guard(kp, w, l, mutate_id);
    }

    double effectiveVto() const noexcept {
        if (!std::isfinite(vto)) return 0.0;
        return vto_already_unsigned ? vto : (effectivePol() * vto);
    }

    double bodyDiodeVt() const noexcept {
        const double n = (std::isfinite(n_bd) && n_bd > 0.0) ? n_bd : 1.0;
        const double vt = n * kVt27;
        return (std::isfinite(vt) && vt > 0.0) ? vt : kVt27;
    }
};

struct MosfetEval {
    double id_ch = 0.0;
    double i_bd = 0.0;
    double id_total = 0.0;
    double gm = 0.0;
    double gds = 0.0;
    double gmb = 0.0;
    double g_bd = 0.0;
    double vth_eff = 0.0;
    MosRegion region = MosRegion::Cutoff;
};

struct Mosfet4TermEval {
    double i[4] = {0.0, 0.0, 0.0, 0.0};
    double J[4][4] = {};
    MosfetEval core;
};

inline void smoothOverdrive(double x, double ut, double& s, double& ds) noexcept {
    if (!std::isfinite(x) || !std::isfinite(ut) || !(ut > 0.0)) {
        s = 0.0;
        ds = 0.0;
        return;
    }
    const double a = x / ut;
    if (!std::isfinite(a)) {
        s = (x > 0.0) ? x : 0.0;
        ds = (x > 0.0) ? 1.0 : 0.0;
        return;
    }
    if (a > 36.0) {
        if (a > 80.0) {
            s = x;
            ds = 1.0;
        } else {
            const double e = std::exp(-a);
            s = x + ut * std::log1p(e);
            ds = 1.0 / (1.0 + e);
        }
    } else if (a < -40.0) {
        if (a < -80.0) {
            s = 0.0;
            ds = 0.0;
        } else {
            const double e = std::exp(a);
            s = ut * e;
            ds = e;
        }
    } else {
        const double e = std::exp(a);
        s = ut * std::log1p(e);
        ds = e / (1.0 + e);
    }
    if (!std::isfinite(s) || !std::isfinite(ds)) {
        s = 0.0;
        ds = 0.0;
    }
}

inline void evalVthBody(const MosfetParams& p, double vto_eff, double vsb_local,
                        double& vth, double& dvth_dvsb) noexcept {
    if (std::isfinite(p.gamma) && p.gamma > 0.0 &&
        std::isfinite(p.phi) && p.phi > 0.0 &&
        std::isfinite(vsb_local) && std::isfinite(vto_eff)) {
        const double two_phi = 2.0 * p.phi;
        if (!std::isfinite(two_phi) || !(two_phi > 0.0)) {
            vth = vto_eff;
            dvth_dvsb = 0.0;
            return;
        }
        const double s0 = std::sqrt(two_phi);
        if (vsb_local >= 0.0) {
            const double sum = two_phi + vsb_local;
            if (!std::isfinite(sum) || !(sum > 0.0)) {
                vth = vto_eff;
                dvth_dvsb = 0.0;
                return;
            }
            const double s_arg = std::sqrt(sum);
            vth = vto_eff + p.gamma * (s_arg - s0);
            dvth_dvsb = 0.5 * p.gamma / s_arg;
        } else {
            dvth_dvsb = 0.5 * p.gamma / s0;
            vth = vto_eff + dvth_dvsb * vsb_local;
        }
        if (!std::isfinite(vth) || !std::isfinite(dvth_dvsb)) {
            vth = vto_eff;
            dvth_dvsb = 0.0;
        }
    } else {
        vth = sanitizeFinite(vto_eff, 0.0);
        dvth_dvsb = 0.0;
    }
}

// Compute 0.5 * beta * v * v * scale without premature v*v overflow.
inline bool safeSquareTerm(double beta, double v, double scale, double& out) noexcept {
    const double a = 0.5 * beta * v;
    const double b = v * scale;
    if (std::isfinite(a) && std::isfinite(b)) {
        const double prod = a * b;
        if (std::isfinite(prod)) {
            out = prod;
            return true;
        }
    }
    return false;
}

inline MosfetEval evalIntrinsic(const MosfetParams& p,
                                double vds, double vgs, double vsb, double vbd,
                                int mutate_id = 0) noexcept {
    MosfetEval out;
    if (!p.isValid(mutate_id) ||
        !std::isfinite(vds) || !std::isfinite(vgs) ||
        !std::isfinite(vsb) || !std::isfinite(vbd)) {
        return out;
    }
    const double beta = p.effectiveBeta(mutate_id);
    if (!std::isfinite(beta) || !(beta > 0.0)) {
        return out;
    }
    const double vto_eff = p.effectiveVto();
    const double lam = p.lambda;
    const bool smooth = (p.n_sub > 0.0);
    const double ut_sub = smooth ? (p.n_sub * kVt27) : 0.0;

    double id_ch = 0.0;
    double gm_ch = 0.0;
    double gds_ch = 0.0;
    double gmb_ch = 0.0;
    double vth_eff = vto_eff;
    MosRegion region = MosRegion::Cutoff;
    bool overflow = false;

    if (vds >= 0.0) {
        double dvth_dvsb = 0.0;
        evalVthBody(p, vto_eff, vsb, vth_eff, dvth_dvsb);
        const double vgst_raw = vgs - vth_eff;
        if (!std::isfinite(vgst_raw)) {
            overflow = true;
        } else {
            double vgst = vgst_raw;
            double dvgst = 1.0;
            if (smooth) {
                smoothOverdrive(vgst_raw, ut_sub, vgst, dvgst);
            }
            if (std::isfinite(vgst) && vgst > 0.0) {
                const double lmod = 1.0 + lam * vds;
                if (!std::isfinite(lmod)) {
                    overflow = true;
                } else {
                    double gm_ov = 0.0;
                    if (vgst <= vds) {
                        if (!safeSquareTerm(beta, vgst, lmod, id_ch) ||
                            !safeSquareTerm(beta, vgst, lam, gds_ch)) {
                            overflow = true;
                        } else {
                            gm_ov = beta * vgst * lmod;
                            region = MosRegion::Saturation;
                        }
                    } else {
                        const double v_eff = vgst - 0.5 * vds;
                        id_ch = beta * v_eff * vds * lmod;
                        gm_ov = beta * vds * lmod;
                        gds_ch = beta * ((vgst - vds) * lmod + v_eff * vds * lam);
                        region = MosRegion::Triode;
                    }
                    gm_ch = gm_ov * dvgst;
                    gmb_ch = gm_ch * dvth_dvsb;
                }
            }
        }
    } else {
        const double va = -vds;
        const double vdb = vsb + vds;
        double dvth_dvdb = 0.0;
        if (std::isfinite(vdb)) {
            evalVthBody(p, vto_eff, vdb, vth_eff, dvth_dvdb);
        }
        const double vg_minus_vd = vgs - vds;
        const double vgdt_raw = std::isfinite(vg_minus_vd) ? (vg_minus_vd - vth_eff) : 0.0;
        if (!std::isfinite(vg_minus_vd) || !std::isfinite(vgdt_raw)) {
            overflow = true;
        } else {
            double vgdt = vgdt_raw;
            double dvgdt = 1.0;
            if (smooth) {
                smoothOverdrive(vgdt_raw, ut_sub, vgdt, dvgdt);
            }
            if (std::isfinite(vgdt) && vgdt > 0.0) {
                const double lmod = 1.0 + lam * va;
                if (!std::isfinite(lmod)) {
                    overflow = true;
                } else {
                    double id_rev = 0.0;
                    double gm_ov = 0.0;
                    double gds_rev = 0.0;
                    if (vgdt <= va) {
                        if (!safeSquareTerm(beta, vgdt, lmod, id_rev) ||
                            !safeSquareTerm(beta, vgdt, lam, gds_rev)) {
                            overflow = true;
                        } else {
                            gm_ov = beta * vgdt * lmod;
                            region = MosRegion::ReverseSaturation;
                        }
                    } else {
                        const double v_eff = vgdt - 0.5 * va;
                        id_rev = beta * v_eff * va * lmod;
                        gm_ov = beta * va * lmod;
                        gds_rev = beta * ((vgdt - va) * lmod + v_eff * va * lam);
                        region = MosRegion::ReverseTriode;
                    }
                    const double gm_rev = gm_ov * dvgdt;
                    id_ch = -id_rev;
                    gm_ch = -gm_rev;
                    gds_ch = gds_rev + gm_rev * (1.0 + dvth_dvdb);
                    gmb_ch = -gm_rev * dvth_dvdb;
                }
            }
        }
    }

    if (overflow || !std::isfinite(id_ch) || !std::isfinite(gm_ch) ||
        !std::isfinite(gds_ch) || !std::isfinite(gmb_ch) || !std::isfinite(vth_eff)) {
        return out;
    }

    double i_bd = 0.0;
    double g_bd = 0.0;
    if (p.is_bd > 0.0) {
        const double vt_bd = p.bodyDiodeVt();
        const double arg = vbd / vt_bd;
        if (std::isfinite(arg)) {
            const double ebd = expCutoff(arg);
            const double em1 = expm1Cutoff(arg);
            i_bd = -p.is_bd * em1;
            g_bd = p.is_bd * ebd / vt_bd;
            if (!std::isfinite(i_bd) || !std::isfinite(g_bd)) {
                i_bd = 0.0;
                g_bd = 0.0;
            } else if (vbd > 0.0 && std::fabs(i_bd) > 1e-12 &&
                       std::fabs(i_bd) >= std::fabs(id_ch)) {
                region = MosRegion::BodyDiodeForward;
            }
        }
    }

    const double id_total = id_ch + i_bd;
    if (!std::isfinite(id_total)) {
        return out;
    }

    out.id_ch = id_ch;
    out.i_bd = i_bd;
    out.id_total = id_total;
    out.gm = gm_ch;
    out.gds = gds_ch;
    out.gmb = gmb_ch;
    out.g_bd = g_bd;
    out.vth_eff = vth_eff;
    out.region = region;
    return out;
}

inline Mosfet4TermEval eval4Term(const MosfetParams& p,
                                 double vD, double vG, double vS, double vB,
                                 int mutate_id = 0) noexcept {
    Mosfet4TermEval r;
    if (!p.isValid(mutate_id) ||
        !std::isfinite(vD) || !std::isfinite(vG) ||
        !std::isfinite(vS) || !std::isfinite(vB)) {
        return r;
    }
    const double pol = p.effectivePol();
    const double vds = pol * (vD - vS);
    const double vgs = pol * (vG - vS);
    const double vsb = pol * (vS - vB);
    const double vbd = pol * (vB - vD);
    if (!std::isfinite(vds) || !std::isfinite(vgs) ||
        !std::isfinite(vsb) || !std::isfinite(vbd)) {
        return r;
    }

    const double g = p.gmin;
    const double g_vds = g * vds;
    const double g_vgs = g * vgs;
    const double two_g = 2.0 * g;
    if (!std::isfinite(g_vds) || !std::isfinite(g_vgs) || !std::isfinite(two_g)) {
        return r;
    }

    const MosfetEval e = evalIntrinsic(p, vds, vgs, vsb, vbd, mutate_id);

    r.core = e;
    r.i[0] = pol * (e.id_ch + e.i_bd + g_vds);
    r.i[1] = pol * g_vgs;
    r.i[2] = -pol * (e.id_ch + g_vds + g_vgs);
    r.i[3] = -pol * e.i_bd;

    const double gm = e.gm;
    const double gds = e.gds;
    const double gmb = e.gmb;
    const double gbd = e.g_bd;

    r.J[0][0] = gds + gbd + g;
    r.J[0][1] = gm;
    r.J[0][2] = -gds - gm - gmb - g;
    r.J[0][3] = gmb - gbd;

    r.J[1][0] = 0.0;
    r.J[1][1] = g;
    r.J[1][2] = -g;
    r.J[1][3] = 0.0;

    r.J[2][0] = -gds - g;
    r.J[2][1] = -gm - g;
    r.J[2][2] = gds + gm + gmb + two_g;
    r.J[2][3] = -gmb;

    r.J[3][0] = -gbd;
    r.J[3][1] = 0.0;
    r.J[3][2] = 0.0;
    r.J[3][3] = gbd;

    for (int row = 0; row < 4; ++row) {
        if (!std::isfinite(r.i[row])) {
            return Mosfet4TermEval{};
        }
        for (int col = 0; col < 4; ++col) {
            if (!std::isfinite(r.J[row][col])) {
                return Mosfet4TermEval{};
            }
        }
    }
    return r;
}

// Hardened RT-safe capacitor DK companion (zero heap allocation).
// Fixes residual s13c gaps: resetDC, current, and commit now guard against
// non-finite inputs and 2*geq*v_now overflow so hist is never poisoned.
struct CapCompanion {
    double c = 0.0;
    double geq = 0.0;
    double hist = 0.0;
    int a = -1;
    int b = -1;
    CapMethod method = CapMethod::Trapezoidal;

    void prepare(double capacitance, double fs, int node_a, int node_b,
                 CapMethod m = CapMethod::Trapezoidal) noexcept {
        c = (std::isfinite(capacitance) && capacitance > 0.0) ? capacitance : 0.0;
        a = node_a;
        b = node_b;
        method = m;
        const double fs_safe = (std::isfinite(fs) && fs > 0.0) ? fs : 0.0;
        const double K = (m == CapMethod::Trapezoidal) ? (2.0 * fs_safe) : fs_safe;
        const double geq_raw = K * c;
        if (std::isfinite(K) && std::isfinite(geq_raw) && geq_raw >= 0.0) {
            geq = geq_raw;
        } else {
            c = 0.0;
            geq = 0.0;
        }
        hist = 0.0;
    }

    void resetDC(double v_dc) noexcept {
        if (!std::isfinite(v_dc) || !std::isfinite(geq)) {
            hist = 0.0;
            return;
        }
        const double next = geq * v_dc;
        hist = std::isfinite(next) ? next : 0.0;
    }

    void stamp(double* J, double* rhs, int M) const noexcept {
        if (!J || !rhs || M <= 0 || !std::isfinite(geq) || !std::isfinite(hist) || !(geq > 0.0)) {
            return;
        }
        const bool a_ok = (a >= 0 && a < M);
        const bool b_ok = (b >= 0 && b < M);
        if (a_ok) {
            J[a * M + a] += geq;
            rhs[a] += hist;
        }
        if (b_ok) {
            J[b * M + b] += geq;
            rhs[b] -= hist;
        }
        if (a_ok && b_ok) {
            J[a * M + b] -= geq;
            J[b * M + a] -= geq;
        }
    }

    double current(double v_now) const noexcept {
        if (!std::isfinite(v_now) || !std::isfinite(geq) || !std::isfinite(hist)) {
            return 0.0;
        }
        const double gv = geq * v_now;
        if (!std::isfinite(gv)) {
            return 0.0;
        }
        const double ic = gv - hist;
        return std::isfinite(ic) ? ic : 0.0;
    }

    void commit(double v_now, int mutate_id = 0) noexcept {
        if (mutate_id == 3) {
            // Mutation 3: restore unguarded raw hist update (allows Inf/NaN poisoning).
            hist = (method == CapMethod::Trapezoidal)
                       ? (2.0 * geq * v_now - hist)
                       : (geq * v_now);
            return;
        }
        if (!std::isfinite(v_now) || !std::isfinite(geq) || !std::isfinite(hist)) {
            hist = 0.0;
            return;
        }
        if (method == CapMethod::Trapezoidal) {
            const double two_geq = 2.0 * geq;
            const double term = std::isfinite(two_geq) ? (two_geq * v_now) : std::numeric_limits<double>::infinity();
            const double next = std::isfinite(term) ? (term - hist) : std::numeric_limits<double>::infinity();
            hist = std::isfinite(next) ? next : 0.0;
        } else {
            const double next = geq * v_now;
            hist = std::isfinite(next) ? next : 0.0;
        }
    }
};

} // namespace gmk_w13_mosfet

#endif // GMK_W13_MOSFET_DK_EXTREME_GUARDS_H
