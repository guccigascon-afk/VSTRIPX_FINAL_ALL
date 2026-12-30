#!/usr/bin/env python3
"""Fast solver of 9..16 ports (dk_rt/01c_vec_newton.h, 03c_vec_newton.h) against solvePorts() of the same runtime. Usage: test_dk_vec_newton.py [gmk.py].

Circuits made here: a feedback amplifier with 3 to 5 transistors (NPN, PNP, one with base-emitter breakdown), 1 or 2 JFETs, 1 or 2 diodes, a pot; one of 16 diodes, one of 8 transistors, one of 5 JFETs.
- one more Newton step from an accepted sample, with the scalar device code, moves no port by 6e-7 V
- the same within 3e-7 V for 5 stiff JFETs whose channels change region during a step (6e-7 V with a fixed channel curvature)
- null <= -120 dB from 1 mV to 20 V, 100 Hz to 15 kHz and noise; the fast solver takes the samples and rarely gives one back; same against a -DGMK_KMT_OFF build
- moving pots, stereo, a copied Model, another circuit in the same Model, NaN and 1e30 V, the same bits after a reset, no allocation
- device constants of the fast solver poisoned with NaN, for all devices or one, and a NaN in one row of its inverse: that sample goes to solvePorts(), nothing is heard
- a diode with breakdown and a transistor with NKF 0.4 stay with solvePorts(), bit for bit
- faster than solvePorts() over all circuits together
"""
import array
import concurrent.futures
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].endswith('gmk.py') else os.path.join(KIT, 'tools', 'gmk.py')
RUNTIME = os.environ.get('GMK_TEST_TEMPLATES', os.path.join(KIT, 'templates'))
CXX = shutil.which('g++') or shutil.which('clang++')

G = '* gmk: UNVERIFIED src=t\n'
BJT = 'BF=200 BR=4 NF=1.01 NR=1.02 VAF=70 VAR=20 IKF=0.08 IKR=0.1 ISE=2e-15 NE=1.5 ISC=1e-14 NC=1.6'
LIB = ''.join(f'{G}.MODEL {c}\n' for c in (
    'DX D (IS=2.5n N=1.75)', 'DB D (IS=2.5n N=1.75 BV=6 IBV=1m NBV=2)', f'QN NPN (IS=1e-14 {BJT})', f'QP PNP (IS=2e-14 {BJT})', f'QB NPN (IS=1e-14 {BJT} VBBE=6 NBBE=1.5 IBBE=1e-5)',
    f'QK NPN (IS=1e-14 {BJT} NKF=0.4)', 'JX NJF (VTO=-1.5 BETA=1m LAMBDA=0.02 IS=1e-14)', 'JB NJF (VTO=-1.5 BETA=20m LAMBDA=0.02 IS=1e-14)'))


def amp(nq, nj, nd, q2='QN', d1='DX'):
    """Overall feedback from OUT to E1: every port depends on every other, so the circuit is neither cut nor solved in blocks."""
    n = ['.section MAIN 1', 'C1 C 100n 1=IN 2=B1', 'R1 R 330k 1=VP 2=B1', 'R2 R 47k 1=B1 2=0V', 'Q1 NPN QB C=C1 B=B1 E=E1', 'R3 R 10k 1=VP 2=C1', 'R4 R 1k 1=E1 2=0V',
         'C2 C 330n 1=C1 2=B2', 'R5 R 220k 1=VP 2=B2', 'R6 R 39k 1=B2 2=0V', f'Q2 NPN {q2} C=C2 B=B2 E=E2', 'R7 R 4.7k 1=VP 2=C2', 'R8 R 680 1=E2 2=0V',
         'Q3 NPN QN C=VP B=C2 E=E3', 'R9 R 2.2k 1=E3 2=VN', 'C3 C 10u 1=E3 2=OUT', 'R10 R 10k 1=OUT 2=0V', 'R11 R 47k 1=OUT 2=FB', 'C4 C 1u 1=FB 2=E1', 'C5 C 1n 1=C2 2=0V',
         'RG R 1meg 1=VN 2=GH', 'RV1 POT 100k HI=GH W=GJ LO=0V', 'C6 C 1u 1=B1 2=DJ', 'RJ R 1meg 1=DJ 2=0V',
         'J1 NJF JX D=DJ G=GJ S=0V']
    if nq > 3:
        n += ['Q4 PNP QP C=0V B=E3 E=E4', 'R12 R 3.3k 1=VP 2=E4', 'R13 R 22k 1=E4 2=E1']
    if nq > 4:
        n += ['Q5 PNP QP C=C5 B=C1 E=E5', 'R14 R 1.5k 1=VP 2=E5', 'R15 R 3.3k 1=C5 2=VN', 'R16 R 33k 1=C5 2=OUT']
    if nj > 1:
        n += ['J2 NJF JX D=E2 G=GJ S=S2', 'R17 R 470 1=S2 2=0V']
    n += [f'D1 D {d1} A=FB K=0V', 'R18 R 4.7k 1=FB 2=0V'] + (['D2 D DX A=0V K=FB'] if nd > 1 else [])
    return '\n'.join(n) + '\n'


def diodes(n):
    t = ['.section MAIN 1', 'C1 C 220n 1=IN 2=N0', 'C2 C 47n 1=N5 2=OUT', 'RL R 47k 1=OUT 2=0V', 'RV1 POT 10k HI=N3 W=N7 LO=0V']
    for q in range(n):
        t += [f'D{q + 1} D DX ' + (f'A=N{q} K=0V' if q & 1 else f'A=0V K=N{q}'), f'RA{q} R {1000 + 90 * q} 1=N{q} 2=N{(q + 1) % n}', f'RB{q} R 3.3k 1=N{q} 2=N{(q + 3) % n}']
    return '\n'.join(t) + '\n'


def followers(n):                                                              # n common-emitter stages side by side on shared supply and output resistors
    t = ['.section MAIN 1', 'RS R 100 1=VP 2=V1', 'RV1 POT 10k HI=OUT W=X LO=0V', 'RX R 1k 1=X 2=0V']
    for q in range(n):
        t += [f'C{q} C 100n 1=IN 2=B{q}', f'RB{q} R {270 + 20 * q}k 1=V1 2=B{q}', f'RD{q} R 47k 1=B{q} 2=0V', f'Q{q} {"PNP QP" if q == 3 else "NPN QN"} ' + (f'C=0V B=B{q} E=E{q}' if q == 3 else f'C=C{q} B=B{q} E=E{q}'),
              f'RE{q} R {(33 if q == 3 else 1) * 1000 + 50 * q} 1=E{q} 2={"V1" if q == 3 else "0V"}', f'RC{q} R {4700 + 200 * q} 1={"E3" if q == 3 else f"C{q}"} 2={"OUT" if q == 3 else "V1"}'] + ([] if q == 3 else [f'RO{q} R 47k 1=C{q} 2=OUT'])
    return '\n'.join(t) + '\n'


def shunts(n):                                                                 # n JFETs as variable resistors on one ring: both drain polarities, triode and pinched off
    t = ['.section MAIN 1', 'RG R 1meg 1=VN 2=GH', 'RV1 POT 100k HI=GH W=G LO=0V', 'CG C 100n 1=G 2=0V', 'C1 C 1u 1=IN 2=A', 'RA R 1k 1=A 2=0V', 'RL R 10k 1=N1 2=OUT', 'CL C 1n 1=OUT 2=0V', 'RO R 100k 1=OUT 2=0V']
    for q in range(n):
        t += [f'R{q} R {1500 + 300 * q} 1=A 2=N{q}', f'RB{q} R 3.3k 1=N{q} 2=N{(q + 1) % n}', f'J{q + 1} NJF JX D=N{q} G=G S=0V']
    return '\n'.join(t) + '\n'


NETS = {'g9': amp(3, 1, 1), 'g10': amp(3, 1, 2), 'g11': amp(4, 1, 1), 'g12': amp(4, 1, 2), 'g13': amp(4, 2, 1), 'g14': amp(5, 1, 2), 'g15': amp(5, 2, 1), 'g16': amp(5, 2, 2),
        'd16': diodes(16), 'q16': followers(8), 'j10': shunts(5), 'xd': amp(3, 1, 1, d1='DB'), 'xq': amp(3, 1, 1, q2='QK'), 'b10': shunts(5).replace('NJF JX', 'NJF JB')}
PORTS = {'g9': 9, 'g10': 10, 'g11': 11, 'g12': 12, 'g13': 13, 'g14': 14, 'g15': 15, 'g16': 16, 'd16': 16, 'q16': 16, 'j10': 10, 'xd': 9, 'xq': 9, 'b10': 10}

LIMIT = dict.fromkeys(NETS, -120.0); LIMIT['b10'] = -110.0                     # its channels short 99 % of the signal to ground: the same volts of error, a small output

HARNESS = r'''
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
#include <new>
#include <random>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>
#if defined(_MSC_VER)
#define NOINLINE __declspec(noinline)
#else
#define NOINLINE __attribute__((noinline))
#endif
static bool counting = false; static long allocs = 0;
NOINLINE void* operator new(std::size_t n) { if (counting) ++allocs; void* p = std::malloc(n ? n : 1); if (!p) throw std::bad_alloc(); return p; }
NOINLINE void operator delete(void* p) noexcept { std::free(p); }
NOINLINE void operator delete(void* p, std::size_t) noexcept { std::free(p); }
#define private public                                                          // the test reads and switches the solver; every standard header is in already
@INCLUDES@
#undef private
using gmkdk::Model; using gmkdk::Config;
static constexpr double kFs = 96000.0; static constexpr int kN = 3000;
struct Case { const char* name; const Config* c; };
static const Case kCases[] = {@CASES@};
struct Sig { double f, a; };                                                    // f 0: noise
static const Sig kSigs[] = {{1000, 0.001}, {100, 1}, {3000, 0.3}, {3000, 4}, {15000, 0.3}, {15000, 2}, {9000, 20}, {0, 0.5}, {0, 5}};
static std::vector<double> wave(const Sig& s, int n, unsigned seed = 1) {
    std::vector<double> x(static_cast<size_t>(n)); std::mt19937 g(seed); std::uniform_real_distribution<double> d(-1.0, 1.0);
    for (int i = 0; i < n; ++i) x[size_t(i)] = s.a * (s.f > 0 ? std::sin(6.283185307179586 * s.f * i / kFs) : d(g));
    return x;
}
static std::vector<double> play(Model& m, const std::vector<double>& x, bool pots = false) {
    std::vector<double> y(x.size()); double p[8]; counting = true;
    for (size_t i = 0; i < x.size(); ++i) {
        if (pots && i % 40 == 0) { for (double& q : p) q = 0.45 + 0.4 * std::sin(0.002 * double(i)); m.setPotsRt(p); }
        y[i] = m.process(x[i]);
    }
    counting = false; return y;
}
#ifdef GMK_VEC_NEWTON
static double db(const std::vector<double>& y, const std::vector<double>& z) {      // difference against the signal without its mean, dB; NaN counts as +999
    double e = 0, s = 0, m = 0; for (double v : z) m += v / double(z.size());
    for (size_t i = 0; i < y.size(); ++i) { e += (y[i] - z[i]) * (y[i] - z[i]); s += (z[i] - m) * (z[i] - m); }
    const double r = 10.0 * std::log10((e + 1e-300) / (s + 1e-300)); return std::isfinite(r) ? r : 999.0;
}
static double law(Model& m, const std::vector<double>& x) {                     // worst port voltage error of the accepted samples: one Newton step from there with the scalar device code, (I + Km J)^-1 Km (cur - i(v))
    double worst = 0, i[16] = {}; std::vector<double> J(256), A(272); const int n = m.nv, w = n + 1;
    for (double u : x) {
        m.process(u); std::fill(J.begin(), J.end(), 0.0); m.eval(m.v.data(), i, J.data());
        auto a = [&](int r, int c) -> double& { return A[size_t(r * w + c)]; };
        for (int r = 0; r < n; ++r) for (int c = 0; c <= n; ++c) { double e = r == c; for (int l = 0; l < n; ++l) e += m.Km[size_t(r * n + l)] * (c < n ? J[size_t(l * n + c)] : m.cur[size_t(l)] - i[l]); a(r, c) = e; }
        for (int k = 0; k < n; ++k) {
            int p = k; for (int r = k; r < n; ++r) if (std::fabs(a(r, k)) > std::fabs(a(p, k))) p = r;
            for (int c = 0; c <= n; ++c) std::swap(a(k, c), a(p, c));
            for (int r = 0; r < n; ++r) if (r != k) { const double f = a(r, k) / a(k, k); for (int c = k; c <= n; ++c) a(r, c) -= f * a(k, c); }
        }
        for (int k = 0; k < n; ++k) worst = std::max(worst, std::fabs(a(k, n) / a(k, k)));
    }
    return worst;
}
static double cpu() { return double(std::clock()) / CLOCKS_PER_SEC; }
int main(int, char** argv) {
    double tNew = 0, tOld = 0; std::FILE* o = std::fopen(argv[1], "wb"); if (!o) return 2;
    for (const auto& k : kCases) {
        Model F, O; F.prepare(*k.c, kFs, nullptr); O.prepare(*k.c, kFs, nullptr); O.vec.on = false; const bool on = F.vec.on;
        double null = -999, pot = -999, st = -999, poison = -999, lane = -999, lost = 0, late = -999, clean = -999, miss = 0; bool reset = true, copy = true, reuse = true; long solved = 0, back = 0, asked = 0, samples = 0;
        for (const auto& s : kSigs) {
            const auto x = wave(s, kN); F.resetToDC(); O.resetToDC(); const auto y = play(F, x), z = play(O, x); null = std::max(null, db(y, z)); samples += kN;
            std::fwrite(y.data(), sizeof(double), y.size(), o); F.resetToDC(); reset &= play(F, x) == y; if (on) { F.resetToDC(); miss = std::max(miss, law(F, x)); }
        }
        double edge = 0;
        if (on) { Model E; E.prepare(*k.c, kFs, nullptr); double p[8]; for (double& q : p) q = 0.9; E.setPotsRt(p); for (const auto& s : {Sig{1000, 0.05}, Sig{5000, 1}, Sig{15000, 2}, Sig{15000, 8}, Sig{0, 1}, Sig{0, 5}}) { E.resetToDC(); edge = std::max(edge, law(E, wave(s, kN))); } }
        solved = F.vec.solved; back = F.vec.fallbacks; const long fails = F.fails + O.fails, usedO = O.vec.solved;
        const auto a = wave({5000, 3}, kN), b = wave({0, 1}, kN, 7);
        F.setRtMode(true); O.setRtMode(true); F.resetToDC(); O.resetToDC(); pot = db(play(F, a, true), play(O, a, true)); pot = std::max(pot, db(play(F, b, true), play(O, b, true)));
        {   // stereo: each channel against its own mono run of the old solver
            Model L, R, P, Q; for (Model* m : {&L, &R, &P, &Q}) m->prepare(*k.c, kFs, nullptr); P.vec.on = Q.vec.on = false;
            std::vector<double> l(a.size()), r(a.size()); counting = true; for (size_t i = 0; i < a.size(); ++i) L.processStereo(R, a[i], b[i], l[i], r[i]); counting = false;
            st = std::max(db(l, play(P, a)), db(r, play(Q, b))); if (on && (L.vec.solved < kN - 50 || R.vec.solved < kN - 50)) st = 998;
        }
        {   // copy in the middle of a run; another circuit in the same Model
            Model A; A.prepare(*k.c, kFs, nullptr); play(A, a); Model B(A); Model C; C.prepare(*kCases[7].c, kFs, nullptr); play(C, a); const auto y = play(A, b); copy = play(B, b) == y; C = A; A.resetToDC();
            Model D; D.prepare(*kCases[7].c, kFs, nullptr); play(D, b); D.prepare(*k.c, kFs, nullptr); reuse = db(play(D, a), play(A, a)) < -200.0;
        }
#if defined(GMK_VEC_NEWTON)
        if (on) {   // broken device constants now and then: solvePorts() has to take that sample
            Model A, B; A.prepare(*k.c, kFs, nullptr); B.prepare(*k.c, kFs, nullptr); B.vec.on = false; std::vector<double> y(a.size()); const long f0 = A.vec.fallbacks;
            for (size_t i = 0; i < a.size(); ++i) { const bool p = i % 97 == 50; auto& D = A.vec.D; double* one = i % 2 ? &D.gs : D.nb ? &D.IS[i / 97 % size_t(D.nb)] : &D.jis[i / 97 % size_t(D.nj)]; const double was = *one;      // all lanes, or those of one device
                if (p) { *one = std::nan(""); ++asked; } y[i] = A.process(a[i]); if (p) *one = was; }
            const auto z = play(B, a); poison = db(y, z); lost = double(A.vec.lost) / double(std::max(1L, A.vec.fallbacks - f0)); asked -= A.vec.fallbacks - f0;                                 // each one must have come back: 0 or below
            A.resetToDC(); for (size_t i = 0; i < a.size(); ++i) {                                     // NaN in one row of the kept inverse: one port of the step is NaN, the others are fine
                if (i % 7 == 5 && A.vec.luOk) A.vec.AI[(i % size_t(A.nv)) * 16 + i / 7 % size_t(A.nv)] = std::nan("");
                y[i] = A.process(a[i]);
            }
            lane = db(y, z);
        }
#endif
        {   // NaN, Inf, absurd and 2.4e6 V samples, then clean input: the tail nulls against the old solver after the same, and settles to a run without them
            Model A, B, C; for (Model* m : {&A, &B, &C}) m->prepare(*k.c, kFs, nullptr); B.vec.on = false; const auto w = wave({700, 0.5}, 60000); auto bad = w; bad[500] = std::nan(""); bad[600] = INFINITY; bad[700] = 1e30; bad[800] = 2.4e6; bad[900] = -5e8;
            auto y = play(A, bad), z = play(B, bad), q = play(C, w); for (auto* s : {&y, &z, &q}) s->erase(s->begin(), s->end() - 4000);
            late = db(y, z); clean = db(y, q);
        }
        if (on) { const auto x = wave({15000, 1}, kN); double n = 1e9, q = 1e9; for (int t = 0; t < 7; ++t) { F.resetToDC(); O.resetToDC(); const double t0 = cpu(); play(F, x); const double t1 = cpu(); play(O, x); const double t2 = cpu(); n = std::min(n, t1 - t0); q = std::min(q, t2 - t1); } tNew += n; tOld += q; }
        std::printf("%s nv=%d on=%d null=%.1f miss=%.2g edge=%.2g pots=%.1f stereo=%.1f poison=%.1f lane=%.1f lost=%.2f late=%.1f clean=%.1f reset=%d copy=%d reuse=%d samples=%ld solved=%ld back=%ld missed=%ld fails=%ld old=%ld\n",
                    k.name, F.nv, int(on), null, miss, edge, pot, st, poison, lane, lost, late, clean, int(reset), int(copy), int(reuse), samples * 3, solved, back, asked, fails, usedO);
    }
    std::fclose(o); std::printf("allocs %ld speed %.4f\n", allocs, tOld / tNew);
}
#else
int main(int, char** argv) {                                                    // build without the solver: the same signals
    std::FILE* o = std::fopen(argv[1], "wb"); if (!o) return 2;
    for (const auto& k : kCases) { Model F; F.prepare(*k.c, kFs, nullptr); for (const auto& s : kSigs) { F.resetToDC(); const auto y = play(F, wave(s, kN)); std::fwrite(y.data(), sizeof(double), y.size(), o); } std::printf("%s nv=%d fails=%ld\n", k.name, F.nv, F.fails); }
    std::fclose(o);
}
#endif
'''


def has_avx2():
    try:
        with open('/proc/cpuinfo', encoding='utf-8') as f:
            return {'avx2', 'fma'} <= set(f.read().split())
    except OSError:
        return False


@unittest.skipUnless(CXX, 'NOT RUN: no C++ compiler')
@unittest.skipUnless(has_avx2(), 'NOT RUN: needs AVX2 and FMA')
class VecNewton(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.mkdtemp(prefix='gmk_vec_'); cls.addClassCleanup(shutil.rmtree, cls.td, True)
        for name, text in (('t.lib', LIB), ('t.tsv', 'VP\t-\trail\tt\t15\nVN\t-\trail\tt\t-15\n'), *((f'{k}.net', t) for k, t in NETS.items())):
            with open(os.path.join(cls.td, name), 'w', encoding='utf-8') as f:
                f.write(text)

        def emit(k):
            return subprocess.run([sys.executable, '-I', GMK, 'dk', 'emit', f'{k}.net', '--models', 't.lib', '--map', 't.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--config', 'MAIN=', '--name', k,
                                   '--outdir', f'o_{k}'], cwd=cls.td, capture_output=True, text=True, encoding='utf-8', errors='replace')
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            for k, r in zip(NETS, ex.map(emit, NETS)):
                if r.returncode:
                    raise AssertionError(f'emit {k}: ' + (r.stdout + r.stderr)[-1500:])
        src = HARNESS.replace('@INCLUDES@', '\n'.join(f'#include "o_{k}/{k}_dk.h"' for k in NETS)).replace('@CASES@', ', '.join(f'{{"{k}", {k}::configs[0]}}' for k in NETS))
        with open(os.path.join(cls.td, 'h.cpp'), 'w', encoding='utf-8') as f:
            f.write(src)
        for k in NETS:                                                         # every header includes the runtime under test
            shutil.copyfile(os.path.join(RUNTIME, 'gmk_dk_runtime.h'), os.path.join(cls.td, f'o_{k}', 'gmk_dk_runtime.h'))

        def build(job):
            exe, flags = job
            r = subprocess.run([CXX, '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', *flags, 'h.cpp', '-o', exe], cwd=cls.td, capture_output=True, text=True, encoding='utf-8', errors='replace')
            if r.returncode:
                raise AssertionError(r.stderr[:2500])
            r = subprocess.run([os.path.join(cls.td, exe), exe + '.bin'], cwd=cls.td, capture_output=True, text=True, timeout=300)
            return r.returncode, r.stdout
        with concurrent.futures.ThreadPoolExecutor(2) as ex:
            (cls.rc, cls.out), (cls.rcOff, cls.outOff) = ex.map(build, (('fast', ()), ('off', ('-DGMK_KMT_OFF',))))
        cls.rows = {l.split()[0]: dict(p.split('=') for p in l.split()[1:]) for l in cls.out.splitlines() if '=' in l}
        print(cls.out)

    def circuits(self, eligible=True):
        self.assertEqual(self.rc, 0, self.out)
        self.assertEqual(list(self.rows), list(NETS))
        return [(k, r) for k, r in self.rows.items() if not eligible or k[0] != 'x']

    def test_null_against_solve_ports(self):
        for k, r in self.circuits(False):
            with self.subTest(k):
                for q in ('null', 'pots', 'stereo'):
                    self.assertLess(float(r[q]), LIMIT[k], q)
                self.assertEqual(int(r['fails']), 0)

    def test_the_stop_test_keeps_its_promise(self):
        for k, r in self.circuits():
            with self.subTest(k):
                self.assertLess(float(r['miss']), 6e-7, 'volts still off the solution; kStepTol is 1e-7')
                self.assertLess(float(r['edge']), 3e-7, 'pots at 0.9: a JFET left its region in the last step, or its curvature is set too low')

    def test_it_is_used(self):
        for k, r in self.circuits():
            with self.subTest(k):
                self.assertEqual((int(r['nv']), int(r['on']), int(r['old'])), (PORTS[k], 1, 0))
                self.assertEqual(int(r['solved']) + int(r['back']), int(r['samples']))
                self.assertLess(int(r['back']), 0.001 * int(r['samples']))

    def test_other_circuits_keep_the_old_path(self):
        for k in ('xd', 'xq'):
            r = self.rows[k]
            self.assertEqual((int(r['nv']), int(r['on']), int(r['solved']), int(r['back'])), (PORTS[k], 0, 0, 0))
            self.assertLess(float(r['null']), -900.0, 'not the same bits')

    def test_state(self):
        for k, r in self.circuits(False):
            with self.subTest(k):
                self.assertEqual((r['reset'], r['copy'], r['reuse']), ('1', '1', '1'), 'bits after a reset / of a copy / after another circuit in the same Model')
                self.assertLess(float(r['late']), LIMIT[k])
                self.assertLess(float(r['clean']), -60.0, 'not recovered from NaN and absurd samples')

    def test_fallback(self):
        for k, r in self.circuits():
            with self.subTest(k):
                self.assertLessEqual(int(r['missed']), 0, 'a NaN was not noticed')
                self.assertLess(float(r['poison']), LIMIT[k])
                self.assertLess(float(r['lane']), LIMIT[k], 'a NaN in one port went through')
                self.assertLess(float(r['lost']), 1.5, 'iterations spent on a sample that is NaN from the first')

    def test_no_allocation_and_speed(self):
        w = self.out.splitlines()[-1].split()
        self.assertEqual(int(w[1]), 0)
        self.assertGreater(float(w[3]), 1.15, 'not faster than solvePorts()')

    def test_null_against_a_build_without_it(self):
        self.assertEqual(self.rcOff, 0, self.outOff)
        a, b = array.array('d'), array.array('d')
        for x, n in ((a, 'fast.bin'), (b, 'off.bin')):
            with open(os.path.join(self.td, n), 'rb') as f:
                x.frombytes(f.read())
        self.assertEqual(len(a), len(b)); n = 3000; per = len(a) // (n * len(NETS))
        for i in range(0, len(a), n):
            y, z = a[i:i + n], b[i:i + n]; m = sum(z) / n; e = sum((p - q) ** 2 for p, q in zip(y, z)); s = sum((q - m) ** 2 for q in z)
            with self.subTest(circuit=list(NETS)[i // n // per], signal=i // n % per):
                self.assertGreater(s, 0.0)
                self.assertLess(10 * math.log10((e + 1e-300) / s), -120.0)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
