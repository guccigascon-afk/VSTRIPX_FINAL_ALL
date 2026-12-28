#!/usr/bin/env python3
"""dk bridge says what each knob does from one end to the other. Before: a pot drawn the other way round (HI and LO swapped) or a drive pot that works by its track was only found by turning it in the DAW.
Usage: test_knob_report.py [gmk.py]"""
import os, re, shutil, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(KIT); GMK = os.path.join(KIT, 'tools', 'gmk.py')
LIB = '* gmk: UNVERIFIED src=t range="t"\n.MODEL DX D (IS=2.5n N=1.75)\n'
UP = '.section MAIN 1\nR1 R 1k 1=IN 2=A\nP1 POT 10k HI=A W=OUT LO=0V\nR2 R 1M 1=OUT 2=0V\n'


class Knobs(unittest.TestCase):
    def bridge(self, net, *a, rail='#\n', lib=''):
        td = tempfile.mkdtemp(prefix='gmk_knb_'); self.addCleanup(shutil.rmtree, td, True)
        shutil.copytree(os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4'), os.path.join(td, 'dsp'))
        for fn, text in (('n.net', net), ('m.lib', LIB + lib), ('m.tsv', rail)):
            with open(os.path.join(td, fn), 'w', encoding='utf-8') as f: f.write(text)
        r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'bridge', 'n.net', '--models', 'm.lib', '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--outdir', 'dsp', '--name', 'k', *a],
                           cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-900:]); return r.stdout

    def line(self, out, knob):
        m = re.findall(rf'(?m)^knob {knob}\b.*$', out); self.assertEqual(len(m), 1, out); return m[0]

    def test_louder_and_the_same_pot_drawn_the_other_way(self):
        a = self.line(self.bridge(UP, '--set', 'P1=0.5'), 'P1'); self.assertIn('=> up is louder', a)
        # 10k track under 1k, 1M load: at 1 the output is 10k||1M / (1k + 10k||1M) = -0.84 dB
        self.assertAlmostEqual(float(re.search(r'1 kHz \S+ -> \S+ -> (\S+?),', a).group(1)), -0.84, delta=0.06)
        b = self.line(self.bridge(UP.replace('HI=A W=OUT LO=0V', 'HI=0V W=OUT LO=A'), '--set', 'P1=0.5'), 'P1'); self.assertIn('=> up is quieter', b)

    def test_tone_knob(self):
        net = '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nP1 RHEOSTAT 100k 1=OUT 2=X\nC1 C 10n 1=X 2=0V\nR2 R 1M 1=OUT 2=0V\n'
        o = self.bridge(net.replace('RHEOSTAT 100k 1=OUT 2=X', 'POT 100k HI=OUT W=X LO=X'), '--set', 'P1=0.5'); l = self.line(o, 'P1'); self.assertRegex(l, r'=> up gives less treble')
        m = [float(x) for x in re.search(r'100 Hz (\S+) -> (\S+) -> (\S+?),', l).groups()]; self.assertLess(max(m) - min(m), 0.5, 'the bass does not move')

    def test_a_knob_that_only_moves_the_clipping_level(self):
        # the diode hangs on a voltage the pot sets: nothing at small level, the clipping level moves
        net = '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1M 1=OUT 2=0V\nD1 D DX A=OUT K=T\nP1 POT 1k HI=VP W=T LO=0V\n'
        l = self.line(self.bridge(net, '--set', 'P1=0.5', '--vfs-in', '3', rail='VP\t-\trail\tUNVERIFIED\t5\n'), 'P1')
        self.assertRegex(l, r'loud 1 kHz: start \S+ -> \S+, end \S+ -> \S+, 20 ms after'); self.assertIn('=> up is louder on loud input', l)

    def test_a_knob_that_does_nothing_is_said(self):
        l = self.line(self.bridge(UP + 'P2 POT 10k HI=IN W=N LO=0V\nR8 R 1M 1=N 2=0V\n', '--set', 'P1=0.5,P2=0.5'), 'P2'); self.assertIn('no change', l)

    def test_attack_and_release_knobs(self):
        """A diode charges C1 through P1, P2 and the lamp empty it; the lamp turns the signal down. HI and W tied: at 1 the pot is a short, so up = faster."""
        net = ('.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 1M 1=OUT 2=0V\nD1 D DX A=IN K=X\nP1 POT 3k HI=Y W=X LO=X\nR3 R 200 1=Y 2=DET\nC1 C 2u 1=DET 2=0V\n'
               'R4 R 68k 1=DET 2=LA\nU1 OPTO CELL CP=LA CN=0V A=OUT B=0V\nP2 POT 100k HI=Z W=DET LO=DET\nR5 R 1k 1=Z 2=0V\n')
        cell = '* gmk: UNVERIFIED src=t range="t"\n.MODEL CELL OPTO (IS_LED=1e-12 N_LED=2.0 R_LED=100 I_REF=0.0003 R_DARK=1e6 R_ON=2k GAMMA=1.0 TAU_A=0.0005 TAU_R=0.001)\n'
        o = self.bridge(net, '--set', 'P1=0.5,P2=0.5', '--vfs-in', '10', lib=cell)
        self.assertIn('(faster attack)', self.line(o, 'P1')); self.assertIn('comes back faster after a loud note', self.line(o, 'P2'))

    def test_every_knob_once_and_the_name_the_user_gave(self):
        net = UP.replace('LO=0V', 'LO=B') + 'P2A POT 10k HI=B W=0V LO=0V\nP2B POT 10k HI=OUT W=X LO=X\nR5 R 10k 1=X 2=0V\n'
        o = self.bridge(net, '--set', 'P1=0.5,P2=0.5', '--names', 'P1=Volume'); self.assertIn('(Volume)', self.line(o, 'P1')); self.line(o, 'P2')

    def test_no_knob_no_line_and_off(self):
        self.assertNotRegex(self.bridge(UP.replace('P1 POT 10k HI=A W=OUT LO=0V', 'R9 R 1k 1=A 2=OUT')), r'(?m)^knob')
        self.assertNotRegex(self.bridge(UP, '--set', 'P1=0.5', '--knob-report', 'off'), r'(?m)^knob')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].endswith('.py'): GMK = os.path.abspath(sys.argv.pop(1))
    unittest.main()
