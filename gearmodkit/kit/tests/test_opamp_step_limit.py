#!/usr/bin/env python3
"""Newton solves op-amps driven far past their rails at a real GBW. Usage: test_opamp_step_limit.py <gmk.py>. Three x-2.2 stages with a 120 MHz op-amp at 115 kHz left 96 of 6900 samples unsolved: a step could
jump the output stage (a saturated tanh) from one rail to the other and back for ever. Python: 0 lost, <= 30 iterations. C++ core: every sample solved on the same circuit with a diode."""
import os, re, shutil, subprocess, sys, tempfile, unittest
import numpy as np
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools')); GMK = os.path.join(KIT, 'tools', 'gmk.py')
from gmk import ospick
from gmk.core import build_cpp
STAGE = 'U{0} FASTAMP FASTAMP 2=N{0} 3=0V 4=V- 6={2} 7=V+\nRA{0} R 1k 1={1} 2=N{0}\nRB{0} R 2k2 1=N{0} 2={2}\n'
PULSES = '''#include "orc_dk.h"
#include <cstdio>
int main() { static gmkdk::Model m; long lost = 0, cycles = 0;
    for (double top : {100.0, 120.0, 150.0}) { m.prepare(*orc::configs[0], 96000.0, nullptr); long before = m.iters;
        for (int n = 0; n < 400000; ++n) { m.process(n % 4 == 1 || n % 4 == 2 ? top * n / 400000 : 0.0); cycles += m.iters - before >= 100; before = m.iters; }
        lost += m.fails; }
    std::printf("lost %ld cycles %ld\\n", lost, cycles); return 0; }'''

NOISE = '''#include "orc_dk.h"
#include <cstdio>
#include <cmath>
int main() { static gmkdk::Model m; long lost = 0, most = 0;
    for (double fs : {48000.0, 96000.0}) for (double a : {0.1, 1.0, 6.0, 20.0, 60.0}) { m.prepare(*orc::configs[0], fs, nullptr); unsigned r = 1; double lp = 0; const double w = 2 * 3.14159265358979323846 / fs;
        for (int n = 0; n < 100000; ++n) { r = r * 1664525u + 1013904223u; lp += 0.5 * (r / 4294967296.0 - 0.5 - lp); m.process(a * (0.6 * std::sin(w * 7000 * n) + 0.5 * lp + 0.3 * std::sin(w * 220 * n))); }
        lost += m.fails; most = m.maxit > most ? m.maxit : most; }
    std::printf("lost %ld most %ld\\n", lost, most); return 0; }'''


class StepLimit(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_lim_'); self.addCleanup(shutil.rmtree, self.td, True); w = self.put
        self.map = w('m.tsv', 'V+\t-\trails\tt\t16\nV-\t-\trails\tt\t-16\n'); self.lib = w('l.lib', '* gmk: UNVERIFIED src=t range="t"\n.MODEL FASTAMP OPAMP (A0=3548 GBW=120e6 VHR=2.5 SR=900e6)\n* gmk: UNVERIFIED src=t range="t"\n.MODEL DX D (IS=1e-14 N=1)\n')

    def put(self, name, text):
        p = os.path.join(self.td, name)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        return p

    def test_python(self):
        net = self.put('n.net', '.section MAIN 1\n' + STAGE.format(1, 'IN', 'A') + STAGE.format(2, 'A', 'B') + STAGE.format(3, 'B', 'OUT') + 'RL R 10k 1=OUT 2=0V\n')
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'dk', 'thd', net, '--models', self.lib, '--map', self.map, '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--f', '5000', '--ppc', '23', '--per', '60', '--levels', '10,20,30,40,50'],
                           capture_output=True, text=True, encoding='utf-8', timeout=100)
        self.assertEqual(r.returncode, 0, r.stderr[-600:]); m = re.search(r'max (\d+), not converged (\d+)', r.stdout); self.assertEqual(m[2], '0'); self.assertLessEqual(int(m[1]), 30)

    def test_cpp(self):
        if not (shutil.which('g++') or shutil.which('clang++') or shutil.which('cl')): self.skipTest('NOT RUN: no C++ compiler')
        net = self.put('n.net', '.section MAIN 1\nR1 R 10k 1=IN 2=N1\nR2 R 22k 1=N1 2=A\nU1 FASTAMP FASTAMP 2=N1 3=0V 4=V- 6=A 7=V+\nR3 R 1k 1=A 2=OUT\nD1 DIODE DX A=OUT K=MID\nR4 R 100k 1=MID 2=0V\nR5 R 10k 1=OUT 2=0V\n')
        opt = {'--board': None, '--set': '', '--gnd': '0V', '--map': self.map, '--models': self.lib, '--load': '', '--in': 'IN', '--out': 'OUT', '--rs': '0', '--core': 'on', '--close': '', '--fit': '', '--linearize': '', '--f': '1000', '--ppc': 'auto'}
        y, = ospick.oracle_runs(GMK, net, opt, 96000.0, [60 * np.sin(2 * np.pi * 5000 * np.arange(400) / 96000)])      # exits with FAIL when a sample is lost
        self.assertTrue(10 < np.abs(y).max() < 13.5)

    def test_cpp_kept_slopes(self):
        """C++ keeps the Jacobian while the steps shrink; Python renews it at every point. A step that landed just inside the anti-windup zone of stage 2 (another slope from there on) was thrown back by the
        kept one, 4 iterations each time round, for ever: MP566 pink noise at +5.23 dBu, sample 47582. Two x-2.2 stages take 600000 pulses of 0 .. 150 V, so that some land there: no sample may use 100 iterations."""
        if not (shutil.which('g++') or shutil.which('clang++') or shutil.which('cl')): self.skipTest('NOT RUN: no C++ compiler')
        net = self.put('n.net', '.section MAIN 1\n' + STAGE.format(1, 'IN', 'A') + STAGE.format(2, 'A', 'OUT') + 'RL R 10k 1=OUT 2=0V\n')
        r = ospick.emit_cmd(GMK, net, {'--set': '', '--gnd': '0V', '--map': self.map, '--models': self.lib, '--in': 'IN', '--out': 'OUT'}, self.td); self.assertEqual(r.returncode, 0, r.stderr[-600:])
        exe = os.path.join(self.td, 't.exe'); rc, log, _ = build_cpp(self.put('t.cpp', PULSES), exe, [self.td]); self.assertEqual(rc, 0, log[-600:])
        r = subprocess.run([exe], capture_output=True, text=True, timeout=100); self.assertEqual(r.stdout.split(), ['lost', '0', 'cycles', '0'], r.stdout)

    def test_cpp_fresh_slopes_after_12(self):
        """Two x-10 stages with the kit's NE5534 card, noise + 7 kHz + 220 Hz up to 60 V: on the kept slopes some samples ran all 100 iterations and were solved only by the damped retry. An op-amp circuit takes
        new slopes from iteration 12 on, as Python does at every point: no sample above 30."""
        if not (shutil.which('g++') or shutil.which('clang++') or shutil.which('cl')): self.skipTest('NOT RUN: no C++ compiler')
        stage = STAGE.replace('FASTAMP', 'NE5534').replace('2k2', '10k'); mp = self.put('m15.tsv', 'V+\t-\trails\tt\t15\nV-\t-\trails\tt\t-15\n')
        net = self.put('n.net', '.section MAIN 1\n' + stage.format(1, 'IN', 'A') + stage.format(2, 'A', 'OUT') + 'RL R 10k 1=OUT 2=0V\n')
        r = ospick.emit_cmd(GMK, net, {'--set': '', '--gnd': '0V', '--map': mp, '--models': os.path.join(KIT, 'models', 'audio_std.lib'), '--in': 'IN', '--out': 'OUT'}, self.td); self.assertEqual(r.returncode, 0, r.stderr[-600:])
        exe = os.path.join(self.td, 't.exe'); rc, log, _ = build_cpp(self.put('t.cpp', NOISE), exe, [self.td]); self.assertEqual(rc, 0, log[-600:])
        r = subprocess.run([exe], capture_output=True, text=True, timeout=100); m = re.fullmatch(r'lost (\d+) most (\d+)\s*', r.stdout); self.assertTrue(m, r.stdout + r.stderr)
        self.assertEqual(m[1], '0'); self.assertLessEqual(int(m[2]), 30)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1], warnings='ignore')
