#!/usr/bin/env python3
"""A suppressor grid (g3) the PENTODE model cannot see must stop the run, not pass in silence.

The kit PENTODE has four terminals (P G2 G K) and so assumes g3 at the cathode. Pin 7 of a 6AS6 / 5725 / 6AS6W / 6187 is a separate g3 (RCA 5725 4-57 p.1
"Pin 7 - Grid No.3"; Tung-Sol 6AS6 1959 p.2: at Eb = Ec2 = 120 V, Ec1 = -2 V the plate current is 5.2 mA at Ec3 = 0, 3.6 mA at -3 V, 10 uA at -10 V).
Until this guard `spice` and `dk` gave the same voltages for g3 at -10 V and g3 at the cathode, rc 0 and no word about the pin."""
import os
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
sys.path.insert(0, TOOLS)
from gmk.core import ngspice_bin  # noqa: E402

CORE = '(MU=24 EX=1.5 KG1=1200 KG2=3000 KP=150 KVB=20)'      # arbitrary numbers to make the part run; not a fit of any tube
LIB = ''.join(f'* gmk: UNVERIFIED src=test\n.MODEL {m} PENTODE {CORE}\n' for m in ('6AS6', '5725_X', '6AS6W', '6187', 'EFX', 'X16187'))
NET = '''.section MAIN 1
J1 EDGE IO 1=IN 2=OUT 3=0V 4=B1 5=NEG
C1 C 100n 1=IN 2=G
RG R 220k 1=G 2=0V
{tube}
RP R 5k 1=B1 2=P
RK R 220 1=K 2=0V
RG3 R 100k 1=S 2=NEG
C2 C 100n 1=P 2=OUT
RL R 1M 1=OUT 2=0V
'''
MAP = 'B1\t-\trail\tt\t120\nNEG\t-\tsuppressor bias\tt\t-10\n'


class PentodeG3Guard(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix='gmk_g3_')
        self.addCleanup(td.cleanup)
        self.td = td.name

    def put(self, name, text):
        path = os.path.join(self.td, name)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(text)
        return path

    def run_gmk(self, cmd, tube, extra=()):
        a = [self.put('t.net', NET.format(tube=tube)), '--models', self.put('t.lib', LIB), '--map', self.put('t.tsv', MAP), '--in', 'IN', '--out', 'OUT']
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', os.path.join(TOOLS, 'gmk.py'), *cmd, *a, *extra],
                           capture_output=True, text=True, encoding='utf-8', cwd=self.td, timeout=100)
        return r.returncode, r.stdout + r.stderr

    def paths(self):
        """every way a netlist becomes numbers; `spice deck` needs no ngspice"""
        return ((('spice', 'deck'), ()), (('dk', 'op'), ()), (('dk', 'emit'), ('--config', 'A=', '--name', 't', '--outdir', os.path.join(self.td, 'e'))))

    def refused(self, tube, *want):
        for cmd, extra in self.paths():
            with self.subTest(cmd=' '.join(cmd), tube=tube):
                rc, out = self.run_gmk(cmd, tube, extra)
                self.assertNotEqual(rc, 0, f'g3 ignored in silence:\n{out[-600:]}')
                for w in ('FAIL V2', 'G3', *want):
                    self.assertIn(w, out)
                self.assertNotIn('Traceback', out)
        self.assertFalse(os.path.exists(os.path.join(self.td, 'e', 't_dk.h')), 'dk emit wrote a header')

    def accepted(self, tube):
        for cmd, extra in self.paths():
            with self.subTest(cmd=' '.join(cmd), tube=tube):
                rc, out = self.run_gmk(cmd, tube, extra)
                self.assertEqual(rc, 0, out[-600:])

    def test_g3_on_its_own_node_is_refused(self):
        self.refused('V2 PENTODE 6AS6 P=P G2=B1 G=G G3=S K=K', 'on node S', 'cathode node K')

    def test_g3_on_its_own_node_is_refused_for_any_pentode(self):
        self.refused('V2 PENTODE EFX P=P G2=B1 G=G G3=S K=K', 'on node S')

    def test_g3_at_ground_under_a_raised_cathode_is_refused(self):
        self.refused('V2 PENTODE 6AS6 P=P G2=B1 G=G G3=0V K=K', 'on node 0V')

    def test_lower_case_and_open_g3_are_refused(self):
        self.refused('V2 PENTODE EFX P=P G2=B1 G=G g3=S K=K', 'on node S')
        self.refused('V2 PENTODE EFX P=P G2=B1 G=G G3=- K=K', 'not connected')

    def test_dual_control_tube_without_g3_names_pin_7(self):
        for val in ('6AS6', '5725_X', '6AS6W', '6187'):
            self.refused(f'V2 PENTODE {val} P=P G2=B1 G=G K=K', 'pin 7')
        self.refused('V2 PENTODE 6AS6 P=P G2=B1 G=G K=K 7=S', 'pin 7')          # base pin number instead of the name
        self.refused('V2 PENTODE 6AS6 1=G 2=K 5=P 6=B1 7=S', 'pin 7')

    def test_g3_at_the_cathode_and_ordinary_pentodes_still_run(self):
        self.accepted('V2 PENTODE 6AS6 P=P G2=B1 G=G G3=K K=K')
        self.accepted('V2 PENTODE 6AS6 P=P G2=B1 G=G G3=GND K=0V')              # two names of the ground node
        self.accepted('V2 PENTODE EFX P=P G2=B1 G=G K=K')
        self.accepted('V2 PENTODE X16187 P=P G2=B1 G=G K=K')                    # a longer number that only ends in 6187

    @unittest.skipUnless(ngspice_bin(), 'ngspice not installed')
    def test_live_ngspice_op(self):
        rc, out = self.run_gmk(('spice', 'op'), 'V2 PENTODE 6AS6 P=P G2=B1 G=G G3=S K=K')
        self.assertNotEqual(rc, 0, f'g3 at -10 V ignored in silence:\n{out[-600:]}')
        self.assertIn('G3', out)
        rc, out = self.run_gmk(('spice', 'op'), 'V2 PENTODE 6AS6 P=P G2=B1 G=G G3=K K=K')
        self.assertEqual(rc, 0, out[-600:])
        self.assertIn('v(p) = ', out)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
