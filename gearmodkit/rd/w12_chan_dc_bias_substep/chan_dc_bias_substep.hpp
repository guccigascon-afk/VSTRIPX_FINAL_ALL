#ifndef GMK_RD_W12_CHAN_DC_BIAS_SUBSTEP_HPP
#define GMK_RD_W12_CHAN_DC_BIAS_SUBSTEP_HPP

// Header-only C++17 Chan-style asymmetric DC-bias core with explicit
// inner-step save()/restore() rollback for single-ended output transformers
// (e.g. Neve 1073 / Class-A gapped core biased by DC plate/collector current).
//
// Core magnetization law (strictly bounded |B| < Bs for all finite H):
//   H_eff = H_dc + H_ac
//   x     = H_eff - h_off(H_eff, dir, m_rev, h_rev)
//   B(x)  = Bs * x / (|x| + a_eff)
//
// Hysteresis offset h_off in [-Hc, +Hc] uses single-reversal-point rational
// decay phi(u) = 1 / (1 + k_minor * u)^2 (zero exp() calls, strictly passive
// counter-clockwise (H, B) loops). Setting Hc = 0 gives the exact anhysteretic
// limit matching ngspice's behavioral core B = Bs * H_eff / (|H_eff| + a_eff).
//
// Substepping integration uses trapezoidal rule over n_substeps equal intervals
// of length dt_sub = dt / n_substeps, accumulating flux integral and hysteresis
// work oint H dB.
//
// Mutation hooks (for mutation-kill proof only):
//   - MUTATE_CORRUPT_RESTORE   : drops h_rev and B_prev restoration in restore()
//   - MUTATE_DROP_HDC          : ignores H_dc bias term (H_eff = H_ac)
//   - MUTATE_BREAK_SUBSTEP_DT  : uses dt instead of dt / n_substeps

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace gmk_rd::w12 {

struct ChanDcBiasParams {
    double Bs = 1.2;          // Saturation flux density [T]
    double Br = 0.6;          // Remanent flux density [T]
    double Hc = 12.0;         // Coercivity [A/m] (0 = anhysteretic)
    double k_minor = 10.0;    // Minor-loop rational decay stiffness (> 0)
    double a_override = 0.0;  // Optional fixed knee 'a' [A/m] (e.g. for Hc=0)
    double H_dc = 0.0;        // Single-ended DC magnetizing field bias [A/m]
};

struct ChanDcBiasCore {
    static constexpr double kDefaultA = 12.0;
    static constexpr double kHEps = 1.0e-12;

    struct State {
        double H = 0.0;
        double B = 0.0;
        double H_prev = 0.0;
        double B_prev = 0.0;
        double h_off_prev = 0.0;
        double h_rev = 0.0;
        double m_rev = 0.0;
        double flux_int = 0.0;     // int B(t) dt [T*s]
        double energy_loss = 0.0;  // int H dB [J/m^3]
        int dir = 0;               // 0 = virgin, +1 = ascending, -1 = descending
    };

    ChanDcBiasParams p{};
    double a_eff = kDefaultA;
    State st{};

    static bool isValid(const ChanDcBiasParams& q) noexcept {
        if (!std::isfinite(q.Bs) || !std::isfinite(q.Br) || !std::isfinite(q.Hc) ||
            !std::isfinite(q.k_minor) || !std::isfinite(q.a_override) ||
            !std::isfinite(q.H_dc)) {
            return false;
        }
        if (q.Bs <= 0.0 || q.Hc < 0.0 || q.k_minor <= 0.0 || q.a_override < 0.0) {
            return false;
        }
        if (q.Hc > 0.0) {
            if (!(q.Br > 0.0 && q.Br < q.Bs)) return false;
        } else {
            if (!(q.Br >= 0.0 && q.Br < q.Bs)) return false;
        }
        return true;
    }

    static ChanDcBiasParams classASingleEndedParams(double h_dc = 0.0,
                                                    double hc = 12.0) noexcept {
        // Representative synthetic Class-A single-ended output transformer core.
        ChanDcBiasParams q{};
        q.Bs = 1.2;
        q.Br = 0.6;
        q.Hc = hc;
        q.k_minor = 10.0;
        q.a_override = (hc == 0.0) ? 12.0 : 0.0;
        q.H_dc = h_dc;
        return q;
    }

    bool configure(const ChanDcBiasParams& q) noexcept {
        if (!isValid(q)) return false;
        p = q;
        if (p.a_override > 0.0) {
            a_eff = p.a_override;
        } else if (p.Hc > 0.0) {
            a_eff = p.Hc * (p.Bs / p.Br - 1.0);
        } else {
            a_eff = kDefaultA;
        }
        reset();
        return true;
    }

    void reset() noexcept { st = State{}; }

    State save() const noexcept { return st; }

    void restore(const State& s) noexcept {
#if defined(MUTATE_CORRUPT_RESTORE)
        st.H = s.H;
        st.B = s.B;
        st.H_prev = s.H_prev;
        st.h_off_prev = s.h_off_prev;
        st.m_rev = s.m_rev;
        st.flux_int = s.flux_int;
        st.energy_loss = s.energy_loss;
        st.dir = s.dir;
#else
        st = s;
#endif
    }

    inline double effectiveField(double h_ac) const noexcept {
#if defined(MUTATE_DROP_HDC)
        return h_ac;
#else
        return p.H_dc + h_ac;
#endif
    }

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

    inline double phiDecay(double u) const noexcept {
        if (!std::isfinite(u) || u <= 0.0) return 1.0;
        const double t = 1.0 + p.k_minor * u;
        if (!std::isfinite(t) || !(t > 0.0)) return 0.0;
        const double inv = 1.0 / t;
        return inv * inv;
    }

    // Pure evaluation of B [T] and dB/dH [T*m/A] given effective field H_eff.
    inline void evalFromEffectiveH(double h_eff, const State& cur,
                                   double& B_out, double& m_out,
                                   double& h_off_out, int& dir_eff,
                                   double& h_rev_eff, double& m_rev_eff) const noexcept {
        if (!std::isfinite(h_eff)) {
            B_out = 0.0;
            m_out = 0.0;
            h_off_out = 0.0;
            dir_eff = cur.dir;
            h_rev_eff = cur.h_rev;
            m_rev_eff = cur.m_rev;
            return;
        }
        const double dH = h_eff - cur.H;
        if (dH > kHEps) {
            dir_eff = +1;
            if (cur.dir == +1 || cur.dir == 0) {
                h_rev_eff = cur.h_rev;
                m_rev_eff = cur.m_rev;
            } else {
                h_rev_eff = cur.h_off_prev;
                m_rev_eff = normalizedM(cur.H - cur.h_off_prev);
            }
        } else if (dH < -kHEps) {
            dir_eff = -1;
            if (cur.dir == -1 || cur.dir == 0) {
                h_rev_eff = cur.h_rev;
                m_rev_eff = cur.m_rev;
            } else {
                h_rev_eff = cur.h_off_prev;
                m_rev_eff = normalizedM(cur.H - cur.h_off_prev);
            }
        } else {
            dir_eff = cur.dir;
            h_rev_eff = cur.h_rev;
            m_rev_eff = cur.m_rev;
        }

        double h_off = 0.0;
        double m = 0.0;
        if (p.Hc > 0.0 && dir_eff != 0) {
            // Solve f(x) = x + h_off(x) - h_eff = 0, strictly bracketed in
            // [h_eff - Hc, h_eff + Hc] with f'(x) >= 1 globally.
            double lo = h_eff - p.Hc;
            double hi = h_eff + p.Hc;
            double x = std::max(lo, std::min(hi, h_eff - cur.h_off_prev));
            for (int it = 0; it < 24; ++it) {
                const double ax = std::fabs(x);
                const double den = ax + a_eff;
                const double mv = (std::isfinite(den) && den > 0.0) ? (x / den) : normalizedM(x);
                const double dm_dx = (std::isfinite(den) && den > 0.0) ? (a_eff / (den * den)) : 0.0;
                double u = (dir_eff > 0) ? (mv - m_rev_eff) : (m_rev_eff - mv);
                if (!std::isfinite(u) || u < 0.0) u = 0.0;
                const double t = 1.0 + p.k_minor * u;
                const double inv = (std::isfinite(t) && t > 0.0) ? (1.0 / t) : 0.0;
                const double phi = inv * inv;
                const double dphi = -2.0 * p.k_minor * phi * inv;
                double ho = 0.0, dh_dm = 0.0;
                if (dir_eff > 0) {
                    const double span = p.Hc - h_rev_eff;
                    ho = p.Hc - span * phi;
                    dh_dm = -span * dphi;
                } else {
                    const double span = h_rev_eff + p.Hc;
                    ho = -p.Hc + span * phi;
                    dh_dm = -span * dphi;
                }
                const double f = x + ho - h_eff;
                if (!std::isfinite(f)) break;
                if (f < 0.0) lo = x; else hi = x;
                if (std::fabs(f) <= 1.0e-13 * (1.0 + std::fabs(h_eff)) ||
                    (hi - lo) <= 1.0e-13 * (1.0 + std::fabs(x))) {
                    h_off = ho;
                    m = mv;
                    break;
                }
                const double df = 1.0 + dh_dm * dm_dx;
                double x_next = (std::isfinite(df) && df > 0.0) ? (x - f / df) : (lo + 0.5 * (hi - lo));
                if (!std::isfinite(x_next) || !(x_next > lo && x_next < hi)) {
                    x_next = lo + 0.5 * (hi - lo);
                }
                x = x_next;
                h_off = ho;
                m = mv;
            }
            h_off = std::max(-p.Hc, std::min(p.Hc, h_off));
            m = normalizedM(h_eff - h_off);
        } else {
            m = normalizedM(h_eff);
        }
        const double B = p.Bs * m;
        // Strict saturation bound |B| < Bs under extreme finite drive.
        B_out = std::isfinite(B) ? B : 0.0;
        m_out = std::isfinite(m) ? m : 0.0;
        h_off_out = h_off;
    }

    // Pure helper: evaluate B(H_ac) without mutating committed state.
    double evalB(double h_ac) const noexcept {
        if (!std::isfinite(h_ac)) return st.B;
        const double h_eff = effectiveField(h_ac);
        double B = 0.0, m = 0.0, h_off = 0.0, h_rev_e = 0.0, m_rev_e = 0.0;
        int dir_e = 0;
        evalFromEffectiveH(h_eff, st, B, m, h_off, dir_e, h_rev_e, m_rev_e);
        return B;
    }

    // Advance one sample from current state to H_ac_next using n_substeps
    // trapezoidal substeps. Safe to speculate inside save()/restore().
    double step(double h_ac_next, double dt, int n_substeps = 1) noexcept {
        if (!std::isfinite(h_ac_next) || !std::isfinite(dt) || dt < 0.0 || n_substeps < 1) {
            return st.B;
        }
        const double h_target = effectiveField(h_ac_next);
        if (!std::isfinite(h_target)) return st.B;

        const double h_start = st.H;
#if defined(MUTATE_BREAK_SUBSTEP_DT)
        const double dt_sub = dt;
#else
        const double dt_sub = dt / static_cast<double>(n_substeps);
#endif
        for (int s = 1; s <= n_substeps; ++s) {
            const double alpha = static_cast<double>(s) / static_cast<double>(n_substeps);
            const double h_sub = h_start + alpha * (h_target - h_start);
            double B_new = 0.0, m_new = 0.0, h_off_new = 0.0, h_rev_e = 0.0, m_rev_e = 0.0;
            int dir_e = 0;
            evalFromEffectiveH(h_sub, st, B_new, m_new, h_off_new, dir_e, h_rev_e, m_rev_e);
            if (!std::isfinite(B_new) || !std::isfinite(h_off_new)) return st.B;

            const double H_old = st.H;
            const double B_old = st.B;
            st.H_prev = H_old;
            st.B_prev = B_old;
            st.H = h_sub;
            st.B = B_new;
            st.h_off_prev = h_off_new;
            st.h_rev = h_rev_e;
            st.m_rev = m_rev_e;
            st.dir = dir_e;
            st.flux_int += 0.5 * (B_old + B_new) * dt_sub;
            st.energy_loss += 0.5 * (H_old + h_sub) * (B_new - B_old);
        }
        return st.B;
    }
};

} // namespace gmk_rd::w12

#endif // GMK_RD_W12_CHAN_DC_BIAS_SUBSTEP_HPP
