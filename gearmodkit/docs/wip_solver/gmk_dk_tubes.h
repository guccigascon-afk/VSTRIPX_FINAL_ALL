// gmk_dk_tubes.h - stereo SIMD Newton for a stage made of exactly two equal-kind tubes (2 pentodes or 2 triodes, GG grid law).
// Lanes of a __m256d: [L.tube0, L.tube1 | R.tube0, R.tube1]. AVX2+FMA only; every other CPU / topology keeps the scalar solver.
#pragma once
#ifdef GMK_X64_AVX2
#ifndef GMK_TK_TOL
#define GMK_TK_TOL 1e-7
#endif
#ifndef GMK_TK_PRED
#define GMK_TK_PRED 1
#endif
#ifndef GMK_TK_MAXIT
#define GMK_TK_MAXIT 24
#endif
#if defined(_MSC_VER) && !defined(__clang__)
#define GMK_TK_INL __forceinline
#else
#define GMK_TK_INL inline __attribute__((always_inline))
#endif
#define TKF GMK_AVX2_FN GMK_TK_INL
namespace tk {
using D4 = __m256d;
TKF D4 set1(double x) noexcept { return _mm256_set1_pd(x); }
TKF D4 mul(D4 a, D4 b) noexcept { return _mm256_mul_pd(a, b); }
TKF D4 add(D4 a, D4 b) noexcept { return _mm256_add_pd(a, b); }
TKF D4 sub(D4 a, D4 b) noexcept { return _mm256_sub_pd(a, b); }
TKF D4 div(D4 a, D4 b) noexcept { return _mm256_div_pd(a, b); }
TKF D4 fma(D4 a, D4 b, D4 c) noexcept { return _mm256_fmadd_pd(a, b, c); }      // a*b + c
TKF D4 fnma(D4 a, D4 b, D4 c) noexcept { return _mm256_fnmadd_pd(a, b, c); }    // c - a*b
TKF D4 vabs(D4 a) noexcept { return _mm256_andnot_pd(_mm256_set1_pd(-0.0), a); }
TKF D4 swp(D4 a) noexcept { return _mm256_permute_pd(a, 5); }                    // the other tube of the same channel
TKF D4 ld(const double* p) noexcept { return _mm256_load_pd(p); }
TKF D4 sel(D4 a, D4 b, D4 m) noexcept { return _mm256_blendv_pd(a, b, m); }      // m ? b : a

// exp, |x| <= 700: 2^n * p(r), relative error 2e-14
TKF D4 vexp(D4 x) noexcept {
    const D4 n = _mm256_round_pd(mul(x, set1(1.4426950408889634074)), _MM_FROUND_TO_NEAREST_INT | _MM_FROUND_NO_EXC);
    D4 r = fnma(n, set1(6.93147180369123816490e-01), x); r = fnma(n, set1(1.90821492927058770002e-10), r);
    const D4 r2 = mul(r, r), r4 = mul(r2, r2);
    const D4 a = fma(set1(0.1666666666657257), r, set1(0.49999999999603306)), b = fma(set1(0.008333333386810134), r, set1(0.04166666698939146));
    const D4 c = fma(set1(0.00019841165217547704), r, set1(0.0013888807532284346)), d = fma(set1(2.7642897332264524e-06), r, set1(2.4882298001584895e-05));
    const D4 p = fma(fma(d, r2, c), r4, fma(b, r2, a));
    const D4 e = fma(p, r2, r);                                                    // exp(r) - 1
    const __m256i sh = _mm256_slli_epi64(_mm256_castpd_si256(add(n, set1(6755399441055744.0 + 1023.0))), 52);
    const D4 s = _mm256_castsi256_pd(sh);
    return fma(e, s, s);
}
// log, normal positive x; relative error of the mantissa part 1e-14
TKF D4 vlog(D4 x) noexcept {
    const __m256i ix = _mm256_castpd_si256(x), off = _mm256_set1_epi64x(0x3FE6A09E667F3BCDll);
    const __m256i t = _mm256_sub_epi64(ix, off);
    const __m256i eb = _mm256_and_si256(t, _mm256_set1_epi64x((long long)0xFFF0000000000000ull));
    const D4 m = _mm256_castsi256_pd(_mm256_sub_epi64(ix, eb));                    // [sqrt(1/2), sqrt(2))
    // exponent to double: (t >> 52) arithmetic; bias it so the shift can be logical
    const __m256i eu = _mm256_srli_epi64(_mm256_add_epi64(t, _mm256_set1_epi64x(0x4000000000000000ll)), 52);
    const D4 e = sub(_mm256_castsi256_pd(_mm256_or_si256(eu, _mm256_set1_epi64x(0x4330000000000000ll))), set1(4503599627370496.0 + 1024.0));
    const D4 f = sub(m, set1(1.0)), s = div(f, add(m, set1(1.0))), z = mul(s, s), z2 = mul(z, z);
    const D4 R = fma(fma(set1(0.19666009963935455), z2, fma(set1(0.22169941204346455), z, set1(0.28572277074064945))), z2, fma(set1(0.39999993779147486), z, set1(0.6666666668251644)));
    const D4 l = fma(mul(s, z), R, add(s, s));
    return fma(e, set1(6.93147180369123816490e-01), fma(e, set1(1.90821492927058770002e-10), l));
}
TKF D4 vatanPos(D4 x) noexcept {                                                  // x >= 0
    const D4 one = set1(1.0), big = _mm256_cmp_pd(x, set1(2.414213562373095), _CMP_GT_OQ), mid = _mm256_andnot_pd(big, _mm256_cmp_pd(x, set1(0.4142135623730951), _CMP_GT_OQ));
    const D4 num = sel(sel(x, sub(x, one), mid), set1(-1.0), big), den = sel(sel(one, add(x, one), mid), x, big);
    const D4 base = _mm256_or_pd(_mm256_and_pd(mid, set1(0.78539816339744830962)), _mm256_and_pd(big, set1(1.57079632679489661923)));
    const D4 t = div(num, den), z = mul(t, t), z2 = mul(z, z), z4 = mul(z2, z2);
    const D4 lo = fma(fma(set1(0.11110225284315747), z, set1(-0.1428568309445609)), z2, fma(set1(0.1999999944306007), z, set1(-0.33333333329654835)));
    const D4 hi = fma(fma(set1(0.03005413138847868), z, set1(-0.05831362224892808)), z2, fma(set1(0.07551212887334835), z, set1(-0.0907649893278811)));
    const D4 p = fma(hi, z4, lo);
    return add(base, fma(mul(t, z), p, t));
}
// softplus and its slope: l = ln(1 + e^a), sg = e^a / (1 + e^a)
TKF void vsoftplus(D4 a, D4& l, D4& sg) noexcept {
    const D4 one = set1(1.0), big = _mm256_cmp_pd(a, set1(40.0), _CMP_GT_OQ);
    const D4 ea = vexp(_mm256_max_pd(_mm256_min_pd(a, set1(40.0)), set1(-700.0)));
    const D4 u = add(ea, one), iu = div(one, u);
    sg = mul(ea, iu);
    l = sel(fma(sub(ea, sub(u, one)), iu, vlog(u)), a, big);
}
TKF D4 vpow(D4 x, D4 y) noexcept { return vexp(mul(y, vlog(x))); }
} // namespace tk

struct TubePair {
    using D4 = __m256d;
    alignas(32) double Kd[3][3][4], Ko[3][3][4];
    alignas(32) double imu[4], ex[4], ikg1[4], ikg2[4], kp[4], ikp[4], kvb[4], ikvb[4], gg[4], xi[4], cg[4], icg[4], w[3][4];
    // predictor history: the last solutions (3 ports x 4 lanes)
    alignas(32) double v0[3][4], v1[3][4], v2[3][4], cur[3][4];
    alignas(32) double q0[3][4], q1[3][4], q2[3][4], Js[3][3][4]; int hot = 0, hist = 0;   // port sources of the same samples, last device slopes
    int np = 0; bool on = false; unsigned genL = 0, genR = 0, matL = 0, matR = 0; const void* peer = nullptr;
    long iters = 0, solves = 0, fb = 0;

    // conduction part of the device law, all tubes of kind P (3 ports) or T (2 ports)
    TKF void grid(D4 vg, D4& i, D4& j) const noexcept {
        using namespace tk; const D4 g = set1(GMIN_DEV), a = mul(ld(cg), vg), onm = _mm256_cmp_pd(a, set1(-14.0), _CMP_GT_OQ);
        i = mul(g, vg); j = g;
        if (_mm256_movemask_pd(onm)) {
            D4 l, sg; vsoftplus(a, l, sg); const D4 s_ = mul(l, ld(icg));
            const D4 ig = _mm256_and_pd(onm, mul(ld(gg), vpow(_mm256_max_pd(s_, set1(1e-30)), ld(xi))));
            i = add(i, ig); j = add(j, _mm256_and_pd(onm, mul(mul(ld(xi), div(ig, s_)), sg)));
        }
    }
    template <int NP> TKF void eval(const D4* v, D4* i, D4 J[3][3]) const noexcept {
        using namespace tk; const D4 g = set1(GMIN_DEV), one = set1(1.0), tiny = set1(1e-30);
        if constexpr (NP == 3) {
            const D4 vp = v[0], v2_ = v[1], vg = v[2];
            D4 onp = _mm256_and_pd(_mm256_cmp_pd(vp, _mm256_setzero_pd(), _CMP_GT_OQ), _mm256_cmp_pd(v2_, set1(1e-6), _CMP_GT_OQ));
            const D4 q = div(vg, sel(one, v2_, onp));
            D4 l, sg; vsoftplus(mul(ld(kp), add(ld(imu), q)), l, sg);
            const D4 lk = mul(l, ld(ikp)), e1 = mul(v2_, lk);
            onp = _mm256_and_pd(onp, _mm256_cmp_pd(e1, tiny, _CMP_GT_OQ));
            const D4 e1s = sel(one, e1, onp);
            const D4 u2 = fma(v2_, ld(imu), vg), ons = _mm256_and_pd(_mm256_cmp_pd(v2_, _mm256_setzero_pd(), _CMP_GT_OQ), _mm256_cmp_pd(u2, tiny, _CMP_GT_OQ));
            const D4 u2s = sel(one, u2, ons);
            const D4 e = ld(ex), x = mul(_mm256_and_pd(vp, onp), ld(ikvb));
            const D4 base = _mm256_and_pd(onp, mul(vpow(e1s, e), ld(ikg1)));
            const D4 pu2 = _mm256_and_pd(ons, mul(vpow(u2s, e), ld(ikg2)));
            const D4 at = vatanPos(x), dat = mul(ld(ikvb), div(one, fma(x, x, one)));
            const D4 inv = div(e, mul(e1s, u2s));                                  // one division for ex/e1 and ex/u2
            const D4 dbase = mul(mul(base, at), mul(inv, u2s)), du2 = mul(pu2, mul(inv, e1s));
            i[0] = fma(base, at, mul(g, vp)); i[1] = fma(g, v2_, pu2);
            J[0][0] = fma(base, dat, g); J[0][1] = mul(dbase, fnma(q, sg, lk)); J[0][2] = mul(dbase, sg);
            J[1][1] = fma(du2, ld(imu), g); J[1][2] = du2;
            const D4 lows = _mm256_cmp_pd(v2_, set1(0.5), _CMP_LT_OQ);
            if (_mm256_movemask_pd(_mm256_and_pd(lows, ons))) lowScreen(v2_, pu2, du2, i[1], J[1][1], J[1][2]);
            grid(vg, i[2], J[2][2]);
        } else {
            const D4 vp = v[0], vg = v[1]; D4 onp = _mm256_cmp_pd(vp, _mm256_setzero_pd(), _CMP_GT_OQ);
            const D4 vp2 = mul(vp, vp), r2 = add(ld(kvb), vp2), sv = _mm256_sqrt_pd(r2), isv = div(one, sv), q = mul(vg, isv);
            D4 l, sg; vsoftplus(mul(ld(kp), add(ld(imu), q)), l, sg);
            const D4 lk = mul(l, ld(ikp)), e1 = mul(vp, lk);
            onp = _mm256_and_pd(onp, _mm256_cmp_pd(e1, tiny, _CMP_GT_OQ));
            const D4 e1s = sel(one, e1, onp), e = ld(ex);
            const D4 coef = _mm256_and_pd(onp, mul(vpow(e1s, e), ld(ikg1)));       // ikg1 = 2 / KG1
            const D4 dcoef = mul(coef, div(e, e1s));
            i[0] = fma(g, vp, coef);
            const D4 x = mul(vp, isv);
            J[0][0] = fma(dcoef, fnma(mul(mul(x, x), q), sg, lk), g); J[0][1] = mul(dcoef, mul(x, sg));
            grid(vg, i[1], J[1][1]);
        }
    }
    GMK_AVX2_FN void lowScreen(D4 v2_, D4 pu2, D4 du2, D4& i1, D4& j11, D4& j12) const noexcept {   // rare: screen below 0.5 V
        alignas(32) double v[4], p[4], d[4], i[4], a[4], b[4]; _mm256_store_pd(v, v2_); _mm256_store_pd(p, pu2); _mm256_store_pd(d, du2);
        for (int k = 0; k < 4; ++k) { const double sg = v[k] < 0.5 ? std::tanh(v[k] * 100.0) : 1.0, ds = v[k] < 0.5 ? 100.0 * (1.0 - sg * sg) : 0.0;
            i[k] = p[k] * sg + GMIN_DEV * v[k]; a[k] = d[k] * sg * imu[k] + p[k] * ds + GMIN_DEV; b[k] = d[k] * sg; }
        i1 = _mm256_load_pd(i); j11 = _mm256_load_pd(a); j12 = _mm256_load_pd(b);
    }
    template <int NP> TKF void Kmul(const D4* c, D4* y) const noexcept {
        using namespace tk; D4 sc[3]; for (int j = 0; j < NP; ++j) sc[j] = swp(c[j]);
        for (int i = 0; i < NP; ++i) { D4 a = mul(ld(Kd[i][0]), c[0]); a = fma(ld(Ko[i][0]), sc[0], a);
            for (int j = 1; j < NP; ++j) { a = fma(ld(Kd[i][j]), c[j], a); a = fma(ld(Ko[i][j]), sc[j], a); } y[i] = a; }
    }
    // (I + K J) dv = r for both channels: 2x2 blocks of NP x NP, both tubes eliminated at the same time
    template <int NP> TKF void solve(const D4 J[3][3], const D4* r, D4* dv) const noexcept {
        using namespace tk; const D4 one = set1(1.0);
        D4 A[3][7], sJ[3][3];
        for (int l = 0; l < NP; ++l) for (int j = l; j < NP; ++j) sJ[l][j] = swp(J[l][j]);
        for (int i = 0; i < NP; ++i) {
            for (int j = 0; j < NP; ++j) {
                D4 a = mul(ld(Kd[i][0]), J[0][j]), o = mul(ld(Ko[i][0]), sJ[0][j]);
                for (int l = 1; l <= j; ++l) { a = fma(ld(Kd[i][l]), J[l][j], a); o = fma(ld(Ko[i][l]), sJ[l][j], o); }
                A[i][j] = i == j ? add(a, one) : a; A[i][NP + j] = o;
            }
            A[i][2 * NP] = r[i];
        }
        elim<NP, NP + 1>(A);
        D4 B[3][7], sZ[3][3]; const D4 sw[3] = {swp(A[0][2 * NP]), swp(A[1][2 * NP]), NP == 3 ? swp(A[2][2 * NP]) : one};
        for (int i = 0; i < NP; ++i) for (int j = 0; j < NP; ++j) sZ[i][j] = swp(A[i][NP + j]);
        for (int i = 0; i < NP; ++i) {
            for (int j = 0; j < NP; ++j) { D4 a = i == j ? one : _mm256_setzero_pd(); for (int l = 0; l < NP; ++l) a = fnma(A[i][NP + l], sZ[l][j], a); B[i][j] = a; }
            D4 a = A[i][2 * NP]; for (int l = 0; l < NP; ++l) a = fnma(A[i][NP + l], sw[l], a); B[i][NP] = a;
        }
        elim<NP, 1>(B);
        for (int i = 0; i < NP; ++i) dv[i] = B[i][NP];
    }
    template <int NP, int NR> static TKF void elim(D4 A[3][7]) noexcept {        // Gauss, right-hand sides in columns NP..NP+NR-1
        using namespace tk;
        for (int k = 0; k < NP; ++k) {
            const D4 iv = div(set1(1.0), A[k][k]);
            for (int j = k + 1; j < NP + NR; ++j) A[k][j] = mul(A[k][j], iv);
            for (int i = k + 1; i < NP; ++i) for (int j = k + 1; j < NP + NR; ++j) A[i][j] = fnma(A[i][k], A[k][j], A[i][j]);
        }
        for (int k = NP - 2; k >= 0; --k) for (int l = k + 1; l < NP; ++l) for (int j = NP; j < NP + NR; ++j) A[k][j] = fnma(A[k][l], A[l][j], A[k][j]);
    }
    // returns false: not converged (state of the history untouched) -> caller runs the scalar solver
    template <int NP> TKF bool newton(const D4* pin) noexcept {
        using namespace tk; D4 v[3], i[3], J[3][3], y[3], r[3], dv[3];
        const D4 three = set1(3.0);
        for (int p = 0; p < NP; ++p) v[p] = fma(three, sub(ld(v0[p]), ld(v1[p])), ld(v2[p]));
        if (GMK_TK_PRED && hot && hist >= 3) {                                  // the port sources of this sample are known: correct the extrapolation by the last slope, v += (I + K J)^-1 (pin - pin extrapolated)
            for (int a = 0; a < NP; ++a) for (int b = a; b < NP; ++b) J[a][b] = ld(Js[a][b]);
            for (int p = 0; p < NP; ++p) r[p] = sub(pin[p], fma(three, sub(ld(q0[p]), ld(q1[p])), ld(q2[p])));
            solve<NP>(J, r, dv); for (int p = 0; p < NP; ++p) v[p] = add(v[p], dv[p]);
        }
        ++solves;
        for (int it = 1; it <= GMK_TK_MAXIT; ++it) {
            eval<NP>(v, i, J); Kmul<NP>(i, y);
            for (int p = 0; p < NP; ++p) r[p] = sub(sub(pin[p], v[p]), y[p]);
            solve<NP>(J, r, dv);
            D4 e = mul(mul(dv[0], dv[0]), ld(w[0])); for (int p = 1; p < NP; ++p) e = _mm256_max_pd(e, mul(mul(dv[p], dv[p]), ld(w[p])));
            const int ok = _mm256_movemask_pd(_mm256_cmp_pd(e, set1(GMK_TK_TOL), _CMP_LT_OQ));
            if (ok == 15) {                                                         // error left ~ curvature * dv^2: take the currents of the tangent at v + dv (KCL exact)
                i[0] = fma(J[0][0], dv[0], i[0]); for (int j = 1; j < NP; ++j) i[0] = fma(J[0][j], dv[j], i[0]);
                if (NP == 3) { i[1] = fma(J[1][1], dv[1], fma(J[1][2], dv[2], i[1])); i[2] = fma(J[2][2], dv[2], i[2]); } else i[1] = fma(J[1][1], dv[1], i[1]);
                iters += it; hot = it > 1 ? 32 : hot - (hot > 0); if (hist < 3) ++hist;
                for (int a = 0; a < NP; ++a) for (int b = a; b < NP; ++b) _mm256_store_pd(Js[a][b], J[a][b]);
                for (int p = 0; p < NP; ++p) { _mm256_store_pd(q2[p], ld(q1[p])); _mm256_store_pd(q1[p], ld(q0[p])); _mm256_store_pd(q0[p], pin[p]); }
                for (int p = 0; p < NP; ++p) {
                    _mm256_store_pd(v2[p], ld(v1[p])); _mm256_store_pd(v1[p], ld(v0[p])); _mm256_store_pd(v0[p], add(v[p], dv[p])); _mm256_store_pd(cur[p], i[p]);
                }
                return true;
            }
            for (int p = 0; p < NP; ++p) {
                D4 n = add(v[p], dv[p]);
                if (p < NP - 1) n = sel(n, mul(set1(0.1), v[p]), _mm256_and_pd(_mm256_cmp_pd(v[p], set1(1e-9), _CMP_GT_OQ), _mm256_cmp_pd(n, _mm256_setzero_pd(), _CMP_LE_OQ)));
                v[p] = n;
            }
        }
        ++fb; iters += GMK_TK_MAXIT; return false;
    }
    void setup(const std::vector<Dev>& dev, const std::vector<double>& curv, int nv) noexcept {
        on = false; peer = nullptr;
        if (dev.size() != 2 || dev[0].kind != dev[1].kind) return;
        const int kind = dev[0].kind; np = kind == 9 ? 3 : kind == 4 ? 2 : 0;
        if (!np || nv != 2 * np || dev[0].k != 0 || dev[1].k != np) return;
        for (int d = 0; d < 2; ++d) if (!(dev[size_t(d)].p[kind == 9 ? 8 : 7] > 0.0)) return;
        for (int l = 0; l < 4; ++l) {
            const double* p = dev[size_t(l & 1)].p; const int o = kind == 9 ? 1 : 0;
            imu[l] = 1.0 / p[0]; ex[l] = p[1]; ikg1[l] = (o ? 1.0 : 2.0) / p[2]; ikg2[l] = o ? 1.0 / p[3] : 0.0; kp[l] = p[3 + o]; ikp[l] = 1.0 / kp[l]; kvb[l] = p[4 + o]; ikvb[l] = 1.0 / kvb[l];
            gg[l] = p[7 + o]; xi[l] = p[8 + o]; cg[l] = p[9 + o]; icg[l] = 1.0 / cg[l];
            for (int q = 0; q < np; ++q) w[q][l] = 0.5 * curv[size_t((l & 1) * np + q)];
        }
        on = true;
    }
    void setK(const double* Km) noexcept {
        const int n = 2 * np;
        for (int i = 0; i < np; ++i) for (int j = 0; j < np; ++j) for (int l = 0; l < 4; ++l) { const int a = l & 1, b = a ^ 1;
            Kd[i][j][l] = Km[(a * np + i) * n + a * np + j]; Ko[i][j][l] = Km[(a * np + i) * n + b * np + j]; }
    }
    void seed(const double* vL, const double* vR) noexcept {
        for (int p = 0; p < np; ++p) { v0[p][0] = vL[p]; v0[p][1] = vL[np + p]; v0[p][2] = vR[p]; v0[p][3] = vR[np + p]; for (int l = 0; l < 4; ++l) v1[p][l] = v2[p][l] = v0[p][l]; } hist = hot = 0;
    }
    void out(const double a[3][4], double* L, double* R) const noexcept { for (int p = 0; p < np; ++p) { L[p] = a[p][0]; L[np + p] = a[p][1]; R[p] = a[p][2]; R[np + p] = a[p][3]; } }
    // ---- linear part of the stage: port sources (pin) and [s' ; y], columns padded to 4 rows ----
    static constexpr int kMaxNs = 15;
    alignas(32) double Pc[(kMaxNs + 2) * 8], Sc[(kMaxNs + 8) * 16];                 // Pc columns: s.., u, 1 | Sc columns: s.., i.., u, 1
    int ns = 0, rv = 0; bool lin = false;
    // row order of Pc: (t0 p0, t1 p0, t0 p1, t1 p1, t0 p2, t1 p2, 0, 0); currents enter Sc in the same order
    int prow(int q) const noexcept { const int t = q / np, p = q % np; return 2 * p + t; }
    void setLin(int ns_, const double* Pu, const double* Pdc, const double* PU, double Du, double Ddc, const double* DU, const double* DN,
                const double* Su, const double* Sdc, const double* SU, const double* SN) noexcept {
        ns = ns_; const int nv = 2 * np; lin = ns >= 1 && ns <= kMaxNs; if (!lin) return;
        rv = (ns + 1 + 3) / 4;
        std::memset(Pc, 0, sizeof Pc); std::memset(Sc, 0, sizeof Sc);
        for (int q = 0; q < nv; ++q) { const int r = prow(q); for (int j = 0; j < ns; ++j) Pc[j * 8 + r] = PU[q * ns + j]; Pc[ns * 8 + r] = Pu[q]; Pc[(ns + 1) * 8 + r] = Pdc[q]; }
        const int R = 4 * rv;
        for (int i = 0; i < ns; ++i) { for (int j = 0; j < ns; ++j) Sc[j * R + i] = SU[i * ns + j]; for (int q = 0; q < nv; ++q) Sc[(ns + prow(q)) * R + i] = -SN[i * nv + q];
            Sc[(ns + nv) * R + i] = Su[i]; Sc[(ns + nv + 1) * R + i] = Sdc[i]; }
        for (int j = 0; j < ns; ++j) Sc[j * R + ns] = DU[j]; for (int q = 0; q < nv; ++q) Sc[(ns + prow(q)) * R + ns] = -DN[q];
        Sc[(ns + nv) * R + ns] = Du; Sc[(ns + nv + 1) * R + ns] = Ddc;
    }
    template <int NP> TKF void ports(const double* sL, const double* sR, double uL, double uR, D4* pin) const noexcept {
        using namespace tk; const int n = ns; const double* c = Pc + n * 8; constexpr bool two = NP == 3;
        D4 bl = set1(uL), br = set1(uR), aL = fma(ld(c), bl, ld(c + 8)), aR = fma(ld(c), br, ld(c + 8)), cL = aL, cR = aR;
        if (two) { cL = fma(ld(c + 4), bl, ld(c + 12)); cR = fma(ld(c + 4), br, ld(c + 12)); }
        c = Pc;
        for (int j = 0; j < n; ++j, c += 8) { bl = set1(sL[j]); br = set1(sR[j]); aL = fma(ld(c), bl, aL); aR = fma(ld(c), br, aR); if (two) { cL = fma(ld(c + 4), bl, cL); cR = fma(ld(c + 4), br, cR); } }
        pin[0] = _mm256_permute2f128_pd(aL, aR, 0x20); pin[1] = _mm256_permute2f128_pd(aL, aR, 0x31); if (two) pin[2] = _mm256_permute2f128_pd(cL, cR, 0x20);
    }
    // s' and y of one channel; cu = currents of that channel in row order. Returns false when a value is out of the state guard (NaN included)
    template <int NP, int RV> TKF bool state(const double* s, const double* cu, double u, double* s2, double& y) const noexcept {
        using namespace tk; constexpr int R = 4 * RV; const double* c = Sc; const int n = ns; D4 a[RV];
        { const D4 b = set1(s[0]); for (int r = 0; r < RV; ++r) a[r] = mul(ld(c + 4 * r), b); c += R; }
        for (int j = 1; j < n; ++j, c += R) { const D4 b = set1(s[j]); for (int r = 0; r < RV; ++r) a[r] = fma(ld(c + 4 * r), b, a[r]); }
        for (int q = 0; q < 2 * NP; ++q, c += R) { const D4 b = set1(cu[q]); for (int r = 0; r < RV; ++r) a[r] = fma(ld(c + 4 * r), b, a[r]); }
        const D4 b = set1(u); D4 m = _mm256_setzero_pd(); alignas(32) double t[R]; int bad = 0;
        const D4 lim = set1(1e7);
        for (int r = 0; r < RV; ++r) { a[r] = add(fma(ld(c + 4 * r), b, a[r]), ld(c + R + 4 * r)); bad |= _mm256_movemask_pd(_mm256_cmp_pd(vabs(a[r]), lim, _CMP_NLT_UQ)); _mm256_store_pd(t + 4 * r, a[r]); }
        (void)m; y = t[n]; std::memcpy(s2, t, sizeof(double) * size_t(n));       // y sits right after the last state
        return bad == 0 && std::fabs(y) < 1e6;
    }
    template <int NP, int RV> GMK_AVX2_FN bool stepN(const double* sL, const double* sR, double uL, double uR, double* s2L, double* s2R, double& yL, double& yR, bool& okL, bool& okR) noexcept {
        D4 pin[3]; ports<NP>(sL, sR, uL, uR, pin);
        if (!newton<NP>(pin)) { _mm256_zeroupper(); return false; }
        finish<NP, RV>(sL, sR, uL, uR, s2L, s2R, yL, yR, okL, okR);
        _mm256_zeroupper(); return true;
    }
    template <int NP, int RV> TKF void finish(const double* sL, const double* sR, double uL, double uR, double* s2L, double* s2R, double& yL, double& yR, bool& okL, bool& okR) noexcept {
        alignas(32) double cL[8], cR[8];
        const D4 i0 = tk::ld(cur[0]), i1 = tk::ld(cur[1]);
        _mm256_store_pd(cL, _mm256_permute2f128_pd(i0, i1, 0x20)); _mm256_store_pd(cR, _mm256_permute2f128_pd(i0, i1, 0x31));
        if (NP == 3) { const D4 i2 = tk::ld(cur[2]); _mm256_store_pd(cL + 4, i2); _mm_store_pd(cR + 4, _mm256_extractf128_pd(i2, 1)); }
        okL = state<NP, RV>(sL, cL, uL, s2L, yL); okR = state<NP, RV>(sR, cR, uR, s2R, yR);
    }
    bool step(const double* sL, const double* sR, double uL, double uR, double* s2L, double* s2R, double& yL, double& yR, bool& okL, bool& okR) noexcept {
        if (np == 3) switch (rv) { case 3: return stepN<3, 3>(sL, sR, uL, uR, s2L, s2R, yL, yR, okL, okR); case 4: return stepN<3, 4>(sL, sR, uL, uR, s2L, s2R, yL, yR, okL, okR); case 2: return stepN<3, 2>(sL, sR, uL, uR, s2L, s2R, yL, yR, okL, okR); default: return false; }
        switch (rv) { case 2: return stepN<2, 2>(sL, sR, uL, uR, s2L, s2R, yL, yR, okL, okR); case 3: return stepN<2, 3>(sL, sR, uL, uR, s2L, s2R, yL, yR, okL, okR); case 4: return stepN<2, 4>(sL, sR, uL, uR, s2L, s2R, yL, yR, okL, okR); default: return false; }
    }
};
#endif
