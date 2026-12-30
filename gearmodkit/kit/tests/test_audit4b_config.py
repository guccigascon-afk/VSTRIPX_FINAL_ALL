"""audit-4b --config "A=SET;B=SET" --f 30,1000,5000 --neg (exam row 26): every switch position and frequency of a `dk bridge` product in one command and one
evidence file that `check --release` reads as it is; the controls of each config are read from the product, never typed; one negative control inside."""
import os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.join(os.path.dirname(HERE), 'tools'); GMK = os.path.join(TOOLS, 'gmk.py'); ROOT = os.path.dirname(os.path.dirname(HERE))
LIB = os.path.join(os.path.dirname(HERE), 'models', 'audio_std.lib')
sys.path.insert(0, TOOLS)
needs_cpp = unittest.skipUnless(any(map(shutil.which, ('g++', 'clang++', 'cl'))), 'no C++ compiler: the product cannot be built, audit-4b --config is NOT tested')
NET = '.section MAIN 1\nP1 POT 10k HI=IN W=W LO=0V\nR1 R 4k7 1=W 2=OUT\nSW1 SWITCH - C=OUT HI=DN LO=-\nD1 D 1N4148 A=DN K=0V\nD2 D 1N4148 A=0V K=DN\nRL R 100k 1=OUT 2=0V\n'
CFG = 'CLEAN=SW1=LO;CLIP=SW1=HI,P1=0.5'      # the pot differs too: P1=1 (from --set) in CLEAN, 0.5 in CLIP


@needs_cpp
class Suite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory(prefix='gmk_a4cfg_'); cls.addClassCleanup(cls.t.cleanup); cls.d = cls.t.name
        with open(os.path.join(cls.d, 'x.net'), 'w', encoding='utf-8') as f: f.write(NET)
        with open(os.path.join(cls.d, 'DECISIONS.md'), 'w', encoding='utf-8') as f: f.write('# X\n\n## Gate\n- net: x.net\n- dsp_src: dsp/source/*\n')
        shutil.copytree(os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4'), os.path.join(cls.d, 'dsp'))
        r = cls.gmk('dk', 'bridge', *cls.NL, '--config', CFG, '--set', 'P1=1', '--outdir', 'dsp', '--name', 'x', '--os', '4'); assert r.returncode == 0, r.stdout + r.stderr

    NL = ('x.net', '--models', LIB, '--gnd', '0V', '--in', 'IN', '--out', 'OUT')

    @classmethod
    def gmk(cls, *a): return subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], cwd=cls.d, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=900)

    def audit(self, *a):
        r = self.gmk('audit-4b', *self.NL, '--dsp', 'dsp', '--sec', '0.1', '--allow-quiet', *a); self.assertNotIn('Traceback', r.stderr); return r.returncode, r.stdout, r.stderr

    def gate(self, body):
        """What the release gate of today says about this evidence file: (level blocks, frequencies, problems)."""
        from gmk.core import dsp_stamp_line, parse_dsp_stamp
        from gmk.gate import _bridge_gate, _validate_audit4b, release_verdict_bad
        stamp = parse_dsp_stamp(dsp_stamp_line(self.d)); self.assertTrue(stamp)
        p = os.path.join(self.d, 'evidence', 'audit4b.txt'); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f: f.write(body)
        m = re.search(r'netlist\s+\S+\s+sha256\s+([0-9a-f]{8})', '\n'.join(body.splitlines()[:5]))
        bad = _validate_audit4b(body, 'audit4b.txt', root=self.d) + release_verdict_bad(p, '') + [x for x in _bridge_gate(self.d, m and m.group(1), stamp)[1] if 'audit-4b' in x]
        return len(re.findall(r'(?m)^===\s*4B\s+vs\s+4A\s+ORACLE\b', body)), sorted(set(re.findall(r', ([0-9.]+) Hz @ -?[0-9.]+ dBu, Oracle', body))), bad

    def test_every_config_and_frequency_in_one_file(self):
        rc, out, err = self.audit('--config', CFG, '--set', 'P1=1', '--levels', '-40,-30,-20', '--f', '1000,5000', '--neg')
        self.assertEqual(rc, 0, out + err); self.assertEqual(self.gate(out), (12, ['1000', '5000'], []))
        self.assertEqual(out.count('# cmd:'), 1); self.assertRegex(out.splitlines()[0], r'^# cmd: .*--config .*--neg')
        self.assertEqual(re.findall(r'(?m)^--- config (\S+), (\d+) Hz', out), [('CLEAN', '1000'), ('CLEAN', '5000'), ('CLIP', '1000'), ('CLIP', '5000')])
        ctl = re.findall(r"controls \{.*?'pot_P1': ([\d.]+), 'config': ([\d.]+)\}", out); self.assertEqual([tuple(map(float, x)) for x in ctl], [(1, 0), (1, 0), (0.5, 1), (0.5, 1)], out)
        self.assertRegex(out, r'(?m)^# diag negative control: .*rejected'); self.assertRegex(out.splitlines()[-1], r'^=> PASS audit-4b: 2 config\(s\) x 2 frequencies x 3 level\(s\)')
        self.assertEqual(len(re.findall(r'(?m)^# took \d+ s$', out)), 1, 'the time of the whole run, once: freeze reads it')

    def test_other_switches_than_the_product_are_refused(self):
        """C2: a config named like one of the product but with other switches: at -40 dBu the diodes do not conduct, so both circuits measure alike and it ended in PASS. Pots are not compared: they are controls."""
        for a in (('--config', 'CLEAN=SW1=HI,P1=1;CLIP=SW1=HI,P1=0.5'), ('--set', 'SW1=HI,P1=1'), ('--config', 'CLEAN=P1=1')):      # by --config; the plain form, config 0 = CLEAN; SW1 left out = MID, not LO
            rc, out, err = self.audit(*a, '--level', '-40'); self.assertNotEqual(rc, 0, out); self.assertEqual(len(err.strip().splitlines()), 1, err)
            self.assertRegex(err, r'^FAIL audit-4b: config CLEAN: SW1 is (HI|MID) here and LO in the product'); self.assertNotIn('=> PASS', out)
        rc, out, err = self.audit('--config', 'CLIP=P1=0.7,SW1=HI', '--level', '-40'); self.assertEqual(rc, 0, 'control: same switches, another order and another pot position\n' + out + err)

    def test_a_wrong_config_is_named(self):
        h = os.path.join(self.d, 'dsp', 'source', 'x_dk.h')
        with open(h, encoding='utf-8') as f: s = f.read()
        self.assertEqual(s.count('// CLEAN: --set SW1=LO'), 1)      # the header names other switches than it was built with: only the measurement can see it
        def _restore_h():
            with open(h, 'w', encoding='utf-8') as f: f.write(s)
        self.addCleanup(_restore_h)
        with open(h, 'w', encoding='utf-8') as f: f.write(s.replace('// CLEAN: --set SW1=LO', '// CLEAN: --set SW1=HI'))
        rc, out, err = self.audit('--config', 'CLEAN=SW1=HI,P1=1;CLIP=SW1=HI,P1=0.5', '--level', '0', '--f', '1000')      # the product has SW1=LO in CLEAN
        self.assertEqual(rc, 1, out + err); self.assertRegex(err, r'(?m)^FAIL audit-4b: .*CLEAN 1000 Hz'); self.assertNotRegex(err, r'CLIP 1000 Hz')
        self.assertNotIn('=> PASS audit-4b', out); self.assertTrue(self.gate(out)[2], 'the gate must refuse it')

    def test_a_config_left_out_is_reported(self):
        rc, out, err = self.audit('--config', 'CLIP=SW1=HI,P1=0.5', '--level', '-30')
        self.assertEqual(rc, 0, out + err); self.assertIn("'config': 1", out); self.assertRegex(out.splitlines()[-1], r'^=> PASS audit-4b.*NOT IN THIS EVIDENCE: config CLEAN$')
        for a, left in ((('--set', 'SW1=LO,P1=1', '--f', '1000,5000'), 'CLIP'), (('--set', 'SW1=HI,P1=0.5', '--params', 'config=1,pot_P1=0.5', '--neg'), 'CLEAN')):      # C1: several --f or --neg without --config
            rc, out, err = self.audit(*a, '--level', '-30'); self.assertEqual(rc, 0, out + err); self.assertRegex(out.splitlines()[-1], rf'^=> PASS audit-4b.*NOT IN THIS EVIDENCE: config {left}$')
        rc, out, err = self.audit('--set', 'SW1=LO,P1=1', '--f', '1000,5000', '--level', '-30', '--json'); self.assertRegex(out.splitlines()[-2], r'^WARN configs: .*not in this evidence: CLIP')      # the last line is the JSON
        rc, out, err = self.audit('--set', 'SW1=LO,P1=1', '--params', 'config=7', '--level', '-30'); self.assertNotEqual(rc, 0); self.assertRegex(err, r'^FAIL .*config')
        rc, out, err = self.audit('--set', 'SW1=HI,P1=0.5', '--params', 'config=1,pot_P1=0.5', '--level', '-30')            # one config by hand, as before
        self.assertEqual(rc, 0, out + err); self.assertRegex(out.splitlines()[-1], r'^WARN configs: .*CLEAN'); self.assertRegex(out, r'(?m)^# took \d+ s$'); bad = [x for x in self.gate(out)[2] if 'frequency' not in x]
        self.assertEqual(len(bad), 1, bad); self.assertIn('for config CLEAN of the product', bad[0], 'the file is no failing file; the gate names the config that has none')

    def test_bad_input_is_one_line(self):
        for a, want in ((['--config', 'LOUD=SW1=LO,P1=1'], 'LOUD'), (['--config', CFG, '--set', 'P1=1', '--params', 'config=1'], '--params'), (['--config', CFG], 'P1'),
                        (['--f', '1000,abc', '--set', 'P1=1'], '--f')):
            rc, out, err = self.audit(*a); self.assertNotEqual(rc, 0); self.assertRegex(err.splitlines()[-1], r'^FAIL'); self.assertIn(want, err); self.assertEqual(len(err.strip().splitlines()), 1, err)
        r = self.gmk('audit-4b', *self.NL, '--config', CFG, '--product', 'a.wav'); self.assertNotEqual(r.returncode, 0); self.assertRegex(r.stderr, r'^FAIL .*--dsp')

    def test_a_blind_check_is_a_failure(self):
        """A negative control that comes back as PASS (or dies for another reason) must fail the whole run."""
        import contextlib, io
        import gmk.audit as au
        from gmk.gate import release_verdict_bad
        for rc_, text in ((0, '=> BỎ QUA\n'), (1, '')):
            real = lambda cmd, **k: subprocess.CompletedProcess(cmd, *((rc_, text, 'ValueError: x') if '"output":1' in ''.join(cmd) else (0, '=== 4B vs 4A ORACLE (x) ===\n=> BỎ QUA\n', '')))
            o, e = io.StringIO(), io.StringIO()
            with mock.patch.object(au, 'run_cmd', side_effect=real), contextlib.redirect_stdout(o), contextlib.redirect_stderr(e), self.assertRaises(SystemExit) as c:
                au.cmd_audit_4b([os.path.join(self.d, 'x.net'), *self.NL[1:], '--dsp', os.path.join(self.d, 'dsp'), '--config', CFG, '--set', 'P1=1', '--neg'])
            self.assertNotIn(c.exception.code, (0, None)); self.assertIn('negative control', str(c.exception.code)); self.assertNotIn('=> PASS audit-4b', o.getvalue())
            p = os.path.join(self.d, 'neg.txt')
            with open(p, 'w', encoding='utf-8') as f: f.write(re.sub(r'(?m)^# dsp .*\n', '', o.getvalue()))      # C3: the evidence file itself must say so: `# diag` lines are not read by the release gate
            self.assertRegex(' '.join(release_verdict_bad(p, '')), r'=> SỬA negative control', o.getvalue())

    def test_a_control_beside_a_failing_baseline_proves_nothing(self):
        import contextlib, io
        import gmk.audit as au
        real = lambda cmd, **k: subprocess.CompletedProcess(cmd, 1, '=== 4B vs 4A ORACLE (x) ===\n=> SỬA\n', '')
        o = io.StringIO()
        with mock.patch.object(au, 'run_cmd', side_effect=real), contextlib.redirect_stdout(o), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as c:
            au.cmd_audit_4b([os.path.join(self.d, 'x.net'), *self.NL[1:], '--dsp', os.path.join(self.d, 'dsp'), '--config', CFG, '--set', 'P1=1', '--neg'])
        self.assertRegex(o.getvalue(), r'(?m)^# diag negative control: .*not conclusive'); self.assertNotIn('rejected, as it must be', o.getvalue()); self.assertNotIn('negative control', str(c.exception.code))


class Rheostat(unittest.TestCase):
    def test_a_rheostat_is_a_knob_like_a_pot(self):
        """C4: RH1 set in A only: the Oracle of B took 0.5, the product keeps the default of A, and the audit failed a right product. A trimmer is a factory setting: not asked for."""
        import contextlib, io
        import gmk.audit as au
        with tempfile.TemporaryDirectory() as t:
            j = lambda *x: os.path.join(t, *x); os.makedirs(j('dsp', 'source')); seen = []
            with open(j('r.net'), 'w') as f: f.write('.section MAIN 1\nRH1 RHEOSTAT 10k 1=IN 2=OUT\nTR1 TRIMMER 10k 1=OUT 2=0V\nSW1 SWITCH - C=OUT HI=X LO=-\nR1 R 1k 1=X 2=0V\n')
            with open(j('dsp', 'source', 'Params.h'), 'w') as f: f.write('// GMK dk bridge\nconstexpr const char* kId[]={"drive","output","pot_RH1","config"};\nconstexpr const char* kConfigNames[]={"A","B"};\n')
            with open(j('dsp', 'source', 'r_dk.h'), 'w') as f: f.write('// A: --set SW1=LO,RH1=0.2 | M 1\n// B: --set SW1=HI | M 1\n')
            def run(*a):
                e = io.StringIO()
                with mock.patch.object(au, 'run_cmd', side_effect=lambda cmd, **k: seen.append(cmd) or subprocess.CompletedProcess(cmd, 0, '', '')), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(e):
                    try: au.cmd_audit_4b([j('r.net'), '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--dsp', j('dsp'), *a]); return 0, e.getvalue()
                    except SystemExit as x: return x.code, e.getvalue() + str(x.code)
            rc, e = run('--config', 'A=SW1=LO,RH1=0.2;B=SW1=HI'); self.assertNotEqual(rc, 0); self.assertRegex(e, r'FAIL --config B: .*RH1 not set'); self.assertEqual(seen, [])
            rc, e = run('--set', 'SW1=LO', '--params', 'config=0'); self.assertNotEqual(rc, 0); self.assertRegex(e, r'FAIL audit-4b: .*RH1 not in --set')
            rc, e = run('--config', 'A=SW1=LO,RH1=0.2;B=SW1=HI,RH1=0.7'); self.assertEqual(rc, 0, e); self.assertEqual(['"pot_RH1":0.7' in ' '.join(c) for c in seen], [False, True])


class Help(unittest.TestCase):
    def test_help_names_the_flags(self):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'audit-4b', '--help'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        self.assertEqual(r.returncode, 0)
        for w in ('--config', '--neg', '--f 30,1000,5000'): self.assertIn(w, r.stdout)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
