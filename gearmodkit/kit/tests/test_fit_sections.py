#!/usr/bin/env python3
"""A remote-cutoff (vari-mu) tube is two triode sections in parallel: one Koren card cannot follow it, two can (ordinary TRIODE cards, no new law)."""
import os, re, shutil, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools'))
import numpy as np
import dk_engine as dk
from fit_curve import koren_ia
FIT = os.path.join(KIT, 'tools', 'fit_curve.py')
A, B = (46.0, 1.10, 140.0, 130.0, 300.0), (11.0, 2.2, 54000.0, 25.0, 5.0)


def run(*a): return subprocess.run([sys.executable, '-I', FIT, *a], capture_output=True, text=True, timeout=200)


class Sections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(prefix='gmk_sec_'); cls.csv = os.path.join(cls.d, 'vm.csv'); cls.lib = os.path.join(cls.d, 'models.lib'); cls.pts = []
        for vg in (-.5, -1, -2, -3, -4, -5, -6, -8):
            for va in np.linspace(20, 130, 14):
                ia = float(koren_ia(A, vg, va) + koren_ia(B, vg, va))
                if 5e-4 < ia < 2.5e-2: cls.pts.append((vg, va, ia))
        with open(cls.csv, 'w') as f: f.write('# src=S1 page=1 method=table\nvg_v,va_v,ia_a\n' + ''.join('%g,%g,%g\n' % p for p in cls.pts))
        cls.one = run('triode', cls.csv, '--name', 'VM', '--src', 'S1'); cls.two = run('triode', cls.csv, '--name', 'VM', '--src', 'S1', '--sections', '2')
        with open(cls.lib, 'w') as f: f.write(cls.two.stdout)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.d, ignore_errors=True)

    def test_one_section_says_what_to_try(self):
        self.assertGreater(float(re.search(r'max_err=([\d.]+)%', self.one.stdout).group(1)), 10); self.assertIn('--sections 2', self.one.stdout)

    def test_two_sections_are_two_plain_cards(self):
        self.assertEqual(self.two.returncode, 0, self.two.stderr); self.assertNotIn('WARN', self.two.stdout)
        cards = dk.parse_models(self.lib); self.assertEqual({k: cards[k][0] for k in ('VM_A', 'VM_B')}, {'VM_A': 'triode', 'VM_B': 'triode'})
        p = [[cards[n][1][k] for k in ('MU', 'EX', 'KG1', 'KP', 'KVB')] for n in ('VM_A', 'VM_B')]
        for vg, va, ia in self.pts: self.assertAlmostEqual(float(koren_ia(p[0], vg, va) + koren_ia(p[1], vg, va)) / ia, 1, delta=.05)

    @unittest.skipUnless(shutil.which('ngspice') or shutil.which('ngspice_con'), 'ngspice not installed')
    def test_verify_takes_the_pair(self):
        ok = run('verify', self.lib, 'VM_A+VM_B', self.csv, '--kind', 'triode', '--out', os.path.join(self.d, 'e.txt')); self.assertEqual(ok.returncode, 0, ok.stdout[-600:] + ok.stderr)
        with open(os.path.join(self.d, 'e.txt')) as f: self.assertRegex(f.read(), r'# curve-check VM_A\+VM_B card sha256 [0-9a-f]{8}\+[0-9a-f]{8} csv ')
        self.assertEqual(run('verify', self.lib, 'VM_A', self.csv, '--kind', 'triode', '--out', '-').returncode, 1)
        self.assertNotEqual(run('verify', self.lib, 'VM_A+VM_B', self.csv, '--kind', 'diode', '--out', '-').returncode, 0)

    @unittest.skipUnless(shutil.which('ngspice') or shutil.which('ngspice_con'), 'ngspice not installed')
    def test_pair_runs_in_dk_and_spice(self):
        net, sm = os.path.join(self.d, 'a.net'), os.path.join(self.d, 'a.tsv')
        with open(net, 'w') as f: f.write('.section MAIN 1\nCI C 1u 1=IN 2=G\nRG R 470k 1=G 2=0V\nV1A TRIODE VM_A P=P G=G K=K\nV1B TRIODE VM_B P=P G=G K=K\nRP R 6.8k 1=BPLUS 2=P\nRK R 220 1=K 2=0V\nCO C 1u 1=P 2=OUT\nRL R 100k 1=OUT 2=0V\n')
        with open(sm, 'w') as f: f.write('IN\tIN\tx\tx\t0\nBPLUS\t-\tx\tx\t150\n')
        gmk = [sys.executable, '-I', os.path.join(KIT, 'tools', 'gmk.py')]; o = [net, '--models', self.lib, '--map', sm]
        a = subprocess.run([*gmk, 'dk', 'op', *o, '--in', 'IN', '--out', 'OUT'], capture_output=True, text=True).stdout; b = subprocess.run([*gmk, 'spice', 'op', *o], capture_output=True, text=True).stdout
        va, vb = float(re.search(r'^P,(\S+)', a, re.M).group(1)), float(re.search(r'v\(p\) = (\S+)', b).group(1)); self.assertAlmostEqual(va, vb, delta=.01); self.assertTrue(30 < va < 140, va)

    def test_parameter_at_its_limit_is_said(self):
        p = os.path.join(self.d, 'noise.csv'); r = np.random.default_rng(3)
        with open(p, 'w') as f: f.write('# src=S1 page=1 method=table\nvg_v,va_v,ia_a\n' + ''.join(f'{-1 - k % 5},{20 + 5 * k},{10 ** r.uniform(-4, -2):g}\n' for k in range(30)))
        self.assertRegex(run('triode', p, '--name', 'VM', '--src', 'S1', '--sections', '2').stdout, r'WARN .*at bound')

    def test_bad_option(self):
        r = run('triode', self.csv, '--name', 'VM', '--src', 'S1', '--sections', '5'); self.assertEqual(r.returncode, 2, r.stdout); self.assertIn('--sections', r.stderr)


@unittest.skipUnless(shutil.which('ngspice') or shutil.which('ngspice_con'), 'ngspice not installed')
class ZenerSections(unittest.TestCase):
    """A 5.1 V zener breaks down in two ways at once (tunnel, soft; avalanche, steep). Real curve: Motorola DO-35 sheet, models/curves/Z5V1_iz_vz.csv; one card is 78 % off."""
    def setUp(self): self.d = tempfile.mkdtemp(prefix='gmk_zsec_'); self.addCleanup(shutil.rmtree, self.d, True)

    def test_z5v1_curve(self):
        cur = os.path.join(KIT, 'models', 'curves', 'Z5V1_iz_vz.csv'); lib = os.path.join(self.d, 'm.lib'); one = run('zener', cur, '--name', 'Z', '--src', 'S1'); self.assertIn('--sections 2', one.stdout)
        two = run('zener', cur, '--name', 'Z', '--src', 'S1', '--sections', '2'); self.assertEqual(two.returncode, 0, two.stderr)
        with open(lib, 'w') as f: f.write(two.stdout)
        r = run('verify', lib, 'Z_A+Z_B', cur, '--kind', 'zener', '--max-err', '10', '--out', '-'); self.assertEqual(r.returncode, 0, r.stdout[-500:] + r.stderr)
        worst = float(re.search(r'max_rel_err = ([\d.]+)%', r.stdout).group(1)); self.assertLess(worst, 25)
        self.assertAlmostEqual(float(re.search(r'max_err=([\d.]+)%', two.stdout).group(1)), worst, delta=1.5, msg='the tag says what ngspice gives')
        net, sm = os.path.join(self.d, 'a.net'), os.path.join(self.d, 'a.tsv'); gmk = [sys.executable, '-I', os.path.join(KIT, 'tools', 'gmk.py')]
        with open(net, 'w') as f: f.write('.section MAIN 1\nR1 R 1k 1=VP 2=OUT\nD1A ZENER Z_A A=0V K=OUT\nD1B ZENER Z_B A=0V K=OUT\nR2 R 100k 1=IN 2=OUT\n')
        with open(sm, 'w') as f: f.write('IN\tIN\tx\tx\t0\nVP\t-\tx\tx\t10\n')
        a = subprocess.run([*gmk, 'dk', 'op', net, '--models', lib, '--map', sm, '--in', 'IN', '--out', 'OUT'], capture_output=True, text=True); b = subprocess.run([*gmk, 'spice', 'op', net, '--models', lib, '--map', sm], capture_output=True, text=True)
        va, vb = re.search(r'^OUT,(\S+)', a.stdout, re.M), re.search(r'v\(out\) = (\S+)', b.stdout); self.assertTrue(va and vb, a.stdout + a.stderr + b.stdout + b.stderr); self.assertAlmostEqual(float(va.group(1)), float(vb.group(1)), delta=.005); self.assertAlmostEqual(float(va.group(1)), 5.09, delta=.03)


if __name__ == '__main__': unittest.main(argv=[sys.argv[0]])
