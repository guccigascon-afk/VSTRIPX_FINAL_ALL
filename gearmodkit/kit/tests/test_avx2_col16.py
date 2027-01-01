#!/usr/bin/env python3
"""LU of 9..16 ports with the pivot order of the last full factorization (refreshOrdered_avx2).

- the kernel gives the solution of refreshKmJiColAvx2, and refuses a too small pivot or a NaN
- a model keeps the order while it runs, drops it when Km moves, nulls against the scalar build, and repeats to the bit after a reset
- the kernel is faster than the full one
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNTIME = os.environ.get('GMK_TEST_TEMPLATES', os.path.join(KIT, 'templates'))
CXX = shutil.which('g++') or shutil.which('clang++')

HEAD = r'''
#include <algorithm>
#include <atomic>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <limits>
#include <memory>
#include <mutex>
#include <random>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>
#define private public                                                          // the test reads ordOk; every standard header is in already
#include "gmk_dk_runtime.h"
#undef private
using namespace gmkdk;
'''

KERNEL = HEAD + r'''
static double now() { return double(std::clock()) / CLOCKS_PER_SEC; }
template <int N> void run() {
    constexpr int R = 32;
    alignas(32) static double KT[R][256], KP[R][256]; alignas(32) double A[256], B[256]; static double J[R][256];
    int bk[16], bz[16], pa[16]{}, at[16], pos[16]{}; double ia[16], ib[16], x[16], y[16];
    std::mt19937 r(7u * N); std::normal_distribution<double> g;
    for (int i = 0; i < N;) { const int b = i + 1 < N && i % 5 ? 2 : 1; for (int q = 0; q < b; ++q) { bk[i + q] = i; bz[i + q] = b; } i += b; }
    for (int m = 0; m < R; ++m) for (int i = 0; i < N; ++i) for (int j = 0; j < 16; ++j) {     // one matrix moving a little, as from sample to sample
        KT[m][i * 16 + j] = j < N ? (m ? KT[0][i * 16 + j] : g(r) * (i == j ? 3 : 1)) : 0.0;
        if (j < N) J[m][i * N + j] = m ? J[0][i * N + j] * (1 + 0.02 * g(r)) : g(r);
    }
    refreshKmJiColAvx2<N>(KT[0], J[0], bk, bz, A, pa, ia);
    for (int i = 0; i < N; ++i) at[i] = i;
    for (int k = 0; k < N; ++k) std::swap(at[k], at[pa[k]]);
    for (int i = 0; i < N; ++i) pos[at[i]] = i;
    int moved = 0; for (int i = 0; i < N; ++i) moved += at[i] != i;
    for (int m = 0; m < R; ++m) for (int l = 0; l < N; ++l) for (int i = 0; i < 16; ++i) KP[m][l * 16 + i] = i < N ? KT[m][l * 16 + at[i]] : 0.0;
    int refused = 0; double err = 0.0;
    for (int m = 0; m < R; ++m) {
        int pf[16]; refreshKmJiColAvx2<N>(KT[m], J[m], bk, bz, A, pf, ia);
        if (!refreshOrdered_avx2<N>(KP[m], J[m], bk, bz, pos, B, ib)) { ++refused; continue; }
        for (int i = 0; i < N; ++i) x[i] = y[i] = g(r);
        luSolve1Col_avx2<N>(A, pf, ia, x); luSolve1Col_avx2<N>(B, pa, ib, y);
        double d = 0, s = 0; for (int i = 0; i < N; ++i) { d = std::max(d, std::fabs(x[i] - y[i])); s = std::max(s, std::fabs(x[i])); }
        err = std::max(err, d / s);
    }
    // any one port in the wrong place, or a NaN slope, must be refused
    int bad = 0, nan = 0;
    for (int q = 0; q < N; ++q) {
        double Z[256]{}; int one[16], id[16]; for (int i = 0; i < N; ++i) { one[i] = 1; id[i] = i; }
        alignas(32) double Kz[256]{}; for (int i = 0; i < N; ++i) { Z[i * N + i] = 1.0; Kz[i * 16 + i] = 1.0; }
        const int o = (q + 1) % N; Kz[q * 16 + q] = -1.0 + 1e-3; Kz[q * 16 + o] = 1.0;                          // pivot q = 1e-3 of the entry below / beside it
        bad += q + 1 < N && refreshOrdered_avx2<N>(Kz, Z, id, one, id, B, ib);
        Kz[q * 16 + q] = 1.0; Z[q * N + q] = std::numeric_limits<double>::quiet_NaN(); nan += q + 1 < N && refreshOrdered_avx2<N>(Kz, Z, id, one, id, B, ib);
    }
    double to = 1e9, tn = 1e9, s = 0;
    for (int t = 0; t < 21; ++t) {
        const double a = now(); for (int q = 0; q < 200; ++q) for (int m = 0; m < R; ++m) { refreshKmJiColAvx2<N>(KT[m], J[m], bk, bz, A, pa, ia); s += ia[N - 1]; }
        const double b = now(); for (int q = 0; q < 200; ++q) for (int m = 0; m < R; ++m) { s += refreshOrdered_avx2<N>(KP[m], J[m], bk, bz, pos, B, ib); s += ib[N - 1]; }
        const double c = now(); to = std::min(to, b - a); tn = std::min(tn, c - b);
    }
    std::printf("%d %d %d %.3e %d %d %.6g %.6g%s\n", N, moved, refused, err, bad, nan, to, tn, s == 0.0 ? " " : "");
}
int main() { run<9>(); run<10>(); run<11>(); run<12>(); run<13>(); run<14>(); run<15>(); run<16>(); }
'''

MODEL = HEAD + r'''
static Config ladder(int nv) {                                                  // diodes both ways round on a coupled ladder, two capacitors, one pot
    Config c{}; c.name = "l"; c.nv = nv; c.ns = 2; c.M = nv + 2; c.npotgroups = 0;
    auto res = [&](int a, int b, double g) { c.G0.push_back({a, a, g}); if (b >= 0) { c.G0.push_back({b, b, g}); c.G0.push_back({a, b, -g}); c.G0.push_back({b, a, -g}); } };
    for (int q = 0; q < nv; ++q) {
        Dev d{}; d.kind = 0; d.k = q; d.p[0] = 2.5e-9; d.p[1] = 1.75; c.dev.push_back(d);
        res(q, -1, 1.0 / (160.0 + 25.0 * (q % 4))); res(q, (q + 1) % nv, 1.0 / 1800.0); res(q, (q + 3) % nv, 1.0 / 3300.0);
        c.Nv.push_back({q, q, 1.0}); c.Ni.push_back({q, q, 1.0});
        c.bu.push_back({q, 0, ((q & 1) ? -0.45 : 1.0) / 300.0}); c.bdc.push_back({q, 0, (q % 3 ? -0.15 : 0.35) / 1200.0}); c.d.push_back({q, 0, ((q & 1) ? -1.0 : 1.0) / nv});
    }
    for (int s = 0; s < 2; ++s) { const int m = nv + s; res(m, (s * 7) % nv, 1.0 / 1000.0); c.U.push_back({m, s, 1.0}); c.Q.push_back({s, m, 2.2e-7}); c.d.push_back({m, 0, 0.12}); }
    return c;
}
int main() {
    for (int nv = 9; nv <= 16; ++nv) {
        const Config c = ladder(nv); Model m; m.prepare(c, 48000.0, nullptr);
        auto play = [&](double f, double a, int n, std::vector<double>* y) { for (int i = 0; i < n; ++i) { const double o = m.process(a * std::sin(6.283185307179586 * f * i / 48000.0)); if (y) y->push_back(o); } };
        std::vector<double> y, z; m.resetToDC(); play(3000.0, 4.0, 4000, &y);
#if defined(GMK_KMT_AVX2)
        const int kept = m.ordOk; m.syncKmT(); const int after = m.ordOk;
#else
        const int kept = -1, after = -1;
#endif
        play(700.0, 9.0, 3000, nullptr); m.resetToDC();
#if defined(GMK_KMT_AVX2)
        const int fresh = m.ordOk;
#else
        const int fresh = -1;
#endif
        play(3000.0, 4.0, 4000, &z);
        std::printf("%d %d %d %d %d %ld", nv, kept, after, fresh, int(y == z), m.fails); for (double v : y) std::printf(" %.17g", v); std::puts("");
    }
}
'''


def has_avx2():
    try:
        with open('/proc/cpuinfo', encoding='utf-8') as f:
            return {'avx2', 'fma'} <= set(f.read().split())
    except OSError:
        return False


@unittest.skipUnless(CXX, 'no C++ compiler')
class Col16(unittest.TestCase):
    def build(self, src, *flags, opt='-O2'):
        d = tempfile.mkdtemp(prefix='gmk_col16_'); self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, 't.cpp')
        with open(p, 'w', encoding='utf-8') as f:
            f.write(src)
        r = subprocess.run([CXX, '-std=c++17', opt, '-Wall', '-Wextra', '-Werror', *flags, '-I', RUNTIME, p, '-o', os.path.join(d, 't')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[:1500])
        r = subprocess.run([os.path.join(d, 't')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[:1500])
        return [l.split() for l in r.stdout.splitlines()]

    @unittest.skipUnless(has_avx2(), 'needs AVX2 and FMA')
    def test_kernel(self):
        rows = self.build(KERNEL)
        self.assertEqual([int(r[0]) for r in rows], list(range(9, 17)))
        for n, moved, refused, err, bad, nan, _, _ in rows:
            with self.subTest(ports=n):
                self.assertGreater(int(moved), 0, 'the test matrix needs no row exchange')
                self.assertEqual(int(refused), 0)
                self.assertLess(float(err), 1e-11)
                self.assertEqual((int(bad), int(nan)), (0, 0), 'accepted a small pivot / a NaN')
        # over all sizes together: one size alone is a few ms, and a shared CI machine once gave 1.095 for 14 ports with the other seven above 1.1
        old, new = (sum(float(r[k]) for r in rows) for k in (6, 7))
        self.assertGreater(old / new, 1.1, ' '.join(f'{r[0]}: {float(r[6]) / float(r[7]):.2f}' for r in rows))

    def test_model(self):
        rows, ref = self.build(MODEL, opt='-O1'), self.build(MODEL, '-DGMK_KMT_OFF', opt='-O1')
        self.assertEqual(len(rows), len(ref))
        for r, q in zip(rows, ref):
            with self.subTest(ports=r[0]):
                self.assertEqual(r[4:6], ['1', '0'], 'not the same bits after a reset, or a failed sample')
                if has_avx2():
                    self.assertEqual(r[1:4], ['1', '0', '0'], 'order not kept while running, or kept after Km moved / after a reset')
                y, z = [float(x) for x in r[6:]], [float(x) for x in q[6:]]
                self.assertGreater(max(map(abs, z)), 0.05)
                self.assertLess(sum((a - b) ** 2 for a, b in zip(y, z)), 1e-14 * sum(b * b for b in z), 'null above -140 dB')

    def test_no_heap_in_kernel(self):
        with open(os.path.join(RUNTIME, 'gmk_dk_runtime.h'), encoding='utf-8') as f:
            t = f.read()
        body = re.search(r'inline bool refreshOrdered_avx2\(.*?\n}\n', t, re.S)
        self.assertIsNotNone(body, 'refreshOrdered_avx2 missing')
        self.assertIsNone(re.search(r'\bnew\b|malloc|vector|resize|assign', body.group(0)))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
