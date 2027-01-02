#!/usr/bin/env python3
"""V3 (0.16.32): `ydc` (operating-point output of a DK stage) was computed only on the BJT fast path (buildLinear returned first). Every other
stage of a partitioned chain (tube, diode, ...) kept ydc = 0 while dcOutOffset() held the real DC of the cut node. Two visible faults:
 (1) a --table stage pins its quiescent output to ydc: rude_tube cut at the EF86 anode put a -72 V step into the next stage (null +5 dB);
 (2) recomputeDC() sets dcOutOffset = ydc = 0: the chain output jumps by the cut-node DC after a DC re-solve (pot move during prepare).
Fixture: diode biased from a 5 V rail, cut at the biased node (0.58 V DC). Checks every chain stage ydc == dcOutOffset, and the chain output
at rest is the same before and after recomputeDC()."""
import os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.join(ROOT, 'tools', 'gmk.py')
MODELS = "* gmk: VERIFIED src=KIT1\n.model 1N4148 D(IS=2.52e-9 N=1.752 RS=0.568)\n"
MAP = "# name\texpr\tsource\tstatus\tvalue\nVB\t-\tfixture rail\thãng\t5\n"
NET = ("# diode biased from rail VB; cut at N1 (carries ~0.58 V DC) -> light AC-coupled load -> diode clipper -> out\n"
       "J1  EDGE IO 1=IN 2=OUT 3=0V 4=VB\nR0  R  1k  A=IN B=NA\nC0  C  10u  A=NA B=N1\nRB  R  4k7  A=VB B=N1\nD1  D  1N4148 A=N1 K=0V\n"
       "C1  C  1u  A=N1 B=N2\nR2  R  1M  A=N2 B=0V\nR3  R  100k  A=N2 B=N3\nD2  D  1N4148 A=N3 K=0V\nD3  D  1N4148 A=0V K=N3\nR4  R  1M  A=N3 B=OUT\nRL  R  1M  A=OUT B=0V\n")
HARNESS = r"""#include <cstdio>
#include <cmath>
#include <sstream>
#include <complex>
#include <vector>
#include <memory>
#define private public
#include "syn_dk.h"
#undef private
int main() {
    gmkdk::Model m; m.prepare(*syn::configs[0], 96000.0, nullptr);
    if (!m.dcok) { std::printf("DCFAIL\n"); return 2; }
    int bad = 0;
    for (auto& st : m.subStages) {
        const double dc = st.dcOutOffset();
        std::printf("stage ydc=%.9g dcOutOffset=%.9g\n", st.ydc, dc);
        if (std::fabs(st.ydc - dc) > 1e-9 * (1.0 + std::fabs(dc))) ++bad;
    }
    double y0 = 0; for (int i = 0; i < 2000; ++i) y0 = m.process(0.0);
    m.recomputeDC();
    double y1 = 0; for (int i = 0; i < 2000; ++i) y1 = m.process(0.0);
    std::printf("rest y before %.9g after recomputeDC %.9g\n", y0, y1);
    if (std::fabs(y1 - y0) > 1e-6) ++bad;
    std::printf(bad ? "BAD %d\n" : "OK\n", bad);
    return bad ? 1 : 0;
}
"""


def test_chain_stage_ydc():
    cxx = os.environ.get('CXX') or shutil.which('g++') or shutil.which('clang++')
    assert cxx, 'no C++ compiler'
    with tempfile.TemporaryDirectory(prefix='gmk_ydc_') as td:
        for n, t in (('c.net', NET), ('models.lib', MODELS), ('map.tsv', MAP), ('h.cpp', HARNESS)):
            with open(os.path.join(td, n), 'w', encoding='utf-8') as _f:
                _f.write(t)
        p = subprocess.run([sys.executable, '-I', GMK, 'dk', 'partition', 'c.net', '--cut', 'N1', '--cut-check', 'warn', '--os', '2', '--outdir', 'o',
                            '--models', 'models.lib', '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--config', 'MAIN=', '--name', 'syn'],
                           cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace')
        assert p.returncode == 0, f'partition rc={p.returncode}\n{p.stdout}\n{p.stderr}'
        exe = os.path.join(td, 'h' + ('.exe' if os.name == 'nt' else ''))
        c = subprocess.run([cxx, '-O1', '-std=c++17', '-Io', 'h.cpp', '-o', exe], cwd=td, capture_output=True, text=True)
        assert c.returncode == 0, f'compile failed\n{c.stderr[-2000:]}'
        r = subprocess.run([exe], cwd=td, capture_output=True, text=True)
        assert 'stage ydc=0.58' in r.stdout or 'dcOutOffset=0.58' in r.stdout, f'fixture lost its DC at the cut:\n{r.stdout}'
        assert r.returncode == 0 and 'OK' in r.stdout, f'chain stage ydc / dcOutOffset disagree:\n{r.stdout}{r.stderr}'
    print('PASS test_chain_stage_ydc')


if __name__ == '__main__':
    test_chain_stage_ydc()
