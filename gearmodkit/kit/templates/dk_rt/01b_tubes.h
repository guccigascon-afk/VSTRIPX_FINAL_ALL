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

