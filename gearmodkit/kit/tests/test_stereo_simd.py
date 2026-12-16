#!/usr/bin/env python3
"""0.16.23 adversarial stereo SIMD + expCutoff + refreshJN regression test.

Verifies across all 5 bridge_suite device classes (BJT, JFET, Triode, Op-amp+Opto, Core/XFMR):
1. Decorrelated L != R (quiet 1 kHz on L, hot/clipping 3.7 kHz on R) matches 2x scalar Model::process()
   to null <= -120 dB on BOTH the AVX2+FMA path (hasAvx2=true) AND the SSE2/NEON path (hasAvx2=false).
2. Non-trivial signal energy (sig2 > 1e-6) so dead/muted outputs cannot fake a pass.
3. Zero Newton failures (fails == 0) and clean -Wall -Wextra -Werror compilation.
4. Dual-mono mismatched pot safety: if pot != R.pot, processStereo() falls back cleanly to scalar
   with null <= -120 dB (never corrupting R with L's matrices).
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GMK = ROOT / 'kit' / 'tools' / 'gmk.py'
BRIDGE = ROOT / 'fixtures' / 'bridge_suite'
MODELS = BRIDGE / 'models.lib'

CIRCUITS = [
    ('ce_bjt',       'ce_bjt.net',       'IN', 'OUT', '0V,GND', 'MAIN=',       0.05, 0.50),
    ('jfet_cs',      'jfet_cs.net',      'IN', 'OUT', '0V,GND', 'MAIN=',       0.05, 0.50),
    ('triode_12ax7', 'triode_12ax7.net', 'IN', 'OUT', '0V,GND', 'MAIN=P1=0.5', 0.10, 1.50),
    ('opto_comp',    'opto_comp.net',    'IN', 'OUT', '0V,GND', 'MAIN=',       0.10, 1.50),
    ('xfmr_amp',     'xfmr_amp.net',     'IN', 'SEC', '0V,GND', 'MAIN=',       0.05, 0.50),
]

HARNESS = r'''
#include <cstdio>
#include <cmath>
#include <vector>
#include "gear_dk.h"

static double runCompare(bool forceNoAvx2, bool mismatchPots, long& failsOut, double& sig2Out) {
    const double fs = 48000.0 * 4.0;
    const int N = 16384;
    const double pi = 3.14159265358979323846;
    std::vector<double> uL(N), uR(N);
    for (int i = 0; i < N; ++i) {
        uL[i] = {AMP_L} * std::sin(2.0 * pi * 1000.0 * i / fs);
        uR[i] = {AMP_R} * std::sin(2.0 * pi * 3700.0 * i / fs + 0.7);
    }
    gmkdk::Model sL, sR, pL, pR;
    sL.prepare(*gear::configs[0], fs, nullptr);
    sR.prepare(*gear::configs[0], fs, nullptr);
    pL.prepare(*gear::configs[0], fs, nullptr);
    pR.prepare(*gear::configs[0], fs, nullptr);
    if (forceNoAvx2) {
        sL.hasAvx2 = false; sR.hasAvx2 = false;
        pL.hasAvx2 = false; pR.hasAvx2 = false;
    }
    if (mismatchPots && gear::nPotGroups > 0) {
        std::vector<double> pA(gear::nPotGroups, 0.2), pB(gear::nPotGroups, 0.8);
        sL.setPots(pA.data()); sR.setPots(pB.data());
        pL.setPots(pA.data()); pR.setPots(pB.data());
    }
    double sig2 = 0.0, err2 = 0.0;
    for (int i = 0; i < N; ++i) {
        double oSL = sL.process(uL[i]);
        double oSR = sR.process(uR[i]);
        double oPL = 0.0, oPR = 0.0;
        pL.processStereo(pR, uL[i], uR[i], oPL, oPR);
        if (i >= 1024) {
            double dL = oSL - oPL, dR = oSR - oPR;
            err2 += dL * dL + dR * dR;
            sig2 += oSL * oSL + oSR * oSR;
        }
    }
    failsOut = sL.fails + sR.fails + pL.fails + pR.fails;
    sig2Out = sig2;
    return 10.0 * std::log10((err2 + 1e-30) / (sig2 + 1e-30));
}

int main() {
    long f1 = 0, f2 = 0, f3 = 0;
    double s1 = 0, s2 = 0, s3 = 0;
    double nAvx = runCompare(false, false, f1, s1);
    double nSse = runCompare(true,  false, f2, s2);
    double nPot = runCompare(false, true,  f3, s3);
    std::printf("sig2=%.3e avx_null=%.1f sse_null=%.1f pot_null=%.1f fails=%ld\n",
                s1, nAvx, nSse, nPot, f1 + f2 + f3);
    if (s1 <= 1e-6 || s2 <= 1e-6) { std::fprintf(stderr, "FAIL dead signal sig2=%.3e\n", s1); return 2; }
    if (nAvx > -120.0 || nSse > -120.0 || nPot > -120.0) {
        std::fprintf(stderr, "FAIL null > -120 dB: avx=%.1f sse=%.1f pot=%.1f\n", nAvx, nSse, nPot);
        return 3;
    }
    if (f1 + f2 + f3 != 0) {
        std::fprintf(stderr, "FAIL newton fails=%ld\n", f1 + f2 + f3);
        return 4;
    }
    return 0;
}
'''


def main() -> int:
    cxx = shutil.which('g++') or shutil.which('clang++')
    if not cxx:
        print('SKIP: no C++ compiler found')
        return 0
    with tempfile.TemporaryDirectory(prefix='gmk_stereo_simd_') as td:
        tdp = Path(td)
        for name, net_file, in_n, out_n, gnd, cfg, amp_l, amp_r in CIRCUITS:
            d = tdp / name
            d.mkdir()
            cmd = [
                sys.executable, '-I', str(GMK), 'dk', 'emit',
                str(BRIDGE / net_file), '--models', str(MODELS), '--map', str(BRIDGE / 'sync_map.tsv'),
                '--in', in_n, '--out', out_n, '--gnd', gnd,
                '--config', cfg, '--name', 'gear', '--outdir', str(d),
            ]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                print(f'FAIL emit {name}: {r.stdout} {r.stderr}')
                return 1
            cpp = d / 'test_stereo.cpp'
            exe = d / 'test_stereo'
            cpp.write_text(
                HARNESS.replace('{AMP_L}', str(amp_l)).replace('{AMP_R}', str(amp_r)),
                encoding='utf-8',
            )
            c = subprocess.run(
                [cxx, '-O2', '-std=c++17', '-Wall', '-Wextra', '-Werror', f'-I{d}', str(cpp), '-o', str(exe)],
                capture_output=True, text=True,
            )
            if c.returncode != 0:
                print(f'FAIL compile {name}:\n{c.stderr}')
                return 1
            run = subprocess.run([str(exe)], capture_output=True, text=True)
            if run.returncode != 0:
                print(f'FAIL run {name}: {run.stdout} {run.stderr}')
                return 1
            print(f'PASS {name:14s}: {run.stdout.strip()}')
    print('PASS test_stereo_simd (5/5 device classes, AVX2+FMA & SSE2, decorrelated L!=R <= -120 dB)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
