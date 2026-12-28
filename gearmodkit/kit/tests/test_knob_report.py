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
        r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'bridge', 'n.net', *(() if '--models' in a else ('--models', 'm.lib')), '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--outdir', 'dsp', '--name', 'k', *a],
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

    def test_the_other_knobs_stay_where_set_puts_them(self):
        """P10 is not a half of P1: dropping it from --set turned the answer round (-6.0 -> -4.2 dB, louder; ngspice: 0.0 -> -4.2 dB)."""
        net = '.section MAIN 1\nR1 R 1k 1=IN 2=A\nR2 R 1.6k 1=A 2=0V\nP10 POT 1k HI=IN W=B LO=0V\nP1 POT 1M HI=A W=OUT LO=B\nR9 R 100MEG 1=OUT 2=0V\n'
        l = self.line(self.bridge(net, '--set', 'P1=0.5,P10=1'), 'P1'); self.assertRegex(l, r'1 kHz -?0\.0 -> \S+ -> -4\.2,'); self.assertIn('=> up is quieter', l)

    def test_a_transistor_stage_counts_with_its_gain(self):
        q = '* gmk: UNVERIFIED src=t range="t"\n.MODEL QX NPN (IS=1e-14 BF=200 VAF=100)\n'
        net = ('.section MAIN 1\nC1 C 10u 1=IN 2=B\nR1 R 47k 1=VP 2=B\nR2 R 10k 1=B 2=0V\nQ1 NPN QX C=C B=B E=E\nR3 R 4.7k 1=VP 2=C\nR4 R 1k 1=E 2=0V\nC2 C 10u 1=C 2=D\nP1 POT 100k HI=D W=OUT LO=0V\nR5 R 1M 1=OUT 2=0V\n')
        l = self.line(self.bridge(net, '--set', 'P1=0.5', rail='VP\t-\trail\tUNVERIFIED\t15\n', lib=q), 'P1')      # 4.7k || 100k || 1M over 1k + re = x4.3
        self.assertAlmostEqual(float(re.search(r'1 kHz \S+ -> \S+ -> (\S+?),', l).group(1)), 12.7, delta=0.4)

    def test_small_and_loud_disagree(self):
        """The threshold of a clipper ganged with a little load: 0.2 dB quieter at small level, 4 dB louder at full scale. The second is what the knob is for."""
        net = '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1M 1=OUT 2=0V\nD1 D DX A=OUT K=T\nR7 R 18k 1=OUT 2=T2\nP1A POT 1k HI=VP W=T LO=0V\nP1B POT 10k HI=T2 W=0V LO=0V\n'
        l = self.line(self.bridge(net, '--set', 'P1=0.5', '--vfs-in', '3', rail='VP\t-\trail\tUNVERIFIED\t5\n'), 'P1')
        self.assertIn('=> up changes little from end to end at small level, but louder on loud input', l)

    def test_a_position_that_oscillates_is_said(self):
        """A Wien bridge: gain 7 at one end (it whistles by itself, any gain figure is meaningless), 1 at the other."""
        net = ('.section MAIN 1\nRI R 100k 1=IN 2=P\nR1 R 16k 1=OUT 2=X\nC1 C 10n 1=X 2=P\nR2 R 16k 1=P 2=0V\nC2 C 10n 1=P 2=0V\nU1 TL072 TL072 1=OUT 2=M 3=P 4=V- 8=V+\nP1 POT 60k HI=OUT W=N LO=N\nR3 R 10k 1=M 2=0V\nR4 R 1 1=N 2=M\nR9 R 1M 1=OUT 2=0V\n')
        l = self.line(self.bridge(net, '--set', 'P1=1', '--models', os.path.join(KIT, 'models', 'audio_std.lib'), rail='V+\t-\trail\tUNVERIFIED\t15\nV-\t-\trail\tUNVERIFIED\t-15\n'), 'P1')
        self.assertIn('not stable at 0, 0.5', l); self.assertNotIn('=> up', l)

    def test_capacitors_in_series_are_not_an_oscillator(self):
        """A node between capacitors that no resistor holds: its time constant is 1e9 s, and the rounding on that scale looked like a growing root. """
        for net in ('.section MAIN 1\nP1 POT 10k HI=IN W=INP LO=0V\nC1 C 10u 1=INP 2=N0\nC2 C 10u 1=N0 2=N1\nC3 C 1n 1=N1 2=N2\nR4 R 100k 1=N2 2=N3\nC5 C 1000u 1=N3 2=OUT\nC6 C 10u 1=N1 2=0V\nC7 C 1u 1=N2 2=0V\nRB R 10k 1=OUT 2=0V\n',
                    '.section MAIN 1\nP1 POT 10k HI=IN W=INP LO=0V\nR1 R 10 1=INP 2=N0\nC2 C 22p 1=N0 2=N1\nC3 C 100u 1=N1 2=N2\nC4 C 100n 1=N2 2=N3\nR5 R 1MEG 1=N3 2=N4\nC6 C 1000u 1=N4 2=OUT\nL7 L 10m 1=OUT 2=0V\nRB R 10k 1=OUT 2=0V\n'):
            with self.subTest(net): self.assertNotIn('not stable', self.line(self.bridge(net, '--set', 'P1=0.5'), 'P1'))

    def test_no_release_where_nothing_stores_the_past(self):
        """A level pot before a clipper, no capacitor: the quiet note after the loud one is louder because the pot is up, not because anything recovers."""
        net = '.section MAIN 1\nR0 R 1k 1=IN 2=T\nP1 POT 2k HI=T W=W LO=X\nR2 R 6k 1=X 2=0V\nR1 R 1k 1=W 2=OUT\nD1 D DX A=OUT K=0V\nD2 D DX A=0V K=OUT\nR3 R 1M 1=OUT 2=0V\n'
        l = self.line(self.bridge(net, '--set', 'P1=0.5', '--vfs-in', '3'), 'P1'); self.assertIn('=> up is louder', l)
        for w in ('after a loud note', 'attack', 'but up is louder'): self.assertNotIn(w, l)

    def test_a_stage_silent_at_rest_is_not_dead(self):
        """Two diodes back to back in series: they pass only loud input. No switch is missing."""
        net = '.section MAIN 1\nD1 D DS A=IN K=A\nD2 D DS A=A K=IN\nP1 POT 10k HI=A W=OUT LO=0V\nR3 R 1M 1=OUT 2=0V\n'
        l = self.line(self.bridge(net, '--set', 'P1=0.5', '--vfs-in', '3', lib='* gmk: UNVERIFIED src=t range="t"\n.MODEL DS D (IS=1e-18 N=1)\n'), 'P1')
        self.assertNotIn('nothing reaches', l); self.assertIn('up is louder on loud input', l)

    def test_a_wildcard_that_also_holds_a_trimmer(self):
        net = '.section MAIN 1\nP1 POT 10k HI=IN W=A LO=0V\nR1 R 100k 1=A 2=B\nPT1 TRIMMER 10k HI=B W=OUT LO=0V\nR3 R 10MEG 1=OUT 2=0V\n'
        get = lambda st: self.line(self.bridge(net, '--set', st), 'P1'); self.assertEqual(get('P1=0.5,P*=1'), get('P1=0.5,PT1=1'))

    def test_no_signal_at_the_output_is_said(self):
        """A switch nobody set leaves the path open: that is not a knob that does nothing."""
        o = self.bridge(UP.replace('1=OUT 2=0V', '1=OUT 2=0V\nSW1 SWITCH - C=IN HI=IN2 LO=-').replace('R1 R 1k 1=IN ', 'R1 R 1k 1=IN2 '), '--set', 'P1=0.5'); self.assertIn('nothing reaches the output', self.line(o, 'P1'))

    def test_every_knob_once_and_the_name_the_user_gave(self):
        net = UP.replace('LO=0V', 'LO=B') + 'P2A POT 10k HI=B W=0V LO=0V\nP2B POT 10k HI=OUT W=X LO=X\nR5 R 10k 1=X 2=0V\n'
        o = self.bridge(net, '--set', 'P1=0.5,P2=0.5', '--names', 'P1=Volume'); self.assertIn('(Volume)', self.line(o, 'P1')); self.line(o, 'P2')

    def test_a_knob_that_hardly_moves_is_not_called_louder(self):
        """SSL R3 Makeup: 0.1 dB where the BOM says 0 to +20 dB. "Louder" would have hidden it."""
        l = self.line(self.bridge('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=X\nP1 POT 4k HI=X W=0V LO=0V\n', '--set', 'P1=0.5'), 'P1'); self.assertIn('=> up changes little', l)

    def test_no_knob_no_line_and_off(self):
        self.assertNotRegex(self.bridge(UP.replace('P1 POT 10k HI=A W=OUT LO=0V', 'R9 R 1k 1=A 2=OUT')), r'(?m)^knob')
        self.assertNotRegex(self.bridge(UP, '--set', 'P1=0.5', '--knob-report', 'off'), r'(?m)^knob')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].endswith('.py'): GMK = os.path.abspath(sys.argv.pop(1))
    unittest.main()
