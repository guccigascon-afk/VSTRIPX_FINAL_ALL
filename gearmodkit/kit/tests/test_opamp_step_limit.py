#!/usr/bin/env python3
"""Newton solves op-amps driven far past their rails at a real GBW. Usage: test_opamp_step_limit.py <gmk.py>. Three x-2.2 stages with a 120 MHz op-amp at 115 kHz left 96 of 6900 samples unsolved: a step could
jump the output stage (a saturated tanh) from one rail to the other and back for ever. Python: 0 lost, <= 30 iterations. C++ core: every sample solved on the same circuit with a diode."""
import os, re, shutil, subprocess, sys, tempfile, unittest
import numpy as np
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools')); GMK = os.path.join(KIT, 'tools', 'gmk.py')
from gmk import ospick
STAGE = 'U{0} FASTAMP FASTAMP 2=N{0} 3=0V 4=V- 6={2} 7=V+\nRA{0} R 1k 1={1} 2=N{0}\nRB{0} R 2k2 1=N{0} 2={2}\n'


class StepLimit(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_lim_'); self.addCleanup(shutil.rmtree, self.td, True); w = self.put
        self.map = w('m.tsv', 'V+\t-\trails\tt\t16\nV-\t-\trails\tt\t-16\n'); self.lib = w('l.lib', '* gmk: UNVERIFIED src=t range="t"\n.MODEL FASTAMP OPAMP (A0=3548 GBW=120e6 VHR=2.5 SR=900e6)\n* gmk: UNVERIFIED src=t range="t"\n.MODEL DX D (IS=1e-14 N=1)\n')

    def put(self, name, text): p = os.path.join(self.td, name); open(p, 'w', encoding='utf-8').write(text); return p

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


if __name__ == '__main__': unittest.main(argv=sys.argv[:1], warnings='ignore')
