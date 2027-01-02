// mosfet_dk_nodal.h — S13c Enhanced Level-1 MOSFET nodal DK kernel (C++17, header-only, RT-safe).
// Extends Wave 3 gmk_dk_runtime.h kind==11 (04_model_newton.h:637-690) with:
//   - NMOS & PMOS polarity (pol = +1 / -1) with ngspice signed VTO convention
//   - KP + geometry W/L scaling (beta = KP * W / L)
//   - Parasitic RD / RS stamping helper
//   - Body diode (IS_BD, N_BD) with SPICE pnjlim limiting (IS_BD == 0 disables cleanly)
//   - Optional body effect (GAMMA, PHI, V_SB): Vth_eff = Vto + gamma*(sqrt(2*phi + vsb) - sqrt(2*phi))
//     Note: ngspice .model PHI equals 2*phi_F, so pass phi = PHI_ngspice / 2 when importing spice cards.
//   - Optional smooth C1 subthreshold transition (N_SUB > 0 softplus on vgst; N_SUB == 0 = exact Shichman-Hodges)
//   - Overlap / Miller / junction capacitances (CGSO, CGDO, CBD, CBS) as trapezoidal or backward-Euler DK companions
//   - Exact analytic Jacobian across all 5 regions + body effect + smooth subthreshold
//   - Zero heap allocations on audio path
//
// Mutation hooks (Gate 3):
//   -DMUTATE_MOS_JACOBIAN     corrupts analytic gm/gds
//   -DMUTATE_DROP_BODY_DIODE  disables body diode conduction/conductance
//   -DMUTATE_FLIP_PMOS_POL    flips PMOS polarity handling to +1

#ifndef GMK_S13C_MOSFET_DK_NODAL_H
#define GMK_S13C_MOSFET_DK_NODAL_H

#include <algorithm>
#include <cmath>
#include <cstddef>

namespace gmk_s13c {

// Exact match to gearmodkit/kit/templates/dk_rt/01_preamble_simd.h:123 and dk_engine.py:304 (TNOM 27 C).
inline constexpr double kVt27 = 1.38064852e-23 / 1.6021766208e-19 * 300.15;
inline constexpr double kGminDefault = 1e-12;
inline constexpr double kSqrt2 = 1.41421356237309504880;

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

struct MosfetParams {
    double kp = 2e-5;                  // Transconductance parameter KP [A/V^2]
    double w = 1.0;                    // Channel width W [m]
    double l = 1.0;                    // Channel length L [m]
    double vto = 1.0;                  // Threshold voltage VTO [V] (ngspice signed: >0 enh NMOS, <0 enh PMOS)
    double lambda = 0.0;               // Channel-length modulation [1/V]
    double is_bd = 0.0;                // Body diode saturation current [A] (0 disables cleanly)
    double n_bd = 1.0;                 // Body diode emission coefficient
    double rd = 0.0;                   // Parasitic drain resistance [Ohm]
    double rs = 0.0;                   // Parasitic source resistance [Ohm]
    double gamma = 0.0;                // Body-effect coefficient [V^0.5] (0 disables)
    double phi = 0.3;                  // Bulk Fermi potential phi_F [V] (ngspice PHI = 2*phi_F)
    double n_sub = 0.0;                // Smooth subthreshold factor (0 = exact Shichman-Hodges)
    double cgso = 0.0;                 // Gate-source overlap capacitance [F] (instance total)
    double cgdo = 0.0;                 // Gate-drain overlap capacitance [F] (instance total)
    double cbd = 0.0;                  // Bulk-drain junction capacitance [F]
    double cbs = 0.0;                  // Bulk-source junction capacitance [F]
    double pol = 1.0;                  // +1.0 for NMOS, -1.0 for PMOS
    double gmin = kGminDefault;        // Shunt conductance for matrix conditioning [S]
    bool vto_already_unsigned = false; // True only for legacy Wave-3 pre-negated PMOS VTO

    // Build instance params from ngspice .model values where CGSO/CGDO are in F/m and PHI = 2*phi_F.
    static MosfetParams fromSpiceCard(
        double kp_, double w_, double l_, double vto_, double lambda_,
        double is_bd_ = 0.0, double n_bd_ = 1.0, double rd_ = 0.0, double rs_ = 0.0,
        double gamma_ = 0.0, double phi_ngspice_ = 0.6, double n_sub_ = 0.0,
        double cgso_per_m = 0.0, double cgdo_per_m = 0.0,
        double cbd_ = 0.0, double cbs_ = 0.0, double pol_ = 1.0,
        double gmin_ = kGminDefault) noexcept {
        MosfetParams p;
        p.kp = kp_;
        p.w = w_;
        p.l = l_;
        p.vto = vto_;
        p.lambda = lambda_;
        p.is_bd = is_bd_;
        p.n_bd = n_bd_;
        p.rd = rd_;
        p.rs = rs_;
        p.gamma = gamma_;
        p.phi = 0.5 * phi_ngspice_;
        p.n_sub = n_sub_;
        p.cgso = cgso_per_m * w_;
        p.cgdo = cgdo_per_m * w_;
        p.cbd = cbd_;
        p.cbs = cbs_;
        p.pol = pol_;
        p.gmin = gmin_;
        p.vto_already_unsigned = false;
        return p;
    }

    bool isValid() const noexcept {
        if (!(std::isfinite(kp) && kp > 0.0 &&
              std::isfinite(w) && w > 0.0 &&
              std::isfinite(l) && l > 0.0 &&
              std::isfinite(phi) && phi > 0.0 &&
              std::isfinite(n_bd) && n_bd > 0.0 &&
              std::isfinite(lambda) && lambda >= 0.0 &&
              std::isfinite(is_bd) && is_bd >= 0.0 &&
              std::isfinite(rd) && rd >= 0.0 &&
              std::isfinite(rs) && rs >= 0.0 &&
              std::isfinite(gamma) && gamma >= 0.0 &&
              std::isfinite(n_sub) && n_sub >= 0.0 &&
              std::isfinite(cgso) && cgso >= 0.0 &&
              std::isfinite(cgdo) && cgdo >= 0.0 &&
              std::isfinite(cbd) && cbd >= 0.0 &&
              std::isfinite(cbs) && cbs >= 0.0 &&
              std::isfinite(gmin) && gmin >= 0.0 &&
              std::isfinite(vto) &&
              std::isfinite(pol))) {
            return false;
        }
        const double wl = w / l;
        if (!std::isfinite(wl) || !(wl > 0.0)) return false;
        const double beta = kp * wl;
        return std::isfinite(beta) && beta > 0.0;
    }

    double effectivePol() const noexcept {
#ifdef MUTATE_FLIP_PMOS_POL
        return 1.0;
#else
        if (!std::isfinite(pol)) return 1.0;
        return (pol < 0.0) ? -1.0 : 1.0;
#endif
    }

    double effectiveBeta() const noexcept {
        if (!std::isfinite(kp) || !(kp > 0.0) ||
            !std::isfinite(w) || !(w > 0.0) ||
            !std::isfinite(l) || !(l > 0.0)) {
            return 0.0;
        }
        const double wl = w / l;
        if (!std::isfinite(wl) || !(wl > 0.0)) return 0.0;
        const double beta = kp * wl;
        return (std::isfinite(beta) && beta > 0.0) ? beta : 0.0;
    }

    double effectiveVto() const noexcept {
        if (!std::isfinite(vto)) return 0.0;
        return vto_already_unsigned ? vto : (effectivePol() * vto);
    }

    double bodyDiodeVt() const noexcept {
        return ((std::isfinite(n_bd) && n_bd > 0.0) ? n_bd : 1.0) * kVt27;
    }

    double bodyDiodeVcrit() const noexcept {
        if (!std::isfinite(is_bd) || !(is_bd > 0.0)) return 0.0;
        const double vt = bodyDiodeVt();
        const double denom = kSqrt2 * is_bd;
        if (!std::isfinite(denom) || !(denom > 0.0)) return 0.0;
        const double ratio = vt / denom;
        if (!std::isfinite(ratio) || !(ratio > 0.0)) return 0.0;
        const double vc = vt * std::log(ratio);
        return std::isfinite(vc) ? vc : 0.0;
    }
};

struct MosfetEval {
    double id_ch = 0.0;   // Channel current (normalized frame, D->S)
    double i_bd = 0.0;    // Body diode current (normalized frame, D->B/S; <=0 when forward)
    double id_total = 0.0;// id_ch + i_bd
    double gm = 0.0;      // d(id_ch)/d(vgs)
    double gds = 0.0;     // d(id_ch)/d(vds)
    double gmb = 0.0;     // -d(id_ch)/d(vsb) = d(id_ch)/d(vbs)
    double g_bd = 0.0;    // d(i_bd)/d(v_D_norm) = -d(i_bd)/d(v_B_norm)
    double vth_eff = 0.0; // Effective threshold voltage (including body effect)
    MosRegion region = MosRegion::Cutoff;
};

struct Mosfet4TermEval {
    double i[4] = {0.0, 0.0, 0.0, 0.0}; // Currents entering (D, G, S, B)
    double J[4][4] = {};                // J[r][c] = d(i[r]) / d(v[c]) for (D, G, S, B)
    MosfetEval core;
};

// SPICE3/ngspice pnjlim matching dk_rt/01_preamble_simd.h:220.
inline double pnjlim(double vnew, double vold, double vt, double vcrit) noexcept {
    if (!std::isfinite(vnew) || !std::isfinite(vold) ||
        !std::isfinite(vt) || !(vt > 0.0) || !std::isfinite(vcrit)) {
        return 0.0;
    }
    const double dv = vnew - vold;
    if (!std::isfinite(dv)) {
        return (vnew > vcrit) ? vcrit : vold;
    }
    const double two_vt = 2.0 * vt;
    if (vnew > vcrit && std::isfinite(two_vt) && std::fabs(dv) > two_vt) {
        if (vold > 0.0) {
            const double ratio = dv / vt;
            if (!std::isfinite(ratio)) return vcrit;
            const double arg = 1.0 + ratio;
            if (!std::isfinite(arg) || !(arg > 0.0)) return vcrit;
            const double res = vold + vt * std::log(arg);
            return std::isfinite(res) ? res : vcrit;
        }
        const double ratio = vnew / vt;
        if (!std::isfinite(ratio) || !(ratio > 0.0)) return vcrit;
        const double res = std::min(vcrit, vt * std::log(ratio));
        return std::isfinite(res) ? res : vcrit;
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

inline double limitBodyDiodeVoltage(const MosfetParams& p, double vbd_new, double vbd_old) noexcept {
#ifdef MUTATE_DROP_BODY_DIODE
    (void)p;
    (void)vbd_old;
    return vbd_new;
#else
    if (!p.isValid() || !(p.is_bd > 0.0)) return vbd_new;
    return pnjlim(vbd_new, vbd_old, p.bodyDiodeVt(), p.bodyDiodeVcrit());
#endif
}

// Softplus C1 smooth overdrive: s(x) = ut * ln(1 + exp(x / ut)), exact derivative ds/dx = sigmoid(x / ut).
inline void smoothOverdrive(double x, double ut, double& s, double& ds) noexcept {
    if (!std::isfinite(x) || !std::isfinite(ut) || !(ut > 0.0)) {
        s = 0.0;
        ds = 0.0;
        return;
    }
    const double a = x / ut;
    if (!std::isfinite(a)) {
        s = 0.0;
        ds = 0.0;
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

// Body-effect threshold: Vth = Vto_eff + gamma*(sqrt(2*phi + vsb) - sqrt(2*phi)) for vsb >= 0,
// C1 tangent extension for vsb < 0 so reverse-biased/forward-biased bulk never yields NaN.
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
        vth = vto_eff;
        dvth_dvsb = 0.0;
    }
}

// Core Level-1 evaluation in device-normalized coordinates:
//   vds = pol*(V_D - V_S), vgs = pol*(V_G - V_S), vsb = pol*(V_S - V_B), vbd = pol*(V_B - V_D).
inline MosfetEval evalIntrinsic(const MosfetParams& p,
                                double vds, double vgs, double vsb, double vbd) noexcept {
    MosfetEval out;
    if (!p.isValid() ||
        !std::isfinite(vds) || !std::isfinite(vgs) ||
        !std::isfinite(vsb) || !std::isfinite(vbd)) {
        return out;
    }
    const double beta = p.effectiveBeta();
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

    if (vds >= 0.0) {
        double dvth_dvsb = 0.0;
        evalVthBody(p, vto_eff, vsb, vth_eff, dvth_dvsb);
        const double vgst_raw = vgs - vth_eff;
        if (std::isfinite(vgst_raw)) {
            double vgst = vgst_raw;
            double dvgst = 1.0;
            if (smooth) {
                smoothOverdrive(vgst_raw, ut_sub, vgst, dvgst);
            }
            if (std::isfinite(vgst) && vgst > 0.0) {
                const double lmod = 1.0 + lam * vds;
                double gm_ov = 0.0;
                if (vgst <= vds) {
                    id_ch = 0.5 * beta * vgst * vgst * lmod;
                    gm_ov = beta * vgst * lmod;
                    gds_ch = 0.5 * beta * vgst * vgst * lam;
                    region = MosRegion::Saturation;
                } else {
                    id_ch = beta * (vgst - 0.5 * vds) * vds * lmod;
                    gm_ov = beta * vds * lmod;
                    gds_ch = beta * ((vgst - vds) * lmod + (vgst - 0.5 * vds) * vds * lam);
                    region = MosRegion::Triode;
                }
                gm_ch = gm_ov * dvgst;
                gmb_ch = gm_ch * dvth_dvsb;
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
        if (std::isfinite(vg_minus_vd) && std::isfinite(vgdt_raw)) {
            double vgdt = vgdt_raw;
            double dvgdt = 1.0;
            if (smooth) {
                smoothOverdrive(vgdt_raw, ut_sub, vgdt, dvgdt);
            }
            if (std::isfinite(vgdt) && vgdt > 0.0) {
                const double lmod = 1.0 + lam * va;
                double id_rev = 0.0;
                double gm_ov = 0.0;
                double gds_rev = 0.0;
                if (vgdt <= va) {
                    id_rev = 0.5 * beta * vgdt * vgdt * lmod;
                    gm_ov = beta * vgdt * lmod;
                    gds_rev = 0.5 * beta * vgdt * vgdt * lam;
                    region = MosRegion::ReverseSaturation;
                } else {
                    id_rev = beta * (vgdt - 0.5 * va) * va * lmod;
                    gm_ov = beta * va * lmod;
                    gds_rev = beta * ((vgdt - va) * lmod + (vgdt - 0.5 * va) * va * lam);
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

    if (!std::isfinite(id_ch) || !std::isfinite(gm_ch) ||
        !std::isfinite(gds_ch) || !std::isfinite(gmb_ch) ||
        !std::isfinite(vth_eff)) {
        id_ch = 0.0;
        gm_ch = 0.0;
        gds_ch = 0.0;
        gmb_ch = 0.0;
        vth_eff = vto_eff;
        region = MosRegion::Cutoff;
    }

    double i_bd = 0.0;
    double g_bd = 0.0;
#ifndef MUTATE_DROP_BODY_DIODE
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
            } else if (vbd > 0.0 && std::fabs(i_bd) > 1e-12 && std::fabs(i_bd) >= std::fabs(id_ch)) {
                region = MosRegion::BodyDiodeForward;
            }
        }
    }
#else
    (void)vbd;
#endif

#ifdef MUTATE_MOS_JACOBIAN
    // Deliberate Jacobian corruption for Gate 3 mutation testing.
    gm_ch *= 0.5;
    gds_ch = 0.25 * gds_ch + 1e-4;
#endif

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

// 3-terminal evaluation (B tied to S => vsb = 0, vbd = -vds), drop-in for kind==11 ports.
inline MosfetEval eval3Term(const MosfetParams& p, double vds, double vgs) noexcept {
    return evalIntrinsic(p, vds, vgs, 0.0, -vds);
}

inline void evalKind11(const MosfetParams& p, double vds, double vgs,
                       double& i0, double& i1,
                       double& J00, double& J01, double& J10, double& J11) noexcept {
    if (!p.isValid() || !std::isfinite(vds) || !std::isfinite(vgs)) {
        i0 = 0.0; i1 = 0.0; J00 = 0.0; J01 = 0.0; J10 = 0.0; J11 = 0.0;
        return;
    }
    const MosfetEval e = eval3Term(p, vds, vgs);
    const double g = p.gmin;
    i0 = e.id_total + g * vds;
    i1 = g * vgs;
    J00 = e.gds + e.g_bd + g;
    J01 = e.gm;
    J10 = 0.0;
    J11 = g;
    if (!std::isfinite(i0) || !std::isfinite(i1) ||
        !std::isfinite(J00) || !std::isfinite(J01) || !std::isfinite(J11)) {
        i0 = 0.0; i1 = 0.0; J00 = 0.0; J01 = 0.0; J10 = 0.0; J11 = 0.0;
    }
}

// Full 4-terminal evaluation in raw circuit node voltages (vD, vG, vS, vB).
inline Mosfet4TermEval eval4Term(const MosfetParams& p,
                                 double vD, double vG, double vS, double vB) noexcept {
    Mosfet4TermEval r;
    if (!p.isValid() ||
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

    const MosfetEval e = evalIntrinsic(p, vds, vgs, vsb, vbd);
    const double g = p.gmin;

    r.core = e;
    r.i[0] = pol * (e.id_ch + e.i_bd + g * vds);
    r.i[1] = pol * (g * vgs);
    r.i[2] = -pol * (e.id_ch + g * vds + g * vgs);
    r.i[3] = -pol * e.i_bd;

    const double gm = e.gm;
    const double gds = e.gds;
    const double gmb = e.gmb;
    const double gbd = e.g_bd;

    // Row D
    r.J[0][0] = gds + gbd + g;
    r.J[0][1] = gm;
    r.J[0][2] = -gds - gm - gmb - g;
    r.J[0][3] = gmb - gbd;
    // Row G
    r.J[1][0] = 0.0;
    r.J[1][1] = g;
    r.J[1][2] = -g;
    r.J[1][3] = 0.0;
    // Row S
    r.J[2][0] = -gds - g;
    r.J[2][1] = -gm - g;
    r.J[2][2] = gds + gm + gmb + 2.0 * g;
    r.J[2][3] = -gmb;
    // Row B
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

// Stamp a linear resistor between node a and node b (-1 = ground) into row-major M x M conductance matrix G.
inline void stampResistor(double* G, int M, int a, int b, double R) noexcept {
    if (!std::isfinite(R) || !(R > 0.0)) return;
    const double g = 1.0 / R;
    if (a >= 0) G[a * M + a] += g;
    if (b >= 0) G[b * M + b] += g;
    if (a >= 0 && b >= 0) {
        G[a * M + b] -= g;
        G[b * M + a] -= g;
    }
}

// Helper to stamp parasitic RD (D_ext <-> D_int) and RS (S_ext <-> S_int) into MNA matrix G.
inline void stampParasiticResistors(double* G, int M,
                                    const MosfetParams& p,
                                    int nD_ext, int nD_int,
                                    int nS_ext, int nS_int) noexcept {
    if (std::isfinite(p.rd) && p.rd > 0.0 && nD_ext != nD_int) stampResistor(G, M, nD_ext, nD_int, p.rd);
    if (std::isfinite(p.rs) && p.rs > 0.0 && nS_ext != nS_int) stampResistor(G, M, nS_ext, nS_int, p.rs);
}

// RT-safe linear capacitor DK companion state (zero heap allocation).
struct CapCompanion {
    double c = 0.0;
    double geq = 0.0;
    double hist = 0.0; // s(n-1): Trapezoidal => 2*geq*v - hist; BackwardEuler => geq*v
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
        if (std::isfinite(K) && std::isfinite(geq_raw)) {
            geq = geq_raw;
        } else {
            c = 0.0;
            geq = 0.0;
        }
        hist = 0.0;
    }

    void resetDC(double v_dc) noexcept {
        hist = geq * v_dc;
    }

    // Stamp companion conductance into J (row-major M x M) and history current into rhs (length M).
    // Current leaving node a entering b is i_c(n) = geq * v(n) - hist.
    void stamp(double* J, double* rhs, int M) const noexcept {
        if (!(geq > 0.0)) return;
        if (a >= 0) {
            J[a * M + a] += geq;
            rhs[a] += hist;
        }
        if (b >= 0) {
            J[b * M + b] += geq;
            rhs[b] -= hist;
        }
        if (a >= 0 && b >= 0) {
            J[a * M + b] -= geq;
            J[b * M + a] -= geq;
        }
    }

    double current(double v_now) const noexcept {
        return geq * v_now - hist;
    }

    void commit(double v_now) noexcept {
        if (method == CapMethod::Trapezoidal) {
            hist = 2.0 * geq * v_now - hist;
        } else {
            hist = geq * v_now;
        }
    }
};

// All 4 intrinsic/overlap/junction capacitance companions of one MOSFET instance.
struct MosfetCapBank {
    CapCompanion cgso; // G - S
    CapCompanion cgdo; // G - D
    CapCompanion cbd;  // B - D
    CapCompanion cbs;  // B - S

    void prepare(const MosfetParams& p, double fs,
                 int nD, int nG, int nS, int nB,
                 CapMethod m = CapMethod::Trapezoidal) noexcept {
        cgso.prepare(p.cgso, fs, nG, nS, m);
        cgdo.prepare(p.cgdo, fs, nG, nD, m);
        cbd.prepare(p.cbd, fs, nB, nD, m);
        cbs.prepare(p.cbs, fs, nB, nS, m);
    }

    void resetDC(const double* x, int M) noexcept {
        auto v = [x, M](int idx) noexcept { return (idx >= 0 && idx < M) ? x[idx] : 0.0; };
        cgso.resetDC(v(cgso.a) - v(cgso.b));
        cgdo.resetDC(v(cgdo.a) - v(cgdo.b));
        cbd.resetDC(v(cbd.a) - v(cbd.b));
        cbs.resetDC(v(cbs.a) - v(cbs.b));
    }

    void stamp(double* J, double* rhs, int M) const noexcept {
        cgso.stamp(J, rhs, M);
        cgdo.stamp(J, rhs, M);
        cbd.stamp(J, rhs, M);
        cbs.stamp(J, rhs, M);
    }

    void commit(const double* x, int M) noexcept {
        auto v = [x, M](int idx) noexcept { return (idx >= 0 && idx < M) ? x[idx] : 0.0; };
        cgso.commit(v(cgso.a) - v(cgso.b));
        cgdo.commit(v(cgdo.a) - v(cgdo.b));
        cbd.commit(v(cbd.a) - v(cbd.b));
        cbs.commit(v(cbs.a) - v(cbs.b));
    }
};

// Stamp 4-terminal MOSFET Newton residual & Jacobian into F (KCL residual f(x) = 0) and J (df/dx).
// nodes = {nD, nG, nS, nB} (-1 means ground = 0 V).
inline Mosfet4TermEval stampMosfet4Term(const MosfetParams& p,
                                        const int nodes[4],
                                        const double* x,
                                        double* F,
                                        double* J,
                                        int M) noexcept {
    double v[4] = {0.0, 0.0, 0.0, 0.0};
    for (int t = 0; t < 4; ++t) {
        if (nodes[t] >= 0) v[t] = x[nodes[t]];
    }
    const Mosfet4TermEval ev = eval4Term(p, v[0], v[1], v[2], v[3]);
    for (int r = 0; r < 4; ++r) {
        const int nr = nodes[r];
        if (nr < 0) continue;
        F[nr] += ev.i[r];
        for (int c = 0; c < 4; ++c) {
            const int nc = nodes[c];
            if (nc < 0) continue;
            J[nr * M + nc] += ev.J[r][c];
        }
    }
    return ev;
}

} // namespace gmk_s13c

#endif // GMK_S13C_MOSFET_DK_NODAL_H
