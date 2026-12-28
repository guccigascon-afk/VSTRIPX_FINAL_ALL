#!/usr/bin/env python3
"""The port equations solved block by block (03b_port_blocks.h) give the dense solution. Usage: test_port_blocks.py [gmk.py].
A clipper, an op-amp, then a transistor and a second clipper: the first clipper drives the rest, nothing comes back (net ONEWAY). Judged against the dense solver of the
same header iterated to 1e-10 V (-DGMK_DK_PORT_BLOCKS=0 -DGMK_DK_STEP_TOL=0): full-level 15 kHz at 192 kHz, a pot moved while it runs, a reset in the middle, mono and stereo. A return path, strong or of 5 gigohm (nets RING, WEAK), must stay dense. Net CORE: a transformer core with hysteresis between the two clippers."""
import os, shutil, struct, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools')); GMK = os.path.join(KIT, 'tools', 'gmk.py')
from gmk import ospick
ONEWAY = '''.section MAIN 1
R1 R 2.2k 1=IN 2=A
C1 C 10n 1=A 2=0V
D1 D DX A=A K=0V
D2 D DX A=0V K=A
U1 NE5534 NE5534 2=FB 3=A 4=VN 6=UO 7=VP
R2 R 10k 1=UO 2=FB
R3 R 2.2k 1=FB 2=0V
RV1 POT 10k HI=UO W=W LO=0V
C2 C 1u 1=W 2=B
R4 R 220k 1=VP 2=B
R5 R 47k 1=B 2=0V
Q1 NPN QX C=C B=B E=E
R6 R 4.7k 1=VP 2=C
R7 R 1k 1=E 2=0V
C3 C 1u 1=C 2=O
R8 R 1k 1=O 2=OUT
D3 D DX A=OUT K=0V
D4 D DX A=0V K=OUT
R9 R 100k 1=OUT 2=0V
'''
CORE = '''.section MAIN 1
R1 R 2.2k 1=IN 2=A
C1 C 10n 1=A 2=0V
D1 D DX A=A K=0V
D2 D DX A=0V K=A
U1 NE5534 NE5534 2=FB 3=A 4=VN 6=UO 7=VP
R2 R 10k 1=UO 2=FB
R3 R 2.2k 1=FB 2=0V
RV1 POT 10k HI=UO W=W LO=0V
R4 R 100 1=W 2=PRI
T1 XFMR 1:1 P_TOP=PRI P_BOTTOM=0V S_TOP=SEC S_BOTTOM=0V
R5 R 1k 1=SEC 2=0V
U2 NE5534 NE5534 2=FB2 3=SEC 4=VN 6=U2O 7=VP
R6 R 10k 1=U2O 2=FB2
R7 R 1k 1=FB2 2=0V
R8 R 1k 1=U2O 2=OUT
D3 D DX A=OUT K=0V
D4 D DX A=0V K=OUT
R9 R 100k 1=OUT 2=0V
R10 R 2.2k 1=OUT 2=N5
D5 D DX A=N5 K=0V
'''
WEAK, RING = ONEWAY + 'RW R 5G 1=OUT 2=A\n', ONEWAY + 'RW R 100k 1=OUT 2=A\n'
MAP = 'VP\t-\trail\tt\t15\nVN\t-\trail\tt\t-15\nT1_LM\t-\tcore\tt\t0.5\nT1_SAT\t-\tcore\tt\t0.005\nT1_HYST\t-\tcore\tt\t0.05\n'
LIB = '* gmk: UNVERIFIED src=t range="t"\n.MODEL QX NPN (IS=1e-14 BF=200 VAF=100)\n* gmk: UNVERIFIED src=t range="t"\n.MODEL DX D (IS=2.5n N=1.75)\n'
RUN = '''#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
int main(int c, char** a) { static gmkdk::Model m, r; const double fs = 192000, f = std::atof(a[1]), amp = std::atof(a[2]); const bool st = c > 3; m.prepare(*orc::configs[0], fs, nullptr); r.prepare(*orc::configs[0], fs, nullptr);
    std::vector<double> o; for (int i = 0; i < 24000; ++i) { if (i % 64 == 0 && i > 8000) { const double p = 0.5 + 0.4 * std::sin(i * 1e-3); m.setPotsRt(&p); r.setPotsRt(&p); } if (i == 12000) { m.resetToDC(); r.resetToDC(); }
        const double u = amp * std::sin(2 * 3.14159265358979 * f * i / fs); double y, z = 0; if (st) m.processStereo(r, u, 0.5 * u, y, z); else y = m.process(u); o.push_back(y); o.push_back(z); }
#ifdef BLOCKS
    const int nb = m.portBlocks();
#else
    const int nb = 0;
#endif
    std::fprintf(stderr, "%d %ld %d", nb, m.fails + r.fails, int(m.dcok)); std::fwrite(o.data(), 8, o.size(), stdout); return 0; }'''


@unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
class PortBlocks(unittest.TestCase):
    def setUp(self): self.td = tempfile.mkdtemp(prefix='gmk_blk_'); self.addCleanup(shutil.rmtree, self.td, True)

    def put(self, name, text):
        p = os.path.join(self.td, name)
        with open(p, 'w', encoding='utf-8') as f: f.write(text)
        return p

    def build(self, net):
        opt = {'--set': 'RV1=0.5', '--gnd': 'GND,0V', '--map': self.put('m.tsv', MAP), '--models': self.put('l.lib', LIB), '--in': 'IN', '--out': 'OUT'}
        r = ospick.emit_cmd(GMK, self.put('n.net', net), opt, self.td); self.assertEqual(r.returncode, 0, r.stderr[-900:]); src = self.put('t.cpp', RUN); out = []
        jobs = [(os.path.join(self.td, tag + '.exe'), fl) for tag, fl in (('b', ['-DBLOCKS']), ('d', ['-DGMK_DK_PORT_BLOCKS=0', '-DGMK_DK_STEP_TOL=0']), ('s', ['-DGMK_DK_PORT_BLOCKS=0']))]
        jobs = [(exe, subprocess.Popen(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', *fl, '-I', self.td, src, '-o', exe], stderr=subprocess.PIPE, text=True)) for exe, fl in jobs]
        for exe, p in jobs: err = p.communicate()[1]; self.assertEqual(p.returncode, 0, err[-900:]); out.append(exe)
        return out

    def run1(self, exe, *a):
        r = subprocess.run([exe, *map(str, a)], capture_output=True, timeout=100); self.assertEqual(r.returncode, 0); nb, fails, dcok = map(int, r.stderr.split()); self.assertEqual(dcok, 1)
        return nb, fails, struct.unpack(f'{len(r.stdout) // 8}d', r.stdout)

    def compare(self, net, blocks):
        b, d, s = self.build(net)
        for a in ((1000, 0.1), (1000, 10), (15000, 10), (15000, 10, 'stereo')):
            nb, fb, yb = self.run1(b, *a); _, fd, yd = self.run1(d, *a); self.assertEqual((nb, fb, fd), (blocks, 0, 0), a)
            off = lambda y: max(abs(p - q) for p, q in zip(y, yd))
            # -120 dB of the peak in the worst sample; where the dense solver as shipped misses that (a core driven through its loop at 15 kHz), not worse than it. -120 dB rms always.
            self.assertLessEqual(off(yb), max(1e-6 * max(map(abs, yd)), off(self.run1(s, *a)[2])), a); self.assertLessEqual(sum((p - q) ** 2 for p, q in zip(yb, yd)), 1e-12 * sum(q * q for q in yd), a)

    def test_one_way(self): self.compare(ONEWAY, 3)

    def test_core_with_hysteresis(self): self.compare(CORE, 5)

    def test_weak_return_path_stays_dense(self): self.compare(WEAK, 0)

    def test_ring_stays_dense(self): self.compare(RING, 0)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
