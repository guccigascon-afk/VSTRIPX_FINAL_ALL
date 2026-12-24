#!/usr/bin/env python3
"""The per-sample products with the device Jacobian (blocks of 1-3 ports) run one block at a time (dk_rt/01_preamble_simd.h blockMul). Verifies, bit for bit against
the plain loop over all n x n entries: y = A x, y = (A - B) x, y += A x, for every order of blocks up to 8 ports, with and without the rows of a fixed size.
Usage: python3 -I kit/tests/test_dk_block_jac.py [path/to/gmk.py]"""
import os, shutil, subprocess, sys, tempfile
KIT = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[1]))) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CC = shutil.which('g++') or shutil.which('clang++')
if not CC: print('NOT RUN: g++ or clang++ not installed'); sys.exit(3)
SRC = r'''#include "gmk_dk_runtime.h"
static double rnd() { return double(std::rand()) / RAND_MAX * 2.0 - 1.0; }
static long bad = 0, runs = 0;
static void check(const std::vector<int>& sizes) {
    int n = 0; for (int b : sizes) n += b;
    std::vector<int> bz; for (int b : sizes) for (int k = 0; k < b; ++k) bz.push_back(b);
    std::vector<double> A(size_t(n * n)), B(size_t(n * n)), x(size_t(n), 0.0), y(size_t(n), 0.0), z(size_t(n), 0.0), w;
    for (int l0 = 0; l0 < n; l0 += bz[size_t(l0)]) for (int q = l0; q < l0 + bz[size_t(l0)]; ++q) { x[size_t(q)] = rnd(); y[size_t(q)] = rnd();
        for (int l = l0; l < l0 + bz[size_t(l0)]; ++l) { A[size_t(q * n + l)] = rnd(); B[size_t(q * n + l)] = rnd(); } }
    for (int mode = 0; mode < 3; ++mode) {
        w = y; z = y;
        for (int q = 0; q < n; ++q) { double a = 0.0; for (int l = 0; l < n; ++l) a += (A[size_t(q * n + l)] - (mode == 1 ? B[size_t(q * n + l)] : 0.0)) * x[size_t(l)]; w[size_t(q)] = mode == 2 ? w[size_t(q)] + a : a; }
        if (mode == 0) gmkdk::blockMul<false>(A.data(), nullptr, x.data(), z.data(), bz.data(), n);
        if (mode == 1) gmkdk::blockMul<false>(A.data(), B.data(), x.data(), z.data(), bz.data(), n);
        if (mode == 2) gmkdk::blockMul<true>(A.data(), nullptr, x.data(), z.data(), bz.data(), n);
        ++runs; for (int q = 0; q < n; ++q) bad += !(w[size_t(q)] == z[size_t(q)]);
    }
}
static void all(std::vector<int>& s, int left) { if (!s.empty()) check(s); for (int b = 1; b <= 3 && b <= left; ++b) { s.push_back(b); all(s, left - b); s.pop_back(); } }
int main() { std::vector<int> s; all(s, 8); std::printf("%ld runs, %ld wrong values\n", runs, bad); return bad || runs < 300; }
'''
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td, 't.cpp'); exe = os.path.join(td, 't')
    with open(p, 'w', encoding='utf-8') as fh: fh.write(SRC)
    r = subprocess.run([CC, '-std=c++17', '-O2', '-ffp-contract=off', '-Wall', '-Wextra', '-Werror', '-I', os.path.join(KIT, 'templates'), p, '-o', exe], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode: print('FAIL test_dk_block_jac: does not compile\n' + '\n'.join([l for l in r.stderr.splitlines() if 'error' in l][:4])); sys.exit(1)
    r = subprocess.run([exe], capture_output=True, text=True)
    print(('PASS' if r.returncode == 0 else 'FAIL') + ' test_dk_block_jac: ' + r.stdout.strip()); sys.exit(r.returncode)
