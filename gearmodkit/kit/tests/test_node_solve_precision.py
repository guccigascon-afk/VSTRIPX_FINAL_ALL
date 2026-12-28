#!/usr/bin/env python3
"""The node matrix is solved to full precision at a high rate (Python and C++). Usage: test_node_solve_precision.py [gmk.py].
Transformers with coupling near 1, 100 uF capacitors, megohm bias, 384 kHz: plain LU left a relative error near 1e-8 in the state columns. The states carry 2 K x (rail volts, DC flux of a class-A
output transformer), so that error alone walked the output of a 1176LN 3e-5 V off its DC point: verify-cpp null -112 dB instead of -120. One refinement step (double-double residual) removes it.
Each column is judged against the same solve refined until it stops moving."""
import os, shutil, subprocess, sys, tempfile, unittest
import numpy as np
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools')); GMK = os.path.join(KIT, 'tools', 'gmk.py')
import dk_engine
from gmk import ospick
FS, LIMIT = 384000.0, 1e-13                              # largest error of a column over its largest entry
NET = '''.section MAIN 1
T1 XFMR 1.5811:1 P1_TOP=IN P1_BOTTOM=0V S1_TOP=T1S S1_BOTTOM=0V
R4 R 270 1=T1S 2=0V
C1 C 1u 1=T1S 2=PRE
R23A R 175k 1=PRE 2=VOL
R23B R 75k 1=VOL 2=0V
C8 C .15u 1=VOL 2=B4
Q4 NPN QX C=C4N B=B4 E=E4
R24 R 2.7M 1=C4N 2=B4
R25 R 2.7M 1=B4 2=0V
R26 R 68k 1=VL 2=C4N
R27 R 1.5k 1=E4 2=0V
R34 R 8.2k 1=V30 2=VL
C12 C 100u 1=VL 2=0V
C10 C 1u 1=C4N 2=B5
R29 R 1.2M 1=B5 2=BRN
R30 R 150k 1=B5 2=0V
Q5 NPN QX C=VL B=B5 E=B6
Q6 NPN QX C=BRN B=B6 E=WB
C14 C .033u 1=WB 2=0V
R32 R 39 1=WR 2=0V
T2 XFMR 20:1 P1_TOP=BRN P1_BOTTOM=V30 P2_TOP=OUT P2_BOTTOM=0V P3_TOP=FBW P3_BOTTOM=0V S1_TOP=WR S1_BOTTOM=WB
RT2F R 225 1=FBW 2=GREY
R28 R 27k 1=E4 2=GREY
R31 R 10k 1=E4 2=R31R
C13 C 270p 1=R31R 2=WR
R33 R 560 1=BRN 2=R33R
C15 C .0047u 1=R33R 2=GREY
C11 C 10p 1=B5 2=BRN
RL R 600 1=OUT 2=0V
'''
MAP = ('V30\t-\trail\tt\t30\n' + ''.join(f'{t}_{k}\t-\tfixture\tt\t{v}\n' for t, lm in (('T1', 3.1), ('T2', 2.3)) for k, v in (('LM', lm), ('DCR_P', 45), ('DCR_S', 12), ('K', 0.9999))))
LIB = '* gmk: UNVERIFIED src=t range="t"\n.MODEL QX NPN (IS=1e-14 BF=400 VAF=100)\n'
DUMP = '''#include <bits/stdc++.h>
#include <immintrin.h>
#define private public
#include "orc_dk.h"
int main() { static gmkdk::Model m; m.prepare(*orc::configs[0], %r, nullptr); m.rebuild(2 * %r);
    std::printf("%%d %%d\\n", m.M, m.nr); for (double x : m.X) std::printf("%%.17g\\n", x); return m.dcok ? 0 : 1; }''' % (FS, FS)


def worst(X, T): return float(np.max(np.abs(X - T).max(0) / np.abs(T).max(0)))


class NodeSolvePrecision(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_prec_'); self.addCleanup(shutil.rmtree, self.td, True)
        self.net, self.map, self.lib = self.put('n.net', NET), self.put('m.tsv', MAP), self.put('l.lib', LIB)

    def put(self, name, text):
        p = os.path.join(self.td, name)
        with open(p, 'w', encoding='utf-8') as f: f.write(text)
        return p

    def model(self):
        from gmk.dk.setup import dk_setup
        opt = {'--board': None, '--set': '', '--gnd': 'GND,0V', '--map': self.map, '--models': self.lib, '--load': '', '--in': 'IN', '--out': 'OUT', '--rs': '0', '--core': 'on', '--close': '', '--fit': '', '--linearize': '', '--f': '1000', '--ppc': 'auto'}
        m = dk_setup(self.net, opt)['model']; m.set_fs(FS); q = m.m
        A = q['G'] + m.K * q['Cd']; B = np.column_stack([q['bu'], q['bdc'], q['U'], m.Ni]); r = 1 / np.abs(A).max(1); As = A * r[:, None]; c = 1 / np.abs(As).max(0)
        T = np.zeros_like(B)
        for _ in range(6): T = T + np.linalg.solve(As * c, dk_engine.resid_dd(A, T, B) * r[:, None]) * c[:, None]
        return m, T, A, B

    def test_residual_is_exact_where_double_rounds(self):
        A, X = np.array([[1.0, 1e-17], [1e16, 1.0]]), np.array([[1.0], [1.0]])
        self.assertEqual(dk_engine.resid_dd(A, X, np.array([[1.0], [1e16]])).ravel().tolist(), [-1e-17, -1.0])

    def test_python(self):
        m, T, *_ = self.model(); self.assertLessEqual(worst(np.column_stack([m.Xu, m.Xdc, m.XU, m.XN]), T), LIMIT)

    def test_cpp(self):      # -ffp-contract=off: fused, K*C is rounded once and the reference would be of another matrix (measured: 6.6e-12, all of it from there)
        if not shutil.which('g++'): self.skipTest('NOT RUN: no g++ (the test reads private members)')
        m, T, *_ = self.model()
        r = ospick.emit_cmd(GMK, self.net, {'--set': '', '--gnd': 'GND,0V', '--map': self.map, '--models': self.lib, '--in': 'IN', '--out': 'OUT'}, self.td); self.assertEqual(r.returncode, 0, r.stderr[-600:])
        exe = os.path.join(self.td, 't.exe'); r = subprocess.run(['g++', '-std=c++17', '-O2', '-ffp-contract=off', '-I', self.td, self.put('t.cpp', DUMP), '-o', exe], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-900:])
        r = subprocess.run([exe], capture_output=True, text=True, timeout=100); self.assertEqual(r.returncode, 0); v = r.stdout.split(); M, nr = int(v[0]), int(v[1])
        X = np.array(v[2:], float).reshape(M, nr)[:, :T.shape[1]]; self.assertEqual(X.shape, T.shape); self.assertLessEqual(worst(X, T), LIMIT)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
