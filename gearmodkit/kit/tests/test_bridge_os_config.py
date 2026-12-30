#!/usr/bin/env python3
"""dk bridge --os-config NAME=N: one switch position needs 8x, the others are clean at 2x, so the product pays 8x only there (1176LN: ALL buttons).
The proof is by the bit: in each position the product gives what a product with that one oversampling gives, at the same latency. Then the gate: a position may not run below what os-pick asked for it.
Usage: test_bridge_os_config.py [gmk.py]"""
import os, re, shutil, subprocess, sys, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(KIT); sys.path.insert(0, os.path.join(KIT, 'tools')); GMK = os.path.join(KIT, 'tools', 'gmk.py')
LIB = '* gmk: UNVERIFIED src=t range="t"\n.MODEL DX D (IS=2.5n N=1.75)\n'
NET = ('.section MAIN 1\nR1 R 2.2k 1=IN 2=A\nC1 C 10n 1=A 2=0V\nD1 D DX A=A K=0V\nD2 D DX A=0V K=A\nC2 C 1u 1=A 2=B\nR2 R 10k 1=B 2=OUT\nR3 R 100k 1=OUT 2=0V\nR4 R 4.7k 1=OUT 2=S\nSW1 SWITCH - S=S HI=0V LO=-\n').replace('S=S', 'C=S')
CFG = 'A=SW1=HI;B=SW1=LO;C=SW1=HI'
CPP = r'''#include "DspCore.h"
#include <cstdio>
#include <memory>
#include <vector>
using namespace vdl_comp;
int main(int, char** a) { const double sr = std::atof(a[1]); const int first = std::atoi(a[2]), then = std::atoi(a[3]); std::unique_ptr<Engine> e(new Engine); e->prepare(sr); float p[kParamCount]; for (int i = 0; i < kParamCount; ++i) p[i] = kDefault[i];
    int mode = -1; for (int i = 0; i < kParamCount; ++i) if (std::string(kId[i]) == "config") mode = i; if (mode < 0) return 9;
    p[mode] = float(first); const int n = int(sr * 2.4) / 96 * 96; std::FILE* f = std::fopen(a[4], "wb"); double top = 0;
    for (int i = 0; i < n; i += 48) { if (i >= n / 2) p[mode] = float(then); float l[48], r[48]; for (int k = 0; k < 48; ++k) { const double t = (i + k) / sr; l[k] = float(0.6 * std::sin(6283.1853 * t) + 0.3 * std::sin(43000 * t)); r[k] = -0.5f * l[k]; }
        float* c[2]{l, r}; e->process(c, 2, 48, p, false); std::fwrite(l, 4, 48, f); std::fwrite(r, 4, 48, f); for (float v : l) top = std::max(top, double(std::fabs(v))); }
    std::fclose(f); std::printf("latency %d top %g rest %.9g\n", e->latencySamples(), top, e->block.runtime.model.restGainDb); return 0; }'''


def bridge(td, *extra):
    c = [sys.executable, '-I', GMK, 'dk', 'bridge', 'n.net', '--models', 'm.lib', '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--outdir', 'dsp', '--name', 'fz', '--config', CFG, *extra]
    return subprocess.run(c, cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace')


class OsConfig(unittest.TestCase):
    def project(self):
        td = tempfile.mkdtemp(prefix='gmk_osc_'); self.addCleanup(shutil.rmtree, td, True); shutil.copytree(os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4'), os.path.join(td, 'dsp'))
        for fn, text in (('n.net', NET), ('m.lib', LIB), ('m.tsv', '#\n'), ('t.cpp', CPP)):
            with open(os.path.join(td, fn), 'w', encoding='utf-8') as f: f.write(text)
        return td

    def built(self, *extra, cpp=None):
        td = self.project()
        if cpp:
            with open(os.path.join(td, 't.cpp'), 'w', encoding='utf-8') as f: f.write(cpp)
        r = bridge(td, *extra); self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-900:]); exe = os.path.join(td, 't.exe')
        r = subprocess.run(['g++', '-std=c++17', '-O2', '-I', os.path.join(td, 'dsp', 'source'), os.path.join(td, 't.cpp'), '-o', exe], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-1500:]); return exe

    @unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
    def test_each_position_is_the_product_of_its_own_oversampling(self):
        with ThreadPoolExecutor(3) as ex: mix, os8, os2 = ex.map(lambda a: self.built(*a), (('--os', '8', '--os-config', 'B=2,C=4'), ('--os', '8'), ('--os', '2', '--os-max', '8')))
        def play(exe, sr, first, then):
            o = f'{exe}.{sr}.{first}{then}'; r = subprocess.run([exe, str(sr), str(first), str(then), o], capture_output=True, text=True, timeout=300); self.assertEqual(r.returncode, 0)
            with open(o, 'rb') as f: return r.stdout.split(), f.read()
        for sr in (44100, 48000, 96000, 192000):
            with self.subTest(sr=sr):
                (ma, A), (oa, A8) = play(mix, sr, 0, 0), play(os8, sr, 0, 0); self.assertEqual(ma, oa); self.assertEqual(A, A8, 'position A is the 8x product to the last bit')
                (mb, B), (ob, B2) = play(mix, sr, 1, 1), play(os2, sr, 1, 1); self.assertEqual(mb, ob); self.assertEqual(B, B2, 'position B is the 2x product to the last bit, at the latency of 8x')
                (_, S), (_, T) = play(mix, sr, 0, 1), play(mix, sr, 1, 0); tail = len(S) // 8; import array
                diff = lambda x, y: max(abs(p - q) for p, q in zip(array.array('f', x[-tail:]), array.array('f', y[-tail:])))
                self.assertLess(diff(S, B2), 1e-5); self.assertLess(diff(T, A8), 1e-5); self.assertLess(max(map(abs, array.array('f', S))), 1.5)
        self.assertNotEqual(play(os8, 48000, 1, 1)[1], play(os2, 48000, 1, 1)[1], 'the test can tell 8x from 2x')

    @unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
    def test_switching_makes_no_step(self):
        # A and C are the same circuit at two oversamplings: 20 Hz at 0.6 FS, switched at the crest. The filters of the position that comes in were still empty when the fade began: a step 35 dB below the signal
        bend = CPP.replace('0.6 * std::sin(6283.1853 * t) + 0.3 * std::sin(43000 * t)', '0.6 * std::cos(125.6637 * (t - (n / 2) / sr))'); self.assertNotEqual(bend, CPP); import array
        def worst(*a):
            exe = self.built(*a, cpp=bend); top = {}
            for sr in (48000, 96000):
                for first, then in ((0, 2), (2, 0), (0, 1), (1, 0)):
                    o = f'{exe}.{sr}.{first}{then}'; self.assertEqual(subprocess.run([exe, str(sr), str(first), str(then), o], capture_output=True, timeout=300).returncode, 0)
                    with open(o, 'rb') as f: y = array.array('f', f.read())
                    y = [v for i in range(0, len(y), 96) for v in y[i:i + 48]]; m = len(y) // 2; y = y[m - 100:m + 6000]
                    top[sr, first, then] = max(abs(y[i] - 2 * y[i - 1] + y[i - 2]) for i in range(2, len(y)))
            return top
        with ThreadPoolExecutor(2) as ex: mix, plain = ex.map(lambda a: worst(*a), (('--os', '8', '--os-config', 'B=2,C=4'), ('--os', '8')))
        for k in mix:
            with self.subTest(k): self.assertLess(mix[k], 1.5 * plain[k] + 2e-5)

    @unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
    def test_cpu_report_measures_the_heaviest_position_too(self):
        # the default knobs stand on a light position: a report of that one alone would hide what the heavy one costs
        td = self.project(); r = bridge(td, '--os', '8', '--os-config', 'A=2,B=2'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = subprocess.run([sys.executable, '-I', GMK, 'os-pick', '--cpu-only', '--dsp', 'dsp'], cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(td, 'evidence', 'cpu_product.txt'), encoding='utf-8') as f: b = f.read()
        pct = lambda tag: float(re.search(rf'^stereo product, {tag}1 kHz at 0\.50 FS: ([0-9.]+)% @ 48k$', b, re.M).group(1)); self.assertGreater(pct('config C, '), 1.5 * pct('')); self.assertEqual(b.count('config C, '), 12)

    def test_plain_product_is_written_as_before(self):
        td = self.project(); self.assertEqual(bridge(td, '--os', '8').returncode, 0)
        with open(os.path.join(td, 'dsp', 'source', 'CompModel.h'), encoding='utf-8') as f: self.assertNotIn('kOsCfg', f.read())

    def test_what_makes_no_sense_is_refused(self):
        td = self.project()
        for extra, say in ((('--os-config', 'X=2'), 'X'), (('--os-config', 'B=16'), '2, 4, 6 or 8'), (('--os', '4', '--os-config', 'B=8'), '--os'), (('--os-config', 'B=2', '--inner-steps', '2'), '--inner-steps'), (('--os-config', 'B=2', '--table', 'auto'), '--table'), (('--os-config', 'B=2,B=4'), 'B')):
            with self.subTest(extra): r = bridge(td, *extra); self.assertNotEqual(r.returncode, 0); self.assertIn('FAIL dk bridge', r.stdout + r.stderr); self.assertIn(say, r.stdout + r.stderr)

    def test_gate_reads_the_oversampling_of_each_position(self):
        from gmk.gate.bridge_gate import os_config_bad
        cm = 'static constexpr int kOs = 8, kOsMax = 8;\n    static constexpr std::array<int, 3> kOsCfg{{8, 2, 2}};      // A, B, C\n'; cfgs = ['A=SW1=HI,P1=0.5', 'B=SW1=LO,P1=0.5', 'C=SW1=MID,P1=0.5']; ids = ['pot_P1']
        run = 'config A : --os 8\nconfig B : --os 2\nconfig C : --os 2\nproduct: --set A=SW1=HI ; B=SW1=LO ; C=SW1=MID | --linearize - (Oracle: full circuit)\n=> os-pick: use --os 8 in dk bridge (the heaviest of 3 configs)\n'
        bad = lambda runs, c=cfgs, t=cm: os_config_bad(t, runs, c, ids)
        self.assertEqual(bad([run]), []); self.assertEqual(bad([run], t='kOs = 8'), [])
        for t, say in ((run.replace('C : --os 2', 'C : --os 4'), 'C'), ('=> os-pick: use --os 8 in dk bridge\n', 'B')):
            with self.subTest(say): b = bad([t]); self.assertTrue(b); self.assertIn(say, ' '.join(b))
        self.assertTrue(bad([run, run.replace('C : --os 2', 'C : --os 4')]), 'the heaviest answer counts')
        self.assertIn('B', ' '.join(bad([run], ['A=SW1=LO,P1=0.5', 'B=SW1=HI,P1=0.5', 'C=SW1=MID,P1=0.5'])), 'the names are swapped: SW1=HI needs 8 and ships at 2')
        self.assertEqual(bad([run], ['X=SW1=HI', 'Y=SW1=LO', 'Z=SW1=MID']), [], 'other names, the same switches')
        one = 'product: --set SW1=MID | --linearize - (Oracle: full circuit)\n=> os-pick: use --os 4 in dk bridge\n'; self.assertIn('C', ' '.join(bad([run, one])), 'a run of one position counts too')
        for t in (cm.replace('      // A, B, C', ''), cm.replace('// A, B, C', '// C, B, A')): self.assertEqual(bad([run], t=t), []); self.assertTrue(bad([run.replace('C : --os 2', 'C : --os 4')], t=t), 'the comment decides nothing')
        two = 'config A : --os 8\nconfig B : --os 2\nproduct: --set A=SW1=MID,SW2=HI ; B=SW1=LO,SW2=LO | --linearize - (Oracle: full circuit)\n=> os-pick: use --os 8 in dk bridge\n'; cm2 = cm.replace('8, 2, 2', '8, 2')
        self.assertIn('B', ' '.join(bad([two], ['A=SW2=HI', 'B=SW2=LO'], cm2)), 'SW1 is not named: it stands at MID, os-pick measured it at LO'); self.assertEqual(bad([two], ['A=SW2=HI', 'B=SW1=LO,SW2=LO'], cm2), [], 'a switch left out stands at MID')
        from gmk.gate.bridge_gate import _switch_refs
        with tempfile.TemporaryDirectory() as td:
            from gmk.core import sha
            with open(os.path.join(td, 'g.net'), 'w', encoding='utf-8') as f: f.write('.section MAIN 1\nR1 R 1k 1=IN 2=A\nSW9A SWITCH - C=A HI=T LO=-\nSW9B SWITCH - C=A HI=T LO=-\nP1 POT 10k HI=A W=T LO=0V\nT1 TRIMMER 10k 1=T 2=0V\n')
            refs = _switch_refs(td, sha(os.path.join(td, 'g.net'), 8), ids); self.assertEqual(refs, {'SW9A': 'MID', 'SW9B': 'MID', 'T1': '0.5'}); self.assertIsNone(_switch_refs(td, '00000000', ids))
        gang = lambda b: 'config A : --os 8\nconfig B : --os 2\nproduct: --set A=SW9=HI ; B=' + b + ' | --linearize - (Oracle: full circuit)\n=> os-pick: use --os 8 in dk bridge\n'
        for pick, prod, ok in (('SW9=LO', 'SW9A=LO', False), ('SW9=LO', 'SW9=LO', True), ('SW9=LO', 'SW9A=LO,SW9B=LO', True), ('SW9A=LO,SW9B=LO', 'SW9=LO', True), ('SW9?=LO', 'SW9A=LO', False), ('SW9A=LO', 'SW9=LO', False), ('SW9=LO,T1=0.3', 'SW9=LO', False), ('SW9A=LO', 'SW9A=LO,SW9B=MID,T1=0.5', True)):
            with self.subTest((pick, prod)): self.assertEqual(os_config_bad(cm2, [gang(pick)], ['A=SW9=HI', 'B=' + prod], ids, refs) == [], ok)
        fz = {'fz_dk.h': '// A: --set SW1=LO | M 3 states 1\n// B: --set SW1=HI | M 3 states 1\n', 'gz_dk.h': '// HI-Z: --set SW1=HI | M 3 states 1\n// LO.1: --set SW1=LO | M 3 states 1\n'}
        with tempfile.TemporaryDirectory() as td:
            from gmk.gate.bridge_gate import _product_cfgs
            for n, x in (*fz.items(), ('CompModel.h', '// #include "fz_dk.h"\n#include "gz_dk.h"\n')):
                with open(os.path.join(td, n), 'w', encoding='utf-8') as f: f.write(x)
            self.assertEqual(_product_cfgs(os.path.join(td, 'CompModel.h')), ['HI-Z=SW1=HI', 'LO.1=SW1=LO'], 'the header that CompModel.h includes, not one left from an earlier name')
        self.assertTrue(bad([run.replace('C : --os 2', 'C : --os 4')], t='// was kOsCfg{{8, 8, 8}};\n' + cm)); self.assertTrue(bad([run.replace('C : --os 2', 'C : --os 4')], t='/* kOsCfg{{8, 8, 8}}; */\n' + cm))
        for t in (cm.replace('8, 2, 2', '8, 2'), cm.replace('8, 2, 2', '8, 2, two'), cm.replace('kOsCfg{{8, 2, 2}}', 'kOsCfg = {8, 2, 2}')): self.assertTrue(bad([run], t=t), 'what the gate cannot read is no pass')


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
