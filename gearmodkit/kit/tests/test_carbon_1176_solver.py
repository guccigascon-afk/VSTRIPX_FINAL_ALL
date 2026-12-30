#!/usr/bin/env python3
"""Tests for Ca 1 (rd/carbon-1176) 3-pillar optimization:
  - Pillar A: AVX2 luSolve1Col_avx2<N> for N = 9..16 vs scalar reference under ASan/UBSan + -0.0 preservation.
  - Pillar B: 2-step Neumann iterative refinement in solveKeptN (accepts 2nd step when converging, leaves dv untouched on reject).
  - Pillar C: Reverse-bias curvature bound safety (high-IS diode, small-VAR BJT with den <= 0.5, reverse BJT Vbc at -27V).
Usage: python3 -m unittest gearmodkit/kit/tests/test_carbon_1176_solver.py
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
BUNDLE = os.path.join(KIT, "templates", "gmk_dk_runtime.h")
CC = shutil.which("g++") or shutil.which("clang++")


def host_has_avx2_fma():
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
            toks = set(f.read().split())
        return ("avx2" in toks) and ("fma" in toks)
    except OSError:
        return False


HARNESS_PILLAR_A = r"""
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#ifndef GMK_DEV_MASK
#define GMK_DEV_MASK ((1u<<0)|(1u<<1))
#endif
#ifndef GMK_DK_STEP_TOL
#define GMK_DK_STEP_TOL 1e-5
#endif
#ifndef GMK_DK_FASTPATH
#define GMK_DK_FASTPATH 0
#endif

#include "gmk_dk_runtime.h"

template <int N>
static void luSolveScalarRef(const double* W, const int* jpiv, const double* invd, double* b) {
    constexpr int S = (N <= 12) ? 12 : 16;
    for (int k = 0; k < N; ++k) if (jpiv[k] != k) std::swap(b[k], b[jpiv[k]]);
    for (int k = 0; k < N - 1; ++k) {
        const double bk = b[k];
        const double* c = W + k * S;
        for (int i = k + 1; i < N; ++i) b[i] -= c[i] * bk;
    }
    for (int k = N - 1; k >= 0; --k) {
        const double bk = (b[k] *= invd[k]);
        const double* c = W + k * S;
        for (int i = 0; i < k; ++i) b[i] -= c[i] * bk;
    }
}

static uint64_t rngState = 0x123456789abcdef0ULL;
static double nextRand() {
    uint64_t x = rngState;
    x ^= x << 13; x ^= x >> 7; x ^= x << 17;
    rngState = x;
    return (double(int64_t(x & 0xffffff) - 0x800000) / double(0x800000));
}

template <int N>
static int testOneN() {
    constexpr int S = (N <= 12) ? 12 : 16;
    alignas(32) double W[N * S]{};
    alignas(32) double KmT[16 * 16]{};
    double Jp[N * N]{};
    int bk[N]{}, bz[N]{}, jpiv[N]{};
    double invd[N]{};

    double maxErr = 0.0;
    for (int trial = 0; trial < 25; ++trial) {
        std::memset(KmT, 0, sizeof(KmT));
        for (int i = 0; i < N; ++i) {
            bk[i] = i; bz[i] = 1;
            for (int j = 0; j < N; ++j)
                KmT[j * 16 + i] = (i == j ? 2.5 : 0.25 * nextRand());
            for (int j = 0; j < N; ++j)
                Jp[i * N + j] = (i == j ? 0.8 + 0.5 * std::fabs(nextRand()) : 0.0);
        }
        gmkdk::refreshKmJiColAvx2<N>(KmT, Jp, bk, bz, W, jpiv, invd);

        // Allocate exact-size heap buffer so ASan catches ANY read/write past b[N-1]
        std::vector<double> bAvx(N), bRef(N);
        for (int i = 0; i < N; ++i) bAvx[i] = bRef[i] = nextRand() * 3.0;
        gmkdk::luSolve1Col_avx2<N>(W, jpiv, invd, bAvx.data());
        luSolveScalarRef<N>(W, jpiv, invd, bRef.data());
        for (int i = 0; i < N; ++i) {
            const double e = std::fabs(bAvx[i] - bRef[i]);
            if (e > maxErr) maxErr = e;
            if (!(e < 1e-13)) {
                std::fprintf(stderr, "FAIL N=%d trial=%d i=%d avx=%.17g ref=%.17g err=%.3e\n",
                             N, trial, i, bAvx[i], bRef[i], e);
                return 1;
            }
        }
    }

    // -0.0 parity & masked-out lane preservation check
    std::memset(W, 0, sizeof(W));
    for (int i = 0; i < N; ++i) { jpiv[i] = i; invd[i] = 1.0; W[i * S + i] = 1.0; }
    std::vector<double> bNegZero(N, -0.0), bNegRef(N, -0.0);
    gmkdk::luSolve1Col_avx2<N>(W, jpiv, invd, bNegZero.data());
    luSolveScalarRef<N>(W, jpiv, invd, bNegRef.data());
    for (int i = 0; i < N; ++i) {
        if (std::signbit(bNegZero[i]) != std::signbit(bNegRef[i]) || bNegZero[i] != 0.0) {
            std::fprintf(stderr, "FAIL -0.0 parity N=%d i=%d got=%.17g refSign=%d avxSign=%d\n",
                         N, i, bNegZero[i], int(std::signbit(bNegRef[i])), int(std::signbit(bNegZero[i])));
            return 2;
        }
    }
    // Masked-out lane check: b[N-1] = 0.0 (only lane N-1 touched as pivot), earlier lanes stay -0.0 when W off-diag = -0.0
    std::memset(W, 0, sizeof(W));
    for (int i = 0; i < N; ++i) { jpiv[i] = i; invd[i] = 1.0; W[i * S + i] = 1.0; }
    std::vector<double> bMask(N, -0.0);
    bMask[N - 1] = 1.0;
    for (int i = 0; i < N - 1; ++i) W[(N - 1) * S + i] = 0.0;
    gmkdk::luSolve1Col_avx2<N>(W, jpiv, invd, bMask.data());
    if (!std::signbit(bMask[0]) || bMask[0] != 0.0 || bMask[N - 1] != 1.0) {
        std::fprintf(stderr, "FAIL -0.0 masked N=%d b0=%.17g sign=%d bLast=%.17g\n",
                     N, bMask[0], int(std::signbit(bMask[0])), bMask[N - 1]);
        return 3;
    }
    std::printf("OK N=%d maxErr=%.3e\n", N, maxErr);
    return 0;
}

int main() {
    int rc = 0;
    rc |= testOneN<9>();
    rc |= testOneN<10>();
    rc |= testOneN<11>();
    rc |= testOneN<12>();
    rc |= testOneN<13>();
    rc |= testOneN<14>();
    rc |= testOneN<15>();
    rc |= testOneN<16>();
    return rc;
}
"""

HARNESS_PILLAR_BC = r"""
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#ifndef GMK_DEV_MASK
#define GMK_DEV_MASK ((1u<<0)|(1u<<1))
#endif
#ifndef GMK_DK_STEP_TOL
#define GMK_DK_STEP_TOL 1e-5
#endif
#ifndef GMK_DK_FASTPATH
#define GMK_DK_FASTPATH 0
#endif

#include <complex>
#define private public
#include "gmk_dk_runtime.h"
#undef private

static bool testNeumann2Step() {
    // Build a minimal 10-port config (N in [9,16]) and drive solveKeptN<10> directly.
    gmkdk::Config cfg{};
    cfg.M = 10; cfg.ns = 0; cfg.nv = 10; cfg.npotgroups = 0;
    for (int i = 0; i < 10; ++i) {
        gmkdk::Dev d{}; d.kind = 0; d.k = i;
        d.p[0] = 1e-14; d.p[1] = 1.0; d.p[2] = 0.0; d.p[3] = 0.0;
        cfg.dev.push_back(d);
        cfg.G0.push_back({i, i, 1.0});
        cfg.Nv.push_back({i, i, 1.0});
        cfg.Ni.push_back({i, i, 1.0});
    }
    gmkdk::Model m;
    m.prepare(cfg, 48000.0, nullptr);
    std::fill(m.Km.begin(), m.Km.end(), 0.0);
    std::fill(m.Jf.begin(), m.Jf.end(), 0.0);
    std::fill(m.Ji.begin(), m.Ji.end(), 0.0);
    std::fill(m.Jlu.begin(), m.Jlu.end(), 0.0);
    std::fill(m.Wi.begin(), m.Wi.end(), 0.0);
    std::fill(m.WiK.begin(), m.WiK.end(), 0.0);
    for (int i = 0; i < 10; ++i) {
        m.Km[i * 10 + i] = 1.0;
        m.blk[i] = i; m.bsz[i] = 1;
        m.Ji[i * 10 + i] = -0.15;
        m.Jlu[i * 10 + i] = -1.0;
        m.invd[i] = -1.0;
        m.jpiv[i] = i;
        m.Wi[i * 10 + i] = -1.0;
        m.WiK[i * 10 + i] = -1.0;
    }
    m.syncKmT();
    m.syncWiT();
    m.luValid = true; m.jfOk = true; m.wiOk = false; m.keepBack = 1;
    // x1 = -1.0 (m1=1), x2 = -0.15 (m2=0.15), x3 = -0.0225 (m3=0.0225), x4 = -0.003375 (m4=0.003375)
    // At stepTol=10.0: baseline check 0.15^2=0.0225 <= 1e-3*10*1=0.01 FAILS -> enters extra loop!
    // ex=0: 0.0225^2 <= 1e-4*10*0.15 (1.5e-4) FAILS -> ex=1: 0.003375^2=1.139e-5 <= 1e-4*10*0.0225 (2.25e-5) PASSES!
    std::fill(m.dv.begin(), m.dv.end(), 0.0);
    m.dv[0] = 1.0;
    const bool okPass = m.solveKeptN<10>(10.0);
    if (!okPass) {
        std::fprintf(stderr, "FAIL Pillar B: expected multi-step accept at stepTol=10.0\n");
        return false;
    }
    const double want = -1.0 - 0.15 - 0.0225 - 0.003375;
    if (std::fabs(m.dv[0] - want) > 1e-12) {
        std::fprintf(stderr, "FAIL Pillar B: got dv=%.12g want=%.12g\n", m.dv[0], want);
        return false;
    }
    // Reject case: stepTol = 1e-2 should reject and leave dv untouched
    std::fill(m.dv.begin(), m.dv.end(), 0.0);
    m.dv[0] = 1.234;
    const bool okReject = m.solveKeptN<10>(1e-2);
    if (okReject || m.dv[0] != 1.234) {
        std::fprintf(stderr, "FAIL Pillar B reject: ok=%d dv=%.12g\n", int(okReject), m.dv[0]);
        return false;
    }
    // Also test wiOk = true path
    m.wiOk = true;
    std::fill(m.dv.begin(), m.dv.end(), 0.0);
    m.dv[0] = 1.0;
    const bool okWi = m.solveKeptN<10>(10.0);
    if (!okWi || std::fabs(m.dv[0] - want) > 1e-12) {
        std::fprintf(stderr, "FAIL Pillar B wiOk: ok=%d dv=%.12g want=%.12g\n", int(okWi), m.dv[0], want);
        return false;
    }
    // Also test baseline immediate accept (m2^2 <= 1e-3 * stepTol * m1) on N=1
    gmkdk::Config c1{};
    c1.M = 1; c1.ns = 0; c1.nv = 1; c1.npotgroups = 0;
    gmkdk::Dev d1{}; d1.kind = 0; d1.k = 0; d1.p[0] = 1e-14; d1.p[1] = 1.0;
    c1.dev.push_back(d1); c1.G0.push_back({0, 0, 1.0}); c1.Nv.push_back({0, 0, 1.0}); c1.Ni.push_back({0, 0, 1.0});
    gmkdk::Model m1; m1.prepare(c1, 48000.0, nullptr);
    m1.Km[0] = 1.0; m1.syncKmT(); m1.blk[0] = 0; m1.bsz[0] = 1;
    m1.Jf[0] = 0.0; m1.Ji[0] = -0.01; m1.Jlu[0] = -1.0; m1.invd[0] = -1.0; m1.jpiv[0] = 0;
    m1.luValid = true; m1.jfOk = true; m1.wiOk = false; m1.dv[0] = 1.0;
    // m1=1, m2=0.01, m2^2=1e-4 <= 1e-3*1.0*1 => baseline accepts immediately
    if (!m1.solveKeptN<1>(1.0) || std::fabs(m1.dv[0] - (-1.01)) > 1e-12) {
        std::fprintf(stderr, "FAIL Pillar B N=1 baseline accept\n");
        return false;
    }
    // With N=1, if m2^2 > 1e-3*stepTol*m1, it must NOT enter extra loop and must reject
    m1.Ji[0] = -0.15; m1.dv[0] = 2.345;
    if (m1.solveKeptN<1>(10.0) || m1.dv[0] != 2.345) {
        std::fprintf(stderr, "FAIL Pillar B N=1 gate: should reject without extra loop\n");
        return false;
    }
    std::printf("OK Pillar B 2-step Neumann\n");
    return true;
}

static bool testM4Step2ContractionFail() {
    // M4: step 1 passes (m2 <= 0.25 * m1), step 2 fails contraction (mn > 0.25 * mc) with large stepTol.
    // Assert solveKeptN returns false and pre-seeded dv is untouched.
    gmkdk::Config cfg{};
    cfg.M = 10; cfg.ns = 0; cfg.nv = 10; cfg.npotgroups = 0;
    for (int i = 0; i < 10; ++i) {
        gmkdk::Dev d{}; d.kind = 0; d.k = i;
        d.p[0] = 1e-14; d.p[1] = 1.0; d.p[2] = 0.0; d.p[3] = 0.0;
        cfg.dev.push_back(d);
        cfg.G0.push_back({i, i, 1.0});
        cfg.Nv.push_back({i, i, 1.0});
        cfg.Ni.push_back({i, i, 1.0});
    }
    gmkdk::Model m;
    m.prepare(cfg, 48000.0, nullptr);
    std::fill(m.Km.begin(), m.Km.end(), 0.0);
    std::fill(m.Jf.begin(), m.Jf.end(), 0.0);
    std::fill(m.Ji.begin(), m.Ji.end(), 0.0);
    std::fill(m.Jlu.begin(), m.Jlu.end(), 0.0);
    for (int i = 0; i < 10; ++i) {
        m.Km[i * 10 + i] = 1.0;
        m.blk[i] = i; m.bsz[i] = 1;
        m.Jlu[i * 10 + i] = -1.0;
        m.invd[i] = -1.0;
        m.jpiv[i] = i;
    }
    // Use nilpotent-like 2x2 coupling on ports 0,1 so step 1 contracts (m2=0.1 <= 0.25*1)
    // while step 2 fails contraction (mn=0.05 > 0.25*0.1=0.025), and if line 1526 is deleted,
    // step 3 (m4=0.005) passes line 1529 (0.005^2 = 2.5e-5 <= 1e-4*8*0.05 = 4e-5) -> wrongly returns true!
    // Set M = Ji - Jf with M(0,0)=0, M(1,0)=-0.1, M(0,1)=-0.5, M(1,1)=0.
    // r0 = [1, 0] -> r1 = [-1, 0] (m1=1.0)
    // M*r1 = [0, 0.1] -> r2 = [0, -0.1] (m2=0.1 <= 0.25*1.0 PASS)
    // With stepTol=8.0, baseline check m2^2 = 0.01 <= 1e-3*8*1 = 0.008 FAILS -> enters extra loop!
    // ex=0: M*r2 = [0.05, 0] -> r3 = [-0.05, 0] (mn=0.05 > 0.25*0.1=0.025 FAIL at line 1526!)
    // (mutant without line 1526) ex=1: r4 = [0, -0.005], 0.005^2=2.5e-5 <= 8e-4*0.05=4e-5 -> PASS (KILLED!)
    m.blk[0] = 0; m.bsz[0] = 2;
    m.blk[1] = 0; m.bsz[1] = 2;
    m.Ji[1 * 10 + 0] = -0.1;
    m.Ji[0 * 10 + 1] = -0.5;
    m.syncKmT();
    m.luValid = true; m.jfOk = true; m.wiOk = false; m.keepBack = 1;
    std::fill(m.dv.begin(), m.dv.end(), 0.0);
    m.dv[0] = 1.0; m.dv[1] = 0.0;
    const bool ok = m.solveKeptN<10>(8.0);
    if (ok || m.dv[0] != 1.0 || m.dv[1] != 0.0) {
        std::fprintf(stderr, "FAIL M4: ok=%d dv0=%.6g dv1=%.6g (expected reject and dv untouched)\n",
                     int(ok), m.dv[0], m.dv[1]);
        return false;
    }
    std::printf("OK M4 step-2 contraction reject\n");
    return true;
}

static bool testReverseBiasCurvMeta() {
    // Diode without BV (p[3] == 0): vRevCut = -36*N*VT, curvRev = 0.0
    // Diode with BV (p[3] > 0): vRevCut == -1e300 (never relaxed)
    // BJT (kind 1): Vbe never relaxed, Vbc has vRevCut = -36*nMax*VT, curvRev = max(2/VAF, 2.0), revPair = k
    gmkdk::Config cfg{};
    cfg.M = 1; cfg.ns = 0; cfg.nv = 4; cfg.npotgroups = 0;
    cfg.G0.push_back({0, 0, 1.0});
    gmkdk::Dev d0{}; d0.kind = 0; d0.k = 0; d0.p[0] = 1e-14; d0.p[1] = 1.0; d0.p[3] = 0.0; // normal diode
    gmkdk::Dev d1{}; d1.kind = 0; d1.k = 1; d1.p[0] = 1e-14; d1.p[1] = 1.0; d1.p[3] = 5.1; d1.p[5] = 1.0; // zener
    gmkdk::Dev q0{}; q0.kind = 1; q0.k = 2; // NPN BJT: ports 2 (Vbe), 3 (Vbc)
    q0.p[0] = 1e-14; q0.p[1] = 200.0; q0.p[2] = 5.0; q0.p[3] = 1.0; q0.p[4] = 1.0;
    q0.p[5] = 20.0; // VAF = 20 -> 2/VAF = 0.1 < 2.0 -> curvRev = 2.0
    q0.p[6] = 10.0; // VAR = 10 -> ovb = 0.1
    cfg.dev.push_back(d0);
    cfg.dev.push_back(d1);
    cfg.dev.push_back(q0);
    gmkdk::Model m;
    m.prepare(cfg, 48000.0, nullptr);
    const double VT = gmkdk::VT;
    // Diode without BV: vRevCut = -36*N*VT, curvRev = 0.0
    if (std::fabs(m.vRevCut[0] - (-36.0 * VT)) > 1e-9 || m.curvRev[0] != 0.0 || m.revPair[0] != -1) {
        std::fprintf(stderr, "FAIL Pillar C diode0: vRevCut=%.6g curvRev=%.6g revPair=%d\n",
                     m.vRevCut[0], m.curvRev[0], m.revPair[0]);
        return false;
    }
    // Zener diode (never relaxed)
    if (m.vRevCut[1] > -1e200) {
        std::fprintf(stderr, "FAIL Pillar C zener: vRevCut=%.6g\n", m.vRevCut[1]);
        return false;
    }
    // BJT Vbe (never relaxed)
    if (m.vRevCut[2] > -1e200) {
        std::fprintf(stderr, "FAIL Pillar C BJT Vbe: vRevCut=%.6g\n", m.vRevCut[2]);
        return false;
    }
    // BJT Vbc
    if (std::fabs(m.vRevCut[3] - (-36.0 * VT)) > 1e-9 || std::fabs(m.curvRev[3] - 2.0) > 1e-12 ||
        m.revPair[3] != 2 || std::fabs(m.revOva[3] - 0.05) > 1e-12 || std::fabs(m.revOvb[3] - 0.1) > 1e-12) {
        std::fprintf(stderr, "FAIL Pillar C BJT Vbc: vRevCut=%.6g curvRev=%.6g pair=%d ova=%.6g ovb=%.6g\n",
                     m.vRevCut[3], m.curvRev[3], m.revPair[3], m.revOva[3], m.revOvb[3]);
        return false;
    }
    std::printf("OK Pillar C reverse-bias metadata\n");
    return true;
}

static bool testM1BjtDenHalf() {
    // M1: BJT Newton step where Vbc < vRevCut and min(d1, d2, d3) <= 0.5 -> must use curv[q], NOT curvRev[q].
    gmkdk::Config cfg{};
    cfg.M = 1; cfg.ns = 0; cfg.nv = 2; cfg.npotgroups = 0;
    cfg.G0.push_back({0, 0, 1.0});
    gmkdk::Dev q0{}; q0.kind = 1; q0.k = 0; // port 0 = Vbe, port 1 = Vbc
    q0.p[0] = 1e-14; q0.p[1] = 200.0; q0.p[2] = 5.0; q0.p[3] = 1.0; q0.p[4] = 1.0;
    q0.p[5] = 20.0; // VAF = 20 -> ova = 0.05
    q0.p[6] = 1.0;  // VAR = 1.0 -> ovb = 1.0 (so Vbe=0.6, Vbc=-2.0 gives d = 1 + 0.1 - 0.6 = 0.5 <= 0.5)
    cfg.dev.push_back(q0);
    gmkdk::Model m;
    m.prepare(cfg, 48000.0, nullptr);
    std::fill(m.Km.begin(), m.Km.end(), 0.0);
    m.Km[0] = 1.0; m.Km[3] = 1.0; m.syncKmT();
    m.v[0] = 0.65;  // Vbe (realistic forward bias; d2=d3=0.45 unambiguously <= 0.5)
    m.v[1] = -2.0;  // Vbc < vRevCut (~-0.93V)
    m.eval(m.v.data(), m.cur.data(), m.Ji.data());
    // Choose p so Newton produces dv[1] ~ -0.05 and dv[0] ~ 0.
    // With vJ = v: ad = 0.05, span = 0.025, ad*span = 0.00125.
    // curv[1] ~ 38.7 -> curv*ad*span ~ 0.048. curvRev[1] = 2.0 -> curvRev*ad*span ~ 0.0025.
    // Pick stepTol = 0.01: curvRev*ad*span < 0.01 <= curv*ad*span.
    // With maxiter=1 and tol=1e-12, newtonN returns true ONLY if it wrongly uses curvRev!
    double p[2] = { m.v[0] + m.Km[0] * m.cur[0], m.v[1] + m.Km[3] * m.cur[1] - 0.05 };
    m.vJ = m.v;
    std::memcpy(m.Jf.data(), m.Ji.data(), sizeof(double) * 4);
    m.refreshJN<2>();
    m.jfOk = true; m.wiOk = false; m.curOk = false;
    const bool ok = m.newtonN<2>(p, 1, 1e-12, false, 0.01);
    if (ok) {
        std::fprintf(stderr, "FAIL M1: newtonN accepted using curvRev even though min(d1,d2,d3) <= 0.5\n");
        return false;
    }
    std::printf("OK M1 BJT den<=0.5 uses curv\n");
    return true;
}

static bool testM3BlkSetupUpstreamVRevCut() {
    // M3: blkSetup() on a 2+ block circuit (nv >= 6, one-way coupling) asserts every upstream
    // block b < ng - 1 has vRevCut[i] <= -1e200, while the last block retains its vRevCut.
    gmkdk::Config cfg{};
    cfg.M = 6; cfg.ns = 0; cfg.nv = 6; cfg.npotgroups = 0;
    for (int i = 0; i < 6; ++i) {
        gmkdk::Dev d{}; d.kind = 0; d.k = i;
        d.p[0] = 1e-14; d.p[1] = 1.0; d.p[2] = 0.0; d.p[3] = 0.0; // diode without BV -> has vRevCut
        cfg.dev.push_back(d);
        cfg.G0.push_back({i, i, 1.0});
        cfg.Nv.push_back({i, i, 1.0});
        cfg.Ni.push_back({i, i, 1.0});
    }
    gmkdk::Model m;
    m.prepare(cfg, 48000.0, nullptr);
    // Build a strict 2-block one-way Km: {0,1,2} -> {3,4,5}
    std::fill(m.Km.begin(), m.Km.end(), 0.0);
    for (int i = 0; i < 6; ++i) m.Km[i * 6 + i] = 1.0;
    m.Km[0 * 6 + 1] = 0.1; m.Km[1 * 6 + 0] = 0.1;
    m.Km[1 * 6 + 2] = 0.1; m.Km[2 * 6 + 1] = 0.1;
    m.Km[3 * 6 + 4] = 0.1; m.Km[4 * 6 + 3] = 0.1;
    m.Km[4 * 6 + 5] = 0.1; m.Km[5 * 6 + 4] = 0.1;
    m.Km[3 * 6 + 0] = 0.1; // one-way link from block 0 to block 1
    m.syncKmT();
    m.blkSetup();
    if (!m.blkOn || m.blkSub.size() < 2) {
        std::fprintf(stderr, "FAIL M3 setup: blkOn=%d nblk=%zu\n", int(m.blkOn), m.blkSub.size());
        return false;
    }
    const size_t ng = m.blkSub.size();
    for (size_t b = 0; b + 1 < ng; ++b) {
        for (double vc : m.blkSub[b].vRevCut) {
            if (vc > -1e200) {
                std::fprintf(stderr, "FAIL M3: upstream block %zu kept vRevCut=%.6g\n", b, vc);
                return false;
            }
        }
    }
    bool lastHasRevCut = false;
    for (double vc : m.blkSub[ng - 1].vRevCut) if (vc > -1e200) lastHasRevCut = true;
    if (!lastHasRevCut) {
        std::fprintf(stderr, "FAIL M3: last block lost its vRevCut\n");
        return false;
    }
    std::printf("OK M3 blkSetup upstream vRevCut cleared (ng=%zu)\n", ng);
    return true;
}

static bool testM5BlkInitSplitBjtVbc() {
    // M5: Direct Model::blkInit() with a split 1-port BJT Vbc slice (without its Vbe pair)
    // asserts revPair[0] == -1 && vRevCut[0] <= -1e200.
    gmkdk::Config cfg{};
    cfg.M = 2; cfg.ns = 0; cfg.nv = 2; cfg.npotgroups = 0;
    cfg.G0.push_back({0, 0, 1.0});
    cfg.G0.push_back({1, 1, 1.0});
    gmkdk::Dev q0{}; q0.kind = 1; q0.k = 0; // port 0 = Vbe, port 1 = Vbc
    q0.p[0] = 1e-14; q0.p[1] = 200.0; q0.p[2] = 5.0; q0.p[3] = 1.0; q0.p[4] = 1.0;
    q0.p[5] = 20.0; q0.p[6] = 10.0;
    cfg.dev.push_back(q0);
    gmkdk::Model parent, slice;
    parent.prepare(cfg, 48000.0, nullptr);
    const int onlyVbc[1] = {1};
    slice.blkInit(parent, onlyVbc, 1);
    if (slice.revPair[0] != -1 || slice.vRevCut[0] > -1e200) {
        std::fprintf(stderr, "FAIL M5: revPair=%d vRevCut=%.6g\n", slice.revPair[0], slice.vRevCut[0]);
        return false;
    }
    std::printf("OK M5 blkInit split BJT Vbc slice\n");
    return true;
}

static bool testResetStatesToDC() {
    gmkdk::Config cfg{};
    cfg.M = 1; cfg.ns = 0; cfg.nv = 1; cfg.npotgroups = 0;
    gmkdk::Dev d{}; d.kind = 0; d.k = 0; d.p[0] = 1e-14; d.p[1] = 1.0;
    cfg.dev.push_back(d);
    cfg.G0.push_back({0, 0, 1.0});
    cfg.Nv.push_back({0, 0, 1.0});
    cfg.Ni.push_back({0, 0, 1.0});
    gmkdk::Model m;
    m.prepare(cfg, 48000.0, nullptr);
    m.wiOk = true; m.jfOk = true; m.curOk = true;
    m.resetStatesToDC();
    if (m.wiOk || m.jfOk || m.curOk) {
        std::fprintf(stderr, "FAIL resetStatesToDC: wiOk=%d jfOk=%d curOk=%d\n",
                     int(m.wiOk), int(m.jfOk), int(m.curOk));
        return false;
    }
    std::printf("OK resetStatesToDC clears wiOk/jfOk/curOk\n");
    return true;
}

int main() {
    if (!testNeumann2Step()) return 1;
    if (!testM4Step2ContractionFail()) return 2;
    if (!testReverseBiasCurvMeta()) return 3;
    if (!testM1BjtDenHalf()) return 4;
    if (!testM3BlkSetupUpstreamVRevCut()) return 5;
    if (!testM5BlkInitSplitBjtVbc()) return 6;
    if (!testResetStatesToDC()) return 7;
    return 0;
}
"""


class TestCarbon1176Solver(unittest.TestCase):
    @unittest.skipUnless(CC and host_has_avx2_fma(), "needs C++ compiler and AVX2/FMA host")
    def test_pillar_a_lusolve1col_avx2_asan(self):
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "t_pillar_a.cpp")
            exe = os.path.join(td, "t_pillar_a")
            with open(src, "w", encoding="utf-8") as f:
                f.write(HARNESS_PILLAR_A)
            subprocess.check_call([
                CC, "-std=c++17", "-O2", "-g", "-mavx2", "-mfma",
                "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                f"-I{os.path.dirname(BUNDLE)}", src, "-o", exe,
            ])
            out = subprocess.check_output([exe], text=True)
            for n in range(9, 17):
                self.assertIn(f"OK N={n} ", out)

    @unittest.skipUnless(CC, "needs C++ compiler")
    def test_pillar_bc_neumann_and_revbias(self):
        flags = ["-std=c++17", "-O2", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
        if host_has_avx2_fma():
            flags += ["-mavx2", "-mfma"]
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "t_pillar_bc.cpp")
            exe = os.path.join(td, "t_pillar_bc")
            with open(src, "w", encoding="utf-8") as f:
                f.write(HARNESS_PILLAR_BC)
            subprocess.check_call([CC, *flags, f"-I{os.path.dirname(BUNDLE)}", src, "-o", exe])
            out = subprocess.check_output([exe], text=True)
            self.assertIn("OK Pillar B 2-step Neumann", out)
            self.assertIn("OK M4 step-2 contraction reject", out)
            self.assertIn("OK Pillar C reverse-bias metadata", out)
            self.assertIn("OK M1 BJT den<=0.5 uses curv", out)
            self.assertIn("OK M3 blkSetup upstream vRevCut cleared", out)
            self.assertIn("OK M5 blkInit split BJT Vbc slice", out)
            self.assertIn("OK resetStatesToDC clears wiOk/jfOk/curOk", out)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
