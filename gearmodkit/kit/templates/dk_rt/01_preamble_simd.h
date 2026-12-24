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
#define GMK_DEV_MASK 0x7FFu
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

namespace gmkdk {

struct Trip { int r, c; double v; };
struct Pot { int a, b; double tot; int hi; int group; };            // R = tot*x (hi=0) or tot*(1-x) (hi=1), min 1 mOhm
struct Dev {
    int kind;      // 0 diode, 1 BJT, 2 core, 3 JFET, 4 Triode, 5 Op-amp stage 1, 10 Op-amp stage 2, 6 Opto, 7 VCA, 8 OTA, 9 Pentode
    int k;         // first port index
    double p[20];  // diode: IS N RS | BJT: 17 params, then VBBE NBBE IBBE (base-emitter breakdown, VBBE 0 = none) | core: LS LM L0 | JFET: VTO BETA LAMBDA IS N RD RS | Triode: MU EX KG1 KP KVB ISG NG GG XI CG | Pentode: MU EX KG1 KG2 KP KVB ISG NG GG XI CG | Opamp stage 1: A0 VSL VMID VHALF | stage 2: VMID VHALF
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
inline double pnjlim(double vnew, double vold, double vt, double vcrit) noexcept {
    if (vnew > vcrit && std::fabs(vnew - vold) > 2 * vt) {
        if (vold > 0) { double arg = 1 + (vnew - vold) / vt; return arg > 0 ? vold + vt * std::log(arg) : vcrit; }
        return std::min(vcrit, vt * std::log(vnew / vt));
    }
    return vnew;
}
// 0.16.23: exact IEEE-754 reverse-bias cutoff: exp(-45) = 2.86e-20 < 0.0003 * ULP(1.0), bit-identical in (e - 1) and g + IS*e/vt.
inline double expCutoff(double x) noexcept {
    return x <= -45.0 ? 0.0 : std::exp(std::min(x, 200.0));
}
// Grid current of a triode/pentode card with GG XI CG: Ig = GG (ln(1+exp(CG Vgk))/CG)^XI, dig = dIg/dVgk
inline void gridCurrent(double vgk, double gg, double xi, double cg, double& ig, double& dig) noexcept {
    const double a = cg * vgk; ig = 0.0; dig = 0.0;
    if (a > -14.0) {                                          // below: < 1 pA, skip log1p/pow
        double s_ = vgk, sg = 1.0;
        if (a <= 40.0) { const double ea = std::exp(a); s_ = std::log1p(ea) / cg; sg = ea / (1.0 + ea); }
        ig = gg * std::pow(s_, xi); dig = xi * ig / s_ * sg;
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

// y = (A - B) x (B may be null), or y += A x with Add, for the n x n device Jacobian: blocks of bz[first port] = 1, 2 or 3 ports on the diagonal.
// One block at a time without inner loops; same operations in the same order as a loop over the block, so the bits do not change.
template <bool Add> inline void blockMul(const double* __restrict A, const double* __restrict B, const double* __restrict x, double* __restrict y, const int* __restrict bz, int n) noexcept {
    auto e = [A, B](int i) noexcept { return B ? A[i] - B[i] : A[i]; };
    auto put = [y](int q, double a) noexcept { if constexpr (Add) y[q] += a; else y[q] = a; };
    for (int l = 0; l < n; ) {
        const int nb = bz[l], d = l * (n + 1); const double x0 = x[l];                     // d = the block's first entry
        if (nb == 1) put(l, e(d) * x0);
        else if (nb == 2) { const double x1 = x[l + 1]; put(l, e(d) * x0 + e(d + 1) * x1); put(l + 1, e(d + n) * x0 + e(d + n + 1) * x1); }
        else { const double x1 = x[l + 1], x2 = x[l + 2]; for (int r = 0, i = d; r < 3; ++r, i += n) put(l + r, e(i) * x0 + e(i + 1) * x1 + e(i + 2) * x2); }
        l += nb;
    }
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
template <int N>
GMK_AVX2_FN inline void gemvT_N_avx2(const double* __restrict MT, const double* __restrict x, double* __restrict y) noexcept {
    static_assert(N >= 1 && N <= 8, "gemvT_N_avx2 supports 1 <= N <= 8");
    // MT has stride 8; row j stores column j of M (M[0..N-1, j]), 32-byte aligned.
    if constexpr (N <= 4) {
        __m256d acc = _mm256_mul_pd(_mm256_load_pd(MT), _mm256_set1_pd(x[0]));
        for (int j = 1; j < N; ++j)
            acc = _mm256_fmadd_pd(_mm256_load_pd(MT + j * 8), _mm256_set1_pd(x[j]), acc);
        alignas(32) double t[4];
        _mm256_store_pd(t, acc);
        for (int i = 0; i < N; ++i) y[i] = t[i];
    } else {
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
GMK_AVX2_FN inline void stereoPinColAvx2(
    const double* __restrict pPUT, const double* __restrict pPuP, const double* __restrict pPdcP,
    const double* __restrict sL, const double* __restrict sR, double uL, double uR,
    double* __restrict pinL, double* __restrict pinR, int nv, int ns) noexcept {
    const __m256d uLv = _mm256_set1_pd(uL);
    const __m256d uRv = _mm256_set1_pd(uR);
    for (int q = 0; q < nv; q += 4) {
        __m256d pu = _mm256_loadu_pd(pPuP + q);
        __m256d dc = _mm256_loadu_pd(pPdcP + q);
        __m256d accL = _mm256_fmadd_pd(pu, uLv, dc);
        __m256d accR = _mm256_fmadd_pd(pu, uRv, dc);
        for (int j = 0; j < ns; ++j) {
            __m256d w = _mm256_loadu_pd(pPUT + (size_t)j * 16 + q);
            accL = _mm256_fmadd_pd(w, _mm256_set1_pd(sL[j]), accL);
            accR = _mm256_fmadd_pd(w, _mm256_set1_pd(sR[j]), accR);
        }
        if (q + 4 <= nv) {
            _mm256_storeu_pd(pinL + q, accL);
            _mm256_storeu_pd(pinR + q, accR);
        } else {
            alignas(32) double tL[4], tR[4];
            _mm256_store_pd(tL, accL); _mm256_store_pd(tR, accR);
            for (int k = 0; q + k < nv; ++k) { pinL[q + k] = tL[k]; pinR[q + k] = tR[k]; }
        }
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
        __m256d w = _mm256_loadu_pd(pDU + j);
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
    for (int i = 0; i < ns; i += 4) {
        __m256d su = _mm256_loadu_pd(pSuP + i);
        __m256d dc = _mm256_loadu_pd(pSdcP + i);
        __m256d accL = _mm256_fmadd_pd(su, uLv, dc);
        __m256d accR = _mm256_fmadd_pd(su, uRv, dc);
        for (int k = 0; k < ns; ++k) {
            __m256d w = _mm256_loadu_pd(pSUT + (size_t)k * 32 + i);
            accL = _mm256_fmadd_pd(w, _mm256_set1_pd(sL[k]), accL);
            accR = _mm256_fmadd_pd(w, _mm256_set1_pd(sR[k]), accR);
        }
        for (int q = 0; q < nv; ++q) {
            __m256d w = _mm256_loadu_pd(pSNT + (size_t)q * 32 + i);
            accL = _mm256_fnmadd_pd(w, _mm256_set1_pd(cL[q]), accL);
            accR = _mm256_fnmadd_pd(w, _mm256_set1_pd(cR[q]), accR);
        }
        if (i + 4 <= ns) {
            _mm256_storeu_pd(s2L + i, accL);
            _mm256_storeu_pd(s2R + i, accR);
        } else {
            alignas(32) double tL[4], tR[4];
            _mm256_store_pd(tL, accL); _mm256_store_pd(tR, accR);
            for (int k = 0; i + k < ns; ++k) { s2L[i + k] = tL[k]; s2R[i + k] = tR[k]; }
        }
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

