#ifndef GMK_RD_S13B_CHAN_CORE_H
#define GMK_RD_S13B_CHAN_CORE_H

// Header-only C++17 RT-safe Chan (1991) ferromagnetic hysteresis core model.
//
// Reference: J. H. Chan, A. Vladimirescu, X.-C. Gao, P. Liebmann, J. Valainis,
// "Nonlinear transformer model for circuit simulation," IEEE Trans. CAD, 1991.
//
// Major-loop convention (counter-clockwise traversal in (H, B) plane, passive):
//   a = Hc * (Bs / Br - 1)   (smoothly falls back to a_override/a_anhyst as Hc -> 0)
//   B_upper(H) = B_+(H) = Bs * (H + Hc) / (|H + Hc| + a) + mu0 * H   [descending, dir = -1, B(0) = +Br, B=0 near -Hc]
//   B_lower(H) = B_-(H) = Bs * (H - Hc) / (|H - Hc| + a) + mu0 * H   [ascending,  dir = +1, B(0) = -Br, B=0 near +Hc]
//
// Cancellation-free formulation in scaled field x = H - h_off in (-inf, +inf):
//   m(x)   = x / (|x| + a) in (-1, +1)
//   dm/dx  = a / (|x| + a)^2 > 0 everywhere (C^1, exact full 53-bit precision even in deep saturation)
//   H(x)   = x + h_off(m(x))
//   g(x)   = Bs * m(x) + mu0 * H(x) - B = 0
//   g'(x)  = Bs * dm/dx + mu0 * (1 + dh_off/dm * dm/dx) > mu0 > 0 globally
//
// Single-reversal-point memory tracks h_off(m) in [-Hc, +Hc] using strictly convex
// rational decay phi(u) = 1 / (1 + k_minor * u)^2 with cancellation-free m1 - m2
// (note: single-reversal-point model; does NOT implement a Preisach wipeout/RPM stack):
//   - Ascending  (dir = +1, m >= m_rev): h_off = +Hc - (+Hc - h_rev) * phi(m - m_rev)
//   - Descending (dir = -1, m <= m_rev): h_off = -Hc + (h_rev + Hc) * phi(m_rev - m)
//   - Virgin     (dir =  0, x_rev = 0, h_rev = 0):
//       x >= 0: h_off = +Hc * (1 - phi(m)),   dh_off/dm(0) = 2 * k_minor * Hc (C^1)
//       x <  0: h_off = -Hc * (1 - phi(-m)),  dh_off/dm(0) = 2 * k_minor * Hc (C^1)
//
// Analytic guarantees:
//   1. Strictly inside major loop: -Hc <= h_off <= +Hc for all B and all reversal histories.
//   2. Strictly increasing H(B): dH/dB = dH/dx / (Bs*dm/dx + mu0*dH/dx) in (0, 1/mu0].
//   3. Exact C^0 continuity at reversal points (phi(0) = 1 => h_off(m_rev) = h_rev).
//   4. Strictly passive closed loops (phi''(u) > 0 => oint H dB > 0 for all amplitudes > 0).
//   5. Unique attracting symmetric fixed point => zero DC ratcheting.
//   6. Smooth anhysteretic limit as Hc -> 0 (h_off == 0 identically).
//   7. No kMMax clamp, overflow-safe hypot seed, and zero cancellation for finite B (e.g. |B|=1e200).
//      Non-finite inputs (NaN/+-Inf): evalH returns (0, 1/mu0), eval returns (0, vacuum+gap slope),
//      and commit() is a no-op preserving prior state.
//   8. Air-gap MMF relation: N * i = H(B) * Lm + (B / mu0) * Lg, lambda = N * A * B.
//   9. Pure eval() for Newton trial iterations; commit() mutates reversal state once
//      per converged sample. Zero heap allocations on the audio path.
//
// Mutation hooks (for Gate 3 mutation proof only):
//   - MUTATE_CHAN_JACOBIAN : corrupts analytic dH/dB (and thus di/dlambda) by factor 0.85
//   - MUTATE_FLIP_HC_SIGN  : flips sign of h_off (CW active loop, integral H dB < 0)
//   - MUTATE_DROP_REVERSAL : drops reversal-point memory (jumps straight to +/-Hc)

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

namespace gmk_rd {

struct ChanParams {
    double Bs = 0.75;          // Saturation flux density [T]
    double Br = 0.45;          // Remanent flux density [T]
    double Hc = 4.0;           // Coercivity [A/m]
    double A = 1.2e-4;         // Effective core area [m^2]
    double Lm = 0.085;         // Effective magnetic path length [m]
    double Lg = 5.0e-6;        // Air-gap length [m]
    double N = 900.0;          // Winding turns
    double k_minor = 20.0;     // Minor-loop rational decay stiffness (> 0)
    double a_override = 0.0;   // Optional fixed 'a' [A/m] for smooth Hc->0 sweeps
};

struct ChanCore {
    static constexpr double kMu0 = 1.2566370614359172953850573533118e-6; // 4e-7 * pi
    static constexpr double kMMax = 1.0 - 1.0e-12;
    static constexpr double kMEps = 1.0e-12;
    static constexpr double kDefaultAAnhyst = 10.0;
    static constexpr double kMaxFiniteB = 0.25 * kMu0 * std::numeric_limits<double>::max();
    static constexpr int kMaxIter = 32;

    struct State {
        double x_rev = 0.0;
        double m_rev = 0.0;
        double h_rev = 0.0;
        double x_prev = 0.0;
        double m_prev = 0.0;
        double h_prev = 0.0;
        double B_prev = 0.0;
        double lambda_prev = 0.0;
        int dir = 0; // 0 = virgin, +1 = ascending, -1 = descending
    };

    ChanParams p{};
    double a_eff = 0.0;
    double inv_NA = 0.0;
    double inv_N2A = 0.0;
    double Lm_div_N = 0.0;
    double Lg_div_mu0N = 0.0;
    double Lg_div_mu0 = 0.0;
    State st{};

    static bool isValid(const ChanParams& q) noexcept {
        if (!std::isfinite(q.Bs) || !std::isfinite(q.Br) || !std::isfinite(q.Hc) ||
            !std::isfinite(q.A) || !std::isfinite(q.Lm) || !std::isfinite(q.Lg) ||
            !std::isfinite(q.N) || !std::isfinite(q.k_minor) || !std::isfinite(q.a_override)) {
            return false;
        }
        if (q.Bs <= 0.0 || q.Hc < 0.0 || q.A <= 0.0 || q.Lm <= 0.0 || q.Lg < 0.0 ||
            q.N <= 0.0 || q.k_minor <= 0.0 || q.a_override < 0.0) {
            return false;
        }
        if (q.Hc > 0.0) {
            if (!(q.Br > 0.0 && q.Br < q.Bs)) return false;
        } else {
            if (!(q.Br >= 0.0 && q.Br < q.Bs)) return false;
        }
        // Guard derived scalars against overflow / underflow.
        const double a_cand = (q.a_override > 0.0)
            ? q.a_override
            : ((q.Hc > 0.0) ? (q.Hc * (q.Bs / q.Br - 1.0)) : kDefaultAAnhyst);
        const double na = q.N * q.A;
        const double n2a = q.N * na;
        const double inv_na = 1.0 / na;
        const double inv_n2a = 1.0 / n2a;
        const double lm_div_n = q.Lm / q.N;
        const double lg_div_mu0 = q.Lg / kMu0;
        const double lg_div_mu0n = lg_div_mu0 / q.N;
        if (!std::isfinite(a_cand) || !(a_cand > 0.0) ||
            !std::isfinite(na) || !(na > 0.0) ||
            !std::isfinite(n2a) || !(n2a > 0.0) ||
            !std::isfinite(inv_na) || !(inv_na > 0.0) ||
            !std::isfinite(inv_n2a) || !(inv_n2a > 0.0) ||
            !std::isfinite(lm_div_n) ||
            !std::isfinite(lg_div_mu0) ||
            !std::isfinite(lg_div_mu0n)) {
            return false;
        }
        if (q.Hc > 0.0 && !std::isfinite(2.0 * q.k_minor * q.Hc)) {
            return false;
        }
        return true;
    }

    static ChanParams sowterLineParams() noexcept {
        // Representative synthetic reference specs modeled on a Sowter-class
        // 600:10k 80% NiFe Permalloy line transformer (not measured from one unit).
        ChanParams q{};
        q.Bs = 0.75;
        q.Br = 0.45;
        q.Hc = 4.0;
        q.A = 1.2e-4;
        q.Lm = 0.085;
        q.Lg = 5.0e-6;
        q.N = 900.0;
        q.k_minor = 20.0;
        q.a_override = 0.0;
        return q;
    }

    bool configure(const ChanParams& q) noexcept {
        if (!isValid(q)) return false;
        p = q;
        if (p.a_override > 0.0) {
            a_eff = p.a_override;
        } else if (p.Hc > 0.0) {
            a_eff = p.Hc * (p.Bs / p.Br - 1.0);
        } else {
            a_eff = kDefaultAAnhyst;
        }
        const double NA = p.N * p.A;
        inv_NA = 1.0 / NA;
        inv_N2A = 1.0 / (p.N * NA);
        Lm_div_N = p.Lm / p.N;
        Lg_div_mu0 = p.Lg / kMu0;
        Lg_div_mu0N = Lg_div_mu0 / p.N;
        reset();
        return true;
    }

    void reset() noexcept {
        st = State{};
    }

    // Closed-form major branches B(H) for verification / plotting.
    inline double normalizedM(double x) const noexcept {
        if (!std::isfinite(x)) return 0.0;
        const double ax = std::fabs(x);
        if (ax >= 1.0e150 || a_eff >= 1.0e150) {
            return (ax >= a_eff)
                ? std::copysign(1.0 / (1.0 + a_eff / ax), x)
                : ((x / a_eff) / (1.0 + ax / a_eff));
        }
        return x / (ax + a_eff);
    }

    double bUpperMajor(double H) const noexcept {
        if (!std::isfinite(H)) return 0.0;
        const double xp = H + p.Hc;
        const double m = std::isfinite(xp) ? normalizedM(xp) : std::copysign(1.0, H);
        const double out = p.Bs * m + kMu0 * H;
        return std::isfinite(out) ? out : 0.0;
    }

    double bLowerMajor(double H) const noexcept {
        if (!std::isfinite(H)) return 0.0;
        const double xm = H - p.Hc;
        const double m = std::isfinite(xm) ? normalizedM(xm) : std::copysign(1.0, H);
        const double out = p.Bs * m + kMu0 * H;
        return std::isfinite(out) ? out : 0.0;
    }

    double hAscMajorFromBCore(double B_core) const noexcept {
        if (!std::isfinite(B_core)) return 0.0;
        const double m = std::max(-kMMax, std::min(kMMax, B_core / p.Bs));
        const double out = a_eff * m / (1.0 - std::fabs(m)) + p.Hc;
        return std::isfinite(out) ? out : 0.0;
    }

    double hDescMajorFromBCore(double B_core) const noexcept {
        if (!std::isfinite(B_core)) return 0.0;
        const double m = std::max(-kMMax, std::min(kMMax, B_core / p.Bs));
        const double out = a_eff * m / (1.0 - std::fabs(m)) - p.Hc;
        return std::isfinite(out) ? out : 0.0;
    }

    // Cancellation-free m(x1) - m(x2).
    inline double mDiff(double x1, double x2) const noexcept {
        if (!std::isfinite(x1) || !std::isfinite(x2)) return 0.0;
        if (x1 >= 0.0 && x2 >= 0.0) {
            if (x1 < 1.0e150 && x2 < 1.0e150 && a_eff < 1.0e150) {
                return a_eff * (x1 - x2) / ((x1 + a_eff) * (x2 + a_eff));
            }
            const double hi = std::max(x1, x2);
            const double lo = std::min(x1, x2);
            const double diff = x1 - x2;
            const double inv_hi = (hi >= a_eff) ? (1.0 / hi) / (1.0 + a_eff / hi) : 1.0 / (hi + a_eff);
            const double inv_lo = (lo >= a_eff) ? (1.0 / lo) / (1.0 + a_eff / lo) : 1.0 / (lo + a_eff);
            const double out = (diff * inv_hi) * (a_eff * inv_lo);
            return std::isfinite(out) ? out : 0.0;
        }
        if (x1 <= 0.0 && x2 <= 0.0) {
            if (x1 > -1.0e150 && x2 > -1.0e150 && a_eff < 1.0e150) {
                return a_eff * (x1 - x2) / ((a_eff - x1) * (a_eff - x2));
            }
            const double a1 = -x1;
            const double a2 = -x2;
            const double hi = std::max(a1, a2);
            const double lo = std::min(a1, a2);
            const double diff = x1 - x2;
            const double inv_hi = (hi >= a_eff) ? (1.0 / hi) / (1.0 + a_eff / hi) : 1.0 / (hi + a_eff);
            const double inv_lo = (lo >= a_eff) ? (1.0 / lo) / (1.0 + a_eff / lo) : 1.0 / (lo + a_eff);
            const double out = (diff * inv_hi) * (a_eff * inv_lo);
            return std::isfinite(out) ? out : 0.0;
        }
        return normalizedM(x1) - normalizedM(x2);
    }

    // Rational strictly convex decay phi(u) = 1 / (1 + k * u)^2 for u >= 0.
    inline void phiAndDeriv(double u, double& phi, double& dphi) const noexcept {
        if (!std::isfinite(u)) {
            phi = 0.0;
            dphi = 0.0;
            return;
        }
        const double uu = (u > 0.0) ? u : 0.0;
        const double t = 1.0 + p.k_minor * uu;
        if (!std::isfinite(t) || !(t > 0.0)) {
            phi = 0.0;
            dphi = 0.0;
            return;
        }
        const double inv = 1.0 / t;
        phi = inv * inv;
        const double dp = -2.0 * p.k_minor * phi * inv;
        dphi = std::isfinite(dp) ? dp : 0.0;
    }

    // Pure helper: evaluate branch offset h_off(x) and dh_off/dm for a trial x.
    inline void evalHOffX(double x, int dir_eff, double x_rev_eff, double h_rev_eff,
                          double& h_off, double& dh_dm) const noexcept {
        if (p.Hc <= 0.0) {
            h_off = 0.0;
            dh_dm = 0.0;
            return;
        }
#if defined(MUTATE_DROP_REVERSAL)
        (void)x;
        (void)x_rev_eff;
        (void)h_rev_eff;
        h_off = (dir_eff > 0) ? p.Hc : ((dir_eff < 0) ? -p.Hc : 0.0);
        dh_dm = 0.0;
        return;
#else
        double phi = 1.0;
        double dphi = 0.0;
        if (dir_eff > 0) {
            phiAndDeriv(mDiff(x, x_rev_eff), phi, dphi);
            const double span = p.Hc - h_rev_eff;
            h_off = p.Hc - span * phi;
            dh_dm = -span * dphi;
        } else if (dir_eff < 0) {
            phiAndDeriv(mDiff(x_rev_eff, x), phi, dphi);
            const double span = h_rev_eff + p.Hc;
            h_off = -p.Hc + span * phi;
            dh_dm = -span * dphi;
        } else {
            h_off = 0.0;
            dh_dm = (p.Hc > 0.0 && p.k_minor > 0.0) ? (2.0 * p.k_minor * p.Hc) : 0.0;
        }
#if defined(MUTATE_FLIP_HC_SIGN)
        h_off = -h_off;
        dh_dm = -dh_dm;
#endif
#endif
    }

    // Pure helper: choose trial branch from committed state and target B.
    inline void selectBranch(double B, int& dir_eff, double& x_rev_eff, double& h_rev_eff) const noexcept {
        if (B > st.B_prev) {
            dir_eff = +1;
            if (st.dir == +1 || st.dir == 0) {
                x_rev_eff = st.x_rev;
                h_rev_eff = st.h_rev;
            } else {
                x_rev_eff = st.x_prev;
                h_rev_eff = st.h_prev;
            }
        } else if (B < st.B_prev) {
            dir_eff = -1;
            if (st.dir == -1 || st.dir == 0) {
                x_rev_eff = st.x_rev;
                h_rev_eff = st.h_rev;
            } else {
                x_rev_eff = st.x_prev;
                h_rev_eff = st.h_prev;
            }
        } else {
            dir_eff = st.dir;
            x_rev_eff = st.x_rev;
            h_rev_eff = st.h_rev;
        }
    }

    // Initial guess: exact closed-form anhysteretic root x0 for Bs*x/(|x|+a) + mu0*x = B.
    // Uses std::hypot to avoid c0*c0 overflow for huge |B| (e.g. |B| >= 1e155).
    inline double anhystSolveX(double B) const noexcept {
        const double absB = std::fabs(B);
        if (absB == 0.0 || !std::isfinite(absB) || absB >= kMaxFiniteB) return 0.0;
        const double c0 = p.Bs + kMu0 * a_eff - absB;
        const double cross = 2.0 * std::sqrt(kMu0 * a_eff) * std::sqrt(absB);
        const double disc = std::hypot(c0, cross);
        const double u = (c0 >= 0.0)
            ? (2.0 * a_eff * absB) / (c0 + disc)
            : (-c0 + disc) / (2.0 * kMu0);
        if (!std::isfinite(u)) return 0.0;
        return (B >= 0.0) ? u : -u;
    }

    // Solve g(x) = Bs * m(x) + mu0 * (x + h_off(x)) - B = 0 on (-inf, +inf).
    // Cancellation-free across all B from 0 to deep saturation.
    // Pure (const): safe to call repeatedly inside Newton iterations.
    inline void solveCore(double B, int dir_eff, double x_rev_eff, double h_rev_eff,
                          double& x_out, double& m_out, double& H_out,
                          double& dH_dB_out, double& h_off_out) const noexcept {
        if (!std::isfinite(B) || std::fabs(B) >= kMaxFiniteB) {
            x_out = 0.0;
            m_out = 0.0;
            h_off_out = 0.0;
            H_out = 0.0;
            dH_dB_out = 1.0 / kMu0;
            return;
        }
        if (B == 0.0 && st.dir == 0 && dir_eff == 0) {
            double h_off0 = 0.0;
            double dh_dm0 = 0.0;
            evalHOffX(0.0, 0, 0.0, 0.0, h_off0, dh_dm0);
            const double dH_dx0 = (a_eff > 0.0) ? (1.0 + dh_dm0 / a_eff) : 1.0;
            const double dB_dx0 = (a_eff > 0.0) ? (p.Bs / a_eff + kMu0 * dH_dx0) : kMu0;
            x_out = 0.0;
            m_out = 0.0;
            h_off_out = h_off0;
            H_out = h_off0;
            const double slope0 = (std::isfinite(dH_dx0) && std::isfinite(dB_dx0) && dB_dx0 > 0.0)
                ? (dH_dx0 / dB_dx0)
                : (1.0 / kMu0);
            dH_dB_out = (std::isfinite(slope0) && slope0 > 0.0) ? slope0 : (1.0 / kMu0);
            return;
        }

        double x = anhystSolveX(B);
        const double absB = std::fabs(B);
        const double hc_b = kMu0 * p.Hc;
        const double x_lo_guess = anhystSolveX(B - hc_b) - p.Hc;
        const double x_hi_guess = anhystSolveX(B + hc_b) + p.Hc;
        double lo = std::min(x_lo_guess, x_hi_guess) - 1.0;
        double hi = std::max(x_lo_guess, x_hi_guess) + 1.0;
        if (!std::isfinite(x) || !std::isfinite(lo) || !std::isfinite(hi)) {
            x_out = 0.0;
            m_out = 0.0;
            h_off_out = 0.0;
            H_out = 0.0;
            dH_dB_out = 1.0 / kMu0;
            return;
        }
        // Clamp initial x inside bracket
        x = std::max(lo, std::min(hi, x));

        // Ensure bracket encloses root (in case of extreme parameters)
        auto evalG = [&](double xv, double& mv, double& dm_dxv, double& h_offv, double& dh_dmv) noexcept -> double {
            const double den = std::fabs(xv) + a_eff;
            if (!std::isfinite(den) || !(den > 0.0)) {
                mv = normalizedM(xv);
                dm_dxv = 0.0;
            } else {
                const double inv_den = 1.0 / den;
                mv = xv * inv_den;
                dm_dxv = a_eff * inv_den * inv_den;
            }
            evalHOffX(xv, dir_eff, x_rev_eff, h_rev_eff, h_offv, dh_dmv);
            return p.Bs * mv + kMu0 * (xv + h_offv) - B;
        };

        double m = 0.0, dm_dx = 0.0, h_off = 0.0, dh_dm = 0.0;
        const double tol = 1.0e-14 * (p.Bs + absB);
        for (int it = 0; it < kMaxIter; ++it) {
            const double g = evalG(x, m, dm_dx, h_off, dh_dm);
            if (!std::isfinite(g)) break;
            if (g < 0.0) {
                lo = x;
            } else {
                hi = x;
            }
            const double span_lh = hi - lo;
            if (std::fabs(g) <= tol || (std::isfinite(span_lh) && span_lh <= 1.0e-14 * (1.0 + std::fabs(x)))) {
                break;
            }
            const double dH_dx = 1.0 + dh_dm * dm_dx;
            const double dg = p.Bs * dm_dx + kMu0 * dH_dx;
            double x_next = (std::isfinite(dg) && dg > 0.0) ? (x - g / dg) : (lo + 0.5 * span_lh);
            if (!std::isfinite(x_next) || !(x_next > lo && x_next < hi)) {
                x_next = std::isfinite(span_lh) ? (lo + 0.5 * span_lh) : (0.5 * lo + 0.5 * hi);
            }
            if (!std::isfinite(x_next)) break;
            x = x_next;
        }

        // Final consistent evaluation at converged x
        const double den = std::fabs(x) + a_eff;
        if (!std::isfinite(den) || !(den > 0.0)) {
            m = normalizedM(x);
            dm_dx = 0.0;
        } else {
            const double inv_den = 1.0 / den;
            m = x * inv_den;
            dm_dx = a_eff * inv_den * inv_den;
        }
        evalHOffX(x, dir_eff, x_rev_eff, h_rev_eff, h_off, dh_dm);

        const double dH_dx = 1.0 + dh_dm * dm_dx;
        const double dB_dx = p.Bs * dm_dx + kMu0 * dH_dx;
        const double H_cand = x + h_off;
        const double slope_cand = (std::isfinite(dH_dx) && std::isfinite(dB_dx) && dB_dx > 0.0)
            ? (dH_dx / dB_dx)
            : (1.0 / kMu0);
        if (!std::isfinite(H_cand) || !std::isfinite(slope_cand) || !(slope_cand > 0.0)) {
            x_out = 0.0;
            m_out = 0.0;
            h_off_out = 0.0;
            H_out = 0.0;
            dH_dB_out = 1.0 / kMu0;
            return;
        }
        x_out = x;
        m_out = m;
        h_off_out = h_off;
        H_out = H_cand;
        dH_dB_out = slope_cand;
    }

    // Pure intrinsic core evaluation: B [T] -> H [A/m], dH/dB [A/(m*T)].
    // Non-finite or overflow-inducing input guard: returns (H=0.0, dH/dB=1/mu0) without propagating NaN/Inf.
    void evalH(double B, double& H_out, double& dH_dB_out) const noexcept {
        if (!std::isfinite(B) || std::fabs(B) >= kMaxFiniteB) {
            H_out = 0.0;
            dH_dB_out = 1.0 / kMu0;
            return;
        }
        int dir_eff = 0;
        double x_rev_eff = 0.0;
        double h_rev_eff = 0.0;
        selectBranch(B, dir_eff, x_rev_eff, h_rev_eff);

        double x = 0.0;
        double m = 0.0;
        double h_off = 0.0;
        solveCore(B, dir_eff, x_rev_eff, h_rev_eff, x, m, H_out, dH_dB_out, h_off);
#if defined(MUTATE_CHAN_JACOBIAN)
        dH_dB_out *= 0.85;
#endif
    }

    // Pure winding evaluation for Newton iterations:
    //   lambda [Wb-turns] -> i [A], di/dlambda [A/(Wb-turns)].
    // Non-finite or overflow-inducing input guard: returns (i=0.0, vacuum+gap slope) without propagating NaN/Inf.
    void eval(double lambda, double& i_out, double& di_dlam_out) const noexcept {
        const double safe_di = inv_N2A * (p.Lm / kMu0 + Lg_div_mu0);
        const double safe_di_out = (std::isfinite(safe_di) && safe_di > 0.0) ? safe_di : 0.0;
        if (!std::isfinite(lambda)) {
            i_out = 0.0;
            di_dlam_out = safe_di_out;
            return;
        }
        const double B = lambda * inv_NA;
        if (!std::isfinite(B) || std::fabs(B) >= kMaxFiniteB) {
            i_out = 0.0;
            di_dlam_out = safe_di_out;
            return;
        }
        double H = 0.0;
        double dH_dB = 0.0;
        evalH(B, H, dH_dB);
        const double i_cand = Lm_div_N * H + Lg_div_mu0N * B;
        const double di_cand = inv_N2A * (p.Lm * dH_dB + Lg_div_mu0);
        if (!std::isfinite(i_cand) || !std::isfinite(di_cand) || !(di_cand > 0.0)) {
            i_out = 0.0;
            di_dlam_out = safe_di_out;
            return;
        }
        i_out = i_cand;
        di_dlam_out = di_cand;
    }

    // Commit converged sample flux linkage ONCE per sample step.
    // Non-finite or overflow-inducing input guard: no-op preserving prior committed state.
    void commit(double lambda) noexcept {
        if (!std::isfinite(lambda)) return;
        const double B = lambda * inv_NA;
        if (!std::isfinite(B) || std::fabs(B) >= kMaxFiniteB) return;
        int dir_eff = 0;
        double x_rev_eff = 0.0;
        double h_rev_eff = 0.0;
        selectBranch(B, dir_eff, x_rev_eff, h_rev_eff);

        double x_new = 0.0;
        double m_new = 0.0;
        double H_new = 0.0;
        double dH_dB_new = 0.0;
        double h_off_new = 0.0;
        solveCore(B, dir_eff, x_rev_eff, h_rev_eff, x_new, m_new, H_new, dH_dB_new, h_off_new);
        if (!std::isfinite(x_new) || !std::isfinite(m_new) || !std::isfinite(h_off_new) ||
            !std::isfinite(H_new) || !std::isfinite(dH_dB_new)) {
            return;
        }

        const double dm = mDiff(x_new, st.x_prev);
        if (!std::isfinite(dm)) return;
        if (dm > kMEps) {
            if (st.dir != +1) {
#if defined(MUTATE_DROP_REVERSAL)
                st.x_rev = 0.0;
                st.m_rev = 0.0;
                st.h_rev = 0.0;
#else
                st.x_rev = (st.dir == 0) ? 0.0 : st.x_prev;
                st.m_rev = (st.dir == 0) ? 0.0 : st.m_prev;
                st.h_rev = (st.dir == 0) ? 0.0 : st.h_prev;
#endif
                st.dir = +1;
            }
            st.x_prev = x_new;
            st.m_prev = m_new;
            st.h_prev = h_off_new;
            st.B_prev = B;
            st.lambda_prev = lambda;
        } else if (dm < -kMEps) {
            if (st.dir != -1) {
#if defined(MUTATE_DROP_REVERSAL)
                st.x_rev = 0.0;
                st.m_rev = 0.0;
                st.h_rev = 0.0;
#else
                st.x_rev = (st.dir == 0) ? 0.0 : st.x_prev;
                st.m_rev = (st.dir == 0) ? 0.0 : st.m_prev;
                st.h_rev = (st.dir == 0) ? 0.0 : st.h_prev;
#endif
                st.dir = -1;
            }
            st.x_prev = x_new;
            st.m_prev = m_new;
            st.h_prev = h_off_new;
            st.B_prev = B;
            st.lambda_prev = lambda;
        }
    }
};

} // namespace gmk_rd

#endif // GMK_RD_S13B_CHAN_CORE_H
