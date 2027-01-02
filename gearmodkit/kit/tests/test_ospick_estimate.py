#!/usr/bin/env python3
"""os-pick says how long it will take, measured on this circuit and this computer, before the slow part. Before: "1-10 min, nothing prints until it ends" for every circuit, and people stopped runs that were fine.
Usage: test_ospick_estimate.py [gmk.py]"""
import os, re, shutil, subprocess, sys, tempfile, time, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); GMK = os.path.join(KIT, 'tools', 'gmk.py'); sys.path.insert(0, os.path.join(KIT, 'tools'))
needs_cpp = unittest.skipUnless(any(map(shutil.which, ('g++', 'clang++', 'cl'))), 'NOT RUN: no C++ compiler')
LIB = '* gmk: UNVERIFIED src=t range="t"\n.MODEL DX D (IS=2.5n N=1.75)\n'
NET = '.section MAIN 1\nR1 R 2.2k 1=IN 2=A\nC1 C 10n 1=A 2=0V\nD1 D DX A=A K=0V\nD2 D DX A=0V K=A\nP1 POT 10k HI=A W=OUT LO=0V\nR3 R 100k 1=OUT 2=0V\n'
LINE = r'(?m)^os-pick: about (\d+(?:\.\d)?)(?: to (\d+(?:\.\d)?))? min'


class Estimate(unittest.TestCase):
    def test_more_work_is_more_time(self):
        from gmk.ospick import _estimate
        base = dict(speed=10.0, build=8.0, positions=2, cases=12, auto_cases=18, oss=[2, 4, 8], parts=5); lo, hi = _estimate(**base)
        self.assertLess(lo, hi); self.assertGreater(lo, 2 * 12 * 1.5 * 10.0, 'the Oracle alone')
        for k, v in (('speed', 20.0), ('positions', 4), ('cases', 24), ('parts', 20)):
            with self.subTest(k): a, b = _estimate(**{**base, k: v}); self.assertGreater(b, hi); self.assertGreaterEqual(a, lo)
        a, b = _estimate(**{**base, 'parts': 0}); self.assertLess(b, hi); self.assertLess(a, lo)
        self.assertLess(_estimate(**{**base, 'oss': [2]})[1], hi)

    def pick(self, *a):
        td = tempfile.mkdtemp(prefix='gmk_est_'); self.addCleanup(shutil.rmtree, td, True)
        for fn, text in (('n.net', NET), ('m.lib', LIB), ('m.tsv', '#\n')):
            with open(os.path.join(td, fn), 'w', encoding='utf-8') as f: f.write(text)
        t = time.time(); r = subprocess.run([sys.executable, '-I', GMK, 'os-pick', 'n.net', '--models', 'm.lib', '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT', *a], cwd=td, capture_output=True, text=True,
                                            encoding='utf-8', errors='replace', timeout=900, env={**os.environ, 'GMK_CACHE_DIR': os.path.join(td, 'cache')})
        self.assertNotIn('Traceback', r.stderr); return r, time.time() - t

    @needs_cpp
    def test_the_real_run_fits_the_estimate(self):
        r, took = self.pick('--set', 'P1=0.5', '--dbfs', '-18', '--os-list', '2,4'); m = re.search(LINE, r.stderr); self.assertTrue(m, r.stderr); lo = float(m.group(1)); hi = float(m.group(2) or lo)
        self.assertNotRegex(r.stdout, LINE, 'stdout is the evidence file'); print(f'estimate {lo}-{hi} min, took {took / 60:.2f}')
        self.assertLess(took / 60, 1.5 * hi + 0.2); self.assertGreater(took / 60, 0.5 * lo - 0.1)

    @needs_cpp
    def test_several_configs_say_what_is_left(self):
        r, _ = self.pick('--config', 'A=P1=0.5;B=P1=1', '--dbfs', '-18', '--os-list', '2', '--no-auto')
        self.assertRegex(r.stderr, r'(?m)^os-pick: 1 of 2 configs done, about \d+(\.\d)? min to go')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].endswith('.py'): GMK = os.path.abspath(sys.argv.pop(1))
    unittest.main()
