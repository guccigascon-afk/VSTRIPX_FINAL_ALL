#!/usr/bin/env python3
"""One absurd input sample must not break the DK runtime for good, and an impossible MOSFET size is no card. Usage: test_dk_absurd_input.py [gmk.py].
- a finite sample of 1e19 .. 1e39 V (a float carries it) on a clipper: Newton's residual rounded to 0 far from any solution, that point was committed, and the circuit
  rang or refused every later sample;
- a 2.4e6 V sample that is accepted and charges a capacitor so far that the next output is over the 1e6 V ceiling: every later sample was refused, silence for ever;
- NaN and Inf for longer than the restart limit still leave the state alone; mono, stereo (the other channel does not notice), no allocation;
- KP W/L that is 0, infinite or beyond any transistor stops the emitter.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].endswith('gmk.py') else os.path.join(KIT, 'tools', 'gmk.py')
CXX = shutil.which('g++') or shutil.which('clang++')
G = '* gmk: UNVERIFIED src=t\n'
LIB = f'{G}.MODEL DX D (IS=2.5n N=1.75)\n{G}.MODEL MN NMOS (KP=2m VTO=1.2 LAMBDA=0.02 IS=2e-14)\n{G}.MODEL MP PMOS (KP=2m VTO=-1.5 LAMBDA=0.01)\n'
NETS = {
    'diode': 'R1 R 1k 1=IN 2=OUT\nD1 D DX A=OUT K=0V\nD2 D DX A=0V K=OUT\nC3 C 10n 1=OUT 2=0V\n',
    'body diodes': 'R1 R 10k 1=IN 2=OUT\nM1 NMOS MN D=OUT G=0V S=0V\nM2 PMOS MP D=OUT G=0V S=0V\nC3 C 1n 1=OUT 2=0V\n',
    'switch': 'R1 R 2.2k 1=IN 2=OUT\nM1 NMOS MN D=OUT G=X S=X\nM2 NMOS MN D=0V G=X S=X\nRX R 1meg 1=X 2=0V\nC3 C 10n 1=OUT 2=0V\n',
}
HARNESS = r'''
#include <cstdio>
#include <cstdlib>
#include <new>
#if defined(_MSC_VER)
#define NOINLINE __declspec(noinline)
#else
#define NOINLINE __attribute__((noinline))
#endif
static bool counting = false; static long allocs = 0;
NOINLINE void* operator new(std::size_t n) { if (counting) ++allocs; void* p = std::malloc(n ? n : 1); if (!p) throw std::bad_alloc(); return p; }
NOINLINE void operator delete(void* p) noexcept { std::free(p); }
NOINLINE void operator delete(void* p, std::size_t) noexcept { std::free(p); }
#include "t_dk.h"
static double wave(int n) { return 0.5 * std::sin(6.283185307179586 * 1000.0 * n / 48000.0); }
// bad samples at n0 .. n0 + len - 1, clean sine around them; the last 1000 samples against a run that never saw them
int main(int, char** argv) {
    const int len = std::atoi(argv[1]), kLate = 8000, kEnd = 9000; const double lo = std::atof(argv[2]), hi = std::atof(argv[3]); int bad = 0, cases = 0;
    gmkdk::Model ref, L, R; for (auto* m : {&ref, &L, &R}) m->prepare(*t::configs[0], 48000.0, nullptr);
    std::vector<double> y0(kEnd); for (int n = 0; n < kEnd; ++n) y0[size_t(n)] = ref.process(wave(n));
    for (int k = 0; k < 96; ++k) for (int stereo = 0; stereo < 2; ++stereo) {
        const double u = lo > 0.0 ? (k & 1 ? -1.0 : 1.0) * lo * std::pow(hi / lo, k / 95.0) : k % 3 == 0 ? std::nan("") : k % 3 == 1 ? INFINITY : -1.7976931348623157e308;
        L.resetToDC(); R.resetToDC(); double e = 0.0, s = 0.0, other = 0.0; bool fin = true; long late = 0; const int n0 = 500 + k; counting = true;
        for (int n = 0; n < kEnd; ++n) {
            const double x = n >= n0 && n < n0 + len ? u : wave(n); double y = 0.0, z = y0[size_t(n)];
            if (stereo) L.processStereo(R, x, wave(n), y, z); else y = L.process(x);
            fin = fin && std::isfinite(y); other = std::max(other, std::fabs(z - y0[size_t(n)]));
            if (lo <= 0.0 && len > 100 && n == n0 + len) { const double d = std::fabs(y - y0[size_t(n)]); if (!(d < 0.6)) fin = false; }
            if (n == kLate) late = L.fails;
            if (n >= kLate) { e += (y - y0[size_t(n)]) * (y - y0[size_t(n)]); s += y0[size_t(n)] * y0[size_t(n)]; }
        }
        counting = false; ++cases; const bool ok = fin && e < 1e-10 * s && L.fails == late && other < 1e-9;
        if (!ok && ++bad <= 3) std::printf("  u %.4g stereo %d: finite %d, late null %.1f dB, late refusals %ld, other channel %.2g\n", u, stereo, int(fin), 10.0 * std::log10((e + 1e-300) / s), L.fails - late, other);
    }
    std::printf("cases %d bad %d allocs %ld ref fails %ld", cases, bad, allocs, ref.fails); return bad || allocs || ref.fails ? 1 : 0;
}
'''
HOLD = r'''
#include <cstdio>
#include "t_dk.h"
int main() {                                       // a run of bad inputs longer than the restart limit is a pause: the capacitor keeps its charge to the bit; the restart itself keeps the control voltage
    gmkdk::Model a, b; a.prepare(*t::configs[0], 48000.0, nullptr); b.prepare(*t::configs[0], 48000.0, nullptr); double d = 0.0;
    for (int n = 0; n < 511; ++n) { const double u = 0.5 * std::sin(0.13 * n); a.process(u); b.process(u); }
    const long f0 = a.fails; for (int n = 0; n < 1000; ++n) d = std::max(d, std::fabs(a.process(n & 1 ? std::nan("") : 1e30)));
    for (int n = 511; n < 520; ++n) { const double u = 0.5 * std::sin(0.13 * n); d = std::max(d, std::fabs(a.process(u) - b.process(u))); }
    const long f1 = a.fails; a.ecVal = 1.5; a.process(2.4e6); for (int n = 0; n < 200; ++n) a.process(0.0);
    std::printf("moved %.3g, refused %ld, control voltage %.3g", d, f1 - f0, a.ecVal); return d == 0.0 && f1 - f0 == 1000 && a.fails > f1 && a.ecVal == 1.5 ? 0 : 1;
}
'''


class AbsurdInput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.mkdtemp(prefix='gmk_absurd_')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.td, ignore_errors=True)

    def emit(self, net, lib=LIB):
        wd = tempfile.mkdtemp(dir=self.td)
        for name, text in (('t.net', net), ('t.lib', lib), ('t.tsv', ''), ('h.cpp', HARNESS), ('hold.cpp', HOLD)):
            with open(os.path.join(wd, name), 'w', encoding='utf-8') as f:
                f.write(text)
        return wd, subprocess.run([sys.executable, '-I', GMK, 'dk', 'emit', 't.net', '--models', 't.lib', '--map', 't.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
                                   '--config', 'MAIN=', '--name', 't', '--outdir', 'o'], cwd=wd, capture_output=True, text=True, encoding='utf-8', errors='replace')

    def build(self, net, src='h.cpp'):
        wd, r = self.emit(NETS[net])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        exe = os.path.join(wd, 'h.exe')
        r = subprocess.run([CXX, '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', '-Io', src, '-o', exe], cwd=wd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return exe

    def recovers(self, exe, *args):
        r = subprocess.run([exe, *map(str, args)], capture_output=True, text=True, timeout=300)
        print(f'  {args}: {r.stdout.strip()}')
        self.assertEqual(r.returncode, 0, r.stdout)

    @unittest.skipUnless(CXX, 'NOT RUN: no C++ compiler')
    def test_one_huge_sample_on_a_clipper(self):
        for net in ('diode', 'body diodes'):
            with self.subTest(net):
                exe = self.build(net)
                self.recovers(exe, 1, 1e19, 1e39)
                self.recovers(exe, 100, 1e300, 1.7e308)
                self.recovers(exe, 100, 0, 0)

    @unittest.skipUnless(CXX, 'NOT RUN: no C++ compiler')
    def test_a_state_that_drives_the_output_over_the_ceiling(self):
        self.recovers(self.build('switch'), 1, 1e6, 1e7)

    @unittest.skipUnless(CXX, 'NOT RUN: no C++ compiler')
    def test_bad_inputs_are_a_pause(self):
        r = subprocess.run([self.build('switch', 'hold.cpp')], capture_output=True, text=True, timeout=300)
        print('  ' + r.stdout)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_impossible_size_is_refused(self):
        for card, ok in (('KP=1 W=1e200 L=1e-200', 0), ('KP=1e-200 W=1e-200 L=1', 0), ('KP=1e8', 0), ('KP=20u W=1 L=1u', 1), ('KP=100', 1)):
            with self.subTest(card):
                _, r = self.emit(NETS['switch'], f'{G}.MODEL MN NMOS (VTO=1.2 {card})\n')
                self.assertEqual(r.returncode == 0, bool(ok), r.stdout + r.stderr)
                if not ok:
                    self.assertIn('KP W/L', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
