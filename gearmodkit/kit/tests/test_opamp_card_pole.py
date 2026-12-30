#!/usr/bin/env python3
"""The DK op-amp pole follows its .MODEL OPAMP card. Usage: test_opamp_card_pole.py <gmk.py>. Until 0.16.31 dk_setup read A0, GBW of the card for the device but stamped the pole
with the kit-wide pair (1e6, 10 MHz: tau 15.9 ms), so a card with another A0/GBW got a wrong open-loop gain and slew rate in dk, right ones in ngspice.
Cards NE5532, TL072, LM4562, NE5534 (single) of models/audio_std.lib: FR of dk vs `spice ac` (x1000 and x-100 stage, 20 Hz - 20 kHz, with and without rails) <= 0.05 dB; H2..H5 of `dk thd` vs `spice thd`
within the kit's harmonic gate; the emitted C++ has the card's pole and nulls with Python; without a card the matrices are the ones of the kit-wide pair, bit for bit."""
import math, os, re, shutil, subprocess, sys, tempfile, unittest
import numpy as np
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py'); LIB = os.path.join(KIT, 'models', 'audio_std.lib')
import dk_engine as dk
from gmk.core import A0, GBW, GMIN, OPAMP1, RW, ngspice_bin
from gmk.dk.setup import dk_setup
from gmk.spice import _harm_ok, fixtures, spice_deck
CARDS = ('NE5532', 'TL072', 'LM4562', 'NE5534')      # NE5534: single, its own pinout
# half A: x1000 non-inverting; half B: x-100 inverting
NET = '''.section MAIN 1
U1 {0} {0} 1=ONI 2=FA 3=IN 4=V- 5=0V 6=FB 7=OINV 8=V+
RG1 R 10 1=FA 2=0V
RF1 R 10k 1=ONI 2=FA
RG2 R 100 1=IN 2=FB
RF2 R 10k 1=OINV 2=FB
RL1 R 100k 1=ONI 2=0V
RL2 R 100k 1=OINV 2=0V
'''
SINGLE = '''.section MAIN 1
U1 {0} {0} 2=FA 3=IN 4=V- 6=ONI 7=V+
U2 {0} {0} 2=FB 3=0V 4=V- 6=OINV 7=V+
''' + NET.split('\n', 2)[2]
RAILS = 'V+\t-\trails\tt\t15\nV-\t-\trails\tt\t-15\n'
NG = bool(ngspice_bin())


def netlist(card): return (SINGLE if card in OPAMP1 else NET).format(card)


def csv(path):
    with open(path, encoding='utf-8') as f:
        return np.array([[float(x) for x in l.split(',')] for l in f if re.match(r'^-?\d', l)])


class OpampCardPole(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_pole_'); self.addCleanup(shutil.rmtree, self.td, True)
        self.map = self.put('m.tsv', RAILS)

    def put(self, name, text):
        p = os.path.join(self.td, name)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        return p

    def gmk(self, *a):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', cwd=self.td, timeout=100)
        if 'NOT RUN: no C++ compiler' in r.stderr: return None                      # the caller checks what is there, then skips
        self.assertEqual(r.returncode, 0, f'{a}\n{r.stdout[-1500:]}{r.stderr[-1500:]}'); return r.stdout

    def setup_dk(self, net, out, mp, models=LIB, lin='*'):
        return dk_setup(net, {'--board': None, '--set': '', '--close': '', '--gnd': '0V,GND', '--map': mp, '--models': models, '--load': '', '--in': 'IN', '--out': out,
                              '--f': '1000', '--ppc': '96', '--rs': '0', '--core': 'on', '--at': '', '--linearize': lin, '--print': ''})

    def fr_dev(self, card, out, mp, models=LIB):
        """max |dk - spice ac| in dB, 20 Hz - 20 kHz (spice always with the kit card)."""
        net = self.put(f'{card}.net', netlist(card)); f = os.path.join(self.td, 'ac.csv')
        self.gmk('spice', 'ac', net, '--models', LIB, '--in', 'IN', '--out', out, '--f', '20:20000:6', '--csv', f, *(['--map', mp] if mp else []))
        sp = csv(f); m = self.setup_dk(net, out, mp, models)['m']
        return float(np.max(np.abs(20 * np.log10(np.abs(dk.fr_s(m, sp[:, 0]))) - sp[:, 1])))

    @unittest.skipUnless(NG, 'NOT RUN: ngspice not installed')
    def test_fr_follows_card(self):
        for card in CARDS:
            for out in ('ONI', 'OINV'):
                for mp in (self.map, ''):
                    with self.subTest(card=card, out=out, rails=bool(mp)):
                        d = self.fr_dev(card, out, mp); self.assertLessEqual(d, 0.05, f'dk vs spice ac: {d:.3f} dB off')

    @unittest.skipUnless(NG, 'NOT RUN: ngspice not installed')
    def test_wrong_card_is_seen(self):
        """negative control: dk on a card with a tenth of the GBW must fail the 0.05 dB limit."""
        bad = self.put('bad.lib', '* gmk: UNVERIFIED src=test range="t"\n.MODEL NE5532 OPAMP (A0=1e5 GBW=1.2e6 VHR=2.0 SR=5e6)\n')
        for mp in (self.map, ''): self.assertGreater(self.fr_dev('NE5532', 'ONI', mp, bad), 0.05)

    @unittest.skipUnless(NG, 'NOT RUN: ngspice not installed')
    def test_thd_follows_card(self):
        for card in CARDS:
            with self.subTest(card=card):
                net = self.put(f'{card}.net', netlist(card)); a = [net, '--models', LIB, '--map', self.map, '--gnd', '0V,GND', '--in', 'IN', '--out', 'ONI', '--levels', '-42,-38']
                d, s = os.path.join(self.td, 'd.csv'), os.path.join(self.td, 's.csv')
                self.gmk('dk', 'thd', *a, '--csv', d); self.gmk('spice', 'thd', *a, '--ppc', '1024', '--csv', s)
                for x, y in zip(csv(d), csv(s)):
                    self.assertLessEqual(abs(x[2] - y[2]), 0.05, f'gain at {x[0]:g} dBu')
                    for h in range(3, 7): self.assertTrue(_harm_ok(x[h], y[h]), f'H{h - 1} at {x[0]:g} dBu: dk {x[h]:.2f}, spice {y[h]:.2f} dBc')

    def test_no_card_keeps_kit_pair(self):
        """no .MODEL OPAMP card: G, Q, Cd bit-identical to build() with the kit-wide A0, GBW and no per-op-amp pair."""
        net = self.put('n.net', NET.format('OPA2134'))
        for mp in (self.map, ''):
            S = self.setup_dk(net, 'ONI', mp, '', ''); m = S['m']; nl = {d['ref'] for d in S['devs']}
            self.assertEqual((bool(nl), m.get('gshift', 0.0)), (bool(mp), 0.0))
            r = dk.build(S['el'], ('IN', None), ('ONI', None), {'0V', 'GND'}, A0, GBW, GMIN, RW, vsrc=S['vs'], extra_nodes=[n for d in S['devs'] for n in d['n'].values()], nl_opamps=nl)
            for k in ('G', 'Q', 'Cd'): self.assertTrue(np.array_equal(m[k], r[k]), k)

    def test_each_opamp_its_own_pole(self):
        """a carded and a cardless op-amp in one netlist: one pole each, with rails and without."""
        net = self.put('mix.net', '.section MAIN 1\nU1 NE5532 NE5532 1=A 2=A 3=IN 4=V- 5=0V 6=NC 7=NC 8=V+\nU2 OPA2134 OPA2134 1=OUT 2=OUT 3=A 4=V- 5=0V 6=NC2 7=NC2 8=V+\nR1 R 10k 1=OUT 2=0V\n')
        for mp in (self.map, ''):
            m = self.setup_dk(net, 'OUT', mp)['m']; tau = {n: float(np.max(np.abs(q))) for n, q in zip(m['states'], m['Q'])}
            self.assertEqual((tau['opamp pole U1A'], tau['opamp pole U2A']), (1e5 / (2 * math.pi * 12e6), A0 / (2 * math.pi * GBW)))

    def test_impossible_card_is_one_line(self):
        """A0, GBW or SR of 0 or below: one FAIL line that names card and value, in every command that reads the card (was a traceback, or a curve at -600 dB)."""
        net = self.put('z.net', netlist('NE5534'))
        for par, v in (('A0', '0'), ('A0', '-5'), ('GBW', '0'), ('GBW', '-1e6'), ('SR', '0')):
            p = {'A0': '1e5', 'GBW': '10e6', 'VHR': '2', 'SR': '6e6', par: v}
            lib = self.put('z.lib', '* gmk: UNVERIFIED src=t range="t"\n.MODEL NE5534 OPAMP (' + ' '.join(f'{k}={x}' for k, x in p.items()) + ')\n')
            for cmd in (['dk', 'fr'], ['dk', 'op'], ['ac'], *([['spice', 'ac']] if NG else [])):
                with self.subTest(par=par, v=v, cmd=cmd):
                    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *cmd, net, '--models', lib, '--map', self.map, '--in', 'IN', '--out', 'ONI'], capture_output=True, text=True, encoding='utf-8', cwd=self.td, timeout=60)
                    e = r.stderr.strip(); self.assertNotEqual(r.returncode, 0, r.stdout[-300:]); self.assertEqual(len(e.splitlines()), 1, e[-400:])
                    self.assertRegex(e, r'^FAIL '); self.assertIn('NE5534', e); self.assertIn(f'{par}={float(v):g}', e)

    def test_card_without_pole_is_named(self):
        """a card that leaves out A0 or GBW ran silently on the kit-wide value: one WARN line names op-amp, card and value; a full card gets none."""
        net = self.put('w.net', netlist('NE5534')); full = {'A0': '1e5', 'GBW': '10e6', 'VHR': '2', 'SR': '6e6'}
        for gone, want in ((('GBW',), ['GBW 1e+07']), (('A0',), ['A0 1e+06']), (('A0', 'GBW'), ['A0 1e+06', 'GBW 1e+07']), ((), [])):
            lib = self.put('w.lib', '* gmk: UNVERIFIED src=t range="t"\n.MODEL NE5534 OPAMP (' + ' '.join(f'{k}={x}' for k, x in full.items() if k not in gone) + ')\n')
            with self.subTest(gone=gone):
                w = [l for l in self.setup_dk(net, 'ONI', self.map, lib)['head'] if 'WARN op-amp card' in l]; self.assertEqual(len(w), bool(gone), w)
                for x in want + ['U1 NE5534', 'U2 NE5534'] * bool(gone): self.assertIn(x, w[0])
                s = [l for l in spice_deck(net, None, {}, lib, fixtures([self.map])[0], {'0V', 'GND'}, [], 'V1 IN 0 0', '.op')[2] if 'WARN' in l]
                self.assertEqual(['# ' + l for l in s], w, 'spice says the same line as dk')

    def test_cpp_has_card_pole(self):
        net = self.put('c.net', NET.format('NE5532')); out = os.path.join(self.td, 'dsp')
        o = self.gmk('dk', 'verify-cpp', net, '--models', LIB, '--map', self.map, '--gnd', '0V,GND', '--in', 'IN', '--out', 'ONI', '--level', '-42', '--config', 'MAIN=', '--outdir', out)
        with open(os.path.join(out, 'gear_dk.h'), encoding='utf-8') as f:
            h = f.read()
        self.assertIn(repr(1e5 / (2 * math.pi * 12e6)), h); self.assertNotIn(repr(A0 / (2 * math.pi * GBW)), h)
        if o is None: print('NOT RUN: no C++ compiler, the null of the C++ core with Python (the emitted header is checked)'); self.skipTest('NOT RUN: no C++ compiler')
        nulls = [float(x) for x in re.findall(r'\bnull (-\d+\.\d+) dB', o)]
        self.assertTrue(nulls and max(nulls) <= -120, o[-1500:])

    def test_quad_tl074_poles_and_dip14_pinout(self):
        """TL074 (OPAMP4, DIP-14: 4=V+, 11=V-): ac.op_poles stamps A..D and spice_deck emits all four halves with rails."""
        from gmk.ac import op_poles
        qnet = self.put(
            'tl074.net',
            '.section MAIN 1\n'
            'U1 TL074 TL074 1=OA 2=MA 3=IN 4=V+ 5=0V 6=MB 7=OB 8=OC 9=MC 10=0V 11=V- 12=0V 13=MD 14=OD\n'
            'RFA R 10k 1=OA 2=MA\nRGA R 1k 1=MA 2=0V\n'
            'RFB R 10k 1=OB 2=MB\nRGB R 1k 1=OA 2=MB\n'
            'RFC R 10k 1=OC 2=MC\nRGC R 1k 1=OB 2=MC\n'
            'RFD R 10k 1=OD 2=MD\nRGD R 1k 1=OC 2=MD\n'
            'RL R 10k 1=OD 2=0V\n',
        )
        poles, _ = op_poles(qnet, 'MAIN', LIB)
        for h in 'ABCD':
            self.assertEqual(poles[f'U1{h}'], (2e5, 3e6))
        deck, sp_open, _ = spice_deck(qnet, 'MAIN', {}, LIB, fixtures([self.map])[0], {'0V'}, [], 'V1 IN 0 0', '.op')
        self.assertEqual(sp_open, [])
        for h in 'ABCD':
            self.assertIn(f'BU1{h} ', deck)
            self.assertIn(f'EU1{h} ', deck)
        self.assertIn('V_V+ V+ 0 15.0', deck)
        self.assertIn('V_V- V- 0 -15.0', deck)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1], warnings='ignore')
