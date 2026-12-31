#!/usr/bin/env python3
"""Card A7.1 C++ DK Runtime safety regression tests (stdlib unittest).

Covers:
1. processFullNewton() must fail closed when solveNonlinearStep() does not converge:
   - must NOT commit unconverged state s
   - must NOT reset refusedRun to 0 (must advance refusal counter)
   - must increment fails by exactly 1
   - must return safe output (0.0)
   - normal converged path must still return finite output and reset refusedRun = 0.
2. tblProcess() must enforce the kMaxIn (1e9) and non-finite input guard BEFORE table lookup:
   - u = 1e12 (and -1e12, NaN, Inf) rejected with fails incremented by 1 (matching non-table path),
     samples incremented by 1, output 0.0, state untouched.
3. tblProcess() table clip path must increment samples by exactly 1 (never double-increment to 2):
   - in-bounds table sample increments samples by 1 and does not increment tblClip.
   - out-of-bounds-of-table (but |u| < kMaxIn) clip increments tblClip by 1 and samples by 1.

Usage:
  python3 -I gearmodkit/kit/tests/test_a7_runtime_safety.py
  python3 -I gearmodkit/kit/tests/test_a7_runtime_safety.py gearmodkit/kit/tools/gmk.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = (
    os.path.abspath(sys.argv[1])
    if len(sys.argv) > 1 and sys.argv[1].endswith('gmk.py')
    else os.path.join(KIT, 'tools', 'gmk.py')
)
CXX = shutil.which('g++') or shutil.which('clang++')

DIODE_NET = (
    'R1 R 1k 1=IN 2=OUT\n'
    'D1 D DX A=OUT K=0V\n'
    'D2 D DX A=0V K=OUT\n'
    'C1 C 10n 1=OUT 2=0V\n'
)
DIODE_LIB = '* gmk: UNVERIFIED src=test\n.MODEL DX D (IS=2.5n N=1.75)\n'

HARNESS = r'''
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>
#define private public
#define protected public
#include "t_dk.h"
#undef protected
#undef private

static void setupTinyTable(gmkdk::Model& m, double qScale) {
    // Minimal valid 1D table (k=1, r=1, N=4) using input u directly: q = qScale * u + 1.5
    // In-bounds: q in [0, 3] => u in [-1.5/qScale, 1.5/qScale].
    // Out-of-bounds clip: |q| > 3 and |q| < 1e9.
    const int nss = m.ns;
    const int n1 = nss + 2;
    m.tblN = 4;
    m.tblK = 1;
    m.tblR = 1;
    m.tblN1 = n1;
    m.tblPotGrp = -1;
    m.tblClip = 0;
    m.tblQ.assign(static_cast<size_t>(n1), 0.0);
    m.tblQ[static_cast<size_t>(nss)] = qScale;       // coeff on u
    m.tblQ[static_cast<size_t>(nss + 1)] = 1.5;      // constant bias
    m.tblOwn.assign(4, 0.0);
    m.tblY.assign(static_cast<size_t>(n1), 0.0);
    m.tblY[static_cast<size_t>(nss)] = 0.5;
    m.tblYR.assign(1, 0.0);
    m.tblA.assign(static_cast<size_t>(nss * n1), 0.0);
    m.tblAR.assign(static_cast<size_t>(nss), 0.0);
    for (int i = 0; i < nss; ++i) {
        m.tblA[static_cast<size_t>(i * n1 + i)] = 0.5;
    }
    m.tblS.assign(static_cast<size_t>(n1), 0.0);
    m.tblS2.assign(static_cast<size_t>(n1), 0.0);
    m.tblCur = 0;
    for (int b = 0; b < 2; ++b) {
        for (int i = 0; i < gmkdk::Model::kMaxTblN1; ++i) m.tblSbuf[b][i] = 0.0;
        m.tblSbuf[b][nss + 1] = 1.0;
    }
    m.tblS[static_cast<size_t>(nss + 1)] = 1.0;
    m.tblS2[static_cast<size_t>(nss + 1)] = 1.0;
    m.tblOn = true;
}

static int test_full_newton_unconverged() {
    gmkdk::Model m;
    m.prepare(*t::configs[0], 48000.0, nullptr);
    if (!m.dcok || m.nv <= 0 || m.ns <= 0) {
        std::printf("FAIL setup: dcok=%d nv=%d ns=%d\n", int(m.dcok), m.nv, m.ns);
        return 1;
    }

    // Converged normal path: resets refusedRun to 0, returns finite output.
    m.refusedRun = 3;
    const double yOk = m.processFullNewton(0.25);
    if (!std::isfinite(yOk) || m.refusedRun != 0 || m.fails != 0) {
        std::printf("FAIL converged: yOk=%g refusedRun=%d fails=%ld\n", yOk, m.refusedRun, m.fails);
        return 1;
    }

    // Snapshot valid state before forcing unconverged Newton step.
    const std::vector<double> sBefore = m.s;
    const long f0 = m.fails;
    const long samp0 = m.samples;
    m.refusedRun = 5;

    // Make the circuit matrix singular/impossible to converge cleanly so newton()+sourceStep() fail.
    // Specifically, drive an extreme finite voltage with huge input that causes unconverged state.
    // Using NaN inside Km[0] forces newton() to return false immediately without corrupting caller input.
    const double savedKm0 = m.Km[0];
    m.Km[0] = std::numeric_limits<double>::quiet_NaN();
    const double yBad = m.processFullNewton(0.5);
    m.Km[0] = savedKm0;

    if (yBad != 0.0) {
        std::printf("FAIL unconverged yBad: expected 0.0, got %g\n", yBad);
        return 1;
    }
    if (m.s != sBefore) {
        std::printf("FAIL unconverged state: state s was modified!\n");
        return 1;
    }
    if (m.refusedRun != 6) {
        std::printf("FAIL unconverged refusedRun: expected 6, got %d\n", m.refusedRun);
        return 1;
    }
    if (m.fails != f0 + 1) {
        std::printf("FAIL unconverged fails: expected %ld, got %ld\n", f0 + 1, m.fails);
        return 1;
    }
    if (m.samples != samp0 + 1) {
        std::printf("FAIL unconverged samples: expected %ld, got %ld\n", samp0 + 1, m.samples);
        return 1;
    }
    std::printf("PASS test_full_newton_unconverged\n");
    return 0;
}

static int test_full_newton_nonfinite_v_check() {
    gmkdk::Model m;
    m.prepare(*t::configs[0], 48000.0, nullptr);
    const std::vector<double> sBefore = m.s;
    const long f0 = m.fails;
    m.refusedRun = 5;

    // Force a state where solveNonlinearStep returns false via an absurd non-table input.
    const double yBad = m.processFullNewton(1e30);
    if (yBad != 0.0 || m.s != sBefore || m.refusedRun != 6 || m.fails != f0 + 1) {
        std::printf("FAIL absurd processFullNewton: y=%g stateSame=%d refusedRun=%d failsDelta=%ld\n",
                    yBad, int(m.s == sBefore), m.refusedRun, m.fails - f0);
        return 1;
    }
    std::printf("PASS test_full_newton_nonfinite_v_check\n");
    return 0;
}

static int test_tbl_kmaxin_guard() {
    gmkdk::Model mNon, mTbl;
    mNon.prepare(*t::configs[0], 48000.0, nullptr);
    mTbl.prepare(*t::configs[0], 48000.0, nullptr);
    setupTinyTable(mTbl, 1.0); // q = u + 1.5; for u=1e12, q=1e12 > 1e9 too; use tiny scale to ensure q < 1e9 if guard missing!

    // With qScale = 1e-12, u = 1e12 gives q = 2.5 (IN-BOUNDS of table [0, 3]!)
    // Without the kMaxIn guard before tblProcess(), u = 1e12 is silently accepted with fails=0!
    setupTinyTable(mTbl, 1e-12);

    const double uHuge = 1e12;
    const long fNon0 = mNon.fails, sNon0 = mNon.samples;
    const double yNon = mNon.process(uHuge);

    const long fTbl0 = mTbl.fails, sTbl0 = mTbl.samples;
    const double yTbl = mTbl.process(uHuge);

    if (yNon != 0.0 || mNon.fails != fNon0 + 1 || mNon.samples != sNon0 + 1) {
        std::printf("FAIL non-table baseline: y=%g failsDelta=%ld samplesDelta=%ld\n",
                    yNon, mNon.fails - fNon0, mNon.samples - sNon0);
        return 1;
    }
    if (yTbl != 0.0 || mTbl.fails != fTbl0 + 1 || mTbl.samples != sTbl0 + 1) {
        std::printf("FAIL tbl kMaxIn process(1e12): y=%g failsDelta=%ld samplesDelta=%ld\n",
                    yTbl, mTbl.fails - fTbl0, mTbl.samples - sTbl0);
        return 1;
    }

    // Direct tblProcess() call with 1e12, -1e12, NaN, Inf.
    const double bads[] = {1e12, -1e12, std::numeric_limits<double>::quiet_NaN(), std::numeric_limits<double>::infinity()};
    for (double u : bads) {
        const long f0 = mTbl.fails, s0 = mTbl.samples;
        const double y = mTbl.tblProcess(u);
        if (y != 0.0 || mTbl.fails != f0 + 1 || mTbl.samples != s0 + 1) {
            std::printf("FAIL tblProcess(%g): y=%g failsDelta=%ld samplesDelta=%ld\n",
                        u, y, mTbl.fails - f0, mTbl.samples - s0);
            return 1;
        }
    }
    std::printf("PASS test_tbl_kmaxin_guard\n");
    return 0;
}

static int test_tbl_clip_samples_count() {
    gmkdk::Model m;
    m.prepare(*t::configs[0], 48000.0, nullptr);
    setupTinyTable(m, 1.0); // in-bounds u in [-1.5, 1.5], clip at u = 5.0 (q = 6.5)

    // In-bounds samples: each increments samples by exactly 1, tblClip stays 0.
    for (int i = 0; i < 4; ++i) {
        const long s0 = m.samples;
        const double y = m.process(0.1);
        if (!std::isfinite(y) || m.samples != s0 + 1 || m.tblClip != 0) {
            std::printf("FAIL in-bounds[%d]: y=%g samplesDelta=%ld tblClip=%ld\n",
                        i, y, m.samples - s0, m.tblClip);
            return 1;
        }
    }

    // Out-of-bounds-of-table clip sample (valid |u| < kMaxIn): tblClip += 1, samples += 1 (NOT 2).
    const long sBefore = m.samples;
    const long cBefore = m.tblClip;
    const double yClip = m.process(5.0);
    if (!std::isfinite(yClip)) {
        std::printf("FAIL clip output not finite: %g\n", yClip);
        return 1;
    }
    if (m.tblClip != cBefore + 1) {
        std::printf("FAIL clip tblClip: expected %ld, got %ld\n", cBefore + 1, m.tblClip);
        return 1;
    }
    if (m.samples != sBefore + 1) {
        std::printf("FAIL clip samples delta: expected 1, got %ld (before=%ld after=%ld)\n",
                    m.samples - sBefore, sBefore, m.samples);
        return 1;
    }
    std::printf("PASS test_tbl_clip_samples_count\n");
    return 0;
}

int main() {
    int rc = 0;
    rc |= test_full_newton_unconverged();
    rc |= test_full_newton_nonfinite_v_check();
    rc |= test_tbl_kmaxin_guard();
    rc |= test_tbl_clip_samples_count();
    return rc;
}
'''


class TestA7RuntimeSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CXX:
            raise unittest.SkipTest('No C++ compiler found')
        cls.td = tempfile.mkdtemp(prefix='gmk_a71_')
        with open(os.path.join(cls.td, 't.net'), 'w', encoding='utf-8') as f:
            f.write(DIODE_NET)
        with open(os.path.join(cls.td, 't.lib'), 'w', encoding='utf-8') as f:
            f.write(DIODE_LIB)
        with open(os.path.join(cls.td, 't.tsv'), 'w', encoding='utf-8') as f:
            f.write('')
        with open(os.path.join(cls.td, 'h.cpp'), 'w', encoding='utf-8') as f:
            f.write(HARNESS)

        r_emit = subprocess.run(
            [
                sys.executable, '-I', GMK, 'dk', 'emit', 't.net',
                '--models', 't.lib', '--map', 't.tsv',
                '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
                '--config', 'MAIN=', '--name', 't', '--outdir', 'o',
            ],
            cwd=cls.td, capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
        if r_emit.returncode != 0:
            raise RuntimeError(f'dk emit failed:\n{r_emit.stdout}\n{r_emit.stderr}')

        cls.exe = os.path.join(cls.td, 'h.exe')
        r_cc = subprocess.run(
            [CXX, '-std=c++17', '-O2', '-Io', 'h.cpp', '-o', cls.exe],
            cwd=cls.td, capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
        if r_cc.returncode != 0:
            raise RuntimeError(f'g++ compile failed:\n{r_cc.stderr}')

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, 'td') and os.path.isdir(cls.td):
            shutil.rmtree(cls.td, ignore_errors=True)

    def test_a7_runtime_safety_harness(self):
        r = subprocess.run([self.exe], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        self.assertEqual(r.returncode, 0, f'A7.1 runtime safety failed (rc={r.returncode}):\n{r.stdout}{r.stderr}')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
