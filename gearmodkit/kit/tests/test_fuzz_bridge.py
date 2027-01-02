#!/usr/bin/env python3
"""Hostile host against whole products (netlist -> DK -> C++ -> VDL_COMP_DSP_Base). Usage: test_fuzz_bridge.py [gmk.py]; GMK_FUZZ_SEEDS=n (default 6) random sessions per circuit.
Checked, not listened to: any cut of the stream into blocks of 1/3/7/13/513 gives the same bits; prepare() again (44.1k <-> 192k and back, or the same rate: a DAW pressing stop/play) and reset() leave
nothing of the past behind (Rude Tube); pots thrown between 0.0 and 1.0 on every sample, +30 dBu pulses, DC, subnormals, NaN and Inf keep the output finite, the solver never gives a sample up, and the
circuit comes back to its own rest once the input is quiet. A failing session prints its seed: `<exe> <seed>` replays it."""
import os, shutil, subprocess, sys, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(KIT); sys.path.insert(0, os.path.join(KIT, 'tools')); GMK = os.path.join(KIT, 'tools', 'gmk.py')
SEEDS = max(1, int(os.environ.get('GMK_FUZZ_SEEDS', '6')))
LIB = ('* gmk: UNVERIFIED src=t range="t"\n.MODEL QX NPN (IS=1e-14 BF=200 VAF=100)\n* gmk: UNVERIFIED src=t range="t"\n.MODEL DX D (IS=2.5n N=1.75)\n'
       '* gmk: UNVERIFIED src=t range="t"\n.MODEL 12AX7 TRIODE (MU=100 EX=1.5 KG1=1315.924 KP=679.774 KVB=25690.8 ISG=2e-9 NG=1.8)\n'
       '* gmk: UNVERIFIED src=t range="t"\n.MODEL VTL5C3 OPTO (IS_LED=1e-12 N_LED=2.0 R_LED=100 I_REF=0.01 R_DARK=1e6 R_ON=200 GAMMA=1.0 TAU_A=0.005 TAU_R=0.050)\n')
MAP = 'VP\t-\trail\tt\t15\nVN\t-\trail\tt\t-15\nBPLUS\t-\trail\tt\t250\nT1_LM\t-\tcore\tt\t0.5\nT1_SAT\t-\tcore\tt\t0.005\nT1_HYST\t-\tcore\tt\t0.05\n'
NETS = {
    'tube': 'C1 C 22n 1=IN 2=GT\nRV1 POT 1M HI=GT W=G0 LO=0V\nRGS R 68k 1=G0 2=G\nV1 TRIODE 12AX7 P=P G=G K=K\nRP R 100k 1=BPLUS 2=P\nRK R 1k5 1=K 2=0V\nCK C 22u 1=K 2=0V\nC2 C 22n 1=P 2=OUT\nRL R 1M 1=OUT 2=0V\n',
    'clip': 'R1 R 2.2k 1=IN 2=A\nC1 C 10n 1=A 2=0V\nD1 D DX A=A K=0V\nD2 D DX A=0V K=A\nU1 NE5534 NE5534 2=FB 3=A 4=VN 6=UO 7=VP\nR2 R 10k 1=UO 2=FB\nR3 R 2.2k 1=FB 2=0V\nRV1 POT 10k HI=UO W=W LO=0V\nC2 C 1u 1=W 2=B\nR4 R 220k 1=VP 2=B\n'
            'R5 R 47k 1=B 2=0V\nQ1 NPN QX C=C B=B E=E\nR6 R 4.7k 1=VP 2=C\nR7 R 1k 1=E 2=0V\nC3 C 1u 1=C 2=O\nR8 R 1k 1=O 2=OUT\nD3 D DX A=OUT K=0V\nD4 D DX A=0V K=OUT\nR9 R 100k 1=OUT 2=0V\n',
    'core': 'RV1 POT 10k HI=IN W=W LO=0V\nR1 R 100 1=W 2=PRI\nT1 XFMR 1:1 P_TOP=PRI P_BOTTOM=0V S_TOP=OUT S_BOTTOM=0V\nR2 R 1k 1=OUT 2=0V\n',
    'opto': 'R1 R 1k 1=IN 2=LED\nRV1 POT 10k HI=IN W=W LO=0V\nR2 R 10k 1=W 2=OUT\nU1 OPTO VTL5C3 CP=LED CN=0V A=OUT B=0V\nC1 C 10n 1=OUT 2=0V\nR3 R 100k 1=OUT 2=0V\n'}
CPP = r'''#include "DspCore.h"
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <random>
#include <vector>
using namespace vdl_comp; using V = std::vector<float>; using E = std::unique_ptr<Engine>;
static float P0[kParamCount]; static int potI = 3; static const float IN30 = float(24.4949 * std::sqrt(2.0) / CompModel::kVfsIn);          // +30 dBu peak in full scales
static E make(double sr) { E e(new Engine); e->prepare(sr); return e; }
static void run(Engine& e, V& l, V& r, const float* p, const int* cut, int nc) { size_t i = 0; int k = 0; while (i < l.size()) { const int n = int(std::min(l.size() - i, size_t(cut[k++ % nc]))); float* c[2]{&l[i], &r[i]}; e.process(c, 2, n, p, false); i += size_t(n); } }
static double diff(const V& a, const V& b) { double m = 0; for (size_t i = 0; i < a.size(); ++i) { const double d = std::fabs(double(a[i]) - b[i]); if (!(d <= m)) m = d; } return m; }
static void music(V& l, V& r, double sr, float a) { for (size_t i = 0; i < l.size(); ++i) { const double t = double(i) / sr; l[i] = a * float(std::sin(6.2831853 * 997 * t) + 0.5 * std::sin(6.2831853 * 83 * t)); r[i] = a * float(std::sin(6.2831853 * 3001 * t)); } }
static double play(Engine& e, double sr, V& l, V& r) { l.assign(6000, 0); r.assign(6000, 0); music(l, r, sr, 0.3f); const int c[]{512}; run(e, l, r, P0, c, 1); return 0; }
static long fails(Engine& e) { long n = 0; for (auto& ch : e.block.runtime.model.dk_) for (auto& m : ch) n += m.fails; return n; }
int main(int, char** a) { const unsigned seed = unsigned(std::atoi(a[1])); std::mt19937 g(seed); auto U = [&](double lo, double hi) { return std::uniform_real_distribution<double>(lo, hi)(g); };
    for (int i = 0; i < kParamCount; ++i) P0[i] = kDefault[i];
    const double rates[]{44100, 48000, 88200, 96000, 176400, 192000}; const int odd[]{1, 3, 7, 13, 513}, one[]{512}; V l, r, l1, r1, l2, r2;
    { const double sr = rates[seed % 6]; V x(9000), y(9000); music(x, y, sr, 1.0f); V p = x, q = y; E e1 = make(sr), e2 = make(sr); run(*e1, x, y, P0, one, 1); run(*e2, p, q, P0, odd, 5); std::printf("cut %g\n", std::max(diff(x, p), diff(y, q))); }
    const double home = rates[g() % 6]; E e = make(home), fresh = make(home); play(*fresh, home, l1, r1); double top = 0, sr = home; bool finite = true;
    auto look = [&](const V& x) { for (float v : x) { finite &= std::isfinite(v); top = std::max(top, double(std::fabs(v))); } };
    for (int step = 0; step < 24; ++step) { const int kind = int(g() % 8), n = odd[g() % 5]; float p[kParamCount]; for (int i = 0; i < kParamCount; ++i) p[i] = P0[i]; l.assign(1539, 0); r.assign(1539, 0);
        if (step % 6 == 5) { sr = rates[g() % 6]; e->prepare(sr); }
        for (size_t i = 0; i < l.size(); ++i) { const double t = double(i) / sr; float x = 0;
            switch (kind) { case 0: x = float(0.5 * std::sin(6.2831853 * 15000 * t)); break; case 1: x = (i / 37) % 2 ? IN30 : -IN30; break; case 2: x = i % 97 == 0 ? IN30 : 0; break; case 3: x = 0.9f; break; case 4: x = 1e-41f * float(i % 7); break;
                case 5: x = i % 11 ? float(U(-1, 1)) : std::nanf(""); break; case 6: x = i % 211 ? 0.1f : (i % 2 ? INFINITY : 3e38f); break; default: x = float(U(-1, 1)); }
            l[i] = x; r[i] = kind == 6 ? x : -0.7f * x; }
        if (g() % 2) { for (size_t i = 0; i < l.size(); ++i) { p[potI] = g() % 2 ? 1.0f : 0.0f; float* c[2]{&l[i], &r[i]}; e->process(c, 2, 1, p, false); } } else run(*e, l, r, p, &n, 1);
        look(l); look(r); }
    std::printf("finite %d\ntop %g\nfails %ld\n", int(finite), top, fails(*e));
    if (sr != home) { e->prepare(home); E f = make(home); play(*f, home, l1, r1); play(*e, home, l2, r2); std::printf("prepare %g\n", std::max(diff(l1, l2), diff(r1, r2))); }
    else { e->prepare(home); play(*e, home, l2, r2); std::printf("prepare %g\n", std::max(diff(l1, l2), diff(r1, r2))); }
    e->reset(); play(*e, home, l2, r2); std::printf("reset %g\n", std::max(diff(l1, l2), diff(r1, r2)));
    l.assign(2000, IN30); r.assign(2000, -IN30); run(*e, l, r, P0, odd, 5); l.assign(size_t(home * 1.5), 0); r = l; run(*e, l, r, P0, one, 1); E q = make(home); l1.assign(512, 0); r1 = l1; run(*q, l1, r1, P0, one, 1);
    double rest = 0; for (size_t i = l.size() - 64; i < l.size(); ++i) rest = std::max(rest, std::max(std::fabs(double(l[i]) - l1[511]), std::fabs(double(r[i]) - r1[511]))); std::printf("rest %g\nfails2 %ld\n", rest, fails(*e)); return 0; }'''

MODE = r'''#include "DspCore.h"
#include <cstdio>
#include <memory>
#include <vector>
using namespace vdl_comp;
static double quiet(Engine& e, double s, const float* p) { double top = 0; for (int i = 0; i < int(s * 48000); i += 64) { float a[64]{}, b[64]{}; float* c[2]{a, b}; e.process(c, 2, 64, p, false); for (float v : a) top = std::max(top, double(std::fabs(v))); } return top; }
int main() { std::unique_ptr<Engine> e(new Engine); e->prepare(48000); float p[kParamCount]; for (int i = 0; i < kParamCount; ++i) p[i] = kDefault[i];
    quiet(*e, 0.1, p); p[3] = 0.9f; quiet(*e, 25, p); std::printf("settled %g\n", quiet(*e, 0.1, p)); p[4] = 1; std::printf("switched %g\n", quiet(*e, 0.3, p));
    p[3] = 0.4f; quiet(*e, 25, p); p[4] = 2; quiet(*e, 0.003, p); p[4] = 0; std::printf("switched_during_fade %g\n", quiet(*e, 0.3, p));
    p[3] = 0.7f; e->reset(); quiet(*e, 0.1, p); p[4] = 1; std::printf("switched_after_reset %g\n", quiet(*e, 0.3, p));
    // the gain meter reads against the rest gain of the mode and the knob as they stand, before and after stop/play: same as an instance that never knew another knob
    std::unique_ptr<Engine> f(new Engine); f->prepare(48000); quiet(*f, 0.3, p); auto& m = e->block.runtime.model; auto& n = f->block.runtime.model; auto off = [&] { return std::fabs(m.restGainDb - n.restGainDb); };
    std::printf("meter_rest_db %g\n", off()); e->reset(); quiet(*e, 0.1, p); std::printf("meter_rest_after_reset_db %g\n", off()); return 0; }'''


@unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
class HostileHost(unittest.TestCase):
    def product(self, name):
        td = tempfile.mkdtemp(prefix='gmk_fuzz_'); self.addCleanup(shutil.rmtree, td, True); dsp = os.path.join(td, 'dsp'); shutil.copytree(os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4'), dsp)
        for fn, text in (('n.net', '.section MAIN 1\n' + NETS[name]), ('m.lib', LIB), ('m.tsv', MAP), ('t.cpp', CPP)):
            with open(os.path.join(td, fn), 'w', encoding='utf-8') as f: f.write(text)
        return self.build(td, ['--set', 'RV1=0.5', '--names', 'RV1=Level'])

    def build(self, td, extra):
        c = [sys.executable, '-I', GMK, 'dk', 'bridge', 'n.net', '--models', 'm.lib', '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--outdir', 'dsp', '--name', 'fz', '--os', '2'] + extra
        r = subprocess.run(c, cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace'); self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-900:])
        exe = os.path.join(td, 't.exe'); r = subprocess.run(['g++', '-std=c++17', '-O2', '-I', os.path.join(td, 'dsp', 'source'), os.path.join(td, 't.cpp'), '-o', exe], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return exe

    def session(self, exe, seed):
        r = subprocess.run([exe, str(seed)], capture_output=True, text=True, timeout=600); return seed, r.returncode, {k: float(v) for k, v in (x.split() for x in r.stdout.splitlines())}

    def hostile(self, name):
        exe = self.product(name)
        with ThreadPoolExecutor(2) as ex: got = list(ex.map(lambda s: self.session(exe, s), range(SEEDS)))
        for seed, rc, m in got:
            with self.subTest(circuit=name, seed=seed, m=m):
                self.assertEqual((rc, m['cut'], m['finite'], m['fails'], m['fails2']), (0, 0, 1, 0, 0)); self.assertLessEqual(m['top'], 16)
                self.assertLessEqual(max(m['prepare'], m['reset']), 1e-6); self.assertLessEqual(m['rest'], 1e-4)

    def test_mode_after_knob(self):
        # A coupling capacitor behind a bias knob: a mode switched on after the knob moved has to start from the rest of the knob as it stands, not of the knob at prepare(). Silence in, silence out.
        td = tempfile.mkdtemp(prefix='gmk_fuzz_'); self.addCleanup(shutil.rmtree, td, True); dsp = os.path.join(td, 'dsp'); shutil.copytree(os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4'), dsp)
        net = ('C1 C 1u 1=IN 2=B\nRV1 POT 100k HI=VP W=W LO=0V\nR1 R 100k 1=W 2=B\nR9 R 47k 1=B 2=0V\nQ1 NPN QX C=C B=B E=E\nR2 R 4.7k 1=VP 2=C\nR3 R 1k 1=E 2=0V\nC2 C 10u 1=C 2=OUT\n'
               'R4 R 100k 1=OUT 2=0V\nR5 R 10k 1=OUT 2=S\nSW1 SWITCH - C=S HI=0V LO=-\n')
        for fn, text in (('n.net', '.section MAIN 1\n' + net), ('m.lib', LIB), ('m.tsv', MAP), ('t.cpp', MODE)):
            with open(os.path.join(td, fn), 'w', encoding='utf-8') as f: f.write(text)
        self.build(td, ['--config', 'A=RV1=0.5,SW1=HI;B=RV1=0.5,SW1=LO;C=RV1=0.5,SW1=HI', '--names', 'RV1=Bias'])
        r = subprocess.run([os.path.join(td, 't.exe')], capture_output=True, text=True, timeout=600); m = {k: float(v) for k, v in (x.split() for x in r.stdout.splitlines())}
        self.assertEqual(r.returncode, 0); self.assertLess(max(m.values()), 1e-6, m)

    def test_tube(self): self.hostile('tube')

    def test_clip(self): self.hostile('clip')

    def test_core(self): self.hostile('core')

    def test_opto(self): self.hostile('opto')


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
