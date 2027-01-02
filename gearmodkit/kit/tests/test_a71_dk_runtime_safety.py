#!/usr/bin/env python3
"""A7.1 [CRITICAL] DK runtime safety regression tests.

Verifies against the bundled gmk_dk_runtime.h with ASan + UBSan:
  1. Bug A (mono & stereo): when solveNonlinearStep() fails all fallbacks
     (undamped Newton, damped Newton, sourceStep) with finite vprev/y/s2,
     processFullNewton() and processStereo() must NOT commit s/advanceDevices()/
     refusedRun=0; they must call refuse() and return 0.0.
  2. Bug B1 (mono & stereo): kMaxIn guard runs BEFORE tblOn dispatch so
     absurd/NaN/Inf inputs (e.g. u=1e12) are refused with 0.0 and ++fails
     even when tblOn is true and q ignores u.
  3. Bug B2: tblProcess() clip branch does NOT double-count samples
     (exactly +1 per sample, not +2).

Usage: python3 -I gearmodkit/kit/tests/test_a71_dk_runtime_safety.py
"""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
RUNTIME_HDR = KIT / "templates" / "gmk_dk_runtime.h"

CPP_HARNESS = r"""
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstring>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

#define private public
#include "gmk_dk_runtime.h"
#undef private

static gmkdk::Config kMiniCfg{};

static gmkdk::Model makeMiniModel(double pdc0) {
    gmkdk::Model m;
    m.c = &kMiniCfg;
    m.fs = 48000.0;
    m.ns = 1;
    m.nv = 1;
    m.hasChain = false;
    m.hasEc = false;
    m.linReady = false;
    m.tblOn = false;
    m.hasAvx2 = false;
    m.Du = 1.0;
    m.Ddc = 0.0;
    m.DU = {0.5};
    m.DN = {0.0};
    m.Su = {1.0};
    m.Sdc = {0.0};
    m.SU = {0.5};
    m.SN = {0.0};
    m.Pu = {1.0};
    m.Pdc = {pdc0};
    m.PU = {0.0};
    m.Km = {100.0};
    m.s = {42.0};
    m.s2 = {999.0};
    m.sdc = {0.0};
    m.v = {0.0};
    m.vdc = {0.0};
    m.vn = {0.0};
    m.vprev = {0.0};
    m.vpp = {0.0};
    m.vsave = {0.0};
    m.vcrit = {0.6};
    m.cur = {0.0};
    m.Ji = {0.0};
    m.dv = {0.0};
    m.xdc = {0.0};
    m.pin = {0.0};
    m.vEx = {0.0};
    m.vTan = {0.0};
    m.pinPrev = {0.0};
    m.curv = {1.0};
    m.curvRev = {0.0};
    m.vRevCut = {0.0};
    m.revOva = {0.0};
    m.revOvb = {0.0};
    m.revPair = {-1};
    m.Jlu = {1.0};
    m.invd = {1.0};
    m.jpiv = {0};
    m.blk = {0};
    m.bsz = {1};
    m.gtmp = {0.0};
    m.gtmp2 = {0.0};
    m.ds = {0.0};
    m.dvLin = {0.0};
    m.rfp = {0.0};
    m.invScale = {0.0};
    m.dRef = {0.0};
    m.rRef = {0.0};
    m.Jf = {0.0};
    m.vJ = {0.0};
    m.Wi = {1.0};
    m.WiK = {0.0};
    gmkdk::Dev d{};
    d.kind = 0;
    d.k = 0;
    d.p[0] = 1e-14;  // IS
    d.p[1] = 1.0;    // N
    d.p[2] = 0.0;    // RS
    d.p[3] = 0.0;    // BV
    m.dev = {d};
    m.devdc = {d};
    m.dcok = true;
    return m;
}

static void enableMiniTable(gmkdk::Model& m, bool ignoreU) {
    m.tblOn = true;
    m.tblN = 4;
    m.tblK = 1;
    m.tblR = 1;
    m.tblN1 = 3;  // ns + 2 = 3: [s0, u, 1.0]
    m.tblPotGrp = -1;
    m.tblCur = 0;
    m.tblClip = 0;
    m.tblSbuf[0][0] = 1.0; m.tblSbuf[0][1] = 0.0; m.tblSbuf[0][2] = 1.0;
    m.tblSbuf[1][0] = 0.0; m.tblSbuf[1][1] = 0.0; m.tblSbuf[1][2] = 1.0;
    m.tblS = {1.0, 0.0, 1.0};
    m.tblS2 = {0.0, 0.0, 1.0};
    // q = dot(tblQ, [s0, u, 1.0]).
    // ignoreU=true -> q=1.5 (always in [0, N-1] even for u=1e12).
    // ignoreU=false -> q=u (clips when u=10.0 > 3.0).
    if (ignoreU) m.tblQ = {0.0, 0.0, 1.5};
    else         m.tblQ = {0.0, 1.0, 0.0};
    m.tblOwn = {1.0, 1.0, 1.0, 1.0};
    m.tblT0 = m.tblOwn.data();
    m.tblT1 = nullptr;
    m.tblY = {0.0, 0.0, 0.0};
    m.tblYR = {1.0};
    m.tblA = {0.5, 0.0, 0.0};
    m.tblAR = {0.0};
}

static int test_bug_a_mono() {
    gmkdk::Model m = makeMiniModel(std::numeric_limits<double>::quiet_NaN());
    m.refusedRun = 5;
    const double sBefore = m.s[0];
    const long fBefore = m.fails;
    const double y = m.processFullNewton(1.0);
    if (y != 0.0) {
        std::fprintf(stderr, "FAIL bug_a_mono: expected y=0.0, got %.6g\n", y);
        return 1;
    }
    if (m.s[0] != sBefore) {
        std::fprintf(stderr, "FAIL bug_a_mono: state s[0] mutated from %.6g to %.6g\n", sBefore, m.s[0]);
        return 1;
    }
    if (m.refusedRun != 6) {
        std::fprintf(stderr, "FAIL bug_a_mono: expected refusedRun=6, got %d\n", m.refusedRun);
        return 1;
    }
    if (m.fails <= fBefore) {
        std::fprintf(stderr, "FAIL bug_a_mono: expected fails to increment (before=%ld after=%ld)\n", fBefore, m.fails);
        return 1;
    }
    std::printf("PASS bug_a_mono\n");
    return 0;
}

static int test_bug_a_stereo() {
    gmkdk::Model L = makeMiniModel(0.0);
    gmkdk::Model R = makeMiniModel(0.0);
    L.dev[0].p[0] = std::numeric_limits<double>::quiet_NaN();
    L.devdc[0].p[0] = std::numeric_limits<double>::quiet_NaN();
    L.refusedRun = 3;
    R.refusedRun = 3;
    const double sL0 = L.s[0];
    const long fL0 = L.fails;
    const long fR0 = R.fails;
    double yL = -1.0, yR = -1.0;
    L.processStereo(R, 1.0, 1.0, yL, yR);
    if (yL != 0.0) {
        std::fprintf(stderr, "FAIL bug_a_stereo: expected yL=0.0, got %.6g\n", yL);
        return 1;
    }
    if (L.s[0] != sL0) {
        std::fprintf(stderr, "FAIL bug_a_stereo: L.s[0] mutated from %.6g to %.6g\n", sL0, L.s[0]);
        return 1;
    }
    if (L.refusedRun != 4) {
        std::fprintf(stderr, "FAIL bug_a_stereo: expected L.refusedRun=4, got %d\n", L.refusedRun);
        return 1;
    }
    if (L.fails <= fL0) {
        std::fprintf(stderr, "FAIL bug_a_stereo: expected L.fails to increment\n");
        return 1;
    }
    if (!std::isfinite(yR) || R.fails != fR0 || R.refusedRun != 0) {
        std::fprintf(stderr, "FAIL bug_a_stereo: valid R channel regressed (yR=%.6g fails=%ld ref=%d)\n", yR, R.fails, R.refusedRun);
        return 1;
    }
    std::printf("PASS bug_a_stereo\n");
    return 0;
}

static int test_bug_b1_kmaxin_mono() {
    gmkdk::Model m = makeMiniModel(0.0);
    enableMiniTable(m, true);
    const double yAbsurd = m.process(1e12);
    if (yAbsurd != 0.0 || m.fails != 1 || m.samples != 1) {
        std::fprintf(stderr, "FAIL bug_b1_kmaxin_mono(1e12): y=%.6g fails=%ld samples=%ld\n", yAbsurd, m.fails, m.samples);
        return 1;
    }
    const double yNan = m.process(std::numeric_limits<double>::quiet_NaN());
    if (yNan != 0.0 || m.fails != 2 || m.samples != 2) {
        std::fprintf(stderr, "FAIL bug_b1_kmaxin_mono(NaN): y=%.6g fails=%ld samples=%ld\n", yNan, m.fails, m.samples);
        return 1;
    }
    const double yInf = m.process(std::numeric_limits<double>::infinity());
    if (yInf != 0.0 || m.fails != 3 || m.samples != 3) {
        std::fprintf(stderr, "FAIL bug_b1_kmaxin_mono(Inf): y=%.6g fails=%ld samples=%ld\n", yInf, m.fails, m.samples);
        return 1;
    }
    std::printf("PASS bug_b1_kmaxin_mono\n");
    return 0;
}

static int test_bug_b1_kmaxin_stereo() {
    gmkdk::Model L = makeMiniModel(0.0);
    gmkdk::Model R = makeMiniModel(0.0);
    enableMiniTable(L, true);
    enableMiniTable(R, true);
    double yL = -1.0, yR = -1.0;
    L.processStereo(R, 1e12, 0.5, yL, yR);
    if (yL != 0.0 || L.fails != 1 || L.samples != 1) {
        std::fprintf(stderr, "FAIL bug_b1_kmaxin_stereo: yL=%.6g L.fails=%ld L.samples=%ld\n", yL, L.fails, L.samples);
        return 1;
    }
    if (!std::isfinite(yR) || R.fails != 0 || R.samples != 1) {
        std::fprintf(stderr, "FAIL bug_b1_kmaxin_stereo: R regressed yR=%.6g R.fails=%ld R.samples=%ld\n", yR, R.fails, R.samples);
        return 1;
    }
    std::printf("PASS bug_b1_kmaxin_stereo\n");
    return 0;
}

static int test_bug_b2_tbl_clip_samples() {
    gmkdk::Model m = makeMiniModel(0.0);
    enableMiniTable(m, false);
    const long s0 = m.samples;
    const long c0 = m.tblClip;
    const double y = m.process(10.0);
    if (!std::isfinite(y)) {
        std::fprintf(stderr, "FAIL bug_b2_tbl_clip_samples: non-finite y\n");
        return 1;
    }
    if (m.tblClip != c0 + 1) {
        std::fprintf(stderr, "FAIL bug_b2_tbl_clip_samples: expected tblClip=%ld, got %ld\n", c0 + 1, m.tblClip);
        return 1;
    }
    if (m.samples != s0 + 1) {
        std::fprintf(stderr, "FAIL bug_b2_tbl_clip_samples: expected samples=%ld, got %ld\n", s0 + 1, m.samples);
        return 1;
    }
    std::printf("PASS bug_b2_tbl_clip_samples\n");
    return 0;
}


static int test_bug_a_blk_solve() {
#if !GMK_PORT_BLOCKS_ON
    std::fprintf(stderr, "FAIL bug_a_blk_solve: GMK_PORT_BLOCKS_ON must be 1\n");
    return 1;
#else
    gmkdk::Model m = makeMiniModel(0.0);
    m.v[0] = 0.125;
    m.vprev[0] = 0.125;
    m.s[0] = 42.0;
    m.pin[0] = 0.5;
    m.blkOn = true;
    m.blkLive = true;
    m.blkState = false;
    m.blkPerm = {0};
    m.blkAt = {0, 1};
    m.blkK = {100.0};
    m.blkRem = {0.0};

    gmkdk::Model sub = makeMiniModel(0.0);
    sub.dev[0].p[0] = std::numeric_limits<double>::quiet_NaN();
    sub.v[0] = 0.777;
    sub.vprev[0] = 0.777;
    m.blkSub = {sub};

    const long s0 = m.samples;
    if (m.blkSolve()) {
        std::fprintf(stderr, "FAIL bug_a_blk_solve: blkSolve() returned true on failed sub-block solvePorts()\n");
        return 1;
    }
    if (m.v[0] != 0.125 || m.samples != s0) {
        std::fprintf(stderr, "FAIL bug_a_blk_solve: mutated state on failure (v=%.6f samples=%ld)\n", m.v[0], m.samples);
        return 1;
    }

    m.dev[0].p[0] = std::numeric_limits<double>::quiet_NaN();
    const long f0 = m.fails;
    const double y = m.processFullNewton(1.0);
    if (y != 0.0) {
        std::fprintf(stderr, "FAIL bug_a_blk_solve: processFullNewton returned %.6f instead of 0.0\n", y);
        return 1;
    }
    if (m.s[0] != 42.0 || m.fails != f0 + 1 || m.refusedRun != 1) {
        std::fprintf(stderr, "FAIL bug_a_blk_solve: bad post-refusal state s=%.6f fails=%ld refusedRun=%d\n",
                     m.s[0], m.fails, m.refusedRun);
        return 1;
    }
    std::printf("PASS bug_a_blk_solve\n");
    return 0;
#endif
}

int main() {
    int rc = 0;
    rc |= test_bug_a_mono();
    rc |= test_bug_a_stereo();
    rc |= test_bug_b1_kmaxin_mono();
    rc |= test_bug_b1_kmaxin_stereo();
    rc |= test_bug_b2_tbl_clip_samples();
    rc |= test_bug_a_blk_solve();
    return rc;
}
"""


class TestA71DkRuntimeSafety(unittest.TestCase):
    def test_a71_runtime_safety(self) -> None:
        cc = shutil.which("g++")
        self.assertIsNotNone(cc, "g++ is required for A7.1 runtime safety test")
        self.assertTrue(RUNTIME_HDR.is_file(), f"Missing runtime header: {RUNTIME_HDR}")
        with tempfile.TemporaryDirectory(prefix="gmk_a71_") as td:
            td_path = Path(td)
            src = td_path / "a71_harness.cpp"
            exe = td_path / "a71_harness"
            src.write_text(CPP_HARNESS, encoding="utf-8")
            cmd = [
                str(cc),
                "-std=c++17",
                "-O1",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fsanitize=address,undefined",
                "-DGMK_DEV_MASK=1u",
                f"-I{RUNTIME_HDR.parent}",
                str(src),
                "-o",
                str(exe),
            ]
            c = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
            self.assertEqual(c.returncode, 0, f"compile failed:\n{c.stdout}\n{c.stderr}")
            r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, f"runtime checks failed:\n{r.stdout}\n{r.stderr}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
