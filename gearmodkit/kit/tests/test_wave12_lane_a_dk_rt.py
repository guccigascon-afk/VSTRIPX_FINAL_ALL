#!/usr/bin/env python3
"""Wave-1 + Wave-2 Lane A (PR #289) DK runtime safety regression tests.

Covers all 5 AUDITOR2 Tier-3 findings assigned to FACTORY-2:
1. C1-a [High]: Model::gainAt() / eval() on unprepared Model (c == nullptr) -> no null-deref SEGV.
2. C1-b [High]: Model::prepare() fast-path with potx==nullptr, empty cfg.pot0, npotgroups>0
   (plus poison sampleRate 0 / -48000 / NaN / Inf) -> no null-deref SEGV.
3. B2-NAN-POT [High]: Model::setPotsRt() / setPots() NaN, Inf, and out-of-range pot sanitization.
4. S9-H3a [Medium]: tblProcessStereo() kMaxIn defense-in-depth guard.
5. B2-SPIKE-OVERLOAD [Critical]: Bounded Newton/sourceStep iteration budget under sustained overload.
"""
import os
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


CPP_HARNESS = r'''
#include <cmath>
#include <cstdio>
#include <limits>
#include <vector>
#include "gmk_dk_runtime.h"

static gmkdk::Config makeDiodePotCfg(bool emptyPot0) {
    gmkdk::Config cfg{};
    cfg.name = "diode_pot";
    cfg.M = 2;
    cfg.ns = 0;
    cfg.nv = 1;
    cfg.G0 = {{0, 0, 1e-3}, {0, 1, -1e-3}, {1, 0, -1e-3}, {1, 1, 2e-3}};
    cfg.bu = {{0, 0, 1e-3}};
    cfg.d = {{1, 0, 1.0}};
    cfg.Nv = {{0, 1, 1.0}};
    cfg.Ni = {{1, 0, 1.0}};
    gmkdk::Dev d{};
    d.kind = 0;
    d.k = 0;
    d.p[0] = 2.52e-9; // IS
    d.p[1] = 1.752;   // N
    cfg.dev = {d};
    cfg.npotgroups = 2;
    if (!emptyPot0) cfg.pot0 = {0.5, 0.5};
    cfg.pots = {
        gmkdk::Pot{1, -1, 10000.0, 0, 0},
        gmkdk::Pot{0,  1,  2000.0, 0, 1},
    };
    return cfg;
}

// 1. C1-a: Cold unprepared Model::gainAt() and eval()
static int test_c1a_cold_gain_at() {
    gmkdk::Model m;
    const double g1 = m.gainAt(1000.0);
    const double g2 = m.gainAt(std::numeric_limits<double>::quiet_NaN());
    if (g1 != 0.0 || g2 != 0.0) {
        std::fprintf(stderr, "FAIL C1-a: expected 0.0 from cold gainAt, got %.6g %.6g\n", g1, g2);
        return 1;
    }
    const double y = m.process(0.1);
    if (!std::isfinite(y) || y != 0.0) {
        std::fprintf(stderr, "FAIL C1-a: cold process returned %.6g\n", y);
        return 1;
    }
    std::printf("PASS C1-a cold gainAt\n");
    return 0;
}

// 2. C1-b: prepare() fast-path with potx==nullptr & empty cfg.pot0 + poison sampleRate
static int test_c1b_prepare_fastpath_and_poison_sr() {
    gmkdk::Config cfg = makeDiodePotCfg(true); // cfg.pot0 is EMPTY, npotgroups == 2
    gmkdk::Model m;
    m.prepare(cfg, 48000.0, nullptr);
    if (!m.dcok) {
        std::fprintf(stderr, "FAIL C1-b: initial prepare dcok=false\n");
        return 1;
    }
    // Second prepare hits fast-path with potx==nullptr and cfg.pot0.empty()
    m.prepare(cfg, 48000.0, nullptr);
    // Also trigger potDiff=true on fast-path with potx==nullptr and empty cfg.pot0
    double pMove[2] = {0.8, 0.2};
    m.setPotsRt(pMove);
    m.prepare(cfg, 48000.0, nullptr);
    if (!m.dcok) {
        std::fprintf(stderr, "FAIL C1-b: fast-path prepare dcok=false\n");
        return 1;
    }
    // Poison sample rates: 0, -48000, NaN, Inf
    const double badSrs[4] = {
        0.0, -48000.0,
        std::numeric_limits<double>::quiet_NaN(),
        std::numeric_limits<double>::infinity()
    };
    for (double sr : badSrs) {
        gmkdk::Model ms;
        ms.prepare(cfg, sr, nullptr);
        if (!(ms.fs > 0.0) || !std::isfinite(ms.fs) || !ms.dcok) {
            std::fprintf(stderr, "FAIL C1-b: poison sr %.6g left fs=%.6g dcok=%d\n", sr, ms.fs, int(ms.dcok));
            return 1;
        }
        const double y = ms.process(0.1);
        if (!std::isfinite(y)) {
            std::fprintf(stderr, "FAIL C1-b: non-finite output after poison sr\n");
            return 1;
        }
    }
    std::printf("PASS C1-b prepare fast-path & poison sr\n");
    return 0;
}

// 3. B2-NAN-POT: setPotsRt() and setPots() reject NaN/Inf and clamp to [0, 1]
static int test_b2_nan_pot() {
    gmkdk::Config cfg = makeDiodePotCfg(false);
    const double nanVal = std::numeric_limits<double>::quiet_NaN();
    const double infVal = std::numeric_limits<double>::infinity();

    // Case A: NAN_ONLY must increment fails and keep output finite
    gmkdk::Model m1;
    m1.prepare(cfg, 48000.0, nullptr);
    const long f0 = m1.fails;
    double pNanOnly[2] = {nanVal, 0.5};
    m1.setPotsRt(pNanOnly);
    if (m1.fails <= f0) {
        std::fprintf(stderr, "FAIL B2-NAN-POT: NAN_ONLY was silently ignored (fails=%ld)\n", m1.fails);
        return 1;
    }
    const double y1 = m1.process(0.2);
    if (!std::isfinite(y1)) {
        std::fprintf(stderr, "FAIL B2-NAN-POT: NAN_ONLY produced non-finite output\n");
        return 1;
    }

    // Case B: NAN_PLUS_CHANGE must increment fails, keep group 0 at 0.5, update group 1 to 0.8
    gmkdk::Model m2, mRef;
    m2.prepare(cfg, 48000.0, nullptr);
    mRef.prepare(cfg, 48000.0, nullptr);
    double pNanPlus[2] = {nanVal, 0.8};
    double pClean[2] = {0.5, 0.8};
    m2.setPotsRt(pNanPlus);
    mRef.setPotsRt(pClean);
    if (m2.fails == 0) {
        std::fprintf(stderr, "FAIL B2-NAN-POT: NAN_PLUS_CHANGE did not increment fails\n");
        return 1;
    }
    const double y2 = m2.process(0.25);
    const double yRef = mRef.process(0.25);
    if (!std::isfinite(y2) || std::fabs(y2 - yRef) > 1e-12) {
        std::fprintf(stderr, "FAIL B2-NAN-POT: NAN_PLUS_CHANGE diverged y2=%.12g vs yRef=%.12g\n", y2, yRef);
        return 1;
    }

    // Case C: Out-of-range (-1.0, 2.5) must clamp to (0.0, 1.0)
    gmkdk::Model mClamp, mEdge;
    mClamp.prepare(cfg, 48000.0, nullptr);
    mEdge.prepare(cfg, 48000.0, nullptr);
    double pOor[2] = {-1.0, 2.5};
    double pEdge[2] = {0.0, 1.0};
    mClamp.setPotsRt(pOor);
    mEdge.setPotsRt(pEdge);
    const double yClamp = mClamp.process(0.3);
    const double yEdge = mEdge.process(0.3);
    if (!std::isfinite(yClamp) || std::fabs(yClamp - yEdge) > 1e-12) {
        std::fprintf(stderr, "FAIL B2-NAN-POT: out-of-range pot not clamped yClamp=%.12g vs yEdge=%.12g\n", yClamp, yEdge);
        return 1;
    }

    // Case D: setPots(..., true) also rejects Inf and clamps out-of-range
    gmkdk::Model m3;
    m3.prepare(cfg, 48000.0, nullptr);
    double pInf[2] = {infVal, -2.0};
    m3.setPots(pInf, true);
    if (m3.fails == 0 || !std::isfinite(m3.process(0.2))) {
        std::fprintf(stderr, "FAIL B2-NAN-POT: setPots did not sanitize Inf/OOR\n");
        return 1;
    }
    std::printf("PASS B2-NAN-POT\n");
    return 0;
}

// 4. S9-H3a: stereo table kMaxIn isolation
static int test_s9_h3a_tbl_stereo_kmaxin() {
    gmkdk::Config cfg = makeDiodePotCfg(false);
    cfg.npotgroups = 0;
    cfg.pots.clear();
    cfg.pot0.clear();
    gmkdk::TableBasis tb{};
    tb.fs = 48000.0;
    tb.N = 8;
    tb.k = 1;
    tb.r = 1;
    tb.p0 = {0.0};
    tb.i0 = {0.0};
    tb.B = {1.0};
    tb.W = {1.0};
    tb.G = {0.0};
    tb.R = {1.0};
    tb.RT = {1.0};
    tb.lo = {-1.0};
    tb.hi = {1.0};
    cfg.tables = {tb};

    gmkdk::Model mL, mR;
    mL.prepare(cfg, 48000.0, nullptr);
    mR.prepare(cfg, 48000.0, nullptr);
    if (!mL.tableOn() || !mR.tableOn()) {
        std::fprintf(stderr, "FAIL S9-H3a: table did not activate\n");
        return 1;
    }
    double yL = 999.0, yR = 999.0;
    mL.processStereo(mR, 1e12, 0.25, yL, yR);
    if (yL != 0.0 || mL.fails != 1 || !std::isfinite(yR) || mR.fails != 0) {
        std::fprintf(stderr, "FAIL S9-H3a: processStereo yL=%.6g failsL=%ld yR=%.6g failsR=%ld\n",
                     yL, mL.fails, yR, mR.fails);
        return 1;
    }
    std::printf("PASS S9-H3a table stereo kMaxIn\n");
    return 0;
}

// 5. B2-SPIKE-OVERLOAD: sustained non-converging overload must stay bounded in iterations
static int test_b2_spike_overload() {
    gmkdk::Config bad{};
    bad.name = "overload_stress";
    bad.M = 2;
    bad.ns = 0;
    bad.nv = 1;
    // Negative conductance loop -> Newton cannot converge under huge drive
    bad.G0 = {{0, 0, 1e-3}, {0, 1, -1e-3}, {1, 0, -1e-3}, {1, 1, -1e-3}};
    bad.bu = {{0, 0, 1e-3}};
    bad.d = {{1, 0, 1.0}};
    bad.Nv = {{0, 1, 1.0}};
    bad.Ni = {{1, 0, 1.0}};
    gmkdk::Dev d{};
    d.kind = 0;
    d.k = 0;
    d.p[0] = 1e-14;
    d.p[1] = 1.0;
    bad.dev = {d};

    gmkdk::Model mb;
    mb.prepare(bad, 96000.0, nullptr);
    mb.fails = 0; mb.iters = 0; mb.maxit = 0; mb.samples = 0;

    for (int i = 0; i < 64; ++i) {
        const double u = (i % 2 == 0 ? 1.0 : -1.0) * 1e6;
        const double y = mb.process(u);
        if (!std::isfinite(y)) {
            std::fprintf(stderr, "FAIL B2-SPIKE-OVERLOAD: non-finite output at i=%d\n", i);
            return 1;
        }
    }
    std::printf("B2-SPIKE-OVERLOAD stats: samples=%ld fails=%ld maxit=%ld iters=%ld\n",
                mb.samples, mb.fails, mb.maxit, mb.iters);
    if (mb.samples != 64) {
        std::fprintf(stderr, "FAIL B2-SPIKE-OVERLOAD: expected samples==64, got %ld\n", mb.samples);
        return 1;
    }
    if (mb.fails < 32) {
        std::fprintf(stderr, "FAIL B2-SPIKE-OVERLOAD: test fixture did not stress failures (fails=%ld)\n", mb.fails);
        return 1;
    }
    // Before fix: maxit >= 300..2460 and iters >= 19,000 for 64 failed samples.
    // With bounded budget: maxit <= 150 and iters <= 1500.
    if (mb.maxit > 150 || mb.iters > 1500) {
        std::fprintf(stderr, "FAIL B2-SPIKE-OVERLOAD: iteration explosion maxit=%ld iters=%ld\n", mb.maxit, mb.iters);
        return 1;
    }
    std::printf("PASS B2-SPIKE-OVERLOAD\n");
    return 0;
}

int main() {
    if (test_c1a_cold_gain_at() != 0) return 1;
    if (test_c1b_prepare_fastpath_and_poison_sr() != 0) return 2;
    if (test_b2_nan_pot() != 0) return 3;
    if (test_s9_h3a_tbl_stereo_kmaxin() != 0) return 4;
    if (test_b2_spike_overload() != 0) return 5;
    std::printf("ALL_LANE_A_PASS\n");
    return 0;
}
'''


class TestWave12LaneADkRt(unittest.TestCase):
    def test_runtime_safety_asan_ubsan(self):
        with tempfile.TemporaryDirectory(prefix='gmk_w12_lane_a_') as td:
            src = os.path.join(td, 'harness.cpp')
            exe = os.path.join(td, 'harness')
            with open(src, 'w', encoding='utf-8') as f:
                f.write(CPP_HARNESS)
            cmd = [
                'g++', '-std=c++17', '-O1', '-g',
                '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                '-DGMK_DK_NV_ONLY=1', '-DGMK_DEV_MASK=1u',
                '-I', os.path.join(KIT, 'templates'),
                '-o', exe, src,
            ]
            c = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            self.assertEqual(c.returncode, 0, f'compile failed:\n{c.stderr}')
            r = subprocess.run([exe], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, f'runtime failed (rc={r.returncode}):\n{r.stdout}\n{r.stderr}')
            self.assertIn('ALL_LANE_A_PASS', r.stdout)

    def test_tbl_process_stereo_has_kmaxin_guard(self):
        tbl_h = os.path.join(KIT, 'templates', 'dk_rt', '03_model_table.h')
        with open(tbl_h, 'r', encoding='utf-8') as f:
            src = f.read()
        idx = src.find('inline void tblProcessStereo(')
        self.assertGreater(idx, 0, 'tblProcessStereo not found in 03_model_table.h')
        snippet = src[idx:idx + 260]
        self.assertIn('kMaxIn', snippet, 'S9-H3a: tblProcessStereo must guard uL/uR against kMaxIn')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
