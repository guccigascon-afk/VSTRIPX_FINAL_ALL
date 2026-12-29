#!/usr/bin/env python3
"""P0 runtime state guards (dk_rt/02_model_core.h, 03_model_table.h).

1. A port table is memoryless: a stage whose device current depends on its past (OPTO envelope p[10], CORE with HYST p[4])
   must refuse the table and stay on Newton, equal to the same circuit without a table. A memoryless CORE keeps its table (control).
2. nv == 0 scalar process(): one NaN/Inf sample gives y = 0, fails + 1, and the state survives (it used to be swapped in for good).
   Same through processStereo() with -DGMK_KMT_OFF, where the other channel must not notice.
3. tblProcess()/tblProcessStereo(): a bad sample or a non-finite result is never committed, is counted once in fails and samples,
   and stays in its own channel.
4. -DGMK_DK_FASTPATH=1: the linear fast path must not commit NaN/Inf, and it counts its samples like every other path.
5. nv > 0: mono and processStereo() refuse the same outputs (|y| >= 1e6), not only the non-finite ones.
6. Device memory (OPTO p[10] and p[14], CORE HYST p[4]) belongs to the state: a refused sample moves none of it, on the mono, stereo and
   port-block paths, and after resetToDC() the model repeats a newly prepared one bit for bit.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(KIT, 'tools', 'gmk.py')

MODELS = ("* gmk: UNVERIFIED src=guard_fixture\n"
          ".MODEL VTL5C3 OPTO (IS_LED=1e-12 N_LED=2.0 R_LED=100 I_REF=0.01 R_DARK=1e6 R_ON=200 GAMMA=1.0 TAU_A=0.005 TAU_R=0.050)\n"
          "* gmk: UNVERIFIED src=guard_fixture\n.MODEL 2N3904 NPN (IS=7.3305e-15 BF=209.6 VAF=100 NF=1.0109)\n"
          "* gmk: UNVERIFIED src=guard_fixture\n.MODEL DX D (IS=2.5n N=1.75)\n"
          "* gmk: UNVERIFIED src=guard_fixture\n.MODEL VTL5C2 OPTO (IS_LED=1e-12 N_LED=2.0 R_LED=100 I_REF=0.01 R_DARK=1e6 R_ON=200 GAMMA=1.0 TAU_A=0.005 TAU_R=0.050 "
          "TAU_A2=0.05 TAU_R2=0.5 W2=0.4)\n")
HEAD = "# name\texpr\tsource\tstatus\tvalue\n"
CORE_MAP = HEAD + "T1_LM\t-\tfixture core\thãng\t0.5\nT1_SAT\t-\tfixture core\thãng\t0.005\n"
OPTO = (".section MAIN 1\nR_S R 1k 1=IN 2=LED\nR_B R 10k 1=IN 2=OUT\nU1 OPTO VTL5C3 CP=LED CN=0V A=OUT B=0V\n"
        "C1 C 10n 1=OUT 2=0V\nR_L R 100k 1=OUT 2=0V\n")
CORE = (".section MAIN 1\nR_IN R 100 1=IN 2=PRI\nT1 XFMR 1:1 P_TOP=PRI P_BOTTOM=0V S_TOP=OUT S_BOTTOM=0V\nR_L R 1k 1=OUT 2=0V\n")
# five one-way groups: diode clipper, op-amp, core with HYST, op-amp, diode clipper (the CORE net of test_port_blocks.py, pot fixed)
BLOCKS = (".section MAIN 1\nR1 R 2.2k 1=IN 2=A\nC1 C 10n 1=A 2=0V\nD1 D DX A=A K=0V\nD2 D DX A=0V K=A\nU1 NE5534 NE5534 2=FB 3=A 4=VN 6=UO 7=VP\n"
          "R2 R 10k 1=UO 2=FB\nR3 R 2.2k 1=FB 2=0V\nR4 R 100 1=UO 2=PRI\nT1 XFMR 1:1 P_TOP=PRI P_BOTTOM=0V S_TOP=SEC S_BOTTOM=0V\nR5 R 1k 1=SEC 2=0V\n"
          "U2 NE5534 NE5534 2=FB2 3=SEC 4=VN 6=U2O 7=VP\nR6 R 10k 1=U2O 2=FB2\nR7 R 1k 1=FB2 2=0V\nR8 R 1k 1=U2O 2=OUT\nD3 D DX A=OUT K=0V\nD4 D DX A=0V K=OUT\n"
          "R9 R 100k 1=OUT 2=0V\nR10 R 2.2k 1=OUT 2=N5\nD5 D DX A=N5 K=0V\n")
BJT = (".section MAIN 1\nC1 C 10u 1=IN 2=B\nR1 R 47k 1=VCC 2=B\nR2 R 10k 1=B 2=0V\nQ1 NPN 2N3904 C=COL B=B E=E\n"
       "RC R 4k7 1=VCC 2=COL\nRE R 1k 1=E 2=0V\nC2 C 10u 1=COL 2=OUT\nRL R 100k 1=OUT 2=0V\n")
BJT_MAP = HEAD + "VCC\t-\tfixture supply\thãng\t12\n"
RC = (".section MAIN 1\nR1 R 10k 1=IN 2=A\nC1 C 100n 1=A 2=0V\nR2 R 10k 1=A 2=OUT\nC2 C 10n 1=OUT 2=0V\nR3 R 100k 1=OUT 2=0V\n")

# mode -> (netlist, map, extra compiler flags)
CASES = {
    'opto': (OPTO, HEAD, ()),
    'hyst': (CORE, CORE_MAP + "T1_HYST\t-\tfixture core\thãng\t0.05\n", ()),
    'opto2': (OPTO.replace('VTL5C3', 'VTL5C2'), HEAD, ()),
    'blocks': (BLOCKS, CORE_MAP + "T1_HYST\t-\tfixture core\thãng\t0.05\nVP\t-\tfixture supply\thãng\t15\nVN\t-\tfixture supply\thãng\t-15\n", ()),
    'core': (CORE, CORE_MAP, ()),
    'linear': (RC, HEAD, ()),
    'fastpath': (BJT, BJT_MAP, ('-DGMK_DK_FASTPATH=1',)),
    'ceiling': (BJT, BJT_MAP, ()),
    'linear_kmt_off': (RC, HEAD, ('-DGMK_KMT_OFF',)),
}

HARNESS = r'''
#include <algorithm>
#include <atomic>
#include <cmath>
#include <complex>
#include <cstdio>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <vector>
#define private public
#include "g_dk.h"
#undef private
using gmkdk::Model;
static int bad = 0;
static void chk(bool ok, const char* what) { std::printf("%s %s\n", ok ? "PASS" : "FAIL", what); bad += !ok; }
static const double fs = 96000.0;
static double sine(int i, double a, double f) { return a * std::sin(6.283185307179586 * f * i / fs); }

// Exact-coordinates port table: axes = the nv port sources themselves (B = W = R = RT = I, G = 0), so only the interpolation separates it from Newton.
static gmkdk::Config withTable(const gmkdk::Config& c0, double span) {
    gmkdk::Config c = c0; const size_t n = size_t(c.nv);
    gmkdk::TableBasis b; b.fs = fs; b.N = n == 1 ? 2048 : 256; b.k = b.r = int(n);
    b.p0.assign(n, 0.0); b.i0.assign(n, 0.0); b.G.assign(n * n, 0.0);
    std::vector<double> I(n * n, 0.0); for (size_t i = 0; i < n; ++i) I[i * n + i] = 1.0;
    b.B = b.W = b.R = b.RT = I; b.lo.assign(n, -span); b.hi.assign(n, span);
    c.tables.push_back(b); return c;
}
static double nullDb(Model& a, Model& b, double amp) {
    double e = 0, s = 0;
    for (int i = 0; i < 9600; ++i) { const double u = sine(i, amp, 200.0), x = a.process(u), y = b.process(u); e += (x - y) * (x - y); s += y * y; }
    return 10 * std::log10((e + 1e-30) / (s + 1e-30));
}
// one bad sample on L after a warm-up; R is a clean twin of ref
static void badSample(Model& L, Model& R, Model& ref, double amp, double u, const char* tag) {
    double yl = 0, yr = 0, dR = 0, eL = 0; bool fin = true; char m[160];
    const long f0 = L.fails, s0 = L.samples, fr0 = R.fails;
    int n = 0;
    for (; n < 500; ++n) { const double x = sine(n, amp, 1000.0); L.processStereo(R, x, x, yl, yr); dR = std::max(dR, std::fabs(yr - ref.process(x))); }
    const double xb = sine(n++, amp, 1000.0);
    L.processStereo(R, u, xb, yl, yr); dR = std::max(dR, std::fabs(yr - ref.process(xb))); fin &= std::isfinite(yl) && std::isfinite(yr);
    std::snprintf(m, sizeof m, "%s stereo: bad sample -> yL 0, fails +1 (yL %g, fails +%ld)", tag, yl, L.fails - f0); chk(yl == 0.0 && L.fails - f0 == 1, m);
    for (; n < 9600; ++n) { const double x = sine(n, amp, 1000.0); L.processStereo(R, x, x, yl, yr); fin &= std::isfinite(yl); eL += yl * yl; dR = std::max(dR, std::fabs(yr - ref.process(x))); }
    std::snprintf(m, sizeof m, "%s stereo: L alive after it (finite %d, energy %.3g)", tag, int(fin), eL); chk(fin && eL > 1e-6, m);
    std::snprintf(m, sizeof m, "%s stereo: R untouched (max diff %.3g, fails +%ld)", tag, dR, R.fails - fr0); chk(dR < 1e-9 && R.fails == fr0, m);
    std::snprintf(m, sizeof m, "%s stereo: samples counts every sample (%ld of %d)", tag, L.samples - s0, n); chk(L.samples - s0 == n, m);
}
static void badSampleMono(Model& a, double amp, double u, const char* tag) {
    char m[160]; double e = 0; bool fin = true; int n = 0; const long f0 = a.fails, s0 = a.samples;
    for (; n < 500; ++n) a.process(sine(n, amp, 1000.0));
    const double y = a.process(u); ++n;
    std::snprintf(m, sizeof m, "%s mono: bad sample -> y 0, fails +1 (y %g, fails +%ld)", tag, y, a.fails - f0); chk(y == 0.0 && a.fails - f0 == 1, m);
    for (; n < 9600; ++n) { const double o = a.process(sine(n, amp, 1000.0)); fin &= std::isfinite(o); e += o * o; }
    std::snprintf(m, sizeof m, "%s mono: alive after it (finite %d, energy %.3g)", tag, int(fin), e); chk(fin && e > 1e-6, m);
    std::snprintf(m, sizeof m, "%s mono: samples counts every sample (%ld of %d)", tag, a.samples - s0, n); chk(a.samples - s0 == n, m);
}

static std::vector<double> memoryOf(const Model& a) {
    std::vector<double> o;
    for (const auto& d : a.dev) { if (d.kind == 2 && d.p[3] > 0.0) o.push_back(d.p[4]); if (d.kind == 6) { o.push_back(d.p[10]); if (d.p[13] > 0.0) o.push_back(d.p[14]); } }
    return o;
}
static double moved(const std::vector<double>& a, const std::vector<double>& b) { double e = a.size() == b.size() ? 0.0 : 1e9; for (size_t i = 0; i < a.size() && i < b.size(); ++i) e = std::max(e, std::fabs(a[i] - b[i])); return e; }
// Refused samples (NaN, or an output over the ceiling while the solve itself is good) against a twin that never got them.
static void memoryGuard(const gmkdk::Config& c, double amp, size_t cells, int blocks, const char* tag) {
    char m[200];
    for (int stereo = 0; stereo < 2; ++stereo) for (int ceiling = 0; ceiling < 2; ++ceiling) {
        Model a, b, ta, tb; for (Model* q : {&a, &b, &ta, &tb}) q->prepare(c, fs, nullptr);
        const std::vector<double> m0 = memoryOf(a);
        const char* how = ceiling ? "ceiling" : "NaN"; const char* path = stereo ? "stereo" : "mono"; double y = 0, z = 0, ty = 0, tz = 0;
        auto run = [&](Model& l, Model& r, double u, double& yl, double& yr) { if (stereo) l.processStereo(r, u, 0.5 * u, yl, yr); else yl = l.process(u); };
        int n = 0; for (; n < 500; ++n) { const double u = sine(n, amp, 1000.0); run(a, b, u, y, z); run(ta, tb, u, ty, tz); }
        const std::vector<double> before = memoryOf(a), beforeR = memoryOf(b); const long f0 = a.fails; const double yd = a.Ddc;
        std::snprintf(m, sizeof m, "%s %s: %zu memory cells, moving with the signal (%.3g), port blocks %d", tag, path, before.size(), moved(before, m0), a.portBlocks());
        chk(before.size() == cells && moved(before, m0) > 1e-6 && a.portBlocks() == blocks && (!blocks || a.blkFallbacks == 0), m);
        if (ceiling) a.Ddc += 2e6;
        for (int i = 0; i < 50; ++i) { double w = 0; const double u = ceiling ? sine(n, amp, 1000.0) : std::nan(""); if (stereo) a.processStereo(b, u, 0.0, y, w); else y = a.process(u); }
        a.Ddc = yd;
        std::snprintf(m, sizeof m, "%s %s %s: 50 refused samples leave device memory alone (moved %.3g, fails +%ld)", tag, path, how, moved(before, memoryOf(a)), a.fails - f0);
        chk(moved(before, memoryOf(a)) == 0.0 && a.fails - f0 >= 50 && y == 0.0, m);
        if (stereo && !ceiling) { std::snprintf(m, sizeof m, "%s stereo NaN: the good channel's memory still runs (moved %.3g)", tag, moved(beforeR, memoryOf(b))); chk(moved(beforeR, memoryOf(b)) > 0.0 && b.fails == 0, m); }
        if (stereo && ceiling) chk(moved(beforeR, memoryOf(b)) == 0.0 && b.fails >= 50, "the kernels read the left matrices for both channels: R refused too, its memory alone");
        double e = 0, s = 0; for (; n < 5000; ++n) { const double u = sine(n, amp, 1000.0); run(a, b, u, y, z); run(ta, tb, u, ty, tz); e += (y - ty) * (y - ty); s += ty * ty; }
        const double db = 10 * std::log10((e + 1e-30) / (s + 1e-30));
        std::snprintf(m, sizeof m, "%s %s %s: goes on like the twin that never got them (null %.1f dB)", tag, path, how, db); chk(db < -120.0, m);
        Model f, g_; f.prepare(c, fs, nullptr); g_.prepare(c, fs, nullptr); a.resetToDC(); b.resetToDC(); double d = moved(memoryOf(a), m0);
        for (n = 0; n < 2000; ++n) { const double u = sine(n, amp, 1000.0); run(a, b, u, y, z); run(f, g_, u, ty, tz); d = std::max(d, std::fabs(y - ty)); if (stereo) d = std::max(d, std::fabs(z - tz)); }
        std::snprintf(m, sizeof m, "%s %s %s: after resetToDC() = newly prepared (max diff %.3g)", tag, path, how, d); chk(d == 0.0, m);
    }
}

int main(int, char** argv) {
    const std::string mode = argv[1]; const auto& c0 = *g::configs[0]; char m[200];
    const double nan = std::nan(""), inf = std::numeric_limits<double>::infinity();
    if (mode == "opto2") { memoryGuard(c0, 3.0, 2, 0, "opto2"); return bad ? 1 : 0; }
    if (mode == "blocks") { memoryGuard(c0, 3.0, 1, 5, "blocks"); return bad ? 1 : 0; }
    if (mode == "opto" || mode == "hyst") {
        memoryGuard(c0, 3.0, 1, 0, mode.c_str());
        const gmkdk::Config ct = withTable(c0, 8.0); const int kind = mode == "opto" ? 6 : 2, f = mode == "opto" ? 10 : 4;
        Model t, n, tL, tR; t.prepare(ct, fs, nullptr); n.prepare(c0, fs, nullptr);
        std::snprintf(m, sizeof m, "%s: table refused, stage on Newton (tableOn %d)", mode.c_str(), int(t.tableOn())); chk(!t.tableOn(), m);
        t.setTable(true); chk(!t.tableOn(), "setTable(true) cannot switch it back on");
        const double d = nullDb(t, n, 3.0);
        std::snprintf(m, sizeof m, "%s: output = same circuit without a table (null %.1f dB)", mode.c_str(), d); chk(d < -120.0, m);
        double st = 0; for (auto& q : t.dev) if (q.kind == kind) st = q.p[f];
        std::snprintf(m, sizeof m, "%s: device memory p[%d] moves (%.3g)", mode.c_str(), f, st); chk(std::fabs(st) > 1e-6, m);
        tR.tblShare = &tL; tL.prepare(ct, fs, nullptr); tR.prepare(ct, fs, nullptr);
        chk(!tL.tableOn() && !tR.tableOn(), "stereo pair (tblShare): both channels refuse the table");
    } else if (mode == "core") {
        const gmkdk::Config ct = withTable(c0, 0.1);          // flux axis: a cell must be much smaller than T1_SAT = 0.005 V.s
        Model t, n; t.prepare(ct, fs, nullptr); n.prepare(c0, fs, nullptr);
        chk(t.tableOn(), "control: memoryless CORE keeps its table");
        const double d = nullDb(t, n, 1.0); std::snprintf(m, sizeof m, "control: table vs Newton null %.1f dB", d); chk(d < -60.0, m);
        for (double u : {nan, inf}) {
            const char* tag = std::isnan(u) ? "table NaN" : "table Inf";
            Model a, L, R, ref; a.prepare(ct, fs, nullptr); L.prepare(ct, fs, nullptr); R.prepare(ct, fs, nullptr); ref.prepare(ct, fs, nullptr);
            badSampleMono(a, 1.0, u, tag); badSample(L, R, ref, 1.0, u, tag);
        }
        // Fault injection: the axis coordinate is in range but the output row / state row overflows, so only the commit guard can catch it.
        for (int row = 0; row < 2; ++row) for (int st = 0; st < 2; ++st) {
            Model L, R; L.prepare(ct, fs, nullptr); R.prepare(ct, fs, nullptr);
            double yl = 0, yr = 0; for (int i = 0; i < 100; ++i) L.processStereo(R, sine(i, 1.0, 1000.0), sine(i, 1.0, 1000.0), yl, yr);
            Model& X = st ? L : R; auto& vec = row ? X.tblA : X.tblY; const double keep = vec[size_t(X.ns)];
            // the stereo kernel reads the left matrices for both channels: drive only R with 0 so the fault stays in L
            vec[size_t(X.ns)] = 1.7e308; const long f0 = X.fails, s0 = X.samples;
            double y = 1.0, other = 1.0; if (st) L.processStereo(R, 2.0 * 1.0, 0.0, y, other); else y = X.process(2.0);
            const double* x = X.tblSbuf[X.tblCur]; bool fin = std::isfinite(y) && std::isfinite(other); for (int i = 0; i < X.ns; ++i) fin &= std::isfinite(x[i]);
            std::snprintf(m, sizeof m, "table overflow in %s row, %s: not committed, y 0, fails +%ld, samples +%ld", row ? "state" : "output", st ? "stereo" : "mono", X.fails - f0, X.samples - s0);
            chk(fin && y == 0.0 && X.fails - f0 == 1 && X.samples - s0 == 1 && (!st || R.fails == 0), m); vec[size_t(X.ns)] = keep;
        }
    } else if (mode == "fastpath") {
        for (double u : {nan, inf, -inf}) {
            const char* tag = std::isnan(u) ? "fastpath NaN" : u > 0 ? "fastpath +Inf" : "fastpath -Inf";
            Model a, b; a.prepare(c0, fs, nullptr); b.prepare(c0, fs, nullptr); chk(a.linReady, "fast path is on");
            const long f0 = a.fails, s0 = a.samples; bool fin = true; double e = 0; int n = 0;
            for (; n < 500; ++n) a.process(sine(n, 1e-3, 1000.0));
            std::snprintf(m, sizeof m, "%s: samples counts the fast path (%ld of %d)", tag, a.samples - s0, n); chk(a.samples - s0 == n, m);
            const double y = a.process(u); ++n;
            for (; n < 48000; ++n) { const double o = a.process(sine(n, 1e-3, 1000.0)); fin &= std::isfinite(o); e += o * o; }
            std::snprintf(m, sizeof m, "%s: y 0, fails + (y %g, fails +%ld)", tag, y, a.fails - f0); chk(y == 0.0 && a.fails > f0, m);
            std::snprintf(m, sizeof m, "%s: alive after it (finite %d, energy %.3g)", tag, int(fin), e); chk(fin && e > 1e-6, m);
        }
    } else if (mode == "ceiling") {
        // the operating-point output pushed over the 1e6 ceiling: both paths must refuse it
        Model a, L, R; a.prepare(c0, fs, nullptr); L.prepare(c0, fs, nullptr); R.prepare(c0, fs, nullptr);
        for (Model* q : {&a, &L, &R}) q->Ddc += 2e6;
        double yl = 1, yr = 1; const double ym = a.process(0.0); L.processStereo(R, 0.0, 0.0, yl, yr);
        std::snprintf(m, sizeof m, "ceiling: mono %g, stereo %g / %g, fails %ld / %ld / %ld", ym, yl, yr, a.fails, L.fails, R.fails);
        chk(ym == 0.0 && yl == 0.0 && yr == 0.0 && a.fails == 1 && L.fails == 1 && R.fails == 1, m);
    } else {
        chk(c0.nv == 0 && c0.ns == 2, "fixture is linear (nv 0, ns 2)");
        for (double u : {nan, inf}) {
            const char* tag = std::isnan(u) ? "nv==0 NaN" : "nv==0 Inf";
            Model a, L, R, ref; a.prepare(c0, fs, nullptr); L.prepare(c0, fs, nullptr); R.prepare(c0, fs, nullptr); ref.prepare(c0, fs, nullptr);
            badSampleMono(a, 1.0, u, tag); badSample(L, R, ref, 1.0, u, tag);
        }
    }
    return bad ? 1 : 0;
}
'''


def run_case(cxx, td, mode):
    net, mp, flags = CASES[mode]
    wd = os.path.join(td, mode)
    os.makedirs(wd)
    for name, text in (('c.net', net), ('models.lib', MODELS), ('map.tsv', mp), ('h.cpp', HARNESS)):
        with open(os.path.join(wd, name), 'w', encoding='utf-8') as f:
            f.write(text)
    kw = dict(cwd=wd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300,
              env={**os.environ, 'GMK_TBL_CACHE_DIR': wd, 'XDG_CACHE_HOME': wd})
    r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'emit', 'c.net', '--models', 'models.lib', '--map', 'map.tsv',
                        '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--config', 'MAIN=', '--name', 'g', '--outdir', 'o'], **kw)
    if r.returncode:
        return False, 'FAIL emit\n' + r.stdout + r.stderr
    exe = os.path.join(wd, 'h.exe' if os.name == 'nt' else 'h')
    r = subprocess.run([cxx, '-O2', '-std=c++17', '-Wall', '-Wextra', '-Werror', *flags, '-Io', 'h.cpp', '-o', exe], **kw)
    if r.returncode:
        return False, 'FAIL compile\n' + r.stderr[-2000:]
    r = subprocess.run([exe, mode], **kw)
    return r.returncode == 0 and 'PASS' in r.stdout, r.stdout + r.stderr


def main():
    cxx = shutil.which('g++') or shutil.which('clang++')
    if not cxx:
        print('SKIP: no C++ compiler found')
        return 0
    bad = 0
    with tempfile.TemporaryDirectory(prefix='gmk_guard_') as td, ThreadPoolExecutor(2) as ex:
        for mode, (ok, out) in zip(CASES, ex.map(lambda k: run_case(cxx, td, k), CASES)):
            print(f'--- [{mode}] {"PASS" if ok else "FAIL"}\n{out.rstrip()}')
            bad += not ok
    print('=> PASS' if not bad else f'=> FAIL ({bad})')
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
