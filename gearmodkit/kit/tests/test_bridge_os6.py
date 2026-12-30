#!/usr/bin/env python3
"""dk bridge --os 6: the runtime's 2x, then a 3x step. For a circuit whose alias is heard at 4x and is far below hearing at 8x (1176LN, ALL): a quarter fewer solves than 8x at the same latency.
The filter by itself, the solve rate and the latency at every host rate, the null with the Oracle, --os-config with 6 in it by the bit, and what is refused.
Usage: test_bridge_os6.py"""
import array, math, os, re, shutil, subprocess, sys, unittest
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'tools'))
import test_bridge_os_config as T
from gmk.dk.os_config import THIRD
HOSTS = (44100, 48000, 88200, 96000, 176400, 192000)
FILTER = '#include <algorithm>\n#include <cmath>\n#include <cstdio>\n#include <iterator>\n' + THIRD + r'''int main() {
    const double fs = 96000, pi = 3.14159265358979323846;
    for (double f : {1000.0, 10000.0, 19000.0, 20000.0}) { ThirdBand t; double err = 0; float o[3]; const int N = 9600; static double u[3 * 9600];
        for (int i = 0; i < N; ++i) { t.up(float(std::sin(2 * pi * f * i / fs)), o); for (int j = 0; j < 3; ++j) u[3 * i + j] = o[j]; const float y = t.down(o); if (i > 60) err = std::max(err, std::fabs(y - std::sin(2 * pi * f * (i - 10) / fs))); }
        double im = 0; for (double g : {fs - f, fs + f}) { double c = 0, s = 0; for (int i = 2880; i < 3 * N; ++i) { c += u[i] * std::cos(2 * pi * g * i / (3 * fs)); s += u[i] * std::sin(2 * pi * g * i / (3 * fs)); } im = std::max(im, 2 * std::hypot(c, s) / (3 * N - 2880)); }
        ThirdBand d; double al = 0; float v[3]; for (int i = 0; i < N; ++i) { for (int j = 0; j < 3; ++j) v[j] = float(std::sin(2 * pi * (fs - f) * (3 * i + j) / (3 * fs))); const float y = d.down(v); if (i > 60) al = std::max(al, double(std::fabs(y))); }
        std::printf("%g %g %g %g\n", f, err, 20 * std::log10(im + 1e-30), 20 * std::log10(al + 1e-30)); } }'''
IMPULSE = r'''#include "DspCore.h"
#include <cstdio>
#include <memory>
int main() { for (double sr : {44100., 48000., 88200., 96000., 176400., 192000.}) { std::unique_ptr<vdl_comp::Engine> e(new vdl_comp::Engine); e->prepare(sr); float p[vdl_comp::kParamCount]; for (int k = 0; k < vdl_comp::kParamCount; ++k) p[k] = vdl_comp::kDefault[k];
    float b[512] = {}; b[0] = 0.001f; float* c[]{b}; e->process(c, 1, 512, p, false); int at = 0; for (int i = 1; i < 512; ++i) if (std::fabs(b[i]) > std::fabs(b[at])) at = i;
    std::printf("%g %g %d %d\n", sr, e->block.runtime.model.dk_[0][0].fs, e->latencySamples(), at); } }'''


@unittest.skipUnless(shutil.which('g++'), 'NOT RUN: no g++')
class Os6(T.OsConfig):
    # the tests of the parent run in their own file
    test_each_position_is_the_product_of_its_own_oversampling = test_switching_makes_no_step = test_cpu_report_measures_the_heaviest_position_too = None
    test_plain_product_is_written_as_before = test_what_makes_no_sense_is_refused = test_gate_reads_the_oversampling_of_each_position = None

    def test_filter(self):
        td = self.project(); src, exe = os.path.join(td, 'f.cpp'), os.path.join(td, 'f.exe')
        with open(src, 'w', encoding='utf-8') as f: f.write(FILTER)
        r = subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', src, '-o', exe], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-900:])
        for l in subprocess.run([exe], capture_output=True, text=True).stdout.splitlines():
            f, err, image, alias = map(float, l.split())
            with self.subTest(f=f): self.assertLess(err, 1e-4, 'up and down: a delay of 10 samples and nothing else'); self.assertLess(image, -100); self.assertLess(alias, -100)

    def test_solve_rate_and_latency_at_every_host_rate(self):
        with ThreadPoolExecutor(3) as ex: six, eight, mix = ex.map(lambda a: subprocess.run([self.built(*a, cpp=IMPULSE)], capture_output=True, text=True).stdout.split('\n')[:-1], (('--os', '6'), ('--os', '8'), ('--os', '8', '--os-config', 'A=6,B=2')))
        row = lambda t: [tuple(map(float, l.split())) for l in t]; six, eight, mix = row(six), row(eight), row(mix)
        self.assertEqual([r[0] for r in six], list(HOSTS)); self.assertEqual([r[1] for r in six], [264600, 288000, 264600, 288000, 352800, 384000]); self.assertEqual([r[1] for r in mix], [r[1] for r in six])
        self.assertEqual([r[2] for r in six], [r[2] for r in eight], 'the latency of 8x')
        for r in six + mix: self.assertLessEqual(abs(r[2] - r[3]), 1, r)
        from gmk.tablegen import solve_rates
        self.assertEqual(solve_rates(6), sorted({r[1] for r in six}), 'the table generator knows the same rates')

    def test_reset_empties_the_filter(self):
        cpp = r'''#include "DspCore.h"
#include <cstdio>
#include <memory>
int main() { std::unique_ptr<vdl_comp::Engine> e(new vdl_comp::Engine); e->prepare(48000.0); float p[vdl_comp::kParamCount]; for (int k = 0; k < vdl_comp::kParamCount; ++k) p[k] = vdl_comp::kDefault[k];
    float b[512]; for (float& x : b) x = 0.5f; float* c[]{b}; e->process(c, 1, 512, p, false); auto& m = e->block.runtime.model; auto& f = m.LANE.third;
    auto top = [&] { float a = 0; for (float x : f.xu) a = std::max(a, std::fabs(x)); for (float x : f.xd) a = std::max(a, std::fabs(x)); return a; }; const float was = top(); m.reset(); std::printf("%d %g", was > 0.01f, top()); }'''
        with ThreadPoolExecutor(2) as ex: got = list(ex.map(lambda a: subprocess.run([self.built(*a[1:], cpp=cpp.replace('LANE', a[0]))], capture_output=True, text=True).stdout, (('st_[0]', '--os', '6'), ('lanes_[0][0]', '--os', '6', '--os-config', 'B=2'))))
        self.assertEqual(got, ['1 0', '1 0'], 'it holds signal before the reset and nothing after')

    def test_a_position_at_6x_is_the_6x_product_to_the_last_bit(self):
        with ThreadPoolExecutor(3) as ex: mix, six, eight = ex.map(lambda a: self.built(*a), (('--os', '8', '--os-config', 'B=6,C=6'), ('--os', '6', '--os-max', '8', '--os-config', 'A=2'), ('--os', '8')))
        def play(exe, sr, a, b):
            o = f'{exe}.{sr}.{a}{b}'; r = subprocess.run([exe, str(sr), str(a), str(b), o], capture_output=True, text=True, timeout=300); self.assertEqual(r.returncode, 0)
            with open(o, 'rb') as f: return r.stdout.split()[:2], f.read()
        for sr in (44100, 48000, 96000, 192000):
            with self.subTest(sr=sr):
                (lb, B), (l6, B6) = play(mix, sr, 1, 1), play(six, sr, 1, 1); self.assertEqual(lb, l6); self.assertEqual(B, B6); self.assertEqual(play(mix, sr, 0, 0)[1], play(eight, sr, 0, 0)[1])
                x, y = (array.array('f', q) for q in (B, play(eight, sr, 1, 1)[1])); n = len(x) // 2; e = math.sqrt(sum((p - q) ** 2 for p, q in zip(x[n:], y[n:])) / sum(q * q for q in y[n:])); self.assertLess(20 * math.log10(e + 1e-30), -55, 'the same circuit as at 8x, in time with it')
                s = array.array('f', play(mix, sr, 0, 2)[1]); self.assertLess(max(map(abs, s)), 1.5)

    def test_nulls_the_oracle(self):
        td = self.project(); r = T.bridge(td, '--os', '6'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        def one(fs): return subprocess.run([sys.executable, '-I', T.GMK, 'audit-4b', 'n.net', '--models', 'm.lib', '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--dsp', 'dsp', '--config', T.CFG, '--levels', '-20', '--f', '1000', '--fs', fs, '--sec', '0.1', '--allow-quiet'], cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace')
        for fs in ('48000', '96000'): r = one(fs); self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-900:]); self.assertTrue(re.search(r'^Null .*PASS', r.stdout, re.M), fs)

    def test_other_products_keep_their_text(self):
        for extra in ((), ('--os-config', 'B=2,C=4')):
            td = self.project(); self.assertEqual(T.bridge(td, '--os', '8', *extra).returncode, 0)
            with open(os.path.join(td, 'dsp', 'source', 'CompModel.h'), encoding='utf-8') as f: t = f.read()
            self.assertNotIn('ThirdBand', t); self.assertNotIn('== 6', t)

    def test_refused(self):
        td = self.project()
        for extra in (('--os', '6', '--inner-steps', '2'), ('--os', '6', '--stereo-link', 'on'), ('--os', '4', '--os-max', '6', '--inner-steps', '2'), ('--os', '5'), ('--os', '6', '--os-config', 'B=8')):
            with self.subTest(extra): r = T.bridge(td, *extra); self.assertNotEqual(r.returncode, 0); self.assertIn('FAIL dk bridge', r.stdout + r.stderr)


if __name__ == '__main__': unittest.main(argv=[sys.argv[0]])
