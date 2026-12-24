#!/usr/bin/env python3
"""audit-diff says what it did not compare, and does not blame the circuit for a time step (blind audit 25/12, H4 and H7).
H4  a transistor on the signal path switched LAYER 1B off: 2.1 dB lost at 20 kHz through the junction capacitances ended in `=> PASS`.
H7  a symmetric diode clipper: H2 of ngspice moved by 20 dB with the time step alone, and the correct model FAILed; an ACCEPT approved by a person did not count.
Negative controls: a DK model that really is off (capacitors 10 % larger; one diode 10 % stronger = a true H2) still FAILs. Usage: test_audit_diff_truth.py [gmk.py]"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py'); LIB = os.path.join(KIT, 'models', 'audio_std.lib'); REF = os.path.join(KIT, '..', 'fixtures', 'handwritten_ref')
from gmk.core import ngspice_bin
needs_ng = unittest.skipUnless(ngspice_bin(), 'NOT RUN: ngspice not installed')
HIZ = ('.section MAIN 1\nRIN R 10k 1=IN 2=0V\nC1 C 47u 1=IN 2=A\nRS R 3k3 1=A 2=B\nR1 R 10k 1=VCC 2=B\nR2 R 3k3 1=B 2=0V\nQ1 NPN 2N3055 C=COL B=B E=E\n'
       'RE R 22 1=E 2=0V\nRC R 100 1=VCC 2=COL\nC2 C 470u 1=COL 2=OUT\nRL R 10k 1=OUT 2=0V\n')
SMALL = HIZ.replace('2N3055', '2N3904').replace('RS R 3k3', 'RS R 100')                                    # a small transistor from a low impedance: no tone lost
CLIP = ('.section MAIN 1\nCIN C 100n 1=IN 2=NP\nRB R 1M 1=NP 2=0V\nU1 TL072 TL072 1=VO 2=FB 3=NP 4=V- 8=V+\nRF R 100k 1=VO 2=FB\nRG R 1k8 1=FB 2=0V\n'
        'R3 R 4k7 1=VO 2=OUT\nD1 DIODE 1N4148 A=OUT K=0V\nD2 DIODE 1N4148 A=0V K=OUT\nRL R 100k 1=OUT 2=0V\n')


class Truth(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_adt_'); self.addCleanup(shutil.rmtree, self.td, True)
        self.put('m.tsv', 'VCC\t-\trail\tUNVERIFIED\t12\n'); self.put('pm.tsv', 'V+\t-\trail\tUNVERIFIED\t15\nV-\t-\trail\tUNVERIFIED\t-15\n')

    def put(self, name, text):
        p = os.path.join(self.td, name); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f: f.write(text)
        return p

    def diff(self, net, *a, map_='m.tsv', gmk=GMK):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', gmk, 'audit-diff', self.put('d.net', net), '--models', LIB, '--map', map_, '--gnd', '0V', '--in', 'IN', '--out', 'OUT', *a],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=self.td, timeout=900)
        self.assertNotIn('Traceback', r.stdout + r.stderr); return r.returncode, r.stdout

    def kit(self, rel, old, new):
        """-> gmk.py of a kit copy with one line of the DK side changed (negative control)"""
        k = os.path.join(self.td, 'kit'); shutil.copytree(os.path.join(KIT, 'tools'), os.path.join(k, 'tools'), ignore=shutil.ignore_patterns('__pycache__')); shutil.copy(os.path.join(KIT, 'VERSION'), k)
        p = os.path.join(k, 'tools', *rel.split('/'))
        with open(p, encoding='utf-8') as f: s = f.read()
        self.assertEqual(s.count(old), 1, old)
        with open(p, 'w', encoding='utf-8') as f: f.write(s.replace(old, new))
        return os.path.join(k, 'tools', 'gmk.py')

    def layer1b(self, o): return o.split('=== LAYER 1B')[1].split('=== LAYER 1C')[0]

    # ---- H4
    @needs_ng
    def test_tone_lost_in_the_junction_capacitances_is_a_model_gap(self):
        rc, o = self.diff(HIZ, '--levels', '-20'); b = self.layer1b(o)
        self.assertNotIn('SKIPPED', b); self.assertEqual(rc, 1, o[-1500:]); self.assertRegex(o, r'(?m)^=> MODEL GAP audit-diff: solver PASS; the full cards differ at FR 20000 Hz: gain 2\.\d+ dB')
        self.assertRegex(o, r'2N3055: .*CJ')

    @needs_ng
    def test_a_transistor_that_loses_no_tone_passes_and_the_response_was_compared(self):
        rc, o = self.diff(SMALL, '--levels', '-20'); b = self.layer1b(o)
        self.assertEqual(rc, 0, o[-1500:]); self.assertNotIn('SKIPPED', b); self.assertRegex(b, r'max \|dB_diff\| = 0\.00\d+ dB .*solver'); self.assertRegex(b, r'model'); self.assertEqual(o.strip().splitlines()[-1], '=> PASS audit-diff')

    @needs_ng
    def test_control_a_wrong_dk_response_fails_in_layer_1b(self):
        net = SMALL + 'C3 C 100n 1=OUT 2=0V\n'
        rc, o = self.diff(net, '--levels', '-20'); self.assertEqual(rc, 0, o[-1500:])
        rc, o = self.diff(net, '--levels', '-20', gmk=self.kit('gmk/audit.py', "2j * math.pi * f * m['Cd']", "1.1 * 2j * math.pi * f * m['Cd']"))
        self.assertEqual(rc, 1, o[-1500:]); self.assertRegex(self.layer1b(o), r'solver +FAIL'); self.assertIn('=> FAIL audit-diff', o)

    @needs_ng
    def test_correct_circuits_are_not_failed_by_the_new_layer(self):
        """three clean circuits that the first version of the fix called FAIL (review of 25/12)"""
        ota = '.section MAIN 1\nR1 R 10k 1=IN 2=IP\nR2 R 220 1=IP 2=0V\nR3 R 220 1=IM 2=0V\nR4 R 30k 1=V+ 2=AB\nU1 OTA LM13700 IP=IP IM=IM IABC=AB OUT=OUT VEE=V- GND=0V\nRL R 10k 1=OUT 2=0V\nC1 C 1n 1=OUT 2=0V\n'      # ngspice stopped its operating point 0.08 dB early
        opto = '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 100k 1=OUT 2=0V\nR3 R 1k 1=V+ 2=L\nR4 R 1k 1=OUT 2=L\nU1 OPTO VTL5C3 CP=L CN=0V A=OUT B=0V\n'      # the signal moves the LED: below 100 Hz the cell follows it
        classb = '.section MAIN 1\nQ1 NPN 2N3904 C=V+ B=IN E=OUT\nQ2 PNP 2N3906 C=V- B=IN E=OUT\nRL R 1k 1=OUT 2=0V\n'      # shut at its operating point: -170 dB, no response to compare
        for name, net, say in (('ota', ota, 'dB_diff'), ('opto', opto, 'dB_diff'), ('class B', classb, 'NOT JUDGED')):
            with self.subTest(name):
                b = self.layer1b(self.diff(net, '--levels', '0', map_='pm.tsv')[1]); self.assertNotRegex(b, 'solver +FAIL'); self.assertNotIn('SKIPPED', b); self.assertRegex(b, say + r'.*solver')

    # ---- H7
    @needs_ng
    def test_symmetric_clipper_is_not_failed_for_the_time_step(self):
        rc, o = self.diff(CLIP, '--levels', '10', '--per', '40', '--ana', '10', map_='pm.tsv')
        self.assertRegex(o, r'(?m)^ +\+10\.0 .*solver +FAIL|time step', 'the case must show the noise, else it tests nothing\n' + o); self.assertRegex(o, r'time step'); self.assertEqual(rc, 0, o[-2500:]); self.assertIn('=> PASS audit-diff', o)

    @needs_ng
    def test_control_a_true_h2_still_fails(self):
        """DK side: D1 20 % weaker, D2 20 % stronger. The gain stays, a real even harmonic appears that no time step moves: the step check runs and does not excuse it."""
        g = self.kit('gmk/dk/setup.py', "pp = dict(dk.DIODE_DEF); pp.update({q: p[q] for q in dk.DIODE_KEYS if q in p})", "pp = dict(dk.DIODE_DEF); pp.update({q: p[q] for q in dk.DIODE_KEYS if q in p}); pp['IS'] *= {'D1': 1 / 1.2, 'D2': 1.2}.get(ref, 1)")
        a = ['--levels', '-36', '--per', '40', '--ana', '10']; rc, o = self.diff(CLIP, *a, map_='pm.tsv'); self.assertEqual(rc, 0, o[-2500:])
        rc, o = self.diff(CLIP, *a, map_='pm.tsv', gmk=g); self.assertEqual(rc, 1, o[-2500:]); self.assertIn('=> FAIL audit-diff', o); self.assertRegex(o, r'(?m)^ +-36\.0 +\S+ +\S+ +0\.0[0-4]\d+ +\S+ +solver +FAIL')

    def test_step_noise_rule(self):
        """harmonics (dBc) at two steps, halved: the difference is numerical only when it is no larger than what each side still moves."""
        from gmk.audit import step_noise
        for name, dk, sp, tol, ok in (
                ('both creep to the same number', ([-81.0], [-77.75]), ([-82.7], [-75.97]), 0.2, True),
                ('ngspice noise, dk has none', ([-148.0], [-148.0]), ([-58.0], [-64.8]), 0.2, True),
                ('true H2 in ngspice only', ([-148.0], [-148.0]), ([-60.3], [-60.0]), 0.2, False),
                ('true H2 in dk only', ([-45.0], [-45.0]), ([-60.0], [-75.0]), 0.2, False),
                ('noise above -60 dBc decides nothing', ([-148.0], [-148.0]), ([-40.0], [-52.0]), 0.2, False),
                ('H3 off by 0.5 dB, nothing moves', ([-9.6], [-9.6]), ([-10.1], [-10.1]), 0.2, False),
                ('one of six is real', ([-148.0, -20.0], [-148.0, -20.0]), ([-58.0, -21.0], [-64.8, -21.0]), 0.2, False),
                ('under -90 dBc on both sides: not judged', ([-120.0], [-120.0]), ([-95.0], [-95.0]), 0.2, True)):
            with self.subTest(name): self.assertEqual(step_noise(*dk, *sp, tol)[0], ok)

    # ---- the release gate
    def release(self, body, accept=None):
        P = os.path.join(self.td, 'P'); shutil.rmtree(P, True); shutil.copytree(REF, P); f = self.put('P/tests/audit_diff.txt', body); sha = hashlib.sha256(body.encode()).hexdigest(); ex = []
        p = os.path.join(P, 'DECISIONS.md')
        with open(p, encoding='utf-8') as fh: s = fh.read()
        add = ', `tests/audit_diff.txt`.'
        if accept: add += f'\n- ACCEPT tests/audit_diff.txt sha256={accept if accept is not True else sha[:8]}: even harmonics of a symmetric circuit, checked by hand'; ex = ['--approvals', self.put('APPROVALS.tsv', f'tests/audit_diff.txt\t{sha}\n')]
        with open(p, 'w', encoding='utf-8') as fh: fh.write(re.sub(r'\.\s*\Z', add + '\n', s))
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'check', '--root', P, '--release', *ex], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=100)
        return r.returncode, '\n'.join(l for l in r.stdout.splitlines() if l.startswith('release') and 'audit_diff' in l)

    TAB = 'LAYER 1A\n=== LAYER 1B: FR ===\n{0}\nLAYER 1C dGain\n\n=> {1}\n'
    def test_gate_reads_what_was_not_compared(self):
        self.assertEqual(self.release(self.TAB.format('max |dB_diff| = 0.00001 dB  solver', 'PASS audit-diff'))[1], '')
        self.assertIn('FR not compared', self.release(self.TAB.format('SKIPPED: linear ac cannot reach --out', 'PASS audit-diff (FR not compared: linear ac cannot reach --out)'))[1])

    def test_gate_takes_an_approved_accept_and_no_other(self):
        b = self.TAB.format('max |dB_diff| = 0.00001 dB  solver', 'FAIL audit-diff (1 row(s) above tolerance)')
        self.assertIn('FAIL audit-diff', self.release(b)[1]); self.assertEqual(self.release(b, True)[1], ''); self.assertIn('FAIL audit-diff', self.release(b, 'deadbeef')[1])


if __name__ == '__main__': unittest.main(argv=sys.argv[:1], warnings='ignore')
