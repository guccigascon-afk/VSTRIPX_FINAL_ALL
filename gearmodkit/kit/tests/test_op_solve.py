#!/usr/bin/env python3
"""dk op --solve P2:TP4=3.0 : the trimmer position that puts a node at the voltage printed on the drawing. Before: `spice op --set` one value at a time, six runs and an interpolation by hand (MP573).
Usage: test_op_solve.py [gmk.py]"""
import os, re, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); GMK = os.path.join(KIT, 'tools', 'gmk.py')
LIB = '* gmk: UNVERIFIED src=t range="t"\n.MODEL QX NPN (IS=1e-14 BF=200 VAF=100)\n'
NET = ('.section MAIN 1\nR1 R 47k 1=VP 2=B\nP2 POT 10k HI=B W=W LO=0V\nR9 R 1 1=W 2=0V\nQ1 NPN QX C=C B=B E=E\nR3 R 4.7k 1=VP 2=C\nR4 R 1k 1=E 2=0V\n'
       'P3 POT 10k HI=VP W=M LO=0V\nR5 R 100k 1=M 2=0V\nC1 C 1u 1=B 2=IN\nR6 R 10k 1=IN 2=0V\n')


class Solve(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix='gmk_slv_'); self.addCleanup(t.cleanup); self.d = t.name
        for n, x in (('a.net', NET), ('m.lib', LIB), ('m.tsv', 'VP\t-\trail\tUNVERIFIED\t15\n')):
            with open(os.path.join(self.d, n), 'w', encoding='utf-8') as f: f.write(x)

    def op(self, *a):
        r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'op', 'a.net', '--models', 'm.lib', '--map', 'm.tsv', *a], cwd=self.d, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
        self.assertNotIn('Traceback', r.stderr); return r.returncode, r.stdout + r.stderr

    def volts(self, o, n): return float(re.search(rf'(?m)^{n},(\S+)$', o).group(1))

    def test_the_position_found_gives_the_voltage(self):
        rc, o = self.op('--solve', 'P2:C=9.0'); self.assertEqual(rc, 0, o); m = re.search(r'(?m)^=> --set P2=([0-9.]+)', o); self.assertTrue(m, o); self.assertAlmostEqual(self.volts(o, 'C'), 9.0, delta=1e-3)
        rc, p = self.op('--set', f'P2={m.group(1)}'); self.assertEqual(rc, 0); self.assertAlmostEqual(self.volts(p, 'C'), 9.0, delta=2e-3, msg='the printed --set gives it again')
        k = re.search(r'10k@[0-9.]+', o); self.assertTrue(k, o)
        with open(os.path.join(self.d, 'a.net'), 'w', encoding='utf-8') as f: f.write(NET.replace('P2 POT 10k', 'P2 POT ' + k.group(0)))
        rc, q = self.op(); self.assertEqual(rc, 0, q); self.assertAlmostEqual(self.volts(q, 'C'), 9.0, delta=2e-3, msg='the printed lock gives it again')
        rc, q = self.op('--solve', 'P2:C=5'); self.assertNotEqual(rc, 0); self.assertIn('locked', q)

    def test_two_leg_trimmer(self):
        with open(os.path.join(self.d, 'a.net'), 'w', encoding='utf-8') as f: f.write(NET.replace('R4 R 1k 1=E', 'P4 TRIMMER 2k 1=E'))
        rc, o = self.op('--set', 'P2=0.6', '--solve', 'P4:C=8'); self.assertEqual(rc, 0, o); self.assertAlmostEqual(self.volts(o, 'C'), 8.0, delta=1e-3)

    def test_difference_of_two_nodes(self):
        rc, o = self.op('--solve', 'P3:C,M=0'); self.assertEqual(rc, 0, o); self.assertAlmostEqual(self.volts(o, 'C'), self.volts(o, 'M'), delta=1e-3)

    def test_other_settings_stay(self):
        rc, o = self.op('--set', 'P2=0.3', '--solve', 'P3:M=5'); self.assertEqual(rc, 0, o); _, p = self.op('--set', 'P2=0.3'); self.assertAlmostEqual(self.volts(o, 'C'), self.volts(p, 'C'), delta=1e-6)

    def test_one_half_of_a_ganged_pot(self):
        gang = NET.replace('P2 POT 10k HI=B W=W LO=0V\n', 'P2A POT 10k HI=B W=W LO=0V\nP2B POT 10k HI=VP W=X LO=0V\nR7 R 22k 1=X 2=B\n')
        with open(os.path.join(self.d, 'a.net'), 'w', encoding='utf-8') as f: f.write(gang)
        for a in (('--set', 'P2A=0.3', '--solve', 'P2:C=9'), ('--set', 'P2?=0.3', '--solve', 'P2B:C=9'), ('--set', 'P2=0.3', '--solve', 'P2B:C=9')):
            with self.subTest(a): rc, o = self.op(*a); self.assertNotEqual(rc, 0, o); self.assertIn('FAIL dk op --solve', o); self.assertIn(a[1].split('=')[0], o); self.assertNotIn('=> --set', o)
        rc, o = self.op('--set', 'P2=0.3', '--solve', 'P2:C=9'); self.assertEqual(rc, 0, o); rc, q = self.op('--set', re.search(r'=> --set (\S+)', o).group(1)); self.assertAlmostEqual(self.volts(q, 'C'), 9.0, delta=2e-3)

    def test_out_of_reach_says_what_is_reached(self):
        rc, o = self.op('--solve', 'P2:C=20'); self.assertEqual(rc, 1); self.assertRegex(o, r'FAIL dk op --solve P2:C=20: C reaches [-0-9.]+ .. [-0-9.]+ V')

    def test_bad_requests(self):
        for a, say in (('P9:C=1', 'P9'), ('P2:NOPE=1', 'NOPE'), ('P2=3', 'P2:NODE=V'), ('P2:C=x', 'P2:NODE=V'), ('R1:C=1', 'R1')):
            with self.subTest(a): rc, o = self.op('--solve', a); self.assertNotEqual(rc, 0); self.assertIn('FAIL dk op --solve', o); self.assertIn(say, o)

    def test_a_trimmer_without_a_position_is_said(self):
        with open(os.path.join(self.d, 'a.net'), 'w', encoding='utf-8') as f: f.write(NET.replace('R4 R 1k 1=E', 'P4 TRIMMER 2k 1=E'))
        for tool in ('dk', 'spice'):
            with self.subTest(tool):
                r = lambda *a: subprocess.run([sys.executable, '-I', GMK, tool, 'op', 'a.net', '--models', 'm.lib', '--map', 'm.tsv', *a], cwd=self.d, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
                q = r(); self.assertRegex(q.stderr, r'WARN trimmer P4 .*0\.5'); self.assertNotIn('P2', q.stderr, 'a knob at its middle is normal'); self.assertNotIn('WARN trimmer', q.stdout, 'evidence files stay as they are')
                self.assertNotIn('WARN trimmer', r('--set', 'P4=0.4').stderr)


class Timeout(unittest.TestCase):
    CODE = "import sys; sys.path.insert(0, sys.argv[1]); from gmk import core; "

    def run_(self, code, **env):
        return subprocess.run([sys.executable, '-c', self.CODE + code, os.path.join(KIT, 'tools')], capture_output=True, text=True, timeout=60, env={**{k: v for k, v in os.environ.items() if k != 'GMK_TIMEOUT'}, **env}).stdout.strip()
    ASK = "r = core.run_cmd([sys.executable, '-c', 'import os; print(os.environ.get(\"GMK_TIMEOUT\"))']{}); print(r.stdout)"

    def test_timeout_reaches_the_runs_inside(self):
        self.assertEqual(self.run_("core.set_cli_timeout('1600'); " + self.ASK.format('')), '1600', 'audit-diff --timeout 1600 used to stop at 300 s in its own dk thd')
        self.assertEqual(self.run_("core.set_cli_timeout('1600'); " + self.ASK.format(', env={"A": "1"}')), '1600')
        self.assertEqual(self.run_(self.ASK.format('')), 'None'); self.assertEqual(self.run_(self.ASK.format(''), GMK_TIMEOUT='900'), '900')

    def test_the_message_says_what_to_do(self):
        self.assertRegex(self.run_("core.set_cli_timeout('0.2'); print(core.run_cmd([sys.executable, '-c', 'import time; time.sleep(5)']).stderr)"), r'^FAIL timeout after 0\.2s \(python.*--timeout')


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
