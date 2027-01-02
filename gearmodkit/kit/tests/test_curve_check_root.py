#!/usr/bin/env python3
"""`curve-check --root <Project>`: relative paths are read in the Project and the evidence goes there, from any folder, in the form the VERIFIED gate reads. Usage: test_curve_check_root.py <gmk.py>"""
import math, os, re, shutil, subprocess, sys, tempfile, unittest
GMK = os.path.abspath(sys.argv[1]); sys.path.insert(0, os.path.dirname(GMK))
from gmk.core import curve_evidence_err
NG = shutil.which('ngspice')

class Root(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.t, True); self.P = os.path.join(self.t, 'proj'); os.makedirs(self.P + '/spice')
        with open(self.P + '/DECISIONS.md', 'w') as f: f.write('# T\n')
        with open(self.P + '/spice/models.lib', 'w') as f: f.write('* gmk: VERIFIED src=s\n.model D_TEST D(IS=1e-14 N=1)\n')
        with open(self.P + '/d.csv', 'w') as f: f.write('# src=s page=p.1 method=table\n' + ''.join(f'{v:.3f},{1e-14 * (math.exp(v / 0.025852) - 1):.6e}\n' for v in (0.40, 0.45, 0.50, 0.55)))
    def cc(self, lib='spice/models.lib', csv='d.csv', *a, root='proj'):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'curve-check', lib, 'D_TEST', csv, '--kind', 'diode', *a, '--root', root], cwd=self.t, capture_output=True, text=True, encoding='utf-8', timeout=180)
        return r.returncode, r.stdout + r.stderr
    def good(self, *a):
        rc, o = self.cc(*a); self.assertEqual(rc, 0, o); self.assertEqual(os.listdir(self.t), ['proj'], 'written outside the Project')
        self.assertIsNone(curve_evidence_err(self.P, self.P + '/spice/models.lib', 'D_TEST'))
        with open(self.P + '/evidence/curve_D_TEST.txt', encoding='utf-8') as f: ev_text = f.read()
        cmd = re.findall(r'(?m)^# cmd: (.*)$', ev_text); self.assertEqual(cmd, ['gmk.py curve-check spice/models.lib D_TEST d.csv --kind diode --out evidence/curve_D_TEST.txt'], 'what `freeze` runs again in the Project')
    @unittest.skipUnless(NG, 'NOT RUN: ngspice')
    def test_paths_of_the_project(self): self.good()
    @unittest.skipUnless(NG, 'NOT RUN: ngspice')
    def test_paths_from_here_give_the_same_evidence(self): self.good('proj/spice/models.lib', 'proj/d.csv')
    @unittest.skipUnless(NG, 'NOT RUN: ngspice')
    def test_out_is_in_the_project_too(self):
        rc, o = self.cc('spice/models.lib', 'd.csv', '--out', 'ev/x.txt'); self.assertEqual(rc, 0, o); self.assertTrue(os.path.isfile(self.P + '/ev/x.txt'), o)
    @unittest.skipUnless(NG, 'NOT RUN: ngspice')
    def test_wrong_curve_still_fails_and_writes_nothing(self):
        with open(self.P + '/d.csv', 'a') as f: f.write('0.60,1.0\n')
        rc, o = self.cc(); self.assertEqual(rc, 1, o); self.assertFalse(os.path.exists(self.P + '/evidence'))
    def test_missing_file_or_project_is_one_line(self):
        for a, root, want in ((('spice/no.lib', 'd.csv'), 'proj', 'spice/no.lib'), (('spice/models.lib', 'no.csv'), 'proj', 'no.csv'), ((), 'nowhere', 'nowhere')):
            rc, o = self.cc(*a, root=root); self.assertNotEqual(rc, 0); self.assertNotIn('Traceback', o); self.assertEqual(len(o.strip().splitlines()), 1, o); self.assertTrue(o.startswith('FAIL curve-check') and want in o, o)
    def test_help_names_it(self):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'curve-check'], cwd=self.t, capture_output=True, text=True, encoding='utf-8'); self.assertIn('--root', r.stdout + r.stderr)

if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
