c=open('conv.txt').read()
data=r'''// Data of the stereo tube solver (gmk_dk_tubes-inl.h): a stage of exactly two equal-kind tubes, 2 pentodes or 2 triodes, with the GG grid law.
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
#define GMK_TK_MAXIT 24       // hard bound per sample; 13 seen at most (65 M solves, +6 dBFS, all knobs at their ends)
#endif
'''
open('tube_data.h','w').write(data)
ops=r'''// Highway kernel of the stereo tube solver. Included once per instruction set by gmk_dk_runtime.h with HWY_TARGET set (no include guard on purpose).
// One source for AVX2 (1 x 4 lanes), SSE2 and NEON (2 x 2 lanes). Needs google/highway (Apache-2.0 or BSD-3-Clause), see THIRD_PARTY in the kit.
#include "hwy/highway.h"
#include "hwy/contrib/math/math-inl.h"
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
#define TK2(expr) { const DT d; (void)d; expr }
#define TK_BI(name, fn) TKF D4 name(D4 x, D4 y) noexcept { return {fn(x.a, y.a), fn(x.b, y.b)}; }
#define TK_CMP(name, fn) TKF D4 name(D4 x, D4 y) noexcept TK2(return {hn::VecFromMask(d, fn(x.a, y.a)) TK_COMMA hn::VecFromMask(d, fn(x.b, y.b))};)
#define TK_COMMA ,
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
#if TK_MATH == 1
@OWN@
TK_FN(vexp, ownExp) TK_FN(vlog, ownLog) TK_FN(vatanPos, ownAtan)
#else
TK_FN(vexp, hn::Exp) TK_FN(vlog, hn::Log) TK_FN(vatanPos, hn::Atan)
#endif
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
'''
own=r'''template <class D, class V> static HWY_INLINE V ownExp(D d, V x) noexcept {
    const hn::Rebind<int64_t, D> di; const V n = hn::Round(hn::Mul(x, hn::Set(d, 1.4426950408889634074)));
    V r = hn::NegMulAdd(n, hn::Set(d, 6.93147180369123816490e-01), x); r = hn::NegMulAdd(n, hn::Set(d, 1.90821492927058770002e-10), r);
    const V r2 = hn::Mul(r, r), r4 = hn::Mul(r2, r2);
    #define C_(a) hn::Set(d, a)
    const V a = hn::MulAdd(C_(0.1666666666657257), r, C_(0.49999999999603306)), b = hn::MulAdd(C_(0.008333333386810134), r, C_(0.04166666698939146));
    const V c = hn::MulAdd(C_(0.00019841165217547704), r, C_(0.0013888807532284346)), e_ = hn::MulAdd(C_(2.7642897332264524e-06), r, C_(2.4882298001584895e-05));
    const V p = hn::MulAdd(hn::MulAdd(e_, r2, c), r4, hn::MulAdd(b, r2, a)), e = hn::MulAdd(p, r2, r);
    const V s = hn::BitCast(d, hn::ShiftLeft<52>(hn::BitCast(di, hn::Add(n, C_(6755399441055744.0 + 1023.0)))));
    return hn::MulAdd(e, s, s);
}
template <class D, class V> static HWY_INLINE V ownLog(D d, V x) noexcept {
    const hn::Rebind<int64_t, D> di; const hn::Rebind<uint64_t, D> du;
    const auto ix = hn::BitCast(di, x), t = hn::Sub(ix, hn::Set(di, 0x3FE6A09E667F3BCDll));
    const auto eb = hn::And(t, hn::Set(di, (int64_t)0xFFF0000000000000ull)); const V m = hn::BitCast(d, hn::Sub(ix, eb));
    const auto eu = hn::ShiftRight<52>(hn::BitCast(du, hn::Add(t, hn::Set(di, 0x4000000000000000ll))));
    const V e = hn::Sub(hn::BitCast(d, hn::Or(eu, hn::Set(du, 0x4330000000000000ull))), C_(4503599627370496.0 + 1024.0));
    const V f = hn::Sub(m, C_(1.0)), s = hn::Div(f, hn::Add(m, C_(1.0))), z = hn::Mul(s, s), z2 = hn::Mul(z, z);
    const V R = hn::MulAdd(hn::MulAdd(C_(0.19666009963935455), z2, hn::MulAdd(C_(0.22169941204346455), z, C_(0.28572277074064945))), z2, hn::MulAdd(C_(0.39999993779147486), z, C_(0.6666666668251644)));
    const V l = hn::MulAdd(hn::Mul(s, z), R, hn::Add(s, s));
    return hn::MulAdd(e, C_(6.93147180369123816490e-01), hn::MulAdd(e, C_(1.90821492927058770002e-10), l));
}
template <class D, class V> static HWY_INLINE V ownAtan(D d, V x) noexcept {
    const V one = C_(1.0); const auto big = hn::Gt(x, C_(2.414213562373095)), mid = hn::AndNot(big, hn::Gt(x, C_(0.4142135623730951)));
    const V num = hn::IfThenElse(big, C_(-1.0), hn::IfThenElse(mid, hn::Sub(x, one), x)), den = hn::IfThenElse(big, x, hn::IfThenElse(mid, hn::Add(x, one), one));
    const V base = hn::Or(hn::IfThenElseZero(mid, C_(0.78539816339744830962)), hn::IfThenElseZero(big, C_(1.57079632679489661923)));
    const V t = hn::Div(num, den), z = hn::Mul(t, t), z2 = hn::Mul(z, z), z4 = hn::Mul(z2, z2);
    const V lo = hn::MulAdd(hn::MulAdd(C_(0.11110225284315747), z, C_(-0.1428568309445609)), z2, hn::MulAdd(C_(0.1999999944306007), z, C_(-0.33333333329654835)));
    const V hi = hn::MulAdd(hn::MulAdd(C_(0.03005413138847868), z, C_(-0.05831362224892808)), z2, hn::MulAdd(C_(0.07551212887334835), z, C_(-0.0907649893278811)));
    return hn::Add(base, hn::MulAdd(hn::Mul(t, z), hn::MulAdd(hi, z4, lo), t));
}
#undef C_'''
c=c.replace('T& K','TubePair& K').replace('if (mmask(onm))','if (any(onm))')
c=c.replace('if (mmask(band(lows, ons))) lowScreen(K, v2_, pu2, du2, i[1], J[1][1], J[1][2]);',
 'if (any(band(lows, ons))) {\n                alignas(32) double b_[6][4]; st(b_[0], v2_); st(b_[1], pu2); st(b_[2], du2);\n                lowScreen(K, b_[0], b_[1], b_[2], b_[3], b_[4], b_[5]); i[1] = ld(b_[3]); J[1][1] = ld(b_[4]); J[1][2] = ld(b_[5]);\n            }')
c=c.replace('const int ok = mmask(lt(e, set1(GMK_TK_TOL)));\n            if (ok == 15) {','if (all(lt(e, set1(GMK_TK_TOL)))) {').replace('        ++K.solves;\n','').replace('GMK_TK_PRED && ','')
c=c.replace('K.iters += it; K.hot','K.iters += it; if (it > K.maxit) K.maxit = it; K.hot')
c=c.replace('int bad = 0;','bool ok = true;').replace('bad |= mmask(nlt(vabs(a[r]), lim));','ok &= all(lt(vabs(a[r]), lim));').replace('return bad == 0 &&','return ok &&').replace(' D4 m = zero();','').replace('(void)m; ','')
c=c.replace('elim<NP, NP + 1>(K, A)','elim<NP, NP + 1>(A)').replace('elim<NP, 1>(K, B)','elim<NP, 1>(B)').replace('elim(TubePair& K, D4 A[3][7])','elim(D4 A[3][7])').replace('noexcept {        // Gauss, right-hand sides in columns NP..NP+NR-1\n        \n','noexcept {        // Gauss, right-hand sides in columns NP..NP+NR-1\n')
import re
# order: elim before solve
i=c.index('    template <int NP, int NR> TKF void elim'); j=c.index('    // returns false: not converged'); el=c[i:j]; c=c[:i]+c[j:]; c=c.replace('    // (I + K J) dv = r',el.rstrip()+'\n    // (I + K J) dv = r')
c=re.sub(r'(?m)^    ','',c); c=re.sub(r'\n\n+','\n',c)
c=c.replace('\ntemplate <int NP> TKF void eval','\ntemplate <int NP> TKF void eval')
tail=r'''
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
#undef TK1
#undef TK2
#undef TK_BI
#undef TK_CMP
#undef TK_COMMA
#undef TK_FN
}} // namespace gmkdk::HWY_NAMESPACE
HWY_AFTER_NAMESPACE();
'''
open('gmk_dk_tubes-inl.h','w').write(ops.replace('@OWN@',own)+c.strip()+'\n'+tail.lstrip('\n'))
