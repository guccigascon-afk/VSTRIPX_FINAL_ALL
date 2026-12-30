#!/usr/bin/env python3
"""Pure unittest TDD suite for Wave 3 C++ runtime (dk_rt/*.h, gmk_dk_runtime.h, PluginProcessor.cpp).

Covers:
  - GMK_DEV_MASK == 0x1FFFu and global VT untouched
  - MOSFET kind == 11 (NMOS / PMOS): cutoff, triode, saturation, vds < 0 symmetry + body diode,
    analytical Jacobian vs central finite difference, safe pnjlim limit(), end-to-end MNA & stereo
  - Vari-Mu guard in evalTubesIL (d.p[10] > 0 && d.p[11] > 0)
  - OPTO VTL5C2 dual-tau (p[11..14]): single-tau bit-identical compat, dc(), swapDynWithDc(),
    runtime envelope update, resetStatesToDC(), InnerSteps memory2 rewind on NaN
  - Config::hasEc / bEc & Model::setEc(double): linear nv==0, nonlinear nv>0 with pots (SMW skipped),
    resetStatesToDC(), processStereo() fallback, subStages forwarding
  - PluginProcessor.cpp GMK_DK_BRIDGE && !GMK_DK_BRIDGE_SC guards
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
REPO = os.path.dirname(KIT)
TMPL = os.path.join(KIT, 'templates')
DK_RT = os.path.join(TMPL, 'dk_rt')
PREAMBLE = os.path.join(DK_RT, '01_preamble_simd.h')
PLUGIN_PROC = os.path.join(REPO, 'VDL_COMP_DSP_Base_1_0_4', 'source', 'PluginProcessor.cpp')

CPP_HARNESS = r'''
// Pre-include standard & SIMD headers before temporarily exposing Model/InnerSteps internals
// for whitebox Jacobian, evalTubesIL, swapDynWithDc, and memory2 verification.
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
#elif (defined(__GNUC__) || defined(__clang__)) && defined(__x86_64__)
#include <immintrin.h>
#elif defined(__aarch64__) || defined(_M_ARM64)
#include <arm_neon.h>
#endif

#define private public
#include "gmk_dk_runtime.h"
#undef private

static int g_fails = 0;
static void check(bool cond, const char* msg) {
    if (!cond) {
        std::fprintf(stderr, "FAIL: %s\n", msg);
        ++g_fails;
    }
}
static bool nearAbs(double a, double b, double tol) { return std::fabs(a - b) <= tol; }
static bool nearRel(double a, double b, double rtol, double atol = 1e-12) {
    return std::fabs(a - b) <= atol + rtol * std::max(std::fabs(a), std::fabs(b));
}

// Helper: build a 1-device MOSFET Config (common-source with RD, optional RS, or direct VDS/VGS test).
static gmkdk::Config makeMosfetCfg(const char* name, double kp, double vto, double lam,
                                   double is_bd, double n_bd, double pol,
                                   double rd = 1000.0, double vdd = 5.0) {
    // Nodes: 0=D, 1=G, 2=S (grounded via tiny resistor 1e-3 or node 2=ground -> use M=2: 0=D, 1=G, S=GND)
    // Port 0: v0 = pol * (v_D - 0), Port 1: v1 = pol * (v_G - 0)
    // Output: node 0 (D)
    gmkdk::Config cfg{};
    cfg.name = name;
    cfg.M = 2;
    cfg.ns = 0;
    cfg.nv = 2;
    const double gd = 1.0 / rd;
    const double gg = 1.0 / 1000.0;
    cfg.G0 = {
        {0, 0, gd},
        {1, 1, gg},
    };
    cfg.Nv = {
        {0, 0, pol},
        {1, 1, pol},
    };
    cfg.Ni = {
        {0, 0, pol},
        {1, 1, pol},
    };
    cfg.bu = {{1, 0, gg}};               // input drives gate via 1k
    cfg.bdc = {{0, 0, vdd * gd}};        // drain supply via RD
    cfg.d = {{0, 0, 1.0}};               // measure drain voltage
    gmkdk::Dev dev{};
    dev.kind = 11;
    dev.k = 0;
    dev.p[0] = kp;
    dev.p[1] = vto;
    dev.p[2] = lam;
    dev.p[3] = is_bd;
    dev.p[4] = n_bd;
    cfg.dev = {dev};
    cfg.npotgroups = 0;
    return cfg;
}

static void testMaskAndVT() {
    check(GMK_DEV_MASK == 0x1FFFu, "GMK_DEV_MASK must be 0x1FFFu");
    constexpr double expectedVT = 1.38064852e-23 / 1.6021766208e-19 * 300.15;
    check(gmkdk::VT == expectedVT, "global VT must remain unchanged");
}

static void checkMosfetPoint(gmkdk::Model& m, double vds, double vgs,
                             double exp_id, const char* label) {
    double vv[2] = {vds, vgs};
    double i0[2] = {}, J[4] = {};
    m.eval(vv, i0, J);
    check(std::isfinite(i0[0]) && std::isfinite(i0[1]), label);
    check(std::isfinite(J[0]) && std::isfinite(J[1]) && std::isfinite(J[2]) && std::isfinite(J[3]), label);
    if (!nearRel(i0[0], exp_id, 1e-10, 1e-11)) {
        std::fprintf(stderr, "  %s id mismatch: got %.12g exp %.12g\n", label, i0[0], exp_id);
        ++g_fails;
    }
    const double h = 1e-6;
    for (int col = 0; col < 2; ++col) {
        double vp[2] = {vds, vgs}, vm[2] = {vds, vgs};
        vp[col] += h; vm[col] -= h;
        double ip[2] = {}, im[2] = {};
        m.eval(vp, ip, nullptr);
        m.eval(vm, im, nullptr);
        for (int row = 0; row < 2; ++row) {
            const double fd = (ip[row] - im[row]) / (2.0 * h);
            const double an = J[row * 2 + col];
            if (!nearRel(an, fd, 1e-5, 1e-9)) {
                std::fprintf(stderr, "  %s J[%d,%d] mismatch: an=%.12g fd=%.12g\n", label, row, col, an, fd);
                ++g_fails;
            }
        }
    }
}

static void testMosfet() {
    const double kp = 2e-3, vto = 1.0, lam = 0.02, is_bd = 1e-14, n_bd = 1.0;
    const double g = gmkdk::GMIN_DEV;

    // 1. Channel-only (IS_BD = 0): cutoff, triode, saturation, boundary, reverse mode
    auto cNoBd = makeMosfetCfg("mos_nobd", kp, vto, lam, 0.0, 1.0, 1.0);
    gmkdk::Model m;
    m.prepare(cNoBd, 48000.0, nullptr);
    check(m.bsz[0] == 2 && m.bsz[1] == 2 && m.blk[0] == 0 && m.blk[1] == 0, "kind 11 bsz=2 blk");

    checkMosfetPoint(m, 5.0, 0.5, g * 5.0, "cutoff");
    {
        double vds = 1.0, vgs = 3.0, vgst = vgs - vto;
        double exp_id = kp * (vgst - 0.5 * vds) * vds * (1.0 + lam * vds) + g * vds;
        checkMosfetPoint(m, vds, vgs, exp_id, "triode");
    }
    {
        double vds = 5.0, vgs = 3.0, vgst = vgs - vto;
        double exp_id = 0.5 * kp * vgst * vgst * (1.0 + lam * vds) + g * vds;
        checkMosfetPoint(m, vds, vgs, exp_id, "saturation");
    }
    {
        // Pinch-off continuity vds = vgst = 2.0
        double iL[2] = {}, iR[2] = {}, JL[4] = {}, JR[4] = {};
        double vL[2] = {2.0 - 1e-7, 3.0}, vR[2] = {2.0 + 1e-7, 3.0};
        m.eval(vL, iL, JL); m.eval(vR, iR, JR);
        check(nearRel(iL[0], iR[0], 1e-5, 1e-9), "pinch-off id continuous");
        check(nearRel(JL[0], JR[0], 1e-4, 1e-8), "pinch-off gds continuous");
        check(nearRel(JL[1], JR[1], 1e-4, 1e-8), "pinch-off gm continuous");
    }
    {
        // vds = 0 continuity
        double iL[2] = {}, iR[2] = {}, JL[4] = {}, JR[4] = {};
        double vL[2] = {-1e-7, 3.0}, vR[2] = {+1e-7, 3.0};
        m.eval(vL, iL, JL); m.eval(vR, iR, JR);
        check(nearAbs(iL[0], iR[0], 1e-8), "vds=0 id continuous");
        check(nearRel(JL[0], JR[0], 1e-4, 1e-8), "vds=0 gds continuous");
        check(nearAbs(JL[1], JR[1], 1e-5), "vds=0 gm continuous");
    }
    {
        // Reverse triode (vds = -1.0, vgs = 1.0 => va = 1.0, vgd = 2.0, vgdt = 1.0)
        double vds = -1.0, vgs = 1.0, va = 1.0, vgdt = (vgs - vds) - vto;
        double exp_id = -kp * (vgdt - 0.5 * va) * va * (1.0 + lam * va) + g * vds;
        checkMosfetPoint(m, vds, vgs, exp_id, "reverse_triode");
    }
    {
        // Reverse saturation (vds = -3.0, vgs = 0.0 => va = 3.0, vgd = 3.0, vgdt = 2.0)
        double vds = -3.0, vgs = 0.0, va = 3.0, vgdt = (vgs - vds) - vto;
        double exp_id = -0.5 * kp * vgdt * vgdt * (1.0 + lam * va) + g * vds;
        checkMosfetPoint(m, vds, vgs, exp_id, "reverse_saturation");
    }
    {
        // limit() with IS_BD == 0 must not clamp
        double vn[2] = {-10.0, 2.0}, vo[2] = {0.0, 2.0};
        bool hit = m.limit(vn, vo);
        check(!hit && vn[0] == -10.0, "limit() with IS_BD==0 no clamp");
    }

    // 2. With body diode (IS_BD = 1e-14, N_BD = 1.0)
    auto cBd = makeMosfetCfg("mos_bd", kp, vto, lam, is_bd, n_bd, 1.0);
    gmkdk::Model mb;
    mb.prepare(cBd, 48000.0, nullptr);
    check(mb.vcrit[0] > 0.0, "kind 11 vcrit set when IS_BD > 0");
    {
        // Forward mode: body diode reverse-biased (+IS_BD leakage)
        double vds = 5.0, vgs = 3.0, vgst = 2.0;
        double exp_id = 0.5 * kp * vgst * vgst * (1.0 + lam * vds) + is_bd + g * vds;
        checkMosfetPoint(mb, vds, vgs, exp_id, "bd_forward_sat");
    }
    {
        // Negative vds: body diode forward biased (S -> D), negative i_D
        double vds = -0.7, vgs = 0.0; // vgd = 0.7 < vto => channel off, diode on!
        double exp_bd = -is_bd * (std::exp(-vds / (n_bd * gmkdk::VT)) - 1.0) + g * vds;
        check(exp_bd < -1e-4, "body diode conducts significantly at vds=-0.7");
        checkMosfetPoint(mb, vds, vgs, exp_bd, "bd_reverse_conduct");
    }
    {
        // Default N_BD = 0.0 behaves identically to N_BD = 1.0
        auto cDefN = makeMosfetCfg("mos_bd_defn", kp, vto, lam, is_bd, 0.0, 1.0);
        gmkdk::Model md;
        md.prepare(cDefN, 48000.0, nullptr);
        double vv[2] = {-0.65, 0.0}, i1[2] = {}, i2[2] = {};
        mb.eval(vv, i1, nullptr); md.eval(vv, i2, nullptr);
        check(nearRel(i1[0], i2[0], 1e-12, 1e-15), "N_BD==0 defaults to 1.0");
    }
    {
        // limit() with IS_BD > 0 clamps huge negative vds step
        double vn[2] = {-10.0, 0.0}, vo[2] = {0.0, 0.0};
        bool hit = mb.limit(vn, vo);
        check(hit && vn[0] > -1.0 && vn[0] < 0.0, "limit() clamps large negative vds for body diode");
    }

    // 3. End-to-end MNA NMOS & PMOS + stereo parity
    {
        gmkdk::Model nmosL, nmosR, nmosMono;
        nmosL.prepare(cBd, 48000.0, nullptr);
        nmosR.prepare(cBd, 48000.0, nullptr);
        nmosMono.prepare(cBd, 48000.0, nullptr);
        check(nmosL.dcok, "NMOS dcok");
        // At u=3.0V (Vgs=3V), RD=1k, VDD=5V: expect triode/sat intersection:
        // Try analytical check: at Vd=Vds, (5-Vd)/1000 = id(Vd, 3)
        double y = 0.0;
        for (int n = 0; n < 8; ++n) y = nmosL.process(3.0);
        check(nmosL.fails == 0 && y > 0.0 && y < 5.0, "NMOS steady-state drain voltage in (0, 5)");
        double vv[2] = {y, 3.0}, iv[2] = {};
        nmosL.eval(vv, iv, nullptr);
        check(nearAbs((5.0 - y) / 1000.0, iv[0], 1e-7), "NMOS KCL exact at u=3.0V");

        // Stereo parity
        nmosL.resetStatesToDC();
        double yL = 0.0, yR = 0.0;
        nmosL.processStereo(nmosR, 2.5, 4.0, yL, yR);
        double yM = nmosMono.process(2.5);
        check(nearAbs(yL, yM, 1e-12), "NMOS processStereo matches mono");
    }
    {
        // PMOS: pol = -1, VDD = -5V, input u = -3V (so v_DS = -(v_D) > 0, v_GS = -(v_G) = 3V > vto)
        auto cPmos = makeMosfetCfg("pmos", kp, vto, lam, is_bd, n_bd, -1.0, 1000.0, -5.0);
        gmkdk::Model pmos;
        pmos.prepare(cPmos, 48000.0, nullptr);
        check(pmos.dcok, "PMOS dcok");
        double y = 0.0;
        for (int n = 0; n < 8; ++n) y = pmos.process(-3.0);
        check(pmos.fails == 0 && y < 0.0 && y > -5.0, "PMOS steady-state drain voltage in (-5, 0)");
        // Reverse bias drain with positive supply in bdc -> PMOS body diode clamps node 0 near +0.6..+0.9V
        auto cPmosBd = makeMosfetCfg("pmos_bd", kp, vto, lam, is_bd, n_bd, -1.0, 100.0, +5.0);
        gmkdk::Model pmosBd;
        pmosBd.prepare(cPmosBd, 48000.0, nullptr);
        check(pmosBd.dcok && pmosBd.fails == 0, "PMOS body-diode dcok");
        double yBd = pmosBd.process(0.0);
        check(yBd > 0.3 && yBd < 1.2, "PMOS body diode clamps reverse drain");
    }
}

static void testVarimuEvalTubesILGuard() {
    gmkdk::Config cfg{};
    cfg.name = "triode_varimu";
    cfg.M = 2;
    cfg.ns = 0;
    cfg.nv = 2;
    cfg.G0 = {{0, 0, 1e-4}, {1, 1, 1e-6}};
    cfg.Nv = {{0, 0, 1.0}, {1, 1, 1.0}};
    cfg.Ni = {{0, 0, 1.0}, {1, 1, 1.0}};
    cfg.bu = {{1, 0, 1e-6}};
    cfg.bdc = {{0, 0, 200.0 * 1e-4}};
    cfg.d = {{0, 0, 1.0}};
    gmkdk::Dev d{};
    d.kind = 4;
    d.k = 0;
    // Standard 12AX7-like Koren params
    d.p[0] = 100.0; d.p[1] = 1.4; d.p[2] = 1060.0; d.p[3] = 600.0; d.p[4] = 300.0;
    d.p[5] = 0.0; d.p[6] = 1.0; d.p[7] = 0.0; d.p[8] = 0.0; d.p[9] = 0.0;
    d.p[10] = 0.0; d.p[11] = 0.0;
    cfg.dev = {d};
    cfg.npotgroups = 0;

    gmkdk::Model m;
    m.prepare(cfg, 48000.0, nullptr);
    double vv[2] = {150.0, -1.5}, io[2] = {};
    check(m.evalTubesIL(vv, io, nullptr) == true, "standard triode uses evalTubesIL");

    m.dev[0].p[10] = 0.5; m.dev[0].p[11] = 0.0;
    check(m.evalTubesIL(vv, io, nullptr) == true, "only p[10]>0 still uses evalTubesIL");

    m.dev[0].p[10] = 0.5; m.dev[0].p[11] = 2.0;
    check(m.evalTubesIL(vv, io, nullptr) == false, "vari-mu p[10]>0 && p[11]>0 bypasses evalTubesIL");
}

static gmkdk::Config makeOptoCfg(const char* name, double tauA1, double tauR1,
                                 double tauA2, double tauR2, double w2) {
    // Nodes: 0=LED (driven by input via 1k), 1=OUT (10k from 1.0V bias to OUT, LDR from OUT to GND)
    gmkdk::Config cfg{};
    cfg.name = name;
    cfg.M = 2;
    cfg.ns = 0;
    cfg.nv = 2;
    cfg.G0 = {{0, 0, 1e-3}, {1, 1, 1e-4}};
    cfg.Nv = {{0, 0, 1.0}, {1, 1, 1.0}};
    cfg.Ni = {{0, 0, 1.0}, {1, 1, 1.0}};
    cfg.bu = {{0, 0, 1e-3}};
    cfg.bdc = {{1, 0, 1e-4}};
    cfg.d = {{1, 0, 1.0}};
    gmkdk::Dev d{};
    d.kind = 6;
    d.k = 0;
    d.p[0] = 1e-12;   // IS_LED
    d.p[1] = 2.0;     // N_LED
    d.p[2] = 0.0;     // R_LED (already external)
    d.p[3] = 0.01;    // I_REF
    d.p[4] = 1e6;     // R_DARK
    d.p[5] = 200.0;   // R_ON
    d.p[6] = 1.0;     // GAMMA
    d.p[7] = tauA1;   // TAU_A
    d.p[8] = tauR1;   // TAU_R
    d.p[9] = 0.0;     // R_MIN
    d.p[10] = 0.0;    // U_CELL
    d.p[11] = tauA2;  // TAU_A2
    d.p[12] = tauR2;  // TAU_R2
    d.p[13] = w2;     // W2
    d.p[14] = 0.0;    // U_CELL2
    cfg.dev = {d};
    cfg.npotgroups = 0;
    return cfg;
}

static void testOptoDualTau() {
    const double fs = 48000.0;
    // 1. Single-tau backward compat (w2 == 0.0 bit-identical regardless of tauA2/tauR2)
    auto cRef = makeOptoCfg("opto_ref", 0.002, 0.020, 0.0, 0.0, 0.0);
    auto cDis = makeOptoCfg("opto_dis", 0.002, 0.020, 0.050, 0.500, 0.0);
    gmkdk::Model mRef, mDis;
    mRef.prepare(cRef, fs, nullptr);
    mDis.prepare(cDis, fs, nullptr);
    check(gmkdk::InnerSteps::memory2(mDis.dev[0]) == nullptr, "memory2 null when W2==0");
    bool bitEq = true;
    for (int n = 0; n < 400; ++n) {
        double u = (n < 200) ? 5.0 : 0.0;
        double y1 = mRef.process(u), y2 = mDis.process(u);
        if (std::memcmp(&y1, &y2, sizeof(double)) != 0) bitEq = false;
    }
    check(bitEq, "OPTO W2==0 bit-identical to single-tau");

    // 2. Dual-tau active: dc(), swapDynWithDc(), envelope progression, u_eff, resetStatesToDC()
    auto cDual = makeOptoCfg("opto_dual", 0.002, 0.020, 0.050, 0.500, 0.4);
    cDual.bdc = {{0, 0, 2e-3}, {1, 0, 1e-4}}; // nonzero DC LED current so dc() must settle both U_CELL and U_CELL2!
    gmkdk::Model mDual;
    mDual.prepare(cDual, fs, nullptr);
    check(mDual.dcok, "OPTO dual-tau dcok");
    check(gmkdk::InnerSteps::memory2(mDual.dev[0]) == &mDual.dev[0].p[14], "memory2 points to p[14]");
    check(mDual.dev[0].p[10] > 1e-4, "OPTO dc() settled p[10]");
    check(nearAbs(mDual.dev[0].p[10], mDual.dev[0].p[14], 1e-12), "OPTO dc() settled p[14] == p[10]");
    const double udc0 = mDual.devdc[0].p[10];
    const double udc2 = mDual.devdc[0].p[14];

    // Step LED up hard: p[10] advances fast (2 ms), p[14] advances slow (50 ms)
    for (int n = 0; n < 240; ++n) (void)mDual.process(8.0); // 5 ms
    const double u1 = mDual.dev[0].p[10], u2 = mDual.dev[0].p[14];
    check(u1 > udc0 * 1.5, "OPTO p[10] moved fast on attack");
    check(u2 > udc2 && u2 < u1, "OPTO p[14] moved slower than p[10]");

    // Verify evalDev uses u_eff = (1 - w2) * p[10] + w2 * p[14]
    {
        double vv[2] = {0.5, 0.8}, iv[2] = {};
        mDual.eval(vv, iv, nullptr);
        const double u_eff = (1.0 - 0.4) * u1 + 0.4 * u2;
        const double xc = u_eff / 0.01;
        const double exp_gldr = 1.0 / 1e6 + xc / 200.0;
        check(nearRel(iv[1], exp_gldr * vv[1], 1e-12, 1e-15), "OPTO evalDev uses u_eff");
    }

    // swapDynWithDc swaps both p[10] and p[14]
    mDual.swapDynWithDc();
    check(nearAbs(mDual.dev[0].p[10], udc0, 1e-15) && nearAbs(mDual.dev[0].p[14], udc2, 1e-15), "swapDynWithDc swaps into dc");
    check(nearAbs(mDual.devdc[0].p[10], u1, 1e-15) && nearAbs(mDual.devdc[0].p[14], u2, 1e-15), "swapDynWithDc saves dyn");
    mDual.swapDynWithDc();
    check(nearAbs(mDual.dev[0].p[10], u1, 1e-15) && nearAbs(mDual.dev[0].p[14], u2, 1e-15), "swapDynWithDc restores dyn");

    // resetStatesToDC restores both
    mDual.resetStatesToDC();
    check(nearAbs(mDual.dev[0].p[10], udc0, 1e-15) && nearAbs(mDual.dev[0].p[14], udc2, 1e-15), "resetStatesToDC restores p[10] and p[14]");

    // 3. InnerSteps dual-tau timing + NaN rewind on p[14]
    auto cStep = makeOptoCfg("opto_step", 0.0005, 0.002, 0.005, 0.015, 0.5);
    gmkdk::Model mp; mp.prepare(cStep, fs * 4, nullptr);
    gmkdk::InnerSteps mi; mi.steps = 3; mi.prepare(cStep, fs * 4, nullptr);
    const int L = mi.latency();
    constexpr int NS = 4000;
    std::vector<double> yp(NS), yi(NS);
    for (int n = 0; n < NS; ++n) {
        double u = (n < 1500) ? 8.0 : 0.5;
        yp[n] = mp.process(u);
        yi[n] = mi.process(u);
    }
    double maxErr = 0.0;
    for (int n = 0; n + L < NS; ++n) {
        if (n >= 200 && (n < 1450 || n > 1800)) maxErr = std::max(maxErr, std::fabs(yi[n + L] - yp[n]));
    }
    check(maxErr < 0.01, "InnerSteps dual-tau matches plain Model attack/release");
    // Verify p[14] rewind on NaN: run 1 NaN sample after advancing
    const double before14 = mi.model.dev[0].p[14];
    (void)mi.process(std::numeric_limits<double>::quiet_NaN());
    const double after14 = mi.model.dev[0].p[14];
    check(std::isfinite(after14) && std::fabs(after14 - before14) < 1e-6, "InnerSteps rewinds/keeps p[14] finite on NaN");
}

static void testEcAndSetEc() {
    // 1. Linear circuit (nv == 0): R1=1k from in->out, R2=1k from out->gnd, bEc injects 1mA*ec into out
    gmkdk::Config cLin{};
    cLin.name = "ec_lin";
    cLin.M = 1; cLin.ns = 1; cLin.nv = 0;
    cLin.G0 = {{0, 0, 2e-3}};
    cLin.U = {{0, 0, 0.0}}; // unused 0
    cLin.Q = {{0, 0, 0.0}};
    cLin.bu = {{0, 0, 1e-3}};
    cLin.bdc = {{0, 0, 0.0}};
    cLin.d = {{0, 0, 1.0}};
    cLin.npotgroups = 0;
    cLin.hasEc = true;
    cLin.bEc = {{0, 0, 1e-3}}; // +1 mA per V of ec -> +0.5 V at node 0

    gmkdk::Model mL, mR, mMonoL, mMonoR;
    mL.prepare(cLin, 48000.0, nullptr);
    mR.prepare(cLin, 48000.0, nullptr);
    mMonoL.prepare(cLin, 48000.0, nullptr);
    mMonoR.prepare(cLin, 48000.0, nullptr);
    mL.setEc(2.0);
    double y0 = mL.process(1.0); // (1e-3*1 + 1e-3*2) / 2e-3 = 1.5 V
    check(nearAbs(y0, 1.5, 1e-12), "linear nv==0 setEc exact");
    mL.resetStatesToDC();
    check(mL.ecVal == 0.0, "resetStatesToDC zeroes ecVal");
    double yReset = mL.process(1.0);
    check(nearAbs(yReset, 0.5, 1e-12), "linear after resetStatesToDC ec==0");

    // processStereo with different ec on L and R
    mL.setEc(3.0); mR.setEc(-1.0);
    mMonoL.setEc(3.0); mMonoR.setEc(-1.0);
    double yL = 0.0, yR = 0.0;
    mL.processStereo(mR, 1.0, 1.0, yL, yR);
    check(nearAbs(yL, mMonoL.process(1.0), 1e-12) && nearAbs(yR, mMonoR.process(1.0), 1e-12),
          "linear processStereo fallback honors independent L/R ecVal");

    // 2. Nonlinear circuit (nv == 1 diode + 1 pot group): compare bEc*ec against equivalent bdc
    gmkdk::Config cNl{};
    cNl.name = "ec_nl";
    cNl.M = 1; cNl.ns = 0; cNl.nv = 1;
    cNl.G0 = {{0, 0, 1e-3}};
    cNl.Nv = {{0, 0, 1.0}};
    cNl.Ni = {{0, 0, 1.0}};
    cNl.bu = {{0, 0, 1e-3}};
    cNl.bdc = {{0, 0, 0.0}};
    cNl.d = {{0, 0, 1.0}};
    gmkdk::Dev dd{}; dd.kind = 0; dd.k = 0; dd.p[0] = 1e-14; dd.p[1] = 1.0; dd.p[2] = 0.0;
    cNl.dev = {dd};
    cNl.pots = {{0, -1, 10000.0, 0, 0}}; // Rpot = 10k * pos
    cNl.npotgroups = 1;
    cNl.pot0 = {0.5};
    cNl.hasEc = true;
    cNl.bEc = {{0, 0, 1e-3}};

    gmkdk::Model nL, nR, nRef;
    nL.prepare(cNl, 48000.0, nullptr);
    nR.prepare(cNl, 48000.0, nullptr);
    check(!nL.linAllowed, "hasEc forces linAllowed=false");
    check(nL.nAnchors == 0, "hasEc skips SMW anchor caching");
    nL.setEc(1.5);
    double yNl = nL.process(0.5); // total injected = 2e-3 A

    auto cRef = cNl;
    cRef.hasEc = false; cRef.bEc.clear();
    cRef.bdc = {{0, 0, 1.5e-3}};
    nRef.prepare(cRef, 48000.0, nullptr);
    double yRef = nRef.process(0.5);
    check(nearAbs(nL.Pec[0] * 1.5, nRef.Pdc[0], 1e-12) && nearAbs(nL.Dec * 1.5, nRef.Ddc, 1e-12),
          "nonlinear Pec/Dec matrix exact vs bdc");
    check(nearAbs(yNl, yRef, 1e-6), "nonlinear setEc matches equivalent bdc (within kStepTol)");
    // Second sample starts near the solution: matches to Newton tol (< 1e-10)
    check(nearAbs(nL.process(0.5), nRef.process(0.5), 1e-10), "nonlinear setEc steady-state matches bdc to 1e-10");

    // Moving pot with setPots(x, true) rebuilds preserving Pec/Dec/Sec
    double pNew[1] = {0.2};
    nL.setPots(pNew, true);
    nRef.setPots(pNew, true);
    nL.setEc(1.5);
    check(nearAbs(nL.Pec[0] * 1.5, nRef.Pdc[0], 1e-12) && nearAbs(nL.Dec * 1.5, nRef.Ddc, 1e-12),
          "nonlinear setPots rebuild preserves Pec/Dec exactly");
    check(nearAbs(nL.process(0.5), nRef.process(0.5), 1e-6), "nonlinear setPots rebuild preserves bEc (within kStepTol)");
    check(nearAbs(nL.process(0.5), nRef.process(0.5), 1e-10), "nonlinear setPots rebuild steady-state matches bdc to 1e-10");

    // Stereo fallback with different ecVal
    nL.setEc(2.0); nR.setEc(0.2);
    double sL = 0.0, sR = 0.0;
    nL.processStereo(nR, 0.5, 0.5, sL, sR);
    check(sL > sR + 0.02, "nonlinear processStereo honors independent L/R ecVal");

    // 3. Chained model forwards setEc to subStages
    gmkdk::Config cChain{};
    cChain.name = "ec_chain";
    cChain.M = 1; cChain.ns = 1; cChain.nv = 0;
    cChain.stages = {cLin, cLin};
    gmkdk::Model mChain;
    mChain.prepare(cChain, 48000.0, nullptr);
    mChain.setEc(2.0);
    check(mChain.subStages.size() == 2 && mChain.subStages[0].ecVal == 2.0 && mChain.subStages[1].ecVal == 2.0,
          "setEc forwards to subStages");
    double yc = mChain.process(1.0); // stage1: 1.5V, stage2: (1e-3*1.5 + 1e-3*2.0)/2e-3 = 1.75V
    check(nearAbs(yc, 1.75, 1e-12), "chained model applies forwarded ecVal");
    mChain.resetStatesToDC();
    check(mChain.ecVal == 0.0 && mChain.subStages[0].ecVal == 0.0 && mChain.subStages[1].ecVal == 0.0,
          "chained resetStatesToDC zeroes ecVal everywhere");
}

int main() {
    testMaskAndVT();
    testMosfet();
    testVarimuEvalTubesILGuard();
    testOptoDualTau();
    testEcAndSetEc();
    if (g_fails) {
        std::fprintf(stderr, "TOTAL FAILS: %d\n", g_fails);
        return 1;
    }
    std::printf("PASS all m3a cpp rt checks\n");
    return 0;
}
'''


class TestM3aCppRt(unittest.TestCase):
    def test_preamble_vt_untouched(self):
        with open(PREAMBLE, 'r', encoding='utf-8') as f:
            lines = [ln.strip() for ln in f.read().splitlines()]
        self.assertIn(
            'constexpr double VT = 1.38064852e-23 / 1.6021766208e-19 * 300.15;',
            lines,
            'global VT must not be modified',
        )
        self.assertEqual(lines[24], '#define GMK_DEV_MASK 0x1FFFu')

    def test_plugin_processor_sc_guards(self):
        with open(PLUGIN_PROC, 'r', encoding='utf-8') as f:
            lines = f.read().splitlines()
        self.assertEqual(lines[4].strip(), '#ifdef GMK_DK_BRIDGE', 'line 5 must stay #ifdef GMK_DK_BRIDGE')
        for lineno in (17, 27, 40):
            self.assertEqual(
                lines[lineno - 1].strip(),
                '#if defined(GMK_DK_BRIDGE) && !defined(GMK_DK_BRIDGE_SC)',
                f'PluginProcessor.cpp:{lineno} must guard sidechain with !defined(GMK_DK_BRIDGE_SC)',
            )

    def test_cpp_runtime_asan_ubsan(self):
        cxx = os.environ.get('CXX', 'g++')
        with tempfile.TemporaryDirectory(prefix='gmk_m3a_rt_') as td:
            src = os.path.join(td, 't.cpp')
            exe = os.path.join(td, 't')
            with open(src, 'w', encoding='utf-8') as f:
                f.write(CPP_HARNESS)
            cmd = [
                cxx, '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                '-I' + TMPL, src, '-o', exe,
            ]
            c = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, f'compile failed:\n{c.stderr}')
            r = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f'runtime checks failed:\nstdout={r.stdout}\nstderr={r.stderr}')
            self.assertIn('PASS all m3a cpp rt checks', r.stdout)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
