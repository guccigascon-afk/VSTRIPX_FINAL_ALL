#!/usr/bin/env python3
"""fit_curve.py opto: LED + LDR card from R(I), turn-off, turn-on and LED tables. Real graphs: the VTL5C3 files of the kit. Table only: the four printed numbers of the NSL-32 sheet."""
import csv, math, os, re, shutil, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools'))
import numpy as np
import dk_engine as dk
FIT, CUR = os.path.join(KIT, 'tools', 'fit_curve.py'), os.path.join(KIT, 'models', 'curves')
NG = shutil.which('ngspice') or shutil.which('ngspice_con')


def run(*a): return subprocess.run([sys.executable, '-I', FIT, *a], capture_output=True, text=True, timeout=200)
def graph(name):
    with open(os.path.join(CUR, name), encoding='utf-8') as f: return [list(map(float, l)) for l in csv.reader(x for x in f if x[:1].isdigit())]


class Opto(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(prefix='gmk_opto_'); self.addCleanup(shutil.rmtree, self.d, True)

    def table(self, name, head, rows):
        p = os.path.join(self.d, name)
        with open(p, 'w') as f: f.write(f'# src=S1 page=1 method=table\n{head}\n' + ''.join(','.join('%.7g' % x for x in r) + '\n' for r in rows))
        return p

    @staticmethod
    def cell(c, i, t): u = i * ((1 - c['W2']) * math.exp(-t / c['TAU_R']) + c['W2'] * math.exp(-t / (c['TAU_R2'] or 1))); x = (u / c['I_REF']) ** c['GAMMA']; return 1 / (1 / c['R_DARK'] + x / (c['R_ON'] + c['R_MIN'] * x))

    def card(self, r):
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); p = os.path.join(self.d, 'm.lib')
        with open(p, 'w') as f: f.write(r.stdout)
        k, v = dk.parse_models(p)['CELL']; self.assertEqual(k, 'opto'); return dict(dk.OPTO_DEF, **v)

    def test_known_cell_comes_back(self):
        I = np.geomspace(1e-4, .02, 12); t = np.linspace(.002, .3, 25); q = dict(R_ON=900., R_MIN=250., GAMMA=1.25, TAU_A=.004, TAU_R=.02, TAU_A2=.03, TAU_R2=.12, W2=.3)
        def r(u): x = (u / .01) ** q['GAMMA']; return 1 / (1e-7 + x / (q['R_ON'] + q['R_MIN'] * x))
        mix = lambda i, t, a, b: i * ((1 - q['W2']) * np.exp(-t / a) + q['W2'] * np.exp(-t / b))
        c = self.card(run('opto', self.table('ri.csv', 'i_a,r_ohm', [(0, 1e7), *zip(I, r(I))]), '--name', 'CELL', '--src', 'S1',
                          '--off', self.table('off.csv', 'i_a,t_s,r_ohm', [(i, x, r(mix(i, x, q['TAU_R'], q['TAU_R2']))) for i in (.002, .02) for x in t]),
                          '--on', self.table('on.csv', 'i_a,t_s,r_ohm', [(i, x, r(i - mix(i, x, q['TAU_A'], q['TAU_A2']))) for i in (.002, .02) for x in t])))
        self.assertAlmostEqual(c['R_DARK'], 1e7, delta=1e4)
        for k, v in q.items(): self.assertAlmostEqual(c[k] / v, 1, delta=.03, msg=k)

    def test_vtl5c3_graphs(self):
        ri = [(i / 1e3, r) for k, i, r in graph('VTL5C3_r_if.csv') if k == 2 and i >= .5 and r > 1015]; rt = graph('VTL5C3_response.csv')
        side = lambda ph: [(i / 1e3, t / 1e3, r) for p, i, t, r in rt if p == ph and t > 0]
        led = self.table('led.csv', 'v_v,i_a', [(v, i / 1e3) for v, i in graph('VTL5C3_led_vf_if.csv')])
        r = run('opto', self.table('ri.csv', 'i_a,r_ohm', [(0, 1e7), *ri]), '--name', 'CELL', '--src', 'S1', '--off', self.table('off.csv', 'i_a,t_s,r_ohm', side(0)),
                '--on', self.table('on.csv', 'i_a,t_s,r_ohm', side(1)), '--led', led); c = self.card(r)
        self.assertGreater(c['W2'], 0); self.assertGreater(c['TAU_R2'], 2 * c['TAU_R'], 'the slow tail needs its own time constant')
        old = dict(c, W2=0, TAU_R=.00538)                     # the kit card: one time constant, tuned to the printed time to 100k
        def off_rms(c): return math.sqrt(np.mean([math.log(self.cell(c, i, t) / r) ** 2 for i, t, r in side(0)]))
        self.assertLess(off_rms(c), .55 * off_rms(old)); self.assertRegex(r.stdout, r'WARN .*time curves', 'the graph falls hyperbolically: say how far the law is off')
        vf = c['N_LED'] * dk.VT * math.log(.02 / c['IS_LED'] + 1) + .02 * c['R_LED']; self.assertAlmostEqual(vf, 1.65, delta=.1)

    def test_nsl32_printed_numbers(self):
        r = run('opto', self.table('ri.csv', 'i_a,r_ohm', [(0, 5e5), (.016, 160)]), '--name', 'CELL', '--src', 'S1', '--off', self.table('off.csv', 'i_a,t_s,r_ohm', [(.016, .08, 1e5)]),
                '--on', self.table('on.csv', 'i_a,t_s,r_ohm', [(.016, .055, 160 / .63)])); c = self.card(r)
        x = (.016 / c['I_REF']) ** c['GAMMA']; self.assertAlmostEqual(1 / (1 / c['R_DARK'] + x / (c['R_ON'] + c['R_MIN'] * x)), 160, delta=2)
        self.assertAlmostEqual(c['TAU_A'], .055, delta=.002); u = .016 * math.exp(-.08 / c['TAU_R']); x = (u / c['I_REF']) ** c['GAMMA']; self.assertAlmostEqual(1 / (1 / c['R_DARK'] + x / c['R_ON']) / 1e5, 1, delta=.02)
        self.assertEqual(c['W2'], 0); self.assertRegex(r.stdout, r'WARN .*GAMMA'); self.assertRegex(r.stdout, r'WARN .*LED'); self.assertNotIn('WARN time', r.stdout)

    @unittest.skipUnless(NG, 'ngspice not installed')
    def test_verify(self):
        I = np.geomspace(2e-4, .02, 9); ri = self.table('ri.csv', 'i_a,r_ohm', list(zip(I, 1 / (1e-7 + (I / .01) / 500)))); self.card(run('opto', ri, '--name', 'CELL', '--src', 'S1')); lib = os.path.join(self.d, 'm.lib')
        ok = run('verify', lib, 'CELL', ri, '--kind', 'opto', '--out', '-'); self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        few = self.table('few.csv', 'i_a,r_ohm', list(zip(I, 1 / (1e-7 + (I / .01) / 500)))[:4]); r = run('verify', lib, 'CELL', few, '--kind', 'opto', '--out', '-'); self.assertEqual(r.returncode, 1, r.stdout); self.assertIn('only 4', r.stdout)
        from gmk.core import curve_evidence_err                 # R(I) at rest says nothing about the times: it cannot make the card VERIFIED
        os.makedirs(os.path.join(self.d, 'evidence')); r = subprocess.run([sys.executable, '-I', os.path.join(KIT, 'tools', 'gmk.py'), 'curve-check', 'm.lib', 'CELL', 'ri.csv', '--kind', 'opto'], cwd=self.d, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn('at rest', curve_evidence_err(self.d, lib, 'CELL') or '')
        with open(lib, 'a') as f: f.write('.MODEL BAD OPTO (R_ON=900 I_REF=0.01)\n')
        self.assertEqual(run('verify', lib, 'BAD', ri, '--kind', 'opto', '--out', '-').returncode, 1)

    @unittest.skipUnless(NG, 'ngspice not installed')
    def test_spice_deck_has_the_slow_branch(self):
        """`gmk.py spice` must run the same two-branch cell as the DK model."""
        j = lambda f: os.path.join(self.d, f)
        with open(j('m.lib'), 'w') as f: f.write('* gmk: UNVERIFIED src=S1\n.MODEL CELL OPTO (R_DARK=1e9 R_ON=1000 GAMMA=1 I_REF=0.01 TAU_A=1e-3 TAU_R=0.01 TAU_A2=1e-3 TAU_R2=0.1 W2=0.4)\n')
        with open(j('o.net'), 'w') as f: f.write('.section T 1\nR1 R 100 1=VP 2=LED\nU1 OPTO CELL CP=LED CN=0V A=OUT B=0V\nR2 R 10k 1=VB 2=OUT\n')
        with open(j('o.tsv'), 'w') as f: f.write('VP\t-\tt\tt\t5\nVB\t-\tt\tt\t1\n')
        d = subprocess.run([sys.executable, '-I', os.path.join(KIT, 'tools', 'gmk.py'), 'spice', 'deck', j('o.net'), '--models', j('m.lib'), '--map', j('o.tsv')], capture_output=True, text=True, encoding='utf-8').stdout
        core = '\n'.join(l for l in d.splitlines() if re.match(r'(RR2|RU1|VU1|DU1|CU1|BU1|V_VB|\.MODEL U1)', l))
        with open(j('t.cir'), 'w') as f: f.write(f'* opto\n{core}\nI1 0 LED PULSE(0.01 0 1m 1u 1u 1 2)\n.control\nset wr_singlescale\ntran 20u 151m 0 50u\nwrdata w.data v(OUT)\n.endc\n.end\n')
        r = subprocess.run([NG, '-b', j('t.cir')], capture_output=True, text=True, timeout=60, cwd=self.d); self.assertTrue(os.path.exists(j('w.data')), r.stdout + r.stderr)
        w = np.loadtxt(j('w.data')); v = np.interp(.101, w[:, 0], w[:, 1]); got = 1e4 * v / (1 - v); u = .6 * math.exp(-10) + .4 * math.exp(-1); self.assertAlmostEqual(got / (1000 / u), 1, delta=.05)


if __name__ == '__main__': unittest.main(argv=[sys.argv[0]])
