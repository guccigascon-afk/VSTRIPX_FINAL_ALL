#!/usr/bin/env python3
"""The LINEAR paths take each op-amp's A0, GBW from its .MODEL OPAMP card too, and audit-diff compares them. Usage: test_linear_card_pole.py <gmk.py>.
Until 0.16.31 `gmk ac --models`, `dk fr|ir` and the anchor metric fr_db used the kit-wide pair (1e6, 10 MHz) whatever the card said (NE5532 x1000, no rails: 1.2 dB off at 20 kHz),
and audit-diff LAYER 1B (gmk ac vs ngspice .ac) printed SKIPPED on every netlist, one R and one C included: it found the `*` of its own legend."""
import os, re, shutil, subprocess, sys, tempfile, unittest
import numpy as np
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py'); LIB = os.path.join(KIT, 'models', 'audio_std.lib')
from gmk.core import ngspice_bin
NET = '''.section MAIN 1
U1 {0} {0} 1=ONI 2=FA 3=IN 4=V- 5=0V 6=FB 7=OINV 8=V+
RG1 R 10 1=FA 2=0V
RF1 R 10k 1=ONI 2=FA
RG2 R 100 1=IN 2=FB
RF2 R 10k 1=OINV 2=FB
RL1 R 100k 1=ONI 2=0V
RL2 R 100k 1=OINV 2=0V
'''
RAILS = 'V+\t-\trails\tt\t15\nV-\t-\trails\tt\t-15\n'
RC = '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nC1 C 10n 1=OUT 2=0V\n'
needs_ng = unittest.skipUnless(ngspice_bin(), 'NOT RUN: ngspice not installed')


class LinearCardPole(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_lin_'); self.addCleanup(shutil.rmtree, self.td, True)
        self.map = self.put('m.tsv', RAILS)

    def put(self, name, text):
        p = os.path.join(self.td, name)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        return p

    def run_(self, *a, gmk=GMK):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', gmk, *a], capture_output=True, text=True, encoding='utf-8', cwd=self.td, timeout=100)
        return r.returncode, r.stdout + r.stderr

    def csv(self, *a):
        f = os.path.join(self.td, 'x.csv'); rc, o = self.run_(*a, '--csv', f); self.assertEqual(rc, 0, f'{a}\n{o[-1500:]}')
        with open(f, encoding='utf-8') as fh:
            return np.array([[float(x) for x in l.split(',')] for l in fh if re.match(r'^-?\d', l)])

    def layer1b(self, o): return o.split('=== LAYER 1B')[1].split('=== LAYER 1C')[0]

    # ---- gmk ac, dk fr, anchor fr_db
    @needs_ng
    def test_ac_and_dk_fr_follow_card(self):
        for card in ('NE5532', 'TL072', 'LM4562'):
            net = self.put(f'{card}.net', NET.format(card))
            for out in ('ONI', 'OINV'):
                q = ['--models', LIB, '--in', 'IN', '--out', out]; sp = self.csv('spice', 'ac', net, *q, '--f', '20:20000:6')
                n = f'20:{sp[-1, 0]}:{len(sp)}'
                for cmd in (['ac', net], ['dk', 'fr', net, '--os', '64']):
                    with self.subTest(card=card, out=out, cmd=cmd[0]):
                        d = self.csv(*cmd, *q, '--f', n); self.assertLess(float(np.max(np.abs(d[:, 0] / sp[:, 0] - 1))), 1e-3)
                        dev = float(np.max(np.abs(d[:, 1] - sp[:, 1]))); self.assertLessEqual(dev, 0.05, f'{" ".join(cmd[:1])} vs spice ac: {dev:.3f} dB off')

    def test_card_is_named_in_the_header(self):
        net = self.put('n.net', NET.format('NE5532'))
        for cmd in (['ac'], ['dk', 'fr'], ['dk', 'ir']):
            rc, o = self.run_(*cmd, net, '--models', LIB, '--in', 'IN', '--out', 'ONI', '--csv', os.path.join(self.td, 'h.csv'))
            self.assertEqual(rc, 0, o[-800:]); self.assertRegex(o, r'card: U1 A0 100000 GBW 1\.2e\+07', cmd)

    def test_ac_sens_uses_the_card(self):
        """the --sens base and its moved runs are the same circuit: an NE5532 x1000 stage is not `audible` on a part that does nothing."""
        net = self.put('n.net', NET.format('NE5532')); rc, o = self.run_('ac', net, '--models', LIB, '--in', 'IN', '--out', 'ONI', '--sens', '1%')
        self.assertEqual(rc, 0, o[-800:]); self.assertRegex(o, r'RL1 +1e\+05 +0\.000 +0\.000 +0\.000')

    def test_no_card_same_output(self):
        """no .MODEL OPAMP card for the part: --models changes nothing, byte for byte."""
        net = self.put('n.net', NET.format('OPA2134'))
        for cmd in (['ac'], ['dk', 'fr'], ['dk', 'ir']):
            a = [*cmd, net, '--in', 'IN', '--out', 'ONI']; r0, o0 = self.run_(*a); r1, o1 = self.run_(*a, '--models', LIB)
            self.assertEqual((r0, r1), (0, 0), o1[-800:]); self.assertEqual(o0, o1)

    @needs_ng
    def test_anchor_fr_db_follows_card(self):
        """targets = what ngspice gives with the card; fr_db must meet them at tol 0.05 dB, and miss them with a card of a tenth of the GBW."""
        net = self.put('n.net', NET.format('NE5532')); sp = self.csv('spice', 'ac', net, '--models', LIB, '--in', 'IN', '--out', 'ONI', '--f', '20:20000:6')
        want = sp[-1, 1]; f = sp[-1, 0]
        tg = self.put('t.tsv', f'# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\nA1\tfr_db\tholdout\tf={f};in=IN;out=ONI\t-40\t{want:.4f}\t0.05\tti_ne5532_slos075k\tap_bench\tngspice\n')
        bad = self.put('bad.lib', '* gmk: UNVERIFIED src=test range="t"\n.MODEL NE5532 OPAMP (A0=1e5 GBW=1.2e6 VHR=2.0 SR=5e6)\n')
        a = ['anchor', net, '--targets', tg, '--in', 'IN', '--out', 'ONI']
        rc, o = self.run_(*a, '--models', LIB); self.assertEqual(rc, 0, o[-1500:]); self.assertRegex(o, r'PASS A1\b')
        rc, o = self.run_(*a, '--models', bad); self.assertEqual(rc, 1); self.assertRegex(o, r'FAIL A1 +fr_db')

    # ---- audit-diff LAYER 1B
    @needs_ng
    def test_layer_1b_runs(self):
        supply = '.section MAIN 1\nR1 R 10k 1=V+ 2=OUT\nR2 R 10k 1=OUT 2=0V\nC1 C 100n 1=IN 2=OUT\n'            # bias from a rail: a rail is AC ground
        for name, text, a in (('rc', RC, []), ('rc loaded', RC, ['--load', 'OUT,0V=10k']), ('rail divider', supply, ['--map', self.map]),
                              ('NE5532', NET.format('NE5532').replace('ONI', 'OUT'), ['--models', LIB, '--map', self.map])):
            with self.subTest(name):
                rc, o = self.run_('audit-diff', self.put('d.net', text), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--levels', '-50', *a)
                b = self.layer1b(o); self.assertNotIn('SKIPPED', b); self.assertRegex(b, r'max \|dB_diff\| = 0\.0'); self.assertEqual(rc, 0, o[-1500:])

    @needs_ng
    def test_layer_1b_fails_on_a_different_fr(self):
        """negative control: a kit copy whose linear solver has 10 % more C must FAIL in LAYER 1B, and only there."""
        k = os.path.join(self.td, 'kit'); shutil.copytree(os.path.join(KIT, 'tools'), os.path.join(k, 'tools'), ignore=shutil.ignore_patterns('__pycache__')); shutil.copy(os.path.join(KIT, 'VERSION'), k)
        p = os.path.join(k, 'tools', 'gmk', 'ac.py')
        with open(p, encoding='utf-8') as fh:
            s = fh.read()
        self.assertEqual(s.count('s * e[4])'), 2)
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(s.replace("stamp(e[2], e[3], s * e[4])", "stamp(e[2], e[3], 1.1 * s * e[4])"))
        rc, o = self.run_('audit-diff', self.put('d.net', RC), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--levels', '0', gmk=os.path.join(k, 'tools', 'gmk.py'))
        self.assertEqual(rc, 1, o[-1500:]); self.assertIn('FAIL', self.layer1b(o)); self.assertIn('=> FAIL audit-diff (1 row(s) above tolerance)', o)

    @needs_ng
    def test_layer_1b_compares_a_transistor_or_diode_too(self):
        net = self.put('d.net', '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nD1 DIODE 1N4148 A=OUT K=0V\n')
        rc, o = self.run_('audit-diff', net, '--models', LIB, '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--levels', '-10')
        self.assertNotIn('SKIPPED', self.layer1b(o)); self.assertRegex(self.layer1b(o), r'max \|dB_diff\| = 0\.0000\d dB .*solver'); self.assertEqual(rc, 0, o[-1500:])
        self.assertEqual(o.strip().splitlines()[-1], '=> PASS audit-diff')      # the verdict line is the one people read

    @needs_ng
    def test_close_does_not_switch_layer_1b_off(self):
        """C5: --close exists in `gmk ac` only, so LAYER 1B was skipped and the run still ended in a plain PASS. Neither side gets the link now: both see the circuit of LAYER 1A and 1C."""
        rc, o = self.run_('audit-diff', self.put('d.net', RC), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--levels', '-50', '--close', 'R1:1-2')
        b = self.layer1b(o); self.assertNotIn('SKIPPED', b); self.assertRegex(b, r'max \|dB_diff\| = 0\.0'); self.assertRegex(o, r'(?m)^WARN --close R1:1-2'); self.assertEqual(rc, 0, o[-1500:]); self.assertEqual(o.strip().splitlines()[-1], '=> PASS audit-diff')

    @needs_ng
    def test_layer_1b_macromodel_is_a_model_gap(self):
        """an op-amp .SUBCKT that is slower than the generic op-amp of dk and gmk ac: the solver agrees, the FR gap is named (rule of LAYER 1C)."""
        lib = self.put('sub.lib', '* gmk: UNVERIFIED src=test range="t"\n.SUBCKT OPA134 1 2 3 4 5\nG1 0 x 1 2 1\nR1 x 0 1e6\nC1 x 0 {1/(2*3.14159265*1e6)}\nE1 5 0 x 0 1\n.ENDS\n')
        net = self.put('d.net', '.section MAIN 1\nU1 OPA134 OPA134 6=OUT 2=FB 3=IN 4=V- 7=V+\nR1 R 10k 1=OUT 2=FB\nR2 R 100 1=FB 2=0V\nR3 R 100k 1=OUT 2=0V\n')
        rc, o = self.run_('audit-diff', net, '--models', lib, '--map', self.map, '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--levels', '-50', '--f', '100')
        b = self.layer1b(o); self.assertNotIn('SKIPPED', b); self.assertRegex(b, r'solver\n'); self.assertRegex(b, r'model +FAIL')
        self.assertEqual(rc, 1); self.assertRegex(o, r'=> MODEL GAP audit-diff: solver PASS; the full cards differ at FR')


if __name__ == '__main__': unittest.main(argv=sys.argv[:1], warnings='ignore')
