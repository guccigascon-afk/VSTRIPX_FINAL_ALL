#!/usr/bin/env python3
"""Chan hysteresis core (device kind 12, T1_BS .. T1_KMIN in sync_map). Usage: test_ag_p5_chan_core.py [gmk.py].
The fixture constants are synthetic (a small nickel line transformer), not a measured part.
- curve: remanence, coercivity, loop area > 0, slope = finite difference, a minor loop stays inside the major one;
- circuit: the C++ runtime against a reference written here (scalar flux equation, bisection, its own branch bookkeeping) and against dk_engine.py;
- no hysteresis left (HC 1e-3) and a DC bias: against ngspice;
- runtime contract: reset = newly prepared, a refused sample moves nothing, stereo = mono, port blocks = dense, inner steps converge to a high rate, no allocation;
- the older core (T1_SAT, kind 2) is emitted as before; a wrong or half set of constants stops with FAIL; RPAR loads the winding.
"""
import math, os, shutil, subprocess, sys, tempfile, unittest
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].endswith('gmk.py') else os.path.join(KIT, 'tools', 'gmk.py')
sys.path.insert(0, os.path.dirname(GMK))
import dk_engine as dk  # noqa: E402
from gmk.dk.common import _config_cpp_literal, core_params  # noqa: E402
from gmk.gate.validators import has_core_curve  # noqa: E402

MU0 = 4e-7 * math.pi
CORE = dict(BS=0.75, BR=0.45, HC=4.0, AREA=1.2e-4, LPATH=0.085, LGAP=5e-6, TURNS=900.0, KMIN=20.0)
SOFT = dict(CORE, HC=1e-3, BR=CORE['BS'] / (1 + 4.0 / 1e-3))          # a = HC (BS/BR - 1) = 4 A/m, no hysteresis to speak of
RS, RL, LM = 600.0, 10e3, 20.0
NET = '.section MAIN 1\nRS R 600 1=IN 2=P\nT1 XFMR 1:1 P_TOP=P P_BOTTOM=0V S_TOP=OUT S_BOTTOM=0V\nRL R 10k 1=OUT 2=0V\n'
DCNET = NET + 'RB R 2.2k 1=VCC 2=P\n'
BLK = ('.section MAIN 1\nR1 R 2.2k 1=IN 2=A\nC1 C 10n 1=A 2=0V\nD1 D DX A=A K=0V\nD2 D DX A=0V K=A\nU1 NE5534 NE5534 2=FB 3=A 4=VN 6=UO 7=VP\nR2 R 10k 1=UO 2=FB\nR3 R 2.2k 1=FB 2=0V\n'
       'R4 R 100 1=UO 2=PRI\nT1 XFMR 1:1 P_TOP=PRI P_BOTTOM=0V S_TOP=SEC S_BOTTOM=0V\nR5 R 1k 1=SEC 2=0V\nU2 NE5534 NE5534 2=FB2 3=SEC 4=VN 6=U2O 7=VP\nR6 R 10k 1=U2O 2=FB2\nR7 R 1k 1=FB2 2=0V\n'
       'R8 R 1k 1=U2O 2=OUT\nD3 D DX A=OUT K=0V\nD4 D DX A=0V K=OUT\nR9 R 100k 1=OUT 2=0V\nR10 R 2.2k 1=OUT 2=N5\nD5 D DX A=N5 K=0V\n')
LIB = '* gmk: UNVERIFIED src=t range="t"\n.MODEL DX D (IS=2.5n N=1.75)\n'
LINEAR = {'LM': LM, 'K': 0.999999, 'DCR_P': 1e-3, 'DCR_S': 1e-3}


def fmap(core, **more):
    rows = {**{f'T1_{k}': v for k, v in {**LINEAR, **core}.items()}, **more}
    return ''.join(f'{k}\t-\tfixture\tset\t{v!r}\n' for k, v in rows.items())


def db(e, r): return 10 * math.log10((np.sum(np.square(e)) + 1e-300) / np.sum(np.square(r)))


class Ref:
    """The curve again, on its own: bisection on the field x, branches kept as (sign, x, h) of the last turn."""
    def __init__(s, c): s.c = c; s.a = c['HC'] * (c['BS'] / c['BR'] - 1); s.turn = (0, 0.0, 0.0); s.now = (0.0, 0.0, 0.0)
    def m(s, x): return x / (abs(x) + s.a)
    def h(s, x, t):
        sg, xt, ht = t; hc = s.c['HC']; return sg * hc - (sg * hc - ht) / (1 + s.c['KMIN'] * abs(s.m(x) - s.m(xt))) ** 2
    def at(s, lam):
        c = s.c; B = lam / (c['TURNS'] * c['AREA']); sg = 1 if B >= s.now[0] else -1
        t = s.turn if s.turn[0] == sg else (sg, 0.0, 0.0) if s.turn[0] == 0 else (sg, s.now[1], s.now[2])
        lo, hi = -1e7, 1e7
        lo, hi = (max(lo, t[1]), hi) if sg > 0 else (lo, min(hi, t[1]))
        for _ in range(200):
            x = 0.5 * (lo + hi)
            if x in (lo, hi): break
            if c['BS'] * s.m(x) + MU0 * (x + s.h(x, t)) < B: lo = x
            else: hi = x
        x = 0.5 * (lo + hi); h = s.h(x, t)
        return ((x + h) * c['LPATH'] + c['LGAP'] / MU0 * B) / c['TURNS'], t, (B, x, h)
    def keep(s, r): s.turn, s.now = r[1], r[2]


def reference(core, u, fs):
    """RS - winding - RL as one flux equation, trapezoidal like the runtime: lam' = P, (u - P)/RS = i(lam) + P/RL."""
    R = Ref(core); g = 1 / RS + 1 / RL; lam = P0 = 0.0; y = np.empty(len(u))
    for n, un in enumerate(u):
        lo, hi = lam - 1.0, lam + 1.0
        f = lambda l: l - lam - (P0 + (un / RS - R.at(l)[0]) / g) / (2 * fs)
        a, b = lam - 0.01, lam + 0.01; fa, fb = f(a), f(b); assert fa < 0 < fb
        for _ in range(100):                                          # Illinois regula falsi: no slope used
            l = (a * fb - b * fa) / (fb - fa); fl = f(l)
            if fl == 0 or abs(b - a) < 1e-17: break
            if fl < 0: a, fa = l, fl; fb *= 0.5 if _ and side == 1 else 1.0; side = 1
            else: b, fb = l, fl; fa *= 0.5 if _ and side == 2 else 1.0; side = 2
            if abs(fl) < 1e-18: break
        r = R.at(l); R.keep(r); lam = l; P0 = y[n] = (un / RS - r[0]) / g
    return y


RUN = r'''
#include <algorithm>
#include <atomic>
#include <cmath>
#include <complex>
#include <sstream>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <new>
#include <string>
#include <vector>
static std::atomic<long> allocs{0};
#if defined(__GNUC__) && !defined(__clang__)
#pragma GCC diagnostic ignored "-Wmismatched-new-delete"
#endif
void* operator new(std::size_t n) { ++allocs; if (void* p = std::malloc(n ? n : 1)) return p; throw std::bad_alloc(); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
#define private public
#include "c_dk.h"
#undef private
using gmkdk::Model;
static int bad = 0;
static void chk(bool ok, const char* w, double x = 0) { std::printf("%s %s (%.4g)\n", ok ? "PASS" : "FAIL", w, x); bad += !ok; }
static std::vector<double> mem(const Model& m) { std::vector<double> o; for (auto& d : m.dev) if (d.kind == 12) o.insert(o.end(), d.p + 9, d.p + 17); return o; }
int main(int argc, char** a) {
    const auto& c = *c::configs[0]; const std::string k = a[1]; const double fs = std::atof(a[2]);
    if (k == "run" || k == "inner") {                                     // input doubles on stdin, output on stdout
        static gmkdk::InnerSteps m; m.steps = k == "inner" ? 3 : 0; m.prepare(c, fs, nullptr); double u; std::vector<double> in, y;
        while (std::fread(&u, 8, 1, stdin) == 1) in.push_back(u);
        y.resize(in.size()); const long n0 = allocs; for (size_t i = 0; i < in.size(); ++i) y[i] = m.process(in[i]);
        std::fprintf(stderr, "%ld %d %ld %ld %ld %d", m.model.fails, int(m.model.dcok), long(allocs - n0), m.model.maxit, m.model.iters, m.model.portBlocks());
        std::fwrite(y.data(), 8, y.size(), stdout); return 0;
    }
    const double amp = std::atof(a[3]); const int blocks = std::atoi(a[4]); (void)argc;
    auto sine = [&](int i, double f) { return amp * std::sin(6.283185307179586 * f * i / fs); };
    Model m, r, one, half, f; for (Model* q : {&m, &r, &one, &half, &f}) q->prepare(c, fs, nullptr);
    const auto m0 = mem(m); chk(m0.size() == 8, "one kind 12 core with 8 numbers of memory", double(m0.size())); chk(m.portBlocks() == blocks, "port blocks", m.portBlocks());
    double y, z, d = 0; const long n0 = allocs;
    for (int i = 0; i < 9600; ++i) { const double u = sine(i, 60) + 0.3 * sine(i, 1370); m.processStereo(r, u, 0.5 * u, y, z); d = std::max({d, std::fabs(y - one.process(u)), std::fabs(z - half.process(0.5 * u))}); }
    chk(allocs == n0, "no allocation in process and processStereo", double(allocs - n0)); chk(d < 1e-6 * amp, "stereo = mono", d); chk(m.fails + r.fails + one.fails == 0, "no failed sample", double(m.fails));
    const auto before = mem(m); chk(before != m0, "the core remembers");
    for (int i = 0; i < 20; ++i) { m.processStereo(r, std::nan(""), 0.0, y, z); one.process(std::numeric_limits<double>::infinity()); }
    chk(mem(m) == before && m.fails >= 20, "NaN: refused, memory as it was", double(m.fails)); chk(mem(one)[7] == before[7] && one.fails >= 20, "Inf: refused in mono", double(one.fails));
    for (Model* q : {&m, &r}) q->resetToDC();
    chk(mem(m) == m0, "reset brings the memory of the operating point back");
    d = 0; for (int i = 0; i < 4800; ++i) { m.process(0) ; }
    m.resetToDC(); for (int i = 0; i < 4800; ++i) d = std::max(d, std::fabs(m.process(sine(i, 60)) - f.process(sine(i, 60))));
    chk(d == 0.0, "after reset = newly prepared, bit for bit", d);
    {   // operating-point current for the linear parts: taken with the memory of the operating point, whatever the core remembers now
        for (int i = 0; i < 700; ++i) one.process(sine(i, 60));
        const auto now = mem(one); one.evalDc(one.vdc.data(), one.curDc.data(), nullptr); double e = 0;
        for (auto& q : one.dev) if (q.kind == 12) e = std::fabs(one.curDc[q.k]);
        chk(mem(one) == now, "evalDc gives the memory back"); chk(e < 1e-15, "no excess current at the operating point", e);
    }
    for (auto& q : one.dev) if (q.kind == 12) {      // the slope Newton gets = finite difference, on both branches, from the origin to deep saturation
        double e = 0; const double full = q.p[0] / q.c[1], h = 1e-7 * full;
        for (double b_ : {-1.3, -0.97, -0.4, -1e-3, 2e-3, 0.5, 0.9, 1.02}) { const double l = b_ * full, g = gmkdk::chanAt(q, l).g; e = std::max(e, std::fabs((gmkdk::chanAt(q, l + h).i - gmkdk::chanAt(q, l - h).i) / (2 * h) / g - 1)); }
        chk(e < 1e-4, "slope = finite difference", e);
    }
    {   // a port table has no memory: refused
        gmkdk::Config t = c; const size_t n = size_t(t.nv); gmkdk::TableBasis b; b.fs = fs; b.N = n == 1 ? 2048 : 8; b.k = b.r = int(n); b.p0.assign(n, 0.0); b.i0.assign(n, 0.0); b.G.assign(n * n, 0.0);
        std::vector<double> I(n * n, 0.0); for (size_t i = 0; i < n; ++i) I[i * n + i] = 1.0;
        b.B = b.W = b.R = b.RT = I; b.lo.assign(n, -0.2); b.hi.assign(n, 0.2); t.tables.push_back(b);
        if (n == 1) { Model q; q.prepare(t, fs, nullptr); q.setTable(true); chk(!q.tableOn(), "port table refused"); }
    }
    {   // inner steps: first half solved, second half refused -> the whole step is taken back, core included
        gmkdk::InnerSteps q; q.steps = 2; q.prepare(c, fs, nullptr); for (int i = 0; i < 800; ++i) q.process(sine(i, 60));
        const auto now = mem(q.model); const auto s0 = q.model.s;
        q.before(1); q.model.process(amp); q.after(1); const bool ran = mem(q.model) != now && q.model.fails == 0; q.before(2); q.model.process(std::nan("")); q.after(2);
        chk(ran && q.model.fails > 0, "half a step ran, half was refused", double(q.model.fails)); chk(mem(q.model) == now && q.model.s == s0, "a lost inner step takes the core back too");
    }
    return bad ? 1 : 0;
}
'''


@unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
class Chan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.mkdtemp(prefix='gmk_chan_'); cls.exes = {}; c = cls(); c.setup(NET, fmap(CORE))          # first call imports the engine, before the threads
        with ThreadPoolExecutor(4) as ex: list(ex.map(lambda b: c.exe(b[0], b[1], *b[2]), BUILDS))

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.td, True)

    def files(self, net, mp):
        wd = tempfile.mkdtemp(dir=self.td)
        for n, t in (('c.net', net), ('c.lib', LIB), ('c.tsv', mp)):
            with open(os.path.join(wd, n), 'w', encoding='utf-8') as f: f.write(t)
        return wd

    def gmk(self, wd, cmd, *more):
        return subprocess.run([sys.executable, '-I', GMK, 'dk', cmd, 'c.net', '--models', 'c.lib', '--map', 'c.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', *more], cwd=wd, capture_output=True, text=True, encoding='utf-8')

    def runTest(self): pass

    def exe(self, net, mp, *flags):
        key = (net, mp, flags)
        if key not in self.exes:
            wd = self.files(net, mp); r = self.gmk(wd, 'emit', '--config', 'MAIN=', '--name', 'c', '--outdir', 'o'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(wd, 'r.cpp'), 'w', encoding='utf-8') as f: f.write(RUN)
            x = os.path.join(wd, 'r.exe'); r = subprocess.run(['g++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', *flags, '-Io', 'r.cpp', '-o', x], cwd=wd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-2500:]); self.exes[key] = x
        return self.exes[key]

    def play(self, x, u, fs, mode='run'):
        r = subprocess.run([x, mode, str(fs)], input=np.asarray(u, float).tobytes(), capture_output=True, timeout=300); self.assertEqual(r.returncode, 0, r.stderr)
        fails, dcok, al, maxit, iters, nb = map(int, r.stderr.split()); self.assertEqual((fails, dcok, al), (0, 1, 0)); self.info = (maxit, iters / max(len(u), 1), nb)
        return np.frombuffer(r.stdout)

    def test_curve(self):
        p = dk.chan_card({**CORE, 'LM': LM}); na = CORE['TURNS'] * CORE['AREA']
        def go(path):
            H, B = [], []
            for b in path: dk.chan_commit(p, b * na); H.append(p['XP'] + p['HP']); B.append(b)
            return np.array(H), np.array(B)
        bp = 0.7415; go(np.linspace(0, bp, 2000)); hd, bd = go(np.linspace(bp, -bp, 4000)); hu, bu = go(np.linspace(-bp, bp, 4000)); hd, bd = go(np.linspace(bp, -bp, 4000))
        self.assertAlmostEqual(np.interp(0, hd[::-1], bd[::-1]), CORE['BR'], delta=0.02 * CORE['BR']); self.assertAlmostEqual(np.interp(0, hu, bu), -CORE['BR'], delta=0.02 * CORE['BR'])
        self.assertAlmostEqual(np.interp(0, bu, hu), CORE['HC'], delta=0.02 * CORE['HC'])
        area = np.trapezoid(np.r_[hu, hd], np.r_[bu, bd]) if hasattr(np, 'trapezoid') else np.trapz(np.r_[hu, hd], np.r_[bu, bd]); self.assertGreater(area, 5.0)
        go(np.linspace(-bp, 0.2, 500)); hm, bm = go(np.linspace(0.2, 0.0, 200)); self.assertTrue(np.all(hm <= np.interp(bm, bu, hu) + 1e-9)); self.assertTrue(np.all(hm >= np.interp(bm, bd[::-1], hd[::-1]) - 1e-9))
        for b in (-0.9, -0.3, -1e-4, 1e-3, 0.4, 0.76):
            e = 1e-7 * na; i, g, _ = dk.chan_eval(p, b * na); num = (dk.chan_eval(p, b * na + e)[0] - dk.chan_eval(p, b * na - e)[0]) / (2 * e); self.assertLess(abs(num / g - 1), 1e-4, b)

    def test_circuit_against_reference_and_python(self):
        fs = 96000; n = 4800; t = np.arange(n) / fs; x = self.exe(NET, fmap(CORE))
        sig = (('60 Hz 12 V', 12 * np.sin(2 * np.pi * 60 * t)), ('60 Hz 0.5 V', 0.5 * np.sin(2 * np.pi * 60 * t)), ('1 kHz 14 V', 14 * np.sin(2 * np.pi * 1000 * t)), ('two tones', 8 * np.sin(2 * np.pi * 50 * t) + 2 * np.sin(2 * np.pi * 1370 * t)))
        with ProcessPoolExecutor(4) as ex: refs = list(ex.map(reference, [CORE] * 4, [u for _, u in sig], [fs] * 4))
        for (name, u), r in zip(sig, refs):
            y = self.play(x, u, fs); lin = u * RL / (RS + RL); d = db(y - r, r); effect = db(r - lin, r)
            print(f'  {name}: C++ vs reference {d:.1f} dB (the core itself moves the output {effect:.1f} dB), iterations mean {self.info[1]:.2f} max {self.info[0]}')
            self.assertLess(d, -90, name); self.assertLess(d, effect - 40, name)
        S = self.setup(NET, fmap(CORE)); S['model'].set_fs(fs); u = 12 * np.sin(2 * np.pi * 60 * t[:1600]); y = S['model'].run(u); self.assertEqual(S['model'].stats['fail'], 0)
        d = db(self.play(x, u, fs) - y, y); print(f'  C++ vs dk_engine.py {d:.1f} dB'); self.assertLess(d, -110)

    def setup(self, net, mp):
        from gmk.dk.setup import dk_setup
        wd = self.files(net, mp); opt = dict(OPT); opt.update({'--models': os.path.join(wd, 'c.lib'), '--map': os.path.join(wd, 'c.tsv'), '--in': 'IN', '--out': 'OUT', '--gnd': '0V', '--f': '60', '--ppc': '1600'}); return dk_setup(os.path.join(wd, 'c.net'), opt)

    def spice(self, vb, f, amp, cycles, fs):
        c = SOFT; na = c['TURNS'] * c['AREA']; a = c['HC'] * (c['BS'] / c['BR'] - 1); wd = tempfile.mkdtemp(dir=self.td)
        # node h = field H in A/m: a large gain drives BS h/(|h|+a) + mu0 h to B = lam/(N A); lam = integral of the winding voltage
        bias = f'VB vb 0 {vb}\nRB vb p 2.2k\n' if vb else ''
        cir = (f't\nVI in 0 SIN(0 {amp} {f})\nRS in p {RS}\n{bias}RL p 0 {RL}\nBL 0 l I=V(p)\nCL l 0 1 IC={{LAM0}}\nRX l 0 1e12\nBH 0 h I=V(l)/{na!r}-({c["BS"]}*V(h)/(abs(V(h))+{a!r})+{MU0!r}*V(h))\nRH h 0 1e15\n'
               f'BC p 0 I=(V(h)*{c["LPATH"]}+{c["LGAP"] / MU0!r}*V(l)/{na!r})/{c["TURNS"]}\n.options reltol=1e-7 abstol=1e-15 vntol=1e-10 method=trap\n.tran {1 / fs!r} {cycles / f!r} 0 {1 / fs / 4!r} uic\n'
               f'.control\nrun\nlinearize v(p)\nset wr_singlescale\nset numdgt=15\nwrdata o.txt v(p)\nquit\n.endc\n.end\n')
        i0 = vb / 2200; x = i0 * c['TURNS'] / c['LPATH']; lo, hi = 0.0, x + 1
        for _ in range(200):
            h = 0.5 * (lo + hi); B = c['BS'] * h / (h + a) + MU0 * h
            if (h * c['LPATH'] + c['LGAP'] / MU0 * B) / c['TURNS'] < i0: lo = h
            else: hi = h
        with open(os.path.join(wd, 'c.cir'), 'w', encoding='utf-8') as fh: fh.write(cir.replace('{LAM0}', repr(B * na if vb else 0.0)))
        r = subprocess.run(['ngspice', '-b', 'c.cir'], cwd=wd, capture_output=True, text=True, timeout=300); o = os.path.join(wd, 'o.txt'); self.assertTrue(os.path.isfile(o), r.stdout[-900:] + r.stderr[-900:])
        with open(o, encoding='utf-8') as fh: return np.array([float(l.split()[1]) for l in fh if l.strip()])

    @unittest.skipUnless(shutil.which('ngspice'), 'NOT RUN: ngspice not installed')
    def test_soft_core_and_dc_bias_against_ngspice(self):
        fs = 384000; amp = 12.0; n = int(6 * fs / 60); u = amp * np.sin(2 * np.pi * 60 * np.arange(1, n + 1) / fs)
        def one(vb, net):
            y = self.play(self.exe(net, fmap(SOFT, **({'VCC': vb} if vb else {}))), u, fs)
            s = self.spice(vb, 60, amp, 6, fs)[1:n + 1]
            return vb, y, s
        with ThreadPoolExecutor(2) as ex: results = list(ex.map(lambda p: one(*p), ((0.0, NET), (15.0, DCNET))))
        for vb, y, s in results:
            k = min(len(s), n); d = db(y[:k] - s[:k], s[:k]); c = y[-int(fs / 60):]; F = np.abs(np.fft.rfft(c))
            print(f'  ngspice, bias {vb:g} V: null {d:.1f} dB, h2/h1 {F[2] / F[1]:.3g}, h3/h1 {F[3] / F[1]:.3g}'); self.assertLess(d, -70); (self.assertGreater if vb else self.assertLess)(F[2] / F[1], 1e-3)

    def test_runtime_contract(self):
        jobs = [(NET, fmap(CORE), (), 0), (DCNET, fmap(CORE, VCC=15.0), (), 0), (BLK, RAILS, (), 5), (NET, fmap(CORE), ('-DGMK_KMT_OFF',), 0), (BLK, RAILS, ASAN, 5)]
        def one(j): return subprocess.run([self.exe(j[0], j[1], *j[2]), 'guard', '96000', '8', str(j[3])], capture_output=True, text=True, timeout=300)
        with ThreadPoolExecutor(4) as ex: res = list(ex.map(one, jobs))
        for (net, mp, fl, nb), r in zip(jobs, res): self.assertEqual(r.returncode, 0, (fl, r.stdout + r.stderr[-1500:]))

    def test_port_blocks_and_inner_steps(self):
        mp = RAILS; fs = 96000; t = np.arange(9600) / fs
        us = (0.3 * np.sin(2 * np.pi * 60 * t), 3 * np.sin(2 * np.pi * 1000 * t))
        x_blk, x_dns, x = self.exe(BLK, mp), self.exe(BLK, mp, *DENSE), self.exe(NET, fmap(CORE))
        def run_play(exe, sig, rate, mode='run'):
            r = subprocess.run([exe, mode, str(rate)], input=np.asarray(sig, float).tobytes(), capture_output=True, timeout=300); self.assertEqual(r.returncode, 0, r.stderr)
            fails, dcok, al, maxit, iters, nb = map(int, r.stderr.split()); self.assertEqual((fails, dcok, al), (0, 1, 0))
            return np.frombuffer(r.stdout), nb
        fs2 = 48000; f = 200; n = 4800; k = 32; sig = lambda m, r: 14 * np.sin(2 * np.pi * f * np.arange(m) / r)
        s_hi, s_lo = sig(n * k, fs2 * k), sig(n, fs2)
        with ThreadPoolExecutor(4) as ex:
            pa = [ex.submit(run_play, x_blk, u, fs) for u in us]; pb = [ex.submit(run_play, x_dns, u, fs) for u in us]
            f_hi = ex.submit(run_play, x, s_hi, fs2 * k); f_in = ex.submit(run_play, x, s_lo, fs2, 'inner'); f_pl = ex.submit(run_play, x, s_lo, fs2)
        for fa, fb in zip(pa, pb):
            a, nb = fa.result(); b, _ = fb.result(); self.assertEqual(nb, 5); d = db(a - b, b); print(f'  port blocks vs dense {d:.1f} dB'); self.assertLess(d, -110)
        hi = f_hi.result()[0][::k]; y = f_in.result()[0]; pl = f_pl.result()[0]
        best = min(db(y[600 + q:4200 + q] - hi[600:4200], hi[600:4200]) for q in range(0, 16)); plain = db(pl[600:4200] - hi[600:4200], hi[600:4200])
        print(f'  against 32 x the rate: inner steps {best:.1f} dB, plain {plain:.1f} dB'); self.assertLess(best, -60)

    def test_emit(self):
        wd = self.files(NET, fmap(CORE)); r = self.gmk(wd, 'emit', '--config', 'MAIN=', '--name', 'c', '--outdir', 'o'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(wd, 'o', 'c_dk.h'), encoding='utf-8') as f: t = f.read()
        self.assertIn('kDevMask = 0x1000u', t); self.assertRegex(t, r'\{12,0,\{0\.75,0\.45,4\.0,')
        with open(os.path.join(wd, 'o', 'gmk_dk_runtime.h'), encoding='utf-8') as f: self.assertIn('#define GMK_DEV_MASK 0x1FFFu', f.read())
        lit, mask = _config_cpp_literal('MAIN', self.setup(NET, fmap(CORE)), {}, [], [], [])[:2]; self.assertEqual(mask, 1 << 12); self.assertIn('{12,0,{0.75,', lit)
        for core, want in ((CORE, True), ({'SAT': 0.05}, True), ({}, False)): self.assertEqual(has_core_curve('T1', fmap(core)), want)         # the release gate asks for core evidence
        self.assertEqual(core_params(dict(LS=0.05, LM=2.0, L0=0.0, HYST=0.01, L_HIST=0.0)), (2, [0.05, 2.0, 0.0, 0.01, 0.0]))

    def test_bad_constants_stop(self):
        def less(*k): return {a: b for a, b in CORE.items() if a not in k}
        bad = [(less('BR'), 'T1_BR'), (less('AREA', 'TURNS'), 'T1_AREA'), (dict(CORE, BR=0.8), 'T1_BR'), (dict(CORE, HC=0.0), 'T1_HC'), (dict(CORE, LGAP=-1e-6), 'T1_LGAP'), (dict(CORE, KMIN=0.0), 'T1_KMIN'), (dict(CORE, SAT=0.05), 'T1_SAT'), (dict(CORE, HYST=0.05), 'T1_HYST'), (less('BS'), 'T1_BS')]
        with ThreadPoolExecutor(4) as ex:
            bad_res = list(ex.map(lambda p: (p[1], self.gmk(self.files(NET, fmap(p[0])), 'emit', '--config', 'MAIN=', '--name', 'c', '--outdir', 'o')), bad))
            ok_fut = ex.submit(lambda: self.gmk(self.files(NET, fmap(less('LGAP', 'KMIN'))), 'emit', '--config', 'MAIN=', '--name', 'c', '--outdir', 'o'))
        for want, r in bad_res:
            self.assertNotEqual(r.returncode, 0, want); self.assertIn('FAIL', r.stdout + r.stderr); self.assertIn(want, r.stdout + r.stderr); self.assertNotIn('Traceback', r.stderr)
        self.assertEqual(ok_fut.result().returncode, 0)       # an ungapped core, default minor loops

    def test_rpar_loads_the_winding(self):
        fs = 96000; u = 1e-3 * np.sin(2 * np.pi * 5000 * np.arange(9600) / fs); out = []
        for mp in (fmap({}, T1_SAT=0.05), fmap({}, T1_SAT=0.05, T1_RPAR=1200.0)): out.append(np.std(self.play(self.exe(NET, mp), u, fs)[4800:]))
        want = (1 / (1 + RS / RL + RS / 1200.0)) / (1 / (1 + RS / RL)); self.assertAlmostEqual(out[1] / out[0], want, delta=1e-4)


sys.path.insert(0, os.path.join(KIT, 'tests'))
from test_m3a_dk_bridge import _base_opt  # noqa: E402
OPT = _base_opt(None)
RAILS = fmap(CORE, VP=15.0, VN=-15.0); DENSE = ('-DGMK_DK_PORT_BLOCKS=0', '-DGMK_DK_STEP_TOL=0'); ASAN = ('-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all')
BUILDS = [(BLK, RAILS, ASAN), (BLK, RAILS, ()), (BLK, RAILS, DENSE), (NET, fmap(CORE), ()), (NET, fmap(CORE), ('-DGMK_KMT_OFF',)), (DCNET, fmap(CORE, VCC=15.0), ()), (NET, fmap(SOFT), ()), (DCNET, fmap(SOFT, VCC=15.0), ()),
          (NET, fmap({}, T1_SAT=0.05), ()), (NET, fmap({}, T1_SAT=0.05, T1_RPAR=1200.0), ())]

if __name__ == '__main__': unittest.main(argv=[sys.argv[0]])
