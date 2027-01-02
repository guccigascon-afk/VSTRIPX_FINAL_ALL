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

