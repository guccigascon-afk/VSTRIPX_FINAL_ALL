#!/usr/bin/env python3
"""SPICE level 1 MOSFET cards in the DK solver and the emitted C++, against ngspice. Usage: test_ag_p6_mosfet.py [gmk.py].
Until 0.16.32 a PMOS card (VTO negative, as SPICE writes it) was always on, and W, L, RD, RS, IS, the overlap capacitances and the bulk pin were dropped.
- operating points: PMOS, W/L with RD RS, body diode, body effect in forward and reverse (pass transistor), PMOS with its bulk on the rail;
- small signal with CGSO CGDO CGBO (Miller) against ngspice .ac;
- the emitted C++ against the Python solver, and the slopes of the three-port device against finite differences;
- a card level 1 cannot follow stops with FAIL; `spice` hands W, L and the bulk to ngspice.
"""
import math, os, re, shutil, subprocess, sys, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].endswith('gmk.py') else os.path.join(KIT, 'tools', 'gmk.py')
sys.path.insert(0, os.path.dirname(GMK)); sys.path.insert(0, os.path.join(KIT, 'tests'))
import dk_engine as dk  # noqa: E402
from gmk.dk.common import _config_cpp_literal  # noqa: E402
from gmk.dk.setup import dk_setup  # noqa: E402
from test_m3a_dk_bridge import _base_opt, _extract_dev_pv  # noqa: E402

G = '* gmk: UNVERIFIED src=t\n'
MOD = {'MP': 'PMOS (KP=2m VTO=-1.5 LAMBDA=0.01)', 'MN': 'NMOS (KP=2m VTO=1.2 LAMBDA=0.02 IS=2e-14)', 'MB': 'NMOS (KP=1m VTO=0.8 LAMBDA=0.01 GAMMA=0.6 PHI=0.7)', 'MQ': 'PMOS (KP=0.5m VTO=-0.9 GAMMA=0.5 PHI=0.65 LAMBDA=0.02)',
       'MW': 'NMOS (KP=20u VTO=1.2 LAMBDA=0.01 RD=20 RS=30 GAMMA=0.4 W=1m L=10u LD=1u)', 'MC': 'NMOS (KP=20u VTO=1.2 LAMBDA=0.01 RS=10 CGSO=200n CGDO=100n CGBO=2u W=2m L=10u)'}
GEO = {'MW': ' W=1m L=10u', 'MC': ' W=2m L=10u'}
LIB = ''.join(f'{G}.MODEL {n} {c}\n' for n, c in MOD.items())
MAP = 'VCC\t-\trail\tt\t12\nVEE\t-\trail\tt\t-5\n'
BIAS = 'RG R 1meg 1=IN 2=G\nRB R 2meg 1=VCC 2=G\n'
# netlist without the bias parts, transistor D G S B of the ngspice deck, resistors of the deck
OPS = {'pmos': ('M1 PMOS MP D=OUT G=G S=S\nRS R 1k 1=VCC 2=S\nRD R 4.7k 1=OUT 2=0V\n', 'M1 OUT G S S MP\nRS VCC S 1k\nRD OUT 0 4.7k\n'),
       'W/L RD RS': ('M1 NMOS MW D=OUT G=G S=0V\nRD R 4.7k 1=VCC 2=OUT\n', 'M1 OUT G 0 0 MW\nRD VCC OUT 4.7k\n'),
       'body diode': ('M1 NMOS MN D=OUT G=VEE S=0V\nRD R 1k 1=VEE 2=OUT\n', 'M1 OUT VEE 0 0 MN\nRD VEE OUT 1k\n'),
       'body effect': ('M1 NMOS MB D=VCC G=G S=OUT B=0V\nRS R 10k 1=OUT 2=0V\n', 'M1 VCC G OUT 0 MB\nRS OUT 0 10k\n'),
       'pass reversed': ('M1 NMOS MB D=OUT G=G S=S B=VEE\nRS R 10k 1=VCC 2=S\nRD R 1k 1=OUT 2=0V\n', 'M1 OUT G S VEE MB\nRS VCC S 10k\nRD OUT 0 1k\n'),
       'pmos bulk on rail': ('M1 PMOS MQ D=0V G=G S=OUT B=VCC\nRS R 10k 1=VCC 2=OUT\n', 'M1 0 G OUT VCC MQ\nRS VCC OUT 10k\n'),
       'bulk forward': ('M1 NMOS MB D=OUT G=G S=S B=B\nRB2 R 10k 1=VCC 2=B\nRS R 1k 1=S 2=0V\nRD R 4.7k 1=VCC 2=OUT\n', 'M1 OUT G S B MB\nRB2 VCC B 10k\nRS S 0 1k\nRD VCC OUT 4.7k\n')}
AMP = 'C1 C 1u 1=IN 2=G\nR1 R 1meg 1=VCC 2=G\nR2 R 330k 1=G 2=0V\nM1 NMOS MB D=D G=G S=S B=0V\nRD R 4.7k 1=VCC 2=D\nRS R 1k 1=S 2=0V\nR3 R 100k 1=D 2=G2\nM2 PMOS MQ D=OUT G=G2 S=S2 B=VCC\nR4 R 1k 1=VCC 2=S2\nR5 R 4.7k 1=OUT 2=0V\n'
GATE = 'RI R 10k 1=IN 2=A\nM1 NMOS MB D=A G=VCC S=OUT B=VEE\nM2 PMOS MQ D=A G=VEE S=OUT B=VCC\nRL R 10k 1=OUT 2=0V\n'
CAP = 'R0 R 10k 1=IN 2=G\nR1 R 50k 1=VCC 2=G\nM1 NMOS MC D=OUT G=G S=0V\nRD R 4.7k 1=VCC 2=OUT\n'
RUN = r'''#include "t_dk.h"
#include <cstdio>
int main() { gmkdk::Model m; m.prepare(*t::configs[0], 192000, nullptr); double u; while (std::fread(&u, 8, 1, stdin) == 1) { const double y = m.process(u); std::fwrite(&y, 8, 1, stdout); } std::fprintf(stderr, "%ld %ld", m.fails, m.iters); return 0; }
'''
EVAL = r'''#include "t_dk.h"
#include <cstdio>
struct Blk { using type = std::vector<int> gmkdk::Model::*; friend type get(Blk); }; struct Bsz { using type = std::vector<int> gmkdk::Model::*; friend type get(Bsz); }; struct Law { using type = void (gmkdk::Model::*)(const double*, double*, double*) noexcept; friend type get(Law); };
template <class T, typename T::type P> struct Peek { friend typename T::type get(T) { return P; } }; template struct Peek<Blk, &gmkdk::Model::blk>; template struct Peek<Bsz, &gmkdk::Model::bsz>; template struct Peek<Law, &gmkdk::Model::eval>;      // read-only
int main() { gmkdk::Model m; m.prepare(*t::configs[0], 192000, nullptr); const auto& blk = m.*get(Blk()); const auto& bsz = m.*get(Bsz()); const size_t n = size_t(m.nv); std::vector<double> v(n), i(n), J(n * n);
    while (std::fread(v.data(), 8, n, stdin) == n) { std::fill(J.begin(), J.end(), 0.0); (m.*get(Law()))(v.data(), i.data(), J.data());
        for (size_t q = 0; q < n; ++q) for (size_t l = 0; l < n; ++l) if (int(l) < blk[q] || int(l) >= blk[q] + bsz[q]) J[q * n + l] = 0.0;
        std::fwrite(i.data(), 8, n, stdout); std::fwrite(J.data(), 8, n * n, stdout); } return m.dcok ? 0 : 1; }
'''
PORT_V = ((4, 3, -2), (0.3, 3, -2), (-4, 1, -6), (-0.3, 3, -2), (4, 3, 0.2), (-3, 2, -2.8), (4, 3, 2.0), (4, 0, -2))      # saturation, triode, both reversed, bulk forward (also of the reversed one), far forward, off


class Mosfet(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.td = tempfile.mkdtemp(prefix='gmk_mos_')

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.td, True)

    def files(self, net, lib=LIB):
        wd = tempfile.mkdtemp(dir=self.td)
        for n, t in (('t.net', net), ('t.lib', lib), ('t.tsv', MAP)):
            with open(os.path.join(wd, n), 'w', encoding='utf-8') as f: f.write(t)
        return wd

    def gmk(self, wd, *cmd):
        return subprocess.run([sys.executable, '-I', GMK, *cmd, 't.net', '--models', 't.lib', '--map', 't.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V'], cwd=wd, capture_output=True, text=True, encoding='utf-8')

    def setup(self, net, lib=LIB):
        wd = self.files(net, lib); return dk_setup(os.path.join(wd, 't.net'), _base_opt(os.path.join(wd, 't.lib'), **{'--map': os.path.join(wd, 't.tsv'), '--gnd': '0V', '--ppc': '192'}))

    def ngspice(self, deck, ctl):
        wd = tempfile.mkdtemp(dir=self.td); deck = re.sub(r'(?m)^(M\w+ .* (M[WC]))$', lambda m: m[1] + GEO[m[2]], deck)
        with open(os.path.join(wd, 'c.cir'), 'w', encoding='utf-8') as f: f.write(f't\nVC VCC 0 12\nVE VEE 0 -5\n{deck}{LIB}.options reltol=1e-9 abstol=1e-16 vntol=1e-12 gmin=1e-15\n.control\nset numdgt=12\n{ctl}\nquit\n.endc\n.end\n')
        r = subprocess.run(['ngspice', '-b', 'c.cir'], cwd=wd, capture_output=True, text=True, timeout=60); return r.stdout + r.stderr

    @unittest.skipUnless(shutil.which('ngspice'), 'NOT RUN: ngspice not installed')
    def test_operating_point_against_ngspice(self):
        def spice(n): o = self.ngspice('RG 0 G 1meg\nRB VCC G 2meg\n' + OPS[n][1], 'op\nprint v(OUT)'); m = re.search(r'v\(out\) = (\S+)', o); self.assertTrue(m, o); return float(m[1])
        with ThreadPoolExecutor(4) as ex: ref = dict(zip(OPS, ex.map(spice, OPS)))
        for n in OPS:
            with self.subTest(n):
                S = self.setup(BIAS + OPS[n][0]); x, ok = S['model'].dc(); self.assertTrue(ok); v = float(x[S['m']['ix']('OUT')]); print(f'  {n}: ngspice {ref[n]:.7f} V, kit {v:.7f} V'); self.assertLess(abs(v - ref[n]), 2e-5 * max(1.0, abs(ref[n])))

    @unittest.skipUnless(shutil.which('ngspice'), 'NOT RUN: ngspice not installed')
    def test_gate_capacitance_against_ngspice(self):
        fs = (100, 3000, 20000, 100000); o = self.ngspice('VI IN 0 DC 0 AC 1\nR0 IN G 10k\nR1 VCC G 50k\nM1 OUT G 0 0 MC\nRD VCC OUT 4.7k\n', '\n'.join(f'ac lin 1 {f} {f}\nprint vr(out) vi(out)' for f in fs))
        r = [float(x) for x in re.findall(r'v[ri]\(out\) = (\S+)', o)]; self.assertEqual(len(r), 2 * len(fs), o); ref = np.array(r[::2]) + 1j * np.array(r[1::2])
        S = self.setup(CAP); M, m = S['model'], S['m']; M.dc(); J = M.dev.eval(M.v_dc)[1]
        got = np.array([np.linalg.solve(m['G'] + 2j * math.pi * f * (m['U'] @ m['Q']) + M.Ni @ J @ M.Nv, m['b'].astype(complex))[S['ix']('OUT')] for f in fs])
        print('  gain dB', np.round(20 * np.log10(abs(ref)), 4), np.round(20 * np.log10(abs(got)), 4)); self.assertGreater(abs(ref[0] / ref[-1]), 3.0); self.assertLess(np.max(abs(got / ref - 1.0)), 1e-5)

    @unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
    def test_cpp_against_python(self):
        def one(j):
            name, net = j; wd = self.files(net); r = self.gmk(wd, 'dk', 'emit', '--config', 'MAIN=', '--name', 't', '--outdir', 'o'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(wd, 'r.cpp'), 'w', encoding='utf-8') as f: f.write(RUN)
            r = subprocess.run(['g++', '-std=c++17', '-O1', '-Io', 'r.cpp', '-o', 'r.exe'], cwd=wd, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            u = 6.0 * np.sin(2 * np.pi * 1000 * np.arange(768) / 192000); r = subprocess.run([os.path.join(wd, 'r.exe')], input=u.tobytes(), capture_output=True); return name, net, u, np.frombuffer(r.stdout), [int(x) for x in r.stderr.split()]
        with ThreadPoolExecutor(3) as ex: runs = list(ex.map(one, (('amplifier', AMP), ('transmission gate', GATE), ('gate capacitance', CAP))))
        for name, net, u, y, (fails, iters) in runs:
            S = self.setup(net); S['model'].set_fs(192000.0); z = S['model'].run(u); db = 10 * math.log10(np.sum((y - z) ** 2) / np.sum((z - z.mean()) ** 2)); print(f'  {name}: C++ against Python {db:.1f} dB, {iters / len(u):.2f} iterations a sample')
            self.assertEqual(fails, 0, name); self.assertLess(db, -100, name); self.assertLess(iters / len(u), 4.0, name)

    @unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
    def test_cpp_device_law(self):
        wd = self.files(AMP); S = self.setup(AMP); dev = S['model'].dev; n = sum(map(dk.n_ports, dev.d)); self.assertEqual(self.gmk(wd, 'dk', 'emit', '--config', 'MAIN=', '--name', 't', '--outdir', 'o').returncode, 0)
        with open(os.path.join(wd, 'e.cpp'), 'w', encoding='utf-8') as f: f.write(EVAL)
        r = subprocess.run(['g++', '-std=c++17', '-O1', '-Io', 'e.cpp', '-o', 'e.exe'], cwd=wd, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        V = np.full((len(PORT_V), n), -1.0)
        for d in dev.d:
            if d['kind'] == 'M': V[:, d['k']:d['k'] + 3] = PORT_V
        r = subprocess.run([os.path.join(wd, 'e.exe')], input=V.tobytes(), capture_output=True); self.assertEqual(r.returncode, 0); y = np.frombuffer(r.stdout).reshape(len(V), n + n * n)
        for v, row in zip(V, y): i, J = dev.eval(v); self.assertLess(np.max(abs(row[:n] - i)), 1e-12, v); self.assertLess(np.max(abs(row[n:].reshape(n, n) - J)), 1e-12, v)

    def test_slopes_of_the_three_port_device(self):
        for net in (BIAS + OPS['body effect'][0], BIAS + OPS['pmos bulk on rail'][0]):
            dev = self.setup(net)['model'].dev; n = sum(map(dk.n_ports, dev.d)); self.assertEqual(dk.n_ports(dev.d[0]), 3)
            for v0 in PORT_V[:6]:
                v = np.array([*map(float, v0), *[-1.0] * (n - 3)]); J = dev.eval(v)[1][:3, :3]; h = 1e-6; self.assertGreater(abs(J[0, 2]), 1e-6)
                N = np.column_stack([(dev.eval(v + h * e)[0][:3] - dev.eval(v - h * e)[0][:3]) / (2 * h) for e in np.eye(n)[:3]]); self.assertLess(np.max(abs(J - N)), 1e-8, (v0, J, N))

    def test_both_encoders_and_a_plain_card(self):
        wd = self.files(AMP); self.assertEqual(self.gmk(wd, 'dk', 'emit', '--config', 'MAIN=', '--name', 't', '--outdir', 'o').returncode, 0)
        with open(os.path.join(wd, 'o', 't_dk.h'), encoding='utf-8') as f: h = _extract_dev_pv(f.read(), 11)
        self.assertEqual(h, _extract_dev_pv(_config_cpp_literal('MAIN', self.setup(AMP), {}, [], [], [])[0], 11)); self.assertEqual(h[:7], [1e-3, 0.8, 0.01, 0.0, 1.0, 0.6, 0.7])
        S = self.setup(BIAS + OPS['pmos'][0]); d = S['devs'][0]['p']; self.assertEqual((len(S['devs']), dk.n_ports(S['devs'][0])), (1, 2)); self.assertEqual((d['KP'], d['VTO'], d['IS_BD']), (2e-3, 1.5, 1e-14))

    def test_what_level_1_cannot_follow_stops(self):
        for card, word in (('LEVEL=3 KP=1m VTO=1', 'LEVEL'), ('VTO=1 TOX=100n UO=600', 'TOX'), ('KP=1m VTO=1 W=-1u', 'W'), ('KP=0 VTO=1', 'KP'), ('KP=1m VTO=1 PHI=0 GAMMA=0.5', 'PHI'), ('KP=1m VTO=1 L=2u LD=1u', 'L')):
            with self.assertRaises(SystemExit, msg=card) as e: self.setup(BIAS + OPS['body diode'][0], f'{G}.MODEL MN NMOS ({card})\n')
            self.assertIn('M1', str(e.exception)); self.assertIn(word, str(e.exception))

    def test_spice_hands_over_size_and_bulk(self):
        wd = self.files(BIAS + 'M1 NMOS MW D=OUT G=G S=S B=0V\nRD R 4.7k 1=VCC 2=OUT\nRS R 1k 1=S 2=0V\n'); r = self.gmk(wd, 'spice', 'deck'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r'(?m)^MM1 OUT G S 0 MW W=0?\.?0*1(e-03)? L=1e-05'); self.assertNotIn('spice-only', r.stdout + r.stderr)


if __name__ == '__main__': unittest.main(argv=[sys.argv[0]])
