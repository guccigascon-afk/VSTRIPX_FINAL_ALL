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
// gmk_dk_runtime.h — Gear Mod Kit 0.16.31 nodal DK runtime (C++17, header only, Pro Audio RT-safe).
// Same equations as kit/tools/dk.py: descriptor MNA  G x + U Q x' + Ni i(Nv x) = bu u + bdc,
// trapezoidal companion per reactive element (K = 2 fs), Newton on the device ports with SPICE pnjlim.
// Data (matrices, devices, pots) come from `gmk.py dk emit`; never edit numbers by hand.
// Real-time guarantees:
//   - prepare() allocates all buffers, detects CPU AVX2/FMA once, solves DC, and precomputes SMW pot anchors.
//   - resetStatesToDC() / resetToDC(), process() / processSample(), and SMW setPots() perform ZERO heap allocations
//     and ZERO full M x M LU / dc() solves on the audio thread.
//   - Call recomputeDC() off-thread if a DC-bias pot changed and you want a new DC operating point.
#ifndef GMK_DK_RUNTIME_H
#define GMK_DK_RUNTIME_H

#ifndef GMK_DK_FASTPATH
#define GMK_DK_FASTPATH 0
#endif
#ifndef GMK_DK_NEWTON_TOL
#define GMK_DK_NEWTON_TOL 1e-10
#endif
// 0.16.15: a Newton step whose estimated remaining error (volts, on the device ports) is below this value is the last one; the device
// currents then come from that same step (cur + J dv), so KCL stays exact and no extra device evaluation is needed. 0 = old behaviour.
#ifndef GMK_DK_STEP_TOL
#define GMK_DK_STEP_TOL 1e-7
#endif
#ifndef GMK_DEV_MASK
#define GMK_DEV_MASK 0x1FFFu
#endif
#ifndef GMK_DK_PORT_BLOCKS
#define GMK_DK_PORT_BLOCKS 1
#endif
#if GMK_DK_PORT_BLOCKS && !defined(GMK_DK_NV_ONLY)
#define GMK_PORT_BLOCKS_ON 1
#else
#define GMK_PORT_BLOCKS_ON 0
#endif
#ifndef GMK_DK_ENABLE_GAIN_AT
#define GMK_DK_ENABLE_GAIN_AT 0
#endif

// All system and SIMD headers MUST stay strictly outside namespace gmkdk.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>
#if defined(_WIN32)
#include <direct.h>
#include <process.h>
#else
#include <sys/stat.h>
#include <unistd.h>
#endif

#if defined(_MSC_VER) && (defined(_M_X64) || defined(_M_AMD64))
#include <intrin.h>
#include <immintrin.h>
#define GMK_X64_AVX2 1
#if defined(__clang__)                                                  // clang on Windows also defines _MSC_VER but needs the target attribute (0.16.18)
#define GMK_AVX2_FN __attribute__((target("avx2,fma")))
#define GMK_XSAVE_FN __attribute__((target("xsave")))
#else
#define GMK_AVX2_FN
#define GMK_XSAVE_FN
#endif
#elif (defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__)
#include <immintrin.h>
#define GMK_X64_AVX2 1
#define GMK_AVX2_FN __attribute__((target("avx2,fma")))
#elif defined(__aarch64__) || defined(_M_ARM64)
#include <arm_neon.h>
#define GMK_ARM64_NEON 1
#endif
#if defined(_MSC_VER) && !defined(__clang__)
#define GMK_NOINLINE __declspec(noinline)
#elif defined(__GNUC__) || defined(__clang__)
#define GMK_NOINLINE __attribute__((noinline))
#else
#define GMK_NOINLINE
#endif

namespace gmkdk {

struct Trip { int r, c; double v; };
struct Pot { int a, b; double tot; int hi; int group; };            // R = tot*x (hi=0) or tot*(1-x) (hi=1), min 1 mOhm
struct Dev {
    int kind;      // 0 diode, 1 BJT, 2 core, 3 JFET, 4 Triode, 5 Op-amp stage 1, 10 Op-amp stage 2, 6 Opto, 7 VCA, 8 OTA, 9 Pentode, 11 MOSFET, 12 Chan core
    int k;         // first port index
    double p[20];  // diode: IS N RS | BJT: 17 params, then VBBE NBBE IBBE (base-emitter breakdown, VBBE 0 = none) | core: LS LM L0 | Chan core: BS BR HC AREA LPATH LGAP TURNS KMIN LM, then its memory, p[9..16]: L0 I0 x_turn h_turn x h B dir | JFET: VTO BETA LAMBDA IS N RD RS | MOSFET: KP VTO LAMBDA IS_BD N_BD | Triode: MU EX KG1 KP KVB ISG NG GG XI CG | Pentode: MU EX KG1 KG2 KP KVB ISG NG GG XI CG | Opto: IS_LED N_LED R_LED I_REF R_DARK R_ON GAMMA TAU_A TAU_R R_MIN U_CELL TAU_A2 TAU_R2 W2 U_CELL2 | Opamp stage 1: A0 VSL VMID VHALF | stage 2: VMID VHALF
    std::vector<int> wpos; std::vector<double> wratio;              // core: winding currents -> DC magnetising current
    double c[13] = {};                                              // derived per-device constants (BJT: 1/(N*VT) x4, 1/BF, 1/BR, 1/VAF, 1/VAR, 1/IKF, 1/IKR, 1/(NBBE*VT), vbe where the breakdown starts, its pnjlim vcrit), filled in Model::prepare; not emitted
};
// Optional low-rank port table (gmk dk emit --table, tablegen.py): one entry per solve rate. The nv port equations are solved once at prepare() on a
// k-axis grid of the port deviation from the DC point (axes = the k directions the circuit output is most sensitive to); per sample the table is read
// with 4-point cubic interpolation. p0,i0: DC point (nv) | B: axes -> ports (nv*k) | W: ports -> axes (k*nv) | G: small-signal port gain (nv*nv)
// | R: residual current directions (nv*r) | RT: their projection (r*nv) | lo,hi: axis range (k).
struct TableBasis {
    double fs; int N, k, r;
    std::vector<double> p0, i0, B, W, G, R, RT, lo, hi;
};
struct Config {
    const char* name; int M, ns, nv;
    std::vector<Trip> G0, U, Q, Nv, Ni;
    std::vector<Trip> bu, bdc, d;                                   // c = 0
    std::vector<Dev> dev; std::vector<Pot> pots; int npotgroups;
    std::vector<double> pot0;                                       // pot group positions of this config (`--set`), 0..1
    std::vector<Config> stages = {};                                // optional partitioned sub-stages (empty = monolithic)
    double dcOutSubtract = 0.0;                                     // optional DC offset removed at stage output
    double gshift = 0.0;                                            // S across every junction already inside G0, taken out of the device currents (dk.py GSHIFT); 0 = none
    std::vector<TableBasis> tables = {};                            // optional, see TableBasis; empty = Newton
    bool hasEc = false;                                             // optional external control port (stereo-link sidechain)
    std::vector<Trip> bEc = {};                                     // M x 1 RHS vector (c = 0) scaled by Model::ecVal
};

constexpr double VT = 1.38064852e-23 / 1.6021766208e-19 * 300.15;
constexpr double GMIN_DEV = 1e-12;
#ifndef GMK_DK_FAST_THETA
#define GMK_DK_FAST_THETA 0.35
#endif
constexpr double kActiveTheta = GMK_DK_FAST_THETA;                  // 0.35 * Vt (~9 mV) fast-path / active-set threshold

// sinh(a) - a and cosh(a) - 1 by Taylor series for |a| < 1 (error < 5e-19): no libm call and no cancellation in the saturable-core current
inline void sinhCoshM1(double a, double& shm, double& chm) noexcept {
    const double a2 = a * a;
    shm = a * a2 * (1.0 / 6 + a2 * (1.0 / 120 + a2 * (1.0 / 5040 + a2 * (1.0 / 362880 + a2 * (1.0 / 39916800 + a2 * (1.0 / 6227020800.0 + a2 * (1.0 / 1307674368000.0 + a2 * (1.0 / 355687428096000.0 + a2 * (1.0 / 121645100408832000.0)))))))));
    chm = a2 * (0.5 + a2 * (1.0 / 24 + a2 * (1.0 / 720 + a2 * (1.0 / 40320 + a2 * (1.0 / 3628800 + a2 * (1.0 / 479001600 + a2 * (1.0 / 87178291200.0 + a2 * (1.0 / 20922789888000.0 + a2 * (1.0 / 6402373705728000.0))))))))); 
}
// Header-only double-precision minimax math (rel/abs error < 1e-12; define GMK_DK_LIBM_REF to compare against libm).
#ifdef GMK_DK_LIBM_REF
inline double fastExp(double x) noexcept { return std::exp(x); }
inline double fastLog(double x) noexcept { return std::log(x); }
inline double fastTanh(double x) noexcept { return std::tanh(x); }
#else
inline double fastExp(double x) noexcept {
    if (!(x >= -708.0)) return (x < -708.0) ? 0.0 : x;
    if (x > 709.78271289338397) return std::numeric_limits<double>::infinity();
    constexpr double kInvLn2 = 1.44269504088896340736;
    constexpr double kLn2Hi  = 6.93147180369123816490e-01;
    constexpr double kLn2Lo  = 1.90821492927058770002e-10;
    constexpr double kShift  = 6755399441055744.0; // 1.5 * 2^52
    const double t  = x * kInvLn2 + kShift;
    const double kd = t - kShift;
    uint64_t ti;
    std::memcpy(&ti, &t, sizeof(ti));
    double r = x - kd * kLn2Hi;
    r -= kd * kLn2Lo;
    const double r2  = r * r;
    const double r4  = r2 * r2;
    const double r8  = r4 * r4;
    const double p01 = 1.0 + r;
    const double p23 = 5.00000000000001887e-01 + 1.66666666666666796e-01 * r;
    const double p45 = 4.16666666664880989e-02 + 8.33333333331960115e-03 * r;
    const double p67 = 1.38888889523147751e-03 + 1.98412698900471131e-04 * r;
    const double p89 = 2.48014854823284939e-05 + 2.75572409185789696e-06 * r;
    const double pAB = 2.76326396390410286e-07 + 2.51100376059637769e-08 * r;
    const double p03 = p01 + p23 * r2;
    const double p47 = p45 + p67 * r2;
    const double p8B = p89 + pAB * r2;
    const double p   = (p03 + p47 * r4) + p8B * r8;
    const int64_t k = static_cast<int64_t>(ti - 0x4338000000000000ULL);
    if (k > 1023) {
        const uint64_t b1 = static_cast<uint64_t>(1023 + 1023) << 52;
        const uint64_t b2 = static_cast<uint64_t>((k - 1023) + 1023) << 52;
        double s1, s2;
        std::memcpy(&s1, &b1, sizeof(s1));
        std::memcpy(&s2, &b2, sizeof(s2));
        return (p * s2) * s1;
    }
    const uint64_t bits = (ti + 1023ULL) << 52;
    double scale;
    std::memcpy(&scale, &bits, sizeof(scale));
    return p * scale;
}
inline double fastLog(double x) noexcept {
    if (!(x > 0.0)) return (x == 0.0) ? -std::numeric_limits<double>::infinity() : std::numeric_limits<double>::quiet_NaN();
    if (x == std::numeric_limits<double>::infinity()) return x;
    int64_t eadj = 0;
    if (x < 2.2250738585072014e-308) { x *= 4503599627370496.0; eadj = -52; }
    int64_t ix;
    std::memcpy(&ix, &x, sizeof(ix));
    const int64_t t = ix - 0x3FE6A09E667F3BCDLL;
    const int64_t eb = t & static_cast<int64_t>(0xFFF0000000000000ULL);
    const int64_t mb = ix - eb;
    double m;
    std::memcpy(&m, &mb, sizeof(m));
    const double e = static_cast<double>((eb >> 52) + eadj);
    const double s = (m - 1.0) / (m + 1.0);
    const double z = s * s;
    const double poly = ((((((2.0 / 15.0) * z + (2.0 / 13.0)) * z + (2.0 / 11.0)) * z
        + (2.0 / 9.0)) * z + (2.0 / 7.0)) * z + (2.0 / 5.0)) * z + (2.0 / 3.0);
    const double l = (2.0 * s) + (s * z) * poly;
    return l + e * 6.93147180369123816490e-01 + e * 1.90821492927058770002e-10;
}
inline double fastTanh(double x) noexcept {
    const double ax = std::fabs(x);
    if (!(ax < 19.0)) return (x >= 19.0) ? 1.0 : ((x <= -19.0) ? -1.0 : x);
    if (ax < 0.4) {
        const double z = x * x;
        // Degree-7 odd minimax polynomial in x^2 on [0, 0.4] (max rel error ~2.2e-13).
        const double p = (((((-1.72550251475548050e-03 * z + 3.84156986350153457e-03) * z
            - 8.92412375916298850e-03) * z + 2.18763330326579436e-02) * z
            - 5.39686342559174415e-02) * z + 1.33333342954016498e-01) * z
            - 3.33333333414137567e-01;
        return x + x * z * p;
    }
    const double e = fastExp(-2.0 * ax);
    const double t = (1.0 - e) / (1.0 + e);
    return std::copysign(t, x);
}
#endif

// Chan core (kind 12). Major loop of Chan et al., IEEE Trans. CAD 10(4), 1991: B = BS x / (|x| + a) + mu0 H, x = H -+ HC, a = HC (BS / BR - 1). Minor loops are this kit's own rule, not the
// paper's: x = H - h, and after a turn h goes from its value there to +-HC as 1 / (1 + KMIN |m - m_turn|)^2 (m = x / (|x| + a)). Only the last turn is remembered.
// Winding: B = lam / (TURNS AREA), i = (H LPATH + B LGAP / mu0) / TURNS. The Model's linear LM stays in the matrices, so the device current is i(L0 + v) - I0 - v / LM.
// chanAt() changes nothing (Newton calls it as often as it likes); chanCommit() moves the memory, once per accepted sample.
constexpr double MU0 = 1.2566370614359172953850573533118e-6;
constexpr int kChanMem = 9, kChanMemN = 8;                          // first number of the memory in Dev::p, and how many
struct ChanPoint { double i, g, x, h, B, xt, ht, dir; };            // current, di/dlam, field less offset, offset, flux density; the turn this point's branch starts from
inline void chanDerive(Dev& d) noexcept {
    const double* p = d.p;
    d.c[0] = p[2] * (p[0] / p[1] - 1.0); d.c[1] = 1.0 / (p[6] * p[3]); d.c[2] = p[4] / p[6]; d.c[3] = p[5] / (MU0 * p[6]);
}
inline double chanAnhyst(double B, double bs, double a) noexcept {  // x of BS x / (|x| + a) + mu0 x = B, without cancellation
    const double b = std::fabs(B), q = bs + MU0 * a - b, r = std::sqrt(q * q + 4.0 * MU0 * a * b);
    return std::copysign(q >= 0.0 ? 2.0 * a * b / (q + r) : (r - q) / (2.0 * MU0), B);
}
inline ChanPoint chanAt(const Dev& d, double lam) noexcept {
    const double* p = d.p; const double bs = p[0], hc = p[2], k = p[7], a = d.c[0], B = lam * d.c[1];
    ChanPoint o{0, 0, 0, 0, B, p[11], p[12], B >= p[15] ? 1.0 : -1.0};
    if (!(std::fabs(B) < 1e60)) { o.g = d.c[1] * (d.c[2] / MU0 + d.c[3]); o.i = o.g * lam; return o; }       // a wild Newton point: air. NaN stays NaN, the solver refuses it
    if (p[16] != 0.0 && (B == p[15] || o.dir == p[16])) o.dir = p[16]; else if (p[16] != 0.0) { o.xt = p[13]; o.ht = p[14]; }
    const double mt = o.xt / (std::fabs(o.xt) + a), span = o.dir * hc - o.ht;
    double lo = chanAnhyst(B - MU0 * hc, bs, a), hi = chanAnhyst(B + MU0 * hc, bs, a), x = std::max(lo, std::min(hi, chanAnhyst(B - MU0 * p[14], bs, a))), dm = 0.0, dh = 0.0;
    const double pad = 1e-12 * (std::fabs(lo) + std::fabs(hi) + a); lo -= pad; hi += pad;
    auto at = [&](double x_) noexcept {                             // h and the two slopes at x_, -> B(x_) - B
        const double r = 1.0 / (std::fabs(x_) + a), m = x_ * r, same = x_ * o.xt; dm = a * r * r;
        const double u = o.dir * (same >= 0.0 ? a * (x_ - o.xt) * r / (std::fabs(o.xt) + a) : m - mt), t = 1.0 / (1.0 + k * std::max(u, 0.0)), f = t * t;
        o.h = o.dir * hc - span * f; dh = 2.0 * k * f * t * span * o.dir * dm;
        return bs * m + MU0 * (x_ + o.h) - B;
    };
    for (int it = 0; it < 40; ++it) {
        const double e = at(x); (e < 0.0 ? lo : hi) = x;
        double xn = x - e / (bs * dm + MU0 * (1.0 + dh)); const double tol = 1e-9 * (std::fabs(x) + 1e-9 * a);
        if (std::fabs(xn - x) <= tol) { x = xn; break; }            // quadratic: this step leaves about its square. Before the bracket test: a converged point is on the edge of the bracket
        x = xn > lo && xn < hi ? xn : 0.5 * (lo + hi);
    }
    at(x); o.x = x;
    const double H = x + o.h, dHdB = (1.0 + dh) / (bs * dm + MU0 * (1.0 + dh));
    o.i = d.c[2] * H + d.c[3] * B; o.g = d.c[1] * (d.c[2] * dHdB + d.c[3]); return o;
}
inline void chanCommit(Dev& d, double lam) noexcept {
    double* p = d.p; const ChanPoint o = chanAt(d, lam);
    if (!(std::fabs(o.B) < 1e60) || !(std::fabs(o.x / (std::fabs(o.x) + d.c[0]) - p[13] / (std::fabs(p[13]) + d.c[0])) > 1e-12)) return;     // less than rounding: not a turn
    p[11] = o.xt; p[12] = o.ht; p[13] = o.x; p[14] = o.h; p[15] = o.B; p[16] = o.dir;
}
inline void chanBias(Dev& d, double idc) noexcept {                 // memory at the operating point: magnetised once, from nothing, by idc. Off the audio thread
    double* p = d.p; std::fill(p + kChanMem, p + kChanMem + kChanMemN, 0.0);
    if (idc == 0.0 || !std::isfinite(idc) || !std::isfinite(d.c[1]) || d.c[1] == 0.0 || !std::isfinite(d.c[2]) || !(d.c[2] > 0.0)) return;
    const double s = idc < 0.0 ? -1.0 : 1.0; double lo = 0.0, hi = std::fabs(idc) / d.c[2], B = 0.0;
    for (int n = 0; n < 200; ++n) {
        const double x = 0.5 * (lo + hi), m = x / (x + d.c[0]), t = 1.0 + p[7] * m, H = x + p[2] * (1.0 - 1.0 / (t * t)); B = p[0] * m + MU0 * H;
        (d.c[2] * H + d.c[3] * B < std::fabs(idc) ? lo : hi) = x;
    }
    p[9] = s * B / d.c[1]; chanCommit(d, p[9]); p[10] = chanAt(d, p[9]).i;
}

inline double pnjlim(double vnew, double vold, double vt, double vcrit) noexcept {
    if (vnew > vcrit && std::fabs(vnew - vold) > 2 * vt) {
        if (vold > 0) { double arg = 1 + (vnew - vold) / vt; return arg > 0 ? vold + vt * fastLog(arg) : vcrit; }
        return std::min(vcrit, vt * fastLog(vnew / vt));
    }
    return vnew;
}
// 0.16.23: exact IEEE-754 reverse-bias cutoff: exp(-45) = 2.86e-20 < 0.0003 * ULP(1.0), bit-identical in (e - 1) and g + IS*e/vt.
inline double expCutoff(double x) noexcept {
    if (!(x > -45.0)) return (x <= -45.0) ? 0.0 : x;
    return fastExp(x < 200.0 ? x : 200.0);
}
// Grid current of a triode/pentode card with GG XI CG: Ig = GG (ln(1+exp(CG Vgk))/CG)^XI, dig = dIg/dVgk
inline void gridCurrent(double vgk, double gg, double xi, double cg, double& ig, double& dig) noexcept {
    ig = 0.0; dig = 0.0;
    if (!(cg > 0.0) || !std::isfinite(cg) || !std::isfinite(vgk)) return;
    const double a = cg * vgk;
    if (a > -14.0) {                                          // below: < 1 pA, skip log1p/pow
        double s_ = vgk, sg = 1.0;
        if (a <= 40.0) { const double ea = fastExp(a); s_ = std::log1p(ea) / cg; sg = ea / (1.0 + ea); }
        if (s_ > 0.0 && std::isfinite(s_)) { ig = gg * std::pow(s_, xi); dig = xi * ig / s_ * sg; }
    }
}
// Newton step limit of such a grid: up to +1 V per iteration into conduction, 5 V out of it
inline bool gridStepLimit(double& vn, double vo) noexcept {
    if (vn > 0.0 && vn - vo > 1.0) { vn = vo + 1.0; return true; }
    if (vo > 0.0 && vo - vn > 5.0) { vn = vo - 5.0; return true; }
    return false;
}

// dot product with 4 partial sums (vectorises without -ffast-math)
inline double dot(const double* a, const double* b, int n) noexcept {
    double s0 = 0, s1 = 0, s2 = 0, s3 = 0; int i = 0;
    for (; i + 4 <= n; i += 4) { s0 += a[i] * b[i]; s1 += a[i + 1] * b[i + 1]; s2 += a[i + 2] * b[i + 2]; s3 += a[i + 3] * b[i + 3]; }
    for (; i < n; ++i) s0 += a[i] * b[i];
    return (s0 + s1) + (s2 + s3);
}

// Called strictly off-thread inside prepare() — never lazy-static on the audio thread.
#ifndef GMK_XSAVE_FN
#define GMK_XSAVE_FN
#endif
GMK_XSAVE_FN inline bool detectAvx2Fma() noexcept {
#ifdef GMK_X64_AVX2
#if defined(_MSC_VER)
    int r[4]; __cpuid(r, 0); if (r[0] < 7) return false;
    __cpuid(r, 1);
    const bool osx = (r[2] & (1 << 27)) != 0, avx = (r[2] & (1 << 28)) != 0, fma = (r[2] & (1 << 12)) != 0;
    if (!(osx && avx && fma)) return false;
    if ((_xgetbv(0) & 6) != 6) return false;
    __cpuidex(r, 7, 0); return (r[1] & (1 << 5)) != 0;
#else
    __builtin_cpu_init();
    return __builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma");
#endif
#else
    return false;
#endif
}

#ifdef GMK_X64_AVX2
GMK_AVX2_FN inline void gemvAvx2(const double* A, int rows, int cols, const double* x, double* y) noexcept {
    const int c8 = cols & ~7, c4 = cols & ~3;
    int i = 0;
    for (; i + 4 <= rows; i += 4) {
        const double* a0 = A + (size_t)i * cols; const double* a1 = a0 + cols; const double* a2 = a1 + cols; const double* a3 = a2 + cols;
        __m256d s00 = _mm256_setzero_pd(), s01 = s00, s10 = s00, s11 = s00, s20 = s00, s21 = s00, s30 = s00, s31 = s00;
        int j = 0;
        for (; j < c8; j += 8) {
            const __m256d xa = _mm256_loadu_pd(x + j), xb = _mm256_loadu_pd(x + j + 4);
            s00 = _mm256_fmadd_pd(_mm256_loadu_pd(a0 + j), xa, s00); s01 = _mm256_fmadd_pd(_mm256_loadu_pd(a0 + j + 4), xb, s01);
            s10 = _mm256_fmadd_pd(_mm256_loadu_pd(a1 + j), xa, s10); s11 = _mm256_fmadd_pd(_mm256_loadu_pd(a1 + j + 4), xb, s11);
            s20 = _mm256_fmadd_pd(_mm256_loadu_pd(a2 + j), xa, s20); s21 = _mm256_fmadd_pd(_mm256_loadu_pd(a2 + j + 4), xb, s21);
            s30 = _mm256_fmadd_pd(_mm256_loadu_pd(a3 + j), xa, s30); s31 = _mm256_fmadd_pd(_mm256_loadu_pd(a3 + j + 4), xb, s31);
        }
        if (j < c4) {
            const __m256d xa = _mm256_loadu_pd(x + j);
            s00 = _mm256_fmadd_pd(_mm256_loadu_pd(a0 + j), xa, s00); s10 = _mm256_fmadd_pd(_mm256_loadu_pd(a1 + j), xa, s10);
            s20 = _mm256_fmadd_pd(_mm256_loadu_pd(a2 + j), xa, s20); s30 = _mm256_fmadd_pd(_mm256_loadu_pd(a3 + j), xa, s30);
            j += 4;
        }
        const __m256d r0 = _mm256_add_pd(s00, s01), r1 = _mm256_add_pd(s10, s11), r2 = _mm256_add_pd(s20, s21), r3 = _mm256_add_pd(s30, s31);
        const __m256d h01 = _mm256_hadd_pd(r0, r1), h23 = _mm256_hadd_pd(r2, r3);
        const __m256d lo = _mm256_permute2f128_pd(h01, h23, 0x20), hi = _mm256_permute2f128_pd(h01, h23, 0x31);
        const __m256d t = _mm256_add_pd(lo, hi);
        double tt[4]; _mm256_storeu_pd(tt, t);
        for (; j < cols; ++j) { const double xj = x[j]; tt[0] += a0[j] * xj; tt[1] += a1[j] * xj; tt[2] += a2[j] * xj; tt[3] += a3[j] * xj; }
        y[i] = tt[0]; y[i + 1] = tt[1]; y[i + 2] = tt[2]; y[i + 3] = tt[3];
    }
    for (; i < rows; ++i) {
        const double* a = A + (size_t)i * cols; __m256d s = _mm256_setzero_pd(); int j = 0;
        for (; j < c4; j += 4) s = _mm256_fmadd_pd(_mm256_loadu_pd(a + j), _mm256_loadu_pd(x + j), s);
        double t[4]; _mm256_storeu_pd(t, s); double acc = (t[0] + t[1]) + (t[2] + t[3]);
        for (; j < cols; ++j) acc += a[j] * x[j];
        y[i] = acc;
    }
}
#endif

#if defined(GMK_X64_AVX2) && !defined(GMK_KMT_OFF)
#define GMK_KMT_AVX2 1
#ifdef GMK_DK_LIBM_REF
GMK_AVX2_FN inline __m256d fastExpCutoff4Avx2(__m256d x) noexcept {
    alignas(32) double v[4];
    _mm256_store_pd(v, x);
    for (int i = 0; i < 4; ++i) v[i] = expCutoff(v[i]);
    return _mm256_load_pd(v);
}
#else
GMK_AVX2_FN inline __m256d fastExpCutoff4Avx2(__m256d x) noexcept {
    const __m256d lo = _mm256_set1_pd(-45.0);
    const __m256d hi = _mm256_set1_pd(200.0);
    const __m256d onMask = _mm256_cmp_pd(x, lo, _CMP_GT_OQ);
    const __m256d nanMask = _mm256_cmp_pd(x, x, _CMP_UNORD_Q);
    const __m256d xc = _mm256_max_pd(lo, _mm256_min_pd(hi, x));
    const __m256d log2e = _mm256_set1_pd(1.44269504088896340736);
    const __m256d shift = _mm256_set1_pd(6755399441055744.0);
    const __m256d t = _mm256_fmadd_pd(xc, log2e, shift);
    const __m256d kd = _mm256_sub_pd(t, shift);
    __m256d r = _mm256_fnmadd_pd(kd, _mm256_set1_pd(6.93147180369123816490e-01), xc);
    r = _mm256_fnmadd_pd(kd, _mm256_set1_pd(1.90821492927058770002e-10), r);
    const __m256d r2 = _mm256_mul_pd(r, r);
    const __m256d r4 = _mm256_mul_pd(r2, r2);
    const __m256d r8 = _mm256_mul_pd(r4, r4);
    const __m256d p01 = _mm256_add_pd(_mm256_set1_pd(1.0), r);
    const __m256d p23 = _mm256_fmadd_pd(_mm256_set1_pd(1.66666666666666796e-01), r, _mm256_set1_pd(5.00000000000001887e-01));
    const __m256d p45 = _mm256_fmadd_pd(_mm256_set1_pd(8.33333333331960115e-03), r, _mm256_set1_pd(4.16666666664880989e-02));
    const __m256d p67 = _mm256_fmadd_pd(_mm256_set1_pd(1.98412698900471131e-04), r, _mm256_set1_pd(1.38888889523147751e-03));
    const __m256d p89 = _mm256_fmadd_pd(_mm256_set1_pd(2.75572409185789696e-06), r, _mm256_set1_pd(2.48014854823284939e-05));
    const __m256d pAB = _mm256_fmadd_pd(_mm256_set1_pd(2.51100376059637769e-08), r, _mm256_set1_pd(2.76326396390410286e-07));
    const __m256d p03 = _mm256_fmadd_pd(p23, r2, p01);
    const __m256d p47 = _mm256_fmadd_pd(p67, r2, p45);
    const __m256d p8B = _mm256_fmadd_pd(pAB, r2, p89);
    const __m256d p   = _mm256_fmadd_pd(p8B, r8, _mm256_fmadd_pd(p47, r4, p03));
    const __m256i ti  = _mm256_castpd_si256(t);
    const __m256i ke  = _mm256_add_epi64(ti, _mm256_set1_epi64x(1023));
    const __m256d scale = _mm256_castsi256_pd(_mm256_slli_epi64(ke, 52));
    const __m256d res = _mm256_and_pd(onMask, _mm256_mul_pd(p, scale));
    return _mm256_blendv_pd(res, x, nanMask);
}
#endif
GMK_AVX2_FN inline void evalExpBatchAvx2(const double* __restrict args, double* __restrict out, int n) noexcept {
    int i = 0;
    for (; i + 4 <= n; i += 4)
        _mm256_store_pd(out + i, fastExpCutoff4Avx2(_mm256_load_pd(args + i)));
    if (i < n) {
        alignas(32) double tmp[4] = {-100.0, -100.0, -100.0, -100.0};
        for (int k = 0; i + k < n; ++k) tmp[k] = args[i + k];
        _mm256_store_pd(tmp, fastExpCutoff4Avx2(_mm256_load_pd(tmp)));
        for (int k = 0; i + k < n; ++k) out[i + k] = tmp[k];
    }
}

template <int N>
GMK_AVX2_FN inline void gemvT_N_avx2(const double* __restrict MT, const double* __restrict x, double* __restrict y) noexcept {
    static_assert(N >= 1 && N <= 16, "gemvT_N_avx2 supports 1 <= N <= 16");
    // For N <= 8, MT has stride 8; for 9 <= N <= 16, MT has stride 16; 32-byte aligned.
    if constexpr (N <= 4) {
        __m256d acc = _mm256_mul_pd(_mm256_load_pd(MT), _mm256_set1_pd(x[0]));
        for (int j = 1; j < N; ++j)
            acc = _mm256_fmadd_pd(_mm256_load_pd(MT + j * 8), _mm256_set1_pd(x[j]), acc);
        alignas(32) double t[4];
        _mm256_store_pd(t, acc);
        for (int i = 0; i < N; ++i) y[i] = t[i];
    } else if constexpr (N <= 8) {
        __m256d a0 = _mm256_mul_pd(_mm256_load_pd(MT), _mm256_set1_pd(x[0]));
        __m256d a1 = _mm256_mul_pd(_mm256_load_pd(MT + 4), _mm256_set1_pd(x[0]));
        for (int j = 1; j < N; ++j) {
            const __m256d xj = _mm256_set1_pd(x[j]);
            const double* __restrict r = MT + j * 8;
            a0 = _mm256_fmadd_pd(_mm256_load_pd(r), xj, a0);
            a1 = _mm256_fmadd_pd(_mm256_load_pd(r + 4), xj, a1);
        }
        _mm256_storeu_pd(y, a0);
        if constexpr (N == 8) {
            _mm256_storeu_pd(y + 4, a1);
        } else {
            alignas(32) double t[4];
            _mm256_store_pd(t, a1);
            for (int i = 4; i < N; ++i) y[i] = t[i - 4];
        }
    } else if constexpr (N <= 12) {
        __m256d a0 = _mm256_mul_pd(_mm256_load_pd(MT), _mm256_set1_pd(x[0]));
        __m256d a1 = _mm256_mul_pd(_mm256_load_pd(MT + 4), _mm256_set1_pd(x[0]));
        __m256d a2 = _mm256_mul_pd(_mm256_load_pd(MT + 8), _mm256_set1_pd(x[0]));
        for (int j = 1; j < N; ++j) {
            const __m256d xj = _mm256_set1_pd(x[j]);
            const double* __restrict r = MT + j * 16;
            a0 = _mm256_fmadd_pd(_mm256_load_pd(r), xj, a0);
            a1 = _mm256_fmadd_pd(_mm256_load_pd(r + 4), xj, a1);
            a2 = _mm256_fmadd_pd(_mm256_load_pd(r + 8), xj, a2);
        }
        _mm256_storeu_pd(y, a0);
        _mm256_storeu_pd(y + 4, a1);
        if constexpr (N == 12) {
            _mm256_storeu_pd(y + 8, a2);
        } else {
            alignas(32) double t[4];
            _mm256_store_pd(t, a2);
            for (int i = 8; i < N; ++i) y[i] = t[i - 8];
        }
    } else {
        __m256d a0 = _mm256_mul_pd(_mm256_load_pd(MT), _mm256_set1_pd(x[0]));
        __m256d a1 = _mm256_mul_pd(_mm256_load_pd(MT + 4), _mm256_set1_pd(x[0]));
        __m256d a2 = _mm256_mul_pd(_mm256_load_pd(MT + 8), _mm256_set1_pd(x[0]));
        __m256d a3 = _mm256_mul_pd(_mm256_load_pd(MT + 12), _mm256_set1_pd(x[0]));
        for (int j = 1; j < N; ++j) {
            const __m256d xj = _mm256_set1_pd(x[j]);
            const double* __restrict r = MT + j * 16;
            a0 = _mm256_fmadd_pd(_mm256_load_pd(r), xj, a0);
            a1 = _mm256_fmadd_pd(_mm256_load_pd(r + 4), xj, a1);
            a2 = _mm256_fmadd_pd(_mm256_load_pd(r + 8), xj, a2);
            a3 = _mm256_fmadd_pd(_mm256_load_pd(r + 12), xj, a3);
        }
        _mm256_storeu_pd(y, a0);
        _mm256_storeu_pd(y + 4, a1);
        _mm256_storeu_pd(y + 8, a2);
        if constexpr (N == 16) {
            _mm256_storeu_pd(y + 12, a3);
        } else {
            alignas(32) double t[4];
            _mm256_store_pd(t, a3);
            for (int i = 12; i < N; ++i) y[i] = t[i - 12];
        }
    }
}
GMK_AVX2_FN inline void kmJiCol_5to8_avx2(const double* __restrict KT, const double* __restrict Jp,
                                            int n, int l0, int nb, int j, double* __restrict colOut) noexcept {
    const double a0 = Jp[l0 * n + j];
    const double* __restrict kr0 = KT + l0 * 8;
    __m256d s0 = _mm256_mul_pd(_mm256_load_pd(kr0), _mm256_set1_pd(a0));
    __m256d s1 = _mm256_mul_pd(_mm256_load_pd(kr0 + 4), _mm256_set1_pd(a0));
    for (int l = 1; l < nb; ++l) {
        const __m256d al = _mm256_set1_pd(Jp[(l0 + l) * n + j]);
        const double* __restrict kr = KT + (l0 + l) * 8;
        s0 = _mm256_fmadd_pd(_mm256_load_pd(kr), al, s0);
        s1 = _mm256_fmadd_pd(_mm256_load_pd(kr + 4), al, s1);
    }
    _mm256_store_pd(colOut, s0);
    _mm256_store_pd(colOut + 4, s1);
}
template <int N>
GMK_AVX2_FN inline void refreshKmJiColAvx2(const double* __restrict KT, const double* __restrict Jp,
                                           const int* __restrict bk, const int* __restrict bz,
                                           double* __restrict W, int* __restrict jpiv, double* __restrict invd) noexcept {
    static_assert(N >= 9 && N <= 16, "refreshKmJiColAvx2 supports 9 <= N <= 16");
    constexpr int S = (N <= 12) ? 12 : 16;
    // Build W = -(Km * Ji) - I directly column-major with 32-byte aligned stride S (12 or 16) from KmT (stride 16).
    for (int j = 0; j < N; ++j) {
        const int l0 = bk[j], nb = bz[j];
        const double* __restrict kr0 = KT + l0 * 16;
        const __m256d a0 = _mm256_set1_pd(-Jp[l0 * N + j]);
        __m256d s0 = _mm256_mul_pd(_mm256_load_pd(kr0), a0);
        __m256d s1 = _mm256_mul_pd(_mm256_load_pd(kr0 + 4), a0);
        __m256d s2 = _mm256_mul_pd(_mm256_load_pd(kr0 + 8), a0);
        __m256d s3 = (S == 16) ? _mm256_mul_pd(_mm256_load_pd(kr0 + 12), a0) : _mm256_setzero_pd();
        for (int l = 1; l < nb; ++l) {
            const double* __restrict kr = KT + (l0 + l) * 16;
            const __m256d al = _mm256_set1_pd(-Jp[(l0 + l) * N + j]);
            s0 = _mm256_fmadd_pd(_mm256_load_pd(kr), al, s0);
            s1 = _mm256_fmadd_pd(_mm256_load_pd(kr + 4), al, s1);
            s2 = _mm256_fmadd_pd(_mm256_load_pd(kr + 8), al, s2);
            if constexpr (S == 16) s3 = _mm256_fmadd_pd(_mm256_load_pd(kr + 12), al, s3);
        }
        double* __restrict wj = W + j * S;
        _mm256_store_pd(wj + 0, s0);
        _mm256_store_pd(wj + 4, s1);
        _mm256_store_pd(wj + 8, s2);
        if constexpr (S == 16) _mm256_store_pd(wj + 12, s3);
        wj[j] -= 1.0;
    }
    const __m256d kMask[4] = {
        _mm256_castsi256_pd(_mm256_set_epi64x(-1LL, -1LL, -1LL,  0LL)),
        _mm256_castsi256_pd(_mm256_set_epi64x(-1LL, -1LL,  0LL,  0LL)),
        _mm256_castsi256_pd(_mm256_set_epi64x(-1LL,  0LL,  0LL,  0LL)),
        _mm256_setzero_pd()
    };
    for (int k = 0; k < N; ++k) {
        double* __restrict ck = W + k * S;
        int pv = k;
        double best = std::fabs(ck[k]);
        for (int i = k + 1; i < N; ++i) {
            const double a = std::fabs(ck[i]);
            if (a > best) { best = a; pv = i; }
        }
        jpiv[k] = pv;
        if (pv != k) {
            for (int j = 0; j < N; ++j) {
                double* __restrict cj = W + j * S;
                const double t = cj[k]; cj[k] = cj[pv]; cj[pv] = t;
            }
        }
        double pivv = ck[k];
        if (pivv == 0.0) { pivv = 1e-30; ck[k] = pivv; }
        const double inv = 1.0 / pivv;
        invd[k] = inv;
        const __m256d vinv = _mm256_set1_pd(inv);
        const int kb = k >> 2;
        const __m256d m = kMask[k & 3];
        if (kb == 0) {
            const __m256d orig0 = _mm256_load_pd(ck + 0);
            const __m256d l0 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig0, m), vinv), m);
            const __m256d l1 = _mm256_mul_pd(_mm256_load_pd(ck + 4), vinv);
            const __m256d l2 = _mm256_mul_pd(_mm256_load_pd(ck + 8), vinv);
            const __m256d l3 = (S == 16) ? _mm256_mul_pd(_mm256_load_pd(ck + 12), vinv) : _mm256_setzero_pd();
            _mm256_store_pd(ck + 0, _mm256_blendv_pd(orig0, l0, m));
            _mm256_store_pd(ck + 4, l1);
            _mm256_store_pd(ck + 8, l2);
            if constexpr (S == 16) _mm256_store_pd(ck + 12, l3);
            for (int j = k + 1; j < N; ++j) {
                double* __restrict cj = W + j * S;
                const __m256d u = _mm256_set1_pd(cj[k]);
                if (k < 3) _mm256_store_pd(cj + 0, _mm256_fnmadd_pd(l0, u, _mm256_load_pd(cj + 0)));
                _mm256_store_pd(cj + 4, _mm256_fnmadd_pd(l1, u, _mm256_load_pd(cj + 4)));
                _mm256_store_pd(cj + 8, _mm256_fnmadd_pd(l2, u, _mm256_load_pd(cj + 8)));
                if constexpr (S == 16) _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
            }
        } else if (kb == 1) {
            const __m256d orig1 = _mm256_load_pd(ck + 4);
            const __m256d l1 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig1, m), vinv), m);
            const __m256d l2 = _mm256_mul_pd(_mm256_load_pd(ck + 8), vinv);
            const __m256d l3 = (S == 16) ? _mm256_mul_pd(_mm256_load_pd(ck + 12), vinv) : _mm256_setzero_pd();
            _mm256_store_pd(ck + 4, _mm256_blendv_pd(orig1, l1, m));
            _mm256_store_pd(ck + 8, l2);
            if constexpr (S == 16) _mm256_store_pd(ck + 12, l3);
            for (int j = k + 1; j < N; ++j) {
                double* __restrict cj = W + j * S;
                const __m256d u = _mm256_set1_pd(cj[k]);
                if (k < 7) _mm256_store_pd(cj + 4, _mm256_fnmadd_pd(l1, u, _mm256_load_pd(cj + 4)));
                _mm256_store_pd(cj + 8, _mm256_fnmadd_pd(l2, u, _mm256_load_pd(cj + 8)));
                if constexpr (S == 16) _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
            }
        } else if (kb == 2) {
            const __m256d orig2 = _mm256_load_pd(ck + 8);
            const __m256d l2 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig2, m), vinv), m);
            const __m256d l3 = (S == 16) ? _mm256_mul_pd(_mm256_load_pd(ck + 12), vinv) : _mm256_setzero_pd();
            _mm256_store_pd(ck + 8, _mm256_blendv_pd(orig2, l2, m));
            if constexpr (S == 16) _mm256_store_pd(ck + 12, l3);
            for (int j = k + 1; j < N; ++j) {
                double* __restrict cj = W + j * S;
                const __m256d u = _mm256_set1_pd(cj[k]);
                if (k < 11) _mm256_store_pd(cj + 8, _mm256_fnmadd_pd(l2, u, _mm256_load_pd(cj + 8)));
                if constexpr (S == 16) _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
            }
        } else {
            for (int i = k + 1; i < N; ++i) ck[i] *= inv;
            for (int j = k + 1; j < N; ++j) {
                double* __restrict cj = W + j * S;
                const double u = cj[k];
                for (int i = k + 1; i < N; ++i) cj[i] -= ck[i] * u;
            }
        }
    }
}
// Same factorization with the rows of Km already in the pivot order of the last full one: no search, no swap, four columns at a time. Rows stay in that order while no multiplier exceeds
// kPivMaxL (threshold pivoting, as KLU does); returns false when one does or on NaN, and the caller runs refreshKmJiColAvx2.
inline constexpr double kPivMaxL = 10.0;
template <int N>
GMK_AVX2_FN inline bool refreshOrdered_avx2(const double* __restrict KP, const double* __restrict Jp, const int* __restrict bk, const int* __restrict bz, const int* __restrict pos,
                                            double* __restrict W, double* __restrict invd) noexcept {
    static_assert(N >= 9 && N <= 16, "9 <= N <= 16");
    constexpr int S = (N <= 12) ? 12 : 16; constexpr bool F = S == 16;
    const __m256d z = _mm256_setzero_pd(), sgn = _mm256_set1_pd(-0.0);
    for (int j = 0; j < N; ++j) {
        const int l0 = bk[j], nb = bz[j]; const double* __restrict kr = KP + l0 * 16; __m256d a = _mm256_set1_pd(-Jp[l0 * N + j]);
        __m256d s0 = _mm256_mul_pd(_mm256_load_pd(kr), a), s1 = _mm256_mul_pd(_mm256_load_pd(kr + 4), a), s2 = _mm256_mul_pd(_mm256_load_pd(kr + 8), a), s3 = F ? _mm256_mul_pd(_mm256_load_pd(kr + 12), a) : z;
        for (int l = 1; l < nb; ++l) {
            kr += 16; a = _mm256_set1_pd(-Jp[(l0 + l) * N + j]);
            s0 = _mm256_fmadd_pd(_mm256_load_pd(kr), a, s0); s1 = _mm256_fmadd_pd(_mm256_load_pd(kr + 4), a, s1); s2 = _mm256_fmadd_pd(_mm256_load_pd(kr + 8), a, s2); if (F) s3 = _mm256_fmadd_pd(_mm256_load_pd(kr + 12), a, s3);
        }
        double* __restrict w = W + j * S; _mm256_store_pd(w, s0); _mm256_store_pd(w + 4, s1); _mm256_store_pd(w + 8, s2); if (F) _mm256_store_pd(w + 12, s3);
        w[pos[j]] -= 1.0;
    }
    const __m256d top = _mm256_set1_pd(kPivMaxL); __m256d ok = _mm256_castsi256_pd(_mm256_set1_epi64x(-1)); bool good = true;     // compares, not a running maximum: max() drops a NaN
    for (int p = 0; p < N; p += 4) {
        const int pe = p + 4 < N ? p + 4 : N;
        for (int k = p; k < pe; ++k) {
            double* __restrict ck = W + k * S; double d = ck[k]; if (d == 0.0) { d = 1e-30; ck[k] = d; }
            const double inv = 1.0 / d; invd[k] = inv; const __m256d vi = _mm256_set1_pd(inv);
            for (int i = k + 1; i < pe; ++i) { ck[i] *= inv; good &= std::fabs(ck[i]) <= kPivMaxL; }
            for (int i = p + 4; i < S; i += 4) { const __m256d l = _mm256_mul_pd(_mm256_load_pd(ck + i), vi); _mm256_store_pd(ck + i, l); ok = _mm256_and_pd(ok, _mm256_cmp_pd(_mm256_andnot_pd(sgn, l), top, _CMP_LE_OQ)); }
            for (int j = k + 1; j < pe; ++j) {
                double* __restrict cj = W + j * S; const __m128d u = _mm_load_sd(cj + k); const __m256d vu = _mm256_broadcastsd_pd(u);
                for (int i = k + 1; i < pe; ++i) _mm_store_sd(cj + i, _mm_fnmadd_sd(_mm_load_sd(ck + i), u, _mm_load_sd(cj + i)));
                for (int i = p + 4; i < S; i += 4) _mm256_store_pd(cj + i, _mm256_fnmadd_pd(_mm256_load_pd(ck + i), vu, _mm256_load_pd(cj + i)));
            }
        }
        if (pe >= N) break;
        const double* __restrict L0 = W + p * S; const double* __restrict L1 = L0 + S; const double* __restrict L2 = L1 + S; const double* __restrict L3 = L2 + S;
        const __m128d l10 = _mm_load_sd(L0 + p + 1), l20 = _mm_load_sd(L0 + p + 2), l30 = _mm_load_sd(L0 + p + 3), l21 = _mm_load_sd(L1 + p + 2), l31 = _mm_load_sd(L1 + p + 3), l32 = _mm_load_sd(L2 + p + 3);
        for (int j = pe; j < N; ++j) {
            double* __restrict cj = W + j * S;
            const __m128d u0 = _mm_load_sd(cj + p), u1 = _mm_fnmadd_sd(l10, u0, _mm_load_sd(cj + p + 1)), u2 = _mm_fnmadd_sd(l21, u1, _mm_fnmadd_sd(l20, u0, _mm_load_sd(cj + p + 2)));
            const __m128d u3 = _mm_fnmadd_sd(l32, u2, _mm_fnmadd_sd(l31, u1, _mm_fnmadd_sd(l30, u0, _mm_load_sd(cj + p + 3))));
            _mm_store_sd(cj + p + 1, u1); _mm_store_sd(cj + p + 2, u2); _mm_store_sd(cj + p + 3, u3);
            const __m256d v0 = _mm256_broadcastsd_pd(u0), v1 = _mm256_broadcastsd_pd(u1), v2 = _mm256_broadcastsd_pd(u2), v3 = _mm256_broadcastsd_pd(u3);
            for (int i = p + 4; i < S; i += 4) {
                __m256d x = _mm256_fnmadd_pd(_mm256_load_pd(L0 + i), v0, _mm256_load_pd(cj + i)); x = _mm256_fnmadd_pd(_mm256_load_pd(L1 + i), v1, x);
                x = _mm256_fnmadd_pd(_mm256_load_pd(L2 + i), v2, x); _mm256_store_pd(cj + i, _mm256_fnmadd_pd(_mm256_load_pd(L3 + i), v3, x));
            }
        }
    }
    return good && _mm256_movemask_pd(ok) == 15;
}
template <int N>
GMK_AVX2_FN GMK_NOINLINE inline void luSolve1Col_avx2(const double* __restrict W, const int* __restrict jpiv,
                                         const double* __restrict invd, double* __restrict b) noexcept {
    constexpr int S = (N <= 12) ? 12 : 16;
    for (int k = 0; k < N; ++k) if (jpiv[k] != k) std::swap(b[k], b[jpiv[k]]);
    if constexpr (S == 12) {
        alignas(32) double bt[12];
        __m256d v0, v1, v2;
        if constexpr (N == 12) {
            v0 = _mm256_loadu_pd(b + 0);
            v1 = _mm256_loadu_pd(b + 4);
            v2 = _mm256_loadu_pd(b + 8);
        } else {
            std::memset(bt, 0, sizeof(bt));
            std::memcpy(bt, b, sizeof(double) * N);
            v0 = _mm256_load_pd(bt + 0);
            v1 = _mm256_load_pd(bt + 4);
            v2 = _mm256_load_pd(bt + 8);
        }
        #define GMK_S1_F12(k) \
            if constexpr ((k) < N - 1) { \
                constexpr int kb = (k) >> 2, kr = (k) & 3; \
                constexpr int pm = (kr << 6) | (kr << 4) | (kr << 2) | kr; \
                const __m256d vbk = _mm256_permute4x64_pd((kb == 0 ? v0 : (kb == 1 ? v1 : v2)), pm); \
                const double* __restrict c = W + (k) * 12; \
                if constexpr (kb == 0) { \
                    if constexpr (kr < 3) { \
                        constexpr int fm = (0xF << (kr + 1)) & 0xF; \
                        v0 = _mm256_blend_pd(v0, _mm256_sub_pd(v0, _mm256_mul_pd(_mm256_loadu_pd(c + 0), vbk)), fm); \
                    } \
                    v1 = _mm256_sub_pd(v1, _mm256_mul_pd(_mm256_loadu_pd(c + 4), vbk)); \
                    v2 = _mm256_sub_pd(v2, _mm256_mul_pd(_mm256_loadu_pd(c + 8), vbk)); \
                } else if constexpr (kb == 1) { \
                    if constexpr (kr < 3) { \
                        constexpr int fm = (0xF << (kr + 1)) & 0xF; \
                        v1 = _mm256_blend_pd(v1, _mm256_sub_pd(v1, _mm256_mul_pd(_mm256_loadu_pd(c + 4), vbk)), fm); \
                    } \
                    v2 = _mm256_sub_pd(v2, _mm256_mul_pd(_mm256_loadu_pd(c + 8), vbk)); \
                } else { \
                    if constexpr (kr < 3) { \
                        constexpr int fm = (0xF << (kr + 1)) & 0xF; \
                        v2 = _mm256_blend_pd(v2, _mm256_sub_pd(v2, _mm256_mul_pd(_mm256_loadu_pd(c + 8), vbk)), fm); \
                    } \
                } \
            }
        GMK_S1_F12(0) GMK_S1_F12(1) GMK_S1_F12(2) GMK_S1_F12(3) GMK_S1_F12(4) GMK_S1_F12(5)
        GMK_S1_F12(6) GMK_S1_F12(7) GMK_S1_F12(8) GMK_S1_F12(9) GMK_S1_F12(10)
        #undef GMK_S1_F12
        #define GMK_S1_B12(k) \
            if constexpr ((k) < N) { \
                constexpr int kb = (k) >> 2, kr = (k) & 3; \
                constexpr int pm = (kr << 6) | (kr << 4) | (kr << 2) | kr; \
                __m256d& vb = (kb == 0 ? v0 : (kb == 1 ? v1 : v2)); \
                const __m256d vbk = _mm256_mul_pd(_mm256_permute4x64_pd(vb, pm), _mm256_set1_pd(invd[k])); \
                vb = _mm256_blend_pd(vb, vbk, (1 << kr)); \
                const double* __restrict c = W + (k) * 12; \
                if constexpr (kb == 2) { \
                    if constexpr (kr > 0) { \
                        constexpr int bm = (1 << kr) - 1; \
                        v2 = _mm256_blend_pd(v2, _mm256_sub_pd(v2, _mm256_mul_pd(_mm256_loadu_pd(c + 8), vbk)), bm); \
                    } \
                    v1 = _mm256_sub_pd(v1, _mm256_mul_pd(_mm256_loadu_pd(c + 4), vbk)); \
                    v0 = _mm256_sub_pd(v0, _mm256_mul_pd(_mm256_loadu_pd(c + 0), vbk)); \
                } else if constexpr (kb == 1) { \
                    if constexpr (kr > 0) { \
                        constexpr int bm = (1 << kr) - 1; \
                        v1 = _mm256_blend_pd(v1, _mm256_sub_pd(v1, _mm256_mul_pd(_mm256_loadu_pd(c + 4), vbk)), bm); \
                    } \
                    v0 = _mm256_sub_pd(v0, _mm256_mul_pd(_mm256_loadu_pd(c + 0), vbk)); \
                } else { \
                    if constexpr (kr > 0) { \
                        constexpr int bm = (1 << kr) - 1; \
                        v0 = _mm256_blend_pd(v0, _mm256_sub_pd(v0, _mm256_mul_pd(_mm256_loadu_pd(c + 0), vbk)), bm); \
                    } \
                } \
            }
        GMK_S1_B12(11) GMK_S1_B12(10) GMK_S1_B12(9) GMK_S1_B12(8) GMK_S1_B12(7) GMK_S1_B12(6)
        GMK_S1_B12(5) GMK_S1_B12(4) GMK_S1_B12(3) GMK_S1_B12(2) GMK_S1_B12(1) GMK_S1_B12(0)
        #undef GMK_S1_B12
        if constexpr (N == 12) {
            _mm256_storeu_pd(b + 0, v0);
            _mm256_storeu_pd(b + 4, v1);
            _mm256_storeu_pd(b + 8, v2);
        } else {
            _mm256_store_pd(bt + 0, v0);
            _mm256_store_pd(bt + 4, v1);
            _mm256_store_pd(bt + 8, v2);
            std::memcpy(b, bt, sizeof(double) * N);
        }
    } else {
        alignas(32) double bt[16];
        __m256d v0, v1, v2, v3;
        if constexpr (N == 16) {
            v0 = _mm256_loadu_pd(b + 0);
            v1 = _mm256_loadu_pd(b + 4);
            v2 = _mm256_loadu_pd(b + 8);
            v3 = _mm256_loadu_pd(b + 12);
        } else {
            std::memset(bt, 0, sizeof(bt));
            std::memcpy(bt, b, sizeof(double) * N);
            v0 = _mm256_load_pd(bt + 0);
            v1 = _mm256_load_pd(bt + 4);
            v2 = _mm256_load_pd(bt + 8);
            v3 = _mm256_load_pd(bt + 12);
        }
        #define GMK_S1_F16(k) \
            if constexpr ((k) < N - 1) { \
                constexpr int kb = (k) >> 2, kr = (k) & 3; \
                constexpr int pm = (kr << 6) | (kr << 4) | (kr << 2) | kr; \
                const __m256d vbk = _mm256_permute4x64_pd((kb == 0 ? v0 : (kb == 1 ? v1 : (kb == 2 ? v2 : v3))), pm); \
                const double* __restrict c = W + (k) * 16; \
                if constexpr (kb == 0) { \
                    if constexpr (kr < 3) { \
                        constexpr int fm = (0xF << (kr + 1)) & 0xF; \
                        v0 = _mm256_blend_pd(v0, _mm256_sub_pd(v0, _mm256_mul_pd(_mm256_loadu_pd(c + 0), vbk)), fm); \
                    } \
                    v1 = _mm256_sub_pd(v1, _mm256_mul_pd(_mm256_loadu_pd(c + 4), vbk)); \
                    v2 = _mm256_sub_pd(v2, _mm256_mul_pd(_mm256_loadu_pd(c + 8), vbk)); \
                    v3 = _mm256_sub_pd(v3, _mm256_mul_pd(_mm256_loadu_pd(c + 12), vbk)); \
                } else if constexpr (kb == 1) { \
                    if constexpr (kr < 3) { \
                        constexpr int fm = (0xF << (kr + 1)) & 0xF; \
                        v1 = _mm256_blend_pd(v1, _mm256_sub_pd(v1, _mm256_mul_pd(_mm256_loadu_pd(c + 4), vbk)), fm); \
                    } \
                    v2 = _mm256_sub_pd(v2, _mm256_mul_pd(_mm256_loadu_pd(c + 8), vbk)); \
                    v3 = _mm256_sub_pd(v3, _mm256_mul_pd(_mm256_loadu_pd(c + 12), vbk)); \
                } else if constexpr (kb == 2) { \
                    if constexpr (kr < 3) { \
                        constexpr int fm = (0xF << (kr + 1)) & 0xF; \
                        v2 = _mm256_blend_pd(v2, _mm256_sub_pd(v2, _mm256_mul_pd(_mm256_loadu_pd(c + 8), vbk)), fm); \
                    } \
                    v3 = _mm256_sub_pd(v3, _mm256_mul_pd(_mm256_loadu_pd(c + 12), vbk)); \
                } else { \
                    if constexpr (kr < 3) { \
                        constexpr int fm = (0xF << (kr + 1)) & 0xF; \
                        v3 = _mm256_blend_pd(v3, _mm256_sub_pd(v3, _mm256_mul_pd(_mm256_loadu_pd(c + 12), vbk)), fm); \
                    } \
                } \
            }
        GMK_S1_F16(0) GMK_S1_F16(1) GMK_S1_F16(2) GMK_S1_F16(3) GMK_S1_F16(4) GMK_S1_F16(5) GMK_S1_F16(6) GMK_S1_F16(7)
        GMK_S1_F16(8) GMK_S1_F16(9) GMK_S1_F16(10) GMK_S1_F16(11) GMK_S1_F16(12) GMK_S1_F16(13) GMK_S1_F16(14)
        #undef GMK_S1_F16
        #define GMK_S1_B16(k) \
            if constexpr ((k) < N) { \
                constexpr int kb = (k) >> 2, kr = (k) & 3; \
                constexpr int pm = (kr << 6) | (kr << 4) | (kr << 2) | kr; \
                __m256d& vb = (kb == 0 ? v0 : (kb == 1 ? v1 : (kb == 2 ? v2 : v3))); \
                const __m256d vbk = _mm256_mul_pd(_mm256_permute4x64_pd(vb, pm), _mm256_set1_pd(invd[k])); \
                vb = _mm256_blend_pd(vb, vbk, (1 << kr)); \
                const double* __restrict c = W + (k) * 16; \
                if constexpr (kb == 3) { \
                    if constexpr (kr > 0) { \
                        constexpr int bm = (1 << kr) - 1; \
                        v3 = _mm256_blend_pd(v3, _mm256_sub_pd(v3, _mm256_mul_pd(_mm256_loadu_pd(c + 12), vbk)), bm); \
                    } \
                    v2 = _mm256_sub_pd(v2, _mm256_mul_pd(_mm256_loadu_pd(c + 8), vbk)); \
                    v1 = _mm256_sub_pd(v1, _mm256_mul_pd(_mm256_loadu_pd(c + 4), vbk)); \
                    v0 = _mm256_sub_pd(v0, _mm256_mul_pd(_mm256_loadu_pd(c + 0), vbk)); \
                } else if constexpr (kb == 2) { \
                    if constexpr (kr > 0) { \
                        constexpr int bm = (1 << kr) - 1; \
                        v2 = _mm256_blend_pd(v2, _mm256_sub_pd(v2, _mm256_mul_pd(_mm256_loadu_pd(c + 8), vbk)), bm); \
                    } \
                    v1 = _mm256_sub_pd(v1, _mm256_mul_pd(_mm256_loadu_pd(c + 4), vbk)); \
                    v0 = _mm256_sub_pd(v0, _mm256_mul_pd(_mm256_loadu_pd(c + 0), vbk)); \
                } else if constexpr (kb == 1) { \
                    if constexpr (kr > 0) { \
                        constexpr int bm = (1 << kr) - 1; \
                        v1 = _mm256_blend_pd(v1, _mm256_sub_pd(v1, _mm256_mul_pd(_mm256_loadu_pd(c + 4), vbk)), bm); \
                    } \
                    v0 = _mm256_sub_pd(v0, _mm256_mul_pd(_mm256_loadu_pd(c + 0), vbk)); \
                } else { \
                    if constexpr (kr > 0) { \
                        constexpr int bm = (1 << kr) - 1; \
                        v0 = _mm256_blend_pd(v0, _mm256_sub_pd(v0, _mm256_mul_pd(_mm256_loadu_pd(c + 0), vbk)), bm); \
                    } \
                } \
            }
        GMK_S1_B16(15) GMK_S1_B16(14) GMK_S1_B16(13) GMK_S1_B16(12) GMK_S1_B16(11) GMK_S1_B16(10) GMK_S1_B16(9) GMK_S1_B16(8)
        GMK_S1_B16(7) GMK_S1_B16(6) GMK_S1_B16(5) GMK_S1_B16(4) GMK_S1_B16(3) GMK_S1_B16(2) GMK_S1_B16(1) GMK_S1_B16(0)
        #undef GMK_S1_B16
        if constexpr (N == 16) {
            _mm256_storeu_pd(b + 0, v0);
            _mm256_storeu_pd(b + 4, v1);
            _mm256_storeu_pd(b + 8, v2);
            _mm256_storeu_pd(b + 12, v3);
        } else {
            _mm256_store_pd(bt + 0, v0);
            _mm256_store_pd(bt + 4, v1);
            _mm256_store_pd(bt + 8, v2);
            _mm256_store_pd(bt + 12, v3);
            std::memcpy(b, bt, sizeof(double) * N);
        }
    }
}
template <int N>
GMK_AVX2_FN inline void luSolve4Col_avx2(const double* __restrict W, const int* __restrict jpiv,
                                         const double* __restrict invd, double* __restrict B4) noexcept {
    constexpr int S = (N <= 12) ? 12 : 16;
    for (int k = 0; k < N; ++k) {
        const int pv = jpiv[k];
        if (pv != k) {
            const __m256d tk = _mm256_load_pd(B4 + k * 4);
            const __m256d tp = _mm256_load_pd(B4 + pv * 4);
            _mm256_store_pd(B4 + k * 4, tp);
            _mm256_store_pd(B4 + pv * 4, tk);
        }
    }
    if constexpr (N == 12) {
        __m256d b0 = _mm256_load_pd(B4 + 0),  b1 = _mm256_load_pd(B4 + 4),  b2 = _mm256_load_pd(B4 + 8),  b3 = _mm256_load_pd(B4 + 12);
        __m256d b4 = _mm256_load_pd(B4 + 16), b5 = _mm256_load_pd(B4 + 20), b6 = _mm256_load_pd(B4 + 24), b7 = _mm256_load_pd(B4 + 28);
        __m256d b8 = _mm256_load_pd(B4 + 32), b9 = _mm256_load_pd(B4 + 36), b10 = _mm256_load_pd(B4 + 40), b11 = _mm256_load_pd(B4 + 44);
        #define GMK_F12(k, bk) { const double* __restrict c = W + (k) * 12; \
            if constexpr ((k) < 1)  b1  = _mm256_fnmadd_pd(_mm256_set1_pd(c[1]),  bk, b1); \
            if constexpr ((k) < 2)  b2  = _mm256_fnmadd_pd(_mm256_set1_pd(c[2]),  bk, b2); \
            if constexpr ((k) < 3)  b3  = _mm256_fnmadd_pd(_mm256_set1_pd(c[3]),  bk, b3); \
            if constexpr ((k) < 4)  b4  = _mm256_fnmadd_pd(_mm256_set1_pd(c[4]),  bk, b4); \
            if constexpr ((k) < 5)  b5  = _mm256_fnmadd_pd(_mm256_set1_pd(c[5]),  bk, b5); \
            if constexpr ((k) < 6)  b6  = _mm256_fnmadd_pd(_mm256_set1_pd(c[6]),  bk, b6); \
            if constexpr ((k) < 7)  b7  = _mm256_fnmadd_pd(_mm256_set1_pd(c[7]),  bk, b7); \
            if constexpr ((k) < 8)  b8  = _mm256_fnmadd_pd(_mm256_set1_pd(c[8]),  bk, b8); \
            if constexpr ((k) < 9)  b9  = _mm256_fnmadd_pd(_mm256_set1_pd(c[9]),  bk, b9); \
            if constexpr ((k) < 10) b10 = _mm256_fnmadd_pd(_mm256_set1_pd(c[10]), bk, b10); \
            if constexpr ((k) < 11) b11 = _mm256_fnmadd_pd(_mm256_set1_pd(c[11]), bk, b11); }
        GMK_F12(0,b0) GMK_F12(1,b1) GMK_F12(2,b2) GMK_F12(3,b3) GMK_F12(4,b4) GMK_F12(5,b5)
        GMK_F12(6,b6) GMK_F12(7,b7) GMK_F12(8,b8) GMK_F12(9,b9) GMK_F12(10,b10)
        #undef GMK_F12
        #define GMK_B12(k, bk) { const double* __restrict c = W + (k) * 12; bk = _mm256_mul_pd(bk, _mm256_set1_pd(invd[k])); \
            if constexpr ((k) > 0)  b0  = _mm256_fnmadd_pd(_mm256_set1_pd(c[0]),  bk, b0); \
            if constexpr ((k) > 1)  b1  = _mm256_fnmadd_pd(_mm256_set1_pd(c[1]),  bk, b1); \
            if constexpr ((k) > 2)  b2  = _mm256_fnmadd_pd(_mm256_set1_pd(c[2]),  bk, b2); \
            if constexpr ((k) > 3)  b3  = _mm256_fnmadd_pd(_mm256_set1_pd(c[3]),  bk, b3); \
            if constexpr ((k) > 4)  b4  = _mm256_fnmadd_pd(_mm256_set1_pd(c[4]),  bk, b4); \
            if constexpr ((k) > 5)  b5  = _mm256_fnmadd_pd(_mm256_set1_pd(c[5]),  bk, b5); \
            if constexpr ((k) > 6)  b6  = _mm256_fnmadd_pd(_mm256_set1_pd(c[6]),  bk, b6); \
            if constexpr ((k) > 7)  b7  = _mm256_fnmadd_pd(_mm256_set1_pd(c[7]),  bk, b7); \
            if constexpr ((k) > 8)  b8  = _mm256_fnmadd_pd(_mm256_set1_pd(c[8]),  bk, b8); \
            if constexpr ((k) > 9)  b9  = _mm256_fnmadd_pd(_mm256_set1_pd(c[9]),  bk, b9); \
            if constexpr ((k) > 10) b10 = _mm256_fnmadd_pd(_mm256_set1_pd(c[10]), bk, b10); }
        GMK_B12(11,b11) GMK_B12(10,b10) GMK_B12(9,b9) GMK_B12(8,b8) GMK_B12(7,b7) GMK_B12(6,b6)
        GMK_B12(5,b5) GMK_B12(4,b4) GMK_B12(3,b3) GMK_B12(2,b2) GMK_B12(1,b1) GMK_B12(0,b0)
        #undef GMK_B12
        _mm256_store_pd(B4 + 0,  b0);  _mm256_store_pd(B4 + 4,  b1);  _mm256_store_pd(B4 + 8,  b2);  _mm256_store_pd(B4 + 12, b3);
        _mm256_store_pd(B4 + 16, b4);  _mm256_store_pd(B4 + 20, b5);  _mm256_store_pd(B4 + 24, b6);  _mm256_store_pd(B4 + 28, b7);
        _mm256_store_pd(B4 + 32, b8);  _mm256_store_pd(B4 + 36, b9);  _mm256_store_pd(B4 + 40, b10); _mm256_store_pd(B4 + 44, b11);
        return;
    }
    for (int k = 0; k < N - 1; ++k) {
        const __m256d bk = _mm256_load_pd(B4 + k * 4);
        const double* __restrict c = W + k * S;
        for (int i = k + 1; i < N; ++i)
            _mm256_store_pd(B4 + i * 4, _mm256_fnmadd_pd(_mm256_set1_pd(c[i]), bk, _mm256_load_pd(B4 + i * 4)));
    }
    for (int k = N - 1; k >= 0; --k) {
        const __m256d bk = _mm256_mul_pd(_mm256_load_pd(B4 + k * 4), _mm256_set1_pd(invd[k]));
        _mm256_store_pd(B4 + k * 4, bk);
        const double* __restrict c = W + k * S;
        for (int i = 0; i < k; ++i)
            _mm256_store_pd(B4 + i * 4, _mm256_fnmadd_pd(_mm256_set1_pd(c[i]), bk, _mm256_load_pd(B4 + i * 4)));
    }
}
GMK_AVX2_FN inline void bjt4HighInjAvx2(const double* __restrict den, const double* __restrict arg,
                                        double* __restrict invDen, double* __restrict sq, double* __restrict invOp) noexcept {
    const __m256d one = _mm256_set1_pd(1.0);
    const __m256d id = _mm256_div_pd(one, _mm256_load_pd(den));
    const __m256d s  = _mm256_sqrt_pd(_mm256_load_pd(arg));
    const __m256d io = _mm256_div_pd(one, _mm256_add_pd(one, s));
    _mm256_store_pd(invDen, id);
    _mm256_store_pd(sq, s);
    _mm256_store_pd(invOp, io);
}
#endif

#ifdef GMK_ARM64_NEON
inline void gemvNeon(const double* A, int rows, int cols, const double* x, double* y) noexcept {
    const int c4 = cols & ~3, c2 = cols & ~1;
    int i = 0;
    for (; i + 4 <= rows; i += 4) {
        const double* a0 = A + (size_t)i * cols; const double* a1 = a0 + cols;
        const double* a2 = a1 + cols; const double* a3 = a2 + cols;
        float64x2_t s00 = vdupq_n_f64(0.0), s01 = s00, s10 = s00, s11 = s00;
        float64x2_t s20 = s00, s21 = s00, s30 = s00, s31 = s00;
        int j = 0;
        for (; j < c4; j += 4) {
            const float64x2_t xa = vld1q_f64(x + j), xb = vld1q_f64(x + j + 2);
            s00 = vfmaq_f64(s00, vld1q_f64(a0 + j), xa); s01 = vfmaq_f64(s01, vld1q_f64(a0 + j + 2), xb);
            s10 = vfmaq_f64(s10, vld1q_f64(a1 + j), xa); s11 = vfmaq_f64(s11, vld1q_f64(a1 + j + 2), xb);
            s20 = vfmaq_f64(s20, vld1q_f64(a2 + j), xa); s21 = vfmaq_f64(s21, vld1q_f64(a2 + j + 2), xb);
            s30 = vfmaq_f64(s30, vld1q_f64(a3 + j), xa); s31 = vfmaq_f64(s31, vld1q_f64(a3 + j + 2), xb);
        }
        if (j < c2) {
            const float64x2_t xa = vld1q_f64(x + j);
            s00 = vfmaq_f64(s00, vld1q_f64(a0 + j), xa); s10 = vfmaq_f64(s10, vld1q_f64(a1 + j), xa);
            s20 = vfmaq_f64(s20, vld1q_f64(a2 + j), xa); s30 = vfmaq_f64(s30, vld1q_f64(a3 + j), xa);
            j += 2;
        }
        double t0 = vaddvq_f64(vaddq_f64(s00, s01)), t1 = vaddvq_f64(vaddq_f64(s10, s11));
        double t2 = vaddvq_f64(vaddq_f64(s20, s21)), t3 = vaddvq_f64(vaddq_f64(s30, s31));
        for (; j < cols; ++j) {
            const double xj = x[j];
            t0 += a0[j] * xj; t1 += a1[j] * xj; t2 += a2[j] * xj; t3 += a3[j] * xj;
        }
        y[i] = t0; y[i + 1] = t1; y[i + 2] = t2; y[i + 3] = t3;
    }
    for (; i < rows; ++i) {
        const double* a = A + (size_t)i * cols;
        float64x2_t s = vdupq_n_f64(0.0); int j = 0;
        for (; j < c2; j += 2) s = vfmaq_f64(s, vld1q_f64(a + j), vld1q_f64(x + j));
        double acc = vaddvq_f64(s);
        for (; j < cols; ++j) acc += a[j] * x[j];
        y[i] = acc;
    }
}
#endif

#ifdef GMK_X64_AVX2
// 0.16.23: 2-row x 2-channel AVX2+FMA stereo matrix-vector kernels (zero tail, zero horizontal reduction).
// 0.16.26: LU elimination with partial pivoting for circuits above the unrolled sizes (a 7-transistor preamp: 18 ports, half of its CPU was here in scalar code)
GMK_AVX2_FN inline void luElimAvx2(double* Jm, int n, int* jpiv) noexcept {
    for (int k = 0; k < n; ++k) {
        double* rk = Jm + k * n; int pv = k; double best = std::fabs(rk[k]);
        for (int i = k + 1; i < n; ++i) { const double a = std::fabs(Jm[i * n + k]); if (a > best) { best = a; pv = i; } }
        jpiv[k] = pv;
        if (pv != k) { double* rp = Jm + pv * n; for (int j = 0; j < n; ++j) { const double t = rk[j]; rk[j] = rp[j]; rp[j] = t; } }
        if (rk[k] == 0.0) rk[k] = 1e-30;
        const double inv = 1.0 / rk[k];
        for (int i = k + 1; i < n; ++i) {
            double* ri = Jm + i * n; const double f = (ri[k] *= inv);
            if (f == 0.0) continue;
            const __m256d vf = _mm256_set1_pd(f); int j = k + 1;
            for (; j + 4 <= n; j += 4) _mm256_storeu_pd(ri + j, _mm256_fnmadd_pd(vf, _mm256_loadu_pd(rk + j), _mm256_loadu_pd(ri + j)));
            for (; j < n; ++j) ri[j] -= f * rk[j];
        }
    }
}
#if defined(GMK_KMT_AVX2)
template <int S>
GMK_AVX2_FN inline void luFactor_col20_avx2(
    const double* __restrict KmT_s, const double* __restrict Jp,
    const int* __restrict bk, const int* __restrict bz, int n,
    double* __restrict col, int* __restrict jpiv, double* __restrict invd) noexcept {
    static_assert(S == 20, "S must be 20");
    alignas(32) static const int64_t kLMasks[4][4] = {
        {0LL, -1LL, -1LL, -1LL},
        {0LL,  0LL, -1LL, -1LL},
        {0LL,  0LL,  0LL, -1LL},
        {0LL,  0LL,  0LL,  0LL},
    };
    for (int j = 0; j < n; ++j) {
        const int l0 = bk[j], nb = bz[j];
        const double* __restrict kr0 = KmT_s + l0 * 20;
        const __m256d a0 = _mm256_set1_pd(-Jp[l0 * n + j]);
        __m256d s0 = _mm256_mul_pd(_mm256_load_pd(kr0 + 0), a0);
        __m256d s1 = _mm256_mul_pd(_mm256_load_pd(kr0 + 4), a0);
        __m256d s2 = _mm256_mul_pd(_mm256_load_pd(kr0 + 8), a0);
        __m256d s3 = _mm256_mul_pd(_mm256_load_pd(kr0 + 12), a0);
        __m256d s4 = _mm256_mul_pd(_mm256_load_pd(kr0 + 16), a0);
        for (int l = 1; l < nb; ++l) {
            const double* __restrict kr = KmT_s + (l0 + l) * 20;
            const __m256d al = _mm256_set1_pd(-Jp[(l0 + l) * n + j]);
            s0 = _mm256_fmadd_pd(_mm256_load_pd(kr + 0), al, s0);
            s1 = _mm256_fmadd_pd(_mm256_load_pd(kr + 4), al, s1);
            s2 = _mm256_fmadd_pd(_mm256_load_pd(kr + 8), al, s2);
            s3 = _mm256_fmadd_pd(_mm256_load_pd(kr + 12), al, s3);
            s4 = _mm256_fmadd_pd(_mm256_load_pd(kr + 16), al, s4);
        }
        double* __restrict cj = col + j * 20;
        _mm256_store_pd(cj + 0, s0);
        _mm256_store_pd(cj + 4, s1);
        _mm256_store_pd(cj + 8, s2);
        _mm256_store_pd(cj + 12, s3);
        _mm256_store_pd(cj + 16, s4);
        cj[j] -= 1.0;
    }
    for (int k = 0; k < n; ++k) {
        double* __restrict ck = col + k * 20;
        int pv = k;
        double best = std::fabs(ck[k]);
        for (int i = k + 1; i < n; ++i) {
            const double a = std::fabs(ck[i]);
            if (a > best) { best = a; pv = i; }
        }
        jpiv[k] = pv;
        if (pv != k) {
            for (int j = 0; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const double t = cj[k]; cj[k] = cj[pv]; cj[pv] = t;
            }
        }
        double pivv = ck[k];
        if (pivv == 0.0) { pivv = 1e-30; ck[k] = pivv; }
        const double inv = 1.0 / pivv;
        invd[k] = inv;
        const __m256d vinv = _mm256_set1_pd(inv);
        const int kb = k >> 2;
        const __m256d m = _mm256_castsi256_pd(_mm256_load_si256(reinterpret_cast<const __m256i*>(kLMasks[k & 3])));
        if (kb == 0) {
            const __m256d orig0 = _mm256_load_pd(ck + 0);
            const __m256d l0 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig0, m), vinv), m);
            const __m256d l1 = _mm256_mul_pd(_mm256_load_pd(ck + 4), vinv);
            const __m256d l2 = _mm256_mul_pd(_mm256_load_pd(ck + 8), vinv);
            const __m256d l3 = _mm256_mul_pd(_mm256_load_pd(ck + 12), vinv);
            const __m256d l4 = _mm256_mul_pd(_mm256_load_pd(ck + 16), vinv);
            _mm256_store_pd(ck + 0, _mm256_blendv_pd(orig0, l0, m));
            _mm256_store_pd(ck + 4, l1); _mm256_store_pd(ck + 8, l2);
            _mm256_store_pd(ck + 12, l3); _mm256_store_pd(ck + 16, l4);
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 0,  _mm256_fnmadd_pd(l0, u, _mm256_load_pd(cj + 0)));
                _mm256_store_pd(cj + 4,  _mm256_fnmadd_pd(l1, u, _mm256_load_pd(cj + 4)));
                _mm256_store_pd(cj + 8,  _mm256_fnmadd_pd(l2, u, _mm256_load_pd(cj + 8)));
                _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        } else if (kb == 1) {
            const __m256d orig1 = _mm256_load_pd(ck + 4);
            const __m256d l1 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig1, m), vinv), m);
            const __m256d l2 = _mm256_mul_pd(_mm256_load_pd(ck + 8), vinv);
            const __m256d l3 = _mm256_mul_pd(_mm256_load_pd(ck + 12), vinv);
            const __m256d l4 = _mm256_mul_pd(_mm256_load_pd(ck + 16), vinv);
            _mm256_store_pd(ck + 4, _mm256_blendv_pd(orig1, l1, m));
            _mm256_store_pd(ck + 8, l2); _mm256_store_pd(ck + 12, l3); _mm256_store_pd(ck + 16, l4);
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 4,  _mm256_fnmadd_pd(l1, u, _mm256_load_pd(cj + 4)));
                _mm256_store_pd(cj + 8,  _mm256_fnmadd_pd(l2, u, _mm256_load_pd(cj + 8)));
                _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        } else if (kb == 2) {
            const __m256d orig2 = _mm256_load_pd(ck + 8);
            const __m256d l2 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig2, m), vinv), m);
            const __m256d l3 = _mm256_mul_pd(_mm256_load_pd(ck + 12), vinv);
            const __m256d l4 = _mm256_mul_pd(_mm256_load_pd(ck + 16), vinv);
            _mm256_store_pd(ck + 8, _mm256_blendv_pd(orig2, l2, m));
            _mm256_store_pd(ck + 12, l3); _mm256_store_pd(ck + 16, l4);
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 8,  _mm256_fnmadd_pd(l2, u, _mm256_load_pd(cj + 8)));
                _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        } else if (kb == 3) {
            const __m256d orig3 = _mm256_load_pd(ck + 12);
            const __m256d l3 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig3, m), vinv), m);
            const __m256d l4 = _mm256_mul_pd(_mm256_load_pd(ck + 16), vinv);
            _mm256_store_pd(ck + 12, _mm256_blendv_pd(orig3, l3, m));
            _mm256_store_pd(ck + 16, l4);
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 12, _mm256_fnmadd_pd(l3, u, _mm256_load_pd(cj + 12)));
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        } else {
            const __m256d orig4 = _mm256_load_pd(ck + 16);
            const __m256d l4 = _mm256_and_pd(_mm256_mul_pd(_mm256_and_pd(orig4, m), vinv), m);
            _mm256_store_pd(ck + 16, _mm256_blendv_pd(orig4, l4, m));
            for (int j = k + 1; j < n; ++j) {
                double* __restrict cj = col + j * 20;
                const __m256d u = _mm256_set1_pd(cj[k]);
                _mm256_store_pd(cj + 16, _mm256_fnmadd_pd(l4, u, _mm256_load_pd(cj + 16)));
            }
        }
    }
}

template <int N>
GMK_AVX2_FN inline void luSolveCol20_N_avx2(
    const double* __restrict W, const int* __restrict jpiv,
    const double* __restrict invd, double* __restrict b) noexcept {
    static_assert(N >= 17 && N <= 20, "N must be 17..20");
    for (int k = 0; k < N; ++k) if (jpiv[k] != k) std::swap(b[k], b[jpiv[k]]);
    alignas(32) double bt[20];
    __m256d v0, v1, v2, v3, v4;
    if constexpr (N == 20) {
        v0 = _mm256_loadu_pd(b + 0); v1 = _mm256_loadu_pd(b + 4);
        v2 = _mm256_loadu_pd(b + 8); v3 = _mm256_loadu_pd(b + 12); v4 = _mm256_loadu_pd(b + 16);
    } else {
        std::memset(bt, 0, sizeof(bt));
        std::memcpy(bt, b, sizeof(double) * N);
        v0 = _mm256_load_pd(bt + 0); v1 = _mm256_load_pd(bt + 4);
        v2 = _mm256_load_pd(bt + 8); v3 = _mm256_load_pd(bt + 12); v4 = _mm256_load_pd(bt + 16);
    }
    #define GMK_S1_F20(k) \
        if constexpr ((k) < N - 1) { \
            constexpr int kb = (k) >> 2, kr = (k) & 3; \
            constexpr int pm = (kr << 6) | (kr << 4) | (kr << 2) | kr; \
            const __m256d vbk = _mm256_permute4x64_pd((kb==0?v0:(kb==1?v1:(kb==2?v2:(kb==3?v3:v4)))), pm); \
            const double* __restrict c = W + (k) * 20; \
            if constexpr (kb == 0) { \
                if constexpr (kr < 3) v0 = _mm256_blend_pd(v0, _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0), (0xF << (kr + 1)) & 0xF); \
                v1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1); \
                v2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2); \
                v3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3); \
                v4 = _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4); \
            } else if constexpr (kb == 1) { \
                if constexpr (kr < 3) v1 = _mm256_blend_pd(v1, _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1), (0xF << (kr + 1)) & 0xF); \
                v2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2); \
                v3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3); \
                v4 = _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4); \
            } else if constexpr (kb == 2) { \
                if constexpr (kr < 3) v2 = _mm256_blend_pd(v2, _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2), (0xF << (kr + 1)) & 0xF); \
                v3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3); \
                v4 = _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4); \
            } else if constexpr (kb == 3) { \
                if constexpr (kr < 3) v3 = _mm256_blend_pd(v3, _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3), (0xF << (kr + 1)) & 0xF); \
                v4 = _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4); \
            } else { \
                if constexpr (kr < 3) v4 = _mm256_blend_pd(v4, _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4), (0xF << (kr + 1)) & 0xF); \
            } \
        }
    GMK_S1_F20(0)  GMK_S1_F20(1)  GMK_S1_F20(2)  GMK_S1_F20(3)  GMK_S1_F20(4)
    GMK_S1_F20(5)  GMK_S1_F20(6)  GMK_S1_F20(7)  GMK_S1_F20(8)  GMK_S1_F20(9)
    GMK_S1_F20(10) GMK_S1_F20(11) GMK_S1_F20(12) GMK_S1_F20(13) GMK_S1_F20(14)
    GMK_S1_F20(15) GMK_S1_F20(16) GMK_S1_F20(17) GMK_S1_F20(18)
    #undef GMK_S1_F20
    #define GMK_S1_B20(k) \
        if constexpr ((k) < N) { \
            constexpr int kb = (k) >> 2, kr = (k) & 3; \
            constexpr int pm = (kr << 6) | (kr << 4) | (kr << 2) | kr; \
            __m256d& vb = (kb==0?v0:(kb==1?v1:(kb==2?v2:(kb==3?v3:v4)))); \
            const __m256d vbk = _mm256_mul_pd(_mm256_permute4x64_pd(vb, pm), _mm256_set1_pd(invd[k])); \
            vb = _mm256_blend_pd(vb, vbk, (1 << kr)); \
            const double* __restrict c = W + (k) * 20; \
            if constexpr (kb == 4) { \
                if constexpr (kr > 0) v4 = _mm256_blend_pd(v4, _mm256_fnmadd_pd(_mm256_load_pd(c + 16), vbk, v4), (1 << kr) - 1); \
                v3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3); \
                v2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2); \
                v1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1); \
                v0 = _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0); \
            } else if constexpr (kb == 3) { \
                if constexpr (kr > 0) v3 = _mm256_blend_pd(v3, _mm256_fnmadd_pd(_mm256_load_pd(c + 12), vbk, v3), (1 << kr) - 1); \
                v2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2); \
                v1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1); \
                v0 = _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0); \
            } else if constexpr (kb == 2) { \
                if constexpr (kr > 0) v2 = _mm256_blend_pd(v2, _mm256_fnmadd_pd(_mm256_load_pd(c + 8), vbk, v2), (1 << kr) - 1); \
                v1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1); \
                v0 = _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0); \
            } else if constexpr (kb == 1) { \
                if constexpr (kr > 0) v1 = _mm256_blend_pd(v1, _mm256_fnmadd_pd(_mm256_load_pd(c + 4), vbk, v1), (1 << kr) - 1); \
                v0 = _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0); \
            } else { \
                if constexpr (kr > 0) v0 = _mm256_blend_pd(v0, _mm256_fnmadd_pd(_mm256_load_pd(c + 0), vbk, v0), (1 << kr) - 1); \
            } \
        }
    GMK_S1_B20(19) GMK_S1_B20(18) GMK_S1_B20(17) GMK_S1_B20(16) GMK_S1_B20(15)
    GMK_S1_B20(14) GMK_S1_B20(13) GMK_S1_B20(12) GMK_S1_B20(11) GMK_S1_B20(10)
    GMK_S1_B20(9)  GMK_S1_B20(8)  GMK_S1_B20(7)  GMK_S1_B20(6)  GMK_S1_B20(5)
    GMK_S1_B20(4)  GMK_S1_B20(3)  GMK_S1_B20(2)  GMK_S1_B20(1)  GMK_S1_B20(0)
    #undef GMK_S1_B20
    if constexpr (N == 20) {
        _mm256_storeu_pd(b + 0, v0); _mm256_storeu_pd(b + 4, v1);
        _mm256_storeu_pd(b + 8, v2); _mm256_storeu_pd(b + 12, v3); _mm256_storeu_pd(b + 16, v4);
    } else {
        _mm256_store_pd(bt + 0, v0); _mm256_store_pd(bt + 4, v1);
        _mm256_store_pd(bt + 8, v2); _mm256_store_pd(bt + 12, v3); _mm256_store_pd(bt + 16, v4);
        std::memcpy(b, bt, sizeof(double) * N);
    }
}

GMK_AVX2_FN inline void gemvT_col20_avx2(
    const double* __restrict KmT_s, const double* __restrict x, int n, double* __restrict y) noexcept {
    __m256d s0 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 0),  _mm256_set1_pd(x[0]));
    __m256d s1 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 4),  _mm256_set1_pd(x[0]));
    __m256d s2 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 8),  _mm256_set1_pd(x[0]));
    __m256d s3 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 12), _mm256_set1_pd(x[0]));
    __m256d s4 = _mm256_mul_pd(_mm256_load_pd(KmT_s + 16), _mm256_set1_pd(x[0]));
    for (int j = 1; j < n; ++j) {
        const __m256d xj = _mm256_set1_pd(x[j]);
        const double* __restrict r = KmT_s + j * 20;
        s0 = _mm256_fmadd_pd(_mm256_load_pd(r + 0),  xj, s0);
        s1 = _mm256_fmadd_pd(_mm256_load_pd(r + 4),  xj, s1);
        s2 = _mm256_fmadd_pd(_mm256_load_pd(r + 8),  xj, s2);
        s3 = _mm256_fmadd_pd(_mm256_load_pd(r + 12), xj, s3);
        s4 = _mm256_fmadd_pd(_mm256_load_pd(r + 16), xj, s4);
    }
    alignas(32) double t[20];
    _mm256_store_pd(t + 0,  s0);
    _mm256_store_pd(t + 4,  s1);
    _mm256_store_pd(t + 8,  s2);
    _mm256_store_pd(t + 12, s3);
    _mm256_store_pd(t + 16, s4);
    std::memcpy(y, t, sizeof(double) * size_t(n));
}
#endif

GMK_AVX2_FN inline void stereoPinAvx2(
    const double* __restrict pPU, const double* __restrict pPu, const double* __restrict pPdc,
    const double* __restrict sL, const double* __restrict sR, double uL, double uR,
    double* __restrict pinL, double* __restrict pinR, int nv, int ns) noexcept {
    const __m128d u2 = _mm_set_pd(uR, uL);
    const __m256d u4 = _mm256_insertf128_pd(_mm256_castpd128_pd256(u2), u2, 1);
    alignas(32) __m256d sp[32];
    for (int j = 0; j < ns; ++j) {
        __m128d sj = _mm_set_pd(sR[j], sL[j]);
        sp[j] = _mm256_insertf128_pd(_mm256_castpd128_pd256(sj), sj, 1);
    }
    int q = 0;
    for (; q + 2 <= nv; q += 2) {
        __m256d pu4 = _mm256_insertf128_pd(_mm256_castpd128_pd256(_mm_loaddup_pd(pPu + q)), _mm_loaddup_pd(pPu + q + 1), 1);
        __m256d dc4 = _mm256_insertf128_pd(_mm256_castpd128_pd256(_mm_loaddup_pd(pPdc + q)), _mm_loaddup_pd(pPdc + q + 1), 1);
        __m256d acc = _mm256_fmadd_pd(pu4, u4, dc4);
        const double* __restrict r0 = pPU + (size_t)q * ns;
        const double* __restrict r1 = r0 + ns;
        for (int j = 0; j < ns; ++j) {
            __m256d w = _mm256_insertf128_pd(_mm256_castpd128_pd256(_mm_loaddup_pd(r0 + j)), _mm_loaddup_pd(r1 + j), 1);
            acc = _mm256_fmadd_pd(w, sp[j], acc);
        }
        alignas(32) double t[4]; _mm256_store_pd(t, acc);
        pinL[q] = t[0]; pinR[q] = t[1]; pinL[q + 1] = t[2]; pinR[q + 1] = t[3];
    }
    for (; q < nv; ++q) {
        __m128d acc = _mm_fmadd_pd(_mm_loaddup_pd(pPu + q), u2, _mm_loaddup_pd(pPdc + q));
        const double* __restrict r0 = pPU + (size_t)q * ns;
        for (int j = 0; j < ns; ++j) acc = _mm_fmadd_pd(_mm_loaddup_pd(r0 + j), _mm256_castpd256_pd128(sp[j]), acc);
        alignas(16) double t[2]; _mm_store_pd(t, acc);
        pinL[q] = t[0]; pinR[q] = t[1];
    }
}

GMK_AVX2_FN inline void stereoOutStateAvx2(
    double Du, double Ddc, const double* __restrict pDU, const double* __restrict pDN,
    const double* __restrict pSU, const double* __restrict pSN,
    const double* __restrict pSu, const double* __restrict pSdc,
    const double* __restrict sL, const double* __restrict sR,
    const double* __restrict cL, const double* __restrict cR,
    double uL, double uR, double& yL, double& yR,
    double* __restrict s2L, double* __restrict s2R, int nv, int ns) noexcept {
    const __m128d u2 = _mm_set_pd(uR, uL);
    const __m256d u4 = _mm256_insertf128_pd(_mm256_castpd128_pd256(u2), u2, 1);
    alignas(32) __m256d sp[32], cp[16];
    for (int j = 0; j < ns; ++j) {
        __m128d sj = _mm_set_pd(sR[j], sL[j]);
        sp[j] = _mm256_insertf128_pd(_mm256_castpd128_pd256(sj), sj, 1);
    }
    for (int q = 0; q < nv; ++q) {
        __m128d cq = _mm_set_pd(cR[q], cL[q]);
        cp[q] = _mm256_insertf128_pd(_mm256_castpd128_pd256(cq), cq, 1);
    }
    __m128d y2 = _mm_fmadd_pd(_mm_set1_pd(Du), u2, _mm_set1_pd(Ddc));
    for (int j = 0; j < ns; ++j) y2 = _mm_fmadd_pd(_mm_loaddup_pd(pDU + j), _mm256_castpd256_pd128(sp[j]), y2);
    for (int q = 0; q < nv; ++q) y2 = _mm_fnmadd_pd(_mm_loaddup_pd(pDN + q), _mm256_castpd256_pd128(cp[q]), y2);
    alignas(16) double yt[2]; _mm_store_pd(yt, y2);
    yL = yt[0]; yR = yt[1];

    int i = 0;
    for (; i + 2 <= ns; i += 2) {
        __m256d su4 = _mm256_insertf128_pd(_mm256_castpd128_pd256(_mm_loaddup_pd(pSu + i)), _mm_loaddup_pd(pSu + i + 1), 1);
        __m256d dc4 = _mm256_insertf128_pd(_mm256_castpd128_pd256(_mm_loaddup_pd(pSdc + i)), _mm_loaddup_pd(pSdc + i + 1), 1);
        __m256d acc = _mm256_fmadd_pd(su4, u4, dc4);
        const double* __restrict rS0 = pSU + (size_t)i * ns;
        const double* __restrict rS1 = rS0 + ns;
        for (int j = 0; j < ns; ++j) {
            __m256d w = _mm256_insertf128_pd(_mm256_castpd128_pd256(_mm_loaddup_pd(rS0 + j)), _mm_loaddup_pd(rS1 + j), 1);
            acc = _mm256_fmadd_pd(w, sp[j], acc);
        }
        const double* __restrict rN0 = pSN + (size_t)i * nv;
        const double* __restrict rN1 = rN0 + nv;
        for (int q = 0; q < nv; ++q) {
            __m256d w = _mm256_insertf128_pd(_mm256_castpd128_pd256(_mm_loaddup_pd(rN0 + q)), _mm_loaddup_pd(rN1 + q), 1);
            acc = _mm256_fnmadd_pd(w, cp[q], acc);
        }
        alignas(32) double t[4]; _mm256_store_pd(t, acc);
        s2L[i] = t[0]; s2R[i] = t[1]; s2L[i + 1] = t[2]; s2R[i + 1] = t[3];
    }
    for (; i < ns; ++i) {
        __m128d acc = _mm_fmadd_pd(_mm_loaddup_pd(pSu + i), u2, _mm_loaddup_pd(pSdc + i));
        const double* __restrict rS0 = pSU + (size_t)i * ns;
        for (int j = 0; j < ns; ++j) acc = _mm_fmadd_pd(_mm_loaddup_pd(rS0 + j), _mm256_castpd256_pd128(sp[j]), acc);
        const double* __restrict rN0 = pSN + (size_t)i * nv;
        for (int q = 0; q < nv; ++q) acc = _mm_fnmadd_pd(_mm_loaddup_pd(rN0 + q), _mm256_castpd256_pd128(cp[q]), acc);
        alignas(16) double t[2]; _mm_store_pd(t, acc);
        s2L[i] = t[0]; s2R[i] = t[1];
    }
}
GMK_AVX2_FN inline void storeTailAvx2(double* dst, __m256d v, int rem) noexcept {
    if (rem >= 4) _mm256_storeu_pd(dst, v);
    else if (rem > 0) { alignas(32) double t[4]; _mm256_store_pd(t, v); for (int k = 0; k < rem; ++k) dst[k] = t[k]; }
}
GMK_AVX2_FN inline void stereoPinColAvx2(
    const double* __restrict pPUT, const double* __restrict pPuP, const double* __restrict pPdcP,
    const double* __restrict sL, const double* __restrict sR, double uL, double uR,
    double* __restrict pinL, double* __restrict pinR, int nv, int ns) noexcept {
    const __m256d uLv = _mm256_set1_pd(uL);
    const __m256d uRv = _mm256_set1_pd(uR);
    if (nv <= 4) {
        __m256d pu = _mm256_load_pd(pPuP), dc = _mm256_load_pd(pPdcP);
        __m256d aL = _mm256_fmadd_pd(pu, uLv, dc), aR = _mm256_fmadd_pd(pu, uRv, dc);
        for (int j = 0; j < ns; ++j) {
            const __m256d w = _mm256_load_pd(pPUT + (size_t)j * 16);
            aL = _mm256_fmadd_pd(w, _mm256_set1_pd(sL[j]), aL);
            aR = _mm256_fmadd_pd(w, _mm256_set1_pd(sR[j]), aR);
        }
        storeTailAvx2(pinL, aL, nv); storeTailAvx2(pinR, aR, nv);
    } else if (nv <= 8) {
        __m256d aL0 = _mm256_fmadd_pd(_mm256_load_pd(pPuP), uLv, _mm256_load_pd(pPdcP));
        __m256d aR0 = _mm256_fmadd_pd(_mm256_load_pd(pPuP), uRv, _mm256_load_pd(pPdcP));
        __m256d aL1 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 4), uLv, _mm256_load_pd(pPdcP + 4));
        __m256d aR1 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 4), uRv, _mm256_load_pd(pPdcP + 4));
        for (int j = 0; j < ns; ++j) {
            const double* __restrict c = pPUT + (size_t)j * 16;
            const __m256d sl = _mm256_set1_pd(sL[j]), sr = _mm256_set1_pd(sR[j]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4);
            aL0 = _mm256_fmadd_pd(w0, sl, aL0); aR0 = _mm256_fmadd_pd(w0, sr, aR0);
            aL1 = _mm256_fmadd_pd(w1, sl, aL1); aR1 = _mm256_fmadd_pd(w1, sr, aR1);
        }
        _mm256_storeu_pd(pinL, aL0); _mm256_storeu_pd(pinR, aR0);
        storeTailAvx2(pinL + 4, aL1, nv - 4); storeTailAvx2(pinR + 4, aR1, nv - 4);
    } else if (nv <= 12) {
        __m256d aL0 = _mm256_fmadd_pd(_mm256_load_pd(pPuP), uLv, _mm256_load_pd(pPdcP));
        __m256d aR0 = _mm256_fmadd_pd(_mm256_load_pd(pPuP), uRv, _mm256_load_pd(pPdcP));
        __m256d aL1 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 4), uLv, _mm256_load_pd(pPdcP + 4));
        __m256d aR1 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 4), uRv, _mm256_load_pd(pPdcP + 4));
        __m256d aL2 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 8), uLv, _mm256_load_pd(pPdcP + 8));
        __m256d aR2 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 8), uRv, _mm256_load_pd(pPdcP + 8));
        for (int j = 0; j < ns; ++j) {
            const double* __restrict c = pPUT + (size_t)j * 16;
            const __m256d sl = _mm256_set1_pd(sL[j]), sr = _mm256_set1_pd(sR[j]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4), w2 = _mm256_load_pd(c + 8);
            aL0 = _mm256_fmadd_pd(w0, sl, aL0); aR0 = _mm256_fmadd_pd(w0, sr, aR0);
            aL1 = _mm256_fmadd_pd(w1, sl, aL1); aR1 = _mm256_fmadd_pd(w1, sr, aR1);
            aL2 = _mm256_fmadd_pd(w2, sl, aL2); aR2 = _mm256_fmadd_pd(w2, sr, aR2);
        }
        _mm256_storeu_pd(pinL, aL0); _mm256_storeu_pd(pinR, aR0);
        _mm256_storeu_pd(pinL + 4, aL1); _mm256_storeu_pd(pinR + 4, aR1);
        storeTailAvx2(pinL + 8, aL2, nv - 8); storeTailAvx2(pinR + 8, aR2, nv - 8);
    } else {
        __m256d aL0 = _mm256_fmadd_pd(_mm256_load_pd(pPuP), uLv, _mm256_load_pd(pPdcP));
        __m256d aR0 = _mm256_fmadd_pd(_mm256_load_pd(pPuP), uRv, _mm256_load_pd(pPdcP));
        __m256d aL1 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 4), uLv, _mm256_load_pd(pPdcP + 4));
        __m256d aR1 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 4), uRv, _mm256_load_pd(pPdcP + 4));
        __m256d aL2 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 8), uLv, _mm256_load_pd(pPdcP + 8));
        __m256d aR2 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 8), uRv, _mm256_load_pd(pPdcP + 8));
        __m256d aL3 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 12), uLv, _mm256_load_pd(pPdcP + 12));
        __m256d aR3 = _mm256_fmadd_pd(_mm256_load_pd(pPuP + 12), uRv, _mm256_load_pd(pPdcP + 12));
        for (int j = 0; j < ns; ++j) {
            const double* __restrict c = pPUT + (size_t)j * 16;
            const __m256d sl = _mm256_set1_pd(sL[j]), sr = _mm256_set1_pd(sR[j]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4);
            const __m256d w2 = _mm256_load_pd(c + 8), w3 = _mm256_load_pd(c + 12);
            aL0 = _mm256_fmadd_pd(w0, sl, aL0); aR0 = _mm256_fmadd_pd(w0, sr, aR0);
            aL1 = _mm256_fmadd_pd(w1, sl, aL1); aR1 = _mm256_fmadd_pd(w1, sr, aR1);
            aL2 = _mm256_fmadd_pd(w2, sl, aL2); aR2 = _mm256_fmadd_pd(w2, sr, aR2);
            aL3 = _mm256_fmadd_pd(w3, sl, aL3); aR3 = _mm256_fmadd_pd(w3, sr, aR3);
        }
        _mm256_storeu_pd(pinL, aL0); _mm256_storeu_pd(pinR, aR0);
        _mm256_storeu_pd(pinL + 4, aL1); _mm256_storeu_pd(pinR + 4, aR1);
        _mm256_storeu_pd(pinL + 8, aL2); _mm256_storeu_pd(pinR + 8, aR2);
        storeTailAvx2(pinL + 12, aL3, nv - 12); storeTailAvx2(pinR + 12, aR3, nv - 12);
    }
}
GMK_AVX2_FN inline void stereoOutStateColAvx2(
    double Du, double Ddc, const double* __restrict pDU, const double* __restrict pDN,
    const double* __restrict pSUT, const double* __restrict pSNT,
    const double* __restrict pSuP, const double* __restrict pSdcP,
    const double* __restrict sL, const double* __restrict sR,
    const double* __restrict cL, const double* __restrict cR,
    double uL, double uR, double& yL, double& yR,
    double* __restrict s2L, double* __restrict s2R, int nv, int ns) noexcept {
    __m256d yLv = _mm256_setzero_pd(), yRv = _mm256_setzero_pd();
    int j = 0;
    for (; j + 4 <= ns; j += 4) {
        const __m256d w = _mm256_loadu_pd(pDU + j);
        yLv = _mm256_fmadd_pd(w, _mm256_loadu_pd(sL + j), yLv);
        yRv = _mm256_fmadd_pd(w, _mm256_loadu_pd(sR + j), yRv);
    }
    alignas(32) double bL[4], bR[4];
    _mm256_store_pd(bL, yLv); _mm256_store_pd(bR, yRv);
    double oyL = Du * uL + Ddc + (bL[0] + bL[1]) + (bL[2] + bL[3]);
    double oyR = Du * uR + Ddc + (bR[0] + bR[1]) + (bR[2] + bR[3]);
    for (; j < ns; ++j) { oyL += pDU[j] * sL[j]; oyR += pDU[j] * sR[j]; }
    for (int q = 0; q < nv; ++q) { oyL -= pDN[q] * cL[q]; oyR -= pDN[q] * cR[q]; }
    yL = oyL; yR = oyR;

    const __m256d uLv = _mm256_set1_pd(uL);
    const __m256d uRv = _mm256_set1_pd(uR);
    int i = 0;
    for (; i + 16 <= ns; i += 16) {
        __m256d aL0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i),      uLv, _mm256_load_pd(pSdcP + i));
        __m256d aR0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i),      uRv, _mm256_load_pd(pSdcP + i));
        __m256d aL1 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 4),  uLv, _mm256_load_pd(pSdcP + i + 4));
        __m256d aR1 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 4),  uRv, _mm256_load_pd(pSdcP + i + 4));
        __m256d aL2 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 8),  uLv, _mm256_load_pd(pSdcP + i + 8));
        __m256d aR2 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 8),  uRv, _mm256_load_pd(pSdcP + i + 8));
        __m256d aL3 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 12), uLv, _mm256_load_pd(pSdcP + i + 12));
        __m256d aR3 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 12), uRv, _mm256_load_pd(pSdcP + i + 12));
        for (int k = 0; k < ns; ++k) {
            const double* __restrict c = pSUT + (size_t)k * 32 + i;
            const __m256d sl = _mm256_set1_pd(sL[k]), sr = _mm256_set1_pd(sR[k]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4);
            const __m256d w2 = _mm256_load_pd(c + 8), w3 = _mm256_load_pd(c + 12);
            aL0 = _mm256_fmadd_pd(w0, sl, aL0); aR0 = _mm256_fmadd_pd(w0, sr, aR0);
            aL1 = _mm256_fmadd_pd(w1, sl, aL1); aR1 = _mm256_fmadd_pd(w1, sr, aR1);
            aL2 = _mm256_fmadd_pd(w2, sl, aL2); aR2 = _mm256_fmadd_pd(w2, sr, aR2);
            aL3 = _mm256_fmadd_pd(w3, sl, aL3); aR3 = _mm256_fmadd_pd(w3, sr, aR3);
        }
        for (int q = 0; q < nv; ++q) {
            const double* __restrict c = pSNT + (size_t)q * 32 + i;
            const __m256d cl = _mm256_set1_pd(cL[q]), cr = _mm256_set1_pd(cR[q]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4);
            const __m256d w2 = _mm256_load_pd(c + 8), w3 = _mm256_load_pd(c + 12);
            aL0 = _mm256_fnmadd_pd(w0, cl, aL0); aR0 = _mm256_fnmadd_pd(w0, cr, aR0);
            aL1 = _mm256_fnmadd_pd(w1, cl, aL1); aR1 = _mm256_fnmadd_pd(w1, cr, aR1);
            aL2 = _mm256_fnmadd_pd(w2, cl, aL2); aR2 = _mm256_fnmadd_pd(w2, cr, aR2);
            aL3 = _mm256_fnmadd_pd(w3, cl, aL3); aR3 = _mm256_fnmadd_pd(w3, cr, aR3);
        }
        _mm256_storeu_pd(s2L + i, aL0);      _mm256_storeu_pd(s2R + i, aR0);
        _mm256_storeu_pd(s2L + i + 4, aL1);  _mm256_storeu_pd(s2R + i + 4, aR1);
        _mm256_storeu_pd(s2L + i + 8, aL2);  _mm256_storeu_pd(s2R + i + 8, aR2);
        _mm256_storeu_pd(s2L + i + 12, aL3); _mm256_storeu_pd(s2R + i + 12, aR3);
    }
    const int rem = ns - i;
    if (rem > 12) {
        __m256d aL0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i),      uLv, _mm256_load_pd(pSdcP + i));
        __m256d aR0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i),      uRv, _mm256_load_pd(pSdcP + i));
        __m256d aL1 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 4),  uLv, _mm256_load_pd(pSdcP + i + 4));
        __m256d aR1 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 4),  uRv, _mm256_load_pd(pSdcP + i + 4));
        __m256d aL2 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 8),  uLv, _mm256_load_pd(pSdcP + i + 8));
        __m256d aR2 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 8),  uRv, _mm256_load_pd(pSdcP + i + 8));
        __m256d aL3 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 12), uLv, _mm256_load_pd(pSdcP + i + 12));
        __m256d aR3 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 12), uRv, _mm256_load_pd(pSdcP + i + 12));
        for (int k = 0; k < ns; ++k) {
            const double* __restrict c = pSUT + (size_t)k * 32 + i;
            const __m256d sl = _mm256_set1_pd(sL[k]), sr = _mm256_set1_pd(sR[k]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4);
            const __m256d w2 = _mm256_load_pd(c + 8), w3 = _mm256_load_pd(c + 12);
            aL0 = _mm256_fmadd_pd(w0, sl, aL0); aR0 = _mm256_fmadd_pd(w0, sr, aR0);
            aL1 = _mm256_fmadd_pd(w1, sl, aL1); aR1 = _mm256_fmadd_pd(w1, sr, aR1);
            aL2 = _mm256_fmadd_pd(w2, sl, aL2); aR2 = _mm256_fmadd_pd(w2, sr, aR2);
            aL3 = _mm256_fmadd_pd(w3, sl, aL3); aR3 = _mm256_fmadd_pd(w3, sr, aR3);
        }
        for (int q = 0; q < nv; ++q) {
            const double* __restrict c = pSNT + (size_t)q * 32 + i;
            const __m256d cl = _mm256_set1_pd(cL[q]), cr = _mm256_set1_pd(cR[q]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4);
            const __m256d w2 = _mm256_load_pd(c + 8), w3 = _mm256_load_pd(c + 12);
            aL0 = _mm256_fnmadd_pd(w0, cl, aL0); aR0 = _mm256_fnmadd_pd(w0, cr, aR0);
            aL1 = _mm256_fnmadd_pd(w1, cl, aL1); aR1 = _mm256_fnmadd_pd(w1, cr, aR1);
            aL2 = _mm256_fnmadd_pd(w2, cl, aL2); aR2 = _mm256_fnmadd_pd(w2, cr, aR2);
            aL3 = _mm256_fnmadd_pd(w3, cl, aL3); aR3 = _mm256_fnmadd_pd(w3, cr, aR3);
        }
        _mm256_storeu_pd(s2L + i, aL0);     _mm256_storeu_pd(s2R + i, aR0);
        _mm256_storeu_pd(s2L + i + 4, aL1); _mm256_storeu_pd(s2R + i + 4, aR1);
        _mm256_storeu_pd(s2L + i + 8, aL2); _mm256_storeu_pd(s2R + i + 8, aR2);
        storeTailAvx2(s2L + i + 12, aL3, rem - 12); storeTailAvx2(s2R + i + 12, aR3, rem - 12);
    } else if (rem > 8) {
        __m256d aL0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i),     uLv, _mm256_load_pd(pSdcP + i));
        __m256d aR0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i),     uRv, _mm256_load_pd(pSdcP + i));
        __m256d aL1 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 4), uLv, _mm256_load_pd(pSdcP + i + 4));
        __m256d aR1 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 4), uRv, _mm256_load_pd(pSdcP + i + 4));
        __m256d aL2 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 8), uLv, _mm256_load_pd(pSdcP + i + 8));
        __m256d aR2 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 8), uRv, _mm256_load_pd(pSdcP + i + 8));
        for (int k = 0; k < ns; ++k) {
            const double* __restrict c = pSUT + (size_t)k * 32 + i;
            const __m256d sl = _mm256_set1_pd(sL[k]), sr = _mm256_set1_pd(sR[k]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4), w2 = _mm256_load_pd(c + 8);
            aL0 = _mm256_fmadd_pd(w0, sl, aL0); aR0 = _mm256_fmadd_pd(w0, sr, aR0);
            aL1 = _mm256_fmadd_pd(w1, sl, aL1); aR1 = _mm256_fmadd_pd(w1, sr, aR1);
            aL2 = _mm256_fmadd_pd(w2, sl, aL2); aR2 = _mm256_fmadd_pd(w2, sr, aR2);
        }
        for (int q = 0; q < nv; ++q) {
            const double* __restrict c = pSNT + (size_t)q * 32 + i;
            const __m256d cl = _mm256_set1_pd(cL[q]), cr = _mm256_set1_pd(cR[q]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4), w2 = _mm256_load_pd(c + 8);
            aL0 = _mm256_fnmadd_pd(w0, cl, aL0); aR0 = _mm256_fnmadd_pd(w0, cr, aR0);
            aL1 = _mm256_fnmadd_pd(w1, cl, aL1); aR1 = _mm256_fnmadd_pd(w1, cr, aR1);
            aL2 = _mm256_fnmadd_pd(w2, cl, aL2); aR2 = _mm256_fnmadd_pd(w2, cr, aR2);
        }
        _mm256_storeu_pd(s2L + i, aL0);     _mm256_storeu_pd(s2R + i, aR0);
        _mm256_storeu_pd(s2L + i + 4, aL1); _mm256_storeu_pd(s2R + i + 4, aR1);
        storeTailAvx2(s2L + i + 8, aL2, rem - 8); storeTailAvx2(s2R + i + 8, aR2, rem - 8);
    } else if (rem > 4) {
        __m256d aL0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i),     uLv, _mm256_load_pd(pSdcP + i));
        __m256d aR0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i),     uRv, _mm256_load_pd(pSdcP + i));
        __m256d aL1 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 4), uLv, _mm256_load_pd(pSdcP + i + 4));
        __m256d aR1 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i + 4), uRv, _mm256_load_pd(pSdcP + i + 4));
        for (int k = 0; k < ns; ++k) {
            const double* __restrict c = pSUT + (size_t)k * 32 + i;
            const __m256d sl = _mm256_set1_pd(sL[k]), sr = _mm256_set1_pd(sR[k]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4);
            aL0 = _mm256_fmadd_pd(w0, sl, aL0); aR0 = _mm256_fmadd_pd(w0, sr, aR0);
            aL1 = _mm256_fmadd_pd(w1, sl, aL1); aR1 = _mm256_fmadd_pd(w1, sr, aR1);
        }
        for (int q = 0; q < nv; ++q) {
            const double* __restrict c = pSNT + (size_t)q * 32 + i;
            const __m256d cl = _mm256_set1_pd(cL[q]), cr = _mm256_set1_pd(cR[q]);
            const __m256d w0 = _mm256_load_pd(c), w1 = _mm256_load_pd(c + 4);
            aL0 = _mm256_fnmadd_pd(w0, cl, aL0); aR0 = _mm256_fnmadd_pd(w0, cr, aR0);
            aL1 = _mm256_fnmadd_pd(w1, cl, aL1); aR1 = _mm256_fnmadd_pd(w1, cr, aR1);
        }
        _mm256_storeu_pd(s2L + i, aL0); _mm256_storeu_pd(s2R + i, aR0);
        storeTailAvx2(s2L + i + 4, aL1, rem - 4); storeTailAvx2(s2R + i + 4, aR1, rem - 4);
    } else if (rem > 0) {
        __m256d aL0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i), uLv, _mm256_load_pd(pSdcP + i));
        __m256d aR0 = _mm256_fmadd_pd(_mm256_load_pd(pSuP + i), uRv, _mm256_load_pd(pSdcP + i));
        for (int k = 0; k < ns; ++k) {
            const __m256d w0 = _mm256_load_pd(pSUT + (size_t)k * 32 + i);
            aL0 = _mm256_fmadd_pd(w0, _mm256_set1_pd(sL[k]), aL0);
            aR0 = _mm256_fmadd_pd(w0, _mm256_set1_pd(sR[k]), aR0);
        }
        for (int q = 0; q < nv; ++q) {
            const __m256d w0 = _mm256_load_pd(pSNT + (size_t)q * 32 + i);
            aL0 = _mm256_fnmadd_pd(w0, _mm256_set1_pd(cL[q]), aL0);
            aR0 = _mm256_fnmadd_pd(w0, _mm256_set1_pd(cR[q]), aR0);
        }
        storeTailAvx2(s2L + i, aL0, rem); storeTailAvx2(s2R + i, aR0, rem);
    }
}
#endif

inline void gemv(const double* A, int rows, int cols, const double* x, double* y, bool useAvx2) noexcept {
#ifdef GMK_X64_AVX2
    if (useAvx2 && cols >= 8 && rows >= 4) { gemvAvx2(A, rows, cols, x, y); return; }
#elif defined(GMK_ARM64_NEON)
    (void)useAvx2;
    gemvNeon(A, rows, cols, x, y);
    return;
#else
    (void)useAvx2;
#endif
    for (int i = 0; i < rows; ++i) y[i] = dot(A + (size_t)i * cols, x, cols);
}

// RT-safe second-order section (Direct Form II Transposed) cascade for LTI partitioned stages.
struct BiquadSec { double b0 = 1.0, b1 = 0.0, b2 = 0.0, a1 = 0.0, a2 = 0.0; };

class BiquadCascade {
public:
    void prepare(const std::vector<BiquadSec>& sections, double g = 1.0) {
        secs = sections;
        gain = g;
        z1.assign(secs.size(), 0.0);
        z2.assign(secs.size(), 0.0);
    }
    void reset() noexcept {
        std::fill(z1.begin(), z1.end(), 0.0);
        std::fill(z2.begin(), z2.end(), 0.0);
    }
    double processSample(double x) noexcept {
        double y = x * gain;
        const size_t n = secs.size();
        for (size_t i = 0; i < n; ++i) {
            const auto& s = secs[i];
            const double out = s.b0 * y + z1[i];
            z1[i] = s.b1 * y - s.a1 * out + z2[i];
            z2[i] = s.b2 * y - s.a2 * out;
            y = out;
        }
        return y;
    }
    bool empty() const noexcept { return secs.empty(); }
private:
    std::vector<BiquadSec> secs;
    std::vector<double> z1, z2;
    double gain = 1.0;
};

// Data of the stereo tube solver: a stage of exactly two equal-kind tubes, 2 pentodes or 2 triodes, with the GG grid law.
// Lanes of every [4]: L.tube0, L.tube1, R.tube0, R.tube1. Plain arrays, so one object serves every instruction set.
struct TubePair {
    static constexpr int kMaxNs = 15;
    alignas(32) double Kd[3][3][4], Ko[3][3][4];                                     // Km split: own tube, other tube of the same channel
    alignas(32) double imu[4], ex[4], ikg1[4], ikg2[4], kp[4], ikp[4], kvb[4], ikvb[4], gg[4], xi[4], cg[4], icg[4], w[3][4];
    alignas(32) double v0[3][4], v1[3][4], v2[3][4], cur[3][4];                      // last three solutions, last currents
    alignas(32) double q0[3][4], q1[3][4], q2[3][4], Js[3][3][4];                    // port sources of the same samples, last device slopes
    alignas(32) double Pc[(kMaxNs + 2) * 8], Sc[(kMaxNs + 8) * 16];                  // columns: s.., u, 1 -> port sources | s.., i.., u, 1 -> [s' ; y]
    int np = 0, ns = 0, rv = 0, hot = 0, hist = 0; bool on = false, lin = false;
    unsigned genL = 0, genR = 0, matL = 0, matR = 0; const void* peer = nullptr;
    long iters = 0, fb = 0; int maxit = 0;

    void setup(const std::vector<Dev>& dev, const std::vector<double>& curv, int nv) noexcept {
        on = lin = false; peer = nullptr;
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
    int prow(int q) const noexcept { return 2 * (q % np) + q / np; }                  // port q -> row (t0 p0, t1 p0, t0 p1, t1 p1, ..)
    void setMats(int ns_, const double* Km, const double* Pu, const double* Pdc, const double* PU, double Du, double Ddc, const double* DU, const double* DN,
                 const double* Su, const double* Sdc, const double* SU, const double* SN) noexcept {
        const int nv = 2 * np; ns = ns_; lin = ns >= 1 && ns <= kMaxNs; if (!lin) return;
        for (int i = 0; i < np; ++i) for (int j = 0; j < np; ++j) for (int l = 0; l < 4; ++l) { const int a = l & 1, b = a ^ 1;
            Kd[i][j][l] = Km[(a * np + i) * nv + a * np + j]; Ko[i][j][l] = Km[(a * np + i) * nv + b * np + j]; }
        rv = (ns + 4) / 4; const int R = 4 * rv;
        std::memset(Pc, 0, sizeof Pc); std::memset(Sc, 0, sizeof Sc);
        for (int q = 0; q < nv; ++q) { const int r = prow(q); for (int j = 0; j < ns; ++j) Pc[j * 8 + r] = PU[q * ns + j]; Pc[ns * 8 + r] = Pu[q]; Pc[(ns + 1) * 8 + r] = Pdc[q]; }
        for (int i = 0; i < ns; ++i) {
            for (int j = 0; j < ns; ++j) Sc[j * R + i] = SU[i * ns + j];
            for (int q = 0; q < nv; ++q) Sc[(ns + prow(q)) * R + i] = -SN[i * nv + q];
            Sc[(ns + nv) * R + i] = Su[i]; Sc[(ns + nv + 1) * R + i] = Sdc[i];
        }
        for (int j = 0; j < ns; ++j) Sc[j * R + ns] = DU[j];
        for (int q = 0; q < nv; ++q) Sc[(ns + prow(q)) * R + ns] = -DN[q];
        Sc[(ns + nv) * R + ns] = Du; Sc[(ns + nv + 1) * R + ns] = Ddc;
    }
    void seed(const double* vL, const double* vR) noexcept {
        for (int p = 0; p < np; ++p) { v0[p][0] = vL[p]; v0[p][1] = vL[np + p]; v0[p][2] = vR[p]; v0[p][3] = vR[np + p]; for (int l = 0; l < 4; ++l) v1[p][l] = v2[p][l] = v0[p][l]; }
        hist = hot = 0;
    }
    void lastV(double* L, double* R) const noexcept { for (int p = 0; p < np; ++p) { L[p] = v0[p][0]; L[np + p] = v0[p][1]; R[p] = v0[p][2]; R[np + p] = v0[p][3]; } }
};
struct TubeIO { const double *sL, *sR; double uL, uR; double *s2L, *s2R; double yL, yR; bool okL, okR; };   // one step: in | out
#ifndef GMK_TK_TOL
#define GMK_TK_TOL 1e-4       // curvature x dv^2 (V) left after the last Newton step; the currents come from that step, so KCL stays exact
#endif
#ifndef GMK_TK_MAXIT
#define GMK_TK_MAXIT 24       // hard bound per sample; 13 was the most seen on 13 circuits up to +6 dBFS. Above it the scalar solver takes the sample
#endif

} // namespace gmkdk
// The kernel needs the headers of google/highway on the include path (`gmk.py highway fetch`; dk emit copies them next to this file). Without them, or with
// -DGMK_TK_OFF, every circuit runs on the scalar solver: same solution, more CPU. The instruction set is chosen at run time from the kit's own CPU check.
#if !defined(GMK_TK_OFF) && defined(__has_include) && (defined(GMK_X64_AVX2) || defined(GMK_ARM64_NEON))
#if __has_include(<hwy/highway.h>)
#ifdef HWY_HIGHWAY_INCLUDED
#error "include gmk_dk_runtime.h before hwy/highway.h"
#endif
#ifndef HWY_HEADER_ONLY
#define HWY_HEADER_ONLY
#endif
#ifndef HWY_DISABLED_TARGETS
#define HWY_DISABLED_TARGETS (HWY_AVX3 | HWY_AVX3_DL | HWY_AVX3_ZEN4 | HWY_AVX3_SPR | HWY_AVX10_2 | HWY_SSSE3 | HWY_SSE4)
#endif
#include "hwy/detect_targets.h"
#define GMK_TK_PASS
#if defined(GMK_X64_AVX2) && (HWY_TARGETS & HWY_AVX2) && HWY_STATIC_TARGET != HWY_AVX2
#define GMK_TK_AVX2 1
#undef HWY_TARGET
#define HWY_TARGET HWY_AVX2
#include "gmk_dk_runtime.h"
#define HWY_TARGET_TOGGLE                                                 // Highway re-reads its per-target headers when this macro flips (foreach_target.h does the same)
#endif
#undef HWY_TARGET
#define HWY_TARGET HWY_STATIC_TARGET
#include "gmk_dk_runtime.h"
#undef GMK_TK_PASS
#define GMK_TK_ON 1
#endif
#endif
namespace gmkdk {
#ifdef GMK_TK_ON
inline bool tubeRun(TubePair& K, TubeIO& x, bool avx2) noexcept {
#ifdef GMK_TK_AVX2
    if (avx2) return N_AVX2::tubeStepT(K, x);
#endif
    (void)avx2; return HWY_NAMESPACE::tubeStepT(K, x);
}
#endif

// Newton step of 9..16 ports for stages made only of diodes without breakdown (kind 0), JFETs (3) and BJTs with NKF 0.5 (1), AVX2 + FMA. Any other circuit, CPU or build keeps solvePorts().
// Members: 03c_vec_newton.h. A lambda in a target function has no target of its own (Clang refuses the intrinsics in it), so every helper here is a function.
#if defined(GMK_KMT_AVX2) && !defined(GMK_DK_LIBM_REF)
#define GMK_VEC_NEWTON 1
#if defined(_MSC_VER) && !defined(__clang__)
#define GMK_AVX2_INL __forceinline
#elif defined(__SANITIZE_ADDRESS__) || defined(__SANITIZE_THREAD__)
#define GMK_AVX2_INL GMK_AVX2_FN inline                              // one function of 1000 checked loads takes GCC minutes
#else
#define GMK_AVX2_INL GMK_AVX2_FN __attribute__((always_inline)) inline
#endif
#define GMK_P4(v, a, b, c, d) _mm256_permute4x64_pd(v, (a) | (b) << 2 | (c) << 4 | (d) << 6)
GMK_AVX2_INL __m256d vecAbs(__m256d a) noexcept { return _mm256_andnot_pd(_mm256_set1_pd(-0.0), a); }
GMK_AVX2_INL __m256d vecNeg(__m256d a) noexcept { return _mm256_xor_pd(_mm256_set1_pd(-0.0), a); }
GMK_AVX2_INL double vecHmax(__m256d a) noexcept { const __m128d m = _mm_max_pd(_mm256_castpd256_pd128(a), _mm256_extractf128_pd(a, 1)); return _mm_cvtsd_f64(_mm_max_sd(m, _mm_unpackhi_pd(m, m))); }
GMK_AVX2_INL __m256d vecPick(const double* x, int a, int b, int c, int d) noexcept { return _mm256_insertf128_pd(_mm256_castpd128_pd256(_mm_loadh_pd(_mm_load_sd(x + a), x + b)), _mm_loadh_pd(_mm_load_sd(x + c), x + d), 1); }
GMK_AVX2_INL void vecAdd2(double* q, __m128d a) noexcept { _mm_storeu_pd(q, _mm_add_pd(_mm_loadu_pd(q), a)); }

// ---- explicit inverse of P (I + Km J), P = pivot order of the last full factorization: in-place block Gauss-Jordan, four columns a step. A product with it is one matrix-vector product, a
// substitution is a chain of 2 N dependent steps: 14 ports, 3 to 4 solves a sample, -7 % time although it takes more instructions than the LU.
inline constexpr double kVecMaxL = 100.0;                         // block multiplier above this, or a NaN: take a new pivot order
template <int N, int J, int B> GMK_AVX2_INL void vecBuild(const double* k1, const double* k2, __m256d a, __m256d b, __m256d* c) noexcept {
    if constexpr (B * 4 < N) { c[B] = _mm256_fmadd_pd(_mm256_load_pd(k2 + B * 4), b, _mm256_fmadd_pd(_mm256_load_pd(k1 + B * 4), a, c[B])); vecBuild<N, J, B + 1>(k1, k2, a, b, c); }
}
GMK_AVX2_INL __m256d vecM2(__m256d a, __m256d b) noexcept { return _mm256_fmadd_pd(a, GMK_P4(b, 0, 3, 0, 3), _mm256_mul_pd(_mm256_permute_pd(a, 5), GMK_P4(b, 2, 1, 2, 1))); }
GMK_AVX2_INL __m256d vecM2aL(__m256d a, __m256d b) noexcept { return _mm256_fmsub_pd(GMK_P4(a, 3, 3, 0, 0), b, _mm256_mul_pd(GMK_P4(a, 1, 1, 2, 2), GMK_P4(b, 2, 3, 0, 1))); }
GMK_AVX2_INL __m256d vecM2aR(__m256d a, __m256d b) noexcept { return _mm256_fmsub_pd(a, GMK_P4(b, 3, 0, 3, 0), _mm256_mul_pd(_mm256_permute_pd(a, 5), GMK_P4(b, 2, 1, 2, 1))); }
GMK_AVX2_INL void vecInv4(__m256d* c) noexcept {                       // inverse of a 4x4 block by 2x2 blocks, one division
    const __m256d A = _mm256_permute2f128_pd(c[0], c[1], 0x20), B = _mm256_permute2f128_pd(c[0], c[1], 0x31), C = _mm256_permute2f128_pd(c[2], c[3], 0x20), D = _mm256_permute2f128_pd(c[2], c[3], 0x31);
    const __m256d det = _mm256_fmsub_pd(_mm256_unpacklo_pd(c[0], c[2]), _mm256_unpackhi_pd(c[1], c[3]), _mm256_mul_pd(_mm256_unpackhi_pd(c[0], c[2]), _mm256_unpacklo_pd(c[1], c[3])));   // |A| |C| |B| |D|
    const __m256d dA = GMK_P4(det, 0, 0, 0, 0), dC = GMK_P4(det, 1, 1, 1, 1), dB = GMK_P4(det, 2, 2, 2, 2), dD = GMK_P4(det, 3, 3, 3, 3);
    const __m256d DC = vecM2aL(D, C), AB = vecM2aL(A, B);
    __m256d X = _mm256_fmsub_pd(dD, A, vecM2(B, DC)), W = _mm256_fmsub_pd(dA, D, vecM2(C, AB)), Y = _mm256_fmsub_pd(dB, C, vecM2aR(D, AB)), Z = _mm256_fmsub_pd(dC, B, vecM2aR(A, DC));
    const __m256d t = _mm256_mul_pd(AB, GMK_P4(DC, 0, 2, 1, 3)); const __m128d t2 = _mm_add_pd(_mm256_castpd256_pd128(t), _mm256_extractf128_pd(t, 1));
    const __m128d u = _mm_mul_pd(_mm256_castpd256_pd128(det), _mm_permute_pd(_mm256_extractf128_pd(det, 1), 1));   // |A||D| , |C||B|
    const __m128d dm = _mm_sub_pd(u, t2), d1 = _mm_add_sd(dm, _mm_unpackhi_pd(dm, dm));
    const __m256d r = _mm256_div_pd(_mm256_setr_pd(1.0, -1.0, -1.0, 1.0), _mm256_broadcastsd_pd(d1));
    X = _mm256_mul_pd(X, r); Y = _mm256_mul_pd(Y, r); Z = _mm256_mul_pd(Z, r); W = _mm256_mul_pd(W, r);
    c[0] = GMK_P4(_mm256_unpackhi_pd(X, Y), 2, 0, 3, 1); c[1] = GMK_P4(_mm256_unpacklo_pd(X, Y), 2, 0, 3, 1);
    c[2] = GMK_P4(_mm256_unpackhi_pd(Z, W), 2, 0, 3, 1); c[3] = GMK_P4(_mm256_unpacklo_pd(Z, W), 2, 0, 3, 1);
}
template <int N, int J> GMK_AVX2_INL void vecBuildA(double* A, const double* KP, const double* Jb, const int* ra, const int* rb, const double* E) noexcept {
    if constexpr (J < N) {
        const double* e = E + J * 16; __m256d c[4] = {_mm256_load_pd(e), _mm256_load_pd(e + 4), _mm256_load_pd(e + 8), _mm256_load_pd(e + 12)};
        vecBuild<N, J, 0>(KP + ra[J] * 16, KP + rb[J] * 16, _mm256_broadcast_sd(Jb + 2 * J), _mm256_broadcast_sd(Jb + 2 * J + 1), c);
        for (int k = 0; k < 4; ++k) _mm256_store_pd(A + J * 16 + 4 * k, c[k]);
        vecBuildA<N, J + 1>(A, KP, Jb, ra, rb, E);
    }
}
template <int R> GMK_AVX2_INL __m256d vecPanelCol(const double* p, __m256d w) noexcept {
    return _mm256_fnmadd_pd(_mm256_load_pd(p + 48 + R * 4), GMK_P4(w, 3, 3, 3, 3), _mm256_fnmadd_pd(_mm256_load_pd(p + 32 + R * 4), GMK_P4(w, 2, 2, 2, 2),
           _mm256_fnmadd_pd(_mm256_load_pd(p + 16 + R * 4), GMK_P4(w, 1, 1, 1, 1), vecNeg(_mm256_mul_pd(_mm256_load_pd(p + R * 4), GMK_P4(w, 0, 0, 0, 0))))));
}
GMK_AVX2_INL __m256d vecOver(__m256d a, __m256d top) noexcept { return _mm256_cmp_pd(vecAbs(a), top, _CMP_NLE_UQ); }     // true for a NaN too
template <int N, int P, int R> GMK_AVX2_INL void vecPanelRow(double* p, const __m256d* v, __m256d& bad) noexcept {     // rows R of the panel: -A_RP App^-1
    if constexpr (R * 4 < N) {
        if constexpr (R != P) {
            const __m256d m0 = vecPanelCol<R>(p, v[0]), m1 = vecPanelCol<R>(p, v[1]), m2 = vecPanelCol<R>(p, v[2]), m3 = vecPanelCol<R>(p, v[3]);
            _mm256_store_pd(p + R * 4, m0); _mm256_store_pd(p + 16 + R * 4, m1); _mm256_store_pd(p + 32 + R * 4, m2); _mm256_store_pd(p + 48 + R * 4, m3);
            if constexpr (R > P) { const __m256d t = _mm256_set1_pd(kVecMaxL); bad = _mm256_or_pd(bad, _mm256_or_pd(_mm256_or_pd(vecOver(m0, t), vecOver(m1, t)), _mm256_or_pd(vecOver(m2, t), vecOver(m3, t)))); }
        }
        vecPanelRow<N, P, R + 1>(p, v, bad);
    }
}
template <int N, int P, int J, int R> GMK_AVX2_INL void vecUpdR(double* c, const double* p, __m256d t0, __m256d t1, __m256d t2, __m256d t3) noexcept {
    if constexpr (R * 4 < N) {
        __m256d a = R == P ? _mm256_mul_pd(_mm256_load_pd(p + R * 4), t0) : _mm256_fmadd_pd(_mm256_load_pd(p + R * 4), t0, _mm256_load_pd(c + R * 4));
        a = _mm256_fmadd_pd(_mm256_load_pd(p + 16 + R * 4), t1, a); a = _mm256_fmadd_pd(_mm256_load_pd(p + 32 + R * 4), t2, a); _mm256_store_pd(c + R * 4, _mm256_fmadd_pd(_mm256_load_pd(p + 48 + R * 4), t3, a));
        vecUpdR<N, P, J, R + 1>(c, p, t0, t1, t2, t3);
    }
}
template <int N, int P, int J> GMK_AVX2_INL void vecUpd(double* A) noexcept {                                            // other columns, the next panel first
    if constexpr (J < N) {
        if constexpr (J / 4 != P) { double* c = A + J * 16; vecUpdR<N, P, J, 0>(c, A + P * 64, _mm256_broadcast_sd(c + P * 4), _mm256_broadcast_sd(c + P * 4 + 1), _mm256_broadcast_sd(c + P * 4 + 2), _mm256_broadcast_sd(c + P * 4 + 3)); }
        vecUpd<N, P, J + 1>(A);
    }
}
template <int N, int P> GMK_AVX2_INL void vecGJ(double* A, __m256d& bad) noexcept {
    if constexpr (P * 4 < N) {
        double* p = A + P * 64; __m256d v[4] = {_mm256_load_pd(p + P * 4), _mm256_load_pd(p + 16 + P * 4), _mm256_load_pd(p + 32 + P * 4), _mm256_load_pd(p + 48 + P * 4)};
        vecInv4(v); for (int k = 0; k < 4; ++k) _mm256_store_pd(p + 16 * k + P * 4, v[k]);
        vecPanelRow<N, P, 0>(p, v, bad); vecUpd<N, P, 0>(A); vecGJ<N, P + 1>(A, bad);
    }
}
template <int N> GMK_AVX2_FN GMK_NOINLINE inline bool vecInvert(double* A, const double* KP, const double* Jb, const int* ra, const int* rb, const double* E) noexcept {
    vecBuildA<N, 0>(A, KP, Jb, ra, rb, E);
    for (int j = N; j < ((N + 3) & ~3); ++j) for (int k = 0; k < 4; ++k) _mm256_store_pd(A + j * 16 + 4 * k, _mm256_load_pd(E + j * 16 + 4 * k));      // pad: identity
    __m256d bad = _mm256_setzero_pd(); vecGJ<N, 0>(A, bad); return _mm256_movemask_pd(bad) == 0;
}
// y = b - KP x, even and odd columns apart: two chains
template <int N, int J, int B> GMK_AVX2_INL void vecMulB(const double* KP, __m256d x, __m256d* a) noexcept { if constexpr (B * 4 < N) { a[B] = _mm256_fnmadd_pd(_mm256_load_pd(KP + J * 16 + B * 4), x, a[B]); vecMulB<N, J, B + 1>(KP, x, a); } }
template <int N, int J> GMK_AVX2_INL void vecMulJ(const double* KP, const double* x, __m256d* a, __m256d* b) noexcept {
    if constexpr (J < N) { vecMulB<N, J, 0>(KP, _mm256_broadcast_sd(x + J), (J & 1) ? b : a); vecMulJ<N, J + 1>(KP, x, a, b); }
}
template <int N> GMK_AVX2_INL void vecSubMul(const double* KP, const double* x, __m256d* r) noexcept {
    __m256d b[4]; b[0] = b[1] = b[2] = b[3] = _mm256_setzero_pd(); vecMulJ<N, 0>(KP, x, r, b);
    for (int k = 0; k < 4; ++k) r[k] = _mm256_add_pd(r[k], b[k]);
}

template <int N> GMK_AVX2_INL void vecApply(const double* A, __m256d* b) noexcept {                                      // b <- A b
    alignas(32) double x[16]; for (int k = 0; k < 4; ++k) { _mm256_store_pd(x + 4 * k, b[k]); b[k] = _mm256_setzero_pd(); }
    vecSubMul<N>(A, x, b); for (int k = 0; k < 4; ++k) b[k] = vecNeg(b[k]);
}

struct VecDev {                                                   // device constants, one lane per BJT / junction; state of the last evaluation for the quadratic term
    static constexpr int kB = 8, kJ = 16, kF = 8;
    int nb = 0, nj = 0, nf = 0, kb[kB] = {}, jk[kJ] = {};
    alignas(32) double IS[kB] = {}, ISE[kB] = {}, ISC[kB] = {}, C[10][kB] = {}, bA[kB] = {}, bB[kB] = {}, bI[kB] = {}, bV[kB] = {};
    alignas(32) double jis[kJ] = {}, jivt[kJ] = {};
    int fk[kF] = {}; double vto[kF] = {}, beta[kF] = {}, lam[kF] = {};
    alignas(32) double Ef[kB] = {}, Er[kB] = {}, En[kB] = {}, Ec[kB] = {}, Eb[kB] = {}, cc[kB] = {}, iqb[kB] = {}, iop[kB] = {}, isq[kB] = {}, jE[kJ] = {};
    int freg[kF] = {};
    double gs = 0.0; bool denOk = true;                          // denOk: no BJT near the end of its Early law, where a reverse junction bends too
};
GMK_AVX2_INL __m256d vecGather4(const double* v, const int* k, int o) noexcept { return vecPick(v, k[0] + o, k[1] + o, k[2] + o, k[3] + o); }
GMK_AVX2_INL __m256d vecC(const double* C, int n) noexcept { return _mm256_load_pd(C + n * VecDev::kB); }
// i(v) and J(v), J as [J(k,k) J(k+1,k) J(k,k+1) J(k+1,k+1)] at Jb[2k] for a two-port device, [g 0] for a diode
GMK_AVX2_FN GMK_NOINLINE inline void vecEval(VecDev& D, const double* v, double* cur, double* Jb) noexcept {
    const __m256d one = _mm256_set1_pd(1.0), two = _mm256_set1_pd(2.0), four = _mm256_set1_pd(4.0), G = _mm256_set1_pd(GMIN_DEV), GS = _mm256_set1_pd(D.gs), z = _mm256_setzero_pd(), half = _mm256_set1_pd(0.5);
    D.denOk = true;
    for (int o = 0; o < D.nb; o += 4) {
        const __m256d be = vecGather4(v, D.kb + o, 0), bc = vecGather4(v, D.kb + o, 1);
        const double* C = D.C[0] + o;                                                                        // C[n] of these lanes: C + n * kB
        const __m256d IS = _mm256_load_pd(D.IS + o), ISE = _mm256_load_pd(D.ISE + o), ISC = _mm256_load_pd(D.ISC + o);
        const __m256d Ef = _mm256_mul_pd(IS, fastExpCutoff4Avx2(_mm256_mul_pd(be, vecC(C, 0)))), Er = _mm256_mul_pd(IS, fastExpCutoff4Avx2(_mm256_mul_pd(bc, vecC(C, 1))));
        const __m256d En = _mm256_mul_pd(ISE, fastExpCutoff4Avx2(_mm256_mul_pd(be, vecC(C, 2)))), Ec = _mm256_mul_pd(ISC, fastExpCutoff4Avx2(_mm256_mul_pd(bc, vecC(C, 3))));
        const __m256d gbe0 = _mm256_mul_pd(G, be), gbc0 = _mm256_mul_pd(G, bc);
        const __m256d cbe = _mm256_add_pd(_mm256_sub_pd(Ef, IS), gbe0), cbc = _mm256_add_pd(_mm256_sub_pd(Er, IS), gbc0);
        const __m256d gbe = _mm256_fmadd_pd(Ef, vecC(C, 0), G), gbc = _mm256_fmadd_pd(Er, vecC(C, 1), G);
        __m256d cben = _mm256_sub_pd(En, ISE), gben = _mm256_mul_pd(En, vecC(C, 2)); const __m256d cbcn = _mm256_sub_pd(Ec, ISC), gbcn = _mm256_mul_pd(Ec, vecC(C, 3));
        __m256d Eb = z; const __m256d mb = _mm256_cmp_pd(be, _mm256_load_pd(D.bV + o), _CMP_LT_OQ);
        if (_mm256_movemask_pd(mb)) {                                                                        // base-emitter breakdown
            const __m256d ib = _mm256_load_pd(D.bB + o);
            Eb = _mm256_and_pd(mb, _mm256_mul_pd(_mm256_load_pd(D.bI + o), fastExpCutoff4Avx2(_mm256_mul_pd(_mm256_sub_pd(z, _mm256_add_pd(be, _mm256_load_pd(D.bA + o))), ib))));
            cben = _mm256_sub_pd(cben, Eb); gben = _mm256_fmadd_pd(Eb, ib, gben);
        }
        _mm256_store_pd(D.Eb + o, Eb);
        __m256d den = _mm256_fnmadd_pd(vecC(C, 7), be, _mm256_fnmadd_pd(vecC(C, 6), bc, one));
        const __m256d small = _mm256_cmp_pd(_mm256_andnot_pd(_mm256_set1_pd(-0.0), den), _mm256_set1_pd(1e-12), _CMP_LT_OQ);
        den = _mm256_blendv_pd(den, _mm256_or_pd(_mm256_set1_pd(1e-12), _mm256_and_pd(den, _mm256_set1_pd(-0.0))), small);
        const __m256d a0 = _mm256_fmadd_pd(four, _mm256_fmadd_pd(vecC(C, 8), cbe, _mm256_mul_pd(vecC(C, 9), cbc)), one), arg = _mm256_max_pd(a0, _mm256_set1_pd(1e-30));
        const __m256d sq = _mm256_sqrt_pd(arg), op = _mm256_add_pd(one, sq);
        const __m256d ds = _mm256_mul_pd(den, sq), rr = _mm256_div_pd(one, _mm256_mul_pd(ds, op));             // one division: 1/den, 1/sq, 1/(1+sq) from their product
        const __m256d iop = _mm256_mul_pd(rr, ds), iden = _mm256_mul_pd(rr, _mm256_mul_pd(sq, op)), isq = _mm256_mul_pd(rr, _mm256_mul_pd(den, op));
        const __m256d iqb = _mm256_mul_pd(_mm256_mul_pd(two, den), iop), cc = _mm256_sub_pd(cbe, cbc), it = _mm256_mul_pd(cc, iqb);
        const __m256d dsq = _mm256_and_pd(_mm256_cmp_pd(a0, _mm256_set1_pd(1e-30), _CMP_GT_OQ), _mm256_mul_pd(two, _mm256_mul_pd(isq, iop)));
        const __m256d ic = _mm256_sub_pd(_mm256_fnmadd_pd(cbc, vecC(C, 5), it), cbcn);
        const __m256d ib = _mm256_add_pd(_mm256_fmadd_pd(cbe, vecC(C, 4), cben), _mm256_fmadd_pd(cbc, vecC(C, 5), cbcn));
        const __m256d qbe = _mm256_fmadd_pd(iden, vecC(C, 7), _mm256_mul_pd(dsq, _mm256_mul_pd(vecC(C, 8), gbe))), qbc = _mm256_fmadd_pd(iden, vecC(C, 6), _mm256_mul_pd(dsq, _mm256_mul_pd(vecC(C, 9), gbc)));
        const __m256d J00 = _mm256_fnmadd_pd(it, qbe, _mm256_mul_pd(gbe, iqb));
        const __m256d gcr = _mm256_fmadd_pd(gbc, vecC(C, 5), gbcn);
        const __m256d J01 = _mm256_add_pd(_mm256_sub_pd(z, _mm256_add_pd(_mm256_fmadd_pd(it, qbc, _mm256_mul_pd(gbc, iqb)), gcr)), GS);
        const __m256d J10 = _mm256_sub_pd(_mm256_fmadd_pd(gbe, vecC(C, 4), gben), GS), J11 = _mm256_sub_pd(gcr, GS);
        const __m256d i0 = _mm256_fmadd_pd(GS, bc, ic), i1 = _mm256_fnmadd_pd(GS, _mm256_add_pd(be, bc), ib);
        _mm256_store_pd(D.Ef + o, Ef); _mm256_store_pd(D.Er + o, Er); _mm256_store_pd(D.En + o, En); _mm256_store_pd(D.Ec + o, Ec); _mm256_store_pd(D.cc + o, cc);
        _mm256_store_pd(D.iqb + o, iqb); _mm256_store_pd(D.iop + o, iop); _mm256_store_pd(D.isq + o, isq);
        D.denOk &= _mm256_movemask_pd(_mm256_cmp_pd(den, half, _CMP_LE_OQ)) == 0;
        const __m256d ilo = _mm256_unpacklo_pd(i0, i1), ihi = _mm256_unpackhi_pd(i0, i1);
        const __m256d a_ = _mm256_unpacklo_pd(J00, J10), b_ = _mm256_unpackhi_pd(J00, J10), c_ = _mm256_unpacklo_pd(J01, J11), d_ = _mm256_unpackhi_pd(J01, J11);
        const int m = D.nb - o; const int* k = D.kb + o;
        _mm_storeu_pd(cur + k[0], _mm256_castpd256_pd128(ilo)); _mm256_storeu_pd(Jb + 2 * k[0], _mm256_permute2f128_pd(a_, c_, 0x20));
        if (m > 1) { _mm_storeu_pd(cur + k[1], _mm256_castpd256_pd128(ihi)); _mm256_storeu_pd(Jb + 2 * k[1], _mm256_permute2f128_pd(b_, d_, 0x20)); }
        if (m > 2) { _mm_storeu_pd(cur + k[2], _mm256_extractf128_pd(ilo, 1)); _mm256_storeu_pd(Jb + 2 * k[2], _mm256_permute2f128_pd(a_, c_, 0x31)); }
        if (m > 3) { _mm_storeu_pd(cur + k[3], _mm256_extractf128_pd(ihi, 1)); _mm256_storeu_pd(Jb + 2 * k[3], _mm256_permute2f128_pd(b_, d_, 0x31)); }
    }
    alignas(32) double ji[VecDev::kJ], jg[VecDev::kJ];
    for (int o = 0; o < D.nj; o += 4) {
        const __m256d x = vecGather4(v, D.jk + o, 0), iv = _mm256_load_pd(D.jivt + o), is = _mm256_load_pd(D.jis + o), E = _mm256_mul_pd(is, fastExpCutoff4Avx2(_mm256_mul_pd(x, iv)));
        _mm256_store_pd(D.jE + o, E); _mm256_store_pd(ji + o, _mm256_fmadd_pd(_mm256_sub_pd(G, GS), x, _mm256_sub_pd(E, is))); _mm256_store_pd(jg + o, _mm256_fmadd_pd(E, iv, _mm256_sub_pd(G, GS)));
    }
    const int nd = D.nj - 2 * D.nf;                                                                          // diode lanes first, then gate-source, gate-drain pairs
    for (int l = 0; l < nd; ++l) { const int k = D.jk[l]; cur[k] = ji[l]; Jb[2 * k] = jg[l]; Jb[2 * k + 1] = 0.0; }
    for (int f = 0; f < D.nf; ++f) {
        const int k = D.fk[f], l = nd + 2 * f; const double vgs = v[k], vgd = v[k + 1], vds = vgs - vgd, B = D.beta[f];
        const bool rev = vds < 0.0; const double vs = (rev ? vgd : vgs) - D.vto[f], w = rev ? -vds : vds;       // symmetric: the lower channel end is the source
        double cd = 0, da = 0, db = 0; int reg = 0;                                                              // cd(a, b), a = source-side overdrive, b = |vds|
        if (vs > 0.0) {
            const double lm = 1.0 + D.lam[f] * w;
            if (vs <= w) { cd = B * vs * vs * lm; da = 2 * B * vs * lm; db = B * vs * vs * D.lam[f]; reg = 1; }
            else { const double t = 2 * vs - w; cd = B * w * t * lm; da = 2 * B * w * lm; db = 2 * B * (vs - w) * lm + B * w * t * D.lam[f]; reg = 2; }
        }
        D.freg[f] = reg + (rev && reg ? 4 : 0);
        const double dgs = rev ? db : da + db, dgd = rev ? -(da + db) : -db; if (rev) cd = -cd;                  // rev: a = vgd - vto, b = vgd - vgs, current -cd
        const double g1 = jg[l], g2 = jg[l + 1];                                                                 // both already hold g - gs
        // same shift as eval(): i0 += gs v1, i1 -= gs (v0 + v1)
        cur[k] = cd - ji[l + 1]; cur[k + 1] = ji[l] + ji[l + 1];
        Jb[2 * k] = dgs; Jb[2 * k + 1] = g1; Jb[2 * k + 2] = dgd - g2; Jb[2 * k + 3] = g2;
    }
}
// quadratic term of i(v + x) - i(v) - J x at the point of the last vecEval, added to q
GMK_AVX2_INL void vecQuad(const VecDev& D, const double* v, const double* x, double* q) noexcept {
    const __m256d half = _mm256_set1_pd(0.5), G = _mm256_set1_pd(GMIN_DEV), two = _mm256_set1_pd(2.0);
    for (int o = 0; o < D.nb; o += 4) {
        const __m256d d0 = vecGather4(x, D.kb + o, 0), d1 = vecGather4(x, D.kb + o, 1);
        const double* C = D.C[0] + o;                                                                        // C[n] of these lanes: C + n * kB
        const __m256d af = _mm256_mul_pd(d0, vecC(C, 0)), ar = _mm256_mul_pd(d1, vecC(C, 1)), an = _mm256_mul_pd(d0, vecC(C, 2)), ac = _mm256_mul_pd(d1, vecC(C, 3)), ab = _mm256_mul_pd(d0, _mm256_load_pd(D.bB + o));
        const __m256d f1 = _mm256_mul_pd(_mm256_load_pd(D.Ef + o), af), r1 = _mm256_mul_pd(_mm256_load_pd(D.Er + o), ar);
        const __m256d e1 = _mm256_fmadd_pd(G, d0, f1), b1 = _mm256_fmadd_pd(G, d1, r1), e2 = _mm256_mul_pd(half, _mm256_mul_pd(f1, af)), b2 = _mm256_mul_pd(half, _mm256_mul_pd(r1, ar));
        const __m256d n2 = _mm256_mul_pd(half, _mm256_fnmadd_pd(_mm256_load_pd(D.Eb + o), _mm256_mul_pd(ab, ab), _mm256_mul_pd(_mm256_load_pd(D.En + o), _mm256_mul_pd(an, an))));
        const __m256d m2 = _mm256_mul_pd(half, _mm256_mul_pd(_mm256_load_pd(D.Ec + o), _mm256_mul_pd(ac, ac)));
        const __m256d isq = _mm256_load_pd(D.isq + o), iop = _mm256_load_pd(D.iop + o), w0 = _mm256_load_pd(D.iqb + o), cc = _mm256_load_pd(D.cc + o);
        const __m256d s1 = _mm256_mul_pd(_mm256_mul_pd(two, isq), _mm256_fmadd_pd(vecC(C, 8), e1, _mm256_mul_pd(vecC(C, 9), b1)));                                                     // sqrt(1 + 4 q2): arg1 / (2 sq)
        const __m256d s2 = _mm256_mul_pd(isq, _mm256_fnmadd_pd(_mm256_mul_pd(half, s1), s1, _mm256_mul_pd(two, _mm256_fmadd_pd(vecC(C, 8), e2, _mm256_mul_pd(vecC(C, 9), b2)))));   // (arg2 - s1^2) / (2 sq)
        const __m256d nd = _mm256_mul_pd(two, _mm256_fmadd_pd(vecC(C, 6), d1, _mm256_mul_pd(vecC(C, 7), d0)));                                                                         // -(2 den)'
        const __m256d w1 = _mm256_sub_pd(_mm256_setzero_pd(), _mm256_mul_pd(iop, _mm256_fmadd_pd(w0, s1, nd))), w2 = _mm256_sub_pd(_mm256_setzero_pd(), _mm256_mul_pd(iop, _mm256_fmadd_pd(w1, s1, _mm256_mul_pd(w0, s2))));
        const __m256d t2 = _mm256_fmadd_pd(cc, w2, _mm256_fmadd_pd(_mm256_sub_pd(e1, b1), w1, _mm256_mul_pd(_mm256_sub_pd(e2, b2), w0)));
        const __m256d q0 = _mm256_sub_pd(_mm256_fnmadd_pd(b2, vecC(C, 5), t2), m2), q1 = _mm256_add_pd(_mm256_fmadd_pd(e2, vecC(C, 4), n2), _mm256_fmadd_pd(b2, vecC(C, 5), m2));
        const __m256d lo = _mm256_unpacklo_pd(q0, q1), hi = _mm256_unpackhi_pd(q0, q1);
        const int m = D.nb - o; const int* k = D.kb + o;
        vecAdd2(q + k[0], _mm256_castpd256_pd128(lo)); if (m > 1) vecAdd2(q + k[1], _mm256_castpd256_pd128(hi)); if (m > 2) vecAdd2(q + k[2], _mm256_extractf128_pd(lo, 1)); if (m > 3) vecAdd2(q + k[3], _mm256_extractf128_pd(hi, 1));
    }
    alignas(32) double j2[VecDev::kJ];
    for (int o = 0; o < D.nj; o += 4) { const __m256d a = _mm256_mul_pd(vecGather4(x, D.jk + o, 0), _mm256_load_pd(D.jivt + o)); _mm256_store_pd(j2 + o, _mm256_mul_pd(_mm256_mul_pd(half, _mm256_load_pd(D.jE + o)), _mm256_mul_pd(a, a))); }
    const int nd = D.nj - 2 * D.nf;
    for (int l = 0; l < nd; ++l) q[D.jk[l]] += j2[l];
    for (int f = 0; f < D.nf; ++f) {
        const int k = D.fk[f], l = nd + 2 * f, r = D.freg[f]; const bool rev = (r & 4) != 0; double c2 = 0.0;
        if (r & 3) {
            const double dv = x[k] - x[k + 1], da = rev ? x[k + 1] : x[k], db = rev ? -dv : dv, vds = v[k] - v[k + 1], w = rev ? -vds : vds, a = (rev ? v[k + 1] : v[k]) - D.vto[f], L = D.lam[f];
            if ((r & 3) == 1) c2 = D.beta[f] * (da * da * (1 + L * w) + 2 * a * da * L * db);
            else c2 = D.beta[f] * (db * (2 * da - db) * (1 + L * w) + (db * (2 * a - w) + w * (2 * da - db)) * L * db);
            if (rev) c2 = -c2;
        }
        q[k] += c2 - j2[l + 1]; q[k + 1] += j2[l] + j2[l + 1];
    }
}
inline bool vecSameRegion(const VecDev& D, const double* w) noexcept {
    for (int f = 0; f < D.nf; ++f) {
        const int k = D.fk[f]; const double vds = w[k] - w[k + 1]; const bool rev = vds < 0.0; const double a = (rev ? w[k + 1] : w[k]) - D.vto[f];
        const int r = a > 0.0 ? ((a <= std::fabs(vds) ? 1 : 2) + (rev ? 4 : 0)) : 0;
        if (r != D.freg[f]) return false;
    }
    return true;
}
// State of one Model's fast solver. The voltages, the last port sources and the error of both first guesses stay in the Model, so nothing here goes stale when another path moves them; what does
// belong to Km (row order, inverse) is dropped by vecDrop(). Plain data: a copied Model carries it on.
struct VecState {
    VecDev D; bool on = false, ordered = false, luOk = false;     // circuit fits; at and E are the row order of Model::KmP; AI and Jf belong to the current Km
    alignas(32) double E[16 * 16] = {}, AI[16 * 16] = {}, Jb[34] = {}, Jf[34] = {};     // unit columns in pivot order, inverse, slopes now, slopes inside the inverse
    alignas(32) double v[16] = {}, vo[16] = {}, pin[16] = {}, i[18] = {}, q[18] = {}, x1[16] = {}, vx[16] = {}, vt[16] = {};
    alignas(32) double cvF[16] = {}, cvR[16] = {}, cut[16] = {}, vcr[16] = {}, vt2[16] = {}, brk[16] = {};
    int at[16] = {}, ra[16] = {}, rb[16] = {};                    // port in each row; first and second port of the device of each port
    int wait = 0, back = 1; long solved = 0, fallbacks = 0, lost = 0;                 // lost: iterations of refused samples
};
GMK_AVX2_INL bool vecMayLimit(const VecState& S, const __m256d* n, const __m256d* o) noexcept {         // could Model::limit() move a port?
    __m256d m = _mm256_setzero_pd();
    for (int k = 0; k < 4; ++k) m = _mm256_or_pd(m, _mm256_or_pd(_mm256_cmp_pd(n[k], _mm256_load_pd(S.brk + 4 * k), _CMP_LT_OQ),
        _mm256_and_pd(_mm256_cmp_pd(n[k], _mm256_load_pd(S.vcr + 4 * k), _CMP_GT_OQ), _mm256_cmp_pd(vecAbs(_mm256_sub_pd(n[k], o[k])), _mm256_load_pd(S.vt2 + 4 * k), _CMP_GT_OQ))));
    return _mm256_movemask_pd(m) != 0;
}
GMK_AVX2_INL void vecLoad(const double* p, __m256d* r) noexcept { for (int k = 0; k < 4; ++k) r[k] = _mm256_load_pd(p + 4 * k); }
GMK_AVX2_INL void vecStore(double* p, const __m256d* r) noexcept { for (int k = 0; k < 4; ++k) _mm256_store_pd(p + 4 * k, r[k]); }
GMK_AVX2_INL void vecRows(const double* x, const int* at, __m256d* r) noexcept { for (int k = 0; k < 4; ++k) r[k] = vecPick(x, at[4 * k], at[4 * k + 1], at[4 * k + 2], at[4 * k + 3]); }

// Port sources and the part of [s' ; y] that does not wait for the device currents: columns, y is row ns
GMK_AVX2_FN GMK_NOINLINE inline void vecPre(const double* PT, const double* Pu, const double* Pd, const double* ST, const double* Su, const double* Sd, const double* s, double u, int ns, double* pin, double* a) noexcept {
    const __m256d uu = _mm256_set1_pd(u), z = _mm256_setzero_pd();
    {
        __m256d a0 = _mm256_fmadd_pd(_mm256_load_pd(Pu), uu, _mm256_load_pd(Pd)), a1 = _mm256_fmadd_pd(_mm256_load_pd(Pu + 4), uu, _mm256_load_pd(Pd + 4)), a2 = _mm256_fmadd_pd(_mm256_load_pd(Pu + 8), uu, _mm256_load_pd(Pd + 8)), a3 = _mm256_fmadd_pd(_mm256_load_pd(Pu + 12), uu, _mm256_load_pd(Pd + 12)), b0 = z, b1 = z, b2 = z, b3 = z;
        int j = 0; const double* c = PT;
        for (; j + 2 <= ns; j += 2, c += 32) {
            const __m256d x = _mm256_broadcast_sd(s + j), y = _mm256_broadcast_sd(s + j + 1);
            a0 = _mm256_fmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fmadd_pd(_mm256_load_pd(c + 12), x, a3);
            b0 = _mm256_fmadd_pd(_mm256_load_pd(c + 16), y, b0); b1 = _mm256_fmadd_pd(_mm256_load_pd(c + 20), y, b1); b2 = _mm256_fmadd_pd(_mm256_load_pd(c + 24), y, b2); b3 = _mm256_fmadd_pd(_mm256_load_pd(c + 28), y, b3);
        }
        if (j < ns) { const __m256d x = _mm256_broadcast_sd(s + j); a0 = _mm256_fmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fmadd_pd(_mm256_load_pd(c + 12), x, a3); }
        _mm256_store_pd(pin, _mm256_add_pd(a0, b0)); _mm256_store_pd(pin + 4, _mm256_add_pd(a1, b1)); _mm256_store_pd(pin + 8, _mm256_add_pd(a2, b2)); _mm256_store_pd(pin + 12, _mm256_add_pd(a3, b3));
    }
    for (int o = 0; o < ns + 1; o += 16) {
        __m256d a0 = _mm256_fmadd_pd(_mm256_load_pd(Su + o), uu, _mm256_load_pd(Sd + o)), a1 = _mm256_fmadd_pd(_mm256_load_pd(Su + o + 4), uu, _mm256_load_pd(Sd + o + 4)), a2 = _mm256_fmadd_pd(_mm256_load_pd(Su + o + 8), uu, _mm256_load_pd(Sd + o + 8)), a3 = _mm256_fmadd_pd(_mm256_load_pd(Su + o + 12), uu, _mm256_load_pd(Sd + o + 12)), b0 = z, b1 = z, b2 = z, b3 = z;
        int j = 0; const double* c = ST + o;
        for (; j + 2 <= ns; j += 2, c += 64) {
            const __m256d x = _mm256_broadcast_sd(s + j), y = _mm256_broadcast_sd(s + j + 1);
            a0 = _mm256_fmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fmadd_pd(_mm256_load_pd(c + 12), x, a3);
            b0 = _mm256_fmadd_pd(_mm256_load_pd(c + 32), y, b0); b1 = _mm256_fmadd_pd(_mm256_load_pd(c + 36), y, b1); b2 = _mm256_fmadd_pd(_mm256_load_pd(c + 40), y, b2); b3 = _mm256_fmadd_pd(_mm256_load_pd(c + 44), y, b3);
        }
        if (j < ns) { const __m256d x = _mm256_broadcast_sd(s + j); a0 = _mm256_fmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fmadd_pd(_mm256_load_pd(c + 12), x, a3); }
        _mm256_store_pd(a + o, _mm256_add_pd(a0, b0)); _mm256_store_pd(a + o + 4, _mm256_add_pd(a1, b1)); _mm256_store_pd(a + o + 8, _mm256_add_pd(a2, b2)); _mm256_store_pd(a + o + 12, _mm256_add_pd(a3, b3));
    }
}
// a -= SN cur; false when a state left its limits (or is NaN)
GMK_AVX2_FN GMK_NOINLINE inline bool vecPost(const double* NT, const double* cur, int nv, int ns, double* a) noexcept {
    const __m256d sg = _mm256_set1_pd(-0.0), top = _mm256_set1_pd(1e7); __m256d bad = _mm256_setzero_pd();
    for (int o = 0; o < ns + 1; o += 16) {
        __m256d a0 = _mm256_load_pd(a + o), a1 = _mm256_load_pd(a + o + 4), a2 = _mm256_load_pd(a + o + 8), a3 = _mm256_load_pd(a + o + 12);
        const double* c = NT + o;
        for (int q = 0; q < nv; ++q, c += 32) {
            const __m256d x = _mm256_broadcast_sd(cur + q);
            a0 = _mm256_fnmadd_pd(_mm256_load_pd(c), x, a0); a1 = _mm256_fnmadd_pd(_mm256_load_pd(c + 4), x, a1); a2 = _mm256_fnmadd_pd(_mm256_load_pd(c + 8), x, a2); a3 = _mm256_fnmadd_pd(_mm256_load_pd(c + 12), x, a3);
        }
        _mm256_store_pd(a + o, a0); _mm256_store_pd(a + o + 4, a1); _mm256_store_pd(a + o + 8, a2); _mm256_store_pd(a + o + 12, a3);
        bad = _mm256_or_pd(bad, _mm256_or_pd(_mm256_or_pd(_mm256_cmp_pd(_mm256_andnot_pd(sg, a0), top, _CMP_NLT_UQ), _mm256_cmp_pd(_mm256_andnot_pd(sg, a1), top, _CMP_NLT_UQ)),
                                             _mm256_or_pd(_mm256_cmp_pd(_mm256_andnot_pd(sg, a2), top, _CMP_NLT_UQ), _mm256_cmp_pd(_mm256_andnot_pd(sg, a3), top, _CMP_NLT_UQ))));
    }
    return _mm256_movemask_pd(bad) == 0;
}
#endif
class InnerSteps;                                                                // 04b_inner_steps.h
class Model {
    friend class InnerSteps;
public:
    static constexpr int kMaxCore = 4;
    static constexpr int kMaxSmwPots = 32;                                 // pot elements that stay live; dk emit refuses more
    static constexpr int kMaxActive = 32;
    static constexpr double kSmwSpan = 0.25;
    static constexpr double kStepTol = GMK_DK_STEP_TOL;
    static constexpr double kAwSpan = 3.0;                                 // op-amp anti-windup starts at this many VHALF, same as dk_engine.py AW_SPAN

    const Config* c = nullptr;
    const Model* tblShare = nullptr;                                       // set before prepare(): reuse the table of that (already prepared) Model instead of building a second one (stereo)
    const Model* tblShareBound = nullptr;
    int M = 0, ns = 0, nv = 0, nr = 0;
    double fs = 0, K = 0;
    long fails = 0, maxit = 0, samples = 0, iters = 0, dcCalls = 0;
    bool dcok = false;
    bool dcStale = false;                                                  // pots moved since the last dc()
    bool hasAvx2 = false;                                                  // cached in prepare()
    // Audio thread mode. It used to cap the solver at 16 + 12 iterations and then keep the old voltages: audible on hard driven tube stages, and not the mode
    // `dk verify-cpp` checked. The iteration limits are now the same in every mode (still hard limits), so this only marks the model.
    bool rtMode = false;
    double ecVal = 0.0;
    void setEc(double ec) noexcept {
        ecVal = ec;
        for (auto& st : subStages) st.setEc(ec);
    }
    double dcOutOffset() const noexcept { return dcOutOff; }
    int portBlocks() const noexcept {                                       // blocks the port equations are solved in (03b_port_blocks.h); 0 = one dense system
#if GMK_PORT_BLOCKS_ON
        if (blkOn && blkGood) return int(blkSub.size());
#endif
        return 0;
    }
    void setRtMode(bool on) noexcept {
        rtMode = on;
        for (auto& st : subStages) st.setRtMode(on);
    }

    void prepare(const Config& cfg, double sampleRate, const double* potx) {
        if (!(sampleRate > 0.0) || !std::isfinite(sampleRate)) sampleRate = 48000.0;
        if (c == &cfg && std::fabs(fs - sampleRate) < 1e-9 && dcok && tblShare == tblShareBound &&
            (!cfg.stages.empty() ? (hasChain && subStages.size() == cfg.stages.size()) : !hasChain)) {
            if (cfg.npotgroups > 0) {
                const bool hasPot0 = int(cfg.pot0.size()) >= cfg.npotgroups;
                const double* px = potx ? potx : (hasPot0 ? cfg.pot0.data() : nullptr);
                auto potAt = [&](int g) noexcept -> double {
                    const double raw = potx ? potx[g] : (size_t(g) < cfg.pot0.size() ? cfg.pot0[size_t(g)] : 0.5);
                    return std::isfinite(raw) ? std::min(std::max(raw, 0.0), 1.0) : 0.5;
                };
                bool potDiff = dcStale;
                if (!potDiff) {
                    if (hasChain) {
                        for (const auto& st : subStages)
                            if (st.c && st.c->npotgroups > 0) {
                                for (int g = 0; g < st.c->npotgroups; ++g)
                                    if (g < int(st.pot.size()) && std::fabs(st.pot[size_t(g)] - potAt(g)) > 1e-12) { potDiff = true; break; }
                                if (potDiff) break;
                            }
                    } else if (int(pot.size()) >= cfg.npotgroups) {
                        for (int g = 0; g < cfg.npotgroups; ++g)
                            if (std::fabs(pot[size_t(g)] - potAt(g)) > 1e-12) { potDiff = true; break; }
                    }
                }
                if (potDiff) {
                    if (px) {
                        setPots(px, true);
                    } else {
                        std::vector<double> pdef(size_t(cfg.npotgroups));
                        for (int g = 0; g < cfg.npotgroups; ++g) pdef[size_t(g)] = potAt(g);
                        setPots(pdef.data(), true);
                    }
                    recomputeDC();
                }
            }
            resetStatesToDC();
            fails = 0; maxit = 0; samples = 0; iters = 0;
            for (auto& st : subStages) { st.fails = 0; st.maxit = 0; st.samples = 0; st.iters = 0; }
            return;
        }
        tblShareBound = tblShare;
#if GMK_PORT_BLOCKS_ON
        blkOn = false;                                                        // the blocks of the last circuit: dc() below must not touch them
#endif
        hasAvx2 = detectAvx2Fma();
        c = &cfg; fs = sampleRate; dcOutOff = cfg.dcOutSubtract;
        if (!cfg.stages.empty()) {
            hasChain = true;
            M = cfg.M; ns = cfg.ns; nv = cfg.nv; nr = 0;
            subStages.clear();
            subStages.resize(cfg.stages.size());
            bool ok = true;
            for (size_t i = 0; i < cfg.stages.size(); ++i) {
                const double* px = (cfg.stages[i].npotgroups > 0) ? potx : nullptr;
                if (tblShare && tblShare->hasChain && tblShare->subStages.size() == cfg.stages.size())
                    subStages[i].tblShare = &tblShare->subStages[i];
                subStages[i].prepare(cfg.stages[i], sampleRate, px);
                ok &= subStages[i].dcok;
                dcCalls += subStages[i].dcCalls;
            }
            dcok = ok; dcStale = false;
            fails = 0; maxit = 0; samples = 0; iters = 0;
            return;
        }
        hasChain = false; subStages.clear();
        hasEc = cfg.hasEc;
        M = cfg.M; ns = cfg.ns; nv = cfg.nv; nr = 2 + ns + nv + (hasEc ? 1 : 0);
        dev = cfg.dev;
        for (auto& d : dev) if (d.kind == 1) {                                // BJT: reciprocals once instead of ~14 divisions per eval
            const double* p = d.p;
            d.c[0] = 1.0 / (p[3] * VT); d.c[1] = 1.0 / (p[4] * VT);
            d.c[2] = p[9] != 0 ? 1.0 / (p[10] * VT) : 0.0; d.c[3] = p[11] != 0 ? 1.0 / (p[12] * VT) : 0.0;
            d.c[4] = 1.0 / p[1]; d.c[5] = 1.0 / p[2];
            d.c[6] = p[5] != 0 ? 1.0 / p[5] : 0.0; d.c[7] = p[6] != 0 ? 1.0 / p[6] : 0.0;
            d.c[8] = p[7] != 0 ? 1.0 / p[7] : 0.0; d.c[9] = p[8] != 0 ? 1.0 / p[8] : 0.0;
            const double vb = p[18] * VT;                                     // base-emitter breakdown: evaluated below c[11] only, where IBBE exp(-(vbe + VBBE)/vb) > IBBE exp(-45)
            d.c[10] = p[17] > 0.0 ? 1.0 / vb : 0.0; d.c[11] = p[17] > 0.0 ? 45.0 * vb - p[17] : -1e300;
            d.c[12] = p[17] > 0.0 ? vb * std::log(vb / (std::sqrt(2.0) * p[19])) : 0.0;
        }
        for (auto& d : dev) if (d.kind == 12) chanDerive(d);
        blk.assign(nv, 0); bsz.assign(nv, 1);                                 // Ji is block diagonal: 2x2 per BJT, 1x1 otherwise
        for (auto& d : dev) {
            if (d.kind != 10) blk[d.k] = d.k;                  // kind 10 (op-amp output) sits in its stage 1's block
            if (d.kind == 5) { blk[d.k + 1] = d.k; bsz[d.k] = bsz[d.k + 1] = 2; }
            if (d.kind == 1 || d.kind == 3 || d.kind == 4 || d.kind == 6 || d.kind == 7 || d.kind == 8 || d.kind == 11) { blk[d.k + 1] = d.k; bsz[d.k] = bsz[d.k + 1] = 2; }
            if (d.kind == 9 || (d.kind == 11 && d.p[5] > 0.0)) { blk[d.k + 1] = d.k; blk[d.k + 2] = d.k; bsz[d.k] = bsz[d.k + 1] = bsz[d.k + 2] = 3; }
        }
        vcrit.assign(nv, 0);
        for (auto& d : dev) {
            if (d.kind == 0) { double vt = d.p[1] * VT; vcrit[d.k] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 1) for (int j = 0; j < 2; ++j) { double vt = d.p[3 + j] * VT; vcrit[d.k + j] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 3) { double vt = d.p[4] * VT; double vc = vt * std::log(vt / (std::sqrt(2.0) * d.p[3])); vcrit[d.k] = vc; vcrit[d.k + 1] = vc; }
            if (d.kind == 4 && d.p[5] > 0.0 && !(d.p[7] > 0.0)) { double vt = d.p[6] * VT; vcrit[d.k + 1] = vt * std::log(vt / (std::sqrt(2.0) * d.p[5])); }
            if (d.kind == 6) { double vt = d.p[1] * VT; vcrit[d.k] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 8) { double vt = d.p[2] * VT; vcrit[d.k + 1] = vt * std::log(vt / (std::sqrt(2.0) * std::max(d.p[1], 1e-30))); }
            if (d.kind == 9 && d.p[6] > 0.0 && !(d.p[8] > 0.0)) { double vt = d.p[7] * VT; vcrit[d.k + 2] = vt * std::log(vt / (std::sqrt(2.0) * d.p[6])); }
            if (d.kind == 11 && d.p[3] > 0.0) { double nbd = d.p[4] > 0.0 ? d.p[4] : 1.0; double vt = nbd * VT; vcrit[d.k] = vt * std::log(vt / (std::sqrt(2.0) * d.p[3])); }
        }
        curv.assign(nv, 1e-3);
        vRevCut.assign(nv, -1e300);
        revPair.assign(nv, -1);
        revOva.assign(nv, 0.0);
        revOvb.assign(nv, 0.0);
        for (auto& d : dev) {                                                 // how fast the device current bends with each port voltage (1/V)
            const double* p = d.p; const int k = d.k;
            switch (d.kind) {
                case 0: curv[k] = 1.0 / (p[1] * VT); if (p[3] > 0.0) curv[k] = std::max(curv[k], 1.0 / ((p[5] > 0.0 ? p[5] : p[1]) * VT)); break;
                case 1: curv[k] = 1.0 / (p[3] * VT); curv[k + 1] = 1.0 / (p[4] * VT); if (p[17] > 0.0) curv[k] = std::max(curv[k], 1.0 / (p[18] * VT)); break;
                case 2: curv[k] = 1.0 / p[0]; break;
                case 3: curv[k] = curv[k + 1] = 1.0 / (p[4] * VT); break;
                case 4: curv[k + 1] = 1.0 + p[3] / std::sqrt(p[4] > 1.0 ? p[4] : 1.0); curv[k] = curv[k + 1] / std::max(p[0], 1.0);   // the plate bends the current mu times less than the grid
                     if (p[7] > 0.0) curv[k + 1] = std::max(curv[k + 1], p[9]); else if (p[5] > 0.0) curv[k + 1] = std::max(curv[k + 1], 1.0 / (p[6] * VT)); break;
                case 5: curv[k] = 2.0 * p[0] / p[1]; curv[k + 1] = 2.0 / p[3]; break;
                case 10: curv[k] = 2.0 / p[1]; break;
                case 6: curv[k] = 1.0 / (p[1] * VT); break;
                case 7: {                                                     // the two ports only read (input current x r_in, EC): what a step leaves over is output CURRENT. In volts on a 10k I/V
                    const double al = std::log(10.0) / (20.0 * p[0]), im = p[2] > 0.0 ? p[2] : 1e-3, rv = 4e4;     // resistor, gain up to 4: 4e4 im ((dv0 / (r_in im))^2 + (al dv1)^2); tanh(iraw / im) included
                    curv[k] = std::max(al, rv / (p[1] * p[1] * im)); curv[k + 1] = std::max(al, rv * im * al * al); break; }
                case 8: curv[k] = 1.0 / p[0]; curv[k + 1] = 1.0 / (p[2] * VT); break;
                case 9: curv[k] = curv[k + 1] = curv[k + 2] = 1.0 + p[4]; if (p[8] > 0.0) curv[k + 2] = std::max(curv[k + 2], p[10]); else if (p[6] > 0.0) curv[k + 2] = std::max(curv[k + 2], 1.0 / (p[7] * VT)); break;
                case 12: curv[k] = std::max(3.0 * p[7], 40.0) / (p[0] * p[3] * p[6]); break;                          // flux port: the offset just after a turn, the knee at 95 % of BS
                case 11: curv[k] = p[3] > 0.0 ? 1.0 / ((p[4] > 0.0 ? p[4] : 1.0) * VT) : 1.0; curv[k + 1] = 1.0; if (p[5] > 0.0) curv[k + 2] = 1.0; break;
                default: break;
            }
        }
        curvRev = curv;
        for (auto& d : dev) {
            const double* p = d.p; const int k = d.k;
            if (d.kind == 0 && p[3] <= 0.0) {
                vRevCut[k] = -36.0 * p[1] * VT;
                curvRev[k] = 0.0;
            } else if (d.kind == 1) {
                const double nMax = (p[11] != 0.0) ? std::max(p[4], p[12]) : p[4];
                vRevCut[k + 1] = -36.0 * nMax * VT;
                curvRev[k + 1] = std::max(2.0 * d.c[6], 2.0);
                revPair[k + 1] = k;
                revOva[k + 1] = d.c[6];
                revOvb[k + 1] = d.c[7];
            }
        }
        tkp.setup(dev, curv, nv); vecSetup();
        Jlu.assign(nv * nv, 0); invd.assign(nv, 0); jpiv.assign(nv, 0); luValid = false;
        G.assign(M * M, 0); Cd.assign(M * M, 0); A.assign(M * M, 0); X.assign(M * nr, 0); piv.assign(M, 0); eqr.assign(M, 1.0); eqc.assign(M, 1.0); refr.assign(M, 0.0); refx.assign(M, 0.0);
        Um.assign(M * ns, 0); Qm.assign(ns * M, 0); NvM.assign(nv * M, 0); NiM.assign(M * nv, 0); bu.assign(M, 0); bdc.assign(M, 0); bec.assign(M, 0); dd.assign(M, 0);
        for (auto& t : cfg.U) Um[t.r * ns + t.c] += t.v;
        for (auto& t : cfg.Q) Qm[t.r * M + t.c] += t.v;
        for (auto& t : cfg.Nv) NvM[t.r * M + t.c] += t.v;
        for (auto& t : cfg.Ni) NiM[t.r * nv + t.c] += t.v;
        for (auto& t : cfg.bu) bu[t.r] += t.v;
        for (auto& t : cfg.bdc) bdc[t.r] += t.v;
        if (hasEc) for (auto& t : cfg.bEc) bec[t.r] += t.v;
        for (auto& t : cfg.d) dd[t.r] += t.v;
        for (int i = 0; i < M; ++i) for (int j = 0; j < M; ++j) {                // Cd = U Q
            double acc = 0; for (int q = 0; q < ns; ++q) acc += Um[i * ns + q] * Qm[q * M + j]; Cd[i * M + j] = acc; }
        Pu.assign(nv, 0); Pdc.assign(nv, 0); Pec.assign(nv, 0); PU.assign(nv * ns, 0); Km.assign(nv * nv, 0); syncKmT();
        Su.assign(ns, 0); Sdc.assign(ns, 0); Sec.assign(ns, 0); Dec = 0.0; SU.assign(ns * ns, 0); SN.assign(ns * nv, 0); DU.assign(ns, 0); DN.assign(nv, 0);
        s.assign(ns, 0); s2.assign(ns, 0); v.assign(nv, 0); vdc.assign(nv, 0); vn.assign(nv, 0); cur.assign(nv, 0); Ji.assign(nv * nv, 0);
        JiDc.assign(nv * nv, 0); Mschur.assign(nv * nv, 0); Yschur.assign(nv, 0); Sschur.assign(ns * nv, 0);
        dv.assign(nv, 0); xdc.assign(M, 0); pin.assign(nv, 0); pinPrev.assign(nv, 0); vEx.assign(nv, 0); vTan.assign(nv, 0); errEx = errTan = 0.0; pinOk = false; vprev.assign(nv, 0); vpp.assign(nv, 0); vJ.assign(nv, 0); dRef.assign(nv, 0); rRef.assign(nv, 0); Jf.assign(nv * nv, 0); jfOk = false; wiOk = false; keepWait = 0; keepBack = 1; Wi.assign(nv * nv, 0); WiK.assign(nv * nv, 0); syncWiT(); vsave.assign(nv, 0);
        curDc.assign(nv, 0); Bv.assign(nv, 0); Av.assign(nv * ns, 0); Blin.assign(ns, 0); Alin.assign(ns * ns, 0); Clin.assign(ns, 0);
        ds.assign(ns, 0); dvLin.assign(nv, 0); rfp.assign(nv, 0); invScale.assign(nv, 1.0 / VT);
        coreIsLin.assign(nv, 0); ncore = 0;
        McV.assign((size_t)nv * kMaxCore, 0); ScV.assign((size_t)ns * kMaxCore, 0);
        gtmp.assign(std::max(ns, nv) + 8, 0.0); gtmp2.assign(std::max(ns, nv) + 8, 0.0);
        linAllowed = (GMK_DK_FASTPATH != 0);
        if (cfg.hasEc) linAllowed = false;
        for (auto& d : dev) {
            if (d.kind == 1) invScale[d.k + 1] = 0.0;   // reverse-biased vbc is linear until collector saturation (v > 0.3 V)
            if (d.kind == 2) { invScale[d.k] = 0.0; coreIsLin[d.k] = 1; if (d.p[3] > 0.0) linAllowed = false; }
            if (d.kind != 1 && d.kind != 2) linAllowed = false;
        }
        gainAtReady = false;
#if GMK_DK_ENABLE_GAIN_AT
        prepareGainAt();
#endif
        pot.assign(std::max(cfg.npotgroups, 1), 0.5);
        for (int g = 0; g < cfg.npotgroups; ++g) { const double raw = potx ? potx[g] : (size_t(g) < cfg.pot0.size() ? cfg.pot0[g] : 0.5); pot[g] = std::isfinite(raw) ? std::min(std::max(raw, 0.0), 1.0) : 0.5; }
        fs = sampleRate;
        smwReserve();
        dcok = dc();
        dcStale = false;
        precomputeSmwAnchors();
        blkSetup();
        tblSetup();
    }

    // Opt-in scratch buffer allocation for gainAt() (call in prepare() off-thread if gainAt() will be used on audio thread).
    void prepareGainAt() {
        if (hasChain) { for (auto& st : subStages) st.prepareGainAt(); gainAtReady = true; return; }
        Wl.assign(nv * nv, 0); Gu.assign(nv, 0); GU.assign(nv * ns, 0); JG.assign(nv * (ns + 1), 0); wpiv.assign(nv, 0);
        Al.assign(ns * ns, 0); Zl.assign(ns * ns, 0); Bl.assign(ns, 0); Cl.assign(ns, 0); zx.assign(ns, 0);
        gainAtReady = true;
    }

    // Strictly real-time safe state reset: 0 heap allocations, 0 dc() / M x M LU calls.
    void resetStatesToDC() noexcept {
        ecVal = 0.0;
        if (hasChain) { for (auto& st : subStages) st.resetStatesToDC(); return; }
        s = sdc;
        v = vdc; ++tkGen;
#if GMK_PORT_BLOCKS_ON
        blkLive = false;
#endif
        vprev = vdc; vpp = vdc; pinOk = false; errEx = errTan = 0.0;
        for (size_t i = 0; i < dev.size(); ++i)
            std::copy(std::begin(devdc[i].p), std::end(devdc[i].p), std::begin(dev[i].p));
        for (int k = 0; k < kMaxCore; ++k) xPrev[k] = 0.0;
        luValid = false; wiOk = false; jfOk = false; curOk = false;
        ordOk = false;                                                         // the same output after every reset, to the bit
        vecDrop();
        keepWait = 0; keepBack = 1; keepHits = 0;
        if (tblOn) tblInit();
    }

    // Audio-thread safe resetToDC() delegates to resetStatesToDC() (never calls dc()).
    void resetToDC() noexcept { resetStatesToDC(); }

    // Port table (Config::tables): tableOn() = this Model reads the table, not Newton. setTable(false/true) switches (A/B tests, off-thread; resets the state).
    bool tableOn() const noexcept {
        if (hasChain) { for (const auto& st : subStages) if (st.tableOn()) return true; return false; }
        return tblOn;
    }
    void setTable(bool on) noexcept {
        if (hasChain) { for (auto& st : subStages) st.setTable(on); return; }
        tblOn = on && tblHas();
        if (tblOn) tblRebindPot();
        resetStatesToDC();
    }

    // Off-thread only: full DC operating-point re-solve (e.g. after moving a DC bias pot during prepare).
    bool recomputeDC() {
        if (hasChain) { bool ok = true; for (auto& st : subStages) { ok &= st.recomputeDC(); dcCalls += 1; } dcok = ok; dcStale = false; return ok; }
        if (!c) { dcok = false; dcStale = false; return false; }
        dcok = dc();
#if GMK_PORT_BLOCKS_ON
        blkLive = false;
#endif
        if (c && c->dcOutSubtract != 0.0 && std::isfinite(ydc)) dcOutOff = ydc;
        if (tblOn) { tblRebindPot(); tblInit(); }
        dcStale = false;
        return dcok;
    }

    // Strictly RT-safe pot update: noexcept, 0 allocs, never falls back to full M x M LU rebuild().
    void setPotsRt(const double* potx) noexcept {
        if (!potx) return;
        if (hasChain) {
            for (auto& st : subStages) if (st.c && st.c->npotgroups > 0) st.setPotsRt(potx);
            dcStale = true;
            return;
        }
        if (!c) return;
        if (npe > kMaxSmwPots || c->npotgroups > kMaxSmwPots) { ++fails; return; }
        double potSan[kMaxSmwPots];
        const int ngSave = std::min(c->npotgroups, kMaxSmwPots);
        for (int g = 0; g < ngSave; ++g) {
            const double raw = potx[g];
            if (!std::isfinite(raw)) {
                ++fails;
                potSan[g] = pot[size_t(g)];
            } else {
                potSan[g] = std::min(std::max(raw, 0.0), 1.0);
            }
        }
        if (potx != pot.data()) {
            bool anyChanged = false;
            for (const auto& p : c->pots) {
                if (p.group >= 0 && p.group < ngSave && std::fabs(potSan[p.group] - pot[size_t(p.group)]) > 1e-12) {
                    anyChanged = true; break;
                }
            }
            if (!anyChanged) return;
        }
        double potPrev[kMaxSmwPots];
        for (int g = 0; g < ngSave; ++g) potPrev[g] = pot[size_t(g)];
        for (int g = 0; g < ngSave; ++g) pot[size_t(g)] = potSan[g];
        bool ok = false;
        if (nAnchors > 0) {
            int best = 0; double bestDist = 1e30;
            for (int a = 0; a < nAnchors; ++a) {
                double dmax = 0.0;
                for (int g = 0; g < c->npotgroups; ++g) dmax = std::max(dmax, std::fabs(pot[size_t(g)] - anchors[a].potRef[size_t(g)]));
                if (dmax < bestDist) { bestDist = dmax; best = a; }
            }
            ok = smwUpdateFrom(anchors[best]);
        }
        if (!ok) {
            ++fails;                                                        // the knob did not move: never without a sign
            for (int g = 0; g < ngSave; ++g) pot[size_t(g)] = potPrev[g];
            return;
        }
        buildLinear();
        if (tblOn && tblBasis) tblRebindPot();
        luValid = false;
        dcStale = true;
    }

    // Pot change: uses SMW low-rank update (0 allocs, 0 full M x M LU) when an anchor covers potx.
    // Pass allowRebuild=false on the audio thread to forbid full M x M LU fallback.
    void setPots(const double* potx, bool allowRebuild = true) {
        if (!potx) return;
        if (!allowRebuild) { setPotsRt(potx); return; }
        if (hasChain) {
            for (auto& st : subStages) if (st.c && st.c->npotgroups > 0) st.setPots(potx, allowRebuild);
            dcStale = true;
            return;
        }
        if (!c) return;
        for (int g = 0; g < c->npotgroups; ++g) {
            const double raw = potx[g];
            if (!std::isfinite(raw)) { ++fails; continue; }
            pot[size_t(g)] = std::min(std::max(raw, 0.0), 1.0);
        }
        bool ok = false;
        if (!hasEc && nAnchors > 0) {
            int best = 0; double bestDist = 1e30;
            for (int a = 0; a < nAnchors; ++a) {
                double dmax = 0.0;
                for (int g = 0; g < c->npotgroups; ++g) dmax = std::max(dmax, std::fabs(pot[size_t(g)] - anchors[a].potRef[size_t(g)]));
                if (dmax < bestDist) { bestDist = dmax; best = a; }
            }
            if (bestDist <= kSmwSpan) ok = smwUpdateFrom(anchors[best]);
        }
        if (!ok) {
            rebuild(2 * fs);
            if (!hasEc && nAnchors == 0 && npe > 0 && npe <= kMaxSmwPots) {
                makeSmwRef(anchors[0]);
                nAnchors = 1;
            }
        }
        buildLinear();
        if (tblOn && tblBasis) tblRebindPot();
        luValid = false;
        dcStale = true;
    }

    double gainAt(double f) {
        if (hasChain) { double g = 1.0; for (auto& st : subStages) g *= st.gainAt(f); return g; }
        if (!c || !(fs > 0.0) || !std::isfinite(fs) || !std::isfinite(f)) return 0.0;
        if (!gainAtReady) prepareGainAt();
        evalDc(vdc.data(), cur.data(), Ji.data());
        const int n = nv;
        for (int q = 0; q < n; ++q) for (int j = 0; j < n; ++j) {           // W = I + Km Ji
            double a = 0; for (int l = blk[j]; l < blk[j] + bsz[j]; ++l) a += Km[q * n + l] * Ji[l * n + j];
            Wl[q * n + j] = a + (q == j ? 1.0 : 0.0);
        }
        for (int k = 0; k < n; ++k) {                                       // LU with partial pivoting
            int pv = k; double best = std::fabs(Wl[k * n + k]);
            for (int i = k + 1; i < n; ++i) if (std::fabs(Wl[i * n + k]) > best) { best = std::fabs(Wl[i * n + k]); pv = i; }
            wpiv[k] = pv; if (pv != k) for (int j = 0; j < n; ++j) std::swap(Wl[k * n + j], Wl[pv * n + j]);
            double d = Wl[k * n + k]; if (d == 0.0) Wl[k * n + k] = d = 1e-30;
            for (int i = k + 1; i < n; ++i) { double fct = (Wl[i * n + k] /= d); if (fct != 0) for (int j = k + 1; j < n; ++j) Wl[i * n + j] -= fct * Wl[k * n + j]; }
        }
        auto wsolve = [&](double* b) {
            for (int k = 0; k < n; ++k) if (wpiv[k] != k) std::swap(b[k], b[wpiv[k]]);
            for (int i = 0; i < n; ++i) { double a = b[i]; for (int j = 0; j < i; ++j) a -= Wl[i * n + j] * b[j]; b[i] = a; }
            for (int i = n - 1; i >= 0; --i) { double a = b[i]; for (int j = i + 1; j < n; ++j) a -= Wl[i * n + j] * b[j]; b[i] = a / Wl[i * n + i]; }
        };
        for (int q = 0; q < n; ++q) Gu[q] = Pu[q];                          // v = W^-1 (Pu u + PU s)
        if (n) wsolve(Gu.data());
        for (int j = 0; j < ns; ++j) { for (int q = 0; q < n; ++q) dv[q] = PU[q * ns + j]; if (n) wsolve(dv.data()); for (int q = 0; q < n; ++q) GU[q * ns + j] = dv[q]; }
        for (int q = 0; q < n; ++q) {                                       // JG = Ji [Gu GU]
            for (int j = 0; j <= ns; ++j) {
                double a = 0;
                for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) a += Ji[q * n + l] * (j == 0 ? Gu[l] : GU[l * ns + j - 1]);
                JG[q * (ns + 1) + j] = a;
            }
        }
        double Dl = Du; for (int q = 0; q < n; ++q) Dl -= DN[q] * JG[q * (ns + 1)];
        for (int a = 0; a < ns; ++a) {
            double b = Su[a]; for (int q = 0; q < n; ++q) b -= SN[a * n + q] * JG[q * (ns + 1)]; Bl[a] = b;
            double cl_ = DU[a]; for (int q = 0; q < n; ++q) cl_ -= DN[q] * JG[q * (ns + 1) + 1 + a]; Cl[a] = cl_;
            for (int j = 0; j < ns; ++j) { double x = SU[a * ns + j]; for (int q = 0; q < n; ++q) x -= SN[a * n + q] * JG[q * (ns + 1) + 1 + j]; Al[a * ns + j] = x; }
        }
        const std::complex<double> z = std::polar(1.0, 2.0 * 3.14159265358979323846 * f / fs);
        for (int i = 0; i < ns; ++i) { for (int j = 0; j < ns; ++j) Zl[i * ns + j] = -Al[i * ns + j]; Zl[i * ns + i] += z; zx[i] = Bl[i]; }
        for (int k = 0; k < ns; ++k) {                                      // (zI - Al) x = Bl, complex Gauss with pivoting
            int pv = k; double best = std::abs(Zl[k * ns + k]);
            for (int i = k + 1; i < ns; ++i) if (std::abs(Zl[i * ns + k]) > best) { best = std::abs(Zl[i * ns + k]); pv = i; }
            if (pv != k) { for (int j = 0; j < ns; ++j) std::swap(Zl[k * ns + j], Zl[pv * ns + j]); std::swap(zx[k], zx[pv]); }
            std::complex<double> d = Zl[k * ns + k]; if (d == 0.0) Zl[k * ns + k] = d = 1e-30;
            for (int i = k + 1; i < ns; ++i) { const std::complex<double> fct = Zl[i * ns + k] / d; if (fct != 0.0) { for (int j = k + 1; j < ns; ++j) Zl[i * ns + j] -= fct * Zl[k * ns + j]; zx[i] -= fct * zx[k]; } }
        }
        for (int i = ns - 1; i >= 0; --i) { std::complex<double> a = zx[i]; for (int j = i + 1; j < ns; ++j) a -= Zl[i * ns + j] * zx[j]; zx[i] = a / Zl[i * ns + i]; }
        std::complex<double> h = Dl; for (int i = 0; i < ns; ++i) h += Cl[i] * zx[i];
        return std::abs(h);
    }

    // Largest input (V) the Newton solver takes, the limit of the tube kernel too. One rounding step of 1e9 is 1e-7, above the 1e-8 the residual must reach: from about 1e19 the
    // residual of a diode clipper rounded to 0 far from any solution, that point was committed, and the circuit rang or was refused for ever after one such sample.
    static constexpr double kMaxIn = 1e9;
    double processSample(double u) noexcept { return process(u); }

    double process(double u) noexcept {
        if (!(std::fabs(u) < kMaxIn)) { ++samples; ++fails; return 0.0; }         // NaN, Inf or absurd: refused before the table/solver, state and solution stay
        if (tblOn) return tblProcess(u);
        if (nv == 0 && !hasChain) {
            const double y = Du * u + Ddc + (hasEc ? Dec * ecVal : 0.0) + dot(DU.data(), s.data(), ns);
            double* __restrict sn = s2.data();
            const double* __restrict sp = s.data();
            const double* __restrict su = SU.data();
            bool ok = std::isfinite(y);
            for (int i = 0; i < ns; ++i) {
                double a = Su[i] * u + Sdc[i] + (hasEc ? Sec[i] * ecVal : 0.0);
                const double* __restrict row = su + size_t(i) * size_t(ns);
                for (int j = 0; j < ns; ++j) a += row[j] * sp[j];
                sn[i] = a;
                ok &= std::isfinite(a);
            }
            ++samples;
            if (!ok) { ++fails; return 0.0; }                       // keep the last good state (same rule as commitCh in processStereo)
            std::swap(s, s2);
            return y;
        }
        if (hasChain) {
            double x = u;
            long f = 0, it = 0, stepIt = 0;
            for (auto& st : subStages) {
                const long it0 = st.iters;
                x = st.process(x) - st.dcOutOffset();
                stepIt += (st.iters - it0);
                f += st.fails;
                it += st.iters;
            }
            fails = f; iters = it; if (stepIt > maxit) maxit = stepIt; ++samples;
            return x;
        }
        if (linReady) {
            for (int i = 0; i < ns; ++i) ds[i] = s[i] - sdc[i];
            gemv(Av.data(), nv, ns, ds.data(), gtmp.data(), hasAvx2);
            for (int q = 0; q < nv; ++q) dvLin[q] = Bv[q] * u + gtmp[q];
            double x[kMaxCore];
            const bool coreOk = solveCores(x);
            double dvmax = coreOk ? 0.0 : 10.0;
            for (int q = 0; q < nv && dvmax < kActiveTheta; ++q) {
                double d = dvLin[q];
                for (int ci = 0; ci < ncore; ++ci) d -= McV[q * kMaxCore + ci] * x[ci];
                rfp[q] = d;
                const double sc = invScale[q];
                if (sc > 0.0) dvmax = std::max(dvmax, std::fabs(d) * sc);
                else if (!coreIsLin[q] && vdc[q] + d > 0.3) dvmax = 10.0;
            }
            if (dvmax < kActiveTheta) {
                double y = ydc + Dlin * u + dot(Clin.data(), ds.data(), ns);
                for (int ci = 0; ci < ncore; ++ci) y += Yc[ci] * x[ci];
                ++samples;
                gemv(Alin.data(), ns, ns, ds.data(), gtmp.data(), hasAvx2);
                if (ncore == 2) {                                              // same operation order as the generic loop below
                    const double x0 = x[0], x1 = x[1];
                    for (int i = 0; i < ns; ++i) {
                        double a = sdc[i] + Blin[i] * u + gtmp[i];
                        a += ScV[i * kMaxCore] * x0; a += ScV[i * kMaxCore + 1] * x1;
                        s2[i] = a;
                    }
                } else for (int i = 0; i < ns; ++i) {
                    double a = sdc[i] + Blin[i] * u + gtmp[i];
                    for (int ci = 0; ci < ncore; ++ci) a += ScV[i * kMaxCore + ci] * x[ci];
                    s2[i] = a;
                }
                bool ok = std::isfinite(y);                                    // a NaN input passes the dvmax test (std::max drops NaN)
                for (int i = 0; i < ns; ++i) ok &= std::isfinite(s2[i]);
                if (!ok) { ++fails; return 0.0; }                              // keep the last good state
                std::swap(s, s2);
                for (int q = 0; q < nv; ++q) { vpp[q] = vprev[q]; vprev[q] = v[q]; v[q] = vdc[q] + rfp[q]; }
                for (int ci = 0; ci < ncore; ++ci) xPrev[ci] = x[ci];
                pinOk = false;
                return y;
            }
            // Active-Set Schur-Complement Newton on ports exceeding theta = GMK_DK_FAST_THETA (Vt)
            if (nv <= kMaxActive) {
                double yAct = 0.0;
                if (solveActiveSet(u, yAct)) { pinOk = false; return yAct; }
            }
            for (int ci = 0; ci < ncore; ++ci) xPrev[ci] = 0.0;
        }
        return processFullNewton(u);
    }

    double processFullNewton(double u) noexcept {
        if (!c) { ++fails; return 0.0; }
        if (!(std::fabs(u) < kMaxIn)) { refuse(); return 0.0; }
        { double yl, yr; if (!hasEc && tkp.on && tubeStep(*this, u, u, yl, yr)) return yl; }
#ifdef GMK_VEC_NEWTON
        if (vec.on && !hasEc && ns < 32) return vecProcess(u);
#endif
        gemv(PU.data(), nv, ns, s.data(), gtmp.data(), hasAvx2);
        for (int q = 0; q < nv; ++q) pin[q] = Pu[q] * u + Pdc[q] + (hasEc ? Pec[q] * ecVal : 0.0) + gtmp[q];
        if (!solveNonlinearStep()) {
            refuse();
            return 0.0;
        }
        const double y = Du * u + Ddc + (hasEc ? Dec * ecVal : 0.0) + dot(DU.data(), s.data(), ns) - dot(DN.data(), cur.data(), nv);
        gemv(SU.data(), ns, ns, s.data(), gtmp.data(), hasAvx2);
        gemv(SN.data(), ns, nv, cur.data(), gtmp2.data(), hasAvx2);
        bool sOk = std::isfinite(y) && std::fabs(y) < 1e6;
        for (int i = 0; i < ns; ++i) {
            const double sn = Su[i] * u + Sdc[i] + (hasEc ? Sec[i] * ecVal : 0.0) + gtmp[i] - gtmp2[i];
            s2[i] = sn;
            sOk &= std::isfinite(sn) && std::fabs(sn) < 1e7;
        }
        if (sOk) {
            std::swap(s, s2); advanceDevices(); refusedRun = 0;
            return y;
        }
        refuse();
        return 0.0;
    }

    // A refused sample keeps the last state. When that state itself drives the output over the ceiling (a 2.4e6 V sample left a capacitor charged: accepted, and the next output was
    // over 1e6 V), every later sample is refused too, and the model was silent until somebody reset it. So many good inputs refused in a row: start again from DC.
    static constexpr int kMaxRefused = 64;
    int refusedRun = 0;
    void refuse() noexcept {
        ++fails;
        if (++refusedRun < kMaxRefused) return;
        const double ec = ecVal; resetStatesToDC(); ecVal = ec; refusedRun = 0;
    }

    long tubeKernelIters() const noexcept { long n = tkp.iters; for (const auto& st : subStages) n += st.tubeKernelIters(); return n; }      // 0 = the kernel never ran (CPU, circuit, no Highway headers)

    // Both channels of a two-tube stage in one Newton (01b_tubes.h). R = *this: mono, the channel twice. False: this pair, input or CPU is not for the kernel, or
    // 24 iterations were not enough; nothing is written then and the scalar solver takes the sample from the same last solution.
    bool tubeStep(Model& R, double uL, double uR, double& yL, double& yR) noexcept {
#ifdef GMK_TK_ON
        const bool two = &R != this;
        if (tkMat != tkp.matL || R.tkMat != tkp.matR || tkp.peer != &R) {       // matrices moved (pots, prepare) or a new pair: same circuit on both sides?
            if (!tkp.lin || c != R.c || pot != R.pot || std::fabs(fs - R.fs) >= 1e-9 || R.nv != nv) return false;
            tkp.matL = tkMat; tkp.matR = R.tkMat;
        }
        if (tkGen != tkp.genL || R.tkGen != tkp.genR || tkp.peer != &R) {       // another path moved the voltages (reset, scalar solver): restart the predictor from them
            tkp.seed(v.data(), R.v.data()); tkp.genL = tkGen; tkp.genR = R.tkGen; tkp.peer = &R;
        }
        TubeIO x{s.data(), R.s.data(), uL, uR, s2.data(), R.s2.data(), 0.0, 0.0, false, false};
        const long it0 = tkp.iters;
        if (!(std::fabs(uL) < 1e9 && std::fabs(uR) < 1e9) || !tubeRun(tkp, x, hasAvx2)) {      // NaN, Inf, absurd input: the scalar path and its state guard
            for (Model* m : {this, &R}) { m->vprev = m->v; m->vpp = m->v; m->luValid = false; m->pinOk = false; ++m->tkGen; }
            return false;
        }
        tkp.lastV(v.data(), two ? R.v.data() : v.data());
        const long it = tkp.iters - it0;
        auto commit = [it](Model& m, bool ok, double& y) noexcept { ++m.samples; m.iters += it; m.maxit = std::max(m.maxit, it); if (ok) { std::swap(m.s, m.s2); m.refusedRun = 0; } else { m.refuse(); y = 0.0; } };
        yL = x.yL; yR = x.yR; commit(*this, x.okL, yL); if (two) commit(R, x.okR, yR);
        return true;
#else
        (void)R; (void)uL; (void)uR; (void)yL; (void)yR; return false;
#endif
    }

    // 0.16.23: paired stereo SIMD (AVX2+FMA when the CPU has it, else SSE2 __m128d on x86_64, NEON float64x2_t on ARM64) — reads shared circuit matrices ONCE for both L & R.
    // Supports partitioned chains (hasChain) stage-by-stage; falls back to scalar process() if topologies differ or exceed stack bounds.
    void processStereo(Model& R, double uL, double uR, double& yL, double& yR) noexcept {
        auto commitCh = [](Model& ch, double& y) noexcept {
            const double yMax = ch.nv > 0 ? 1e6 : HUGE_VAL, sMax = ch.nv > 0 ? 1e7 : HUGE_VAL;     // same limits as mono: processFullNewton (nv > 0), isfinite only (nv == 0)
            bool ok = std::fabs(y) < yMax;                                                         // false for NaN and Inf too
            for (int i = 0; ok && i < ch.ns; ++i) ok = std::fabs(ch.s2[i]) < sMax;
            if (ok) { std::swap(ch.s, ch.s2); ch.advanceDevices(); ch.refusedRun = 0; }
            else { ch.refuse(); y = 0.0; }
        };
        if (!(std::fabs(uL) < kMaxIn && std::fabs(uR) < kMaxIn)) { yL = process(uL); yR = R.process(uR); return; }      // each channel decides for itself
        if (tblOn && R.tblOn && c == R.c && tblK == R.tblK && tblR == R.tblR && tblN == R.tblN && ns == R.ns && tblN1 <= kMaxTblN1 && pot == R.pot && std::fabs(fs - R.fs) < 1e-9 && tblPotGrp == R.tblPotGrp) {
            tblProcessStereo(R, uL, uR, yL, yR); return;
        }
        if (tblOn || R.tblOn) { yL = process(uL); yR = R.process(uR); return; }
        if (nv == 0 && !hasChain) {
#ifdef GMK_KMT_AVX2
            if (hasAvx2 && !hasEc && !R.hasEc && c == R.c && pot == R.pot && std::fabs(fs - R.fs) < 1e-9 && !R.hasChain && !linReady && !R.linReady && R.nv == 0 && ns == R.ns && ns <= 32) {
                stereoOutStateColAvx2(Du, Ddc, DU.data(), nullptr, SUT, nullptr, SuP, SdcP,
                                      s.data(), R.s.data(), nullptr, nullptr, uL, uR, yL, yR, s2.data(), R.s2.data(), 0, ns);
                commitCh(*this, yL); commitCh(R, yR);
                ++samples; ++R.samples;
                return;
            }
#endif
            yL = process(uL); yR = R.process(uR); return;
        }
        if (hasChain && R.hasChain && subStages.size() == R.subStages.size()) {
            double xL = uL, xR = uR;
            long fL = 0, itL = 0, stItL = 0, fR = 0, itR = 0, stItR = 0;
            for (size_t i = 0; i < subStages.size(); ++i) {
                auto& sA = subStages[i]; auto& sB = R.subStages[i];
                const long it0L = sA.iters, it0R = sB.iters;
                sA.processStereo(sB, xL, xR, xL, xR);
                xL -= sA.dcOutOff; xR -= sB.dcOutOff;
                stItL += (sA.iters - it0L); fL += sA.fails; itL += sA.iters;
                stItR += (sB.iters - it0R); fR += sB.fails; itR += sB.iters;
            }
            fails = fL; iters = itL; if (stItL > maxit) maxit = stItL; ++samples;
            R.fails = fR; R.iters = itR; if (stItR > R.maxit) R.maxit = stItR; ++R.samples;
            yL = xL; yR = xR;
            return;
        }
        if (!hasEc && !R.hasEc && tkp.on && !linReady && !R.linReady && tubeStep(R, uL, uR, yL, yR)) return;
#if defined(GMK_X64_AVX2) || defined(GMK_ARM64_NEON)
        if (c != R.c || pot != R.pot || std::fabs(fs - R.fs) >= 1e-9 || hasChain || R.hasChain || hasEc || R.hasEc || linReady || R.linReady || nv <= 0 || nv != R.nv || ns != R.ns || ns > 32 || nv > 16) {
            yL = process(uL); yR = R.process(uR); return;
        }
#ifdef GMK_X64_AVX2
        if (hasAvx2) {
#ifdef GMK_KMT_AVX2
            stereoPinColAvx2(PUT, PuP, PdcP, s.data(), R.s.data(), uL, uR, pin.data(), R.pin.data(), nv, ns);
            const bool okL = solveNonlinearStep();
            const bool okR = R.solveNonlinearStep();
            stereoOutStateColAvx2(Du, Ddc, DU.data(), DN.data(), SUT, SNT, SuP, SdcP,
                                  s.data(), R.s.data(), cur.data(), R.cur.data(), uL, uR, yL, yR, s2.data(), R.s2.data(), nv, ns);
#else
            stereoPinAvx2(PU.data(), Pu.data(), Pdc.data(), s.data(), R.s.data(), uL, uR, pin.data(), R.pin.data(), nv, ns);
            const bool okL = solveNonlinearStep();
            const bool okR = R.solveNonlinearStep();
            stereoOutStateAvx2(Du, Ddc, DU.data(), DN.data(), SU.data(), SN.data(), Su.data(), Sdc.data(),
                               s.data(), R.s.data(), cur.data(), R.cur.data(), uL, uR, yL, yR, s2.data(), R.s2.data(), nv, ns);
#endif
            if (okL) commitCh(*this, yL); else { refuse(); yL = 0.0; }
            if (okR) commitCh(R, yR); else { R.refuse(); yR = 0.0; }
            return;
        }
        using V2 = __m128d;
        auto vset = [](double a, double b) noexcept -> V2 { return _mm_set_pd(b, a); };
        auto vspl = [](double a) noexcept -> V2 { return _mm_set1_pd(a); };
        auto vadd = [](V2 a, V2 b) noexcept -> V2 { return _mm_add_pd(a, b); };
        auto vsub = [](V2 a, V2 b) noexcept -> V2 { return _mm_sub_pd(a, b); };
        auto vmul = [](V2 a, V2 b) noexcept -> V2 { return _mm_mul_pd(a, b); };
        auto vsto = [](double* dst, V2 vv_) noexcept { _mm_store_pd(dst, vv_); };
#else
        using V2 = float64x2_t;
        auto vset = [](double a, double b) noexcept -> V2 { double t[2] = {a, b}; return vld1q_f64(t); };
        auto vspl = [](double a) noexcept -> V2 { return vdupq_n_f64(a); };
        auto vadd = [](V2 a, V2 b) noexcept -> V2 { return vaddq_f64(a, b); };
        auto vsub = [](V2 a, V2 b) noexcept -> V2 { return vsubq_f64(a, b); };
        auto vmul = [](V2 a, V2 b) noexcept -> V2 { return vmulq_f64(a, b); };
        auto vsto = [](double* dst, V2 vv_) noexcept { vst1q_f64(dst, vv_); };
#endif
        const V2 uVec = vset(uL, uR);
        alignas(16) V2 sp[32];
        const double* __restrict sL = s.data();
        const double* __restrict sR = R.s.data();
        for (int j = 0; j < ns; ++j) sp[j] = vset(sL[j], sR[j]);

        const double* __restrict pPU = PU.data();
        const double* __restrict pPu = Pu.data();
        const double* __restrict pPdc = Pdc.data();
        for (int q = 0; q < nv; ++q) {
            V2 acc = vadd(vmul(vspl(pPu[q]), uVec), vspl(pPdc[q]));
            const double* __restrict row = pPU + (size_t)q * ns;
            for (int j = 0; j < ns; ++j) acc = vadd(acc, vmul(vspl(row[j]), sp[j]));
            alignas(16) double tmp[2]; vsto(tmp, acc);
            pin[q] = tmp[0]; R.pin[q] = tmp[1];
        }

        const bool okL = solveNonlinearStep();
        const bool okR = R.solveNonlinearStep();

        alignas(16) V2 cp[16];
        const double* __restrict curL = cur.data();
        const double* __restrict curR = R.cur.data();
        for (int q = 0; q < nv; ++q) cp[q] = vset(curL[q], curR[q]);

        V2 yVec = vadd(vmul(vspl(Du), uVec), vspl(Ddc));
        const double* __restrict pDU = DU.data();
        const double* __restrict pDN = DN.data();
        for (int j = 0; j < ns; ++j) yVec = vadd(yVec, vmul(vspl(pDU[j]), sp[j]));
        for (int q = 0; q < nv; ++q) yVec = vsub(yVec, vmul(vspl(pDN[q]), cp[q]));
        alignas(16) double ytmp[2]; vsto(ytmp, yVec);
        yL = ytmp[0]; yR = ytmp[1];

        const double* __restrict pSU = SU.data();
        const double* __restrict pSN = SN.data();
        const double* __restrict pSu = Su.data();
        const double* __restrict pSdc = Sdc.data();
        double* __restrict s2L = s2.data();
        double* __restrict s2R = R.s2.data();
        for (int i = 0; i < ns; ++i) {
            V2 acc = vadd(vmul(vspl(pSu[i]), uVec), vspl(pSdc[i]));
            const double* __restrict rowS = pSU + (size_t)i * ns;
            for (int j = 0; j < ns; ++j) acc = vadd(acc, vmul(vspl(rowS[j]), sp[j]));
            const double* __restrict rowN = pSN + (size_t)i * nv;
            for (int q = 0; q < nv; ++q) acc = vsub(acc, vmul(vspl(rowN[q]), cp[q]));
            alignas(16) double stmp[2]; vsto(stmp, acc);
            s2L[i] = stmp[0]; s2R[i] = stmp[1];
        }
        if (okL) commitCh(*this, yL); else { refuse(); yL = 0.0; }
        if (okR) commitCh(R, yR); else { R.refuse(); yR = 0.0; }
#else
        yL = process(uL); yR = R.process(uR);
#endif
    }

private:
    std::vector<double> vEx, vTan, pinPrev;                       // the two first guesses, port sources of the previous sample
    double errEx = 0.0, errTan = 0.0;                             // running error of each guess
    bool pinOk = false;
    void luSolve(double* b) const noexcept {
#ifdef GMK_DK_NV_ONLY                                                  // os-pick trial builds: one circuit, one size, a third of the compile time
        luSolveN<GMK_DK_NV_ONLY>(b); return;
#else
        switch (nv) {
            case 1: luSolveN<1>(b); break; case 2: luSolveN<2>(b); break; case 3: luSolveN<3>(b); break; case 4: luSolveN<4>(b); break;
            case 5: luSolveN<5>(b); break; case 6: luSolveN<6>(b); break; case 7: luSolveN<7>(b); break; case 8: luSolveN<8>(b); break;
            case 9: luSolveN<9>(b); break; case 10: luSolveN<10>(b); break; case 11: luSolveN<11>(b); break; case 12: luSolveN<12>(b); break;
            case 13: luSolveN<13>(b); break; case 14: luSolveN<14>(b); break; case 15: luSolveN<15>(b); break; case 16: luSolveN<16>(b); break;
            default: luSolveN<0>(b);
        }
#endif
    }
    void wiMul(const double* __restrict x, double* __restrict y) const noexcept {
#if defined(GMK_KMT_AVX2)
        if (hasAvx2 && nv >= 1 && nv <= 16) {
            switch (nv) {
                case 1: gemvT_N_avx2<1>(WiT, x, y); return; case 2: gemvT_N_avx2<2>(WiT, x, y); return;
                case 3: gemvT_N_avx2<3>(WiT, x, y); return; case 4: gemvT_N_avx2<4>(WiT, x, y); return;
                case 5: gemvT_N_avx2<5>(WiT, x, y); return; case 6: gemvT_N_avx2<6>(WiT, x, y); return;
                case 7: gemvT_N_avx2<7>(WiT, x, y); return; case 8: gemvT_N_avx2<8>(WiT, x, y); return;
                case 9: gemvT_N_avx2<9>(WiT, x, y); return; case 10: gemvT_N_avx2<10>(WiT, x, y); return;
                case 11: gemvT_N_avx2<11>(WiT, x, y); return; case 12: gemvT_N_avx2<12>(WiT, x, y); return;
                case 13: gemvT_N_avx2<13>(WiT, x, y); return; case 14: gemvT_N_avx2<14>(WiT, x, y); return;
                case 15: gemvT_N_avx2<15>(WiT, x, y); return; case 16: gemvT_N_avx2<16>(WiT, x, y); return;
                default: break;
            }
        }
#endif
        const double* __restrict W = Wi.data();
        for (int i = 0; i < nv; ++i) {
            double a = 0.0;
            for (int j = 0; j < nv; ++j) a += W[size_t(i) * size_t(nv) + size_t(j)] * x[j];
            y[i] = a;
        }
    }
    inline bool solveNonlinearStep() noexcept {
#if GMK_PORT_BLOCKS_ON
        if (blkOn && blkGood) {
            if (blkSolve()) return true;
            ++blkFallbacks; blkLive = false; luValid = false; pinOk = false;     // dense solver for this sample, from the last solution
        }
#endif
#ifdef GMK_VEC_NEWTON
        if (vec.on && vecStep()) return true;
#endif
        return solvePorts();
    }
    bool solvePorts() noexcept {
        // 0.16.25: first guess of the sample. Extrapolation of the last 3 solutions is free and exact enough on slow signals. When it is not (fast or clipped
        // signal: the estimate after one Newton step is above the tolerance), solve the last LU for the known change of the port sources instead: it costs one
        // substitution and saves 1-3 device evaluations (MP573 at 96 kHz: -42 % instructions at clip, -15 % at 15 kHz). Only the start moves, not the solution.
        bool tang = false;
        for (int q = 0; q < nv; ++q) vEx[q] = kStepTol > 0.0 ? 3 * (v[q] - vprev[q]) + vpp[q] : 2 * v[q] - vprev[q];
        if (kStepTol > 0.0 && luValid && pinOk && 0.5 * errEx > kStepTol && errTan <= errEx) {
            if (wiOk) {
                for (int q = 0; q < nv; ++q) dRef[q] = pinPrev[q] - pin[q];
                wiMul(dRef.data(), vTan.data());
            } else {
                for (int q = 0; q < nv; ++q) vTan[q] = pinPrev[q] - pin[q];              // Jlu = -(I + Km J)
                luSolve(vTan.data());
            }
            tang = true;
            for (int q = 0; q < nv; ++q) {
                const double vtq = (vTan[q] += v[q]);
                tang &= std::isfinite(vtq) && std::fabs(vtq) < 1e5;
            }
        }
        for (int q = 0; q < nv; ++q) { vn[q] = tang ? vTan[q] : vEx[q]; vpp[q] = vprev[q]; vprev[q] = v[q]; pinPrev[q] = pin[q]; }
        pinOk = true;
        limit(vn.data(), v.data()); std::swap(v, vn);
        curOk = false;
        bool ok = true;
        const int nUndamped = refusedRun > 0 ? 8 : 32;
        const int nDamped = refusedRun >= 4 ? 8 : (refusedRun > 0 ? 16 : 40);
        if (!newton(pin.data(), nUndamped, GMK_DK_NEWTON_TOL, false, kStepTol)) {
            v = vprev; luValid = false; --fails; --samples;
            const bool rescued = newton(pin.data(), nDamped, GMK_DK_NEWTON_TOL, true) || (refusedRun == 0 && sourceStep());
            if (!rescued) {
                --fails;
                v = vprev; curOk = false; ok = false;
            }
        }
        {
            bool vOk = true;
            for (int q = 0; q < nv; ++q) vOk &= std::isfinite(v[size_t(q)]) && std::fabs(v[size_t(q)]) < 1e5;
            if (!vOk) { v = vprev; luValid = false; curOk = false; ok = false; }
        }
        double eE = 0.0, eT = 0.0;                                         // curvature x distance^2 = volts left after one Newton step from that guess
        for (int q = 0; q < nv; ++q) {
            const double a = v[q] - vEx[q]; eE = std::max(eE, curv[q] * a * a);
            if (tang) { const double b = v[q] - vTan[q]; eT = std::max(eT, curv[q] * b * b); }
        }
        errEx += 0.25 * (eE + 1e-30 - errEx);                                  // + 1e-30: the average of an exact guess stays above the denormal range
        if (tang) errTan += 0.25 * (eT + 1e-30 - errTan); else errTan = 0.98 * errTan + 1e-30;      // an unused guess is tried again after a while
        if (!curOk) eval(v.data(), cur.data(), nullptr);
        return ok;
    }
    // Device memory (core with HYST, Chan core, opto cell) is state like s: call this only where s and s2 swap, so a refused sample moves neither. A new device with memory
    // keeps it in Dev::p and steps it here; resetStatesToDC() restores all of Dev::p.
    void advanceDevices() noexcept {
        if constexpr ((GMK_DEV_MASK & (1u << 2)) != 0)
            for (auto& d : dev) if (d.kind == 2 && d.p[3] > 0.0) { d.p[4] += (1.0 - std::exp(-1.0 / (fs * 0.002))) * (v[d.k] - d.p[4]); }
        if constexpr ((GMK_DEV_MASK & (1u << 12)) != 0)
            for (auto& d : dev) if (d.kind == 12) chanCommit(d, d.p[9] + v[d.k]);
        if constexpr ((GMK_DEV_MASK & (1u << 6)) != 0)
            for (auto& d : dev) if (d.kind == 6) {
                double ic = std::max(cur[d.k], 0.0), uc = d.p[10], tau = (ic > uc) ? d.p[7] : d.p[8];
                d.p[10] = uc + (1.0 - std::exp(-1.0 / (fs * std::max(tau, 1e-9)))) * (ic - uc);
                if (d.p[13] > 0.0 && d.p[11] > 0.0 && d.p[12] > 0.0) {
                    double uc2 = d.p[14], tau2 = (ic > uc2) ? d.p[11] : d.p[12];
                    d.p[14] = uc2 + (1.0 - std::exp(-1.0 / (fs * std::max(tau2, 1e-9)))) * (ic - uc2);
                }
            }
    }
public:

private:
    struct SmwAnchor {
        std::vector<double> potRef, gRef, WtZ, WtX0, LZp, LZd, LZs;
        std::vector<double> Pu0, Pdc0, PU0, Km0, DU0, DN0, Su0, Sdc0, SU0, SN0;
        double Du0 = 0, Ddc0 = 0;
    };

    bool hasChain = false;
    bool hasEc = false;
    double dcOutOff = 0.0;
    double Dec = 0.0;
    std::vector<Model> subStages;
    std::vector<double> G, Cd, A, X, Um, Qm, NvM, NiM, bu, bdc, bec, dd, pot, eqr, eqc, refr, refx;
    std::vector<int> piv, blk, bsz;
    std::vector<double> Wi, WiK;                                  // W^-1 and W^-1 Km of the kept LU, built once it has been reused
    bool wiOk = false;
    int keepWait = 0, keepBack = 1, keepHits = 0;                 // after a refused reuse, refactor for 1, 2, 4 .. 16 samples; build Wi/WiK after 2 consecutive reuses
    std::vector<double> Jf, dRef, rRef;                           // device slopes inside the kept LU, refinement work
    bool jfOk = false;                                            // Jlu/Jf belong to the current Km (0.16.21: an LU may outlive its sample)
    std::vector<double> vpp, vJ, curv, curvRev, vRevCut, revOva, revOvb; // predictor history, linearisation point, 1/V curvature scale & reverse-bias metadata
    std::vector<int> revPair;
    bool curOk = false;
    std::vector<double> vprev, vsave, vcrit, Jlu, sdc;
    std::vector<double> invd;                                              // 1 / diag(U) of Jlu (luSolve multiplies instead of dividing)
    std::vector<int> jpiv;
    bool luValid = false;
    bool ordOk = false;                                                    // KmP follows the current Km and jpiv
    std::vector<Dev> dev, devdc;
    std::vector<double> Pu, Pdc, Pec, PU, Km, Su, Sdc, Sec, SU, SN, DU, DN, s, s2, v, vdc, vn, cur, Ji, dv, xdc, pin;
    std::vector<double> JiDc, Mschur, Yschur, Sschur;
    std::vector<double> curDc, Bv, Av, Blin, Alin, Clin, ds, dvLin, invScale, rfp, gtmp, gtmp2;
    std::vector<int> coreIsLin;
#if defined(GMK_KMT_AVX2)
    alignas(32) double KmT[16 * 16]{};
    alignas(32) double WiT[16 * 16]{};
    alignas(32) double WiKT[16 * 16]{};
    alignas(32) double JluCol[16 * 16]{};
    alignas(32) double KmP[16 * 16]{};                            // KmT with its rows in the pivot order of jpiv (refreshOrdered_avx2)
    int ordPos[16]{};                                             // place of port j in that order
    alignas(32) double KmT20[20 * 20]{};
    alignas(32) double JluCol20[20 * 20]{};
    bool hasKmT20 = false;
    alignas(32) double eaScratch[80]{};
    alignas(32) double erScratch[80]{};
    alignas(32) double PUT[32 * 16]{};
    alignas(32) double SUT[32 * 32]{};
    alignas(32) double SNT[16 * 32]{};
    alignas(32) double PuP[16]{};
    alignas(32) double PdcP[16]{};
    alignas(32) double SuP[32]{};
    alignas(32) double SdcP[32]{};
    inline void setOrder() noexcept {                             // after a full factorization: keep its pivot order
        int at[16]; for (int i = 0; i < nv; ++i) at[i] = i;
        for (int k = 0; k < nv; ++k) std::swap(at[k], at[jpiv[size_t(k)]]);
        for (int i = 0; i < nv; ++i) ordPos[at[i]] = i;
        for (int l = 0; l < nv; ++l) for (int i = 0; i < nv; ++i) KmP[l * 16 + i] = KmT[l * 16 + at[i]];
        ordOk = true;
#ifdef GMK_VEC_NEWTON
        vec.ordered = false;
#endif
    }
    inline void syncKmT() noexcept {
        hasKmT20 = false; ordOk = false; vecDrop();
        if (hasAvx2 && nv >= 17 && nv <= 20 && (int)Km.size() >= nv * nv) {
            std::memset(KmT20, 0, sizeof(KmT20));
            for (int l = 0; l < nv; ++l)
                for (int i = 0; i < nv; ++i)
                    KmT20[l * 20 + i] = Km[size_t(i) * size_t(nv) + size_t(l)];
            hasKmT20 = true;
        }
        if (nv > 0 && nv <= 16 && (int)Km.size() >= nv * nv) {
            const int stride = (nv <= 8) ? 8 : 16;
            std::memset(KmT, 0, sizeof(double) * (size_t)nv * (size_t)stride);
            for (int q = 0; q < nv; ++q)
                for (int j = 0; j < nv; ++j)
                    KmT[j * stride + q] = Km[q * nv + j];
        }
        if (ns >= 0 && ns <= 32 && nv >= 0 && nv <= 16) {
            if ((int)Pu.size() >= nv && (int)Pdc.size() >= nv && (int)PU.size() >= nv * ns) {
                std::memset(PuP, 0, sizeof(PuP)); std::memset(PdcP, 0, sizeof(PdcP));
                for (int q = 0; q < nv; ++q) { PuP[q] = Pu[q]; PdcP[q] = Pdc[q]; }
                for (int j = 0; j < ns; ++j) {
                    double* colP = PUT + (size_t)j * 16;
                    for (int q = 0; q < nv; ++q) colP[q] = PU[(size_t)q * ns + j];
                    for (int q = nv; q < ((nv + 3) & ~3); ++q) colP[q] = 0.0;
                }
            }
            const bool yRow = ns < 32 && (int)DU.size() >= ns && (int)DN.size() >= nv;                      // row ns: the output (vecPre, vecPost)
            if ((int)Su.size() >= ns && (int)Sdc.size() >= ns && (int)SU.size() >= ns * ns && (int)SN.size() >= ns * nv) {
                std::memset(SuP, 0, sizeof(SuP)); std::memset(SdcP, 0, sizeof(SdcP));
                for (int i = 0; i < ns; ++i) { SuP[i] = Su[i]; SdcP[i] = Sdc[i]; }
                if (yRow) { SuP[ns] = Du; SdcP[ns] = Ddc; }
                for (int j = 0; j < ns; ++j) {
                    double* colS = SUT + (size_t)j * 32;
                    for (int i = 0; i < ns; ++i) colS[i] = SU[(size_t)i * ns + j];
                    for (int i = ns; i < 32; ++i) colS[i] = 0.0;
                    if (yRow) colS[ns] = DU[(size_t)j];
                }
                for (int q = 0; q < nv; ++q) {
                    double* colN = SNT + (size_t)q * 32;
                    for (int i = 0; i < ns; ++i) colN[i] = SN[(size_t)i * nv + q];
                    for (int i = ns; i < 32; ++i) colN[i] = 0.0;
                    if (yRow) colN[ns] = DN[(size_t)q];
                }
            }
        }
    }
    inline void syncWiT() noexcept {
        if (nv > 0 && nv <= 16) {
            const int stride = (nv <= 8) ? 8 : 16;
            std::memset(WiT, 0, sizeof(double) * (size_t)nv * (size_t)stride);
            std::memset(WiKT, 0, sizeof(double) * (size_t)nv * (size_t)stride);
            for (int q = 0; q < nv; ++q)
                for (int j = 0; j < nv; ++j) {
                    WiT[j * stride + q] = Wi[q * nv + j];
                    WiKT[j * stride + q] = WiK[q * nv + j];
                }
        }
    }
#else
    inline void syncKmT() noexcept { vecDrop(); }
    inline void syncWiT() noexcept {}
#endif
    TubePair tkp; unsigned tkGen = 1, tkMat = 1;                   // stereo tube kernel; generations of the voltages and of the matrices
    void tubeMats() noexcept {
        if (!tkp.on) return;
        tkp.setMats(ns, Km.data(), Pu.data(), Pdc.data(), PU.data(), Du, Ddc, DU.data(), DN.data(), Su.data(), Sdc.data(), SU.data(), SN.data());
        ++tkMat;
    }
    // ---- port table state (tblSetup / tblProcess) ----
    static constexpr int kMaxTblN1 = 36;
    static constexpr int kPotSlices = 9;
    struct PotSlice {
        std::vector<double> T, p0, i0, G, sdc;
    };
    bool tblOn = false, tblGateFailed = false;
    int tblN = 0, tblK = 0, tblR = 0, tblN1 = 0, tblCur = 0, tblPotGrp = -1;
    double tblLastPot = -1.0;
    const double* tblT0 = nullptr;
    const double* tblT1 = nullptr;
    double tblA_slice = 0.0, tblB_slice = 1.0;
    long tblClip = 0;
    const TableBasis* tblBasis = nullptr;
    struct TblCacheEntry {
        uint64_t kLo = 0, kHi = 0;
        std::vector<double> own;
        std::vector<PotSlice> slices;
        bool gateFailed = false;
    };
    std::vector<double> tblOwn;                                            // r values per grid node, k axes of N
    std::vector<PotSlice> tblPotSlices;                                    // optional kPotSlices tables when 1 pot group moves Km/Pdc
    std::shared_ptr<const TblCacheEntry> tblMemEntry;                      // shared immutable cache entry (off-thread prepare() only)
    const Model* tblSrc = nullptr;
    const std::vector<double>& tblOwnRef() const noexcept {
        if (tblMemEntry) return tblMemEntry->own;
        return tblSrc ? tblSrc->tblOwnRef() : tblOwn;
    }
    const std::vector<PotSlice>& tblSlicesRef() const noexcept {
        if (tblMemEntry) return tblMemEntry->slices;
        return tblSrc ? tblSrc->tblSlicesRef() : tblPotSlices;
    }
    bool tblHas() const noexcept { return tblMemEntry != nullptr || tblSrc != nullptr || !tblOwn.empty() || !tblPotSlices.empty(); }
    std::vector<double> tblQ, tblA, tblAR, tblY, tblYR, tblS, tblS2;      // axis rows, state update, output row, fallback state
    std::vector<double> tblPtmp, tblZtmp, tblP0cur, tblI0cur, tblGcur;    // preallocated scratch for RT-safe tblBuildMats()
    double tblSbuf[2][kMaxTblN1] = {};                                     // inline stack state buffer (zero std::vector swap)

    void tblInit() noexcept {
        if (tblN1 <= 0) return;
        tblCur = 0;
        if (tblN1 <= kMaxTblN1) {
            for (int i = 0; i < ns; ++i) tblSbuf[0][i] = sdc[size_t(i)];
            tblSbuf[0][ns] = 0.0; tblSbuf[0][ns + 1] = 1.0;
            tblSbuf[1][ns] = 0.0; tblSbuf[1][ns + 1] = 1.0;
        } else if (!tblS.empty()) {
            for (int i = 0; i < ns; ++i) tblS[size_t(i)] = sdc[size_t(i)];
            tblS[size_t(ns)] = 0.0; tblS[size_t(ns) + 1] = 1.0; tblS2[size_t(ns) + 1] = 1.0;
        }
    }

    bool tblSolveGrid(const TableBasis* tb, const double* p0v, const double* i0v, const double* Gv, std::vector<double>& Tout) {
        const int N = tb->N, k = tb->k, r = tb->r;
        const size_t nvs = size_t(nv);
        long cells = 1; for (int a = 0; a < k; ++a) cells *= N;
        Tout.assign(size_t(cells) * size_t(r), 0.0);
        std::vector<double> p(nvs), cu(nvs), J(nvs * nvs), dp(nvs); int ix[3] = {0, 0, 0}; long bad = 0;
        v = vdc;
        for (long g = 0; g < cells; ++g) {
            long gg = g; for (int a = k - 1; a >= 0; --a) { ix[a] = int(gg % N); gg /= N; }
            if ((g / N) & 1) ix[k - 1] = N - 1 - ix[k - 1];
            long id = 0; for (int a = 0; a < k; ++a) id = id * N + ix[a];
            for (size_t i = 0; i < nvs; ++i) {
                double d = 0; for (int a = 0; a < k; ++a) d += tb->B[i * size_t(k) + size_t(a)] * (tb->lo[size_t(a)] + (tb->hi[size_t(a)] - tb->lo[size_t(a)]) * ix[a] / (N - 1));
                dp[i] = d; p[i] = p0v[i] + d;
            }
            luValid = false;
            if (!newton(p.data(), 100, 1e-9)) {
                v = vdc; luValid = false;
                if (!newton(p.data(), 400, 1e-9, true)) {
                    v = vdc; std::vector<double> ps(nvs); bool hok = true;
                    for (int st = 1; st <= 8 && hok; ++st) {
                        const double a = double(st) / 8.0;
                        for (size_t i = 0; i < nvs; ++i) ps[i] = p0v[i] + a * dp[i];
                        luValid = false; hok = newton(ps.data(), 200, 1e-9, true);
                    }
                    if (!hok) ++bad;
                }
            }
            eval(v.data(), cu.data(), J.data());
            for (int q = 0; q < r; ++q) {
                double a2 = 0;
                for (size_t i = 0; i < nvs; ++i) {
                    double e = cu[i] - i0v[i]; for (size_t j = 0; j < nvs; ++j) e -= Gv[i * nvs + j] * dp[j];
                    a2 += tb->RT[size_t(q) * nvs + i] * e;
                }
                Tout[size_t(id) * size_t(r) + size_t(q)] = a2;
            }
        }
        v = vdc; vprev = vdc; vpp = vdc; luValid = false;
        return bad * 1000 <= cells;
    }

    // Compute G_dc = J0 (I + Km J0)^-1 at current vdc/Km
    void tblLocalGain(std::vector<double>& p0out, std::vector<double>& i0out, std::vector<double>& Gout) {
        const size_t nvs = size_t(nv);
        p0out.resize(nvs); i0out.resize(nvs); Gout.assign(nvs * nvs, 0.0);
        std::vector<double> J0(nvs * nvs, 0.0), W(nvs * nvs, 0.0);
        eval(vdc.data(), i0out.data(), J0.data());
        for (size_t i = 0; i < nvs; ++i) {
            double pi = vdc[i]; for (size_t j = 0; j < nvs; ++j) pi += Km[i * nvs + j] * i0out[j];
            p0out[i] = pi;
        }
        for (size_t i = 0; i < nvs; ++i) for (size_t j = 0; j < nvs; ++j) {
            double a = (i == j ? 1.0 : 0.0);
            for (size_t l = 0; l < nvs; ++l) a += Km[i * nvs + l] * J0[l * nvs + j];
            W[i * nvs + j] = a;
        }
        // Solve W^T * G^T = J0^T -> G = J0 * W^-1 via Gauss-Jordan on [W | I]
        std::vector<double> Wi_(nvs * nvs, 0.0);
        for (size_t i = 0; i < nvs; ++i) Wi_[i * nvs + i] = 1.0;
        for (size_t k = 0; k < nvs; ++k) {
            size_t pv = k; double best = std::fabs(W[k * nvs + k]);
            for (size_t i = k + 1; i < nvs; ++i) if (std::fabs(W[i * nvs + k]) > best) { best = std::fabs(W[i * nvs + k]); pv = i; }
            if (pv != k) for (size_t j = 0; j < nvs; ++j) { std::swap(W[k * nvs + j], W[pv * nvs + j]); std::swap(Wi_[k * nvs + j], Wi_[pv * nvs + j]); }
            double d = W[k * nvs + k]; if (std::fabs(d) < 1e-30) d = 1e-30;
            for (size_t j = 0; j < nvs; ++j) { W[k * nvs + j] /= d; Wi_[k * nvs + j] /= d; }
            for (size_t i = 0; i < nvs; ++i) if (i != k) {
                double f = W[i * nvs + k];
                if (f != 0.0) for (size_t j = 0; j < nvs; ++j) { W[i * nvs + j] -= f * W[k * nvs + j]; Wi_[i * nvs + j] -= f * Wi_[k * nvs + j]; }
            }
        }
        for (size_t i = 0; i < nvs; ++i) for (size_t j = 0; j < nvs; ++j) {
            double a = 0.0; for (size_t l = 0; l < nvs; ++l) a += J0[i * nvs + l] * Wi_[l * nvs + j];
            Gout[i * nvs + j] = a;
        }
    }

    // RT-safe: zero allocations, recomputes tblQ/tblA/tblAR/tblY/tblYR from current PU/Pu/Pdc/SU/SN/DU/DN
    void tblBuildMats(const double* p0v, const double* i0v, const double* Gv) noexcept {
        const TableBasis* tb = tblBasis;
        const int N = tblN, k = tblK, r = tblR, n1 = tblN1;
        const size_t N1 = size_t(n1), NS = size_t(ns), nvs = size_t(nv);
        double* P = tblPtmp.data(); double* Z = tblZtmp.data();
        for (size_t i = 0; i < nvs; ++i) { for (size_t j = 0; j < NS; ++j) P[i * N1 + j] = PU[i * NS + j]; P[i * N1 + NS] = Pu[i]; P[i * N1 + NS + 1] = Pdc[i] - p0v[i]; }
        for (size_t i = 0; i < nvs; ++i) for (size_t j = 0; j < N1; ++j) { double a2 = j == NS + 1 ? i0v[i] : 0.0; for (size_t l = 0; l < nvs; ++l) a2 += Gv[i * nvs + l] * P[l * N1 + j]; Z[i * N1 + j] = a2; }
        for (int a = 0; a < k; ++a) for (size_t j = 0; j < N1; ++j) {
            double a2 = j == NS + 1 ? -tb->lo[size_t(a)] : 0.0; for (size_t l = 0; l < nvs; ++l) a2 += tb->W[size_t(a) * nvs + l] * P[l * N1 + j];
            tblQ[size_t(a) * N1 + j] = a2 * (N - 1) / (tb->hi[size_t(a)] - tb->lo[size_t(a)]);
        }
        for (size_t i = 0; i < NS; ++i) {
            for (size_t j = 0; j < N1; ++j) { double a2 = j < NS ? SU[i * NS + j] : j == NS ? Su[i] : Sdc[i]; for (size_t l = 0; l < nvs; ++l) a2 -= SN[i * nvs + l] * Z[l * N1 + j]; tblA[i * N1 + j] = a2; }
            for (size_t q = 0; q < size_t(r); ++q) { double a2 = 0; for (size_t l = 0; l < nvs; ++l) a2 -= SN[i * nvs + l] * tb->R[l * size_t(r) + q]; tblAR[i * size_t(r) + q] = a2; }
        }
        for (size_t j = 0; j < N1; ++j) { double a2 = j < NS ? DU[j] : j == NS ? Du : Ddc; for (size_t l = 0; l < nvs; ++l) a2 -= DN[l] * Z[l * N1 + j]; tblY[j] = a2; }
        for (size_t q = 0; q < size_t(r); ++q) { double a2 = 0; for (size_t l = 0; l < nvs; ++l) a2 -= DN[l] * tb->R[l * size_t(r) + q]; tblYR[q] = a2; }
    }

    // RT-safe: called from setPots() when tblOn is true
    void tblRebindPot() noexcept {
        if (!tblBasis) return;
        if (tblPotGrp >= 0) {
            const auto& slices = tblSlicesRef();
            if (slices.size() < 2) return;
            const double pv = std::min(std::max(pot[size_t(tblPotGrp)], 0.0), 1.0);
            if (std::fabs(pv - tblLastPot) > 1e-5) {
                tblLastPot = pv;
                const double pos = pv * double(slices.size() - 1);
                const size_t i0 = std::min(size_t(pos), slices.size() - 2);
                const double a = pos - double(i0), b = 1.0 - a;
                const auto& s0 = slices[i0]; const auto& s1 = slices[i0 + 1];
                tblT0 = s0.T.data(); tblT1 = s1.T.data(); tblA_slice = a; tblB_slice = b;
                for (size_t i = 0; i < tblP0cur.size(); ++i) { tblP0cur[i] = b * s0.p0[i] + a * s1.p0[i]; tblI0cur[i] = b * s0.i0[i] + a * s1.i0[i]; }
                for (size_t i = 0; i < tblGcur.size(); ++i) tblGcur[i] = b * s0.G[i] + a * s1.G[i];
                for (size_t i = 0; i < sdc.size() && i < s0.sdc.size(); ++i) sdc[i] = b * s0.sdc[i] + a * s1.sdc[i];
            }
            tblBuildMats(tblP0cur.data(), tblI0cur.data(), tblGcur.data());
        } else {
            tblBuildMats(tblBasis->p0.data(), tblBasis->i0.data(), tblBasis->G.data());
        }
        // Absorb quiescent cubic-interpolation residual t(q_dc) into constant column (NS+1) of tblY and tblA
        // so u=0, x=sdc is an exact fixed point (zero startup transient / silence floor, zero hot-loop cost).
        const int N = tblN, k = tblK, r = tblR, n1 = tblN1, nss = ns;
        const bool potBlend = (tblPotGrp >= 0);
        const double* __restrict T = potBlend ? tblT0 : tblOwnRef().data();
        const double* __restrict T1 = potBlend ? tblT1 : nullptr;
        if (T && (!potBlend || T1) && N >= 4 && k >= 1 && k <= 3 && r >= 1 && r <= 8 && int(sdc.size()) == nss) {
            int ix[3] = {0, 0, 0}; double w[3][4] = {};
            const double* __restrict pQ = tblQ.data();
            bool okDc = true;
            for (int a = 0; a < k; ++a) {
                const double* __restrict qr = pQ + size_t(a) * size_t(n1);
                double q = qr[size_t(nss + 1)];
                for (int j = 0; j < nss; ++j) q += qr[j] * sdc[size_t(j)];
                if (!(q > -1e9 && q < 1e9)) { okDc = false; break; }
                const double qc = std::min(std::max(q, 0.0), double(N - 1));
                const int z = std::min(std::max(int(qc), 1), N - 3); const double d = qc - z;
                ix[a] = z - 1;
                const double dm1 = d - 1.0, dm2 = d - 2.0, dp1 = d + 1.0;
                w[a][0] = (-1.0 / 6.0) * d * dm1 * dm2;
                w[a][1] = 0.5 * dp1 * dm1 * dm2;
                w[a][2] = -0.5 * dp1 * d * dm2;
                w[a][3] = (1.0 / 6.0) * dp1 * d * dm1;
            }
            if (okDc) {
                double tdc[8] = {};
                auto accNode = [&](size_t off, double ww) noexcept {
                    const double* c0 = T + off;
                    if (potBlend) {
                        const double* c1 = T1 + off;
                        const double wa = ww * tblA_slice, wb = ww * tblB_slice;
                        for (int q = 0; q < r; ++q) tdc[q] += wb * c0[q] + wa * c1[q];
                    } else {
                        for (int q = 0; q < r; ++q) tdc[q] += ww * c0[q];
                    }
                };
                if (k == 1) { for (int e = 0; e < 4; ++e) accNode(size_t(ix[0] + e) * size_t(r), w[0][e]); }
                else if (k == 2) { for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) accNode((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(r), w[0][d] * w[1][e]); }
                else for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) { const double w2 = w[0][d] * w[1][e]; for (int g = 0; g < 4; ++g) accNode(((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(N) + size_t(ix[2] + g)) * size_t(r), w2 * w[2][g]); }
                if (tblPotGrp < 0 || std::fabs(ydc) < 1e-6) {
                    double y0 = tblY[size_t(nss + 1)];
                    for (int j = 0; j < nss; ++j) y0 += tblY[size_t(j)] * sdc[size_t(j)];
                    for (int q = 0; q < r; ++q) y0 += tblYR[size_t(q)] * tdc[q];
                    tblY[size_t(nss + 1)] += ydc - y0;
                } else {
                    double dy = 0.0; for (int q = 0; q < r; ++q) dy += tblYR[size_t(q)] * tdc[q];
                    tblY[size_t(nss + 1)] -= dy;
                }
                for (int i = 0; i < nss; ++i) {
                    const double* __restrict ar = tblA.data() + size_t(i) * size_t(n1);
                    double s0 = ar[size_t(nss + 1)];
                    for (int j = 0; j < nss; ++j) s0 += ar[j] * sdc[size_t(j)];
                    for (int q = 0; q < r; ++q) s0 += tblAR[size_t(i) * size_t(r) + size_t(q)] * tdc[q];
                    tblA[size_t(i) * size_t(n1) + size_t(nss + 1)] += sdc[size_t(i)] - s0;
                }
            }
        }
    }

    // ---- deterministic binary disk cache for port tables (gmk_tbl_v1, off-thread prepare() only) ----
    struct TblHash128 {
        uint64_t h1 = 0xcbf29ce484222325ULL;
        uint64_t h2 = 0x84222325cbf29ce4ULL;
        void mixBytes(const void* data, size_t len) noexcept {
            const uint8_t* p = static_cast<const uint8_t*>(data);
            for (size_t i = 0; i < len; ++i) {
                h1 ^= uint64_t(p[i]);
                h1 *= 0x100000001b3ULL;
                h2 ^= uint64_t(p[i]) + 0x9e3779b97f4a7c15ULL + (h2 << 6) + (h2 >> 2);
                h2 *= 0x100000001b3ULL;
            }
        }
        template <typename T>
        void mixPod(const T& v_) noexcept { mixBytes(&v_, sizeof(T)); }
        void mixDoubles(const std::vector<double>& v_) noexcept {
            const uint64_t n_ = uint64_t(v_.size());
            mixPod(n_);
            if (!v_.empty()) mixBytes(v_.data(), v_.size() * sizeof(double));
        }
        void mixInts(const std::vector<int>& v_) noexcept {
            const uint64_t n_ = uint64_t(v_.size());
            mixPod(n_);
            if (!v_.empty()) mixBytes(v_.data(), v_.size() * sizeof(int));
        }
        void mixTrips(const std::vector<Trip>& v_) noexcept {
            const uint64_t n_ = uint64_t(v_.size());
            mixPod(n_);
            for (const auto& tr : v_) { mixPod(tr.r); mixPod(tr.c); mixPod(tr.v); }
        }
    };

    static uint64_t tblFastHash64(const uint8_t* data, size_t len) noexcept {
        uint64_t h = 0xcbf29ce484222325ULL ^ uint64_t(len);
        size_t i = 0;
        for (; i + 8 <= len; i += 8) {
            uint64_t w = 0;
            std::memcpy(&w, data + i, 8);
            h ^= w;
            h *= 0x100000001b3ULL;
        }
        for (; i < len; ++i) {
            h ^= uint64_t(data[i]);
            h *= 0x100000001b3ULL;
        }
        return h;
    }

    static std::shared_ptr<const TblCacheEntry> tblMemLookup(uint64_t kLo, uint64_t kHi) {
        auto& mtx = tblMemMutex();
        auto& mp = tblMemMap();
        std::lock_guard<std::mutex> lk(mtx);
        const uint64_t hk = kLo ^ (kHi * 0x9e3779b97f4a7c15ULL);
        auto it = mp.find(hk);
        if (it != mp.end() && it->second && it->second->kLo == kLo && it->second->kHi == kHi) return it->second;
        return {};
    }

    static void tblMemStore(const std::shared_ptr<const TblCacheEntry>& e) {
        if (!e) return;
        auto& mtx = tblMemMutex();
        auto& mp = tblMemMap();
        std::lock_guard<std::mutex> lk(mtx);
        const uint64_t hk = e->kLo ^ (e->kHi * 0x9e3779b97f4a7c15ULL);
        mp[hk] = e;
    }

    static std::mutex& tblMemMutex() { static std::mutex m; return m; }
    static std::unordered_map<uint64_t, std::shared_ptr<const TblCacheEntry>>& tblMemMap() {
        static std::unordered_map<uint64_t, std::shared_ptr<const TblCacheEntry>> mp;
        return mp;
    }

    static void tblMkdirOne(const std::string& dir) noexcept {
        if (dir.empty()) return;
#if defined(_WIN32)
        (void)_mkdir(dir.c_str());
#else
        (void)mkdir(dir.c_str(), 0755);
#endif
    }

    static std::string tblCachePath(uint64_t kLo, uint64_t kHi) {
#if defined(_MSC_VER)
#pragma warning(push)
#pragma warning(disable: 4996)
#endif
        const char* en = std::getenv("GMK_TBL_CACHE");
        if (en && (std::strcmp(en, "0") == 0 || std::strcmp(en, "off") == 0 || std::strcmp(en, "false") == 0)) return {};
        std::string base;
        if (const char* ov = std::getenv("GMK_TBL_CACHE_DIR"); ov && ov[0]) {
            base = ov;
        } else {
#if defined(_WIN32)
            const char* la = std::getenv("LOCALAPPDATA");
            if (!la || !la[0]) la = std::getenv("TEMP");
            if (!la || !la[0]) return {};
            base = std::string(la) + "\\gmk_tbl_cache";
#else
            const char* xdg = std::getenv("XDG_CACHE_HOME");
            if (xdg && xdg[0]) {
                base = std::string(xdg) + "/gmk_tbl_cache";
            } else if (const char* home = std::getenv("HOME"); home && home[0]) {
                std::string pcache = std::string(home) + "/.cache";
                tblMkdirOne(pcache);
                base = pcache + "/gmk_tbl_cache";
            } else {
                base = "/tmp/gmk_tbl_cache";
            }
#endif
        }
#if defined(_MSC_VER)
#pragma warning(pop)
#endif
        tblMkdirOne(base);
        char fn[64];
        std::snprintf(fn, sizeof(fn), "tbl_%016llx_%016llx.gmk1",
                      static_cast<unsigned long long>(kLo),
                      static_cast<unsigned long long>(kHi));
#if defined(_WIN32)
        return base + "\\" + fn;
#else
        return base + "/" + fn;
#endif
    }

    void tblComputeCacheKey(const TableBasis* tb, int nlGrp, int nSlices, uint64_t& kLo, uint64_t& kHi) const noexcept {
        TblHash128 h;
        const char tag[] = "gmk_tbl_v1";
        h.mixBytes(tag, sizeof(tag) - 1);
        const uint32_t dmask = uint32_t(GMK_DEV_MASK);
        const double ntol = double(GMK_DK_NEWTON_TOL);
        h.mixPod(dmask); h.mixPod(ntol); h.mixPod(c->gshift);
        h.mixPod(fs); h.mixPod(tb->N); h.mixPod(tb->k); h.mixPod(tb->r);
        h.mixPod(ns); h.mixPod(nv); h.mixPod(nlGrp); h.mixPod(nSlices);
        h.mixPod(tb->fs);
        h.mixDoubles(tb->p0); h.mixDoubles(tb->i0); h.mixDoubles(tb->B);
        h.mixDoubles(tb->W);  h.mixDoubles(tb->G);  h.mixDoubles(tb->R);
        h.mixDoubles(tb->RT); h.mixDoubles(tb->lo); h.mixDoubles(tb->hi);
        const uint64_t ndev = uint64_t(c->dev.size());
        h.mixPod(ndev);
        for (const auto& d : c->dev) {
            h.mixPod(d.kind); h.mixPod(d.k);
            h.mixBytes(d.p, sizeof(d.p));
            h.mixInts(d.wpos); h.mixDoubles(d.wratio);
        }
        if (nlGrp < 0) {
            h.mixDoubles(Km);
            h.mixDoubles(vdc);
        } else {
            h.mixPod(c->M); h.mixPod(c->npotgroups);
            h.mixTrips(c->G0); h.mixTrips(c->U); h.mixTrips(c->Q);
            h.mixTrips(c->Nv); h.mixTrips(c->Ni);
            h.mixTrips(c->bu); h.mixTrips(c->bdc); h.mixTrips(c->d);
            const uint64_t np = uint64_t(c->pots.size());
            h.mixPod(np);
            for (const auto& p_ : c->pots) {
                h.mixPod(p_.a); h.mixPod(p_.b); h.mixPod(p_.tot); h.mixPod(p_.hi); h.mixPod(p_.group);
            }
            const uint64_t ncur = uint64_t(pot.size());
            h.mixPod(ncur);
            for (size_t g = 0; g < pot.size(); ++g) {
                const double pv = (int(g) == nlGrp) ? 0.0 : pot[g];
                h.mixPod(pv);
            }
        }
        kLo = h.h1; kHi = h.h2;
    }

    struct TblCacheHeader {
        uint32_t magic;
        uint32_t version;
        uint64_t keyLo;
        uint64_t keyHi;
        uint64_t payloadHash;
        uint32_t flags;     // bit 0: isPotSlices, bit 1: gateFailed
        uint32_t nSlices;
    };

    static bool tblCacheLoad(const std::string& path, uint64_t kLo, uint64_t kHi, int nlGrp, int nSlices,
                             size_t expectedCellsR, std::vector<double>& ownOut, std::vector<PotSlice>& slicesOut,
                             bool& gateFailedOut) {
        if (path.empty()) return false;
#if defined(_MSC_VER)
#pragma warning(push)
#pragma warning(disable: 4996)
#endif
        FILE* f = std::fopen(path.c_str(), "rb");
#if defined(_MSC_VER)
#pragma warning(pop)
#endif
        if (!f) return false;
        TblCacheHeader hdr{};
        if (std::fread(&hdr, sizeof(hdr), 1, f) != 1) { std::fclose(f); return false; }
        if (hdr.magic != 0x314C4254u || hdr.version != 2u || hdr.keyLo != kLo || hdr.keyHi != kHi) { std::fclose(f); return false; }
        const bool isSlices = (hdr.flags & 1u) != 0u;
        const bool gFail = (hdr.flags & 2u) != 0u;
        if (isSlices != (nlGrp >= 0)) { std::fclose(f); return false; }
        if (gFail) {
            std::fclose(f);
            gateFailedOut = true;
            return true;
        }
        if (std::fseek(f, 0, SEEK_END) != 0) { std::fclose(f); return false; }
        const long fsz = std::ftell(f);
        if (fsz < long(sizeof(hdr))) { std::fclose(f); return false; }
        const size_t payLen = size_t(fsz) - sizeof(hdr);
        if (std::fseek(f, long(sizeof(hdr)), SEEK_SET) != 0) { std::fclose(f); return false; }
        std::vector<uint8_t> buf(payLen);
        if (payLen > 0 && std::fread(buf.data(), 1, payLen, f) != payLen) { std::fclose(f); return false; }
        std::fclose(f);
        const uint64_t ph = buf.empty() ? 0xcbf29ce484222325ULL : tblFastHash64(buf.data(), buf.size());
        if (ph != hdr.payloadHash) return false;

        size_t pos = 0;
        auto readVec = [&](std::vector<double>& out) -> bool {
            if (pos + sizeof(uint64_t) > buf.size()) return false;
            uint64_t cnt = 0;
            std::memcpy(&cnt, buf.data() + pos, sizeof(cnt));
            pos += sizeof(cnt);
            if (cnt > (1ULL << 28)) return false;
            const size_t bytes = size_t(cnt) * sizeof(double);
            if (pos + bytes > buf.size()) return false;
            out.resize(size_t(cnt));
            if (bytes > 0) std::memcpy(out.data(), buf.data() + pos, bytes);
            pos += bytes;
            return true;
        };

        gateFailedOut = false;
        if (!isSlices) {
            std::vector<double> tmp;
            if (!readVec(tmp) || tmp.size() != expectedCellsR || pos != buf.size()) return false;
            ownOut = std::move(tmp);
            return true;
        }
        if (int(hdr.nSlices) != nSlices || nSlices < 2) return false;
        std::vector<PotSlice> tmp(static_cast<size_t>(nSlices));
        for (int m = 0; m < nSlices; ++m) {
            if (!readVec(tmp[size_t(m)].T) || tmp[size_t(m)].T.size() != expectedCellsR) return false;
            if (!readVec(tmp[size_t(m)].p0)) return false;
            if (!readVec(tmp[size_t(m)].i0)) return false;
            if (!readVec(tmp[size_t(m)].G)) return false;
            if (!readVec(tmp[size_t(m)].sdc)) return false;
        }
        if (pos != buf.size()) return false;
        slicesOut = std::move(tmp);
        return true;
    }

    static void tblCacheSave(const std::string& path, uint64_t kLo, uint64_t kHi, int nlGrp,
                             const std::vector<double>& ownIn, const std::vector<PotSlice>& slicesIn,
                             bool gateFailedIn) {
        if (path.empty()) return;
        std::vector<uint8_t> buf;
        auto writeVec = [&](const std::vector<double>& v_) {
            const uint64_t cnt = uint64_t(v_.size());
            const size_t o = buf.size();
            const size_t bytes = v_.size() * sizeof(double);
            buf.resize(o + sizeof(cnt) + bytes);
            std::memcpy(buf.data() + o, &cnt, sizeof(cnt));
            if (bytes > 0) std::memcpy(buf.data() + o + sizeof(cnt), v_.data(), bytes);
        };
        if (!gateFailedIn) {
            if (nlGrp < 0) {
                writeVec(ownIn);
            } else {
                for (const auto& sl : slicesIn) {
                    writeVec(sl.T); writeVec(sl.p0); writeVec(sl.i0); writeVec(sl.G); writeVec(sl.sdc);
                }
            }
        }
        const uint64_t ph = buf.empty() ? 0xcbf29ce484222325ULL : tblFastHash64(buf.data(), buf.size());
        TblCacheHeader hdr{};
        hdr.magic = 0x314C4254u;
        hdr.version = 2u;
        hdr.keyLo = kLo;
        hdr.keyHi = kHi;
        hdr.payloadHash = ph;
        hdr.flags = (nlGrp >= 0 ? 1u : 0u) | (gateFailedIn ? 2u : 0u);
        hdr.nSlices = (nlGrp >= 0 && !gateFailedIn) ? uint32_t(slicesIn.size()) : 0u;

        static std::atomic<uint64_t> sTmpSeq{0};
        const uint64_t seq = sTmpSeq.fetch_add(1, std::memory_order_relaxed);
#if defined(_WIN32)
        const int pid = _getpid();
#else
        const int pid = int(getpid());
#endif
        char suf[48];
        std::snprintf(suf, sizeof(suf), ".tmp.%d.%llu", pid, static_cast<unsigned long long>(seq));
        const std::string tmpPath = path + suf;
#if defined(_MSC_VER)
#pragma warning(push)
#pragma warning(disable: 4996)
#endif
        FILE* f = std::fopen(tmpPath.c_str(), "wb");
#if defined(_MSC_VER)
#pragma warning(pop)
#endif
        if (!f) return;
        bool ok = (std::fwrite(&hdr, sizeof(hdr), 1, f) == 1);
        if (ok && !buf.empty()) ok = (std::fwrite(buf.data(), 1, buf.size(), f) == buf.size());
        if (std::fclose(f) != 0) ok = false;
        if (!ok) { std::remove(tmpPath.c_str()); return; }
        if (std::rename(tmpPath.c_str(), path.c_str()) != 0) {
#if defined(_WIN32)
            std::remove(path.c_str());
            if (std::rename(tmpPath.c_str(), path.c_str()) != 0) std::remove(tmpPath.c_str());
#else
            std::remove(tmpPath.c_str());
#endif
        }
    }

    void tblSetup() {
        tblOn = false; tblGateFailed = false; tblOwn.clear(); tblPotSlices.clear(); tblMemEntry.reset(); tblSrc = nullptr; tblS.clear();
        tblBasis = nullptr; tblPotGrp = -1; tblLastPot = -1.0; tblT0 = nullptr; tblT1 = nullptr; tblA_slice = 0.0; tblB_slice = 1.0;
        if (!c || hasChain || c->tables.empty() || nv <= 0 || !dcok) return;
        // A table maps port sources -> currents and has no memory: OPTO (envelope p[10]), CORE with HYST (p[4]) and the Chan core step in advanceDevices(), so they stay on Newton.
        for (const auto& d : dev) if (d.kind == 6 || d.kind == 12 || (d.kind == 2 && d.p[3] > 0.0)) return;
        {
            const Model* sr = tblShare;
            while (sr && sr->tblSrc) sr = sr->tblSrc;
            if (sr && sr->c == c && sr->fs == fs && sr->tblGateFailed) { tblGateFailed = true; return; }
        }
        const TableBasis* tb = nullptr;
        for (const auto& b : c->tables) if (std::fabs(b.fs - fs) <= 1e-4 * fs && int(b.p0.size()) == nv) { tb = &b; break; }
        if (!tb || tb->k < 1 || tb->k > 3 || tb->N < 8 || tb->r < 1 || tb->r > 8) return;
        const int N = tb->N, k = tb->k, r = tb->r, n1 = ns + 2;
        const size_t nvs = size_t(nv);
        if (tb->B.size() != nvs * size_t(k) || tb->W.size() != nvs * size_t(k) || tb->G.size() != nvs * nvs || tb->R.size() != nvs * size_t(r)
            || tb->RT.size() != nvs * size_t(r) || tb->i0.size() != nvs || tb->lo.size() != size_t(k) || tb->hi.size() != size_t(k)) return;

        // Detect which pot groups (if any) affect Km or Pdc
        int nlGrp = -1, nNlGrps = 0;
        if (!c->pots.empty()) {
            std::vector<int> grps;
            for (const auto& p : c->pots) if (std::find(grps.begin(), grps.end(), p.group) == grps.end()) grps.push_back(p.group);
            std::vector<double> potSave = pot, kmSave = Km;
            double kmNorm = 1.0; for (double v_ : kmSave) kmNorm = std::max(kmNorm, std::fabs(v_));
            rebuild(0.0); std::vector<double> kmDcSave = Km, pdcDcSave = Pdc;
            double kmDcNorm = 1.0; for (double v_ : kmDcSave) kmDcNorm = std::max(kmDcNorm, std::fabs(v_));
            double pdcDcNorm = 1.0; for (double v_ : pdcDcSave) pdcDcNorm = std::max(pdcDcNorm, std::fabs(v_));
            for (int g : grps) {
                pot = potSave; pot[size_t(g)] = (potSave[size_t(g)] > 0.5 ? 0.05 : 0.95);
                rebuild(2 * fs);
                double dKm = 0.0; for (size_t i = 0; i < kmSave.size(); ++i) dKm = std::max(dKm, std::fabs(Km[i] - kmSave[i]));
                rebuild(0.0);
                double dKmDc = 0.0; for (size_t i = 0; i < kmDcSave.size(); ++i) dKmDc = std::max(dKmDc, std::fabs(Km[i] - kmDcSave[i]));
                double dPdcDc = 0.0; for (size_t i = 0; i < pdcDcSave.size(); ++i) dPdcDc = std::max(dPdcDc, std::fabs(Pdc[i] - pdcDcSave[i]));
                if (dKm > 1e-4 * kmNorm || dKmDc > 1e-4 * kmDcNorm || dPdcDc > 1e-4 * pdcDcNorm) { nlGrp = g; ++nNlGrps; }
            }
            pot = potSave; rebuild(2 * fs);
            if (nNlGrps > 1) return;                                       // 2+ nonlinear pots in one stage: stay on Newton
        }
        tblPotGrp = nlGrp;

        size_t npts = 1; for (int i = 0; i < k; ++i) npts *= size_t(N);
        const int nSlices = (nlGrp >= 0) ? ((npts > 131072) ? 3 : kPotSlices) : 0;
        const size_t expectedCellsR = npts * size_t(r);
        uint64_t cacheKeyLo = 0, cacheKeyHi = 0;
        std::string cachePath;
        bool tblFromCache = false;

        const Model* shareRoot = tblShare;
        while (shareRoot && shareRoot->tblSrc) shareRoot = shareRoot->tblSrc;
        if (shareRoot && shareRoot->c == c && shareRoot->fs == fs && shareRoot->tblN == N && shareRoot->tblK == k && shareRoot->tblR == r && shareRoot->tblPotGrp == nlGrp && (nlGrp >= 0 ? !shareRoot->tblSlicesRef().empty() : !shareRoot->tblOwnRef().empty())) {
            tblSrc = shareRoot;
        } else {
            tblComputeCacheKey(tb, nlGrp, nSlices, cacheKeyLo, cacheKeyHi);
            cachePath = tblCachePath(cacheKeyLo, cacheKeyHi);
            bool cachedGateFail = false;
            std::shared_ptr<const TblCacheEntry> memHit = cachePath.empty() ? nullptr : tblMemLookup(cacheKeyLo, cacheKeyHi);
            if (memHit) {
                if (memHit->gateFailed) { tblGateFailed = true; return; }
                tblMemEntry = std::move(memHit);
                tblFromCache = true;
            } else if (tblCacheLoad(cachePath, cacheKeyLo, cacheKeyHi, nlGrp, nSlices, expectedCellsR, tblOwn, tblPotSlices, cachedGateFail)) {
                std::shared_ptr<TblCacheEntry> e(new TblCacheEntry());
                e->kLo = cacheKeyLo; e->kHi = cacheKeyHi; e->gateFailed = cachedGateFail;
                if (!cachedGateFail) { e->own = std::move(tblOwn); e->slices = std::move(tblPotSlices); }
                tblMemStore(e);
                if (cachedGateFail) { tblGateFailed = true; return; }
                tblMemEntry = std::move(e);
                tblFromCache = true;
            } else if (nlGrp >= 0) {
                std::vector<double> potSave = pot;
                tblPotSlices.resize(size_t(nSlices));
                bool allOk = true;
                for (int m = 0; m < nSlices; ++m) {
                    pot = potSave;
                    pot[size_t(nlGrp)] = double(m) / double(nSlices - 1);
                    if (!dc()) { allOk = false; break; }
                    tblLocalGain(tblPotSlices[size_t(m)].p0, tblPotSlices[size_t(m)].i0, tblPotSlices[size_t(m)].G);
                    tblPotSlices[size_t(m)].sdc = sdc;
                    if (!tblSolveGrid(tb, tblPotSlices[size_t(m)].p0.data(), tblPotSlices[size_t(m)].i0.data(), tblPotSlices[size_t(m)].G.data(), tblPotSlices[size_t(m)].T)) {
                        allOk = false; break;
                    }
                }
                pot = potSave; dcok = dc(); precomputeSmwAnchors();
                if (!allOk || !dcok) { tblPotSlices.clear(); return; }
            } else {
                if (!tblSolveGrid(tb, tb->p0.data(), tb->i0.data(), tb->G.data(), tblOwn)) { tblOwn.clear(); return; }
                if (!cachePath.empty()) {
                    tblCacheSave(cachePath, cacheKeyLo, cacheKeyHi, nlGrp, tblOwn, tblPotSlices, false);
                    std::shared_ptr<TblCacheEntry> e(new TblCacheEntry());
                    e->kLo = cacheKeyLo; e->kHi = cacheKeyHi; e->own = std::move(tblOwn);
                    tblMemStore(e);
                    tblMemEntry = std::move(e);
                }
            }
        }

        tblBasis = tb; tblN = N; tblK = k; tblR = r; tblN1 = n1; tblClip = 0;
        const size_t N1 = size_t(n1), NS = size_t(ns);
        tblPtmp.assign(nvs * N1, 0.0); tblZtmp.assign(nvs * N1, 0.0);
        tblP0cur.assign(nvs, 0.0); tblI0cur.assign(nvs, 0.0); tblGcur.assign(nvs * nvs, 0.0);
        tblQ.assign(size_t(k) * N1, 0.0); tblA.assign(NS * N1, 0.0); tblAR.assign(NS * size_t(r), 0.0); tblY.assign(N1, 0.0); tblYR.assign(size_t(r), 0.0);
        if (n1 > kMaxTblN1) { tblS.assign(N1, 0.0); tblS2.assign(N1, 0.0); }
        tblLastPot = -1.0;
        tblRebindPot();
        tblOn = true; tblInit();
        // Mid-slice accuracy gate for nonlinear-pot stages: if linear slice interpolation
        // midway between two pot slices deviates > -40 dB from exact Newton, disable table
        // so this stage stays on exact Newton while fixed/linear-pot stages stay on tables.
        if (nlGrp >= 0 && !tblSrc && !tblFromCache && tblPotSlices.size() >= 2) {
            const std::vector<double> potSave = pot, sSave = s, vSave = v, vpSave = vprev, vppSave = vpp;
            const long sampSave = samples, itSave = iters, failSave = fails, maxitSave = maxit, clipSave = tblClip;
            const size_t nInt = tblPotSlices.size() - 1;
            bool gateFail = false;
            for (size_t mi = 0; mi < nInt && !gateFail; ++mi) {
                pot[size_t(nlGrp)] = (double(mi) + 0.5) / double(nInt);
                if (dc()) {
                    const int nTest = 256, nSkip = 64;
                    const double amp = 0.1, w0 = 2.0 * 3.14159265358979323846 * 1000.0 / fs;
                    double yRef[256], yTbl[256];
                    for (int n = 0; n < nTest; ++n) yRef[n] = processFullNewton(amp * std::sin(w0 * double(n)));
                    tblLastPot = -1.0;
                    tblRebindPot();
                    tblInit();
                    for (int n = 0; n < nTest; ++n) yTbl[n] = tblProcess(amp * std::sin(w0 * double(n)));
                    double mRef = 0.0, mTbl = 0.0;
                    for (int n = nSkip; n < nTest; ++n) { mRef += yRef[n]; mTbl += yTbl[n]; }
                    mRef /= double(nTest - nSkip); mTbl /= double(nTest - nSkip);
                    double pRef = 0.0, pErr = 0.0;
                    for (int n = nSkip; n < nTest; ++n) {
                        const double r0 = yRef[n] - mRef, e0 = (yTbl[n] - mTbl) - r0;
                        pRef += r0 * r0; pErr += e0 * e0;
                    }
                    if (pRef > 1e-18 && pErr > 1e-4 * pRef) gateFail = true;
                }
            }
            if (gateFail) {
                if (!cachePath.empty()) {
                    tblCacheSave(cachePath, cacheKeyLo, cacheKeyHi, nlGrp, tblOwn, tblPotSlices, true);
                    std::shared_ptr<TblCacheEntry> e(new TblCacheEntry());
                    e->kLo = cacheKeyLo; e->kHi = cacheKeyHi; e->gateFailed = true;
                    tblMemStore(e);
                }
                tblOn = false; tblGateFailed = true; tblOwn.clear(); tblPotSlices.clear(); tblMemEntry.reset();
                tblSrc = nullptr; tblBasis = nullptr; tblPotGrp = -1; tblLastPot = -1.0; tblT0 = nullptr; tblT1 = nullptr;
            } else if (!cachePath.empty()) {
                tblCacheSave(cachePath, cacheKeyLo, cacheKeyHi, nlGrp, tblOwn, tblPotSlices, false);
                std::shared_ptr<TblCacheEntry> e(new TblCacheEntry());
                e->kLo = cacheKeyLo; e->kHi = cacheKeyHi; e->slices = std::move(tblPotSlices);
                tblMemStore(e);
                tblMemEntry = std::move(e);
            }
            pot = potSave;
            dcok = dc();
            precomputeSmwAnchors();
            s = sSave; v = vSave; vprev = vpSave; vpp = vppSave;
            samples = sampSave; iters = itSave; fails = failSave; maxit = maxitSave; tblClip = clipSave;
            if (tblOn) { tblLastPot = -1.0; tblRebindPot(); tblInit(); }
        }
    }

    template <int R>
    static inline void tblInterpR(const double* __restrict T, int N, int k, const int ix[3], const double w[3][4], double t[8]) noexcept {
        double acc[R] = {};
        if (k == 1) {
            for (int e = 0; e < 4; ++e) {
                const double ww = w[0][e];
                const double* __restrict c1 = T + size_t(ix[0] + e) * size_t(R);
                for (int q = 0; q < R; ++q) acc[q] += ww * c1[q];
            }
        } else if (k == 2) {
            for (int d = 0; d < 4; ++d) {
                const size_t r0 = size_t(ix[0] + d) * size_t(N);
                for (int e = 0; e < 4; ++e) {
                    const double ww = w[0][d] * w[1][e];
                    const double* __restrict c1 = T + (r0 + size_t(ix[1] + e)) * size_t(R);
                    for (int q = 0; q < R; ++q) acc[q] += ww * c1[q];
                }
            }
        } else {
            for (int d = 0; d < 4; ++d) {
                const size_t r0 = size_t(ix[0] + d) * size_t(N);
                for (int e = 0; e < 4; ++e) {
                    const double w2 = w[0][d] * w[1][e];
                    const size_t r1 = (r0 + size_t(ix[1] + e)) * size_t(N);
                    for (int g = 0; g < 4; ++g) {
                        const double ww = w2 * w[2][g];
                        const double* __restrict c1 = T + (r1 + size_t(ix[2] + g)) * size_t(R);
                        for (int q = 0; q < R; ++q) acc[q] += ww * c1[q];
                    }
                }
            }
        }
        for (int q = 0; q < R; ++q) t[q] = acc[q];
    }

    template <int R>
    static inline void tblInterpR2(const double* __restrict T0, const double* __restrict T1, double a, double b, int N, int k, const int ix[3], const double w[3][4], double t[8]) noexcept {
        double acc0[R] = {}, acc1[R] = {};
        if (k == 1) {
            for (int e = 0; e < 4; ++e) {
                const double ww = w[0][e];
                const size_t off = size_t(ix[0] + e) * size_t(R);
                const double* __restrict c0 = T0 + off;
                const double* __restrict c1 = T1 + off;
                for (int q = 0; q < R; ++q) { acc0[q] += ww * c0[q]; acc1[q] += ww * c1[q]; }
            }
        } else if (k == 2) {
            for (int d = 0; d < 4; ++d) {
                const size_t r0 = size_t(ix[0] + d) * size_t(N);
                for (int e = 0; e < 4; ++e) {
                    const double ww = w[0][d] * w[1][e];
                    const size_t off = (r0 + size_t(ix[1] + e)) * size_t(R);
                    const double* __restrict c0 = T0 + off;
                    const double* __restrict c1 = T1 + off;
                    for (int q = 0; q < R; ++q) { acc0[q] += ww * c0[q]; acc1[q] += ww * c1[q]; }
                }
            }
        } else {
            for (int d = 0; d < 4; ++d) {
                const size_t r0 = size_t(ix[0] + d) * size_t(N);
                for (int e = 0; e < 4; ++e) {
                    const double w2 = w[0][d] * w[1][e];
                    const size_t r1 = (r0 + size_t(ix[1] + e)) * size_t(N);
                    for (int g = 0; g < 4; ++g) {
                        const double ww = w2 * w[2][g];
                        const size_t off = (r1 + size_t(ix[2] + g)) * size_t(R);
                        const double* __restrict c0 = T0 + off;
                        const double* __restrict c1 = T1 + off;
                        for (int q = 0; q < R; ++q) { acc0[q] += ww * c0[q]; acc1[q] += ww * c1[q]; }
                    }
                }
            }
        }
        for (int q = 0; q < R; ++q) t[q] = b * acc0[q] + a * acc1[q];
    }

    static inline double dotS(const double* __restrict a, const double* __restrict b, int n) noexcept {
        double s = 0.0;
        for (int i = 0; i < n; ++i) s += a[i] * b[i];
        return s;
    }

    inline double tblProcess(double u) noexcept {
        if (!(std::fabs(u) < kMaxIn)) { ++samples; ++fails; return 0.0; }
        const int N = tblN, k = tblK, r = tblR, n1 = tblN1, nss = ns;
        const bool useBuf = (n1 <= kMaxTblN1);
        double* __restrict x = useBuf ? tblSbuf[tblCur] : tblS.data();
        x[nss] = u;
        int ix[3] = {0, 0, 0}; double w[3][4] = {};
        const double* __restrict pQ = tblQ.data();
        for (int a = 0; a < k; ++a) {
            const double q = dotS(pQ + size_t(a) * size_t(n1), x, n1);
            if (!(q > -1e9 && q < 1e9)) { ++fails; ++samples; tblInit(); return 0.0; }
            if (q < 0.0 || q > double(N - 1)) {
                ++tblClip;
                for (int i = 0; i < nss; ++i) s[size_t(i)] = x[i];
                const double y = processFullNewton(u);
                double* __restrict x2 = useBuf ? tblSbuf[tblCur ^ 1] : tblS2.data();
                for (int i = 0; i < nss; ++i) x2[i] = s[size_t(i)];
                x2[nss + 1] = 1.0;
                if (useBuf) tblCur ^= 1; else std::swap(tblS, tblS2);
                return y;
            }
            const int z = std::min(std::max(int(q), 1), N - 3); const double d = q - z;
            ix[a] = z - 1;
            const double dm1 = d - 1.0, dm2 = d - 2.0, dp1 = d + 1.0;
            w[a][0] = (-1.0 / 6.0) * d * dm1 * dm2;
            w[a][1] = 0.5 * dp1 * dm1 * dm2;
            w[a][2] = -0.5 * dp1 * d * dm2;
            w[a][3] = (1.0 / 6.0) * dp1 * d * dm1;
        }
        double t[8] = {};
        if (tblPotGrp >= 0) {
            switch (r) {
                case 1: tblInterpR2<1>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ix, w, t); break;
                case 2: tblInterpR2<2>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ix, w, t); break;
                case 3: tblInterpR2<3>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ix, w, t); break;
                case 4: tblInterpR2<4>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ix, w, t); break;
                default: {
                    auto accN = [&](size_t off, double ww) noexcept {
                        const double wa = ww * tblA_slice, wb = ww * tblB_slice;
                        const double* c0 = tblT0 + off; const double* c1 = tblT1 + off;
                        for (int q = 0; q < r; ++q) t[q] += wb * c0[q] + wa * c1[q];
                    };
                    if (k == 1) { for (int e = 0; e < 4; ++e) accN(size_t(ix[0] + e) * size_t(r), w[0][e]); }
                    else if (k == 2) { for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) accN((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(r), w[0][d] * w[1][e]); }
                    else for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) { const double w2 = w[0][d] * w[1][e]; for (int g = 0; g < 4; ++g) accN(((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(N) + size_t(ix[2] + g)) * size_t(r), w2 * w[2][g]); }
                    break;
                }
            }
        } else {
            const double* __restrict T = tblOwnRef().data();
            switch (r) {
                case 1: tblInterpR<1>(T, N, k, ix, w, t); break;
                case 2: tblInterpR<2>(T, N, k, ix, w, t); break;
                case 3: tblInterpR<3>(T, N, k, ix, w, t); break;
                case 4: tblInterpR<4>(T, N, k, ix, w, t); break;
                default:
                    if (k == 1) { for (int e = 0; e < 4; ++e) { const double* c1 = T + size_t(ix[0] + e) * size_t(r); for (int q = 0; q < r; ++q) t[q] += w[0][e] * c1[q]; } }
                    else if (k == 2) { for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) { const double ww = w[0][d] * w[1][e]; const double* c1 = T + (size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(r); for (int q = 0; q < r; ++q) t[q] += ww * c1[q]; } }
                    else for (int d = 0; d < 4; ++d) for (int e = 0; e < 4; ++e) { const double w2 = w[0][d] * w[1][e]; for (int g = 0; g < 4; ++g) { const double ww = w2 * w[2][g]; const double* c1 = T + ((size_t(ix[0] + d) * size_t(N) + size_t(ix[1] + e)) * size_t(N) + size_t(ix[2] + g)) * size_t(r); for (int q = 0; q < r; ++q) t[q] += ww * c1[q]; } }
                    break;
            }
        }
        const double y = dotS(tblY.data(), x, n1) + dotS(tblYR.data(), t, r);
        double* __restrict x2 = useBuf ? tblSbuf[tblCur ^ 1] : tblS2.data();
        const double* __restrict pA = tblA.data();
        const double* __restrict pAR = tblAR.data();
        bool ok = std::isfinite(y);
        for (int i = 0; i < nss; ++i) { x2[i] = dotS(pA + size_t(i) * size_t(n1), x, n1) + dotS(pAR + size_t(i) * size_t(r), t, r); ok &= std::isfinite(x2[i]); }
        ++samples;
        if (!ok) { ++fails; tblInit(); return 0.0; }
        if (useBuf) tblCur ^= 1; else std::swap(tblS, tblS2);
        return y;
    }

    inline void tblProcessStereo(Model& R, double uL, double uR, double& yL, double& yR) noexcept {
        if (!(std::fabs(uL) < kMaxIn && std::fabs(uR) < kMaxIn)) { yL = tblProcess(uL); yR = R.tblProcess(uR); return; }
#if defined(GMK_X64_AVX2)
        const int N = tblN, k = tblK, r = tblR, n1 = tblN1, nss = ns;
        double* __restrict xL = tblSbuf[tblCur];
        double* __restrict xR = R.tblSbuf[R.tblCur];
        xL[nss] = uL; xR[nss] = uR;
        alignas(16) __m128d xv[kMaxTblN1];
        for (int j = 0; j < n1; ++j) xv[j] = _mm_set_pd(xR[j], xL[j]);
        int ixL[3] = {}, ixR[3] = {};
        double wL[3][4] = {}, wR[3][4] = {};
        const double* __restrict pQ = tblQ.data();
        const double nm1 = double(N - 1);
        for (int a = 0; a < k; ++a) {
            const double* __restrict qr = pQ + size_t(a) * size_t(n1);
            __m128d qv = _mm_setzero_pd();
            for (int j = 0; j < n1; ++j) qv = _mm_add_pd(qv, _mm_mul_pd(_mm_set1_pd(qr[j]), xv[j]));
            alignas(16) double q2[2]; _mm_store_pd(q2, qv);
            if (!(q2[0] >= 0.0 && q2[0] <= nm1) || !(q2[1] >= 0.0 && q2[1] <= nm1)) {
                yL = tblProcess(uL); yR = R.tblProcess(uR); return;
            }
            auto setW = [&](double q, int& ix, double w[4]) noexcept {
                const int z = std::min(std::max(int(q), 1), N - 3); const double d = q - z;
                ix = z - 1;
                const double dm1 = d - 1.0, dm2 = d - 2.0, dp1 = d + 1.0;
                w[0] = (-1.0 / 6.0) * d * dm1 * dm2;
                w[1] = 0.5 * dp1 * dm1 * dm2;
                w[2] = -0.5 * dp1 * d * dm2;
                w[3] = (1.0 / 6.0) * dp1 * d * dm1;
            };
            setW(q2[0], ixL[a], wL[a]);
            setW(q2[1], ixR[a], wR[a]);
        }
        double tL[8] = {}, tR[8] = {};
        if (tblPotGrp >= 0) {
            switch (r) {
                case 1: tblInterpR2<1>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ixL, wL, tL); tblInterpR2<1>(R.tblT0, R.tblT1, R.tblA_slice, R.tblB_slice, N, k, ixR, wR, tR); break;
                case 2: tblInterpR2<2>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ixL, wL, tL); tblInterpR2<2>(R.tblT0, R.tblT1, R.tblA_slice, R.tblB_slice, N, k, ixR, wR, tR); break;
                case 3: tblInterpR2<3>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ixL, wL, tL); tblInterpR2<3>(R.tblT0, R.tblT1, R.tblA_slice, R.tblB_slice, N, k, ixR, wR, tR); break;
                case 4: tblInterpR2<4>(tblT0, tblT1, tblA_slice, tblB_slice, N, k, ixL, wL, tL); tblInterpR2<4>(R.tblT0, R.tblT1, R.tblA_slice, R.tblB_slice, N, k, ixR, wR, tR); break;
                default: yL = tblProcess(uL); yR = R.tblProcess(uR); return;
            }
        } else {
            const double* __restrict TL = tblOwnRef().data();
            const double* __restrict TR = R.tblOwnRef().data();
            switch (r) {
                case 1: tblInterpR<1>(TL, N, k, ixL, wL, tL); tblInterpR<1>(TR, N, k, ixR, wR, tR); break;
                case 2: tblInterpR<2>(TL, N, k, ixL, wL, tL); tblInterpR<2>(TR, N, k, ixR, wR, tR); break;
                case 3: tblInterpR<3>(TL, N, k, ixL, wL, tL); tblInterpR<3>(TR, N, k, ixR, wR, tR); break;
                case 4: tblInterpR<4>(TL, N, k, ixL, wL, tL); tblInterpR<4>(TR, N, k, ixR, wR, tR); break;
                default: yL = tblProcess(uL); yR = R.tblProcess(uR); return;
            }
        }
        alignas(16) __m128d tv[8];
        for (int q = 0; q < r; ++q) tv[q] = _mm_set_pd(tR[q], tL[q]);
        const double* __restrict pY = tblY.data();
        const double* __restrict pYR = tblYR.data();
        __m128d yv = _mm_setzero_pd();
        for (int j = 0; j < n1; ++j) yv = _mm_add_pd(yv, _mm_mul_pd(_mm_set1_pd(pY[j]), xv[j]));
        for (int q = 0; q < r; ++q) yv = _mm_add_pd(yv, _mm_mul_pd(_mm_set1_pd(pYR[q]), tv[q]));
        alignas(16) double y2[2]; _mm_store_pd(y2, yv);
        yL = y2[0]; yR = y2[1];
        bool okL = std::isfinite(yL), okR = std::isfinite(yR);
        double* __restrict x2L = tblSbuf[tblCur ^ 1];
        double* __restrict x2R = R.tblSbuf[R.tblCur ^ 1];
        const double* __restrict pA = tblA.data();
        const double* __restrict pAR = tblAR.data();
        for (int i = 0; i < nss; ++i) {
            const double* __restrict arow = pA + size_t(i) * size_t(n1);
            const double* __restrict arrow = pAR + size_t(i) * size_t(r);
            __m128d sv = _mm_setzero_pd();
            for (int j = 0; j < n1; ++j) sv = _mm_add_pd(sv, _mm_mul_pd(_mm_set1_pd(arow[j]), xv[j]));
            for (int q = 0; q < r; ++q) sv = _mm_add_pd(sv, _mm_mul_pd(_mm_set1_pd(arrow[q]), tv[q]));
            alignas(16) double s2_[2]; _mm_store_pd(s2_, sv);
            x2L[i] = s2_[0]; x2R[i] = s2_[1];
            okL &= std::isfinite(s2_[0]); okR &= std::isfinite(s2_[1]);
        }
        if (okL) tblCur ^= 1; else { ++fails; tblInit(); yL = 0.0; }
        if (okR) R.tblCur ^= 1; else { ++R.fails; R.tblInit(); yR = 0.0; }
        ++samples; ++R.samples;
#else
        yL = tblProcess(uL); yR = R.tblProcess(uR);
#endif
    }
    int ncore = 0;
    int corePort[kMaxCore]{};
    double cLs[kMaxCore]{}, cL[kMaxCore]{}, cL0[kMaxCore]{}, g0c[kMaxCore]{}, i0c[kMaxCore]{}, Yc[kMaxCore]{}, xPrev[kMaxCore]{};
    double Mcc[kMaxCore * kMaxCore]{};
    std::vector<double> McV, ScV;
    double ydc = 0, Dlin = 0;
    bool linReady = false, linAllowed = true;
    bool gainAtReady = false;
    std::vector<double> Wl, Gu, GU, JG, Al, Bl, Cl; std::vector<int> wpiv; std::vector<std::complex<double>> Zl, zx;
    double Du = 0, Ddc = 0;

    // SMW low-rank pot update state (preallocated in prepare())
#if GMK_PORT_BLOCKS_ON
    // Port blocks: v + Km i(v) = p is one system of nv equations, but Km seldom couples every device to every other. Behind an op-amp output a voltage goes on and nothing comes back (SSL G-Bus:
    // rectifier -> log -> timing -> threshold -> VCA). Take the graph "port l moves port q", |Km(q,l)| / |Km(l,l)| = volts at q per volt at l however hard the device conducts; its strongly connected
    // groups, in topological order, are solved one after the other, each by this same Newton at its own size with its own iteration count. (The undirected graph is one piece: the rejected
    // `nldecompose`.) Only for groups that send back nothing: a return path of 1e-6 (1176LN output pair) was tried with predicted currents and repeated sweeps, right to -120 dB but slower than the
    // dense solver. And only when no group is over half the ports: below that the dense AVX2 kernels win. A block that fails leaves the sample to the dense solver.
    // Structure is found in prepare(); the audio thread allocates nothing.
    static constexpr double kBlkLink = 1e-12;
    static constexpr int kBlkMinPorts = 6;
    std::vector<Model> blkSub;
    std::vector<int> blkPerm, blkAt;                              // ports in solving order; first place of each block, then nv
    std::vector<double> blkK, blkRem;                             // Km in that order (column-major); port sources less the blocks already solved
    bool blkOn = false, blkGood = false, blkLive = false, blkState = false;
    long blkFallbacks = 0;

    double blkRatio(const std::vector<double>& Kx, int q, int l) const noexcept {
        double d = std::fabs(Kx[size_t(l * nv + l)]), top = 0.0; const double a = std::fabs(Kx[size_t(q * nv + l)]);
        for (int i = 0; i < nv; ++i) top = std::max(top, std::fabs(Kx[size_t(i * nv + l)]));
        if (d < 1e-9 * top) d = top;                                           // a port no current of its own can move (op-amp and VCA outputs): its largest effect anywhere
        return a > 0.0 ? a / d : 0.0;
    }

    void blkSetup() {
        blkOn = false; blkSub.clear();
        if (nv < kBlkMinPorts || linReady || tkp.on) return;
        const size_t n = size_t(nv); std::vector<char> to(n * n, 0);
        auto mark = [&](const std::vector<double>& Kx) { for (int q = 0; q < nv; ++q) for (int l = 0; l < nv; ++l) if (!(blkRatio(Kx, q, l) <= kBlkLink)) to[size_t(q) * n + size_t(l)] = 1; };
        mark(Km); for (int a = 0; a < nAnchors; ++a) mark(anchors[a].Km0);      // pots elsewhere: links open there too
        for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) to[size_t(q) * n + size_t(l)] = 1;   // ports of one device stay together
        for (size_t k = 0; k < n; ++k) for (size_t i = 0; i < n; ++i) if (to[i * n + k]) for (size_t j = 0; j < n; ++j) to[i * n + j] |= to[k * n + j];
        std::vector<int> grp(n, -1); int ng = 0;
        for (size_t i = 0; i < n; ++i) if (grp[i] < 0) { for (size_t j = i; j < n; ++j) if (j == i || (to[i * n + j] && to[j * n + i])) grp[j] = ng; ++ng; }
        for (size_t i = 0; i < n; ++i) if (2 * std::count(grp.begin(), grp.end(), grp[i]) > nv + 1) return;
        std::vector<char> done(size_t(ng), 0); blkPerm.clear(); blkAt.assign(1, 0);
        for (int step = 0; step < ng; ++step) for (int g = 0; g < ng; ++g) if (!done[size_t(g)]) {                       // next group that only finished groups drive
            bool ready = true;
            for (size_t i = 0; i < n; ++i) if (grp[i] == g) for (size_t j = 0; j < n; ++j) if (to[i * n + j] && grp[j] != g && !done[size_t(grp[j])]) ready = false;
            if (!ready) continue;
            for (int i = 0; i < nv; ++i) if (grp[size_t(i)] == g) blkPerm.push_back(i);
            blkAt.push_back(int(blkPerm.size())); done[size_t(g)] = 1; break;
        }
        blkState = false;
        blkSub.resize(size_t(ng));
        for (int b = 0; b < ng; ++b) blkSub[size_t(b)].blkInit(*this, &blkPerm[size_t(blkAt[size_t(b)])], blkAt[size_t(b) + 1] - blkAt[size_t(b)]);
        for (int b = 0; b + 1 < ng; ++b) {
            for (double& x : blkSub[size_t(b)].curv) x *= 10.0;       // what a step leaves over in a block, the amplifiers behind it multiply
            for (double& x : blkSub[size_t(b)].vRevCut) x = -1e300;   // keep full curvature on upstream blocks ahead of downstream gain/hysteresis
        }
        for (auto& d : dev) blkState |= d.kind == 2 || d.kind == 6 || d.kind == 12;
        blkK.assign(n * n, 0.0); blkRem.assign(n, 0.0);
        blkOn = true; blkLive = false; blkFallbacks = 0; blkSync();
    }

    void blkInit(const Model& P, const int* ports, int m) {                    // this Model = the ports `ports` of P, only the parts Newton uses
        c = P.c; nv = m; ns = 0; M = 0; fs = P.fs; hasAvx2 = P.hasAvx2; rtMode = P.rtMode;
        const size_t n = size_t(m); std::vector<int> at(size_t(P.nv), -1);
        for (int i = 0; i < m; ++i) at[size_t(ports[i])] = i;
        dev.clear(); for (const auto& d : P.dev) if (at[size_t(d.k)] >= 0) { dev.push_back(d); dev.back().k = at[size_t(d.k)]; }
        blk.resize(n); bsz.resize(n); vcrit.resize(n); curv.resize(n);
        curvRev.resize(n); vRevCut.resize(n); revPair.resize(n); revOva.resize(n); revOvb.resize(n);
        for (size_t i = 0; i < n; ++i) {
            const size_t p = size_t(ports[i]);
            blk[i] = at[size_t(P.blk[p])]; bsz[i] = P.bsz[p]; vcrit[i] = P.vcrit[p]; curv[i] = P.curv[p];
            curvRev[i] = P.curvRev[p]; vRevCut[i] = P.vRevCut[p];
            if (P.revPair[p] >= 0) {
                revPair[i] = at[size_t(P.revPair[p])];
                if (revPair[i] < 0) vRevCut[i] = -1e300;
            } else revPair[i] = -1;
            revOva[i] = P.revOva[p]; revOvb[i] = P.revOvb[p];
        }
        for (auto* x : {&v, &vn, &vprev, &vpp, &vJ, &vEx, &vTan, &vsave, &pin, &pinPrev, &cur, &dv, &dRef, &rRef, &invd}) x->assign(n, 0.0);
        for (auto* x : {&Km, &Ji, &Jf, &Jlu, &Wi, &WiK}) x->assign(n * n, 0.0);
        gtmp.assign(n + 8, 0.0); gtmp2.assign(n + 8, 0.0); jpiv.assign(n, 0);
    }

    void blkSync() noexcept {                                                  // Km moved (pot, rate)
        if (!blkOn) return;
        const int n = nv, nb = int(blkSub.size()); bool good = true;
        for (int b = 0; b < nb; ++b) for (int l = blkAt[size_t(b)]; l < blkAt[size_t(b) + 1]; ++l) for (int q = 0; q < n; ++q) {
            const int pq = blkPerm[size_t(q)], pl = blkPerm[size_t(l)]; blkK[size_t(l * n + q)] = Km[size_t(pq * n + pl)];
            if (q < blkAt[size_t(b)]) good &= blkRatio(Km, pq, pl) <= kBlkLink;                         // a pot opened a way back: dense until it closes
        }
        for (int b = 0; b < nb; ++b) {
            Model& S = blkSub[size_t(b)]; const int o = blkAt[size_t(b)], m = S.nv;
            for (int q = 0; q < m; ++q) for (int l = 0; l < m; ++l) S.Km[size_t(q * m + l)] = blkK[size_t((o + l) * n + o + q)];
            S.syncKmT(); S.luValid = false;
        }
        if (good != blkGood) blkLive = false;
        blkGood = good;
    }

    void blkSeed() noexcept {                                                  // voltages were moved elsewhere (reset, dense step)
        for (size_t b = 0; b < blkSub.size(); ++b) {
            Model& S = blkSub[b]; const int o = blkAt[b];
            for (int q = 0; q < S.nv; ++q) { const size_t i = size_t(q), p = size_t(blkPerm[size_t(o + q)]); S.v[i] = v[p]; S.vprev[i] = vprev[p]; S.vpp[i] = vpp[p]; }
            S.luValid = false; S.ordOk = false; S.pinOk = false; S.errEx = S.errTan = 0.0; S.keepWait = 0; S.keepBack = 1; S.keepHits = 0;
        }
        blkLive = true;
    }
    void blkDevState() noexcept {                                              // hysteresis and opto memory: this Model owns and advances it, its blocks read a copy
        for (size_t b = 0; b < blkSub.size(); ++b) for (auto& s_ : blkSub[b].dev) if (s_.kind == 2 || s_.kind == 6 || s_.kind == 12)
            for (auto& d : dev) if (d.k == blkPerm[size_t(blkAt[b] + s_.k)]) {
                if (d.kind == 12) std::copy_n(d.p + kChanMem, kChanMemN, s_.p + kChanMem);
                else for (int j : {2, 4, 10, 14}) s_.p[j] = d.p[j];
            }
    }

    bool blkSolve() noexcept {
        if (!blkLive) blkSeed();
        if (blkState) blkDevState();                                           // every sample: InnerSteps and dc() write this Model's copy
        const int n = nv, nb = int(blkSub.size()); double* __restrict rem = blkRem.data(); long itMax = 0;
        for (int q = 0; q < n; ++q) rem[q] = pin[size_t(blkPerm[size_t(q)])];
        for (int b = 0; b < nb; ++b) {
            Model& S = blkSub[size_t(b)]; const int o = blkAt[size_t(b)], m = S.nv; const long f0 = S.fails, i0 = S.iters;
            for (int q = 0; q < m; ++q) S.pin[size_t(q)] = rem[o + q];
            if (!S.solvePorts() || S.fails != f0) return false;
            itMax = std::max(itMax, S.iters - i0);
            for (int l = 0; l < m; ++l) { const double x = S.cur[size_t(l)]; const double* __restrict k = &blkK[size_t((o + l) * n)]; for (int q = o + m; q < n; ++q) rem[q] -= k[q] * x; }
        }
        for (int b = 0; b < nb; ++b) { const Model& S = blkSub[size_t(b)]; const int o = blkAt[size_t(b)];
            for (int q = 0; q < S.nv; ++q) { const size_t p = size_t(blkPerm[size_t(o + q)]); vpp[p] = vprev[p]; vprev[p] = v[p]; v[p] = S.v[size_t(q)]; cur[p] = S.cur[size_t(q)]; } }
        ++samples; iters += itMax; maxit = std::max(maxit, itMax);
        return true;
    }
#else
    void blkSetup() noexcept {}
    void blkSync() noexcept {}
#endif
#ifdef GMK_VEC_NEWTON
    // Fast solver of 9..16 ports (kernels: 01c_vec_newton.h). Newton on p - v - Km i(v) = 0 with a second-order step: x1 = W^-1 r, then x2 = -W^-1 Km ((J - Jf) x1 + i'' x1^2 / 2), W = P (I + Km Jf).
    // The inverse of the last sample is kept while it is good enough: (J - Jf) x1 is exactly what it gets wrong. The accepted current is i + Jf (x1 + x2) + q, which satisfies p = v + Km i to
    // rounding, so an accepted sample obeys the network equations and only the device law carries the error below.
    //
    // Stop (vecNewton): an estimate of the volts still missing, below kStepTol. c = i''/i' (curv, 1/V: 1/(N VT) for a junction). What the step leaves out is, in volts at the port where it arises,
    // c^2 |x1|^3 / 6 + c |x1| |x2| (third order of the device law); what reaches a port behind an amplifying device was already amplified once in x2, hence 1.4 max(c |x1|) max|x2|; and for a kept
    // inverse the next term of its series, |x2| times the ratio of the last two terms at the worst port. The larger of the three, no JFET in another region, no port limited: accept. Checked with one
    // more full Newton step (test_dk_vec_newton.py): 4e-7 V left at worst, 1e-10 V typical, solvePorts() 4e-7 and 2e-9. Never a fixed count, never a shortened step.
    // x2 is taken only inside the radius of the series (c |x1| <= 3): without that hot amplifiers ran into cycles, 0.6 % of the samples; with it 0.005 %.
    // Falls back to solvePorts(), from the same last solution: NaN, a step of 1e5 V, 40 iterations.
    VecState vec;
    void vecDrop() noexcept { vec.ordered = vec.luOk = false; vec.wait = 0; vec.back = 1; }        // Km moved, or a reset: the same output after it, to the bit
    void vecSetup() noexcept {
        vec = VecState{};
        if (!hasAvx2 || nv < 9 || nv > 16 || !(kStepTol > 0.0 && kStepTol <= 1e-7)) return;         // the estimate of the stop is checked at 1e-7 V; a build with a looser one keeps solvePorts()
        VecState& S = vec; VecDev& D = S.D; D.gs = c->gshift;
        for (double& x : D.bV) x = -1e300;
        for (int q = 0; q < 16; ++q) {
            S.cut[q] = S.brk[q] = -1e300; S.vcr[q] = S.vt2[q] = 1e300; S.ra[q] = S.rb[q] = q < nv ? q : 0;
            if (q < nv) { S.cvF[q] = curv[size_t(q)]; S.cvR[q] = curvRev[size_t(q)]; S.cut[q] = vRevCut[size_t(q)]; S.vcr[q] = vcrit[size_t(q)]; }
        }
        for (const auto& d : dev) {                                            // diodes first: their junction lanes come before those of the JFETs
            const double* p = d.p; const int k = d.k;
            if (d.kind == 0) {
                if (p[3] > 0.0 || D.nj == VecDev::kJ) return;
                D.jk[D.nj] = k; D.jis[D.nj] = p[0]; D.jivt[D.nj++] = 1.0 / (p[1] * VT); S.vt2[k] = 2 * p[1] * VT;
            } else if (d.kind == 1) {
                if (p[13] != 0.5 || D.nb == VecDev::kB) return;
                const int l = D.nb++; D.kb[l] = k; D.IS[l] = p[0]; D.ISE[l] = p[9]; D.ISC[l] = p[11]; for (int n = 0; n < 10; ++n) D.C[n][l] = d.c[n];
                if (p[17] > 0.0) { D.bA[l] = p[17]; D.bB[l] = d.c[10]; D.bI[l] = p[19]; D.bV[l] = d.c[11]; S.brk[k] = std::max(d.c[12] - p[17], d.c[11]); }
                S.vt2[k] = 2 * p[3] * VT; S.vt2[k + 1] = 2 * p[4] * VT;
            } else if (d.kind != 3) return;
            if (d.kind != 0) { S.ra[k] = S.ra[k + 1] = k; S.rb[k] = S.rb[k + 1] = k + 1; }
        }
        for (const auto& d : dev) if (d.kind == 3) {
            const double* p = d.p; if (D.nf == VecDev::kF || D.nj + 2 > VecDev::kJ) return;
            const int f = D.nf++; D.fk[f] = d.k; D.vto[f] = p[0]; D.beta[f] = p[1]; D.lam[f] = p[2];
            for (int k = d.k; k < d.k + 2; ++k) {                              // gate junctions off below -0.3 V: what is left there is the channel, third order only through LAMBDA
                D.jk[D.nj] = k; D.jis[D.nj] = p[3]; D.jivt[D.nj++] = 1.0 / (p[4] * VT); S.vt2[k] = 2 * p[4] * VT; S.cut[k] = -0.3; S.cvR[k] = 4.0;
            }
        }
        S.on = true;
    }
    void vecOrder() noexcept {                                                 // row order of a full partial pivoting of I + Km J: first sample, and when a block multiplier passes kVecMaxL
        VecState& S = vec; const int n = nv; double A[256]; const double* K_ = Km.data();
        for (int r = 0; r < n; ++r) { S.at[r] = r; for (int l = 0; l < n; ++l) A[r * n + l] = (r == l) + K_[r * n + S.ra[l]] * S.Jb[2 * l] + K_[r * n + S.rb[l]] * S.Jb[2 * l + 1]; }
        for (int k = 0; k < n; ++k) {
            int p = k; for (int r = k + 1; r < n; ++r) if (std::fabs(A[r * n + k]) > std::fabs(A[p * n + k])) p = r;
            jpiv[size_t(k)] = p; if (p != k) { std::swap(S.at[k], S.at[p]); for (int l = 0; l < n; ++l) std::swap(A[k * n + l], A[p * n + l]); }
            const double d = 1.0 / (A[k * n + k] == 0.0 ? 1e-30 : A[k * n + k]);
            for (int r = k + 1; r < n; ++r) { const double f = A[r * n + k] * d; for (int l = k + 1; l < n; ++l) A[r * n + l] -= f * A[k * n + l]; }
        }
        std::memset(KmP, 0, sizeof KmP); std::memset(S.E, 0, sizeof S.E);
        for (int r = 0; r < 16; ++r) { if (r >= n) S.at[r] = r; S.E[S.at[r] * 16 + r] = 1.0; }         // rows past n read zero ports, their columns are the identity
        for (int r = 0; r < n; ++r) for (int l = 0; l < n; ++l) KmP[l * 16 + r] = K_[S.at[r] * n + l];
        for (int r = 0; r < n; ++r) ordPos[S.at[r]] = r;                      // one order for both solvers: refreshOrdered_avx2 may use it, but an LU made with another one is void
        for (int f = 0; f < S.D.nf; ++f) {                                     // channel curvature in volts: i'' = 2 beta through the port impedances of this Km, 4 at least
            const int k = S.D.fk[f]; const double z = std::max(std::max(std::fabs(K_[k * n + k]), std::fabs(K_[k * n + k + 1])), std::max(std::fabs(K_[(k + 1) * n + k]), std::fabs(K_[(k + 1) * n + k + 1])));
            S.cvR[k] = S.cvR[k + 1] = std::max(4.0, 2.0 * S.D.beta[f] * z);
        }
        S.ordered = ordOk = true; luValid = jfOk = wiOk = false;
    }
    // One sample: S.pin, S.vo (last solution), S.vx (first guess: extrapolation) -> S.v, S.i. dp: change of the port sources, or null.
    template <int N> GMK_AVX2_FN GMK_NOINLINE bool vecNewton(const double* dp, long& its) noexcept {
        VecState& S = vec; constexpr int B = (N + 3) / 4; const __m256d z = _mm256_setzero_pd(); constexpr double tol = kStepTol;
        __m256d v[4], r[4]; alignas(32) double tmp[16], old[16];
        vecLoad(S.vx, v);
        if (dp) {                                                              // the kept inverse, solved for that change, is the better guess on fast signals
            vecRows(dp, S.at, r); vecApply<N>(S.AI, r);
            for (int k = 0; k < 4; ++k) v[k] = _mm256_add_pd(r[k], _mm256_load_pd(S.vo + 4 * k));
            vecStore(S.vt, v);
        }
        vecLoad(S.vo, r);
        if (vecMayLimit(S, v, r)) { vecStore(S.v, v); limit(S.v, S.vo); vecLoad(S.v, v); }
        bool renew = !S.luOk; double prev = 1e300;
        for (int it = 1; it <= 40; ++it) {
            vecStore(S.v, v); vecEval(S.D, S.v, S.i, S.Jb);
            for (int k = 0; k < 4; ++k) _mm256_store_pd(tmp + 4 * k, _mm256_sub_pd(_mm256_load_pd(S.pin + 4 * k), v[k]));
            if (it == 1 && !renew && S.wait > 0) { --S.wait; renew = true; }
            __m256d x1[4], x2[4]; double m1 = 0, m2 = 0, rho = 0, err = 0; int nan;
            for (;;) {
                if (renew) {
                    if (!(S.ordered && ordOk)) vecOrder();
                    if (!vecInvert<N>(S.AI, KmP, S.Jb, S.ra, S.rb, S.E)) { vecOrder(); vecInvert<N>(S.AI, KmP, S.Jb, S.ra, S.rb, S.E); }
                    std::memcpy(S.Jf, S.Jb, sizeof S.Jf); S.luOk = true;
                }
                vecRows(tmp, S.at, x1); vecSubMul<N>(KmP, S.i, x1); vecApply<N>(S.AI, x1); vecStore(S.x1, x1);
                std::memset(S.q, 0, sizeof S.q);                                // q = (J - Jf) x1 + i'' x1^2 / 2
                if (!renew) for (int j = 0; j < N; ++j) { S.q[S.ra[j]] += (S.Jb[2 * j] - S.Jf[2 * j]) * S.x1[j]; S.q[S.rb[j]] += (S.Jb[2 * j + 1] - S.Jf[2 * j + 1]) * S.x1[j]; }
                vecQuad(S.D, S.v, S.x1, S.q);
                for (int k = 0; k < 4; ++k) x2[k] = z;
                vecSubMul<N>(KmP, S.q, x2); vecApply<N>(S.AI, x2);
                __m256d n1 = z, n2 = z, e = z, c1 = z, un = z, ca[4], cb[4]; const __m256d revOk = _mm256_castsi256_pd(_mm256_set1_epi64x(S.D.denOk ? -1 : 0));
                for (int k = 0; k < B; ++k) {                                  // c: curvature of each port, that of an off junction where v, v + x1 and v + x1 + x2 are all below its cut
                    const __m256d w1 = _mm256_add_pd(v[k], x1[k]), top = _mm256_max_pd(v[k], _mm256_max_pd(w1, _mm256_add_pd(w1, x2[k]))), a = vecAbs(x1[k]), b = vecAbs(x2[k]);
                    const __m256d c_ = _mm256_blendv_pd(_mm256_load_pd(S.cvF + 4 * k), _mm256_load_pd(S.cvR + 4 * k), _mm256_and_pd(revOk, _mm256_cmp_pd(top, _mm256_load_pd(S.cut + 4 * k), _CMP_LT_OQ)));
                    un = _mm256_or_pd(un, _mm256_cmp_pd(a, b, _CMP_UNORD_Q)); ca[k] = _mm256_mul_pd(c_, a); cb[k] = _mm256_mul_pd(c_, b); n1 = _mm256_max_pd(a, n1); n2 = _mm256_max_pd(b, n2); c1 = _mm256_max_pd(ca[k], c1);
                    e = _mm256_max_pd(e, _mm256_mul_pd(ca[k], _mm256_fmadd_pd(_mm256_set1_pd(1.0 / 6), _mm256_mul_pd(ca[k], a), b)));
                }
                nan = _mm256_movemask_pd(un); if (nan) break;                // max_pd drops a NaN of one lane, so nothing below may be the test for it
                m1 = vecHmax(n1); m2 = vecHmax(n2); rho = vecHmax(c1); err = std::max(vecHmax(e), 1.4 * rho * m2);
                if (renew) break;
                __m256d g = z; const __m256d lo = _mm256_set1_pd(0.02 * rho + 1e-300);       // the step after x2 is x2 times the ratio of the last two, port by port (a small port may drive the one that moves most)
                for (int k = 0; k < B; ++k) g = _mm256_max_pd(g, _mm256_div_pd(cb[k], _mm256_add_pd(ca[k], lo)));
                const double chord = m2 * std::max(m2 / (m1 + 1e-300), vecHmax(g)); err = std::max(err, chord);
                if (m2 <= 0.25 * m1 && (it > 1 || chord <= tol)) break;
                renew = true;                                                  // inverse too old here; refused on a first step: for the next 1, 2, 4.. 16 samples do not even try
                if (it == 1) { S.wait = S.back; S.back = std::min(2 * S.back, 16); }
            }
            const bool fresh = renew; renew = false; if (!fresh && it == 1) S.back = 1;
            if (nan || !(m1 < 1e5) || !(m2 < 1e300)) { S.lost += it; return false; }
            const bool two = m2 <= 0.5 * m1 && rho <= 3.0;                     // else the series of the exponential says nothing: plain Newton step
            __m256d w[4], dx[4]; for (int k = 0; k < 4; ++k) { dx[k] = two ? _mm256_add_pd(x1[k], x2[k]) : x1[k]; w[k] = _mm256_add_pd(v[k], dx[k]); }
            vecStore(tmp, w); bool ok = two && err < tol && vecSameRegion(S.D, tmp);
            if (vecMayLimit(S, w, v)) { vecStore(old, v); if (limit(tmp, old)) { ok = false; renew = true; } vecLoad(tmp, w); }
            if (ok) {
                vecStore(S.v, w); vecStore(tmp, dx);
                for (int j = 0; j < N; ++j) { S.i[S.ra[j]] += S.Jf[2 * j] * tmp[j]; S.i[S.rb[j]] += S.Jf[2 * j + 1] * tmp[j]; }
                for (int k = 0; k < B; ++k) _mm256_store_pd(S.i + 4 * k, _mm256_add_pd(_mm256_load_pd(S.i + 4 * k), _mm256_load_pd(S.q + 4 * k)));
                __m256d eE = z, eT = z;                                         // the two guesses compared as in solvePorts(): curvature x distance^2
                for (int k = 0; k < B; ++k) {
                    const __m256d c_ = _mm256_load_pd(S.cvF + 4 * k), a = _mm256_sub_pd(w[k], _mm256_load_pd(S.vx + 4 * k)), b = _mm256_sub_pd(w[k], _mm256_load_pd(S.vt + 4 * k));
                    eE = _mm256_max_pd(eE, _mm256_mul_pd(c_, _mm256_mul_pd(a, a))); eT = _mm256_max_pd(eT, _mm256_mul_pd(c_, _mm256_mul_pd(b, b)));
                }
                errEx += 0.25 * (vecHmax(eE) + 1e-30 - errEx);
                if (dp) errTan += 0.25 * (vecHmax(eT) + 1e-30 - errTan); else errTan = 0.98 * errTan + 1e-30;
                its = it; return true;
            }
            if (m1 > 1e-2 || m1 > 0.25 * prev) renew = true;
            prev = m1; for (int k = 0; k < 4; ++k) v[k] = w[k];
        }
        S.lost += 40; return false;
    }
    bool vecNewtonAny(const double* dp, long& its) noexcept {                  // an odd count takes the next even size (port nv: zero, identity column): half the code to compile
#ifdef GMK_DK_NV_ONLY
        if constexpr (GMK_DK_NV_ONLY >= 9 && GMK_DK_NV_ONLY <= 16) return vecNewton<(GMK_DK_NV_ONLY + 1) & ~1>(dp, its); else { (void)dp; (void)its; return false; }
#else
        return nv <= 10 ? vecNewton<10>(dp, its) : nv <= 12 ? vecNewton<12>(dp, its) : nv <= 14 ? vecNewton<14>(dp, its) : vecNewton<16>(dp, its);
#endif
    }
    bool vecStep() noexcept {                                                  // solvePorts() for the circuits of vecSetup(). False: nothing written but the state dropped
        VecState& S = vec; const int n = nv; const bool tang = S.luOk && pinOk && 0.5 * errEx > kStepTol && errTan <= errEx; alignas(32) double dp[16] = {};
        for (int q = 0; q < n; ++q) { const size_t i = size_t(q); S.pin[q] = pin[i]; S.vo[q] = v[i]; S.vx[q] = 3 * (v[i] - vprev[i]) + vpp[i]; dp[q] = pin[i] - pinPrev[i]; }
        long its = 0;
        if (!vecNewtonAny(tang ? dp : nullptr, its)) { vecDrop(); ++S.fallbacks; luValid = pinOk = false; return false; }
        for (int q = 0; q < n; ++q) { const size_t i = size_t(q); vpp[i] = vprev[i]; vprev[i] = v[i]; v[i] = S.v[q]; cur[i] = S.i[q]; pinPrev[i] = pin[i]; }
        pinOk = curOk = true; ++S.solved; ++samples; iters += its; maxit = std::max(maxit, its);
        return true;
    }
    // processFullNewton() with one product for [s' ; y]
    double vecProcess(double u) noexcept {
        alignas(32) double p[16], a[32];
        vecPre(PUT, PuP, PdcP, SUT, SuP, SdcP, s.data(), u, ns, p, a);
        for (int q = 0; q < nv; ++q) pin[size_t(q)] = p[q];
        if (!solveNonlinearStep()) { refuse(); return 0.0; }
        if (vecPost(SNT, cur.data(), nv, ns, a) && std::fabs(a[ns]) < 1e6) { std::copy_n(a, ns, s.data()); advanceDevices(); refusedRun = 0; return a[ns]; }
        refuse(); return 0.0;
    }
#else
    void vecSetup() noexcept {}
    void vecDrop() noexcept {}
#endif

    static constexpr int kMaxAnchors = 5;
    int npe = 0, nAnchors = 0;
    SmwAnchor anchors[kMaxAnchors];
    std::vector<double> Wm, Zm, rhsS, zS, Ysm, Ssm;

    static double potG(const Pot& p, double x) noexcept { return 1.0 / std::max(p.tot * (p.hi ? 1 - x : x), 1e-3); }

    void smwReserve() {
        npe = (int)c->pots.size();
        nAnchors = 0;
        const int m = std::max(npe, 1);
        Wm.assign((size_t)M * m, 0.0); Zm.assign((size_t)M * m, 0.0);
        rhsS.assign(M, 0.0); zS.assign(M, 0.0);
        Ysm.assign((size_t)m * nr, 0.0); Ssm.assign((size_t)m * m, 0.0);
    }

    void solveRhs(const double* rhs, double* out) noexcept {
        for (int i = 0; i < M; ++i) out[i] = rhs[piv[i]] * eqr[piv[i]];
        for (int i = 0; i < M; ++i) { double acc = out[i]; for (int j = 0; j < i; ++j) acc -= A[i * M + j] * out[j]; out[i] = acc; }
        for (int i = M - 1; i >= 0; --i) { double acc = out[i]; for (int j = i + 1; j < M; ++j) acc -= A[i * M + j] * out[j]; out[i] = acc / A[i * M + i]; }
        for (int i = 0; i < M; ++i) out[i] *= eqc[i];
    }

    void makeSmwRef(SmwAnchor& anc) {
        const int m = npe;
        anc.potRef.assign(c->npotgroups, 0.0);
        for (int g = 0; g < c->npotgroups; ++g) anc.potRef[g] = pot[g];
        anc.gRef.assign(m, 0.0);
        for (int k = 0; k < m; ++k) {
            const Pot& p = c->pots[k];
            anc.gRef[k] = potG(p, pot[p.group]);
            std::fill(rhsS.begin(), rhsS.end(), 0.0);
            if (p.a >= 0) rhsS[p.a] += 1.0;
            if (p.b >= 0) rhsS[p.b] -= 1.0;
            for (int i = 0; i < M; ++i) Wm[(size_t)i * m + k] = rhsS[i];
            solveRhs(rhsS.data(), zS.data());
            for (int i = 0; i < M; ++i) Zm[(size_t)i * m + k] = zS[i];
        }
        anc.WtZ.assign((size_t)m * m, 0.0);
        anc.WtX0.assign((size_t)m * nr, 0.0);
        for (int a = 0; a < m; ++a) {
            for (int k = 0; k < m; ++k) { double acc = 0; for (int i = 0; i < M; ++i) acc += Wm[(size_t)i * m + a] * Zm[(size_t)i * m + k]; anc.WtZ[a * m + k] = acc; }
            for (int col = 0; col < nr; ++col) { double acc = 0; for (int i = 0; i < M; ++i) acc += Wm[(size_t)i * m + a] * X[i * nr + col]; anc.WtX0[a * nr + col] = acc; }
        }
        anc.LZp.assign((size_t)nv * m, 0.0); anc.LZd.assign(m, 0.0); anc.LZs.assign((size_t)ns * m, 0.0);
        for (int k = 0; k < m; ++k) {
            for (int q = 0; q < nv; ++q) { double acc = 0; for (int i = 0; i < M; ++i) acc += NvM[q * M + i] * Zm[(size_t)i * m + k]; anc.LZp[q * m + k] = acc; }
            { double acc = 0; for (int i = 0; i < M; ++i) acc += dd[i] * Zm[(size_t)i * m + k]; anc.LZd[k] = acc; }
            for (int a = 0; a < ns; ++a) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Zm[(size_t)i * m + k]; anc.LZs[a * m + k] = acc; }
        }
        anc.Pu0 = Pu; anc.Pdc0 = Pdc; anc.PU0 = PU; anc.Km0 = Km;
        anc.DU0 = DU; anc.DN0 = DN; anc.Su0 = Su; anc.Sdc0 = Sdc; anc.SU0 = SU; anc.SN0 = SN;
        anc.Du0 = Du; anc.Ddc0 = Ddc;
    }

    void precomputeSmwAnchors() {
        nAnchors = 0;
        if (hasEc || npe == 0 || npe > kMaxSmwPots || c->npotgroups <= 0) return;
        if (c->npotgroups == 1) {
            const double saved = pot[0];
            static constexpr double kPts[kMaxAnchors] = {0.05, 0.25, 0.50, 0.75, 0.95};
            for (int a = 0; a < kMaxAnchors; ++a) {
                pot[0] = kPts[a];
                rebuild(2 * fs);
                makeSmwRef(anchors[a]);
            }
            nAnchors = kMaxAnchors;
            pot[0] = saved;
            setPots(pot.data(), true);
            dcStale = false;
        } else {                                                           // away from the ends: from 1 mOhm (a pot at 0 or 1) the way back to a high-ohm pot is singular
            const std::vector<double> saved = pot; bool atEnd = false;
            for (auto& x : pot) { const double y = std::min(std::max(x, 0.05), 0.95); if (y != x) { x = y; atEnd = true; } }
            if (atEnd) rebuild(2 * fs);
            makeSmwRef(anchors[0]);
            nAnchors = 1;
            if (atEnd) { const std::vector<double> x = saved; setPots(x.data(), true); dcStale = false; }
        }
    }

    bool smwUpdateFrom(const SmwAnchor& anc) noexcept {
        if (hasEc) return false;
        const int m = npe;
        double D[kMaxSmwPots];
        for (int k = 0; k < m; ++k) { const Pot& p = c->pots[k]; D[k] = potG(p, pot[p.group]) - anc.gRef[k]; }
        for (int a = 0; a < m; ++a) for (int k = 0; k < m; ++k) Ssm[a * m + k] = (a == k ? 1.0 : 0.0) + D[a] * anc.WtZ[a * m + k];
        for (int a = 0; a < m; ++a) for (int col = 0; col < nr; ++col) Ysm[a * nr + col] = D[a] * anc.WtX0[a * nr + col];
        for (int k = 0; k < m; ++k) {
            int pv = k; for (int i = k + 1; i < m; ++i) if (std::fabs(Ssm[i * m + k]) > std::fabs(Ssm[pv * m + k])) pv = i;
            if (std::fabs(Ssm[pv * m + k]) < 1e-9) return false;
            if (pv != k) {
                for (int j = 0; j < m; ++j) std::swap(Ssm[k * m + j], Ssm[pv * m + j]);
                for (int col = 0; col < nr; ++col) std::swap(Ysm[k * nr + col], Ysm[pv * nr + col]);
            }
            for (int i = k + 1; i < m; ++i) {
                const double f = Ssm[i * m + k] / Ssm[k * m + k];
                for (int j = k; j < m; ++j) Ssm[i * m + j] -= f * Ssm[k * m + j];
                for (int col = 0; col < nr; ++col) Ysm[i * nr + col] -= f * Ysm[k * nr + col];
            }
        }
        for (int i = m - 1; i >= 0; --i) for (int col = 0; col < nr; ++col) {
            double acc = Ysm[i * nr + col];
            for (int j = i + 1; j < m; ++j) acc -= Ssm[i * m + j] * Ysm[j * nr + col];
            Ysm[i * nr + col] = acc / Ssm[i * m + i];
        }
        const double* Y = Ysm.data();
        auto upd = [&](const double* lz, int col) noexcept { double a = 0; for (int k = 0; k < m; ++k) a += lz[k] * Y[k * nr + col]; return a; };
        for (int q = 0; q < nv; ++q) {
            const double* lz = &anc.LZp[q * m];
            Pu[q] = anc.Pu0[q] - upd(lz, 0); Pdc[q] = anc.Pdc0[q] - upd(lz, 1);
            for (int j = 0; j < ns; ++j) PU[q * ns + j] = anc.PU0[q * ns + j] - upd(lz, 2 + j);
            for (int j = 0; j < nv; ++j) Km[q * nv + j] = anc.Km0[q * nv + j] - upd(lz, 2 + ns + j);
        }
        Du = anc.Du0 - upd(anc.LZd.data(), 0); Ddc = anc.Ddc0 - upd(anc.LZd.data(), 1);
        for (int j = 0; j < ns; ++j) DU[j] = anc.DU0[j] - upd(anc.LZd.data(), 2 + j);
        for (int j = 0; j < nv; ++j) DN[j] = anc.DN0[j] - upd(anc.LZd.data(), 2 + ns + j);
        for (int a = 0; a < ns; ++a) {
            const double* lz = &anc.LZs[a * m];
            Su[a] = anc.Su0[a] - upd(lz, 0); Sdc[a] = anc.Sdc0[a] - upd(lz, 1);
            for (int j = 0; j < ns; ++j) SU[a * ns + j] = anc.SU0[a * ns + j] - upd(lz, 2 + j);
            for (int j = 0; j < nv; ++j) SN[a * nv + j] = anc.SN0[a * nv + j] - upd(lz, 2 + ns + j);
        }
        syncKmT(); tubeMats(); blkSync();
        return true;
    }

    void assembleG() noexcept {
        std::fill(G.begin(), G.end(), 0.0);
        for (auto& t : c->G0) G[t.r * M + t.c] += t.v;
        for (auto& p : c->pots) {
            double x = pot[p.group]; double R = std::max(p.tot * (p.hi ? 1 - x : x), 1e-3), g = 1 / R;
            if (p.a >= 0) G[p.a * M + p.a] += g;
            if (p.b >= 0) G[p.b * M + p.b] += g;
            if (p.a >= 0 && p.b >= 0) { G[p.a * M + p.b] -= g; G[p.b * M + p.a] -= g; }
        }
    }

    void factorSolve() noexcept {
        for (int i = 0; i < M; ++i) {
            double rmax = 0.0;
            for (int j = 0; j < M; ++j) rmax = std::max(rmax, std::fabs(A[i * M + j]));
            eqr[i] = rmax > 0.0 ? 1.0 / rmax : 1.0;
            for (int j = 0; j < M; ++j) A[i * M + j] *= eqr[i];
        }
        for (int j = 0; j < M; ++j) {
            double cmax = 0.0;
            for (int i = 0; i < M; ++i) cmax = std::max(cmax, std::fabs(A[i * M + j]));
            eqc[j] = cmax > 0.0 ? 1.0 / cmax : 1.0;
            for (int i = 0; i < M; ++i) A[i * M + j] *= eqc[j];
        }
        for (int i = 0; i < M; ++i) piv[i] = i;
        for (int k = 0; k < M; ++k) {
            int p = k; double best = std::fabs(A[k * M + k]);
            for (int i = k + 1; i < M; ++i) if (std::fabs(A[i * M + k]) > best) { best = std::fabs(A[i * M + k]); p = i; }
            if (p != k) { for (int j = 0; j < M; ++j) std::swap(A[k * M + j], A[p * M + j]); std::swap(piv[k], piv[p]); }
            double d = A[k * M + k]; if (d == 0.0) A[k * M + k] = d = 1e-30;
            for (int i = k + 1; i < M; ++i) {
                double f = (A[i * M + k] /= d);
                if (f != 0) for (int j = k + 1; j < M; ++j) A[i * M + j] -= f * A[k * M + j];
            }
        }
        for (int col = 0; col < nr; ++col) {
            for (int i = 0; i < M; ++i) {
                int src = piv[i]; double b;
                if (col == 0) b = bu[src]; else if (col == 1) b = bdc[src];
                else if (col < 2 + ns) b = Um[src * ns + (col - 2)];
                else if (col < 2 + ns + nv) b = NiM[src * nv + (col - 2 - ns)];
                else b = bec[src];
                X[i * nr + col] = b * eqr[src];
            }
            for (int i = 0; i < M; ++i) { double acc = X[i * nr + col]; for (int j = 0; j < i; ++j) acc -= A[i * M + j] * X[j * nr + col]; X[i * nr + col] = acc; }
            for (int i = M - 1; i >= 0; --i) { double acc = X[i * nr + col]; for (int j = i + 1; j < M; ++j) acc -= A[i * M + j] * X[j * nr + col]; X[i * nr + col] = acc / A[i * M + i]; }
            for (int i = 0; i < M; ++i) X[i * nr + col] *= eqc[i];
        }
        // One refinement step, residual in double-double: the states carry 2K x (rail volts, DC flux of a class-A output transformer), so the 1e-8 that plain LU leaves on a node matrix
        // with K near 1 walked the output 3e-5 V off its DC point (1176LN). Same step in dk_engine.py set_fs(). Off the audio thread, like rebuild().
        for (int col = 0; col < nr; ++col) {
            for (int i = 0; i < M; ++i) {
                double hi = col == 0 ? bu[i] : col == 1 ? bdc[i] : col < 2 + ns ? Um[i * ns + (col - 2)] : col < 2 + ns + nv ? NiM[i * nv + (col - 2 - ns)] : bec[i], lo = 0.0;
                for (int j = 0; j < M; ++j) {
                    const double a = -(G[i * M + j] + K * Cd[i * M + j]); if (a == 0.0) continue;
                    const double x = X[j * nr + col], p = a * x, e = std::fma(a, x, -p), t = hi + p, z = t - hi;
                    lo += ((hi - (t - z)) + (p - z)) + e; hi = t;
                }
                refr[i] = hi + lo;
            }
            solveRhs(refr.data(), refx.data());
            for (int i = 0; i < M; ++i) if (std::isfinite(refx[i])) X[i * nr + col] += refx[i];
        }
    }

    void rebuild(double Kval) noexcept {
        K = Kval; assembleG();
        for (int i = 0; i < M * M; ++i) A[i] = G[i] + K * Cd[i];
        factorSolve();
        auto Xc = [&](int i, int col) noexcept { return X[i * nr + col]; };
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
        for (int a = 0; a < ns; ++a) {
            double su = 0, sdc_ = 0;
            for (int i = 0; i < M; ++i) { double w = 2 * K * Qm[a * M + i]; if (w == 0) continue; su += w * Xc(i, 0); sdc_ += w * Xc(i, 1); }
            Su[a] = su; Sdc[a] = sdc_;
            for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Xc(i, 2 + j); SU[a * ns + j] = acc - (a == j ? 1.0 : 0.0); }
            for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Xc(i, 2 + ns + j); SN[a * nv + j] = acc; }
        }
        if (hasEc) {
            const int ecCol = 2 + ns + nv;
            for (int q = 0; q < nv; ++q) {
                double ae = 0;
                for (int i = 0; i < M; ++i) { double w = NvM[q * M + i]; if (w != 0) ae += w * Xc(i, ecCol); }
                Pec[q] = ae;
            }
            double de = 0;
            for (int i = 0; i < M; ++i) de += dd[i] * Xc(i, ecCol);
            Dec = de;
            for (int a = 0; a < ns; ++a) {
                double se = 0;
                for (int i = 0; i < M; ++i) { double w = 2 * K * Qm[a * M + i]; if (w != 0) se += w * Xc(i, ecCol); }
                Sec[a] = se;
            }
        } else {
            std::fill(Pec.begin(), Pec.end(), 0.0);
            std::fill(Sec.begin(), Sec.end(), 0.0);
            Dec = 0.0;
        }
        syncKmT(); tubeMats(); blkSync();
    }

    void eval(const double* vv, double* i, double* Jo) noexcept {
        evalDev(vv, i, Jo);
        if (!c) return;
        const double g = c->gshift;
        if (g != 0.0) for (auto& d : dev) {                                    // 0.16.26: exact split, i(v) = S v + i'(v)
            const int k = d.k;
            if (d.kind == 0) { i[k] -= g * vv[k]; if (Jo) Jo[k * nv + k] -= g; }
            else if (d.kind == 1 || d.kind == 3) {
                i[k] += g * vv[k + 1]; i[k + 1] -= g * (vv[k] + vv[k + 1]);
                if (Jo) { Jo[k * nv + k + 1] += g; Jo[(k + 1) * nv + k] -= g; Jo[(k + 1) * nv + k + 1] -= g; }
            }
        }
    }
    // 0.16.32 M-B: tubes-only evaluation in phases (all exp, then all log1p, then all pow) so the libm latency chains of the tubes of a stage
    // overlap (rude_tube 7-14 % less CPU per sample). Same operations per value as evalDev -> bit-exact (test_tube_eval_il). Only when every
    // device is a pentode (kind 9) or a triode (kind 4), none with the GG grid law, at most 8; otherwise false and evalDev runs per device.
    bool evalTubesIL(const double* vv, double* i, double* Jo) noexcept {
        if constexpr ((GMK_DEV_MASK & ((1u << 4) | (1u << 9))) == 0) return false;   // no tube in this build: per-device path
        constexpr int MX = 8; const int nd = int(dev.size());
        if (nd > MX) return false;
        for (int j = 0; j < nd; ++j) { const Dev& d = dev[j]; if (!((d.kind == 9 && !(d.p[8] > 0.0)) || (d.kind == 4 && !(d.p[7] > 0.0) && !(d.p[10] > 0.0 && d.p[11] > 0.0)))) return false; }
        if (Jo) for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) Jo[l * nv + q] = 0.0;
        const double g = GMIN_DEV;
        double A[MX], EA[MX], L1[MX], SG[MX], E1[MX], PW[MX], SV[MX], AT[MX], PU[MX], TH[MX], EG[MX];
        bool on[MX], scr[MX];
        // phase 1: arguments + first exp; independent calls (atan, screen pow, tanh, grid exp)
        for (int j = 0; j < nd; ++j) {
            const Dev& d = dev[j]; const int k = d.k; const double* p = d.p;
            if (d.kind == 4) {
                const double vpk = vv[k], vgk = vv[k + 1];
                on[j] = vpk > 0.0;
                if (on[j]) { const double sv = std::sqrt(p[4] + vpk * vpk); SV[j] = sv; const double a = p[3] * (1.0 / p[0] + vgk / sv); A[j] = a; EA[j] = fastExp(a > 50.0 ? -a : a); }
                if (p[5] > 0.0) { const double vt = p[6] * VT; EG[j] = expCutoff(vgk / vt); }
            } else {
                const double vpk = vv[k], vg2k = vv[k + 1], vg1k = vv[k + 2], mu = p[0], ex = p[1];
                on[j] = !(vpk <= 0.0 || vg2k <= 1e-6);
                if (on[j]) { const double a = p[4] * (1.0 / mu + vg1k / vg2k); A[j] = a; EA[j] = fastExp(a > 50.0 ? -a : a); AT[j] = std::atan(vpk / p[5]); }
                scr[j] = !(vg2k <= 0.0 || (vg2k / mu + vg1k) <= 1e-30);
                if (scr[j]) { const double u2 = vg2k / mu + vg1k; PU[j] = (ex == 1.5 ? u2 * std::sqrt(u2) : std::pow(u2, ex)); TH[j] = vg2k < 0.5 ? fastTanh(vg2k * 100.0) : 1.0; }
                if (p[6] > 0.0) { const double vt = p[7] * VT; EG[j] = expCutoff(vg1k / vt); }
            }
        }
        // phase 2: softplus
        for (int j = 0; j < nd; ++j) if (on[j]) {
            const double a = A[j], ea = EA[j];
            if (a > 50.0) { L1[j] = a + std::log1p(ea); SG[j] = 1.0 / (1.0 + ea); }
            else if (a < -50.0) { L1[j] = ea; SG[j] = ea / (1.0 + ea); }
            else { L1[j] = std::log1p(ea); SG[j] = ea / (1.0 + ea); }
        }
        // phase 3: e1^ex
        for (int j = 0; j < nd; ++j) if (on[j]) {
            const Dev& d = dev[j]; const double* p = d.p; const int k = d.k;
            const double e1 = d.kind == 4 ? (vv[k] / p[3]) * L1[j] : (vv[k + 1] / p[4]) * L1[j]; E1[j] = e1;
            if (e1 > 1e-30) { const double ex = p[1]; PW[j] = ex == 1.5 ? e1 * std::sqrt(e1) : std::pow(e1, ex); }
        }
        // phase 4: assemble (formulas as in evalDev)
        for (int j = 0; j < nd; ++j) {
            const Dev& d = dev[j]; const int k = d.k; const double* p = d.p;
            if (d.kind == 4) {
                const double vpk = vv[k], vgk = vv[k + 1], ex = p[1], kg1 = p[2], kp = p[3], isg = p[5], ng = p[6];
                if (!on[j]) { i[k] = g * vpk; if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; } }
                else {
                    const double sv = SV[j], l1p = L1[j], sig = SG[j], e1 = E1[j];
                    if (e1 <= 1e-30) { i[k] = g * vpk; if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; } }
                    else {
                        double de1_pk = l1p / kp - (vpk * vpk * vgk / (sv * sv * sv)) * sig;
                        double de1_gk = (vpk / sv) * sig;
                        const double coef = (2.0 / kg1) * PW[j];
                        const double dcoef = ex * coef / e1;
                        i[k] = coef + g * vpk;
                        if (Jo) { Jo[k * nv + k] = dcoef * de1_pk + g; Jo[k * nv + k + 1] = dcoef * de1_gk; }
                    }
                }
                if (isg > 0.0) {
                    const double vt = ng * VT, eg = EG[j];
                    i[k + 1] = isg * (eg - 1.0) + g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = isg * eg / vt + g; }
                } else { i[k + 1] = g * vgk; if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = g; } }
            } else {
                const double vpk = vv[k], vg2k = vv[k + 1], vg1k = vv[k + 2], mu = p[0], ex = p[1], kg1 = p[2], kg2 = p[3], kp = p[4], kvb = p[5], isg = p[6], ng = p[7];
                if (!on[j]) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                else {
                    const double l1p = L1[j], sig = SG[j], e1 = E1[j];
                    if (e1 <= 1e-30) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                    else {
                        double at = AT[j], dat = kvb / (kvb * kvb + vpk * vpk);
                        const double base = PW[j] / kg1, dbase = ex * base / e1;
                        double de1_g2 = l1p / kp - (vg1k / vg2k) * sig, de1_g1 = sig;
                        i[k] = base * at + g * vpk;
                        if (Jo) { Jo[k * nv + k] = base * dat + g; Jo[k * nv + k + 1] = dbase * de1_g2 * at; Jo[k * nv + k + 2] = dbase * de1_g1 * at; }
                    }
                }
                if (!scr[j]) { i[k + 1] = g * vg2k; if (Jo) Jo[(k + 1) * nv + k + 1] = g; }
                else {
                    const double u2 = vg2k / mu + vg1k, pu2 = PU[j] / kg2, du2 = ex * pu2 / u2;
                    const double sg = TH[j];
                    const double dsg = vg2k < 0.5 ? 100.0 * (1.0 - sg * sg) : 0.0;
                    i[k + 1] = pu2 * sg + g * vg2k;
                    if (Jo) { Jo[(k + 1) * nv + k + 1] = du2 * sg / mu + pu2 * dsg + g; Jo[(k + 1) * nv + k + 2] = du2 * sg; }
                }
                if (isg > 0.0) { double vt = ng * VT, eg = EG[j]; i[k + 2] = isg * (eg - 1.0) + g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = isg * eg / vt + g; }
                else { i[k + 2] = g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = g; }
            }
        }
        return true;
    }
    bool evalSemiIL(const double* vv, double* i, double* Jo, uint64_t& doneMask, bool& joZeroed) noexcept {
        doneMask = 0;
        joZeroed = false;
#if defined(GMK_KMT_AVX2) && !defined(GMK_DK_LIBM_REF)
        if (!hasAvx2) return false;
        if constexpr ((GMK_DEV_MASK & ((1u << 0) | (1u << 1) | (1u << 3))) == 0) return false;
        const int nd = int(dev.size());
        if (nd == 0) return false;
        double* __restrict ea = eaScratch;
        double* __restrict er = erScratch;
        int off[64];
        uint64_t eligMask = 0;
        int na = 0;
        const int ndCap = (nd < 64) ? nd : 64;
        for (int j = 0; j < ndCap; ++j) {
            const Dev& d = dev[size_t(j)];
            const int kd = d.kind;
            if (kd == 0) {
                if (d.p[3] > 0.0) continue;
                if (na + 1 > 80) continue;
                off[j] = na;
                const double vt = d.p[1] * VT;
                ea[na++] = vv[d.k] / vt;
                eligMask |= (uint64_t(1) << j);
            } else if (kd == 3) {
                if (na + 2 > 80) continue;
                off[j] = na;
                const double vt = d.p[4] * VT;
                ea[na++] = vv[d.k] / vt;
                ea[na++] = vv[d.k + 1] / vt;
                eligMask |= (uint64_t(1) << j);
            } else if (kd == 1) { // kind == 1 BJT
                const double* dc_ = d.c;
                const double* p = d.p;
                const double vbe = vv[d.k], vbc = vv[d.k + 1];
                const int need = 2 + (p[9] != 0.0 ? 1 : 0) + (p[11] != 0.0 ? 1 : 0) + (vbe < dc_[11] ? 1 : 0);
                if (na + need > 80) continue;
                off[j] = na;
                ea[na++] = vbe * dc_[0];
                ea[na++] = vbc * dc_[1];
                if (p[9] != 0.0) ea[na++] = vbe * dc_[2];
                if (p[11] != 0.0) ea[na++] = vbc * dc_[3];
                if (vbe < dc_[11]) ea[na++] = -(vbe + p[17]) * dc_[10];
                eligMask |= (uint64_t(1) << j);
            }
        }
        if (na == 0) return false;
        evalExpBatchAvx2(ea, er, na);
        if (Jo) {
            for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) Jo[l * nv + q] = 0.0;
            joZeroed = true;
        }
        const double g = GMIN_DEV;
        // Pre-pass: batch 4-wide AVX2 div/sqrt/div in chunks of 4 for high-injection NKF==0.5 BJTs.
        int bjtIdx[32]; int nbjt = 0;
        alignas(32) double bjtCbe[4], bjtGbe[4], bjtCbc[4], bjtGbc[4], bjtCben[4], bjtGben[4], bjtCbcn[4], bjtGbcn[4];
        alignas(32) double bjtDen[4], bjtArg[4], bjtInvDen[4], bjtSq[4], bjtInvOp[4];
        for (int j = 0; j < ndCap; ++j) {
            if (((eligMask >> j) & 1u) == 0) continue;
            const Dev& d = dev[size_t(j)];
            if (d.kind == 1 && nbjt < 32 && d.p[13] == 0.5 && (d.c[8] != 0.0 || d.c[9] != 0.0)) {
                bjtIdx[nbjt++] = j;
            }
        }
        uint64_t bjtDoneMask = 0;
        for (int b0 = 0; b0 + 4 <= nbjt; b0 += 4) {
            for (int b = 0; b < 4; ++b) {
                const Dev& d = dev[size_t(bjtIdx[b0 + b])]; const int k = d.k; const double* p = d.p; const double* dc_ = d.c;
                int idx = off[bjtIdx[b0 + b]];
                const double IS = p[0], ISE = p[9], ISC = p[11];
                const double vbe = vv[k], vbc = vv[k + 1];
                const double ef = er[idx++], er_ = er[idx++];
                const double cbe = IS * (ef - 1.0) + g * vbe, gbe = IS * ef * dc_[0] + g;
                const double cbc = IS * (er_ - 1.0) + g * vbc, gbc = IS * er_ * dc_[1] + g;
                double cben = 0.0, gben = 0.0, cbcn = 0.0, gbcn = 0.0;
                if (ISE != 0.0) { const double en = er[idx++]; cben = ISE * (en - 1.0); gben = ISE * en * dc_[2]; }
                if (ISC != 0.0) { const double en = er[idx++]; cbcn = ISC * (en - 1.0); gbcn = ISC * en * dc_[3]; }
                if (vbe < dc_[11]) { const double eb = p[19] * er[idx++]; cben -= eb; gben += eb * dc_[10]; }
                double den = 1.0 - dc_[6] * vbc - dc_[7] * vbe;
                if (std::fabs(den) < 1e-12) den = (den >= 0.0) ? 1e-12 : -1e-12;
                bjtCbe[b] = cbe; bjtGbe[b] = gbe; bjtCbc[b] = cbc; bjtGbc[b] = gbc;
                bjtCben[b] = cben; bjtGben[b] = gben; bjtCbcn[b] = cbcn; bjtGbcn[b] = gbcn;
                bjtDen[b] = den;
                bjtArg[b] = std::max(1.0 + 4.0 * (dc_[8] * cbe + dc_[9] * cbc), 1e-30);
            }
            bjt4HighInjAvx2(bjtDen, bjtArg, bjtInvDen, bjtSq, bjtInvOp);
            for (int b = 0; b < 4; ++b) {
                const int dj = bjtIdx[b0 + b];
                const Dev& d = dev[size_t(dj)]; const int k = d.k; const double* dc_ = d.c;
                const double invDen = bjtInvDen[b], sq = bjtSq[b], invOp = bjtInvOp[b];
                const double cbe = bjtCbe[b], gbe = bjtGbe[b], cbc = bjtCbc[b], gbc = bjtGbc[b];
                const double iqb = 2.0 * bjtDen[b] * invOp;
                const double it = (cbe - cbc) * iqb;
                i[k] = it - cbc * dc_[5] - bjtCbcn[b];
                i[k + 1] = cbe * dc_[4] + bjtCben[b] + cbc * dc_[5] + bjtCbcn[b];
                if (Jo) {
                    const double dsqInvOp = (bjtArg[b] > 1e-30) ? (2.0 / (sq + bjtArg[b])) : 0.0;
                    const double idqbe = invDen * dc_[7] + dsqInvOp * dc_[8] * gbe;
                    const double idqbc = invDen * dc_[6] + dsqInvOp * dc_[9] * gbc;
                    Jo[k * nv + k] = gbe * iqb - it * idqbe;
                    Jo[k * nv + k + 1] = -gbc * iqb - it * idqbc - gbc * dc_[5] - bjtGbcn[b];
                    Jo[(k + 1) * nv + k] = gbe * dc_[4] + bjtGben[b];
                    Jo[(k + 1) * nv + k + 1] = gbc * dc_[5] + bjtGbcn[b];
                }
                bjtDoneMask |= (uint64_t(1) << dj);
            }
        }
        for (int j = 0; j < ndCap; ++j) {
            if (((eligMask >> j) & 1u) == 0) continue;
            if (((bjtDoneMask >> j) & 1u) != 0) continue;
            const Dev& d = dev[size_t(j)]; const int k = d.k; const double* p = d.p;
            int idx = off[j];
            if (d.kind == 0) {
                const double vt = p[1] * VT, e = er[idx++];
                i[k] = p[0] * (e - 1.0) + g * vv[k];
                if (Jo) Jo[k * nv + k] = p[0] * e / vt + g;
            } else if (d.kind == 3) {
                const double vgs = vv[k], vgd = vv[k + 1], vto = p[0], beta = p[1], lam = p[2], is = p[3], vt = p[4] * VT;
                const double egs = er[idx++], egd = er[idx++];
                const double iggs = is * (egs - 1.0) + g * vgs, ggs = is * egs / vt + g;
                const double iggd = is * (egd - 1.0) + g * vgd, ggd = is * egd / vt + g;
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
                i[k] = cd - iggd; i[k + 1] = iggs + iggd;
                if (Jo) {
                    Jo[k * nv + k] = dcd_gs; Jo[k * nv + k + 1] = dcd_gd - ggd;
                    Jo[(k + 1) * nv + k] = ggs; Jo[(k + 1) * nv + k + 1] = ggd;
                }
            } else { // scalar BJT (tail < 4 or non-NKF==0.5)
                const double IS = p[0], ISE = p[9], ISC = p[11], NKF = p[13];
                const double* dc_ = d.c;
                const double vbe = vv[k], vbc = vv[k + 1];
                const double ef = er[idx++], er_ = er[idx++];
                const double cbe = IS * (ef - 1.0) + g * vbe, gbe = IS * ef * dc_[0] + g;
                const double cbc = IS * (er_ - 1.0) + g * vbc, gbc = IS * er_ * dc_[1] + g;
                double cben = 0.0, gben = 0.0, cbcn = 0.0, gbcn = 0.0;
                if (ISE != 0.0) { const double en = er[idx++]; cben = ISE * (en - 1.0); gben = ISE * en * dc_[2]; }
                if (ISC != 0.0) { const double en = er[idx++]; cbcn = ISC * (en - 1.0); gbcn = ISC * en * dc_[3]; }
                if (vbe < dc_[11]) { const double eb = p[19] * er[idx++]; cben -= eb; gben += eb * dc_[10]; }
                const double ova = dc_[6], ovb = dc_[7];
                double den = 1.0 - ova * vbc - ovb * vbe;
                if (std::fabs(den) < 1e-12) den = (den >= 0.0) ? 1e-12 : -1e-12;
                double iqb, idqbe, idqbc;
                if (dc_[8] == 0.0 && dc_[9] == 0.0) {
                    const double q1 = 1.0 / den;
                    iqb = den; idqbe = q1 * ovb; idqbc = q1 * ova;
                } else if (NKF == 0.5) {
                    const double q2 = dc_[8] * cbe + dc_[9] * cbc;
                    const double arg = std::max(1.0 + 4.0 * q2, 1e-30);
                    const double sq = std::sqrt(arg);
                    const double invDen = 1.0 / den;
                    const double invOp = 1.0 / (1.0 + sq);
                    const double dsqInvOp = (1.0 + 4.0 * q2 > 0.0) ? (2.0 / (sq + arg)) : 0.0;
                    iqb = 2.0 * den * invOp;
                    idqbe = invDen * ovb + dsqInvOp * dc_[8] * gbe;
                    idqbc = invDen * ova + dsqInvOp * dc_[9] * gbc;
                } else {
                    const double q1 = 1.0 / den, dq1be = q1 * q1 * ovb, dq1bc = q1 * q1 * ova;
                    const double q2 = dc_[8] * cbe + dc_[9] * cbc;
                    const double arg = std::max(1.0 + 4.0 * q2, 1e-30), sq = std::pow(arg, NKF);
                    const double qb = q1 * (1.0 + sq) * 0.5;
                    const double dsq = (1.0 + 4.0 * q2 > 0.0) ? (NKF * 4.0 * std::pow(arg, NKF - 1.0)) : 0.0;
                    iqb = 1.0 / qb;
                    idqbe = iqb * (dq1be * (1.0 + sq) * 0.5 + q1 * dsq * dc_[8] * gbe * 0.5);
                    idqbc = iqb * (dq1bc * (1.0 + sq) * 0.5 + q1 * dsq * dc_[9] * gbc * 0.5);
                }
                const double it = (cbe - cbc) * iqb;
                i[k] = it - cbc * dc_[5] - cbcn;
                i[k + 1] = cbe * dc_[4] + cben + cbc * dc_[5] + cbcn;
                if (Jo) {
                    Jo[k * nv + k] = gbe * iqb - it * idqbe;
                    Jo[k * nv + k + 1] = -gbc * iqb - it * idqbc - gbc * dc_[5] - gbcn;
                    Jo[(k + 1) * nv + k] = gbe * dc_[4] + gben;
                    Jo[(k + 1) * nv + k + 1] = gbc * dc_[5] + gbcn;
                }
            }
        }
        doneMask = eligMask;
        if (nd <= 64) {
            const uint64_t allMask = (nd == 64) ? ~uint64_t(0) : ((uint64_t(1) << nd) - 1u);
            return eligMask == allMask;
        }
        return false;
#else
        (void)vv; (void)i; (void)Jo; return false;
#endif
    }
    void evalDev(const double* vv, double* i, double* Jo) noexcept {
#ifndef GMK_TUBE_IL_OFF
        if (evalTubesIL(vv, i, Jo)) return;
#endif
        uint64_t doneMask = 0;
        bool joZeroed = false;
        if (evalSemiIL(vv, i, Jo, doneMask, joZeroed)) return;
        if (Jo && !joZeroed) for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) Jo[l * nv + q] = 0.0;
        const double g = GMIN_DEV;
        for (int dj = 0; dj < int(dev.size()); ++dj) {
            if (dj < 64 && ((doneMask >> dj) & 1u) != 0) continue;
            auto& d = dev[size_t(dj)];
            int k = d.k; const double* p = d.p;
            if constexpr ((GMK_DEV_MASK & (1u << 2)) != 0) if (d.kind == 2) {
                double ls = p[0], L = p[1], l0 = p[2], a = (vv[k] + l0) / ls;
                if (l0 == 0.0 && p[3] <= 0.0 && std::fabs(a) < 1.0) {   // small signal: series, no libm
                    double shm, chm; sinhCoshM1(a, shm, chm); i[k] = ls / L * shm; if (Jo) Jo[k * nv + k] = chm / L; continue; }
                double a0 = std::max(-50.0, std::min(50.0, l0 / ls)), c0 = (l0 == 0.0) ? 1.0 : std::cosh(a0), s0 = (l0 == 0.0) ? 0.0 : std::sinh(a0);   // cosh(0) = 1, sinh(0) = 0
                double ac = std::max(-50.0, std::min(50.0, a)), ch, sh; if (std::fabs(ac) >= 1.0) { const double e_ = fastExp(ac), ei_ = 1.0 / e_; ch = 0.5 * (e_ + ei_); sh = 0.5 * (e_ - ei_) + (a - ac) * ch; } else { ch = std::cosh(ac); sh = std::sinh(ac) + (a - ac) * ch; }
                double ik = ls / L * (sh - s0) - c0 * vv[k] / L, gk = (ch - c0) / L;
                if (p[3] > 0.0) { double th = fastTanh((vv[k] - p[4]) / ls); ik += p[3] * th; gk += p[3] * (1.0 - th * th) / ls; }
                i[k] = ik; if (Jo) Jo[k * nv + k] = gk;
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 12)) != 0) if (d.kind == 12) {
                const ChanPoint o = chanAt(d, p[9] + vv[k]); i[k] = o.i - p[10] - vv[k] / p[8]; if (Jo) Jo[k * nv + k] = o.g - 1.0 / p[8];
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 0)) != 0) if (d.kind == 0) {
                double vt = p[1] * VT, e = expCutoff(vv[k] / vt);
                double ik = p[0] * (e - 1.0) + g * vv[k], gk = p[0] * e / vt + g;
                if (p[3] > 0.0 && vv[k] < 0.0) {
                    double ibv = p[4] > 0.0 ? p[4] : 1e-3, vb = (p[5] > 0.0 ? p[5] : p[1]) * VT;
                    double er = expCutoff(-(vv[k] + p[3]) / vb);
                    double er0 = fastExp(std::max(-p[3] / vb, -200.0));
                    ik -= ibv * (er - er0); gk += ibv * er / vb;
                }
                i[k] = ik; if (Jo) Jo[k * nv + k] = gk;
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 3)) != 0) if (d.kind == 3) {
                const double vgs = vv[k], vgd = vv[k + 1], vto = p[0], beta = p[1], lam = p[2], is = p[3], vt = p[4] * VT;
                double egs = expCutoff(vgs / vt), egd = expCutoff(vgd / vt);
                double iggs = is * (egs - 1.0) + g * vgs, ggs = is * egs / vt + g;
                double iggd = is * (egd - 1.0) + g * vgd, ggd = is * egd / vt + g;
                double vds = vgs - vgd, cd = 0.0, dcd_gs = 0.0, dcd_gd = 0.0;
                if (vds >= 0.0) {
                    double vgst = vgs - vto;
                    if (vgst > 0.0) {
                        double lmod = 1.0 + lam * vds;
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
                    double vgdt = vgd - vto;
                    if (vgdt > 0.0) {
                        double lmod = 1.0 - lam * vds, va = -vds;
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
                i[k] = cd - iggd; i[k + 1] = iggs + iggd;
                if (Jo) {
                    Jo[k * nv + k] = dcd_gs; Jo[k * nv + k + 1] = dcd_gd - ggd;
                    Jo[(k + 1) * nv + k] = ggs; Jo[(k + 1) * nv + k + 1] = ggd;
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 11)) != 0) if (d.kind == 11) {
                // Shichman-Hodges Level 1 MOSFET (ngspice-39 convention: v0 = v_DS, v1 = v_GS, pol via Nv/Ni).
                // p[0]=KP, p[1]=VTO, p[2]=LAMBDA, p[3]=IS_BD (0 disables), p[4]=N_BD (default 1.0).
                // p[5]=GAMMA > 0: third port v2 = v_BS, body effect with p[6]=PHI as ngspice mos1; its bulk diodes are kind 0 devices.
                // When vds < 0, swap effective D/S (va=-vds, vgd=vgs-vds); body diode (anode=S/B, cathode=D) conducts for -vds > 0.
                const double vds = vv[k], vgs = vv[k + 1], kp = p[0], lam = p[2], is_bd = p[3];
                double vto = p[1], arg = 0.0;
                if (p[5] > 0.0) {
                    const double vb = vv[k + 2] - (vds < 0.0 ? vds : 0.0), s0 = std::sqrt(p[6]);
                    const double s = vb <= 0.0 ? std::sqrt(p[6] - vb) : std::max(0.0, s0 - vb / (2.0 * s0));
                    vto += p[5] * (s - s0);
                    if (s > 0.0) arg = p[5] / (2.0 * (vb <= 0.0 ? s : s0));
                }
                double id_ch = 0.0, gds_ch = 0.0, gm_ch = 0.0;
                if (vds >= 0.0) {
                    const double vgst = vgs - vto;
                    if (vgst > 0.0) {
                        const double lmod = 1.0 + lam * vds;
                        if (vgst <= vds) {
                            id_ch = 0.5 * kp * vgst * vgst * lmod;
                            gm_ch = kp * vgst * lmod;
                            gds_ch = 0.5 * kp * vgst * vgst * lam;
                        } else {
                            id_ch = kp * (vgst - 0.5 * vds) * vds * lmod;
                            gm_ch = kp * vds * lmod;
                            gds_ch = kp * ((vgst - vds) * lmod + (vgst - 0.5 * vds) * vds * lam);
                        }
                    }
                } else {
                    const double va = -vds, vgdt = (vgs - vds) - vto;
                    if (vgdt > 0.0) {
                        const double lmod = 1.0 + lam * va;
                        double id_rev, gm_rev, gds_rev;
                        if (vgdt <= va) {
                            id_rev = 0.5 * kp * vgdt * vgdt * lmod;
                            gm_rev = kp * vgdt * lmod;
                            gds_rev = 0.5 * kp * vgdt * vgdt * lam;
                        } else {
                            id_rev = kp * (vgdt - 0.5 * va) * va * lmod;
                            gm_rev = kp * va * lmod;
                            gds_rev = kp * ((vgdt - va) * lmod + (vgdt - 0.5 * va) * va * lam);
                        }
                        id_ch = -id_rev;
                        gm_ch = -gm_rev;
                        gds_ch = gds_rev + gm_rev;
                    }
                }
                double i_bd = 0.0, g_bd = 0.0;
                if (is_bd > 0.0) {
                    const double n_bd = p[4] > 0.0 ? p[4] : 1.0, vt_bd = n_bd * VT;
                    const double ebd = expCutoff(-vds / vt_bd);
                    i_bd = -is_bd * (ebd - 1.0);
                    g_bd = is_bd * ebd / vt_bd;
                }
                i[k] = id_ch + i_bd + g * vds;
                i[k + 1] = g * vgs;
                if (Jo) {
                    Jo[k * nv + k] = gds_ch + g_bd + g; Jo[k * nv + k + 1] = gm_ch;
                    Jo[(k + 1) * nv + k] = 0.0;        Jo[(k + 1) * nv + k + 1] = g;
                }
                if (p[5] > 0.0) {
                    i[k + 2] = g * vv[k + 2];
                    if (Jo) {
                        const double gmb = gm_ch * arg;
                        if (vds < 0.0) Jo[k * nv + k] -= gmb;
                        Jo[k * nv + k + 2] = gmb; Jo[(k + 1) * nv + k + 2] = 0.0;
                        Jo[(k + 2) * nv + k] = 0.0; Jo[(k + 2) * nv + k + 1] = 0.0; Jo[(k + 2) * nv + k + 2] = g;
                    }
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 4)) != 0) if (d.kind == 4) {
                const double vpk = vv[k], vgk = vv[k + 1], mu = p[0], ex = p[1], kg1 = p[2], kp = p[3], kvb = p[4], isg = p[5], ng = p[6];
                if (vpk <= 0.0) {
                    i[k] = g * vpk;
                    if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; }
                } else {
                    double sv = std::sqrt(kvb + vpk * vpk);
                    double a = kp * (1.0 / mu + vgk / sv), l1p = 0.0, sig = 0.0;
                    if (a > 50.0) { double ea = fastExp(-a); l1p = a + std::log1p(ea); sig = 1.0 / (1.0 + ea); }
                    else if (a < -50.0) { double ea = fastExp(a); l1p = ea; sig = ea / (1.0 + ea); }
                    else { double ea = fastExp(a); l1p = std::log1p(ea); sig = ea / (1.0 + ea); }
                    double e1 = (vpk / kp) * l1p;
                    if (e1 <= 1e-30) {
                        i[k] = g * vpk;
                        if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; }
                    } else {
                        double de1_pk = l1p / kp - (vpk * vpk * vgk / (sv * sv * sv)) * sig;
                        double de1_gk = (vpk / sv) * sig;
                        const double coef = (2.0 / kg1) * (ex == 1.5 ? e1 * std::sqrt(e1) : std::pow(e1, ex));
                        const double dcoef = ex * coef / e1;
                        i[k] = coef + g * vpk;
                        if (Jo) { Jo[k * nv + k] = dcoef * de1_pk + g; Jo[k * nv + k + 1] = dcoef * de1_gk; }
                    }
                }
                if (p[7] > 0.0) {                                             // GG XI CG
                    double ig, dig; gridCurrent(vgk, p[7], p[8], p[9], ig, dig);
                    i[k + 1] = ig + g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = dig + g; }
                } else if (isg > 0.0) {
                    double vt = ng * VT, eg = expCutoff(vgk / vt);
                    i[k + 1] = isg * (eg - 1.0) + g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = isg * eg / vt + g; }
                } else {
                    i[k + 1] = g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = g; }
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 6)) != 0) if (d.kind == 6) {
                double vt = p[1] * VT, e = expCutoff(vv[k] / vt);
                i[k] = p[0] * (e - 1.0) + g * vv[k];
                const double u_eff = (p[13] > 0.0 && p[11] > 0.0 && p[12] > 0.0) ? ((1.0 - p[13]) * p[10] + p[13] * p[14]) : p[10];
                double xc = std::pow(std::max(u_eff, 0.0) / p[3], p[6]), gldr = 1.0 / p[4] + xc / (p[5] + p[9] * xc);
                i[k + 1] = gldr * vv[k + 1];
                if (Jo) { Jo[k * nv + k] = p[0] * e / vt + g; Jo[k * nv + k + 1] = 0.0; Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = gldr; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 7)) != 0) if (d.kind == 7) {
                const double ec_mv = p[0], r_in = p[1], i_max = p[2], alpha = fastLog(10.0) / (20.0 * ec_mv);
                double av = alpha * vv[k + 1], arg = std::max(-10.0, std::min(10.0, av)), gain = fastExp(arg);
                double iin = vv[k] / r_in, iraw = -iin * gain;
                i[k] = iin; if (Jo) Jo[k * nv + k] = 1.0 / r_in;
                if (i_max > 0.0) {
                    double th = fastTanh(iraw / i_max), sech2 = 1.0 - th * th;
                    i[k + 1] = i_max * th;
                    if (Jo) { Jo[(k + 1) * nv + k] = -(gain / r_in) * sech2; Jo[(k + 1) * nv + k + 1] = (av > -10.0 && av < 10.0) ? (-iin * gain * alpha) * sech2 : 0.0; }
                } else {
                    i[k + 1] = iraw;
                    if (Jo) { Jo[(k + 1) * nv + k] = -gain / r_in; Jo[(k + 1) * nv + k + 1] = (av > -10.0 && av < 10.0) ? (-iin * gain * alpha) : 0.0; }
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 8)) != 0) if (d.kind == 8) {
                const double vt_o = p[0], is_a = p[1], n_a = p[2], vt_a = n_a * VT;
                double ea = expCutoff(vv[k + 1] / vt_a), i_abc = is_a * (ea - 1.0) + g * vv[k + 1], g_abc = is_a * ea / vt_a + g;
                double arg = std::max(-50.0, std::min(50.0, vv[k] / (2.0 * vt_o))), th = fastTanh(arg), sech2 = 1.0 - th * th;
                i[k] = -i_abc * th; i[k + 1] = i_abc;
                if (Jo) { Jo[k * nv + k] = -i_abc * sech2 / (2.0 * vt_o); Jo[k * nv + k + 1] = -g_abc * th; Jo[(k + 1) * nv + k + 1] = g_abc; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 9)) != 0) if (d.kind == 9) {
                const double vpk = vv[k], vg2k = vv[k + 1], vg1k = vv[k + 2], mu = p[0], ex = p[1], kg1 = p[2], kg2 = p[3], kp = p[4], kvb = p[5], isg = p[6], ng = p[7];
                if (vpk <= 0.0 || vg2k <= 1e-6) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                else {
                    double a = kp * (1.0 / mu + vg1k / vg2k), ea, l1p, sig;
                    if (a > 50.0) { ea = fastExp(-a); l1p = a + std::log1p(ea); sig = 1.0 / (1.0 + ea); }
                    else if (a < -50.0) { ea = fastExp(a); l1p = ea; sig = ea / (1.0 + ea); }
                    else { ea = fastExp(a); l1p = std::log1p(ea); sig = ea / (1.0 + ea); }
                    double e1 = (vg2k / kp) * l1p;
                    if (e1 <= 1e-30) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                    else {
                        double at = std::atan(vpk / kvb), dat = kvb / (kvb * kvb + vpk * vpk);
                        const double base = (ex == 1.5 ? e1 * std::sqrt(e1) : std::pow(e1, ex)) / kg1, dbase = ex * base / e1;
                        double de1_g2 = l1p / kp - (vg1k / vg2k) * sig, de1_g1 = sig;
                        i[k] = base * at + g * vpk;
                        if (Jo) { Jo[k * nv + k] = base * dat + g; Jo[k * nv + k + 1] = dbase * de1_g2 * at; Jo[k * nv + k + 2] = dbase * de1_g1 * at; }
                    }
                }
                if (vg2k <= 0.0 || (vg2k / mu + vg1k) <= 1e-30) { i[k + 1] = g * vg2k; if (Jo) Jo[(k + 1) * nv + k + 1] = g; }
                else {
                    double u2 = vg2k / mu + vg1k, pu2 = (ex == 1.5 ? u2 * std::sqrt(u2) : std::pow(u2, ex)) / kg2, du2 = ex * pu2 / u2;
                    const double sg = vg2k < 0.5 ? fastTanh(vg2k * 100.0) : 1.0;
                    const double dsg = vg2k < 0.5 ? 100.0 * (1.0 - sg * sg) : 0.0;
                    i[k + 1] = pu2 * sg + g * vg2k;
                    if (Jo) { Jo[(k + 1) * nv + k + 1] = du2 * sg / mu + pu2 * dsg + g; Jo[(k + 1) * nv + k + 2] = du2 * sg; }
                }
                if (p[8] > 0.0) { double ig, dig; gridCurrent(vg1k, p[8], p[9], p[10], ig, dig); i[k + 2] = ig + g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = dig + g; }   // GG XI CG
                else if (isg > 0.0) { double vt = ng * VT, eg = expCutoff(vg1k / vt); i[k + 2] = isg * (eg - 1.0) + g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = isg * eg / vt + g; }
                else { i[k + 2] = g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = g; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 5)) != 0) if (d.kind == 5) {
                const double a0 = p[0], vsl = p[1];
                double th = fastTanh(std::max(-50.0, std::min(50.0, a0 * vv[k] / vsl)));
                i[k] = -vsl * th;
                if (Jo) Jo[k * nv + k] = -a0 * (1.0 - th * th);
                const double e = vv[k + 1] - p[2], lim = kAwSpan * p[3];     // anti-windup, same as dk_engine.py (AW_SPAN, AW_OVER 0.5)
                if (std::fabs(e) > lim) {
                    const double aw = vsl / (0.5 * p[3]);
                    i[k] += aw * (e - std::copysign(lim, e));
                    if (Jo) Jo[k * nv + k + 1] = aw;
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 10)) != 0) if (d.kind == 10) {
                const double vmid = p[0], vhalf = p[1];
                double th = fastTanh(std::max(-50.0, std::min(50.0, (vv[k] - vmid) / vhalf)));
                i[k] = -(vmid + vhalf * th);
                if (Jo) Jo[k * nv + k] = -(1.0 - th * th);
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 1)) != 0) if (d.kind == 1) {
                const double IS = p[0], ISE = p[9], ISC = p[11], NKF = p[13];
                const double* dc_ = d.c;
                double vbe = vv[k], vbc = vv[k + 1];
                double ef = expCutoff(vbe * dc_[0]), er = expCutoff(vbc * dc_[1]);
                double cbe = IS * (ef - 1) + g * vbe, gbe = IS * ef * dc_[0] + g;
                double cbc = IS * (er - 1) + g * vbc, gbc = IS * er * dc_[1] + g;
                double cben = 0, gben = 0, cbcn = 0, gbcn = 0;
                if (ISE != 0) { double en = expCutoff(vbe * dc_[2]); cben = ISE * (en - 1); gben = ISE * en * dc_[2]; }
                if (ISC != 0) { double en = expCutoff(vbc * dc_[3]); cbcn = ISC * (en - 1); gbcn = ISC * en * dc_[3]; }
                const double ova = dc_[6], ovb = dc_[7];
                double den = 1 - ova * vbc - ovb * vbe; if (std::fabs(den) < 1e-12) den = (den >= 0) ? 1e-12 : -1e-12;
                double iqb, dqbbe, dqbbc;
                if (dc_[8] == 0.0 && dc_[9] == 0.0) {
                    const double q1 = 1.0 / den;
                    iqb = den;
                    dqbbe = q1 * q1 * ovb;
                    dqbbc = q1 * q1 * ova;
                } else {
                    const double q1 = 1.0 / den, dq1be = q1 * q1 * ovb, dq1bc = q1 * q1 * ova;
                    const double q2 = dc_[8] * cbe + dc_[9] * cbc;
                    const double arg = std::max(1 + 4 * q2, 1e-30), sq = (NKF == 0.5) ? std::sqrt(arg) : std::pow(arg, NKF);
                    const double qb = q1 * (1 + sq) / 2;
                    const double dsq = (1 + 4 * q2 > 0) ? ((NKF == 0.5) ? 2.0 / sq : NKF * 4 * std::pow(arg, NKF - 1)) : 0.0;
                    iqb = 1.0 / qb;
                    dqbbe = dq1be * (1 + sq) / 2 + q1 * dsq * dc_[8] * gbe / 2;
                    dqbbc = dq1bc * (1 + sq) / 2 + q1 * dsq * dc_[9] * gbc / 2;
                }
                if (vbe < dc_[11]) { const double eb = p[19] * expCutoff(-(vbe + p[17]) * dc_[10]); cben -= eb; gben += eb * dc_[10]; }   // reverse breakdown, base current only
                double it = (cbe - cbc) * iqb;
                i[k] = it - cbc * dc_[5] - cbcn;
                i[k + 1] = cbe * dc_[4] + cben + cbc * dc_[5] + cbcn;
                if (Jo) {
                    Jo[k * nv + k] = gbe * iqb - it * iqb * dqbbe;
                    Jo[k * nv + k + 1] = -gbc * iqb - it * iqb * dqbbc - gbc * dc_[5] - gbcn;
                    Jo[(k + 1) * nv + k] = gbe * dc_[4] + gben;
                    Jo[(k + 1) * nv + k + 1] = gbc * dc_[5] + gbcn;
                }
            }
        }
    }

    bool limit(double* vnew, const double* vold) noexcept {
        bool hit = false;
        for (auto& d : dev) {
            const double* p = d.p; int k = d.k;
            if constexpr ((GMK_DEV_MASK & (1u << 2)) != 0) if (d.kind == 2) continue;
            if constexpr ((GMK_DEV_MASK & (1u << 12)) != 0) if (d.kind == 12) continue;
            if constexpr ((GMK_DEV_MASK & (1u << 0)) != 0) if (d.kind == 0) {
                double vt = p[1] * VT, a = vnew[k];
                double vn_ = pnjlim(a, vold[k], vt, vcrit[k]);
                if (p[3] > 0.0 && vn_ < -p[3]) {
                    double ibv = p[4] > 0.0 ? p[4] : 1e-3, vb = (p[5] > 0.0 ? p[5] : p[1]) * VT;
                    double vcr = vb * std::log(vb / (std::sqrt(2.0) * ibv));
                    vn_ = -p[3] - pnjlim(-(vn_ + p[3]), -(vold[k] + p[3]), vb, vcr);
                }
                vnew[k] = vn_; hit |= vn_ != a; continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 3)) != 0) if (d.kind == 3) {
                double vt = p[4] * VT, a = vnew[k], b = vnew[k + 1];
                vnew[k] = pnjlim(a, vold[k], vt, vcrit[k]); vnew[k + 1] = pnjlim(b, vold[k + 1], vt, vcrit[k + 1]);
                hit |= (vnew[k] != a) || (vnew[k + 1] != b); continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 11)) != 0) if (d.kind == 11) {
                if (p[3] > 0.0) {
                    const double n_bd = p[4] > 0.0 ? p[4] : 1.0, vt = n_bd * VT;
                    const double vbd_n = -vnew[k], vbd_o = -vold[k];
                    const double vbd_l = pnjlim(vbd_n, vbd_o, vt, vcrit[k]);
                    if (vbd_l != vbd_n) { vnew[k] = -vbd_l; hit = true; }
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 4)) != 0) if (d.kind == 4) {
                if (p[5] > 0.0 && !(p[7] > 0.0)) {
                    double vt = p[6] * VT, b = vnew[k + 1];
                    vnew[k + 1] = pnjlim(b, vold[k + 1], vt, vcrit[k + 1]);
                    hit |= vnew[k + 1] != b;
                } else if (p[7] > 0.0) hit |= gridStepLimit(vnew[k + 1], vold[k + 1]);
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 6)) != 0) if (d.kind == 6) { double vt = p[1] * VT, a = vnew[k]; vnew[k] = pnjlim(a, vold[k], vt, vcrit[k]); hit |= vnew[k] != a; continue; }
            if constexpr ((GMK_DEV_MASK & (1u << 7)) != 0) if (d.kind == 7) continue;
            if constexpr ((GMK_DEV_MASK & (1u << 8)) != 0) if (d.kind == 8) { double vt = p[2] * VT, b = vnew[k + 1]; vnew[k + 1] = pnjlim(b, vold[k + 1], vt, vcrit[k + 1]); hit |= vnew[k + 1] != b; continue; }
            if constexpr ((GMK_DEV_MASK & (1u << 9)) != 0) if (d.kind == 9) {
                if (vold[k] > 1e-9 && vnew[k] <= 0.0) { vnew[k] = 0.1 * vold[k]; hit = true; }
                if (vold[k + 1] > 1e-9 && vnew[k + 1] <= 0.0) { vnew[k + 1] = 0.1 * vold[k + 1]; hit = true; }
                if (p[8] > 0.0) hit |= gridStepLimit(vnew[k + 2], vold[k + 2]);
                else if (p[6] > 0.0) {
                    double vt = p[7] * VT, c_ = vnew[k + 2];
                    vnew[k + 2] = pnjlim(c_, vold[k + 2], vt, vcrit[k + 2]);
                    hit |= vnew[k + 2] != c_;
                }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 5)) != 0) if (d.kind == 5) {
                double vc = p[2] / p[0], vw = 2.0 * p[3] / p[0];
                if ((vold[k] - vc) * (vnew[k] - vc) < 0.0 && std::fabs(vnew[k] - vold[k]) > 5.0 * vw) { vnew[k] = vc; hit = true; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 10)) != 0) if (d.kind == 10) {       // G4: same step limit as dk_engine.py (OPAMP_O)
                const double a = vold[k] - p[0], b = vnew[k] - p[0], m_ = std::max(p[1], 2.0 * std::fabs(a));
                if (a * b < 0.0 && std::fabs(b - a) > p[1]) { vnew[k] = p[0]; hit = true; }
                else if (std::fabs(b) > m_) { vnew[k] = p[0] + std::copysign(m_, b); hit = true; }
                continue;
            }
            if constexpr ((GMK_DEV_MASK & (1u << 1)) != 0) if (d.kind == 1) {
                double a = vnew[k], b = vnew[k + 1];
                vnew[k] = pnjlim(a, vold[k], p[3] * VT, vcrit[k]); vnew[k + 1] = pnjlim(b, vold[k + 1], p[4] * VT, vcrit[k + 1]);
                if (p[17] > 0.0 && vnew[k] < -p[17]) vnew[k] = -p[17] - pnjlim(-(vnew[k] + p[17]), -(vold[k] + p[17]), p[18] * VT, d.c[12]);
                hit |= (vnew[k] != a) || (vnew[k + 1] != b);
            }
        }
        return hit;
    }

    static double coreI(double vv, double ls, double L, double l0, double& gk) noexcept {
        const double a = (vv + l0) / ls;
        if (l0 == 0.0 && std::fabs(a) < 1.0) { double shm, chm; sinhCoshM1(a, shm, chm); gk = chm / L; return ls / L * shm; }
        const double a0 = std::max(-50.0, std::min(50.0, l0 / ls)), c0 = (l0 == 0.0) ? 1.0 : std::cosh(a0), s0 = (l0 == 0.0) ? 0.0 : std::sinh(a0);
        const double ac = std::max(-50.0, std::min(50.0, a)); double ch, sh; if (std::fabs(ac) >= 1.0) { const double e_ = fastExp(ac), ei_ = 1.0 / e_; ch = 0.5 * (e_ + ei_); sh = 0.5 * (e_ - ei_) + (a - ac) * ch; } else { ch = std::cosh(ac); sh = std::sinh(ac) + (a - ac) * ch; }
        gk = (ch - c0) / L;
        return ls / L * (sh - s0) - c0 * vv / L;
    }

    // Core-exact solver with linear-core skip (|dv_core| < 1e-4 * cLs) + closed-form 1x1 / 2x2 solve.
    bool solveCores(double* x) noexcept {
        if (ncore == 0) return true;
        bool allLin = true;
        for (int ci = 0; ci < ncore; ++ci) {
            if (std::fabs(dvLin[corePort[ci]]) >= 1e-4 * cLs[ci] || std::fabs(xPrev[ci]) >= 1e-12) { allLin = false; break; }
        }
        if (allLin) {
            for (int ci = 0; ci < ncore; ++ci) x[ci] = 0.0;
            return true;
        }
        double vl[kMaxCore];
        for (int ci = 0; ci < ncore; ++ci) { vl[ci] = vdc[corePort[ci]] + dvLin[corePort[ci]]; x[ci] = xPrev[ci]; }
        for (int it = 0; it < 30; ++it) {
            double J[kMaxCore * kMaxCore], F[kMaxCore];
            for (int ci = 0; ci < ncore; ++ci) {
                double vc = vl[ci]; for (int b = 0; b < ncore; ++b) vc -= Mcc[ci * kMaxCore + b] * x[b];
                double g; const double ic = coreI(vc, cLs[ci], cL[ci], cL0[ci], g);
                F[ci] = x[ci] - (ic - i0c[ci] - g0c[ci] * (vc - vdc[corePort[ci]]));
                for (int b = 0; b < ncore; ++b) J[ci * kMaxCore + b] = (ci == b ? 1.0 : 0.0) + (g - g0c[ci]) * Mcc[ci * kMaxCore + b];
            }
            if (ncore == 1) {
                if (std::fabs(J[0]) < 1e-30) return false;
                F[0] /= J[0];
            } else if (ncore == 2) {
                const double det = J[0] * J[kMaxCore + 1] - J[1] * J[kMaxCore];
                if (std::fabs(det) < 1e-30) return false;
                const double inv = 1.0 / det;
                const double f0 = F[0], f1 = F[1];
                F[0] = (J[kMaxCore + 1] * f0 - J[1] * f1) * inv;
                F[1] = (-J[kMaxCore] * f0 + J[0] * f1) * inv;
            } else {
                for (int k = 0; k < ncore; ++k) {
                    int pv = k; for (int i = k + 1; i < ncore; ++i) if (std::fabs(J[i * kMaxCore + k]) > std::fabs(J[pv * kMaxCore + k])) pv = i;
                    if (pv != k) { for (int j = 0; j < ncore; ++j) std::swap(J[k * kMaxCore + j], J[pv * kMaxCore + j]); std::swap(F[k], F[pv]); }
                    const double d = J[k * kMaxCore + k]; if (d == 0.0) return false;
                    for (int i = k + 1; i < ncore; ++i) { const double f = J[i * kMaxCore + k] / d; for (int j = k; j < ncore; ++j) J[i * kMaxCore + j] -= f * J[k * kMaxCore + j]; F[i] -= f * F[k]; }
                }
                for (int i = ncore - 1; i >= 0; --i) { double a = F[i]; for (int j = i + 1; j < ncore; ++j) a -= J[i * kMaxCore + j] * F[j]; F[i] = a / J[i * kMaxCore + i]; }
            }
            double dvc = 0.0; bool fin = true;
            for (int ci = 0; ci < ncore; ++ci) { x[ci] -= F[ci]; fin &= std::isfinite(x[ci]); }
            if (!fin) return false;
            for (int ci = 0; ci < ncore; ++ci) { double d = 0; for (int b = 0; b < ncore; ++b) d += Mcc[ci * kMaxCore + b] * F[b]; dvc = std::max(dvc, std::fabs(d)); }
            if (dvc < 1e-12) return true;
        }
        return false;
    }

    // Active-Set Schur-Complement Newton: partitions active nonlinear ports (|dv| >= theta = GMK_DK_FAST_THETA (Vt) or active core)
    // from linear/inactive ports held at DC tangent, solving a small na x na reduced Newton system.
    bool solveActiveSet(double u, double& yOut) noexcept {
        bool act[kMaxActive]{};
        for (int q = 0; q < nv; ++q) {
            const double d = dvLin[q];
            const double sc = invScale[q];
            bool hot = false;
            if (sc > 0.0 && std::fabs(d) * sc >= kActiveTheta) hot = true;
            else if (coreIsLin[q]) {
                for (int ci = 0; ci < ncore; ++ci)
                    if (corePort[ci] == q && std::fabs(d) >= 1e-4 * cLs[ci]) hot = true;
            } else if (!coreIsLin[q] && vdc[q] + d > 0.3) hot = true;
            if (hot) {
                const int b0 = blk[q], b1 = b0 + bsz[q];
                for (int l = b0; l < b1; ++l) act[l] = true;
            }
        }
        int idx[kMaxActive]; int na = 0;
        for (int q = 0; q < nv; ++q) if (act[q]) idx[na++] = q;
        if (na == 0 || na >= nv) return false;

        double va[kMaxActive], dx[kMaxActive], F[kMaxActive];
        double J[kMaxActive * kMaxActive];
        for (int a = 0; a < na; ++a) {
            const int q = idx[a];
            va[a] = 2.0 * v[q] - vprev[q];
        }
        for (int q = 0; q < nv; ++q) { vn[q] = vdc[q] + dvLin[q]; rfp[q] = vn[q]; }
        for (int a = 0; a < na; ++a) { vn[idx[a]] = va[a]; rfp[idx[a]] = v[idx[a]]; }
        limit(vn.data(), rfp.data());
        for (int a = 0; a < na; ++a) va[a] = vn[idx[a]];

        bool converged = false;
        for (int it = 1; it <= 24; ++it) {
            for (int a = 0; a < na; ++a) vn[idx[a]] = va[a];
            eval(vn.data(), cur.data(), Ji.data());
            for (int a = 0; a < na; ++a) {
                const int q = idx[a];
                double lin_i = curDc[q];
                for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) lin_i += JiDc[q * nv + l] * (vn[l] - vdc[l]);
                dx[a] = cur[q] - lin_i;
            }
            double rmax = 0.0;
            for (int a = 0; a < na; ++a) {
                const int qa = idx[a];
                double acc = (vdc[qa] + dvLin[qa]) - va[a];
                for (int b = 0; b < na; ++b) acc -= Mschur[qa * nv + idx[b]] * dx[b];
                F[a] = -acc;
                if (!std::isfinite(acc)) return false;
                rmax = std::max(rmax, std::fabs(acc));
            }
            // Jacobian of F_a = va_a + sum_b M_{a,b} dx_b(va) - vLin_a:
            // dF_a / dva_c = delta_{ac} + sum_b M_{a,b} * (Ji_{b,c} - JiDc_{b,c})
            for (int a = 0; a < na; ++a) {
                const int qa = idx[a];
                for (int c_ = 0; c_ < na; ++c_) {
                    const int qc = idx[c_];
                    double acc = (a == c_) ? 1.0 : 0.0;
                    for (int b = 0; b < na; ++b) {
                        const int qb = idx[b];
                        if (blk[qb] == blk[qc])
                            acc += Mschur[qa * nv + qb] * (Ji[qb * nv + qc] - JiDc[qb * nv + qc]);
                    }
                    J[a * na + c_] = acc;
                }
            }
            // Solve J * step = F (Gaussian elimination with partial pivoting)
            for (int k = 0; k < na; ++k) {
                int pv = k; double best = std::fabs(J[k * na + k]);
                for (int i = k + 1; i < na; ++i) if (std::fabs(J[i * na + k]) > best) { best = std::fabs(J[i * na + k]); pv = i; }
                if (pv != k) { for (int j = 0; j < na; ++j) std::swap(J[k * na + j], J[pv * na + j]); std::swap(F[k], F[pv]); }
                const double d = J[k * na + k]; if (std::fabs(d) < 1e-30) return false;
                const double inv = 1.0 / d;
                for (int i = k + 1; i < na; ++i) {
                    const double f = J[i * na + k] * inv;
                    for (int j = k + 1; j < na; ++j) J[i * na + j] -= f * J[k * na + j];
                    F[i] -= f * F[k];
                }
            }
            for (int i = na - 1; i >= 0; --i) {
                double acc = F[i]; for (int j = i + 1; j < na; ++j) acc -= J[i * na + j] * F[j];
                F[i] = acc / J[i * na + i];
            }
            double stepMax = 0.0;
            for (int a = 0; a < na; ++a) stepMax = std::max(stepMax, std::fabs(F[a]));
            double alpha = 1.0;
            for (int ls = 0; ls < 4; ++ls) {
                for (int a = 0; a < na; ++a) { vn[idx[a]] = va[a] - alpha * F[a]; rfp[idx[a]] = va[a]; }
                limit(vn.data(), rfp.data());
                if (stepMax <= 0.05 || ls == 3) break;
                eval(vn.data(), cur.data(), nullptr);
                double rtry = 0.0;
                bool okTry = true;
                for (int a = 0; a < na; ++a) {
                    const int q = idx[a];
                    double lin_i = curDc[q];
                    for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) lin_i += JiDc[q * nv + l] * (vn[l] - vdc[l]);
                    dx[a] = cur[q] - lin_i;
                }
                for (int a = 0; a < na; ++a) {
                    const int qa = idx[a];
                    double acc = (vdc[qa] + dvLin[qa]) - vn[qa];
                    for (int b = 0; b < na; ++b) acc -= Mschur[qa * nv + idx[b]] * dx[b];
                    if (!std::isfinite(acc)) { okTry = false; break; }
                    rtry = std::max(rtry, std::fabs(acc));
                }
                if (okTry && (rtry < rmax || rtry < 1e-8)) break;
                alpha *= 0.5;
            }
            double dmax = 0.0;
            for (int a = 0; a < na; ++a) {
                const double nv_a = vn[idx[a]];
                if (!std::isfinite(nv_a)) return false;
                dmax = std::max(dmax, std::fabs(nv_a - va[a]));
                va[a] = nv_a;
            }
            if (dmax < GMK_DK_NEWTON_TOL && rmax < 1e-8) { converged = true; break; }
        }
        if (!converged) return false;

        // Reconstruct all ports and verify inactive ports stayed below theta
        for (int a = 0; a < na; ++a) vn[idx[a]] = va[a];
        eval(vn.data(), cur.data(), nullptr);
        for (int a = 0; a < na; ++a) {
            const int q = idx[a];
            double lin_i = curDc[q];
            for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) lin_i += JiDc[q * nv + l] * (vn[l] - vdc[l]);
            dx[a] = cur[q] - lin_i;
        }
        for (int q = 0; q < nv; ++q) {
            if (act[q]) continue;
            double d = dvLin[q];
            for (int b = 0; b < na; ++b) d -= Mschur[q * nv + idx[b]] * dx[b];
            const double sc = invScale[q];
            if ((sc > 0.0 && std::fabs(d) * sc >= kActiveTheta) || (!coreIsLin[q] && vdc[q] + d > 0.3))
                return false;
            vn[q] = vdc[q] + d;
        }
        double y = ydc + Dlin * u + dot(Clin.data(), ds.data(), ns);
        for (int b = 0; b < na; ++b) y += Yschur[idx[b]] * dx[b];
        gemv(Alin.data(), ns, ns, ds.data(), gtmp.data(), hasAvx2);
        for (int i = 0; i < ns; ++i) {
            double acc = sdc[i] + Blin[i] * u + gtmp[i];
            for (int b = 0; b < na; ++b) acc += Sschur[i * nv + idx[b]] * dx[b];
            s2[i] = acc;
        }
        bool ok = std::isfinite(y);
        for (int i = 0; i < ns; ++i) ok &= std::isfinite(s2[i]);
        if (!ok) return false;                                                 // full Newton decides and counts it
        ++samples;
        std::swap(s, s2);
        for (int q = 0; q < nv; ++q) { vpp[q] = vprev[q]; vprev[q] = v[q]; v[q] = vn[q]; }
        yOut = y;
        return true;
    }

    // 0.16.24: J = -(Km Ji) - I and its LU for a size known to the compiler: same operations in the same order as the loops below, written out
    // (fold expressions unroll on every compiler at -O2; the loops were a quarter of the CPU of a 2-transistor circuit on a 15 kHz signal).
    template <int N, int K, int I, int... J> static inline void elimRow(double* __restrict m, double inv, std::integer_sequence<int, J...>) noexcept {
        if constexpr (I > K) {
            const double f = (m[I * N + K] *= inv);
            if (f != 0) ((J > K ? void(m[I * N + J] -= f * m[K * N + J]) : void()), ...);
        }
    }
    template <int N, int K, int... I> inline void elimCol(double* __restrict m, std::integer_sequence<int, I...> seq) noexcept {
        int pv = K; double best = std::fabs(m[K * N + K]);
        ((I > K && std::fabs(m[I * N + K]) > best ? void((best = std::fabs(m[I * N + K]), pv = I)) : void()), ...);
        jpiv[K] = pv;
        if (pv != K) (std::swap(m[K * N + I], m[pv * N + I]), ...);
        if (m[K * N + K] == 0.0) m[K * N + K] = 1e-30;
        const double inv = 1.0 / m[K * N + K];
        invd[K] = inv;
        (elimRow<N, K, I>(m, inv, seq), ...);
    }
    template <int N, int... K, int... E> inline void refreshSmall(const double* __restrict Kp, const double* __restrict Jp, double* __restrict Jm, std::integer_sequence<int, K...> seq, std::integer_sequence<int, E...>) noexcept {
        double m[N * N];
        const int* __restrict bk = blk.data(); const int* __restrict bz = bsz.data();
#if defined(GMK_KMT_AVX2)
        if constexpr (N >= 5 && N <= 8) {
            if (hasAvx2) {
                const double* __restrict KT = KmT;
                for (int j = 0; j < N; ++j) {
                    alignas(32) double col[8];
                    kmJiCol_5to8_avx2(KT, Jp, N, bk[j], bz[j], j, col);
                    ((m[K * N + j] = col[K]), ...);
                }
            } else {
                for (int j = 0; j < N; ++j) {
                    const int l0 = bk[j], nb = bz[j];
                    const double a0 = Jp[l0 * N + j];
                    if (nb == 1) ((m[K * N + j] = Kp[K * N + l0] * a0), ...);
                    else {
                        const double a1 = Jp[(l0 + 1) * N + j];
                        ((m[K * N + j] = Kp[K * N + l0] * a0 + Kp[K * N + l0 + 1] * a1), ...);
                        for (int l = 2; l < nb; ++l) { const double al = Jp[(l0 + l) * N + j]; ((m[K * N + j] += Kp[K * N + l0 + l] * al), ...); }
                    }
                }
            }
        } else {
#endif
        for (int j = 0; j < N; ++j) {                                          // one column at a time: its block of Ji is 1 (tube plate, diode), 2 or 3 rows
            const int l0 = bk[j], nb = bz[j];
            const double a0 = Jp[l0 * N + j];
            if (nb == 1) ((m[K * N + j] = Kp[K * N + l0] * a0), ...);
            else {
                const double a1 = Jp[(l0 + 1) * N + j];
                ((m[K * N + j] = Kp[K * N + l0] * a0 + Kp[K * N + l0 + 1] * a1), ...);
                for (int l = 2; l < nb; ++l) { const double al = Jp[(l0 + l) * N + j]; ((m[K * N + j] += Kp[K * N + l0 + l] * al), ...); }
            }
        }
#if defined(GMK_KMT_AVX2)
        }
#endif
        ((m[E] = -m[E] - (E / N == E % N ? 1.0 : 0.0)), ...);
        (elimCol<N, K>(m, seq), ...);
        ((Jm[E] = m[E]), ...);
    }

    template <int N> void refreshJN() noexcept {
        const double* __restrict Kp = Km.data(); const double* __restrict Jp = Ji.data(); double* __restrict Jm = Jlu.data(); const int n = N ? N : nv;
        if constexpr (N == 1) {
            double j00 = -Kp[0] * Jp[0] - 1.0;
            if (j00 == 0.0) j00 = 1e-30;
            Jm[0] = j00; jpiv[0] = 0; invd[0] = 1.0 / j00; luValid = true; return;
        }
        if constexpr (N == 2) {
            double j00 = -(Kp[0] * Jp[0] + Kp[1] * Jp[2]) - 1.0;
            double j01 = -(Kp[0] * Jp[1] + Kp[1] * Jp[3]);
            double j10 = -(Kp[2] * Jp[0] + Kp[3] * Jp[2]);
            double j11 = -(Kp[2] * Jp[1] + Kp[3] * Jp[3]) - 1.0;
            if (std::fabs(j10) > std::fabs(j00)) { jpiv[0] = 1; std::swap(j00, j10); std::swap(j01, j11); }
            else jpiv[0] = 0;
            jpiv[1] = 1;
            if (j00 == 0.0) j00 = 1e-30;
            const double f = j10 / j00;
            j11 -= f * j01;
            if (j11 == 0.0) j11 = 1e-30;
            Jm[0] = j00; Jm[1] = j01; Jm[2] = f; Jm[3] = j11;
            invd[0] = 1.0 / j00; invd[1] = 1.0 / j11; luValid = true; return;
        }
#if defined(GMK_KMT_AVX2)
        if constexpr (N == 0) {
            if (hasKmT20) {
                luFactor_col20_avx2<20>(KmT20, Ji.data(), blk.data(), bsz.data(), nv, JluCol20, jpiv.data(), invd.data());
                luValid = true;
                return;
            }
        }
        if constexpr (N >= 9 && N <= 16) {
            if (hasAvx2) {
                if (!ordOk || !refreshOrdered_avx2<N>(KmP, Jp, blk.data(), bsz.data(), ordPos, JluCol, invd.data())) {
                    refreshKmJiColAvx2<N>(KmT, Jp, blk.data(), bsz.data(), JluCol, jpiv.data(), invd.data()); setOrder();
                }
                luValid = true; return;
            }
        }
#endif
        if constexpr (N >= 3 && N <= 12) { refreshSmall<N>(Kp, Jp, Jm, std::make_integer_sequence<int, N>{}, std::make_integer_sequence<int, N * N>{}); luValid = true; return; }
        const int* __restrict bz = bsz.data();
        for (int q = 0; q < n; ++q) {
            const double* __restrict kq = Kp + q * n; double* __restrict jq = Jm + q * n;
            for (int l0 = 0; l0 < n; ) {                                       // one device block at a time (1-3 ports)
                const int nb = bz[l0]; const double* __restrict j0 = Jp + l0 * n + l0;
                if (nb == 1) jq[l0] = -(kq[l0] * j0[0]);
                else if (nb == 2) {
                    const double* __restrict j1 = j0 + n; const double k0 = kq[l0], k1 = kq[l0 + 1];
                    jq[l0] = -(k0 * j0[0] + k1 * j1[0]); jq[l0 + 1] = -(k0 * j0[1] + k1 * j1[1]);
                } else for (int j = l0; j < l0 + nb; ++j) {
                    double a2 = kq[l0] * Jp[l0 * n + j];
                    for (int l = l0 + 1; l < l0 + nb; ++l) a2 += kq[l] * Jp[l * n + j];
                    jq[j] = -a2;
                }
                l0 += nb;
            }
            jq[q] -= 1.0;
        }
#ifdef GMK_X64_AVX2
        if (hasAvx2) luElimAvx2(Jm, n, jpiv.data());
        else
#endif
        for (int k = 0; k < n; ++k) {
            double* rk = Jm + k * n;
            int pv = k; double best = std::fabs(rk[k]);
            for (int i = k + 1; i < n; ++i) { const double a = std::fabs(Jm[i * n + k]); if (a > best) { best = a; pv = i; } }
            jpiv[k] = pv;
            if (pv != k) { double* rp = Jm + pv * n; for (int j = 0; j < n; ++j) std::swap(rk[j], rp[j]); }
            double pivv = rk[k]; if (pivv == 0.0) rk[k] = pivv = 1e-30;
            const double inv = 1.0 / pivv;
            for (int i = k + 1; i < n; ++i) {
                double* __restrict ri = Jm + i * n; const double* __restrict rkk = rk; const double f = (ri[k] *= inv);
                if (f != 0) for (int j = k + 1; j < n; ++j) ri[j] -= f * rkk[j];
            }
        }
        for (int k = 0; k < n; ++k) invd[k] = 1.0 / Jm[k * n + k];
        luValid = true;
    }

    void swapDynWithDc() noexcept {
        if constexpr ((GMK_DEV_MASK & ((1u << 2) | (1u << 6) | (1u << 12))) != 0) {
            if (devdc.size() != dev.size()) return;
            for (size_t i = 0; i < dev.size(); ++i) {
                if constexpr ((GMK_DEV_MASK & (1u << 2)) != 0) if (dev[i].kind == 2) std::swap(dev[i].p[4], devdc[i].p[4]);
                if constexpr ((GMK_DEV_MASK & (1u << 12)) != 0) if (dev[i].kind == 12) std::swap_ranges(dev[i].p + kChanMem, dev[i].p + kChanMem + kChanMemN, devdc[i].p + kChanMem);
                if constexpr ((GMK_DEV_MASK & (1u << 6)) != 0) if (dev[i].kind == 6) { std::swap(dev[i].p[10], devdc[i].p[10]); std::swap(dev[i].p[14], devdc[i].p[14]); }
            }
        }
    }

    void evalDc(const double* vv, double* i, double* Jo) noexcept {
        swapDynWithDc();
        eval(vv, i, Jo);
        swapDynWithDc();
    }

    void buildLinear() noexcept {
        linReady = false;
        // 0.16.32 V3: ydc (operating-point output) for EVERY stage. It was only set on the BJT fast path, so a --table stage of a tube/diode circuit
        // pinned its quiescent output to 0 V (table absorption in tblRebindPot) while dcOutOffset() is the real DC: rude_tube cut at the EF86 anode
        // put a -72 V step into the next stage (null +5 dB with the table on, -86 dB off).
        if (nv > 0) { evalDc(vdc.data(), curDc.data(), nullptr); ydc = Ddc + dot(DU.data(), sdc.data(), ns) - dot(DN.data(), curDc.data(), nv); }
        else ydc = Ddc + dot(DU.data(), sdc.data(), ns);
        if (!linAllowed || nv == 0 || ns == 0) return;
        evalDc(vdc.data(), curDc.data(), Ji.data());
        JiDc = Ji;
        refreshJN<0>();
        for (int q = 0; q < nv; ++q) Bv[q] = -Pu[q];
        luSolveN<0>(Bv.data());
        for (int j = 0; j < ns; ++j) {
            for (int q = 0; q < nv; ++q) rfp[q] = -PU[q * ns + j];
            luSolveN<0>(rfp.data());
            for (int q = 0; q < nv; ++q) Av[q * ns + j] = rfp[q];
        }
        for (int q = 0; q < nv; ++q) dv[q] = dot(&Ji[q * nv], Bv.data(), nv);
        ydc = Ddc + dot(DU.data(), sdc.data(), ns) - dot(DN.data(), curDc.data(), nv);
        Dlin = Du - dot(DN.data(), dv.data(), nv);
        for (int i = 0; i < ns; ++i) Blin[i] = Su[i] - dot(&SN[i * nv], dv.data(), nv);
        for (int j = 0; j < ns; ++j) {
            for (int q = 0; q < nv; ++q) {
                double acc = 0;
                for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) acc += Ji[q * nv + l] * Av[l * ns + j];
                rfp[q] = acc;
            }
            Clin[j] = DU[j] - dot(DN.data(), rfp.data(), nv);
            for (int i = 0; i < ns; ++i) Alin[i * ns + j] = SU[i * ns + j] - dot(&SN[i * nv], rfp.data(), nv);
        }
        // Full Schur complement Mschur = (I + Km Ji0)^-1 Km, Yschur, Sschur (used by active-set Newton & exact cores)
        for (int col = 0; col < nv; ++col) {
            for (int q = 0; q < nv; ++q) rfp[q] = -Km[q * nv + col];
            luSolveN<0>(rfp.data());
            for (int q = 0; q < nv; ++q) Mschur[q * nv + col] = rfp[q];
            for (int q = 0; q < nv; ++q) {
                double acc = (q == col) ? 1.0 : 0.0;
                for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) acc -= Ji[q * nv + l] * rfp[l];
                dv[q] = acc;
            }
            Yschur[col] = -dot(DN.data(), dv.data(), nv);
            for (int i = 0; i < ns; ++i) Sschur[i * nv + col] = -dot(&SN[i * nv], dv.data(), nv);
        }
        ncore = 0;
        for (auto& d : dev) if (d.kind == 2) {
            if (ncore == kMaxCore) { luValid = false; return; }
            corePort[ncore] = d.k; cLs[ncore] = d.p[0]; cL[ncore] = d.p[1]; cL0[ncore] = d.p[2]; ++ncore;
        }
        for (int ci = 0; ci < ncore; ++ci) {
            const int k = corePort[ci];
            for (int q = 0; q < nv; ++q) McV[q * kMaxCore + ci] = Mschur[q * nv + k];
            g0c[ci] = Ji[k * nv + k]; i0c[ci] = curDc[k];
            Yc[ci] = Yschur[k];
            for (int i = 0; i < ns; ++i) ScV[i * kMaxCore + ci] = Sschur[i * nv + k];
        }
        for (int a = 0; a < ncore; ++a) for (int ci = 0; ci < ncore; ++ci) Mcc[a * kMaxCore + ci] = McV[corePort[a] * kMaxCore + ci];
        for (int ci = 0; ci < kMaxCore; ++ci) xPrev[ci] = 0.0;
        luValid = false;
        linReady = true;
    }

    template <int N, int I, int... J> static inline void fwdRow(const double* __restrict m, double* __restrict b, std::integer_sequence<int, J...>) noexcept {
        double acc = b[I]; ((J < I ? void(acc -= m[I * N + J] * b[J]) : void()), ...); b[I] = acc;
    }
    template <int N, int I, int... J> inline void bwdRow(const double* __restrict m, double* __restrict b, std::integer_sequence<int, J...>) const noexcept {
        double acc = b[I]; ((J > I ? void(acc -= m[I * N + J] * b[J]) : void()), ...); b[I] = acc * invd[I];
    }
    template <int N, int... I> inline void luSolveSmall(const double* __restrict m, double* __restrict b, std::integer_sequence<int, I...> seq) const noexcept {
        double t[N];
        ((t[I] = b[I]), ...);
        ((jpiv[I] != I ? std::swap(t[I], t[jpiv[I]]) : void()), ...);
        (fwdRow<N, I>(m, t, seq), ...);
        (bwdRow<N, N - 1 - I>(m, t, seq), ...);
        ((b[I] = t[I]), ...);
    }

    template <int N> void luSolveN(double* b) const noexcept {
        const int n = N ? N : nv; const double* __restrict Jm = Jlu.data();
        if constexpr (N == 1) { b[0] *= invd[0]; return; }
        if constexpr (N == 2) {
            if (jpiv[0] != 0) std::swap(b[0], b[1]);
            b[1] -= Jm[2] * b[0];
            b[1] *= invd[1];
            b[0] = (b[0] - Jm[1] * b[1]) * invd[0];
            return;
        }
#if defined(GMK_KMT_AVX2)
        if constexpr (N == 0) {
            if (hasKmT20) {
                switch (nv) {
                    case 17: luSolveCol20_N_avx2<17>(JluCol20, jpiv.data(), invd.data(), b); return;
                    case 18: luSolveCol20_N_avx2<18>(JluCol20, jpiv.data(), invd.data(), b); return;
                    case 19: luSolveCol20_N_avx2<19>(JluCol20, jpiv.data(), invd.data(), b); return;
                    case 20: luSolveCol20_N_avx2<20>(JluCol20, jpiv.data(), invd.data(), b); return;
                    default: break;
                }
            }
        }
        if constexpr (N >= 9 && N <= 16) {
            if (hasAvx2) { luSolve1Col_avx2<N>(JluCol, jpiv.data(), invd.data(), b); return; }
        }
#endif
        if constexpr (N >= 3 && N <= 12) { luSolveSmall<N>(Jm, b, std::make_integer_sequence<int, N>{}); return; }
        for (int k = 0; k < n; ++k) if (jpiv[k] != k) std::swap(b[k], b[jpiv[k]]);
        for (int i = 0; i < n; ++i) { double acc = b[i]; for (int j = 0; j < i; ++j) acc -= Jm[i * n + j] * b[j]; b[i] = acc; }
        for (int i = n - 1; i >= 0; --i) { double acc = b[i]; for (int j = i + 1; j < n; ++j) acc -= Jm[i * n + j] * b[j]; b[i] = acc * invd[i]; }
    }

    double resid(const double* p, const double* vv) noexcept {
        eval(vv, cur.data(), nullptr); double m = 0;
        for (int q = 0; q < nv; ++q) { const double a = p[q] - vv[q] - dot(&Km[q * nv], cur.data(), nv); if (!std::isfinite(a)) return INFINITY; m = std::max(m, std::fabs(a)); }
        return m;
    }

    // 0.16.17 last rescue (plain and damped Newton both failed): walk the port sources from the previous sample, whose solution vprev is
    // exact, to this one in 4, then 32 steps. Runs only on such a sample (TS500: a full-level 15 kHz sine switched on from silence).
    bool sourceStep() noexcept {
        for (int n : {4}) {
            v = vprev; luValid = false;
            eval(v.data(), cur.data(), nullptr);
            for (int q = 0; q < nv; ++q) vsave[q] = v[q] + dot(&Km[q * nv], cur.data(), nv);
            bool ok = true;
            for (int k = 1; k <= n && ok; ++k) {
                const double a = double(k) / n;
                for (int q = 0; q < nv; ++q) vpp[q] = vsave[q] + a * (pin[q] - vsave[q]);
                const long f0 = fails, s0 = samples;
                ok = newton(vpp.data(), 16, GMK_DK_NEWTON_TOL);
                if (!ok) { fails = f0; samples = s0; v = vprev; luValid = false; ok = false; }
                else samples = s0;
            }
            vpp = vprev;                                                       // predictor history restarts after a rescue
            if (ok) { --fails; curOk = false; return true; }
        }
        return false;
    }

    // Same solver with the matrix size known to the compiler for the usual small circuits (1-4 tubes/transistors).
    bool newton(const double* p, int maxiter, double tol, bool damped = false, double stepTol = 0.0) noexcept {
#ifdef GMK_DK_NV_ONLY
        return newtonN<GMK_DK_NV_ONLY>(p, maxiter, tol, damped, stepTol);
#else
        switch (nv) {
            case 1: return newtonN<1>(p, maxiter, tol, damped, stepTol); case 2: return newtonN<2>(p, maxiter, tol, damped, stepTol);
            case 3: return newtonN<3>(p, maxiter, tol, damped, stepTol); case 4: return newtonN<4>(p, maxiter, tol, damped, stepTol);
            case 5: return newtonN<5>(p, maxiter, tol, damped, stepTol); case 6: return newtonN<6>(p, maxiter, tol, damped, stepTol);
            case 7: return newtonN<7>(p, maxiter, tol, damped, stepTol); case 8: return newtonN<8>(p, maxiter, tol, damped, stepTol);
            case 9: return newtonN<9>(p, maxiter, tol, damped, stepTol); case 10: return newtonN<10>(p, maxiter, tol, damped, stepTol);
            case 11: return newtonN<11>(p, maxiter, tol, damped, stepTol); case 12: return newtonN<12>(p, maxiter, tol, damped, stepTol);
            case 13: return newtonN<13>(p, maxiter, tol, damped, stepTol); case 14: return newtonN<14>(p, maxiter, tol, damped, stepTol);
            case 15: return newtonN<15>(p, maxiter, tol, damped, stepTol); case 16: return newtonN<16>(p, maxiter, tol, damped, stepTol);
            default: return newtonN<0>(p, maxiter, tol, damped, stepTol);
        }
#endif
    }

    // 0.16.21: solve with the LU of an earlier sample plus one step of iterative refinement against the slopes of this sample (Ji).
    // x1 = LU\r, x2 = LU\(Km (Ji - Jf) x1). The error left is about |x2|^2 / |x1| (geometric series), measured, not assumed. False: refactor (dv untouched).
    template <int N> bool solveKeptN(double stepTol) noexcept {
        const int n = N ? N : nv;
        if (wiOk) {
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 1 && N <= 16) {
                if (hasAvx2) gemvT_N_avx2<N>(WiT, dv.data(), dRef.data());
                else {
                    const double* __restrict W = Wi.data(); const double* __restrict x = dv.data(); double* __restrict y = dRef.data();
                    for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
                }
            } else {
#endif
            if constexpr (N > 0) {
                const double* __restrict W = Wi.data(); const double* __restrict x = dv.data(); double* __restrict y = dRef.data();
                for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
            } else gemv(Wi.data(), n, n, dv.data(), dRef.data(), hasAvx2);
#if defined(GMK_KMT_AVX2)
            }
#endif
        }
        else { for (int q = 0; q < n; ++q) dRef[q] = dv[q]; luSolveN<N>(dRef.data()); }
        double m1 = 0.0, m2 = 0.0;
        for (int q = 0; q < n; ++q) {
            double a = 0.0; for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) a += (Ji[q * n + l] - Jf[q * n + l]) * dRef[l];
            gtmp[q] = a; m1 = std::max(m1, std::fabs(dRef[q]));
        }
        if (wiOk) {
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 1 && N <= 16) {
                if (hasAvx2) gemvT_N_avx2<N>(WiKT, gtmp.data(), rRef.data());
                else {
                    const double* __restrict W = WiK.data(); const double* __restrict x = gtmp.data(); double* __restrict y = rRef.data();
                    for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
                }
            } else {
#endif
            if constexpr (N > 0) {
                const double* __restrict W = WiK.data(); const double* __restrict x = gtmp.data(); double* __restrict y = rRef.data();
                for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
            } else gemv(WiK.data(), n, n, gtmp.data(), rRef.data(), hasAvx2);
#if defined(GMK_KMT_AVX2)
            }
#endif
        }
        else {
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 1 && N <= 16) {
                if (hasAvx2) gemvT_N_avx2<N>(KmT, gtmp.data(), rRef.data());
                else for (int i = 0; i < N; ++i) { double a = 0.0; const double* k = &Km[i * N]; for (int j = 0; j < N; ++j) a += k[j] * gtmp[j]; rRef[i] = a; }
            } else {
#endif
            for (int i = 0; i < n; ++i) { double a = 0.0; const double* k = &Km[i * n]; for (int j = 0; j < n; ++j) a += k[j] * gtmp[j]; rRef[i] = a; }
#if defined(GMK_KMT_AVX2)
            }
#endif
            luSolveN<N>(rRef.data());
        }
        for (int q = 0; q < n; ++q) m2 = std::max(m2, std::fabs(rRef[q]));
        if (!(m2 <= 0.25 * m1)) return false;
        double mp = m1, mc = m2;
        if (!(mc * mc <= 1e-3 * stepTol * mp)) {
            if constexpr (N >= 9 && N <= 16) {
                const int maxExtra = wiOk ? 4 : (keepBack <= 1 ? 2 : 0);
                if (maxExtra == 0) return false;
                const double kTol = 1e-4 * stepTol;
                for (int ex = 0; ex < maxExtra && !(mc * mc <= kTol * mp); ++ex) {
                    for (int q = 0; q < n; ++q) dRef[q] += rRef[q];
                    for (int q = 0; q < n; ++q) {
                        double a = 0.0; for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) a += (Ji[q * n + l] - Jf[q * n + l]) * rRef[l];
                        gtmp[q] = a;
                    }
                    if (wiOk) {
#if defined(GMK_KMT_AVX2)
                        if (hasAvx2) gemvT_N_avx2<N>(WiKT, gtmp.data(), rRef.data());
                        else {
                            const double* __restrict W = WiK.data(); const double* __restrict x = gtmp.data(); double* __restrict y = rRef.data();
                            for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
                        }
#else
                        const double* __restrict W = WiK.data(); const double* __restrict x = gtmp.data(); double* __restrict y = rRef.data();
                        for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += W[i * N + j] * x[j]; y[i] = a; }
#endif
                    } else {
#if defined(GMK_KMT_AVX2)
                        if (hasAvx2) gemvT_N_avx2<N>(KmT, gtmp.data(), rRef.data());
                        else for (int i = 0; i < N; ++i) { double a = 0.0; const double* k = &Km[i * N]; for (int j = 0; j < N; ++j) a += k[j] * gtmp[j]; rRef[i] = a; }
#else
                        for (int i = 0; i < N; ++i) { double a = 0.0; const double* k = &Km[i * N]; for (int j = 0; j < N; ++j) a += k[j] * gtmp[j]; rRef[i] = a; }
#endif
                        luSolveN<N>(rRef.data());
                    }
                    double mn = 0.0;
                    for (int q = 0; q < n; ++q) mn = std::max(mn, std::fabs(rRef[q]));
                    if (!(mn <= 0.25 * mc)) return false;
                    mp = mc; mc = mn;
                }
                if (!(mc * mc <= kTol * mp)) return false;
            } else {
                return false;
            }
        }
        for (int q = 0; q < n; ++q) dv[q] = dRef[q] + rRef[q];
        if (!wiOk && ++keepHits >= 2) {                                        // reused twice in a row: build Wi / WiK (next samples multiply instead of substituting)
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 9 && N <= 16) {
                if (hasAvx2) {
                    alignas(32) double B4[N * 4];
                    for (int j0 = 0; j0 < N; j0 += 4) {
                        const int nb = (j0 + 4 <= N) ? 4 : (N - j0);
                        std::memset(B4, 0, sizeof(B4));
                        for (int c = 0; c < nb; ++c) B4[(j0 + c) * 4 + c] = 1.0;
                        luSolve4Col_avx2<N>(JluCol, jpiv.data(), invd.data(), B4);
                        for (int q = 0; q < N; ++q)
                            for (int c = 0; c < nb; ++c) Wi[q * N + j0 + c] = B4[q * 4 + c];
                        for (int q = 0; q < N; ++q)
                            for (int c = 0; c < nb; ++c) B4[q * 4 + c] = Km[q * N + j0 + c];
                        luSolve4Col_avx2<N>(JluCol, jpiv.data(), invd.data(), B4);
                        for (int q = 0; q < N; ++q)
                            for (int c = 0; c < nb; ++c) WiK[q * N + j0 + c] = B4[q * 4 + c];
                    }
                    wiOk = true;
                    syncWiT();
                    return true;
                }
            }
#endif
            for (int j = 0; j < n; ++j) {
                for (int q = 0; q < n; ++q) dRef[q] = q == j ? 1.0 : 0.0;
                luSolveN<N>(dRef.data()); for (int q = 0; q < n; ++q) Wi[q * n + j] = dRef[q];
                for (int q = 0; q < n; ++q) dRef[q] = Km[q * n + j];
                luSolveN<N>(dRef.data()); for (int q = 0; q < n; ++q) WiK[q * n + j] = dRef[q];
            }
            wiOk = true;
            syncWiT();
        }
        return true;
    }

    template <int N> bool tryKeptN(double stepTol) noexcept {
        if (keepWait > 0) { --keepWait; return false; }
        if (solveKeptN<N>(stepTol)) { keepBack = 1; return true; }
        keepHits = 0; keepWait = keepBack; keepBack = std::min(2 * keepBack, 16);
        return false;
    }

    // An op-amp's anti-windup starts or ends between vJ (where the kept slopes were taken) and v: the slope jumps there, and slopes from the other side throw the point back, 4 iterations each
    // time round, for ever (MP566 pink noise +5.23 dBu, 1 sample). dk_engine.py takes new slopes at every point. Below kAwSpan VHALF this is false, up to iteration 11.
    // From iteration 12 on an op-amp circuit takes new slopes too: two NE5534 stages ran 100 iterations on the kept ones, now 20. No other circuit changes.
    bool windupChanged(int it) const noexcept {
        if constexpr ((GMK_DEV_MASK & (1u << 5)) != 0)
            for (auto& d : dev) if (d.kind == 5) {
                const double lim = kAwSpan * d.p[3];
                if (it >= 12 || (std::fabs(vJ[d.k + 1] - d.p[2]) > lim) != (std::fabs(v[d.k + 1] - d.p[2]) > lim)) return true;
            }
        return false;
    }

    // newtonN damps from iteration 12 on only in tube-only circuits. With any other device in the Model (or port block) the line search costs far more
    // iterations than it saves and can fail: discrete_preamp at 48 kHz, 15 kHz 2.0 went from 0 to 1451 failed solves in 48000 samples.
    bool tubesOnly() const noexcept { for (const auto& d : dev) if (d.kind != 4 && d.kind != 9) return false; return true; }
    template <int N> bool newtonN(const double* p, int maxiter, double tol, bool damped, double stepTol) noexcept {
        const int n = N ? N : nv;
        double prev = 1e300;
        int chordOnClamp = 0;
        for (int it = 1; it <= maxiter; ++it) {
            const bool useDamp = damped || (it >= 12 && tubesOnly());
            const bool needJ = it == 1 || !luValid || useDamp || (it == 2 && prev > 1e-2);
            eval(v.data(), cur.data(), needJ ? Ji.data() : nullptr);
#if defined(GMK_KMT_AVX2)
            if constexpr (N >= 1 && N <= 16) {
                if (hasAvx2) gemvT_N_avx2<N>(KmT, cur.data(), gtmp.data());
                else {
                    const double* __restrict Km_ = Km.data(); const double* __restrict x = cur.data(); double* __restrict y = gtmp.data();
                    for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += Km_[i * N + j] * x[j]; y[i] = a; }
                }
            } else {
#endif
            if constexpr (N > 0) {
                const double* __restrict Km_ = Km.data(); const double* __restrict x = cur.data(); double* __restrict y = gtmp.data();
                for (int i = 0; i < N; ++i) { double a = 0.0; for (int j = 0; j < N; ++j) a += Km_[i * N + j] * x[j]; y[i] = a; }
            } else {
#if defined(GMK_KMT_AVX2)
                if (hasKmT20) gemvT_col20_avx2(KmT20, cur.data(), nv, gtmp.data());
                else
#endif
                gemv(Km.data(), nv, nv, cur.data(), gtmp.data(), hasAvx2);
            }
#if defined(GMK_KMT_AVX2)
            }
#endif
            double rmax = 0; bool finite = true;
            for (int q = 0; q < n; ++q) {
                const double acc = p[q] - v[q] - gtmp[q];
                dv[q] = -acc; finite &= std::isfinite(acc); rmax = std::max(rmax, std::fabs(acc));
            }
            if (!finite) { ++samples; iters += it; ++fails; return false; }
            if (needJ) {
                for (int q = 0; q < n; ++q) vJ[q] = v[q];
                if (it != 1 || damped || stepTol <= 0.0 || !luValid || !jfOk || !tryKeptN<N>(stepTol)) {
                    refreshJN<N>();
                    std::memcpy(Jf.data(), Ji.data(), sizeof(double) * size_t(n) * size_t(n));
                    jfOk = true; wiOk = false; keepHits = 0; luSolveN<N>(dv.data());
                }
            } else if (wiOk) {
                if (!solveKeptN<N>(stepTol)) {
                    refreshJN<N>();
                    std::memcpy(Jf.data(), Ji.data(), sizeof(double) * size_t(n) * size_t(n));
                    jfOk = true; wiOk = false; keepHits = 0; luSolveN<N>(dv.data());
                }
            } else luSolveN<N>(dv.data());
            for (int q = 0; q < n; ++q) vn[q] = v[q] + dv[q];
            bool clamped = limit(vn.data(), v.data());
            double clampDelta = 0.0;
            if (!useDamp && clamped) {
                for (int q = 0; q < n; ++q) clampDelta = std::max(clampDelta, std::fabs((v[q] + dv[q]) - vn[q]));
            }
            if (useDamp) {
                double rn = resid(p, vn.data()), lam = 1.0;
                while (lam > 1e-4 && !(rn < rmax)) {
                    lam *= 0.5;
                    for (int q = 0; q < n; ++q) vn[q] = v[q] + lam * dv[q];
                    limit(vn.data(), v.data());
                    rn = resid(p, vn.data());
                }
                clamped = true;
            }
            double dmax = 0; bool fin2 = true;
            for (int q = 0; q < n; ++q) { fin2 &= std::isfinite(vn[q]); dmax = std::max(dmax, std::fabs(vn[q] - v[q])); }
            if (!fin2) { ++samples; iters += it; ++fails; return false; }
            std::swap(v, vn);                                                 // v = new point, vn = point of this evaluation
            if (stepTol > 0.0 && !clamped && luValid) {
                double e = 0.0;                                                // i(v) - i_lin(v) ~ i'' (|point - vJ| + |dv|/2) |dv| ; i''/i' = curv
                for (int q = 0; q < n; ++q) {
                    const double ad = std::fabs(dv[q]);
                    const double span = std::fabs(vn[q] - vJ[q]) + 0.5 * ad;
                    double eq = curv[q] * ad * span;
                    if (eq >= stepTol) {
                        const double vmax = std::max(v[q], std::max(vn[q], vJ[q]));
                        if (vmax < vRevCut[q]) {
                            const int rp = revPair[q];
                            if (rp < 0) {
                                eq = curvRev[q] * ad * span;
                            } else {
                                const double ova = revOva[q], ovb = revOvb[q];
                                const double d1 = 1.0 - ova * v[q]  - ovb * v[rp];
                                const double d2 = 1.0 - ova * vn[q] - ovb * vn[rp];
                                const double d3 = 1.0 - ova * vJ[q] - ovb * vJ[rp];
                                if (d1 > 0.5 && d2 > 0.5 && d3 > 0.5) eq = curvRev[q] * ad * span;
                            }
                        }
                        if (eq >= stepTol) { e = eq; break; }
                    }
                    e = std::max(e, eq);
                }
                if (e < stepTol) {
                    for (int q = 0; q < n; ++q) { double a = 0.0; for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) a += Ji[q * n + l] * dv[l]; cur[q] += a; }
                    curOk = true; ++samples; iters += it; maxit = std::max<long>(maxit, it); return true;
                }
            }
            if (dmax < tol && rmax < 1e-8) { ++samples; iters += it; maxit = std::max<long>(maxit, it); return true; }
            if (clamped) {
                if (!useDamp && luValid && !windupChanged(it) && clampDelta <= 0.1 && (dmax <= 0.25 * prev || it == 1) && chordOnClamp < 2) {
                    ++chordOnClamp;
                } else {
                    luValid = false;
                    chordOnClamp = 0;
                }
            } else if (dmax > 0.25 * prev || windupChanged(it)) {
                luValid = false;
                chordOnClamp = 0;
            }
            prev = dmax;
        }
        ++samples; iters += maxiter; maxit = std::max<long>(maxit, maxiter); ++fails; return false;
    }

    bool dcNewton(const double* p) noexcept {
        vsave = v;
        if (newton(p, 200, 1e-10)) return true;
        v = vsave; vprev = vsave; vpp = vsave; luValid = false;
        return newton(p, 200, 1e-10, true);
    }

    bool dc() {
        ++dcCalls;
        for (auto& d : dev) { if (d.kind == 2) { d.p[2] = 0.0; d.p[4] = 0.0; } if (d.kind == 6) { d.p[10] = 0.0; d.p[14] = 0.0; } if (d.kind == 12) chanBias(d, 0.0); }
        rebuild(0.0); luValid = false;
        std::fill(v.begin(), v.end(), 0.0);
        bool ok = nv == 0;
        for (int steps = 20; steps <= 200 && !ok; steps *= 10) {               // 0.16.26: the ramp is only a path (a bias network may stall at 20 % of the rails): full rails decide; dk.py dc()
            std::fill(v.begin(), v.end(), 0.0);
            for (int st = 1; st <= steps; ++st) {
                double a = double(st) / steps;
                for (int q = 0; q < nv; ++q) pin[q] = a * Pdc[q];
                luValid = false;
                ok = dcNewton(pin.data());
            }
        }
        eval(v.data(), cur.data(), nullptr);
        for (int i = 0; i < M; ++i) { double acc = X[i * nr + 1]; for (int q = 0; q < nv; ++q) acc -= X[i * nr + 2 + ns + q] * cur[q]; xdc[i] = acc; }
        bool settled = false;
        for (int it = 0; it < 100 && !settled; ++it) {
            double dm = 0;
            for (auto& d : dev) if (d.kind == 6) {
                const double ic = std::max(cur[d.k], 0.0);
                dm = std::max(dm, std::fabs(ic - d.p[10]));
                d.p[10] = ic;
                if (d.p[13] > 0.0 && d.p[11] > 0.0 && d.p[12] > 0.0) {
                    dm = std::max(dm, std::fabs(ic - d.p[14]));
                    d.p[14] = ic;
                }
            }
            if (dm < 1e-12) { settled = true; break; }
            luValid = false; ok &= dcNewton(pin.data());
            eval(v.data(), cur.data(), nullptr);
        }
        ok &= settled;
        for (int i = 0; i < M; ++i) { double acc = X[i * nr + 1]; for (int q = 0; q < nv; ++q) acc -= X[i * nr + 2 + ns + q] * cur[q]; xdc[i] = acc; }
        for (auto& d : dev) if (d.kind == 2 || d.kind == 12) {
            double im = 0; for (size_t j = 0; j < d.wpos.size(); ++j) im += d.wratio[j] * xdc[d.wpos[j]];
            if (d.kind == 12) chanBias(d, im); else d.p[2] = d.p[1] * im;
        }
        vdc = v; vprev = v; vpp = v; pinOk = false;
        rebuild(2 * fs); luValid = false; fails = 0; samples = 0; iters = 0; maxit = 0;
        for (int a = 0; a < ns; ++a) { double acc = 0; for (int i = 0; i < M; ++i) acc += Qm[a * M + i] * xdc[i]; s[a] = K * acc; }
        sdc = s; devdc = dev;
        buildLinear();
        return ok;
    }
};


// Hard clipping without audible aliasing at 2x-4x (N7; measurements: gearmodkit/evidence/n7_clip_20261225). OFF unless `steps` > 0 is set before prepare(): then the circuit is
// solved on `steps` TR-BDF2 steps inside every sample, and the output is the mean over a triangle two samples wide, its droop undone up to 20 kHz by five taps.
//   gmkdk::InnerSteps m; m.steps = 5;  m.prepare(cfg, 2 * 48000.0, pots);  y = m.process(u);   // 5 at 2x or 3 at 4x; y is latency() samples late (0 when off)
// Two solves per step. TR-BDF2 with gamma = 2 - sqrt 2 is L-stable (the trapezoidal rule is not: it turns clipped stages chaotic) and both of its stages use the same matrices:
// Bonaventura, Della Rocca, MOX report 50/2020, eq. (1), (2). A Model holds s = K q + q' after a solve and s2 = K q - q', and a solve reads s = K x (the known part of the stage's q).
// prepare() allocates; process(), processStereo(), setPotsRt(), resetStatesToDC() do not. Costs 2 x steps solves per sample (turn it on only for a circuit that needs it). Two hard clippers in series far past their rails need more steps than that.
// Meant for 88.2 kHz and up. A port table is not used while on (tables belong to one rate).
class InnerSteps {
public:
    static constexpr int kMaxSteps = 8;
    int steps = 0;                                                    // set before prepare(); 0 = off = Model bit for bit
    Model model;

    InnerSteps() = default;
    InnerSteps(const InnerSteps&) = delete;
    InnerSteps& operator=(const InnerSteps&) = delete;
    InnerSteps(InnerSteps&&) = delete;
    InnerSteps& operator=(InnerSteps&&) = delete;

    void prepare(const Config& cfg, double sampleRate, const double* potx = nullptr) {
        n = steps < 0 ? 0 : steps > kMaxSteps ? kMaxSteps : steps;
        leaf.clear();
        const double sr = (std::isfinite(sampleRate) && sampleRate > 0.0) ? sampleRate : 48000.0;
        model.prepare(cfg, n ? sr * n / kGamma : sr, potx);
        if (n == 0) return;
        model.setTable(false);
        if (model.hasChain) for (auto& st : model.subStages) addLeaf(st); else addLeaf(model);
        const int P = 2 * n;
        for (int i = 0; i <= P; ++i) {                                // node times in samples; input there by a 12-tap Kaiser (beta 7) sinc; weights of a piecewise linear y under the two halves of the triangle
            at[i] = ((i >> 1) + ((i & 1) ? kGamma : 0.0)) / n; w0[i] = w1[i] = 0.0;
            double sum = 0.0;
            for (int k = 0; k < kTaps; ++k) {
                const double d = (k - (kHalf - 1)) - at[i], a = d / kHalf, x = 3.14159265358979323846 * d;
                tap[i][k] = (std::fabs(a) < 1.0 ? bessel0(7.0 * std::sqrt(1.0 - a * a)) : 0.0) * (std::fabs(d) < 1e-12 ? 1.0 : std::sin(x) / x); sum += tap[i][k];
            }
            if (std::isfinite(sum) && std::fabs(sum) > 1e-30) {
                for (int k = 0; k < kTaps; ++k) tap[i][k] /= sum;
            } else {
                for (int k = 0; k < kTaps; ++k) tap[i][k] = (k == kHalf - 1) ? 1.0 : 0.0;
            }
        }
        for (int i = 0; i < P; ++i) {
            const double a = at[i], b = at[i + 1], h = b - a, l = h * (2 * a + b) / 6, r = h * (a + 2 * b) / 6;
            w1[i] += l; w1[i + 1] += r; w0[i] += h / 2 - l; w0[i + 1] += h / 2 - r;
        }
        const double wHi = 2 * 3.14159265358979323846 * std::min(20000.0 / sr, 0.25), wLo = 0.7 * wHi;       // the taps are exact at 0, 0.7 and 1 x this
        const double a = 2 * (std::cos(wLo) - 1), b = 2 * (std::cos(2 * wLo) - 1), c = 2 * (std::cos(wHi) - 1), d = 2 * (std::cos(2 * wHi) - 1);
        const double gLo = meanGain(wLo), gHi = meanGain(wHi), det = a * d - b * c;
        if (std::isfinite(gLo) && std::isfinite(gHi) && std::fabs(gLo) > 1e-12 && std::fabs(gHi) > 1e-12 && std::isfinite(det) && std::fabs(det) > 1e-15) {
            const double p = 1.0 / gLo - 1.0, q = 1.0 / gHi - 1.0;
            f1 = (p * d - b * q) / det; f2 = (a * q - c * p) / det; f0 = 1.0 - 2.0 * f1 - 2.0 * f2;
        } else {
            f0 = 1.0; f1 = 0.0; f2 = 0.0;
        }
        resetStatesToDC();
    }
    int latency() const noexcept { return n ? kHalf + 2 : 0; }
    double dcOutOffset() const noexcept { return model.dcOutOffset(); }
    void setRtMode(bool on) noexcept { model.setRtMode(on); }
    void setPotsRt(const double* potx) noexcept { model.setPotsRt(potx); }
    void setPots(const double* potx, bool allowRebuild = true) { model.setPots(potx, allowRebuild); }
    void resetToDC() noexcept { resetStatesToDC(); }
    void resetStatesToDC() noexcept {
        model.resetStatesToDC();
        if (n == 0) return;
        for (auto& l : leaf) l.m->s2 = l.m->s;                        // q' = 0 (same size: no allocation)
        for (double& q : x) q = 0.0;
        pos = 0; last = model.hasChain ? model.subStages.back().ydc - model.subStages.back().dcOutOff : model.ydc;
        carry = 0.0; for (int i = 0; i <= 2 * n; ++i) carry += w1[i] * last;
        for (double& q : out) q = last;
    }

    double process(double u) noexcept {
        if (n == 0) return model.process(u);
        push(u); double m0 = w0[0] * last, m1 = w1[0] * last;
        for (int i = 1; i <= 2 * n; ++i) {
            before(i); last = model.process(input(i)); after(i);
            m0 += w0[i] * last; m1 += w1[i] * last;
        }
        return finish(m0, m1);
    }
    void processStereo(InnerSteps& R, double uL, double uR, double& yL, double& yR) noexcept {
        if (n == 0 && R.n == 0) { model.processStereo(R.model, uL, uR, yL, yR); return; }
        if (n != R.n) { yL = process(uL); yR = R.process(uR); return; }
        push(uL); R.push(uR); double l0 = w0[0] * last, l1 = w1[0] * last, r0 = R.w0[0] * R.last, r1 = R.w1[0] * R.last;
        for (int i = 1; i <= 2 * n; ++i) {
            before(i); R.before(i); model.processStereo(R.model, input(i), R.input(i), last, R.last); after(i); R.after(i);
            l0 += w0[i] * last; l1 += w1[i] * last; r0 += R.w0[i] * R.last; r1 += R.w1[i] * R.last;
        }
        yL = finish(l0, l1); yR = R.finish(r0, r1);
    }

private:
    static constexpr int kTaps = 12, kHalf = kTaps / 2;
    static constexpr double kRoot2 = 1.41421356237309504880, kGamma = 2.0 - kRoot2, kR = (kRoot2 / 4) / (kGamma / 2);      // kR: weight of q' of the first two stages over that of the third
    struct Leaf { Model* m; std::vector<double> s0, d0, mem, mem0, mem2, mem20, chan0; const double* at; };      // one circuit of a chain; s0, d0 = K q + q' and q' at the start of the step
    int n = 0, pos = 0; bool lost = false;
    std::vector<Leaf> leaf;
    double at[2 * kMaxSteps + 1]{}, w0[2 * kMaxSteps + 1]{}, w1[2 * kMaxSteps + 1]{}, tap[2 * kMaxSteps + 1][kTaps]{};
    double f0 = 1.0, f1 = 0.0, f2 = 0.0, x[2 * kTaps]{}, out[5]{}, last = 0.0, carry = 0.0;

    static double bessel0(double z) noexcept { double t = 1.0, s = 1.0; for (int k = 1; k < 40; ++k) { t *= (z / (2 * k)) * (z / (2 * k)); s += t; } return s; }
    double meanGain(double w) const noexcept { double g = 0.0; for (int i = 0; i <= 2 * n; ++i) g += w0[i] * std::cos(w * at[i]) + w1[i] * std::cos(w * (1 - at[i])); return g; }
    void addLeaf(Model& m) { const size_t k = size_t(m.ns), d = m.dev.size(); leaf.push_back({&m, std::vector<double>(k), std::vector<double>(k), std::vector<double>(d), std::vector<double>(d), std::vector<double>(d), std::vector<double>(d), std::vector<double>(d * size_t(kChanMemN)), nullptr}); }
    static double* memory(Dev& d) noexcept { return d.kind == 6 ? &d.p[10] : d.kind == 2 && d.p[3] > 0.0 ? &d.p[4] : nullptr; }      // devices with a clock of their own: opto cell, core with HYST
    static double* memory2(Dev& d) noexcept { return d.kind == 6 && d.p[13] > 0.0 ? &d.p[14] : nullptr; }                             // secondary opto cell (VTL5C2 dual-tau)
    void push(double u) noexcept { x[pos] = x[pos + kTaps] = u; pos = pos + 1 == kTaps ? 0 : pos + 1; }
    double input(int i) const noexcept { double a = 0.0; const double* q = x + pos; for (int k = 0; k < kTaps; ++k) a += tap[i][k] * q[k]; return a; }
    double finish(double m0, double m1) noexcept {
        const double z = carry + m0; carry = m1;
        for (int i = 0; i < 4; ++i) out[i] = out[i + 1];
        out[4] = z; return f0 * out[2] + f1 * (out[1] + out[3]) + f2 * (out[0] + out[4]);
    }
    void before(int i) noexcept {
        for (auto& l : leaf) {
            Model& m = *l.m; const size_t k = l.s0.size();
            if (i & 1) {                                              // stage 1: the trapezoidal rule over gamma x step, from the state as it is
                for (size_t a = 0; a < k; ++a) { l.s0[a] = m.s[a]; l.d0[a] = 0.5 * (m.s[a] - m.s2[a]); }
                for (size_t a = 0; a < m.dev.size(); ++a) {
                    if (const double* q = memory(m.dev[a])) l.mem0[a] = *q;
                    if (const double* q = memory2(m.dev[a])) l.mem20[a] = *q;
                    if (m.dev[a].kind == 12) std::copy_n(m.dev[a].p + kChanMem, kChanMemN, &l.chan0[a * size_t(kChanMemN)]);      // no clock of its own: it follows the flux, so only a lost step touches it
                }
            } else {                                                  // stage 2: BDF2 to the end of the step
                if (!lost) for (size_t a = 0; a < k; ++a) m.s[a] = l.s0[a] - l.d0[a] + kR * (l.d0[a] + 0.5 * (m.s[a] - m.s2[a]));
                for (size_t a = 0; a < m.dev.size(); ++a) {
                    if (const double* q = memory(m.dev[a])) l.mem[a] = *q;
                    if (const double* q = memory2(m.dev[a])) l.mem2[a] = *q;
                }
            }
            l.at = m.s.data();
        }
        if (i & 1) lost = false;
    }
    void after(int i) noexcept {
        for (auto& l : leaf) lost |= !l.s0.empty() && l.m->s.data() == l.at;                         // a refused solve does not swap s and s2
        if (i & 1) return;
        for (auto& l : leaf) {
            Model& m = *l.m;
            if (lost) for (size_t a = 0; a < l.s0.size(); ++a) { m.s[a] = l.s0[a]; m.s2[a] = l.s0[a] - 2 * l.d0[a]; }       // back to the start of the step: same rule as Model, keep the last good state
            for (size_t a = 0; a < m.dev.size(); ++a) {
                if (double* q = memory(m.dev[a])) *q = lost ? l.mem0[a] : l.mem[a] + (1 - kGamma) / kGamma * (*q - l.mem[a]);       // the Model's clock ran gamma x step; this stage is (1 - gamma) x step long
                if (double* q = memory2(m.dev[a])) *q = lost ? l.mem20[a] : l.mem2[a] + (1 - kGamma) / kGamma * (*q - l.mem2[a]);
                if (lost && m.dev[a].kind == 12) std::copy_n(&l.chan0[a * size_t(kChanMemN)], kChanMemN, m.dev[a].p + kChanMem);
            }
        }
    }
};

// RT-safe multi-stage chain combining optional LTI BiquadCascade and nonlinear DK Model stages.
class StageChain {
public:
    int nv = 0, ns = 0;
    long fails = 0, maxit = 0, samples = 0, iters = 0;
    bool dcok = false;

    void prepare(const std::vector<const Config*>& cfgs, double sampleRate, const double* potx = nullptr,
                 const std::vector<BiquadSec>& preSos = {}, double preGain = 1.0) {
        pre.prepare(preSos, preGain);
        stages.clear();
        stages.resize(cfgs.size());
        bool ok = !cfgs.empty();
        nv = 0; ns = 0;
        for (size_t i = 0; i < cfgs.size(); ++i) {
            const double* px = (cfgs[i]->npotgroups > 0) ? potx : nullptr;
            stages[i].prepare(*cfgs[i], sampleRate, px);
            ok &= stages[i].dcok;
            nv += stages[i].nv;
            ns += stages[i].ns;
        }
        dcok = ok;
        fails = 0; maxit = 0; samples = 0; iters = 0;
    }
    void prepare(const Config& cfg, double sampleRate, const double* potx = nullptr,
                 const std::vector<BiquadSec>& preSos = {}, double preGain = 1.0) {
        std::vector<const Config*> cfgs;
        if (!cfg.stages.empty()) {
            cfgs.reserve(cfg.stages.size());
            for (const auto& s : cfg.stages) cfgs.push_back(&s);
        } else {
            cfgs.push_back(&cfg);
        }
        prepare(cfgs, sampleRate, potx, preSos, preGain);
    }
    void resetStatesToDC() noexcept {
        pre.reset();
        for (auto& st : stages) st.resetStatesToDC();
    }
    void resetToDC() noexcept { resetStatesToDC(); }
    void setRtMode(bool on) noexcept { for (auto& st : stages) st.setRtMode(on); }
    void setPotsRt(const double* potx) noexcept {
        for (auto& st : stages) if (st.c && st.c->npotgroups > 0) st.setPotsRt(potx);
    }
    void setPots(const double* potx, bool allowRebuild = true) {
        for (auto& st : stages) if (st.c && st.c->npotgroups > 0) st.setPots(potx, allowRebuild);
    }
    double process(double u) noexcept { return processSample(u); }
    double processSample(double u) noexcept {
        double x = pre.empty() ? u : pre.processSample(u);
        long f = 0, it = 0, stepIt = 0;
        for (auto& st : stages) {
            const long it0 = st.iters;
            x = st.process(x) - st.dcOutOffset();
            stepIt += (st.iters - it0);
            f += st.fails;
            it += st.iters;
        }
        fails = f; iters = it; if (stepIt > maxit) maxit = stepIt; ++samples;
        return x;
    }
private:
    BiquadCascade pre;
    std::vector<Model> stages;
};

} // namespace gmkdk
#endif // GMK_DK_RUNTIME_H
#endif // GMK_TK_PASS
