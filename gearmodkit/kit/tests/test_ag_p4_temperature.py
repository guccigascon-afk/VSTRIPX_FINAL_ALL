#!/usr/bin/env python3
"""`--temp C`: one temperature for the whole circuit, in every solver and in the emitted C++. Usage: test_ag_p4_temperature.py [gmk.py].
Until 0.16.32 only the emitted diode followed it: `dk thd --temp 85` printed the numbers of 27 C and a transistor stayed at 27 C in the product, both without a word.
- operating point of diode, zener (own NBV) and transistors at -10, 27, 60, 85 C against ngspice (.temp, TNOM 27);
- the emitted C++ against the Python solver at 85 C; the second encoder (partition, bridge) writes the same numbers;
- at 27 C the header is what it is without --temp; a tube does not follow the room;
- a device without a temperature law stops with FAIL; audit-4b refuses a header made at another temperature.
"""
import contextlib, io, math, os, re, shutil, subprocess, sys, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].endswith('gmk.py') else os.path.join(KIT, 'tools', 'gmk.py')
sys.path.insert(0, os.path.dirname(GMK)); sys.path.insert(0, os.path.join(KIT, 'tests'))
import dk_engine as dk  # noqa: E402
from gmk.audit import dk_circuit_mismatch  # noqa: E402
from gmk.dk.common import _config_cpp_literal  # noqa: E402
from gmk.dk.setup import dk_setup  # noqa: E402
from test_m3a_dk_bridge import _base_opt, _extract_dev_pv  # noqa: E402

G = '* gmk: UNVERIFIED src=t\n'
CARDS = {'DX': 'D (IS=2.52n N=1.752 EG=0.9 XTI=2)', 'DZ': 'D (IS=1e-14 N=1 BV=5.1 IBV=5m NBV=3)', 'QN': 'NPN (IS=7e-15 BF=210 VAF=100 NF=1.01 ISE=1e-14 NE=1.5 ISC=1e-13 NC=1.8 BR=4 IKF=0.1 XTB=1.5 EG=1.15 XTI=3.5)',
         'QP': 'PNP (IS=2e-14 BF=180 VAF=80)', 'JX': 'NJF (VTO=-1.5 BETA=1m IS=1e-14)', 'MX': 'NMOS (KP=2m VTO=1 GAMMA=0.5 PHI=0.6)', 'TX': 'TRIODE (MU=100 EX=1.4 KG1=1060 KP=600 KVB=300 ISG=1e-9 NG=1.5)'}
LIB = ''.join(f'{G}.MODEL {n} {c}\n' for n, c in CARDS.items())
VCC = 'VCC\t-\trail\tt\t12\n'
CLIP = 'R1 R 2.2k 1=IN 2=OUT\nD1 D DX A=OUT K=0V\nD2 D DX A=0V K=OUT\n'
OPS = {'diode': ('R1 R 10k 1=VCC 2=OUT\nD1 D DX A=OUT K=0V\nR2 R 1meg 1=IN 2=OUT\n', 'R1 VCC OUT 10k\nD1 OUT 0 DX\nR2 0 OUT 1meg\n'),
       'zener': ('R1 R 10k 1=VCC 2=OUT\nD1 D DZ A=0V K=OUT\nR2 R 1meg 1=IN 2=OUT\n', 'R1 VCC OUT 10k\nD1 0 OUT DZ\nR2 0 OUT 1meg\n'),
       'npn': ('R1 R 470k 1=VCC 2=B\nR3 R 1meg 1=IN 2=B\nQ1 NPN QN C=OUT B=B E=E\nRC R 4.7k 1=VCC 2=OUT\nRE R 100 1=E 2=0V\n', 'R1 VCC B 470k\nR3 0 B 1meg\nQ1 OUT B E QN\nRC VCC OUT 4.7k\nRE E 0 100\n'),
       'npn saturated': ('R1 R 47k 1=VCC 2=B\nR3 R 1meg 1=IN 2=B\nQ1 NPN QN C=OUT B=B E=0V\nRC R 4.7k 1=VCC 2=OUT\n', 'R1 VCC B 47k\nR3 0 B 1meg\nQ1 OUT B 0 QN\nRC VCC OUT 4.7k\n'),
       'pnp': ('R1 R 1meg 1=0V 2=B\nR3 R 1meg 1=IN 2=B\nQ1 PNP QP C=OUT B=B E=E\nRE R 100 1=VCC 2=E\nRC R 4.7k 1=OUT 2=0V\n', 'R1 0 B 1meg\nR3 0 B 1meg\nQ1 OUT B E QP\nRE VCC E 100\nRC OUT 0 4.7k\n')}
AMP = 'R1 R 470k 1=VCC 2=B\nC1 C 10u 1=IN 2=B\nQ1 NPN QN C=COL B=B E=E\nRC R 4.7k 1=VCC 2=COL\nRE R 470 1=E 2=0V\nC2 C 10u 1=COL 2=A\nR5 R 1k 1=A 2=OUT\nD1 D DZ A=0V K=OUT\nRL R 100k 1=OUT 2=0V\n'
RUN = r'''#include "t_dk.h"
#include <cstdio>
int main() { gmkdk::Model m; m.prepare(*t::configs[0], 192000, nullptr); double u; while (std::fread(&u, 8, 1, stdin) == 1) { const double y = m.process(u); std::fwrite(&y, 8, 1, stdout); } return m.fails != 0; }
'''


class Temperature(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.td = tempfile.mkdtemp(prefix='gmk_temp_')

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.td, True)

    def files(self, net):
        wd = tempfile.mkdtemp(dir=self.td)
        for n, t in (('t.net', net), ('t.lib', LIB), ('t.tsv', VCC)):
            with open(os.path.join(wd, n), 'w', encoding='utf-8') as f: f.write(t)
        return wd

    def gmk(self, wd, cmd, *more):
        return subprocess.run([sys.executable, '-I', GMK, 'dk', cmd, 't.net', '--models', 't.lib', '--map', 't.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', *more], cwd=wd, capture_output=True, text=True, encoding='utf-8')

    def setup(self, net, temp=None):
        wd = self.files(net); opt = _base_opt(os.path.join(wd, 't.lib'), **{'--map': os.path.join(wd, 't.tsv'), '--gnd': '0V', '--ppc': '192'}); opt.pop('--temp')
        return dk_setup(os.path.join(wd, 't.net'), {**opt, **({'--temp': str(temp)} if temp is not None else {})})

    def header(self, net, *more):
        wd = self.files(net); r = self.gmk(wd, 'emit', '--config', 'MAIN=', '--name', 't', '--outdir', 'o', *more); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(wd, 'o', 't_dk.h'), encoding='utf-8') as f: return wd, f.read()

    @unittest.skipUnless(shutil.which('ngspice'), 'NOT RUN: ngspice not installed')
    def test_operating_point_against_ngspice(self):
        def spice(j):
            name, t = j; wd = tempfile.mkdtemp(dir=self.td)
            with open(os.path.join(wd, 'c.cir'), 'w', encoding='utf-8') as f: f.write(f't\nV1 VCC 0 12\n{OPS[name][1]}{LIB.split(G + ".MODEL JX")[0]}.options tnom=27 reltol=1e-9 abstol=1e-16 vntol=1e-12 gmin=1e-15\n.temp {t}\n.control\nset numdgt=12\nop\nprint v(OUT)\nquit\n.endc\n.end\n')
            r = subprocess.run(['ngspice', '-b', 'c.cir'], cwd=wd, capture_output=True, text=True, timeout=60); m = re.search(r'v\(out\) = (\S+)', r.stdout); self.assertTrue(m, r.stdout + r.stderr); return float(m[1])
        jobs = [(n, t) for n in OPS for t in (-10, 27, 60, 85)]
        with ThreadPoolExecutor(4) as ex: ref = dict(zip(jobs, ex.map(spice, jobs)))
        for name, t in jobs:
            S = self.setup(OPS[name][0], t); x, ok = S['model'].dc(); self.assertTrue(ok); v = float(x[S['m']['ix']('OUT')]); s = ref[name, t]
            if t == 85: print(f'  {name}: 27 C {ref[name, 27]:.6f} V, 85 C ngspice {s:.6f} V, kit {v:.6f} V')
            self.assertLess(abs(v - s), 2e-5 * max(abs(s), 0.1), (name, t, v, s))
            if t == 85 and name != 'zener': self.assertGreater(abs(s - ref[name, 27]), 1e-4, name)

    def test_every_mode_follows_it(self):
        a, b = (self.gmk(self.files(CLIP), 'thd', '--f', '1000', '--levels', '0', '--temp', t) for t in ('27', '85')); self.assertEqual((a.returncode, b.returncode), (0, 0), a.stderr + b.stderr)
        g = [float(r.stdout.strip().splitlines()[-1].split(',')[1]) for r in (a, b)]; self.assertLess(g[1], g[0] - 1.0)

    @unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
    def test_cpp_against_python_at_85(self):
        wd, _ = self.header(AMP, '--temp', '85')
        with open(os.path.join(wd, 'r.cpp'), 'w', encoding='utf-8') as f: f.write(RUN)
        r = subprocess.run(['g++', '-std=c++17', '-O1', '-Io', 'r.cpp', '-o', 'r.exe'], cwd=wd, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        u = 1.5 * np.sin(2 * np.pi * 1000 * np.arange(1536) / 192000); r = subprocess.run([os.path.join(wd, 'r.exe')], input=u.tobytes(), capture_output=True); self.assertEqual(r.returncode, 0); y = np.frombuffer(r.stdout)
        db = {}
        for t in (85, 27): S = self.setup(AMP, t); S['model'].set_fs(192000.0); z = S['model'].run(u); db[t] = 10 * math.log10(np.sum((y - z) ** 2) / np.sum(z ** 2))
        print(f'  C++ at 85 C: against Python at 85 C {db[85]:.1f} dB, at 27 C {db[27]:.1f} dB'); self.assertLess(db[85], -100); self.assertGreater(db[27], -60)

    def test_both_encoders_write_the_same_numbers(self):
        _, h = self.header(AMP, '--temp', '85'); S = self.setup(AMP, 85); lit = _config_cpp_literal('MAIN', S, {}, [], [], [])[0]          # as dk partition calls it: no temperature argument
        for kind in (0, 1): self.assertEqual(_extract_dev_pv(h, kind), _extract_dev_pv(lit, kind))
        q, z, r = _extract_dev_pv(h, 1), _extract_dev_pv(h, 0), dk.vt_at(85) / dk.VT; self.assertAlmostEqual(z[5], 3 * r, places=12); self.assertAlmostEqual(q[3], 1.01 * r, places=12)
        self.assertAlmostEqual(q[1], 210 * (358.15 / 300.15) ** 1.5, places=9)

    def test_27_is_as_before_and_a_tube_stays(self):
        cut = lambda h: '\n'.join(l for l in h.splitlines() if not l.startswith('// gmk dk args'))
        self.assertEqual(cut(self.header(AMP)[1]), cut(self.header(AMP, '--temp', '27')[1])); q = _extract_dev_pv(self.header(AMP)[1], 1); self.assertEqual(q[:5], [7e-15, 210.0, 4.0, 1.01, 1.0])
        tube = 'R1 R 1meg 1=IN 2=G\nR4 R 1meg 1=VCC 2=G\nV1 TRIODE TX A=OUT G=G K=0V\nRA R 100k 1=VCC 2=OUT\n'; v = [self.setup(tube, t)['model'].dc()[0] for t in (27, 85)]; self.assertTrue(np.array_equal(*v))

    def test_no_law_no_answer(self):
        net = 'R1 R 1meg 1=IN 2=0V\nJ1 NJF JX D=OUT G=IN S=0V\nRD R 4.7k 1=VCC 2=OUT\n'; wd = self.files(net)
        self.assertEqual(self.gmk(wd, 'op').returncode, 0)
        for cmd, more in (('op', ()), ('emit', ('--config', 'MAIN=', '--outdir', 'o'))):
            r = self.gmk(wd, cmd, '--temp', '60', *more); self.assertNotEqual(r.returncode, 0); self.assertIn('FAIL', r.stdout + r.stderr); self.assertIn('J1', r.stdout + r.stderr); self.assertNotIn('Traceback', r.stderr)
        for bulk in ('', ' B=0V'):          # with its own bulk pin the body diodes are kind D, which has a law: the channel must still stop it
            wd = self.files('R1 R 1meg 1=IN 2=0V\nM1 NMOS MX D=OUT G=IN S=S' + bulk + '\nRS R 100 1=S 2=0V\nRD R 4.7k 1=VCC 2=OUT\n'); self.assertEqual(self.gmk(wd, 'op').returncode, 0, bulk)
            for cmd, more in (('op', ()), ('emit', ('--config', 'MAIN=', '--outdir', 'o'))):
                r = self.gmk(wd, cmd, '--temp', '60', *more); self.assertNotEqual(r.returncode, 0, bulk); self.assertIn('FAIL --temp 60', r.stdout + r.stderr); self.assertIn('M1 (MOSFET)', r.stdout + r.stderr)
        for bad in ('nan', '-300', 'x'):
            with self.assertRaises(SystemExit) as e, contextlib.redirect_stdout(io.StringIO()): self.setup(CLIP, bad)
            self.assertIn('--temp', str(e.exception))

    def test_audit_4b_sees_the_temperature_of_the_header(self):
        for more, temp, clash in (((), '27', False), (('--temp', '85'), '85', False), (('--temp', '85'), '27', True), ((), '85', True)):
            wd, _ = self.header(CLIP, *more); m = dk_circuit_mismatch(os.path.join(wd, 'o'), {'--rs': '0', '--load': '', '--temp': temp}); self.assertEqual(bool(m), clash, (more, temp, m)); self.assertTrue(not clash or '--temp' in m)


if __name__ == '__main__': unittest.main(argv=[sys.argv[0]])
