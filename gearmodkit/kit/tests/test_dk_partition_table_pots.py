#!/usr/bin/env python3
"""Regression test for core DK solver upgrades:
1. Multi-cut dk partition (--cut N1,N2) -> nv=0 linear fast path + nonlinear stages
2. Per-stage --table auto + tblShare propagation across subStages
3. Live-pot-aware port table rebinding (linear pot + nonlinear pot slice blend) with 0 RT allocs
4. Stereo SSE2 tblProcessStereo parity vs mono (<= -120 dB) and -Wall -Wextra -Werror build
"""
import os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
GMK = os.path.join(KIT, 'tools', 'gmk.py')

NET = """# 3-stage test: S1 linear RC (nv=0) -> S2 diode clipper w/ live pot -> S3 diode clipper w/ output pot
R1     R   10k    1=IN  2=N1
C1     C   10n    1=N1  2=0
R2     R   10k    1=N1  2=N2
D1     D   1N4148 A=N2  K=0
D2     D   1N4148 A=0   K=N2
P_DRV  POT 10k    HI=N2 W=N2W LO=0
C2     C   1u     1=N2W 2=N3
R3     R   100k   1=N3  2=0
R4     R   10k    1=N3  2=N4
D3     D   1N4148 A=N4  K=0
D4     D   1N4148 A=0   K=N4
P_OUT  POT 10k    HI=N4 W=OUT LO=0
"""

DRIVER = r"""
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <atomic>
#include <new>
#include "pt3_dk.h"

static std::atomic<int> g_rt{0}, g_allocs{0};
__attribute__((noinline)) void* operator new(std::size_t n) {
    if (g_rt.load(std::memory_order_relaxed)) g_allocs.fetch_add(1, std::memory_order_relaxed);
    void* p = std::malloc(n ? n : 1);
    if (!p) throw std::bad_alloc();
    return p;
}
__attribute__((noinline)) void operator delete(void* p) noexcept { std::free(p); }
__attribute__((noinline)) void operator delete(void* p, std::size_t) noexcept { std::free(p); }

int main() {
    const double fs = 96000.0;
    const auto& cfg = *pt3::configs[0];
    if (cfg.stages.size() != 3) { std::fprintf(stderr, "FAIL stages=%zu\n", cfg.stages.size()); return 2; }
    if (cfg.stages[0].nv != 0) { std::fprintf(stderr, "FAIL S1 nv=%d\n", cfg.stages[0].nv); return 3; }

    gmkdk::Model mL, mR, mRef;
    mR.tblShare = &mL;
    mL.prepare(cfg, fs, nullptr);
    mR.prepare(cfg, fs, nullptr);
    mRef.prepare(cfg, fs, nullptr);
    mRef.setTable(false);

    if (!mL.tableOn() || !mR.tableOn()) {
        std::fprintf(stderr, "FAIL table not active: L=%d R=%d\n", (int)mL.tableOn(), (int)mR.tableOn());
        return 4;
    }

    // Verify stereo parity + 0 RT allocs across live pot sweeps
    g_rt.store(1);
    const double testPots[4][2] = {{0.5, 0.5}, {0.25, 0.8}, {0.85, 0.3}, {1.0, 1.0}};
    double worstNullDb = -300.0, worstStereoDb = -300.0;
    for (int tc = 0; tc < 4; ++tc) {
        mL.setPots(testPots[tc], false);
        mR.setPots(testPots[tc], false);
        mRef.setPots(testPots[tc], false);
        double eRef = 0, eDiff = 0, eSt = 0;
        for (int i = 0; i < 4096; ++i) {
            const double x = 0.6 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * i / fs);
            double yL = 0, yR = 0;
            mL.processStereo(mR, x, x, yL, yR);
            const double yRef = mRef.process(x);
            if (i >= 1024) {
                eRef += yRef * yRef;
                eDiff += (yL - yRef) * (yL - yRef);
                eSt += (yL - yR) * (yL - yR);
            }
        }
        const double nullDb = 10.0 * std::log10((eDiff + 1e-30) / (eRef + 1e-30));
        const double stDb = 10.0 * std::log10((eSt + 1e-30) / (eRef + 1e-30));
        if (nullDb > worstNullDb) worstNullDb = nullDb;
        if (stDb > worstStereoDb) worstStereoDb = stDb;
    }
    g_rt.store(0);
    const int allocs = g_allocs.load();
    // Out-of-box Newton fallback regression: drive 8x above --table-vin (0.6 V -> 4.8 V peak)
    {
        double pv[2] = {0.9, 0.5};
        mL.prepare(cfg, fs, pv);
        mRef.prepare(cfg, fs, pv);
        mRef.setTable(false);
        double pRef = 0.0, pErr = 0.0;
        for (int n = 0; n < 2048; ++n) {
            double u = 4.8 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * n / fs);
            double yT = mL.process(u);
            double yN = mRef.process(u);
            if (n >= 512) { pRef += yN * yN; pErr += (yT - yN) * (yT - yN); }
        }
        double oobNull = 10.0 * std::log10((pErr + 1e-30) / (pRef + 1e-30));
        if (!(oobNull < -60.0)) {
            std::fprintf(stderr, "FAIL out-of-box fallback null=%.2f dB\n", oobNull);
            return 7;
        }
        worstNullDb = std::max(worstNullDb, oobNull);
    }
    std::printf("PASS multi-cut+table+pots+stereo: allocs=%d worstNull=%.2f dB worstStereo=%.2f dB\n",
                allocs, worstNullDb, worstStereoDb);
    if (allocs != 0) { std::fprintf(stderr, "FAIL RT allocs=%d\n", allocs); return 5; }
    if (worstStereoDb > -120.0) { std::fprintf(stderr, "FAIL stereo mismatch %.2f dB\n", worstStereoDb); return 6; }
    if (worstNullDb > -35.0) { std::fprintf(stderr, "FAIL pot null %.2f dB\n", worstNullDb); return 7; }

    // Regression P0-1: dual-mono potL != potR in processStereo must match independent process()
    {
        gmkdk::Model mA, mB, mARef, mBRef;
        mA.prepare(cfg, fs, nullptr); mB.tblShare = &mA; mB.prepare(cfg, fs, nullptr);
        mARef.prepare(cfg, fs, nullptr); mBRef.prepare(cfg, fs, nullptr);
        const double pA[2] = {0.2, 0.8}, pB[2] = {0.9, 0.2};
        mA.setPots(pA, false); mARef.setPots(pA, false);
        mB.setPots(pB, false); mBRef.setPots(pB, false);
        double dmErr = 0.0;
        for (int i = 0; i < 512; ++i) {
            const double x = 0.5 * std::sin(0.05 * i);
            double yL = 0, yR = 0;
            mA.processStereo(mB, x, -x, yL, yR);
            const double eL = std::fabs(yL - mARef.process(x));
            const double eR = std::fabs(yR - mBRef.process(-x));
            if (eL > dmErr) dmErr = eL;
            if (eR > dmErr) dmErr = eR;
        }
        if (dmErr > 1e-9) { std::fprintf(stderr, "FAIL P0-1 dual-mono err=%.3e\n", dmErr); return 8; }
    }

    // Regression P0-2: chained tblShare (C -> B -> A) must not SEGV and must match A
    {
        gmkdk::Model mC; mC.tblShare = &mR; mC.prepare(cfg, fs, nullptr);
        if (!mC.tableOn()) { std::fprintf(stderr, "FAIL P0-2 chained tblShare inactive\n"); return 9; }
        double yC = mC.process(0.3);
        if (!std::isfinite(yC)) { std::fprintf(stderr, "FAIL P0-2 non-finite\n"); return 10; }
    }

    // Regression P1-3: prepare(cfg, fs, nullptr) after setPots must restore pot0 and zero subStages counters
    {
        const double moved[2] = {0.95, 0.1};
        mL.setPots(moved, false);
        mL.process(0.3);
        mL.prepare(cfg, fs, nullptr);
        gmkdk::Model mFresh; mFresh.prepare(cfg, fs, nullptr);
        double reErr = 0.0;
        for (int i = 0; i < 256; ++i) {
            const double x = 0.4 * std::sin(0.04 * i);
            const double d = std::fabs(mL.process(x) - mFresh.process(x));
            if (d > reErr) reErr = d;
        }
        if (reErr > 1e-9) { std::fprintf(stderr, "FAIL P1-3 prepare(nullptr) stale err=%.3e\n", reErr); return 11; }
    }
    return 0;
}
"""

def main():
    with tempfile.TemporaryDirectory(prefix='gmk_test_pt3_') as td:
        net = os.path.join(td, 't.net')
        with open(net, 'w', encoding='utf-8') as f:
            f.write(NET)
        out = os.path.join(td, 'out')
        cmd = [
            sys.executable, '-I', GMK, 'dk', 'partition', net,
            '--cut', 'N1,N3', '--cut-check', 'warn',   # this test checks emission/tables, not coupling accuracy (its cuts are lossy on purpose)
             '--in', 'IN', '--out', 'OUT', '--gnd', '0',
            '--set', 'P_DRV=0.5,P_OUT=0.5', '--models', os.path.join(KIT, 'models', 'audio_std.lib'), '--name', 'pt3', '--outdir', out,
            '--table', 'auto', '--table-fs', '96000', '--table-vin', '0.6',
        ]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout); print(r.stderr)
            sys.exit(f'FAIL dk partition rc={r.returncode}')
        drv = os.path.join(out, 'drv.cpp')
        exe = os.path.join(out, 'drv')
        with open(drv, 'w', encoding='utf-8') as f:
            f.write(DRIVER)
        rc = subprocess.run(['g++', '-O2', '-std=c++17', '-Wall', '-Wextra', '-Werror', drv, '-o', exe], capture_output=True, text=True)
        if rc.returncode != 0:
            print(rc.stderr)
            sys.exit('FAIL g++ -Werror')
        rr = subprocess.run([exe], capture_output=True, text=True)
        print(rr.stdout.strip())
        if rr.returncode != 0:
            print(rr.stderr)
            sys.exit(f'FAIL driver rc={rr.returncode}')

if __name__ == '__main__':
    main()
