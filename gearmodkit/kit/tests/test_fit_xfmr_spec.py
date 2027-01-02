#!/usr/bin/env python3
"""dk fit --xfmr REF --spec "1% 0dBu 30Hz rs=600 rl=25k": <REF>_SAT from the line of the datasheet. Usage: test_fit_xfmr_spec.py <gmk.py>. Until 0.16.31 the user drew the test circuit by hand (a netlist,
a map, a target csv) and waited about 2 minutes per fit. Checks: a known SAT comes back within 5 %, the found SAT gives the THD of the spec in the circuit drawn by hand (`dk thd`) and in ngspice with
the core equation written here, every spec that cannot be met FAILS with its reason."""
import math, os, re, shutil, subprocess, sys, tempfile, time, unittest
import numpy as np
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); GMK = os.path.join(KIT, 'tools', 'gmk.py'); sys.path.insert(0, os.path.join(KIT, 'tools'))
from gmk.core import ngspice_bin
from gmk.dk.common import DK_TAU
NET = '''.section MAIN 1
R1 R 1k 1=IN 2=A
T1 XFMR 1:5 P1_TOP=A P1_BOTTOM=M P2_TOP=M P2_BOTTOM=0V S1_TOP=G S1_BOTTOM=0V
R2 R 100k 1=G 2=0V
T2 XFMR 1:2 P1_TOP=IN P1_BOTTOM=0V S1_TOP=OUT S1_BOTTOM=0V S2_TOP=X S2_BOTTOM=0V
R3 R 10k 1=OUT 2=0V
R4 R 10k 1=X 2=0V
'''
MAP = 'T1_LM\t-\tt\tt\t1.5\nT1_DCR_P\t-\tt\tt\t25\nT1_DCR_S\t-\tt\tt\t400\nT1_K\t-\tt\tt\t0.9999\nT2_LM\t-\tt\tt\t4\nT2_DCR_P\t-\tt\tt\t30\nT2_DCR_S\t-\tt\tt\t60\nT2_K\t-\tt\tt\t0.9999\n'
HAND = '''.section MAIN 1
RS R 600 1=GEN 2=PT
T1 XFMR 1:5 P1_TOP=PT P1_BOTTOM=PM P2_TOP=PM P2_BOTTOM=0V S1_TOP=SEC S1_BOTTOM=0V
RL R 25k 1=SEC 2=0V
'''


class XfmrSpec(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_xf_'); self.addCleanup(shutil.rmtree, self.td, True)
        self.net = self.put('n.net', NET); self.map = self.put('m.tsv', MAP)

    def put(self, name, text):
        p = os.path.join(self.td, name)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        return p

    def run_(self, *a):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', cwd=self.td, timeout=100); return r.returncode, r.stdout + r.stderr

    def fit(self, ref, *specs, map_=None, src=('--src', 'maker_sheet')):
        rc, o = self.run_('dk', 'fit', self.net, '--map', map_ or self.map, '--xfmr', ref, *[x for s in specs for x in ('--spec', s)], *src)
        m = re.search(rf'^{ref}_SAT\t-\t(.*)\t(?:UNVERIFIED|BOUND)\t(\S+)$', o, re.M); return rc, o, m

    def hand_thd(self, sat, lev, f, *extra):
        mp = self.put('h.tsv', MAP + f'T1_SAT\t-\tt\tt\t{sat}\n')
        rc, o = self.run_('dk', 'thd', self.put('h.net', HAND), '--map', mp, '--gnd', '0V', '--in', 'GEN', '--out', 'SEC', '--at', 'PT', '--f', str(f), '--levels', str(lev), *extra); self.assertEqual(rc, 0, o[-800:])
        return float([l for l in o.splitlines() if re.match(r'^-?\d', l)][0].split(',')[9])

    def test_known_core_comes_back(self):
        want = 0.006; thd = self.hand_thd(want, 4, 30, '--ppc', '1024'); self.assertTrue(0.3 < thd < 20, thd)
        t = time.time(); rc, o, m = self.fit('T1', f'{thd:.5f}% 4dBu 30Hz rs=600 rl=25k'); dt = time.time() - t
        self.assertEqual(rc, 0, o); self.assertIsNotNone(m, o); self.assertLess(abs(float(m[2]) / want - 1), 0.05, o); self.assertLess(dt, 60)
        self.assertIn('maker_sheet', m[1]); self.assertIn('4 dBu 30 Hz', m[1]); self.assertRegex(o, r'=> dk fit: T1_SAT = \S+ V\.s')
        self.assertLess(abs(self.hand_thd(float(m[2]), 4, 30, '--ppc', '1536') / thd - 1), 0.02)               # the hand-drawn circuit, finer step

    def test_several_specs_and_dbm(self):
        """0 dBm in 600 ohm = 0 dBu (-0.0 dB); the second spec is only checked, its error is printed; `<` marks a limit."""
        a, b = self.hand_thd(0.006, 0, 30, '--ppc', '1024'), self.hand_thd(0.006, 0, 50, '--ppc', '1024')
        rc, o, m = self.fit('T1', f'< {a:.4f} % 0 dBm@600 30 Hz rs=600 rl=25k', f'{2 * b:.4f}% 0dBu 50Hz rs=600 rl=25k'); self.assertEqual(rc, 0, o)
        self.assertLess(abs(float(m[2]) / 0.006 - 1), 0.05, o); self.assertRegex(o, r'check: .* 50 Hz .*-(4[89]|5[012])\.\d %'); self.assertIn('limit', m[1])
        self.assertRegex(o, r'(?m)^=> dk fit: .*limit.*does not determine T1_SAT'); self.assertNotIn('does not determine', self.fit('T1', '1% 4dBu 30Hz rs=600 rl=25k')[1])      # a point does

    def test_hysteresis_of_the_map_is_in_the_circuit(self):
        """C6: T1_HYST in the map was dropped without a word: the SAT found then gave another THD in the real circuit."""
        hy = 'T1_HYST\t-\tt\tt\t3e-3\n'; mp = self.put('hy.tsv', MAP + hy); rc, o, m = self.fit('T1', '1% 4dBu 30Hz rs=600 rl=25k', map_=mp); self.assertEqual(rc, 0, o); self.assertRegex(o, r'HYST 0\.003 A')
        from gmk.dk.common import thd_pct
        from gmk.dk.setup import dk_setup, dk_sweep
        def drawn(map_):                                        # THD of the hand-drawn circuit with that whole map, at the generator level that gives 4 dBu without the core
            q = {'--board': None, '--set': '', '--close': '', '--gnd': '0V', '--map': map_, '--models': None, '--load': '', '--in': 'GEN', '--out': 'SEC', '--f': '30', '--ppc': '512', '--rs': '0', '--at': 'PT', '--linearize': '', '--print': '', '--fit': ''}; net = self.put('h.net', HAND)
            amp = dk_sweep(dk_setup(net, {**q, '--core': 'off'}), [4], 30, 10, ('PT', None))[0][5]; return thd_pct(dk_sweep(dk_setup(net, {**q, '--core': 'on', '--fit': f'T1_SAT={m[2]}'}), [4], 30, 10, ('PT', None), [amp])[0][3])
        self.assertLess(abs(drawn(mp) - 1), 0.02); self.assertGreater(abs(drawn(self.map) - 1), 0.05, 'control: that SAT without T1_HYST gives another THD')

    def test_no_load_is_said_in_the_row(self):
        rc, o, m = self.fit('T1', '1% 4dBu 30Hz rs=600'); self.assertEqual(rc, 0, o); self.assertIn('rs 600 no load', m[1]); self.assertNotIn('rl 0', m[1])

    def test_the_inductance_check_does_not_hang_on_1_khz(self):
        """C6: LM = 0.01 H per winding takes 8 dB at 1 kHz from 600 ohm; compared with 1 kHz itself that was a loss of 0 dB and a confident SAT."""
        small = self.put('s.tsv', MAP.replace('T1_LM\t-\tt\tt\t1.5', 'T1_LM\t-\tt\tt\t0.01'))
        for f in ('1kHz', '2kHz'): rc, o, m = self.fit('T1', f'1% 4dBu {f} rs=600 rl=25k', map_=small); self.assertNotEqual(rc, 0, o); self.assertRegex(o, r'FAIL .*T1_LM = 0\.01 H is too small'); self.assertIsNone(m)
        rc, o, m = self.fit('T1', '1% 20dBu 1kHz rs=600 rl=25k'); self.assertEqual(rc, 0, 'control: the inductance of the map, same frequency\n' + o)

    @unittest.skipUnless(ngspice_bin(), 'NOT RUN: ngspice not installed')
    def test_ngspice_agrees(self):
        """T2 (one primary, load on S1, S2 open) at the found SAT in ngspice: flux = integral of the winding voltage, extra current LS/LM (sinh(flux/LS) - flux/LS) across the primary."""
        rc, o, m = self.fit('T2', '1% 10dBu 40Hz rs=150 rl=2k sec=S1'); self.assertEqual(rc, 0, o); ls = float(m[2]); f, A0 = 40, math.sqrt(2) * 0.7746 * 10 ** 0.5
        def run(A, core):
            deck = f'''* t2
V1 g 0 dc 0 sin(0 {A} {f})
RS g p 150
RP p pm 30
LP pm 0 4
R1 s sm 60
L1 sm 0 16
R2 x xm 60
L2 xm 0 16
RX x 0 1e9
K1 LP L1 0.9999
K2 LP L2 0.9999
K3 L1 L2 0.9999
RL s 0 2k
Bl 0 lam I=V(pm)
Cl lam 0 1 ic=0
Rleak lam 0 {DK_TAU}
{f"Bx p 0 I={ls / 4!r}*(sinh(V(lam)/{ls!r})-V(lam)/{ls!r})" if core else "Rnone p 0 1e12"}
.options reltol=1e-6 abstol=1e-12 vntol=1e-9
.tran {1 / f / 1024} {60 / f} 0 {1 / f / 1024}
.control
run
linearize v(p) v(s)
wrdata y.txt v(p) v(s)
.endc
.end
'''
            subprocess.run([ngspice_bin(), '-b', self.put('x.cir', deck)], cwd=self.td, capture_output=True, timeout=100); d = np.loadtxt(os.path.join(self.td, 'y.txt'))[-10240:]
            return [np.abs(np.fft.rfft(d[:, c])) / 5120 for c in (1, 3)]
        A = A0 * A0 / run(A0, False)[0][10]; h = run(A, True)[1][[10 * k for k in range(1, 8)]]
        self.assertLess(abs(100 * math.sqrt(sum(h[1:] ** 2)) / h[0] - 1.0), 0.03, 'THD in ngspice, spec 1 %')

    def test_connection_of_the_windings(self):
        """default = as wired in the netlist (T1: P1 and P2 in series) and said so; pri=parallel puts the whole level on each winding, so SAT doubles or more."""
        rc, o, m = self.fit('T1', '1% 4dBu 100Hz rs=600 rl=25k'); self.assertEqual(rc, 0, o); self.assertRegex(o, r'P1 \+ P2 in series')
        rc2, o2, m2 = self.fit('T1', '1% 4dBu 100Hz rs=600 rl=25k pri=parallel'); self.assertEqual(rc2, 0, o2); self.assertIn('P1 | P2 in parallel', o2); self.assertGreater(float(m2[2]), 1.6 * float(m[2]))

    def test_refusals(self):
        """negative controls: each gives FAIL with its own reason and prints no map row."""
        ok = '1% 4dBu 30Hz rs=600 rl=25k'; no = lambda n: self.put('x.tsv', ''.join(l + '\n' for l in MAP.splitlines() if not l.startswith(n)))
        small = self.put('s.tsv', MAP.replace('T1_LM\t-\tt\tt\t1.5', 'T1_LM\t-\tt\tt\t0.01')); ideal = self.put('i.tsv', MAP.replace('T1_DCR_P\t-\tt\tt\t25', 'T1_DCR_P\t-\tt\tt\t0'))
        for ref, spec, mp, src, why in (('T1', ok, no('T1_LM'), ('--src', 's'), r'T1_LM is not in the map'), ('T1', ok, small, ('--src', 's'), r'T1_LM = 0\.01 H is too small'), ('T9', ok, None, ('--src', 's'), r'T9 is not a transformer'),
                                        ('R1', ok, None, ('--src', 's'), r'R1 is not a transformer'), ('T1', '1% 4dBu 30Hz rl=25k', None, ('--src', 's'), r'rs='), ('T1', '1% 4dBm 30Hz rs=600', None, ('--src', 's'), r'dBm needs its ohms'),
                                        ('T1', '4dBu 30Hz rs=600', None, ('--src', 's'), r'THD'), ('T1', ok + ' foo', None, ('--src', 's'), r"'foo'"), ('T1', ok, None, (), r'--src'),
                                        ('T1', '1% 4dBu 30Hz rs=0 rl=25k', ideal, ('--src', 's'), r'cannot reach 1 %')):
            with self.subTest(spec=spec, ref=ref, why=why):
                rc, o, m = self.fit(ref, spec, map_=mp, src=src); self.assertNotEqual(rc, 0, o); self.assertRegex(o, r'FAIL .*' + why); self.assertIsNone(m, o); self.assertNotIn('Traceback', o)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1], warnings='ignore')
