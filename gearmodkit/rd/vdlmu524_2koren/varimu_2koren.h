#pragma once
// Standalone C++17 header-only prototype (0 external libraries) for C1-smooth (C2 at Vp=0)
// 2-Koren remote-cutoff vari-mu triode (VDLMU524) + exact analytic Jacobian + 2-port DK Newton solver.
//
// Standalone prototype using Dev::kind == 4 layout concept:
//   p[0..4] = Section 1 (MU, EX, KG1, KP, KVB),
//   p[7..9] = Grid conduction (GG, XI, CG),
//   p[10..14] = Section 2 (MU2, EX2, KG1_2, KP2, KVB2).
// Note: current GMK evalDev (04_model_newton.h:691-728), 01_preamble_simd.h:90, and
//   dk_engine.py:324,336 only read p[0..9], and 04_model_newton.h uses dense nv x nv Km
//   with opposite sign p_in - v - Km*i(v) = 0; integration requires either 2 parallel
//   TRIODE cards (fit_curve.py) or coordinated runtime updates.
// Zero heap allocations, no bare std::fma(), no global VT override.
// NOTE: Do NOT compile this TU with -ffinite-math-only (part of -ffast-math),
// or pass -fno-finite-math-only so std::isfinite guards stay active.

#include <cmath>
#include <limits>

namespace gmkdk_rd {

struct Varimu2KorenParams {
    // Section 1 (high-mu sharp-cutoff, ECC189 from vdlmu524_varimu.lib) -> Dev::p[0..4]
    double mu1 = 79.756;
    double ex1 = 1.0;
    double kg1_1 = 71.07;
    double kp1 = 124.79;
    double kvb1 = 241.775;
    // Section 2 (low-mu remote-cutoff tail, ECC189 from vdlmu524_varimu.lib) -> Dev::p[10..14]
    double mu2 = 12.0107;
    double ex2 = 1.40896;
    double kg1_2 = 7737.81;
    double kp2 = 48.546;
    double kvb2 = 991.943;
    // Smooth positive grid conduction (Dempwolf & Zoelzer DAFx-11) -> Dev::p[7..9]
    double gg = 6.177e-4;
    double xi = 1.314;
    double cg = 9.901;
    // Numerical conductance floor & smooth Vp->0+ knee
    double gmin = 1e-12;
    double delta_p = 1e-2;
};

struct Varimu2KorenEval {
    double ip;       // Plate current [A]
    double ig;       // Grid current [A]
    double dip_dvp;  // dIp/dVp [S]
    double dip_dvg;  // dIp/dVg [S] (transconductance gm)
    double dig_dvg;  // dIg/dVg [S]
};

inline void evalKorenSection(
    double vp, double vg,
    double mu, double ex, double kg1, double kp, double kvb, double delta_p,
    double& ip_out, double& dip_dvp_out, double& dip_dvg_out) noexcept
{
    if (vp <= 0.0 || kg1 <= 0.0 || kp <= 0.0 || mu <= 0.0) {
        ip_out = 0.0;
        dip_dvp_out = 0.0;
        dip_dvg_out = 0.0;
        return;
    }

    double w = 1.0;
    double dw = 0.0;
    if (delta_p > 0.0) {
        const double vp2 = vp * vp;
        const double dp2 = delta_p * delta_p;
        const double den_w = vp2 + dp2;
        w = vp2 / den_w;
        dw = (2.0 * vp * dp2) / (den_w * den_w);
    }

    const double kvb_pos = kvb > 0.0 ? kvb : 0.0;
    const double r = (vp >= 1e-100 && kvb_pos <= 1e200 && vp <= 1e100)
        ? std::sqrt(kvb_pos + vp * vp)
        : std::hypot(std::sqrt(kvb_pos), vp);
    if (r <= 0.0) {
        ip_out = 0.0;
        dip_dvp_out = 0.0;
        dip_dvg_out = 0.0;
        return;
    }
    const double inv_r = 1.0 / r;
    const double q = vg * inv_r;
    const double vp_over_r = vp * inv_r;
    const double vp_over_r2 = vp_over_r * vp_over_r;
    const double a = kp * (1.0 / mu + q);

    const double log_vp_kp = std::log(vp / kp);
    const double inv_kg1 = 2.0 / kg1;

    double ip_raw = 0.0;
    double dip_raw_dvp = 0.0;
    double dip_raw_dvg = 0.0;

    if (a < -37.0) {
        // Deep cutoff in log-space: exact to IEEE-754 double precision (< 1e-16), no e1<=1e-30 hard cut.
        const double log_e1 = log_vp_kp + a;
        ip_raw = inv_kg1 * std::exp(ex * log_e1);
        const double dip_de1_ea = (ex * inv_kg1) * std::exp((ex - 1.0) * log_vp_kp + ex * a);
        dip_raw_dvp = dip_de1_ea * ((1.0 / kp) - vp_over_r2 * q);
        dip_raw_dvg = dip_de1_ea * vp_over_r;
    } else {
        double l1p = 0.0;
        double sig = 0.0;
        if (a > 37.0) {
            const double em = std::exp(-a);
            l1p = a + std::log1p(em);
            sig = 1.0 / (1.0 + em);
        } else {
            const double ea = std::exp(a);
            l1p = std::log1p(ea);
            sig = ea / (1.0 + ea);
        }
        const double log_e1 = log_vp_kp + std::log(l1p);
        ip_raw = inv_kg1 * std::exp(ex * log_e1);
        const double dip_de1 = (ex * inv_kg1) * std::exp((ex - 1.0) * log_e1);
        const double de1_dvp = (l1p / kp) - (vp_over_r2 * q) * sig;
        const double de1_dvg = vp_over_r * sig;
        dip_raw_dvp = dip_de1 * de1_dvp;
        dip_raw_dvg = dip_de1 * de1_dvg;
    }

    ip_out = w * ip_raw;
    dip_dvp_out = dw * ip_raw + w * dip_raw_dvp;
    dip_dvg_out = w * dip_raw_dvg;
}

inline void evalGridNonlinear(
    double vg, double gg, double xi, double cg,
    double& ig_out, double& dig_out) noexcept
{
    if (gg <= 0.0 || cg <= 0.0) {
        ig_out = 0.0;
        dig_out = 0.0;
        return;
    }

    const double u = cg * vg;
    const double log_cg = std::log(cg);
    if (u < -37.0) {
        // C-inf deep reverse-grid tail without a <= -14 hard discontinuity.
        ig_out = gg * std::exp(xi * (u - log_cg));
        dig_out = xi * gg * std::exp(xi * u - (xi - 1.0) * log_cg);
        return;
    }

    double l = 0.0;
    double sig = 0.0;
    if (u > 37.0) {
        const double em = std::exp(-u);
        l = u + std::log1p(em);
        sig = 1.0 / (1.0 + em);
    } else {
        const double eu = std::exp(u);
        l = std::log1p(eu);
        sig = eu / (1.0 + eu);
    }

    const double s = l / cg;
    ig_out = gg * std::pow(s, xi);
    dig_out = xi * gg * std::pow(s, xi - 1.0) * sig;
}

inline Varimu2KorenEval evalVarimu2Koren(const Varimu2KorenParams& p, double vp, double vg) noexcept {
    double ip1 = 0.0, dvp1 = 0.0, dvg1 = 0.0;
    double ip2 = 0.0, dvp2 = 0.0, dvg2 = 0.0;
    double ig_nl = 0.0, dig_nl = 0.0;

    evalKorenSection(vp, vg, p.mu1, p.ex1, p.kg1_1, p.kp1, p.kvb1, p.delta_p, ip1, dvp1, dvg1);
    evalKorenSection(vp, vg, p.mu2, p.ex2, p.kg1_2, p.kp2, p.kvb2, p.delta_p, ip2, dvp2, dvg2);
    evalGridNonlinear(vg, p.gg, p.xi, p.cg, ig_nl, dig_nl);

    Varimu2KorenEval out{};
    out.ip = ip1 + ip2 + p.gmin * vp;
    out.ig = ig_nl + p.gmin * vg;
    out.dip_dvp = dvp1 + dvp2 + p.gmin;
    out.dip_dvg = dvg1 + dvg2;
    out.dig_dvg = dig_nl + p.gmin;
    return out;
}

struct NewtonResult {
    double vp;
    double vg;
    int iters;
    double resid;
    bool converged;
};

// Solve 2-port DK equation F(v) = v + K * i(v) - p_in = 0 (real-time safe, 0 heap alloc).
// Uses Deuflhard's affine-invariant Natural Monotonicity Test (NMT) reusing frozen J_F(v_k)^{-1}
// to guarantee global convergence across both stiff curved valleys and the Vp=0 shelf.
inline NewtonResult solveVarimu2KorenNewton(
    const Varimu2KorenParams& p,
    double k00, double k01, double k10, double k11,
    double pin0, double pin1,
    double vp_init, double vg_init,
    double tol = 1e-11, int max_iter = 50) noexcept
{
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    if (!std::isfinite(pin0) || !std::isfinite(pin1) ||
        !std::isfinite(vp_init) || !std::isfinite(vg_init) ||
        !std::isfinite(k00) || !std::isfinite(k01) ||
        !std::isfinite(k10) || !std::isfinite(k11) ||
        !std::isfinite(tol) || tol <= 0.0) {
        return {vp_init, vg_init, 0, qnan, false};
    }

    double vp = vp_init;
    double vg = vg_init;

    const double tol_eff = tol * (1.0 + std::fmax(std::fabs(pin0), std::fabs(pin1)));

    Varimu2KorenEval e = evalVarimu2Koren(p, vp, vg);
    double f0 = vp + k00 * e.ip + k01 * e.ig - pin0;
    double f1 = vg + k10 * e.ip + k11 * e.ig - pin1;
    if (!std::isfinite(f0) || !std::isfinite(f1) || !std::isfinite(tol_eff)) {
        return {vp, vg, 0, qnan, false};
    }
    double r_inf = std::fmax(std::fabs(f0), std::fabs(f1));
    if (r_inf <= tol_eff) {
        return {vp, vg, 0, r_inf, true};
    }

    for (int it = 1; it <= max_iter; ++it) {
        const double a00 = 1.0 + k00 * e.dip_dvp;
        const double a01 = k00 * e.dip_dvg + k01 * e.dig_dvg;
        const double a10 = k10 * e.dip_dvp;
        const double a11 = 1.0 + k10 * e.dip_dvg + k11 * e.dig_dvg;

        const double det = a00 * a11 - a01 * a10;
        if (!std::isfinite(det) || std::fabs(det) < 1e-30) {
            return {vp, vg, it, r_inf, false};
        }

        const double inv_det = 1.0 / det;
        const double dv0 = -(a11 * f0 - a01 * f1) * inv_det;
        const double dv1 = -(-a10 * f0 + a00 * f1) * inv_det;
        const double norm_dv2 = dv0 * dv0 + dv1 * dv1;

        // Conduction-aware grid cap: allow full jump across cutoff (-50V -> 0V),
        // only cap overshoot deeper than +1V into positive grid conduction.
        double scale = 1.0;
        const double vg_cap = (vg > 0.0 ? vg : 0.0) + 1.0;
        if (dv1 > 0.0 && vg + dv1 > vg_cap) {
            scale = std::fmin(scale, (vg_cap - vg) / dv1);
        }

        // Deuflhard affine-invariant Natural Monotonicity Test (reuses frozen J_F^{-1})
        double alpha = scale;
        bool accepted = false;
        bool has_best = false;
        double best_score = 0.0;
        double best_vp = vp, best_vg = vg, best_f0 = f0, best_f1 = f1, best_alpha = alpha;
        Varimu2KorenEval best_e = e;

        for (int bt = 0; bt < 24; ++bt) {
            const double vn0 = vp + alpha * dv0;
            const double vn1 = vg + alpha * dv1;
            const Varimu2KorenEval ne = evalVarimu2Koren(p, vn0, vn1);
            const double nf0 = vn0 + k00 * ne.ip + k01 * ne.ig - pin0;
            const double nf1 = vn1 + k10 * ne.ip + k11 * ne.ig - pin1;
            if (std::isfinite(nf0) && std::isfinite(nf1)) {
                const double sdv0 = -(a11 * nf0 - a01 * nf1) * inv_det;
                const double sdv1 = -(-a10 * nf0 + a00 * nf1) * inv_det;
                const double score = sdv0 * sdv0 + sdv1 * sdv1;
                if (std::isfinite(score) && (!has_best || score < best_score)) {
                    has_best = true;
                    best_score = score;
                    best_vp = vn0;
                    best_vg = vn1;
                    best_f0 = nf0;
                    best_f1 = nf1;
                    best_e = ne;
                    best_alpha = alpha;
                }
                const double rhs = 1.0 - 0.25 * alpha;
                if ((std::isfinite(score) && score <= rhs * rhs * norm_dv2) || std::fmax(std::fabs(nf0), std::fabs(nf1)) <= tol_eff) {
                    vp = vn0;
                    vg = vn1;
                    e = ne;
                    f0 = nf0;
                    f1 = nf1;
                    accepted = true;
                    break;
                }
            }
            alpha *= 0.5;
            if (alpha < 1e-9) {
                break;
            }
        }

        if (!accepted) {
            if (!has_best) {
                return {vp, vg, it, r_inf, false};
            }
            vp = best_vp;
            vg = best_vg;
            e = best_e;
            f0 = best_f0;
            f1 = best_f1;
            alpha = best_alpha;
        }

        if (!std::isfinite(f0) || !std::isfinite(f1)) {
            return {vp, vg, it, qnan, false};
        }
        r_inf = std::fmax(std::fabs(f0), std::fabs(f1));
        if ((r_inf <= tol_eff && std::fmax(std::fabs(alpha * dv0), std::fabs(alpha * dv1)) <= 1e-10) ||
            r_inf <= tol_eff * 0.1) {
            return {vp, vg, it, r_inf, true};
        }
    }
    return {vp, vg, max_iter, r_inf, r_inf <= tol_eff};
}

}  // namespace gmkdk_rd
