// netlist VTRC-FUSE-R3 33e0be39256d679deea45e703aa3899236374958f98776f2848eb73f745ab9ad
// MU524 audio and grid bias from the G0 donor oracle (2.2.0 source).
#pragma once
#include "VtrcMu524Constants.h"
#include <algorithm>
#include <cmath>

namespace vdl_comp {
namespace net = vtrcMu524;

// ---------------------------------------------------------------------------------------------------------------------------
// Proxy constants (not in netlist). Labels: [D] datasheet, [F] vendor forum (JPK), [V] vendor doc, [C] computed, [P] proxy,
// [TF] target-fit layer (UNVERIFIED, switchable). All UNVERIFIED against a bench of this unit.
namespace px {
// Supplies
inline constexpr double kP48 = 48.0;            // [P] API 500 +48 V rail nominal; gives BP 46.0 V at the op point (forum 46.0 [F])
inline constexpr double kRail = 14.5;           // [P] OPA2134 output swing on +-16 V (5R6 from +-16 V); 1.0.x baseline value
inline constexpr double kOutLeg = 12.9886;      // [V] +27.5 dBu max out, no GR (product page) / THAT1646 x2 -> Vpk per leg at U1B
// T1 UTM2545 (2:1 in netlist). DCR [F] JPK forum topic 7385: ~194 ohm primary, ~37 ohm per secondary half.
inline constexpr double kT1Rp = 194.0, kT1Rs = 37.0;
// T1 core (target-fit layer [TF], from 1.0.6: R0 capture 30 Hz H3 -5.4 dBc at -0.1 dBFS; flux model h = phi(1+|phi/phis|^16) [1.2.1 R0/R1 fit]).
//  Linear magnetizing L0 from the 1.0.6 corner 2 Hz at IN 10 (design choice then: spec +-0.2 dB at 20 Hz needs <= 4.3 Hz):
//  L0 = (Rth(IN10) + Rp) / (2 pi 2 Hz). phis converted to primary volt-seconds: 2.0438859e-3 * kInAtt(0.69444) * kVfs(3.4641).
inline constexpr double kT1Fc = 2.0;
inline constexpr double kT1PhisPu = 0.0025096225494940336;
// T2: OEP Z3003E proxy for Z3002C (HW DECISIONS 2026-11-18): DCR 2100/2200 ohm, Lm 61.2 H @100 Hz [D]. Ratio from netlist.
inline constexpr double kT2Rp = 2100.0, kT2Rs = 2200.0, kT2Lm = 61.2;
// ECC189: 3-section Koren variable-mu law fitted to Mullard C3 (digitized, research/ecc189). Holdout (not fitted): D1 text
//  Va 90 V Vg -1.4 V: Ia 14.49 mA (15), gm 12.56 mA/V (12.5), ra 2.75 k (2.5), mu 34.5 (34); gm/21.0 @ -5 V (20), /106 @ -9 V (100).
//  MU524 op point: plate 28.3 V at B_F 44.66 V (vendor ~30 V +-20 %). Units: V, mA.
inline constexpr double kTubeLnK[3] = {3.521967406183888, -1.111975612361069, -2.1514653974284887};
inline constexpr double kTubeMu[3] = {98.63862353036771, 15.041245958440783, 8.632374827238264};
inline constexpr double kTubeKp = 109.37544340239599, kTubeKvb = 156.57737435893188, kTubeX = 1.0700297970576742;
// Grid current: no ECC189 data (HW gap). [P] generic triode proxy Ig = Gg (xi softplus(Vgk/xi))^1.5 (Koren/Ayumi family value).
inline constexpr double kGg = 6.0e-4, kGxi = 0.05;
// MPSA29 Darlington follower: Vbe = 2 Vt ln(Ie/Is), Is from Vbe 1.25 V at 3 mA [P] (datasheet VBE(on) 2.0 V max @ 100 mA).
inline constexpr double kVt = 0.025852, kQIs = 9.5e-14;
// 1N914 (D2..D6): generic model used since 1.0.0 [P]: Is 2.52 nA, n 1.752.
inline constexpr double kDIs = 2.52e-9, kDnVt = 1.752 * 0.025852;
inline constexpr double kD4Drop = 0.6;          // [P] D4 forward drop at U4A rail: TP6 floor = -(kRail - 0.6)
inline constexpr double kVref25 = -2.495;       // [D] TL431A reference (U5 a=VREF25, k=ref=GND)
// Plugin level scale (design choice, kept from 1.0.x): plugin 1.0 = +10 dBu peak at the source; output 1.0 = XLR / (2 * 1.8 * kVfs)
inline constexpr double kVfs = 1.4142135623730951 * 0.7746 * 3.1622776601683795;
}

// ---------------------------------------------------------------------------------------------------------------------------
// ECC189 one section. Ia [A] from Vgk, Vak [V]; partials for Newton.
struct Ecc189 {
    static double softplus(double a) noexcept {return a > 30 ? a : (a < -30 ? std::exp(a) : std::log1p(std::exp(a)));}
    static double sigm(double a) noexcept {return a > 30 ? 1. : (a < -30 ? std::exp(a) : 1. / (1. + std::exp(-a)));}
    static double ia(double vg, double va, double* dg = nullptr, double* dva = nullptr) noexcept {
        if (!(va > 1e-6)) {if (dg) *dg = 0; if (dva) *dva = 0; return 0;}
        const double s = std::sqrt(px::kTubeKvb + va * va);
        double I = 0, Dg = 0, Da = 0;
        for (int j = 0; j < 3; ++j) {
            const double a = px::kTubeKp * (1. / px::kTubeMu[j] + vg / s), sp = softplus(a);
            const double E = va / px::kTubeKp * sp;
            if (!(E > 1e-300)) continue;
            const double K = std::exp(px::kTubeLnK[j]), Ex = K * std::pow(E, px::kTubeX), dIdE = px::kTubeX * Ex / E;
            const double sg = sigm(a);
            I += Ex; Dg += dIdE * va * sg / s; Da += dIdE * (sp / px::kTubeKp - sg * vg * va * va / (s * s * s));
        }
        if (dg) *dg = Dg * 1e-3;
        if (dva) *dva = Da * 1e-3;
        return I * 1e-3;
    }
    static double ig(double vgk, double* d = nullptr) noexcept {      // grid current proxy [A]
        const double u = px::kGxi * softplus(vgk / px::kGxi), su = std::sqrt(u);
        if (d) *d = 1.5 * px::kGg * su * sigm(vgk / px::kGxi);
        return px::kGg * u * su;
    }
    // Plate current of one half with unbypassed cathode Rk, plate load RL from bf, grid current ig flowing in Rk.
    // Solves Ia = f(vg - Rk(Ia+ig), bf - RL Ia - Rk(Ia+ig)). Monotone in Ia -> safeguarded Newton.
    static double solve(double vg, double ig_, double bf, double RL, double Rk, double& warm, double* dIdVg = nullptr) noexcept {
        double lo = 0, hi = std::max(bf, 0.) / (RL + Rk), x = std::clamp(warm, lo, hi);
        for (int it = 0; it < 60; ++it) {
            double fg, fa; const double vk = Rk * (x + ig_);
            const double f = Ecc189::ia(vg - vk, bf - RL * x - vk, &fg, &fa);
            const double F = x - f, dF = 1 + fg * Rk + fa * (RL + Rk);
            if (F > 0) hi = x; else lo = x;
            double nx = x - F / dF;
            if (!(nx > lo && nx < hi)) nx = .5 * (lo + hi);
            const bool done = std::abs(nx - x) < 1e-13;
            x = nx;
            if (done) {if (dIdVg) *dIdVg = fg / dF; break;}
            if (it == 59 && dIdVg) *dIdVg = fg / dF;
        }
        warm = x; return x;
    }
};

// 1.1.1 realtime grid law: Ecc189::ig with softplus/sigmoid from a cubic Hermite table on [-30, 30] (rel. error < 1e-8).
// Outside the table the exact law.
struct GridLawTable {
    static constexpr int n = 1920;
    static constexpr double lo = -30, hi = 30, inv = n / (hi - lo);
    double c[n][4]{};
    GridLawTable() noexcept {
        double y = Ecc189::softplus(lo), dy = Ecc189::sigm(lo);
        for (int i = 0; i < n; ++i) {
            const double a1 = lo + (i + 1) / inv, y1 = Ecc189::softplus(a1), dy1 = Ecc189::sigm(a1);
            const double b0 = dy / inv, b1 = dy1 / inv, delta = y1 - y;
            c[i][0] = y; c[i][1] = b0; c[i][2] = 3 * delta - 2 * b0 - b1; c[i][3] = b0 + b1 - 2 * delta;
            y = y1; dy = dy1;
        }
    }
    static const GridLawTable& get() noexcept {static const GridLawTable t; return t;}
    static double ig(double vgk, double* d = nullptr) noexcept {
        const double t = (vgk / px::kGxi - lo) * inv;
        if (!(t >= 0 && t < n)) return Ecc189::ig(vgk, d);
        const int i = static_cast<int>(t); const double u = t - i; const double* k = get().c[i];
        const double sp = px::kGxi * (k[0] + u * (k[1] + u * (k[2] + u * k[3]))), su = std::sqrt(sp);
        if (d) *d = 1.5 * px::kGg * su * inv * (k[1] + u * (2 * k[2] + 3 * u * k[3]));
        return px::kGg * sp * su;
    }
};

// ---------------------------------------------------------------------------------------------------------------------------
// 4b: solved plate current of one half (Ig=0, RL=R6, Rk=TR2/2), with values and slopes on the grid.
// cubic Hermite in vg, linear in bf. Built once (static, thread-safe init), read-only afterwards. Outside the grid -> exact solve.
template<bool logarithmic> struct Ecc189Table {
    static constexpr double kV0 = -12.0, kV1 = 6.0, kHv = 0.02, kB0 = 42.5, kB1 = 48.0, kHb = 0.25;
    static constexpr int kNv = int((kV1 - kV0) / kHv + 1.5), kNb = int((kB1 - kB0) / kHb + 1.5);
    static constexpr int kNvLegacy = int((1.5 - kV0) / kHv + 1.5);
    double L[kNb][kNv], D[kNb][kNv];
    Ecc189Table() noexcept {
        // Fill order of the 1.1.0 range [-12, 1.5] is unchanged (same warm starts, same bits); the extension to kV1
        // (grid conduction, 1.1.1) is filled upward afterwards.
        for (int b = 0; b < kNb; ++b) {double w = 1.6e-3;
            for (int step = 0; step < kNv; ++step) {double g = 0;
                if (step == kNvLegacy) w = logarithmic ? std::exp(L[b][kNvLegacy - 1]) : L[b][kNvLegacy - 1];
                const int v = step < kNvLegacy ? kNvLegacy - 1 - step : step;
                const double ia = Ecc189::solve(kV0 + v * kHv, 0, kB0 + b * kHb, net::R6, 0.5 * net::TR2, w, &g);
                if constexpr (logarithmic) {
                    L[b][v] = std::log(std::max(ia, 1e-300)); D[b][v] = ia > 0 ? g / ia : 0;
                } else {
                    L[b][v] = ia; D[b][v] = g;
                }
            }
        }
    }
    static const Ecc189Table& get() noexcept {static const Ecc189Table t; return t;}
    // Bilinear value and its partial slopes (1.1.1: analytic grid Jacobian). Same cell and value as lookup<true>.
    bool lookupSlope(double vg, double bf, double& ia, double& dv, double& db) const noexcept {
        static_assert(!logarithmic, "slopes are for the linear table");
        if (!(vg > kV0 && vg < kV1 - kHv && bf > kB0 && bf < kB1 - kHb)) return false;
        const double pv = (vg - kV0) / kHv, pb = (bf - kB0) / kHb; const int iv = int(pv), ib = int(pb);
        const double t = pv - iv, fb = pb - ib;
        const double s0 = L[ib][iv+1]-L[ib][iv], s1 = L[ib+1][iv+1]-L[ib+1][iv];
        const double y0 = L[ib][iv] + t*s0, y1 = L[ib+1][iv] + t*s1;
        ia = y0 + fb * (y1 - y0);
        dv = (s0 + fb * (s1 - s0)) * (1 / kHv);
        db = (y1 - y0) * (1 / kHb);
        return true;
    }
    template<bool bilinear = false> bool lookup(double vg, double bf, double& ia) const noexcept {
        if (!(vg > kV0 && vg < kV1 - kHv && bf > kB0 && bf < kB1 - kHb)) return false;
        const double pv = (vg - kV0) / kHv, pb = (bf - kB0) / kHb; const int iv = int(pv), ib = int(pb);
        const double t = pv - iv, fb = pb - ib;
        double y0, y1;
        if constexpr (bilinear) {
            y0 = L[ib][iv] + t*(L[ib][iv+1]-L[ib][iv]);
            y1 = L[ib+1][iv] + t*(L[ib+1][iv+1]-L[ib+1][iv]);
        } else {
            const double t2 = t*t, t3 = t2*t;
            const double h00 = 2*t3-3*t2+1, h10 = (t3-2*t2+t)*kHv;
            const double h01 = -2*t3+3*t2, h11 = (t3-t2)*kHv;
            y0 = h00*L[ib][iv]+h10*D[ib][iv]+h01*L[ib][iv+1]+h11*D[ib][iv+1];
            y1 = h00*L[ib+1][iv]+h10*D[ib+1][iv]+h01*L[ib+1][iv+1]+h11*D[ib+1][iv+1];
        }
        const double value = y0 + fb * (y1 - y0);
        if constexpr (logarithmic) ia = std::exp(value);
        else ia = value;
        return true;
    }
};

// ---------------------------------------------------------------------------------------------------------------------------
// CV chain, memoryless (op-amp loops ideal). Trims: k1 = TR3 wiper fraction from GND, w5 = TR5 wiper fraction from GND toward VREF25.
struct Mu524Cv {
    double k1 = 1, w5 = 1;      // set by the vendor setup procedure (Mu524Calib)
    double knee(double tp6v) const noexcept {   // KNEE node: LAW_IN = k1*TP6 via R29; D5 from TR5 wiper (Thevenin) via R30
        const double law = k1 * std::min(tp6v, 0.), vw = w5 * px::kVref25, rw = w5 * (1 - w5) * net::TR5, R = net::R30 + rw;
        // current i from D5 into KNEE: K = law + i R29 ; i = Is(exp((vw - K - i R)/nVt) - 1). Bisection on i (monotone).
        double lo = -px::kDIs, hi = 1e-2;
        for (int it = 0; it < 200 && hi - lo > 1e-16; ++it) {
            const double m = .5 * (lo + hi);
            const double f = m - px::kDIs * (std::exp(std::clamp((vw - law - m * (net::R29 + R)) / px::kDnVt, -60., 80.)) - 1);
            (f > 0 ? hi : lo) = m;
        }
        return law + .5 * (lo + hi) * net::R29;
    }
    double cv(double tp6v) const noexcept {return std::min(knee(tp6v), 0.);}
};

// ---------------------------------------------------------------------------------------------------------------------------
// T2 + node A (linear). States q = [vC6 = E2-N5, iLm, vA (C7)]; inputs E1, E2.
// Trapezoidal discretisation (matrices built in Mu524Channel::buildT2). Outputs: A, ip (primary current, E2 -> C6 -> N5 -> primary -> E1).
struct Mu524T2Net {
    static_assert(net::T2 == 1, "T2 network equations assume the R3 1:1 winding ratio");
    double M[3][3]{}, N[3][2]{};       // x+ = M x + N (u + u-)  (N includes h/2)
    double q[3]{}, uPrev[2]{}; 
    static void inv3(const double a[3][3], double o[3][3]) {
        double m[3][6]; for (int i = 0; i < 3; ++i) for (int j = 0; j < 6; ++j) m[i][j] = j < 3 ? a[i][j] : (j - 3 == i);
        for (int c = 0; c < 3; ++c) {int p = c; for (int r = c + 1; r < 3; ++r) if (std::abs(m[r][c]) > std::abs(m[p][c])) p = r;
            for (int j = 0; j < 6; ++j) std::swap(m[c][j], m[p][j]);
            const double d = m[c][c]; for (int j = 0; j < 6; ++j) m[c][j] /= d;
            for (int r = 0; r < 3; ++r) if (r != c) {const double f = m[r][c]; for (int j = 0; j < 6; ++j) m[r][j] -= f * m[c][j];}}
        for (int i = 0; i < 3; ++i) for (int j = 0; j < 3; ++j) o[i][j] = m[i][j + 3];
    }
    // Predicted next state for inputs u (does not commit). ip as affine function of u is obtained by the caller via two calls.
    void next(double e1, double e2, double* x) const noexcept {
        for (int j = 0; j < 3; ++j) x[j] = M[j][0] * q[0] + M[j][1] * q[1] + M[j][2] * q[2]
                                          + N[j][0] * (e1 + uPrev[0]) + N[j][1] * (e2 + uPrev[1]);
    }
    static double ip(const double* x, double e1, double e2) noexcept {
        const double is = (e2 - e1 - x[0] - px::kT2Rp * x[1] - x[2]) / (px::kT2Rp + px::kT2Rs); return x[1] + is;
    }
    void commit(const double* x, double e1, double e2) noexcept {for (int j = 0; j < 3; ++j) q[j] = std::abs(x[j]) < 1e-30 ? 0 : x[j]; uPrev[0] = e1; uPrev[1] = e2;}
    double a() const noexcept {return q[2];}
};

// ---------------------------------------------------------------------------------------------------------------------------
// P2 at its donor setup minimum: U1B is a unity follower, before the THAT1646 x2.
inline double muLineOutput(double tp3) noexcept {
    const double cap = px::kOutLeg, knee = cap * 0.8912509381337456, magnitude = std::abs(tp3);
    const double leg = magnitude <= knee ? tp3
        : std::copysign(knee + (cap-knee)*std::tanh((magnitude-knee)/(cap-knee)), tp3);
    return 2 * leg;
}

} // namespace vdl_comp
