// gmk_dk_runtime.h — Gear Mod Kit nodal DK runtime (C++17, header only, no dependencies).
// Same equations as kit/tools/dk.py: descriptor MNA  G x + U Q x' + Ni i(Nv x) = bu u + bdc,
// trapezoidal companion per reactive element (K = 2 fs), Newton on the device ports with SPICE pnjlim.
// Data (matrices, devices, pots) come from `gmk.py dk emit`; never edit numbers by hand.
// Real-time: prepare() allocates; rebuild() (pot change), dc() and process() do not allocate.
#pragma once
#include <cmath>
#include <vector>
#include <algorithm>
#include <cstring>

#if defined(_MSC_VER) && !defined(__clang__)
#  define GMK_RESTRICT __restrict
#else
#  define GMK_RESTRICT __restrict__
#endif

namespace gmkdk {

struct Trip { int r, c; double v; };
struct Pot { int a, b; double tot; int hi; int group; };            // R = tot*x (hi=0) or tot*(1-x) (hi=1), min 1 mOhm
struct Dev {
    int kind;      // 0 diode, 1 BJT, 2 core
    int k;         // first port index
    double p[17];  // diode: IS N RS | BJT: IS BF BR NF NR VAF VAR IKF IKR ISE NE ISC NC NKF RB RC RE | core: LS LM
    std::vector<int> wpos; std::vector<double> wratio;              // core: winding currents -> DC magnetising current
};
struct Config {
    const char* name; int M, ns, nv;
    std::vector<Trip> G0, U, Q, Nv, Ni;
    std::vector<Trip> bu, bdc, d;                                   // c = 0
    std::vector<Dev> dev; std::vector<Pot> pots; int npotgroups;
};

constexpr double VT = 1.38064852e-23 / 1.6021766208e-19 * 300.15;
constexpr double GMIN_DEV = 1e-12;

inline double pnjlim(double vnew, double vold, double vt, double vcrit) {
    if (vnew > vcrit && std::fabs(vnew - vold) > 2 * vt) {
        if (vold > 0) { double arg = 1 + (vnew - vold) / vt; return arg > 0 ? vold + vt * std::log(arg) : vcrit; }
        return vt * std::log(vnew / vt);
    }
    return vnew;
}

// dot product with 4 partial sums (vectorises without -ffast-math)
inline double dot(const double* a, const double* b, int n) {
    double s0 = 0, s1 = 0, s2 = 0, s3 = 0; int i = 0;
    for (; i + 4 <= n; i += 4) { s0 += a[i] * b[i]; s1 += a[i + 1] * b[i + 1]; s2 += a[i + 2] * b[i + 2]; s3 += a[i + 3] * b[i + 3]; }
    for (; i < n; ++i) s0 += a[i] * b[i];
    return (s0 + s1) + (s2 + s3);
}

class Model {
public:
    const Config* c = nullptr;
    int M = 0, ns = 0, nv = 0, nr = 0;
    double fs = 0, K = 0;
    long fails = 0, maxit = 0, samples = 0, iters = 0;
    bool dcok = false;

    void prepare(const Config& cfg, double sampleRate, const double* potx) {
        c = &cfg; M = cfg.M; ns = cfg.ns; nv = cfg.nv; nr = 2 + ns + nv;
        dev = cfg.dev;
        blk.assign(nv, 0); bsz.assign(nv, 1);                                 // Ji is block diagonal: 2x2 per BJT, 1x1 otherwise
        for (auto& d : dev) { blk[d.k] = d.k; if (d.kind == 1) { blk[d.k + 1] = d.k; bsz[d.k] = bsz[d.k + 1] = 2; } }
        vcrit.assign(nv, 0);
        for (auto& d : dev) {
            if (d.kind == 0) { double vt = d.p[1] * VT; vcrit[d.k] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 1) for (int j = 0; j < 2; ++j) { double vt = d.p[3 + j] * VT; vcrit[d.k + j] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
        }
        Jlu.assign(nv * nv, 0); jpiv.assign(nv, 0); luValid = false;
        G.assign(M * M, 0); Cd.assign(M * M, 0); A.assign(M * M, 0); X.assign(M * nr, 0); piv.assign(M, 0);
        Um.assign(M * ns, 0); Qm.assign(ns * M, 0); NvM.assign(nv * M, 0); NiM.assign(M * nv, 0); bu.assign(M, 0); bdc.assign(M, 0); dd.assign(M, 0);
        for (auto& t : cfg.U) Um[t.r * ns + t.c] += t.v;
        for (auto& t : cfg.Q) Qm[t.r * M + t.c] += t.v;
        for (auto& t : cfg.Nv) NvM[t.r * M + t.c] += t.v;
        for (auto& t : cfg.Ni) NiM[t.r * nv + t.c] += t.v;
        for (auto& t : cfg.bu) bu[t.r] += t.v;
        for (auto& t : cfg.bdc) bdc[t.r] += t.v;
        for (auto& t : cfg.d) dd[t.r] += t.v;
        for (int i = 0; i < M; ++i) for (int j = 0; j < M; ++j) {                // Cd = U Q
            double acc = 0; for (int q = 0; q < ns; ++q) acc += Um[i * ns + q] * Qm[q * M + j]; Cd[i * M + j] = acc; }
        Pu.assign(nv, 0); Pdc.assign(nv, 0); PU.assign(nv * ns, 0); Km.assign(nv * nv, 0);
        Su.assign(ns, 0); Sdc.assign(ns, 0); SU.assign(ns * ns, 0); SN.assign(ns * nv, 0); DU.assign(ns, 0); DN.assign(nv, 0);
        s.assign(ns, 0); s2.assign(ns, 0); v.assign(nv, 0); vdc.assign(nv, 0); vn.assign(nv, 0); cur.assign(nv, 0); Ji.assign(nv * nv, 0);
        curDc.assign(nv, 0); Bv.assign(nv, 0); Av.assign(nv * ns, 0); Blin.assign(ns, 0); Alin.assign(ns * ns, 0); Clin.assign(ns, 0); ds.assign(ns, 0); dvLin.assign(nv, 0);
        invScale.assign(nv, 1.0 / VT);
        for (auto& d : dev) {
            if (d.kind == 1) invScale[d.k + 1] = 0.0; // reverse-biased vbc is linear until collector saturation (v > 0.3V)
            if (d.kind == 2) invScale[d.k] = 1.0 / std::max(d.p[0], 1e-9);
        }
        J.assign(nv * nv, 0); r.assign(nv, 0); dv.assign(nv, 0); jp.assign(nv, 0); xdc.assign(M, 0); pin.assign(nv, 0); vprev.assign(nv, 0);
        pot.assign(std::max(cfg.npotgroups, 1), 0.5);
        if (potx) for (int g = 0; g < cfg.npotgroups; ++g) pot[g] = potx[g];
        fs = sampleRate;
        dcok = dc();
    }

    // back to the operating point computed in prepare() (cheap; used when a configuration is switched in)
    void resetToDC() { s = sdc; v = vdc; vprev = vdc; luValid = false; }

    // pot change: matrices only; states stay (they are reactive histories, independent of resistors)
    void setPots(const double* potx) { for (int g = 0; g < c->npotgroups; ++g) pot[g] = potx[g]; rebuild(2 * fs); buildLinear(); luValid = false; }

    double process(double u) {
        if (linReady) {
            const double* GMK_RESTRICT sd = sdc.data();
            const double* GMK_RESTRICT sp = s.data();
            double* GMK_RESTRICT dsp = ds.data();
            for (int i = 0; i < ns; ++i) dsp[i] = sp[i] - sd[i];
            double dvmax = 0.0;
            const double* GMK_RESTRICT invS = invScale.data();
            const double* GMK_RESTRICT vdcp = vdc.data();
            for (int q = 0; q < nv; ++q) {
                double d = Bv[q] * u + dot(&Av[q * ns], dsp, ns);
                dvLin[q] = d;
                double sc = invS[q];
                if (sc > 0.0) dvmax = std::max(dvmax, std::fabs(d) * sc);
                else if (vdcp[q] + d > 0.3) dvmax = 10.0; // BJT collector saturation guard
            }
            if (dvmax < 0.35) {
                const double y = ydc + Dlin * u + dot(Clin.data(), dsp, ns);
                double* GMK_RESTRICT s2p = s2.data();
                const double* GMK_RESTRICT al = Alin.data();
                const double* GMK_RESTRICT bl = Blin.data();
                for (int i = 0; i < ns; ++i) s2p[i] = sd[i] + bl[i] * u + dot(&al[i * ns], dsp, ns);
                std::swap(s, s2);
                for (int q = 0; q < nv; ++q) { vprev[q] = v[q]; v[q] = vdc[q] + dvLin[q]; }
                return y;
            }
        }
        for (int q = 0; q < nv; ++q) pin[q] = Pu[q] * u + Pdc[q] + dot(&PU[q * ns], s.data(), ns);
        for (int q = 0; q < nv; ++q) { vn[q] = 2 * v[q] - vprev[q]; vprev[q] = v[q]; }   // linear predictor, junction-limited
        limit(vn.data(), v.data()); std::swap(v, vn);
        if (!newton(pin.data(), 100, 1e-7)) {                              // rare: restart from the last solution, damped
            v = vprev; luValid = false; --fails; --samples;
            if (!newton(pin.data(), 200, 1e-7, true)) {                    // not converged to 1e-10: keep the last finite iterate
                bool fin = true; for (double x : v) fin &= std::isfinite(x);
                if (!fin) v = vprev;                                        // (counted in fails; never output NaN)
            }
        }
        eval(v.data(), cur.data(), nullptr);
        const double y = Du * u + Ddc + dot(DU.data(), s.data(), ns) - dot(DN.data(), cur.data(), nv);
        for (int i = 0; i < ns; ++i) s2[i] = Su[i] * u + Sdc[i] + dot(&SU[i * ns], s.data(), ns) - dot(&SN[i * nv], cur.data(), nv);
        std::swap(s, s2);
        return y;
    }

private:
    std::vector<double> G, Cd, A, X, Um, Qm, NvM, NiM, bu, bdc, dd, pot;
    std::vector<int> piv, jp, blk, bsz;
    std::vector<double> vprev, vcrit, Jlu, sdc;
    std::vector<int> jpiv;
    bool luValid = false;
    std::vector<Dev> dev;
    std::vector<double> Pu, Pdc, PU, Km, Su, Sdc, SU, SN, DU, DN, s, s2, v, vdc, vn, cur, Ji, J, r, dv, xdc, pin;
    std::vector<double> curDc, Bv, Av, Blin, Alin, Clin, ds, dvLin, invScale;
    double ydc = 0, Dlin = 0;
    bool linReady = false;
    double Du = 0, Ddc = 0;

    void assembleG() {
        std::fill(G.begin(), G.end(), 0.0);
        for (auto& t : c->G0) G[t.r * M + t.c] += t.v;
        for (auto& p : c->pots) {
            double x = pot[p.group]; double R = std::max(p.tot * (p.hi ? 1 - x : x), 1e-3), g = 1 / R;
            if (p.a >= 0) G[p.a * M + p.a] += g;
            if (p.b >= 0) G[p.b * M + p.b] += g;
            if (p.a >= 0 && p.b >= 0) { G[p.a * M + p.b] -= g; G[p.b * M + p.a] -= g; }
        }
    }

    // LU with partial pivoting of A (M x M) in place, then solve A X = [bu bdc U Ni] (nr columns)
    void factorSolve() {
        for (int i = 0; i < M; ++i) piv[i] = i;
        for (int k = 0; k < M; ++k) {
            int p = k; double best = std::fabs(A[k * M + k]);
            for (int i = k + 1; i < M; ++i) if (std::fabs(A[i * M + k]) > best) { best = std::fabs(A[i * M + k]); p = i; }
            if (p != k) { for (int j = 0; j < M; ++j) std::swap(A[k * M + j], A[p * M + j]); std::swap(piv[k], piv[p]); }
            double d = A[k * M + k]; if (d == 0.0) d = 1e-30;
            for (int i = k + 1; i < M; ++i) {
                double f = (A[i * M + k] /= d);
                if (f != 0) for (int j = k + 1; j < M; ++j) A[i * M + j] -= f * A[k * M + j];
            }
        }
        for (int col = 0; col < nr; ++col) {
            for (int i = 0; i < M; ++i) {
                int src = piv[i]; double b;
                if (col == 0) b = bu[src]; else if (col == 1) b = bdc[src];
                else if (col < 2 + ns) b = Um[src * ns + (col - 2)]; else b = NiM[src * nv + (col - 2 - ns)];
                X[i * nr + col] = b;
            }
            for (int i = 0; i < M; ++i) { double acc = X[i * nr + col]; for (int j = 0; j < i; ++j) acc -= A[i * M + j] * X[j * nr + col]; X[i * nr + col] = acc; }
            for (int i = M - 1; i >= 0; --i) { double acc = X[i * nr + col]; for (int j = i + 1; j < M; ++j) acc -= A[i * M + j] * X[j * nr + col]; X[i * nr + col] = acc / A[i * M + i]; }
        }
    }

    void rebuild(double Kval) {
        K = Kval; assembleG();
        for (int i = 0; i < M * M; ++i) A[i] = G[i] + K * Cd[i];
        factorSolve();
        auto Xc = [&](int i, int col) { return X[i * nr + col]; };
        for (int q = 0; q < nv; ++q) {
            double a0 = 0, a1 = 0;
            for (int i = 0; i < M; ++i) { double w = NvM[q * M + i]; if (w == 0) continue; a0 += w * Xc(i, 0); a1 += w * Xc(i, 1); }
            Pu[q] = a0; Pdc[q] = a1;
            for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += NvM[q * M + i] * Xc(i, 2 + j); PU[q * ns + j] = acc; }
            for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += NvM[q * M + i] * Xc(i, 2 + ns + j); Km[q * nv + j] = acc; }
        }
        Du = 0; Ddc = 0;
        for (int i = 0; i < M; ++i) { Du += dd[i] * Xc(i, 0); Ddc += dd[i] * Xc(i, 1); }
        for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += dd[i] * Xc(i, 2 + j); DU[j] = acc; }
        for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += dd[i] * Xc(i, 2 + ns + j); DN[j] = acc; }
        for (int a = 0; a < ns; ++a) {                                          // S* = 2K Q X*
            double su = 0, sdcVal = 0;
            for (int i = 0; i < M; ++i) { double w = 2 * K * Qm[a * M + i]; if (w == 0) continue; su += w * Xc(i, 0); sdcVal += w * Xc(i, 1); }
            Su[a] = su; Sdc[a] = sdcVal;
            for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Xc(i, 2 + j); SU[a * ns + j] = acc - (a == j ? 1.0 : 0.0); }
            for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Xc(i, 2 + ns + j); SN[a * nv + j] = acc; }
        }
    }

    void eval(const double* vv, double* i, double* Jo) {
        if (Jo) for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) Jo[l * nv + q] = 0.0;
        const double g = GMIN_DEV;
        for (auto& d : dev) {
            int k = d.k; const double* p = d.p;
            if (d.kind == 2) {
                double ls = p[0], L = p[1], l0 = p[2], a = (vv[k] + l0) / ls;
                double a0 = std::max(-50.0, std::min(50.0, l0 / ls)), c0 = std::cosh(a0), s0 = std::sinh(a0);
                double ac = std::max(-50.0, std::min(50.0, a)), ch = std::cosh(ac), sh = std::sinh(ac) + (a - ac) * ch;
                i[k] = ls / L * (sh - s0) - c0 * vv[k] / L;
                if (Jo) Jo[k * nv + k] = (ch - c0) / L;
                continue;
            }
            if (d.kind == 0) {
                double vt = p[1] * VT, e = std::exp(std::min(vv[k] / vt, 200.0));
                i[k] = p[0] * (e - 1) + g * vv[k]; if (Jo) Jo[k * nv + k] = p[0] * e / vt + g;
                continue;
            }
            const double IS = p[0], BF = p[1], BR = p[2], NF = p[3], NR = p[4], VAF = p[5], VAR = p[6], IKF = p[7], IKR = p[8],
                         ISE = p[9], NE = p[10], ISC = p[11], NC = p[12], NKF = p[13];
            double vbe = vv[k], vbc = vv[k + 1];
            double ef = std::exp(std::min(vbe / (NF * VT), 200.0)), er = std::exp(std::min(vbc / (NR * VT), 200.0));
            double cbe = IS * (ef - 1) + g * vbe, gbe = IS * ef / (NF * VT) + g;
            double cbc = IS * (er - 1) + g * vbc, gbc = IS * er / (NR * VT) + g;
            double cben = 0, gben = 0, cbcn = 0, gbcn = 0;
            if (ISE != 0) { double en = std::exp(std::min(vbe / (NE * VT), 200.0)); cben = ISE * (en - 1); gben = ISE * en / (NE * VT); }
            if (ISC != 0) { double en = std::exp(std::min(vbc / (NC * VT), 200.0)); cbcn = ISC * (en - 1); gbcn = ISC * en / (NC * VT); }
            double ova = VAF != 0 ? 1 / VAF : 0, ovb = VAR != 0 ? 1 / VAR : 0;
            double q1 = 1 / (1 - ova * vbc - ovb * vbe), dq1be = q1 * q1 * ovb, dq1bc = q1 * q1 * ova;
            double oik = IKF != 0 ? 1 / IKF : 0, oikr = IKR != 0 ? 1 / IKR : 0;
            double q2 = oik * cbe + oikr * cbc;
            double arg = std::max(1 + 4 * q2, 1e-30), sq = (NKF == 0.5) ? std::sqrt(arg) : std::pow(arg, NKF);
            double qb = q1 * (1 + sq) / 2;
            double dsq = (1 + 4 * q2 > 0) ? ((NKF == 0.5) ? 2.0 / sq : NKF * 4 * std::pow(arg, NKF - 1)) : 0.0;
            double dqbbe = dq1be * (1 + sq) / 2 + q1 * dsq * oik * gbe / 2;
            double dqbbc = dq1bc * (1 + sq) / 2 + q1 * dsq * oikr * gbc / 2;
            double it = (cbe - cbc) / qb;
            i[k] = it - cbc / BR - cbcn;
            i[k + 1] = cbe / BF + cben + cbc / BR + cbcn;
            if (Jo) {
                Jo[k * nv + k] = gbe / qb - it / qb * dqbbe;
                Jo[k * nv + k + 1] = -gbc / qb - it / qb * dqbbc - gbc / BR - gbcn;
                Jo[(k + 1) * nv + k] = gbe / BF + gben;
                Jo[(k + 1) * nv + k + 1] = gbc / BR + gbcn;
            }
        }
    }

    bool limit(double* vnew, const double* vold) {
        bool hit = false;
        for (auto& d : dev) {
            const double* p = d.p; int k = d.k;
            if (d.kind == 2) continue;
            if (d.kind == 0) { double vt = p[1] * VT, a = vnew[k]; vnew[k] = pnjlim(a, vold[k], vt, vcrit[k]); hit |= vnew[k] != a; continue; }
            double a = vnew[k], b = vnew[k + 1];
            vnew[k] = pnjlim(a, vold[k], p[3] * VT, vcrit[k]); vnew[k + 1] = pnjlim(b, vold[k + 1], p[4] * VT, vcrit[k + 1]);
            hit |= (vnew[k] != a) || (vnew[k + 1] != b);
        }
        return hit;
    }

    // Jacobian J = -Km Ji - I at the current v, LU-factored into Jlu (partial pivoting)
    void refreshJ() {
        const double* Kp = Km.data(); const double* Jp = Ji.data(); double* Jm = Jlu.data(); const int n = nv;
        for (int q = 0; q < n; ++q) for (int j = 0; j < n; ++j) {
            double a2 = 0; const int l0 = blk[j], l1 = l0 + bsz[j];
            for (int l = l0; l < l1; ++l) a2 += Kp[q * n + l] * Jp[l * n + j];
            Jm[q * n + j] = -a2 - (q == j ? 1.0 : 0.0);
        }
        for (int k = 0; k < n; ++k) {
            int pv = k; double best = std::fabs(Jm[k * n + k]);
            for (int i = k + 1; i < n; ++i) if (std::fabs(Jm[i * n + k]) > best) { best = std::fabs(Jm[i * n + k]); pv = i; }
            jpiv[k] = pv;
            if (pv != k) for (int j = 0; j < n; ++j) std::swap(Jm[k * n + j], Jm[pv * n + j]);
            double pivv = Jm[k * n + k]; if (pivv == 0.0) pivv = 1e-30;
            const double inv = 1.0 / pivv;
            for (int i = k + 1; i < n; ++i) { double f = (Jm[i * n + k] *= inv); if (f != 0) for (int j = k + 1; j < n; ++j) Jm[i * n + j] -= f * Jm[k * n + j]; }
        }
        luValid = true;
    }
    void luSolve(double* b) {
        const int n = nv; const double* Jm = Jlu.data();
        for (int k = 0; k < n; ++k) if (jpiv[k] != k) std::swap(b[k], b[jpiv[k]]);
        for (int i = 0; i < n; ++i) { double acc = b[i]; for (int j = 0; j < i; ++j) acc -= Jm[i * n + j] * b[j]; b[i] = acc; }
        for (int i = n - 1; i >= 0; --i) { double acc = b[i]; for (int j = i + 1; j < n; ++j) acc -= Jm[i * n + j] * b[j]; b[i] = acc / Jm[i * n + i]; }
    }

    void buildLinear() {
        linReady = false;
        if (nv == 0 || ns == 0) return;
        eval(vdc.data(), curDc.data(), Ji.data());
        refreshJ();
        for (int q = 0; q < nv; ++q) Bv[q] = -Pu[q];
        luSolve(Bv.data());
        for (int j = 0; j < ns; ++j) {
            for (int q = 0; q < nv; ++q) r[q] = -PU[q * ns + j];
            luSolve(r.data());
            for (int q = 0; q < nv; ++q) Av[q * ns + j] = r[q];
        }
        // JiBv = Ji * Bv
        for (int q = 0; q < nv; ++q) dv[q] = dot(&Ji[q * nv], Bv.data(), nv);
        ydc = Ddc + dot(DU.data(), sdc.data(), ns) - dot(DN.data(), curDc.data(), nv);
        Dlin = Du - dot(DN.data(), dv.data(), nv);
        for (int i = 0; i < ns; ++i) Blin[i] = Su[i] - dot(&SN[i * nv], dv.data(), nv);
        for (int j = 0; j < ns; ++j) {
            for (int q = 0; q < nv; ++q) {
                double acc = 0;
                const int l0 = blk[q], l1 = l0 + bsz[q];
                for (int l = l0; l < l1; ++l) acc += Ji[q * nv + l] * Av[l * ns + j];
                r[q] = acc;
            }
            Clin[j] = DU[j] - dot(DN.data(), r.data(), nv);
            for (int i = 0; i < ns; ++i) Alin[i * ns + j] = SU[i * ns + j] - dot(&SN[i * nv], r.data(), nv);
        }
        luValid = false;
        linReady = true;
    }

    // modified Newton: the LU of J is kept across iterations and samples and refreshed when convergence slows,
    // when pnjlim acts, or after a rebuild. Fixed point and stopping test are those of dk.py (|dv| < tol, |r| < 1e-9).
    double resid(const double* p, const double* vv) {                       // max |p - v - Km i(v)|, +inf if not finite
        eval(vv, cur.data(), nullptr); double m = 0;
        for (int q = 0; q < nv; ++q) { const double a = p[q] - vv[q] - dot(&Km[q * nv], cur.data(), nv); if (!std::isfinite(a)) return INFINITY; m = std::max(m, std::fabs(a)); }
        return m;
    }

    // modified Newton: the LU of J is kept while the iteration contracts (fresh at the first pass of each sample),
    // refreshed when convergence slows, when pnjlim acts, or after a rebuild. Fixed point and stopping test are
    // those of dk.py (|dv| < tol, |r| < 1e-9). damped: backtracking on |r| (used only after a failure).
    bool newton(const double* p, int maxiter, double tol, bool damped = false) {
        double prev = 1e300; bool fresh = false;
        for (int it = 1; it <= maxiter; ++it) {
            const bool needJ = !luValid || (!fresh && it > 1) || damped;
            eval(v.data(), cur.data(), needJ ? Ji.data() : nullptr);
            double rmax = 0; bool finite = true;
            for (int q = 0; q < nv; ++q) {
                const double acc = p[q] - v[q] - dot(&Km[q * nv], cur.data(), nv);
                r[q] = acc; dv[q] = -acc; finite &= std::isfinite(acc); rmax = std::max(rmax, std::fabs(acc));
            }
            if (!finite) { ++samples; iters += it; ++fails; return false; }
            if (needJ) { refreshJ(); fresh = true; } else fresh = false;
            luSolve(dv.data());
            for (int q = 0; q < nv; ++q) vn[q] = v[q] + dv[q];
            bool clamped = limit(vn.data(), v.data());
            if (damped) {                                                   // halve the step until |r| does not grow
                double rn = resid(p, vn.data());
                for (int h = 0; h < 30 && !(rn <= rmax); ++h) {
                    for (int q = 0; q < nv; ++q) vn[q] = v[q] + (vn[q] - v[q]) * 0.5;
                    rn = resid(p, vn.data());
                }
                clamped = true;
            }
            double dmax = 0; bool fin2 = true;
            for (int q = 0; q < nv; ++q) { fin2 &= std::isfinite(vn[q]); dmax = std::max(dmax, std::fabs(vn[q] - v[q])); }
            if (!fin2) { ++samples; iters += it; ++fails; return false; }
            std::swap(v, vn);
            if (dmax < tol && rmax < 1e-9) { ++samples; iters += it; maxit = std::max<long>(maxit, it); return true; }
            if (clamped || dmax > 0.25 * prev) luValid = false;
            else fresh = true;
            prev = dmax;
        }
        ++samples; iters += maxiter; maxit = std::max<long>(maxit, maxiter); ++fails; return false;
    }

    bool dc() {                                                                // capacitors open, inductors short; rails ramped
        for (auto& d : dev) if (d.kind == 2) d.p[2] = 0.0;
        rebuild(0.0); luValid = false;
        std::fill(v.begin(), v.end(), 0.0);
        bool ok = true; const int steps = 20;
        for (int st = 1; st <= steps; ++st) {
            double a = double(st) / steps;
            for (int q = 0; q < nv; ++q) pin[q] = a * Pdc[q];
            luValid = false;
            bool conv = newton(pin.data(), 200, 1e-10);
            ok &= conv;
        }
        eval(v.data(), cur.data(), nullptr);
        for (int i = 0; i < M; ++i) { double acc = X[i * nr + 1]; for (int q = 0; q < nv; ++q) acc -= X[i * nr + 2 + ns + q] * cur[q]; xdc[i] = acc; }
        for (auto& d : dev) if (d.kind == 2) {
            double im = 0; for (size_t j = 0; j < d.wpos.size(); ++j) im += d.wratio[j] * xdc[d.wpos[j]];
            d.p[2] = d.p[1] * im;
        }
        vdc = v; vprev = v;
        rebuild(2 * fs); luValid = false; fails = 0; samples = 0; iters = 0; maxit = 0;
        for (int a = 0; a < ns; ++a) { double acc = 0; for (int i = 0; i < M; ++i) acc += Qm[a * M + i] * xdc[i]; s[a] = K * acc; }
        sdc = s;
        buildLinear();
        return ok;
    }
};

} // namespace gmkdk
