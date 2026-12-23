// gmk_dk_runtime.h has two parts. Part A (GMK_TK_PASS): the stereo tube kernel, one source in Highway ops, compiled once per instruction set because this
// file includes itself with HWY_TARGET set. That is why there is no `#pragma once`. Part B: the runtime. Edit templates/dk_rt/*.h, then bundle_runtime.py.
#ifdef GMK_TK_PASS
#include "hwy/highway.h"
// Two tubes x two channels in one Newton: AVX2 = 1 x 4 lanes, SSE2 and NEON = 2 x 2 lanes. Lanes: L.tube0, L.tube1, R.tube0, R.tube1.
HWY_BEFORE_NAMESPACE();
namespace gmkdk { namespace HWY_NAMESPACE {
namespace hn = hwy::HWY_NAMESPACE;
#define TKF static HWY_INLINE
#if HWY_MAX_BYTES >= 32
using DT = hn::FixedTag<double, 4>; using D4 = hn::Vec<DT>;
#define TK1(expr) { const DT d; (void)d; return expr; }
TKF D4 set1(double x) noexcept TK1(hn::Set(d, x))
TKF D4 zero() noexcept TK1(hn::Zero(d))
TKF D4 ld(const double* p) noexcept TK1(hn::Load(d, p))
TKF void st(double* p, D4 a) noexcept { hn::Store(a, DT(), p); }
TKF D4 mul(D4 a, D4 b) noexcept { return hn::Mul(a, b); }
TKF D4 add(D4 a, D4 b) noexcept { return hn::Add(a, b); }
TKF D4 sub(D4 a, D4 b) noexcept { return hn::Sub(a, b); }
TKF D4 div(D4 a, D4 b) noexcept { return hn::Div(a, b); }
TKF D4 fma(D4 a, D4 b, D4 c) noexcept { return hn::MulAdd(a, b, c); }
TKF D4 fnma(D4 a, D4 b, D4 c) noexcept { return hn::NegMulAdd(a, b, c); }
TKF D4 vabs(D4 a) noexcept { return hn::Abs(a); }
TKF D4 vsqrt(D4 a) noexcept { return hn::Sqrt(a); }
TKF D4 vmax(D4 a, D4 b) noexcept { return hn::Max(a, b); }
TKF D4 vmin(D4 a, D4 b) noexcept { return hn::Min(a, b); }
TKF D4 band(D4 a, D4 b) noexcept { return hn::And(a, b); }
TKF D4 gt(D4 a, D4 b) noexcept TK1(hn::VecFromMask(d, hn::Gt(a, b)))
TKF D4 lt(D4 a, D4 b) noexcept TK1(hn::VecFromMask(d, hn::Lt(a, b)))
TKF D4 le(D4 a, D4 b) noexcept TK1(hn::VecFromMask(d, hn::Le(a, b)))
TKF D4 sel(D4 a, D4 b, D4 m) noexcept { return hn::IfThenElse(hn::MaskFromVec(m), b, a); }      // m ? b : a
TKF bool any(D4 m) noexcept { return !hn::AllFalse(DT(), hn::MaskFromVec(m)); }
TKF bool all(D4 m) noexcept { return hn::AllTrue(DT(), hn::MaskFromVec(m)); }
TKF D4 swp(D4 a) noexcept { return hn::Shuffle01(a); }                                          // the other tube of the same channel
TKF D4 lolo(D4 a, D4 b) noexcept TK1(hn::ConcatLowerLower(d, b, a))
TKF D4 hihi(D4 a, D4 b) noexcept TK1(hn::ConcatUpperUpper(d, b, a))
#define TK_FN(name, fn) TKF D4 name(D4 a) noexcept TK1(fn(d, a))
#else
using DT = hn::FixedTag<double, 2>; using V2 = hn::Vec<DT>; struct D4 { V2 a, b; };             // a = left channel, b = right channel
#define TK_BI(name, fn) TKF D4 name(D4 x, D4 y) noexcept { return {fn(x.a, y.a), fn(x.b, y.b)}; }
#define TK_CMP(name, fn) TKF D4 name(D4 x, D4 y) noexcept { const DT d; return {hn::VecFromMask(d, fn(x.a, y.a)), hn::VecFromMask(d, fn(x.b, y.b))}; }
TKF D4 set1(double x) noexcept { const DT d; return {hn::Set(d, x), hn::Set(d, x)}; }
TKF D4 zero() noexcept { const DT d; return {hn::Zero(d), hn::Zero(d)}; }
TKF D4 ld(const double* p) noexcept { const DT d; return {hn::Load(d, p), hn::Load(d, p + 2)}; }
TKF void st(double* p, D4 x) noexcept { const DT d; hn::Store(x.a, d, p); hn::Store(x.b, d, p + 2); }
TK_BI(mul, hn::Mul) TK_BI(add, hn::Add) TK_BI(sub, hn::Sub) TK_BI(div, hn::Div) TK_BI(vmax, hn::Max) TK_BI(vmin, hn::Min) TK_BI(band, hn::And)
TKF D4 fma(D4 x, D4 y, D4 z) noexcept { return {hn::MulAdd(x.a, y.a, z.a), hn::MulAdd(x.b, y.b, z.b)}; }
TKF D4 fnma(D4 x, D4 y, D4 z) noexcept { return {hn::NegMulAdd(x.a, y.a, z.a), hn::NegMulAdd(x.b, y.b, z.b)}; }
TKF D4 vabs(D4 x) noexcept { return {hn::Abs(x.a), hn::Abs(x.b)}; }
TKF D4 vsqrt(D4 x) noexcept { return {hn::Sqrt(x.a), hn::Sqrt(x.b)}; }
TK_CMP(gt, hn::Gt) TK_CMP(lt, hn::Lt) TK_CMP(le, hn::Le)
TKF D4 sel(D4 x, D4 y, D4 m) noexcept { return {hn::IfThenElse(hn::MaskFromVec(m.a), y.a, x.a), hn::IfThenElse(hn::MaskFromVec(m.b), y.b, x.b)}; }
TKF bool any(D4 m) noexcept { const DT d; return !(hn::AllFalse(d, hn::MaskFromVec(m.a)) && hn::AllFalse(d, hn::MaskFromVec(m.b))); }
TKF bool all(D4 m) noexcept { const DT d; return hn::AllTrue(d, hn::MaskFromVec(m.a)) && hn::AllTrue(d, hn::MaskFromVec(m.b)); }
TKF D4 swp(D4 x) noexcept { return {hn::Shuffle01(x.a), hn::Shuffle01(x.b)}; }
TKF D4 lolo(D4 x, D4 y) noexcept { return {x.a, y.a}; }
TKF D4 hihi(D4 x, D4 y) noexcept { return {x.b, y.b}; }
#define TK_FN(name, fn) TKF D4 name(D4 x) noexcept { const DT d; return {fn(d, x.a), fn(d, x.b)}; }
#endif
// Polynomials of our own: relative error 2e-9 (exp), 1e-8 (log), 3e-9 (atan). The solution moves by less than the Newton tolerance (null against a 1 ULP
// build: below -128 dB) and one iteration costs 20 % less than with hwy::Exp / Log.
#define C_(a) hn::Set(d, a)
template <class D, class V> static HWY_INLINE V expT(D d, V x) noexcept {
    const hn::Rebind<int64_t, D> di; const V n = hn::Round(hn::Mul(x, C_(1.4426950408889634074)));
    V r = hn::NegMulAdd(n, hn::Set(d, 6.93147180369123816490e-01), x); r = hn::NegMulAdd(n, hn::Set(d, 1.90821492927058770002e-10), r);
    const V r2 = hn::Mul(r, r), r4 = hn::Mul(r2, r2);
    const V p = hn::MulAdd(C_(0.0013933643522674873), r4, hn::MulAdd(hn::MulAdd(C_(0.008363175565469668), r, C_(0.04166646497612593)), r2, hn::MulAdd(C_(0.1666657700316027), r, C_(0.500000001346222))));
    const V e = hn::MulAdd(p, r2, r);
    const V s = hn::BitCast(d, hn::ShiftLeft<52>(hn::BitCast(di, hn::Add(n, C_(6755399441055744.0 + 1023.0)))));
    return hn::MulAdd(e, s, s);
}
template <class D, class V> static HWY_INLINE V logT(D d, V x) noexcept {
    const hn::Rebind<int64_t, D> di; const hn::Rebind<uint64_t, D> du;
    const auto ix = hn::BitCast(di, x), t = hn::Sub(ix, hn::Set(di, 0x3FE6A09E667F3BCDll));
    const auto eb = hn::And(t, hn::Set(di, (int64_t)0xFFF0000000000000ull)); const V m = hn::BitCast(d, hn::Sub(ix, eb));
    const auto eu = hn::ShiftRight<52>(hn::BitCast(du, hn::Add(t, hn::Set(di, 0x4000000000000000ll))));
    const V e = hn::Sub(hn::BitCast(d, hn::Or(eu, hn::Set(du, 0x4330000000000000ull))), C_(4503599627370496.0 + 1024.0));
    const V f = hn::Sub(m, C_(1.0)), s = hn::Div(f, hn::Add(m, C_(1.0))), z = hn::Mul(s, s), z2 = hn::Mul(z, z);
    const V R = hn::MulAdd(C_(0.2958099814096788), z2, hn::MulAdd(C_(0.39988749742238844), z, C_(0.6666668515246789)));
    const V l = hn::MulAdd(hn::Mul(s, z), R, hn::Add(s, s));
    return hn::MulAdd(e, C_(6.93147180369123816490e-01), hn::MulAdd(e, C_(1.90821492927058770002e-10), l));
}
template <class D, class V> static HWY_INLINE V atanT(D d, V x) noexcept {
    const V one = C_(1.0); const auto big = hn::Gt(x, C_(2.414213562373095)), mid = hn::AndNot(big, hn::Gt(x, C_(0.4142135623730951)));
    const V num = hn::IfThenElse(big, C_(-1.0), hn::IfThenElse(mid, hn::Sub(x, one), x)), den = hn::IfThenElse(big, x, hn::IfThenElse(mid, hn::Add(x, one), one));
    const V base = hn::Or(hn::IfThenElseZero(mid, C_(0.78539816339744830962)), hn::IfThenElseZero(big, C_(1.57079632679489661923)));
    const V t = hn::Div(num, den), z = hn::Mul(t, t), z2 = hn::Mul(z, z), z4 = hn::Mul(z2, z2);
    const V lo = hn::MulAdd(hn::MulAdd(C_(0.10746199593732682), z, C_(-0.14264223467299622)), z2, hn::MulAdd(C_(0.19999549816070158), z, C_(-0.3333333181230438))), hi = C_(-0.06459047116501103);
    return hn::Add(base, hn::MulAdd(hn::Mul(t, z), hn::MulAdd(hi, z4, lo), t));
}
#undef C_
TK_FN(vexp, expT) TK_FN(vlog, logT) TK_FN(vatanPos, atanT)
// softplus and its slope: l = ln(1 + e^a), sg = e^a / (1 + e^a)
TKF void vsoftplus(D4 a, D4& l, D4& sg) noexcept {
    const D4 one = set1(1.0), big = gt(a, set1(40.0));
    const D4 ea = vexp(vmax(vmin(a, set1(40.0)), set1(-700.0)));
    const D4 u = add(ea, one), iu = div(one, u);
    sg = mul(ea, iu);
    l = sel(fma(sub(ea, sub(u, one)), iu, vlog(u)), a, big);
}
TKF D4 vpow(D4 x, D4 y) noexcept { return vexp(mul(y, vlog(x))); }
static HWY_NOINLINE void lowScreen(const TubePair& K, const double* v, const double* p, const double* d, double* i, double* a, double* b) noexcept {   // rare: screen below 0.5 V
    for (int k = 0; k < 4; ++k) { const double sg = v[k] < 0.5 ? std::tanh(v[k] * 100.0) : 1.0, ds = v[k] < 0.5 ? 100.0 * (1.0 - sg * sg) : 0.0;
        i[k] = p[k] * sg + GMIN_DEV * v[k]; a[k] = d[k] * sg * K.imu[k] + p[k] * ds + GMIN_DEV; b[k] = d[k] * sg; }
}
// conduction part of the device law, all tubes of kind P (3 ports) or T (2 ports)
TKF void grid(TubePair& K, D4 vg, D4& i, D4& j) noexcept {
    const D4 g = set1(GMIN_DEV), a = mul(ld(K.cg), vg), onm = gt(a, set1(-14.0));
    i = mul(g, vg); j = g;
    if (any(onm)) {
        D4 l, sg; vsoftplus(a, l, sg); const D4 s_ = mul(l, ld(K.icg));
        const D4 ig = band(onm, mul(ld(K.gg), vpow(vmax(s_, set1(1e-30)), ld(K.xi))));
        i = add(i, ig); j = add(j, band(onm, mul(mul(ld(K.xi), div(ig, s_)), sg)));
    }
}
template <int NP> TKF void eval(TubePair& K, const D4* v, D4* i, D4 J[3][3]) noexcept {
    const D4 g = set1(GMIN_DEV), one = set1(1.0), tiny = set1(1e-30);
    if constexpr (NP == 3) {
        const D4 vp = v[0], v2_ = v[1], vg = v[2];
        D4 onp = band(gt(vp, zero()), gt(v2_, set1(1e-6)));
        const D4 q = div(vg, sel(one, v2_, onp));
        D4 l, sg; vsoftplus(mul(ld(K.kp), add(ld(K.imu), q)), l, sg);
        const D4 lk = mul(l, ld(K.ikp)), e1 = mul(v2_, lk);
        onp = band(onp, gt(e1, tiny));
        const D4 e1s = sel(one, e1, onp);
        const D4 u2 = fma(v2_, ld(K.imu), vg), ons = band(gt(v2_, zero()), gt(u2, tiny));
        const D4 u2s = sel(one, u2, ons);
        const D4 e = ld(K.ex), x = mul(band(vp, onp), ld(K.ikvb));
        const D4 base = band(onp, mul(vpow(e1s, e), ld(K.ikg1)));
        const D4 pu2 = band(ons, mul(vpow(u2s, e), ld(K.ikg2)));
        const D4 at = vatanPos(x), dat = mul(ld(K.ikvb), div(one, fma(x, x, one)));
        const D4 inv = div(e, mul(e1s, u2s));                                  // one division for ex/e1 and ex/u2
        const D4 dbase = mul(mul(base, at), mul(inv, u2s)), du2 = mul(pu2, mul(inv, e1s));
        i[0] = fma(base, at, mul(g, vp)); i[1] = fma(g, v2_, pu2);
        J[0][0] = fma(base, dat, g); J[0][1] = mul(dbase, fnma(q, sg, lk)); J[0][2] = mul(dbase, sg);
        J[1][1] = fma(du2, ld(K.imu), g); J[1][2] = du2;
        const D4 lows = lt(v2_, set1(0.5));
        if (any(band(lows, ons))) {
            alignas(32) double b_[6][4]; st(b_[0], v2_); st(b_[1], pu2); st(b_[2], du2);
            lowScreen(K, b_[0], b_[1], b_[2], b_[3], b_[4], b_[5]); i[1] = ld(b_[3]); J[1][1] = ld(b_[4]); J[1][2] = ld(b_[5]);
        }
        grid(K, vg, i[2], J[2][2]);
    } else {
        const D4 vp = v[0], vg = v[1]; D4 onp = gt(vp, zero());
        const D4 vp2 = mul(vp, vp), r2 = add(ld(K.kvb), vp2), sv = vsqrt(r2), isv = div(one, sv), q = mul(vg, isv);
        D4 l, sg; vsoftplus(mul(ld(K.kp), add(ld(K.imu), q)), l, sg);
        const D4 lk = mul(l, ld(K.ikp)), e1 = mul(vp, lk);
        onp = band(onp, gt(e1, tiny));
        const D4 e1s = sel(one, e1, onp), e = ld(K.ex);
        const D4 coef = band(onp, mul(vpow(e1s, e), ld(K.ikg1)));       // K.ikg1 = 2 / KG1
        const D4 dcoef = mul(coef, div(e, e1s));
        i[0] = fma(g, vp, coef);
        const D4 x = mul(vp, isv);
        J[0][0] = fma(dcoef, fnma(mul(mul(x, x), q), sg, lk), g); J[0][1] = mul(dcoef, mul(x, sg));
        grid(K, vg, i[1], J[1][1]);
    }
}
template <int NP> TKF void Kmul(TubePair& K, const D4* c, D4* y) noexcept {
    D4 sc[3]; for (int j = 0; j < NP; ++j) sc[j] = swp(c[j]);
    for (int i = 0; i < NP; ++i) { D4 a = mul(ld(K.Kd[i][0]), c[0]); a = fma(ld(K.Ko[i][0]), sc[0], a);
        for (int j = 1; j < NP; ++j) { a = fma(ld(K.Kd[i][j]), c[j], a); a = fma(ld(K.Ko[i][j]), sc[j], a); } y[i] = a; }
}
template <int NP, int NR> TKF void elim(D4 A[3][7]) noexcept {        // Gauss, right-hand sides in columns NP..NP+NR-1
    for (int k = 0; k < NP; ++k) {
        const D4 iv = div(set1(1.0), A[k][k]);
        for (int j = k + 1; j < NP + NR; ++j) A[k][j] = mul(A[k][j], iv);
        for (int i = k + 1; i < NP; ++i) for (int j = k + 1; j < NP + NR; ++j) A[i][j] = fnma(A[i][k], A[k][j], A[i][j]);
    }
    for (int k = NP - 2; k >= 0; --k) for (int l = k + 1; l < NP; ++l) for (int j = NP; j < NP + NR; ++j) A[k][j] = fnma(A[k][l], A[l][j], A[k][j]);
}
// (I + K J) dv = r for both channels: 2x2 blocks of NP x NP, both tubes eliminated at the same time
template <int NP> TKF void solve(TubePair& K, const D4 J[3][3], const D4* r, D4* dv) noexcept {
    const D4 one = set1(1.0);
    D4 A[3][7], sJ[3][3];
    for (int l = 0; l < NP; ++l) for (int j = l; j < NP; ++j) sJ[l][j] = swp(J[l][j]);
    for (int i = 0; i < NP; ++i) {
        for (int j = 0; j < NP; ++j) {
            D4 a = mul(ld(K.Kd[i][0]), J[0][j]), o = mul(ld(K.Ko[i][0]), sJ[0][j]);
            for (int l = 1; l <= j; ++l) { a = fma(ld(K.Kd[i][l]), J[l][j], a); o = fma(ld(K.Ko[i][l]), sJ[l][j], o); }
            A[i][j] = i == j ? add(a, one) : a; A[i][NP + j] = o;
        }
        A[i][2 * NP] = r[i];
    }
    elim<NP, NP + 1>(A);
    D4 B[3][7], sZ[3][3]; const D4 sw[3] = {swp(A[0][2 * NP]), swp(A[1][2 * NP]), NP == 3 ? swp(A[2][2 * NP]) : one};
    for (int i = 0; i < NP; ++i) for (int j = 0; j < NP; ++j) sZ[i][j] = swp(A[i][NP + j]);
    for (int i = 0; i < NP; ++i) {
        for (int j = 0; j < NP; ++j) { D4 a = i == j ? one : zero(); for (int l = 0; l < NP; ++l) a = fnma(A[i][NP + l], sZ[l][j], a); B[i][j] = a; }
        D4 a = A[i][2 * NP]; for (int l = 0; l < NP; ++l) a = fnma(A[i][NP + l], sw[l], a); B[i][NP] = a;
    }
    elim<NP, 1>(B);
    for (int i = 0; i < NP; ++i) dv[i] = B[i][NP];
}
// returns false: not converged (state of the history untouched) -> caller runs the scalar solver
template <int NP> TKF bool newton(TubePair& K, const D4* pin) noexcept {
    D4 v[3], i[3], J[3][3], y[3], r[3], dv[3];
    const D4 three = set1(3.0);
    for (int p = 0; p < NP; ++p) v[p] = fma(three, sub(ld(K.v0[p]), ld(K.v1[p])), ld(K.v2[p]));
    if (K.hot && K.hist >= 3) {                                  // the port sources of this sample are known: correct the extrapolation by the last slope, v += (I + K J)^-1 (pin - pin extrapolated)
        for (int a = 0; a < NP; ++a) for (int b = a; b < NP; ++b) J[a][b] = ld(K.Js[a][b]);
        for (int p = 0; p < NP; ++p) r[p] = sub(pin[p], fma(three, sub(ld(K.q0[p]), ld(K.q1[p])), ld(K.q2[p])));
        solve<NP>(K, J, r, dv); for (int p = 0; p < NP; ++p) v[p] = add(v[p], dv[p]);
    }
    for (int it = 1; it <= GMK_TK_MAXIT; ++it) {
        eval<NP>(K, v, i, J); Kmul<NP>(K, i, y);
        for (int p = 0; p < NP; ++p) r[p] = sub(sub(pin[p], v[p]), y[p]);
        solve<NP>(K, J, r, dv);
        D4 e = mul(mul(dv[0], dv[0]), ld(K.w[0])); for (int p = 1; p < NP; ++p) e = vmax(e, mul(mul(dv[p], dv[p]), ld(K.w[p])));
        if (all(lt(e, set1(GMK_TK_TOL)))) {                                                         // error left ~ curvature * dv^2: take the currents of the tangent at v + dv (KCL exact)
            i[0] = fma(J[0][0], dv[0], i[0]); for (int j = 1; j < NP; ++j) i[0] = fma(J[0][j], dv[j], i[0]);
            if (NP == 3) { i[1] = fma(J[1][1], dv[1], fma(J[1][2], dv[2], i[1])); i[2] = fma(J[2][2], dv[2], i[2]); } else i[1] = fma(J[1][1], dv[1], i[1]);
            K.iters += it; if (it > K.maxit) K.maxit = it; K.hot = it > 1 ? 32 : K.hot - (K.hot > 0); if (K.hist < 3) ++K.hist;
            for (int a = 0; a < NP; ++a) for (int b = a; b < NP; ++b) st(K.Js[a][b], J[a][b]);
            for (int p = 0; p < NP; ++p) { st(K.q2[p], ld(K.q1[p])); st(K.q1[p], ld(K.q0[p])); st(K.q0[p], pin[p]); }
            for (int p = 0; p < NP; ++p) {
                st(K.v2[p], ld(K.v1[p])); st(K.v1[p], ld(K.v0[p])); st(K.v0[p], add(v[p], dv[p])); st(K.cur[p], i[p]);
            }
            return true;
        }
        for (int p = 0; p < NP; ++p) {
            D4 n = add(v[p], dv[p]);
            if (p < NP - 1) n = sel(n, mul(set1(0.1), v[p]), band(gt(v[p], set1(1e-9)), le(n, zero())));
            v[p] = n;
        }
    }
    ++K.fb; K.iters += GMK_TK_MAXIT; return false;
}
template <int NP> TKF void ports(TubePair& K, const double* sL, const double* sR, double uL, double uR, D4* pin) noexcept {
    const int n = K.ns; const double* c = K.Pc + n * 8; constexpr bool two = NP == 3;
    D4 bl = set1(uL), br = set1(uR), aL = fma(ld(c), bl, ld(c + 8)), aR = fma(ld(c), br, ld(c + 8)), cL = aL, cR = aR;
    if (two) { cL = fma(ld(c + 4), bl, ld(c + 12)); cR = fma(ld(c + 4), br, ld(c + 12)); }
    c = K.Pc;
    for (int j = 0; j < n; ++j, c += 8) { bl = set1(sL[j]); br = set1(sR[j]); aL = fma(ld(c), bl, aL); aR = fma(ld(c), br, aR); if (two) { cL = fma(ld(c + 4), bl, cL); cR = fma(ld(c + 4), br, cR); } }
    pin[0] = lolo(aL, aR); pin[1] = hihi(aL, aR); if (two) pin[2] = lolo(cL, cR);
}
// s' and y of one channel; cu = currents of that channel in row order. Returns false when a value is out of the state guard (NaN included)
template <int NP, int RV> TKF bool state(TubePair& K, const double* s, const double* cu, double u, double* s2, double& y) noexcept {
    constexpr int R = 4 * RV; const double* c = K.Sc; const int n = K.ns; D4 a[RV];
    { const D4 b = set1(s[0]); for (int r = 0; r < RV; ++r) a[r] = mul(ld(c + 4 * r), b); c += R; }
    for (int j = 1; j < n; ++j, c += R) { const D4 b = set1(s[j]); for (int r = 0; r < RV; ++r) a[r] = fma(ld(c + 4 * r), b, a[r]); }
    for (int q = 0; q < 2 * NP; ++q, c += R) { const D4 b = set1(cu[q]); for (int r = 0; r < RV; ++r) a[r] = fma(ld(c + 4 * r), b, a[r]); }
    const D4 b = set1(u); alignas(32) double t[R]; bool ok = true;
    const D4 lim = set1(1e7);
    for (int r = 0; r < RV; ++r) { a[r] = add(fma(ld(c + 4 * r), b, a[r]), ld(c + R + 4 * r)); ok &= all(lt(vabs(a[r]), lim)); st(t + 4 * r, a[r]); }
    y = t[n]; std::memcpy(s2, t, sizeof(double) * size_t(n));       // y sits right after the last state
    return ok && std::fabs(y) < 1e6;
}
template <int NP, int RV> static HWY_NOINLINE bool stepN(TubePair& K, TubeIO& x) noexcept {
    D4 pin[3]; ports<NP>(K, x.sL, x.sR, x.uL, x.uR, pin);
    if (!newton<NP>(K, pin)) return false;
    alignas(32) double c_[2][8]; const D4 i0 = ld(K.cur[0]), i1 = ld(K.cur[1]);
    st(c_[0], lolo(i0, i1)); st(c_[1], hihi(i0, i1));
    if (NP == 3) for (int k = 0; k < 2; ++k) { c_[0][4 + k] = K.cur[2][k]; c_[1][4 + k] = K.cur[2][2 + k]; }
    x.okL = state<NP, RV>(K, x.sL, c_[0], x.uL, x.s2L, x.yL); x.okR = state<NP, RV>(K, x.sR, c_[1], x.uR, x.s2R, x.yR);
    return true;
}
inline bool tubeStepT(TubePair& K, TubeIO& x) noexcept {                          // false: not converged, nothing written
    switch (K.np * 8 + K.rv) {
        case 25: return stepN<3, 1>(K, x); case 26: return stepN<3, 2>(K, x); case 27: return stepN<3, 3>(K, x); case 28: return stepN<3, 4>(K, x);
        case 17: return stepN<2, 1>(K, x); case 18: return stepN<2, 2>(K, x); case 19: return stepN<2, 3>(K, x); case 20: return stepN<2, 4>(K, x);
        default: return false;
    }
}
#undef TKF
#undef TK_FN
#undef TK1
#undef TK_BI
#undef TK_CMP
}} // namespace gmkdk::HWY_NAMESPACE
HWY_AFTER_NAMESPACE();
#else // GMK_TK_PASS
