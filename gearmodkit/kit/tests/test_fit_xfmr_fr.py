#!/usr/bin/env python3
"""dk fit --xfmr REF --fr curve.csv --spec "rs=600 rl=6000 pri=series sec=parallel": <REF>_LM, _K, _C from the response graph of the maker. Usage: test_fit_xfmr_fr.py <gmk.py>. MP566, 25/12: T1 went in
without leakage and capacitance and with LM worked out from "+/-1.5 dB at 30 Hz" (0.645 H), T2_LM was "at least 2.0 H" used as the value: up to 2.65 dB off the maker's response, and nothing in the kit
objected. Checks: known parts come back from a curve made by ngspice, the OEP A262A3E graph (issue 7, page 2) is met and the return loss graph of the same page agrees, `ac`, ngspice and `dk` read
<REF>_C alike, what a curve does not determine is a BOUND, and `check` refuses a bound that passes for a value."""
import math, os, re, shutil, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); GMK = os.path.join(KIT, 'tools', 'gmk.py'); sys.path.insert(0, os.path.join(KIT, 'tools'))
from gmk.core import ngspice_bin
NET = '''.section MAIN 1
R1 R 1k 1=IN 2=A
T1 XFMR 1:6.45 P1_TOP=A P1_BOTTOM=M P2_TOP=M P2_BOTTOM=0V S1_TOP=G S1_BOTTOM=H S2_TOP=H S2_BOTTOM=0V
R2 R 100k 1=G 2=0V
T2 XFMR 1:1 P1_TOP=IN P1_BOTTOM=0V S1_TOP=OUT S1_BOTTOM=0V
R3 R 150 1=OUT 2=0V
'''
DCR = 'T1_DCR_P\t-\tpage 1\thãng\t10.3\nT1_DCR_S\t-\tpage 1\thãng\t571.5\nT2_DCR_P\t-\tforum\tsố đo hãng\t103\nT2_DCR_S\t-\tforum\tsố đo hãng\t103\n'
OEP = [(12.5, -0.511), (16, -0.339), (20, -0.227), (25, -0.198), (31.5, -0.183), (50, -0.190), (100, -0.189), (200, -0.148), (315, -0.131), (500, -0.111), (700, -0.060), (1000, -0.001), (2000, 0.035), (4000, 0.050),
       (6300, -0.002), (8000, -0.072), (10000, -0.073), (12500, -0.045), (16000, -0.011), (20000, 0.035), (24000, 0.169), (28000, 0.204), (30000, 0.181), (34000, 0.090), (40000, -0.101), (48000, -0.747)]      # centre of the drawn line in the PDF (vector shapes), Hz and dB
OEP_TEST = 'rs=600 rl=6000 pri=series sec=parallel'
# the four windings of T1 as OEP measured them, written by hand: primaries in series, secondaries in parallel
HAND = '.section MAIN 1\nRS R 600 1=GEN 2=PT\nT1 XFMR 1:6.45 P1_TOP=PT P1_BOTTOM=M P2_TOP=M P2_BOTTOM=0V S1_TOP=S S1_BOTTOM=0V S2_TOP=S S2_BOTTOM=0V\nRL R 6k 1=S 2=0V\n'
# Triad TY-250P data sheet, May 31 2019: 1:1, DCR 172/172 ohm, one graph with several loads (vector lines, tools/extra/pdf_curve.py lines 1, 2, 26); load ohm -> curve, None = open circuit
TRIAD = {600: [(20.1, -0.426), (50, -0.112), (100, -0.047), (250, -0.020), (500, -0.002), (1000, -0.000), (2500, 0.023), (5000, 0.033), (10000, 0.024), (15000, -0.035), (20000, -0.110), (30000, -0.377)],
         1000: [(20.1, -0.586), (50, -0.209), (100, -0.091), (250, -0.046), (500, -0.014), (1000, -0.002), (2500, 0.007), (5000, 0.025), (10000, 0.069), (15000, 0.113), (20000, 0.139), (30000, 0.176)],
         None: [(20.1, -0.550), (50, -0.114), (100, -0.071), (250, -0.037), (500, -0.005), (1000, -0.000), (2500, 0.033), (5000, 0.076), (10000, 0.184), (15000, 0.350), (20000, 0.593), (30000, 1.249)]}
EDCOR = [(10, -0.264), (15, -0.213), (30, -0.149), (50, -0.099), (100, -0.05), (1000, 0), (10000, -0.099), (15000, -0.243), (20000, -0.416), (25000, -0.637), (30000, -0.884), (40000, -1.465), (49000, -2.003)]


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_xfr_'); self.addCleanup(shutil.rmtree, self.td, True)
        self.net = self.put('n.net', NET); self.map = self.put('m.tsv', DCR)

    def put(self, name, text):
        p = os.path.join(self.td, name); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        return p

    def curve(self, pts, name='c.csv'): return self.put(name, 'f_hz,db\n' + ''.join(f'{f:g},{d:.4f}\n' for f, d in pts))

    def run_(self, *a):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', cwd=self.td, timeout=100); return r.returncode, r.stdout + r.stderr

    def fit(self, ref, pts, spec, *extra, src=('--src', 'maker_sheet')):
        """-> rc, output, {name: (status, value)} of the rows it prints."""
        rc, o = self.run_('dk', 'fit', self.net, '--map', self.map, '--xfmr', ref, '--fr', self.curve(pts), '--spec', spec, *src, *extra)
        return rc, o, {m[1]: (m[2], float(m[3])) for m in re.finditer(rf'^({ref}_\w+)\t-\t[^\t]*\t([^\t]*)\t(\S+)$', o, re.M)}


@unittest.skipUnless(ngspice_bin(), 'ngspice not installed')
class Known(Base):
    def spice(self, lm, k, c, fs, lines='V(s)'):
        """dB of T1 in the OEP circuit from ngspice, deck written here: L = turns^2 LM, coupling k between every pair, c across each secondary."""
        n2 = 6.45 ** 2; w = [('p1', 'pt', 'm', 10.3, lm), ('p2', 'm', '0', 10.3, lm), ('s1', 's', '0', 571.5, lm * n2), ('s2', 's', '0', 571.5, lm * n2)]
        d = '* t\nV1 gen 0 AC 1\nRS gen pt 600\nRL s 0 6k\n' + ''.join(f'R{n} {a} {n}x {r}\nL{n} {n}x {b} {l}\n' for n, a, b, r, l in w)
        d += ''.join(f'K{i}{j} L{w[i][0]} L{w[j][0]} {k}\n' for i in range(4) for j in range(i + 1, 4)) + f'C1 s 0 {2 * c}\n.control\nset numdgt=8\n'
        d += ''.join(f'ac lin 1 {f} {f}\nprint vdb(s)\n' for f in fs) + 'quit\n.endc\n.end\n'
        o = subprocess.run([ngspice_bin(), '-b', self.put('d.cir', d)], capture_output=True, text=True, timeout=60).stdout
        v = [float(x) for x in re.findall(r'^vdb\(s\)\s*=\s*(\S+)', o, re.M)]; self.assertEqual(len(v), len(fs), o[-600:]); return v

    def test_known_parts_come_back(self):
        fs = [f for f, _ in OEP]; v = self.spice(1.7, 0.9995, 4e-10, fs); r = v[fs.index(1000)]
        rc, o, rows = self.fit('T1', [(f, a - r) for f, a in zip(fs, v)], OEP_TEST); self.assertEqual(rc, 0, o[-1500:])
        for n, w in (('LM', 1.7), ('C', 4e-10)): self.assertAlmostEqual(rows[f'T1_{n}'][1] / w, 1, delta=0.05, msg=o)
        self.assertAlmostEqual((1 - rows['T1_K'][1]) / 5e-4, 1, delta=0.05, msg=o)
        self.assertEqual({s for s, _ in rows.values()}, {'UNVERIFIED'}, o)

    def test_ac_and_spice_and_dk_read_C_alike(self):
        fs = [100, 1000, 10000, 20000, 40000]; want = self.spice(1.7, 0.9995, 4e-9, fs); self.assertLess(want[-1], want[1] - 3)
        h = self.put('h.net', HAND); mp = self.put('h.tsv', DCR + 'T1_LM\t-\tt\tt\t1.7\nT1_K\t-\tt\tt\t0.9995\nT1_C\t-\tt\tt\t4e-9\n')
        for tool in (['ac'], ['spice', 'ac']):
            for f, w in zip(fs, want):
                rc, o = self.run_(*tool, h, '--map', mp, '--gnd', '0V', '--in', 'GEN', '--out', 'S', '--f', f'{f}:{f * 1.001}:2', '--csv', os.path.join(self.td, 'o.csv')); self.assertEqual(rc, 0, f'{tool}\n{o[-900:]}')
                with open(os.path.join(self.td, 'o.csv')) as f:
                    got = float([l for l in f.read().splitlines() if re.match(r'^\d', l)][0].split(',')[1])
                self.assertAlmostEqual(got, w, delta=0.02, msg=f'{tool} {f}')
        rc, o = self.run_('dk', 'thd', h, '--map', mp, '--gnd', '0V', '--in', 'GEN', '--out', 'S', '--f', '20000', '--levels', '0'); self.assertEqual(rc, 0, o[-900:])
        head = [l for l in o.splitlines() if 'out_dbu' in l][0].split(','); row = [l for l in o.splitlines() if re.match(r'^-?\d', l)][0].split(',')
        self.assertAlmostEqual(float(row[head.index('out_dbu')]) - float(row[0]), want[3], delta=0.1, msg=o[-600:])


class Maker(Base):
    def ac(self, rows, out, fs):
        mp = self.put('h.tsv', DCR + ''.join(f'{n}\t-\tt\t{s}\t{v!r}\n' for n, (s, v) in rows.items())); csv = os.path.join(self.td, 'o.csv'); r = []
        for f in fs:
            rc, o = self.run_('ac', self.put('h.net', HAND), '--map', mp, '--gnd', '0V', '--in', 'GEN', '--out', out, '--f', f'{f}:{f * 1.001}:2', '--csv', csv); self.assertEqual(rc, 0, o[-600:])
            with open(csv) as f:
                c = [l for l in f.read().splitlines() if re.match(r'^\d', l)][0].split(',')
            r.append(10 ** (float(c[1]) / 20) * complex(math.cos(math.radians(float(c[2]))), math.sin(math.radians(float(c[2])))))
        return r

    def test_oep_graph(self):
        """20 Hz - 20 kHz within 0.2 dB of the maker, 0.35 dB to 40 kHz: the graph is 0.2 dB up at 28 kHz and 0.19 dB down from 30 to 300 Hz, the loss of the iron, which LM, K, C and DCR do not have."""
        rc, o, rows = self.fit('T1', OEP, OEP_TEST); self.assertEqual(rc, 0, o[-1500:])
        pts = [p for p in OEP if 20 <= p[0] <= 40000 and p[0] in (20, 31.5, 100, 500, 4000, 10000, 16000, 20000, 24000, 28000, 40000)]
        h = self.ac(rows, 'S', [1000] + [f for f, _ in pts]); db = [20 * math.log10(abs(x) / abs(h[0])) for x in h[1:]]
        for (f, w), g in zip(pts, db): self.assertAlmostEqual(g, w, delta=0.2 if f <= 20000 else 0.35, msg=f'{f} Hz\n{o}')
        # the return loss graph of the same page was not part of the fit: 15.2 Hz -10.5 dB in 600 ohm (49 kHz: -9.1 dB, the model gives -13.2). with the LM of the contestant (0.645 H) 15.2 Hz is far off
        def rl(r, f): a = self.ac(r, 'PT', [f])[0]; z = 600 * a / (1 - a); return 20 * math.log10(abs((z - 600) / (z + 600)))
        self.assertAlmostEqual(rl(rows, 15.16), -10.48, delta=1.5); self.assertGreater(rl({**rows, 'T1_LM': ('t', 0.645)}, 15.16), -6)

    def test_edcor_graph(self):
        """second part: EDCOR WSM 150:150, 150 ohm both sides, read from the picture of the maker."""
        rc, o, rows = self.fit('T2', EDCOR, 'rs=150 rl=150'); self.assertEqual(rc, 0, o[-1500:])
        self.assertTrue(2 < rows['T2_LM'][1] < 9, o); m = re.search(r'largest error ([\d.]+) dB', o); self.assertTrue(m and float(m[1]) <= 0.2, o)

    def test_triad_two_loads_predict_the_third(self):
        """third maker: fitted on the 600 ohm and the open-circuit curve together, the 1 kohm curve of the same graph is predicted. The sheet does not print its generator: 0 ohm (voltage held at the primary) is what all three curves agree on."""
        mp = self.put('t.tsv', 'T2_DCR_P\t-\tTY-250P\thãng\t172\nT2_DCR_S\t-\tTY-250P\thãng\t172\n')
        rc, o = self.run_('dk', 'fit', self.net, '--map', mp, '--xfmr', 'T2', '--src', 'triad', '--fr', self.curve(TRIAD[600], 'a.csv'), '--spec', 'rs=0 rl=600', '--fr', self.curve(TRIAD[None], 'b.csv'), '--spec', 'rs=0')
        self.assertEqual(rc, 0, o[-1500:]); rows = re.findall(r'(?m)^T2_(?:LM|K|C)\t.*\tUNVERIFIED\t\S+$', o); self.assertEqual(len(rows), 3, o)
        with open(mp, encoding='utf-8') as f:
            mp_text = f.read()
        mp = self.put('t2.tsv', mp_text + '\n'.join(rows) + '\n'); h = self.put('t.net', '.section MAIN 1\nT2 XFMR 1:1 P1_TOP=IN P1_BOTTOM=0V S1_TOP=S S1_BOTTOM=0V\nRL R 1k 1=S 2=0V\n'); csv = os.path.join(self.td, 'p.csv')
        rc, o = self.run_('ac', h, '--map', mp, '--gnd', '0V', '--in', 'IN', '--out', 'S', '--f', '20:30000:400', '--csv', csv); self.assertEqual(rc, 0, o[-600:])
        with open(csv) as f:
            d = [tuple(map(float, l.split(',')[:2])) for l in f.read().splitlines() if re.match(r'^\d', l)]
        at = lambda f: min(d, key=lambda p: abs(math.log(p[0] / f)))[1]
        for f, w in TRIAD[1000]: self.assertAlmostEqual(at(f) - at(1000), w, delta=0.15, msg=f'{f} Hz')

    def test_the_row_says_how_far_the_curve_fixes_the_value(self):
        rc, o, rows = self.fit('T1', OEP, OEP_TEST); m = re.search(r'T1_LM\t-\t[^\t]*?([\d.e-]+) to ([\d.e-]+) fit as well', o); self.assertTrue(m, o)
        self.assertTrue(float(m[1]) < rows['T1_LM'][1] < float(m[2]) < 2 * rows['T1_LM'][1], o)
        for n in ('K', 'C'):                                    # the ends it names are real: with that value held, the others can follow the curve; a local slope said K 0.84 to 1 and C 2e-13 to 2e-7
            m = re.search(rf'T1_{n}\t-\t[^\t]*?([\d.e-]+) to ([\d.e-]+) fit as well', o); self.assertTrue(m, o); a, b = (abs((n == 'K') - float(x)) for x in m.groups()); a, b = sorted((a, b)); self.assertLess(b / a, 30, o)

    def test_a_flat_curve_gives_bounds_not_values(self):
        rc, o, rows = self.fit('T1', [(f, 0.0) for f in (20, 50, 100, 1000, 5000, 10000, 20000)], OEP_TEST); self.assertEqual(rc, 0, o[-900:])
        for n, w in (('LM', 'at least'), ('K', 'at least'), ('C', 'at most')):
            self.assertEqual(rows[f'T1_{n}'][0], 'BOUND', o); self.assertRegex(o, rf'T1_{n}\t-\t[^\t]*{w}')

    def test_refusals(self):
        for pts, spec, extra, why in ((OEP, 'rl=6000', {}, 'rs'), (OEP, 'rs=600 bogus=3', {}, 'bogus'), (OEP[:3], OEP_TEST, {}, 'points'), (OEP, OEP_TEST, dict(src=()), '--src'),
                                      (OEP, 'rs=-5', {}, 'rs'), ([(f, -6 * abs(math.log10(f / 1000))) for f, _ in OEP], OEP_TEST, {}, 'dB off')):
            rc, o, rows = self.fit('T1', pts, spec, **extra); self.assertTrue(rc and not rows, f'rc={rc}\n{o[-600:]}'); self.assertIn(why, o); self.assertNotIn('Traceback', o)


class Bound(Base):
    REAL = 'T2_LM\t-\tss_pcw EDCOR PCW page: < 1 dB at 20 Hz with 150 ohm source and load -> at least 2.0 H\t%s\t2.0\n'

    def check(self, row, decisions='', *flags):
        self.put('g/netlist/G_R1.net', NET); self.put('g/sync_map.tsv', DCR + row)
        self.put('g/DECISIONS.md', '# G — DECISIONS\n\n## Gate\n- board: MAIN\n- map: sync_map.tsv\n\n' + decisions)
        rc, o = self.run_('check', '--root', os.path.join(self.td, 'g'), *flags); return [l for l in o.splitlines() if 'BOUND' in l], o

    def test_a_bound_without_its_label_fails(self):
        """the row the contestant wrote on 25/12, word for word, and other ways of saying it"""
        for src in (None, 'OEP p.1: 125 mH min. per winding', 'OEP: +/-1.5 dB at 30 Hz with 600 ohm source -> 0.645 H', 'catalogue >= 5 H', 'sheet: tối thiểu 5 H', 'minimum inductance 5 H', 'dk fit @50 Hz -> 0,0697 % <= 0,07 % (AMS 1073); mau toi da cho phep', 'below 1% THD at 30 Hz', 'no more than 0.5% THD', 'under 1% THD at 20 Hz', 'less than 0.5% THD', 'THD below 1 % at 30 Hz', 'distortion less than 0.5 %'):
            row = self.REAL % 'UNVERIFIED' if src is None else f'T2_LM\t-\t{src}\tUNVERIFIED\t5\n'
            l, o = self.check(row); self.assertTrue(any('FAIL' in x and 'T2_LM' in x for x in l), f'{src}\n{o[-900:]}')

    def test_labelled_bound_and_measured_value_pass(self):
        l, o = self.check(self.REAL % 'BOUND'); self.assertFalse(any('FAIL' in x for x in l), o); self.assertTrue(any('T2_LM' in x for x in l), o)
        for src in ('measured 8.0 H at 20 Hz 1 V, LCR meter', 'dk fit --xfmr T2 --fr edcor.csv: largest error 0.12 dB 20 Hz-20 kHz', 'terminal inductance, administrator sheet', 'CJ, LCR 1 kHz: 2-4 9,46 H, 3-5 9,55 H; lệch giữa hai nửa ≤3 %', 'source 600 ohm -> 2.58 H', 'LCR meter 8.0 H at 1 kHz, see table below', '8.0 H measured under 600 ohm load', '8.0 H measured below clipping', 'measured 8.0 H, error less than 2 %', 'tested under the same conditions as DCR'):
            l, o = self.check(f'T2_LM\t-\t{src}\tsố đo\t8\n'); self.assertEqual(l, [], o)

    def test_release_wants_the_bound_named(self):
        l, o = self.check(self.REAL % 'BOUND', '', '--release'); self.assertTrue(any('FAIL' in x and 'T2_LM' in x for x in l), o[-900:])
        l, o = self.check(self.REAL % 'BOUND', '- T2_LM BOUND: ac --sens: 2 H -> 8 H moves 0.9 dB at 15 Hz, no graph published, opened a, b, c\n', '--release'); self.assertFalse(any('FAIL' in x for x in l), o[-900:])

    def test_the_limit_line_of_a_sheet_is_a_bound(self):
        mp = self.put('m.tsv', DCR + 'T1_LM\t-\tt\tt\t2.5\n')
        rc, o = self.run_('dk', 'fit', self.net, '--map', mp, '--xfmr', 'T1', '--spec', '<1% 0dBu 30Hz ' + OEP_TEST, '--src', 's'); self.assertEqual(rc, 0, o[-900:]); self.assertRegex(o, r'(?m)^T1_SAT\t-\t.*\tBOUND\t')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].endswith('.py'): GMK = os.path.abspath(sys.argv.pop(1))
    unittest.main()
