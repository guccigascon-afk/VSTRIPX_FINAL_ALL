#!/usr/bin/env python3
"""`gmk freeze` (exam row 28): a red `check --release` ends it at once with all it said (--all goes on, as before); before the long part it lists what it re-runs and how long each took last time.
The processes are canned: only the order, the text and the time limits of freeze are under test. Usage: test_freeze_stop.py <gmk.py>"""
import contextlib, gc, io, os, re, shutil, subprocess, sys, tempfile, unittest, warnings
from unittest import mock
GMK = os.path.abspath(sys.argv[1]); sys.path.insert(0, os.path.dirname(GMK))
from gmk import freeze
from gmk.core import dsp_stamp_line, read_text
from gmk.gate.wrapper_gate import torture_sha

def put(f, text, mode='w', enc='utf-8'):
    with open(f, mode, encoding=enc) as fh: fh.write(text)

BODY = ('# cmd: python3 -I kit/tools/gmk.py audit-4b netlist/x.net --in IN --out OUT --dsp dsp\n@STAMP@\n=== 4B vs 4A ORACLE (48000 samples @ 48000 Hz, 1000 Hz @ 0 dBu, Oracle 8x) ===\nNull (B-A re A rms)            -80.0 dB  PASS (ngưỡng -60)\n'
        'Gain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  BỎ QUA\nH3   -90.0 /   -90.0 dBc  BỎ QUA\n@TOOK@=> BỎ QUA\n')
RED = 'kit         0.16 MANIFEST ok\nnetlist     R1 x.net abcd1234\nrelease     FAIL no evidence file for CPU table: cite cpu*.txt\nsearch_log  8 row(s): PASS\nbằng chứng  tests/audit4b_a.txt  => BỎ QUA\n=> FAIL (1)\n'

class Stop(unittest.TestCase):
    def freeze(self, *flags, check=None, took=('', '')):
        """-> (exit code, text, [(command, time limit, text printed before it)] of the re-runs)"""
        with tempfile.TemporaryDirectory() as d:
            w = lambda p, t: (os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True), put(os.path.join(d, p), t))
            w('dsp/x.h', '// dsp\n'); w('DECISIONS.md', '# T\n\n## Gate\n- dsp: dsp/x.h\n- dsp_src: dsp/x.h\n\n## Block\n### Block 1 — PASS\n- tests/audit4b_a.txt tests/audit4b_b.txt\n'); st = dsp_stamp_line(d); bodies = []
            for n, t in zip('ab', took): bodies.append(BODY.replace('@STAMP@', st).replace('@TOOK@', t)); w(f'tests/audit4b_{n}.txt', bodies[-1])
            runs, buf = [], io.StringIO()
            def fake(cmd, **k):
                if 'check' in cmd: return subprocess.CompletedProcess(cmd, *(check or (0, 'bằng chứng  tests/audit4b_a.txt\nbằng chứng  tests/audit4b_b.txt\n=> PASS\n', '')))
                runs.append((cmd, k['timeout'], buf.getvalue())); return subprocess.CompletedProcess(cmd, 0, bodies[0], '')
            with mock.patch.object(freeze.subprocess, 'run', side_effect=fake), contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as c: freeze.cmd_freeze(['--root', d, *flags])
            return c.exception.code, buf.getvalue(), runs

    def test_red_check_stops(self):
        rc, o, runs = self.freeze(check=(1, RED, '')); self.assertEqual((rc, runs), (1, []))
        self.assertIn('no evidence file for CPU table', o); self.assertRegex(o, r'(?m)^=> NOT FROZEN'); self.assertIn('check --release does not pass', o); self.assertIn('--all', o)
    def test_pending_accept_stops_and_says_why(self):
        rc, o, runs = self.freeze(check=(2, 'ACCEPT      ACCEPT tests/audit4b_a.txt sha256=12345678: x\n=> PASS (1 ACCEPT CHƯA duyệt)\n', '')); self.assertEqual((rc, runs), (1, [])); self.assertIn('ACCEPT CHƯA duyệt', o); self.assertIn('ACCEPT tests/audit4b_a.txt', o)
    def test_decisions_names_the_ledger(self):
        """`--decisions F` goes to `check` and is the ledger freeze itself reads; without a value: one FAIL line"""
        with tempfile.TemporaryDirectory() as d:
            for n in 'AX': put(os.path.join(d, f'DECISIONS_{n}.md'), f'## Gate\n- board: B{n}\n')
            cp = subprocess.CompletedProcess([], 0, '=> PASS\n', '')
            with mock.patch.object(freeze.subprocess, 'run', return_value=cp) as run, mock.patch.object(freeze, '_is_partitioned_dsp', return_value=False) as part, contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                freeze.cmd_freeze(['--root', d, '--decisions', 'DECISIONS_X.md'])
            cmd = run.call_args_list[0].args[0]; self.assertIn('--decisions', cmd); self.assertEqual(cmd[cmd.index('--decisions') + 1], 'DECISIONS_X.md'); self.assertEqual(part.call_args.args[1].get('board'), ['BX'])
            r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'check', '--root', d, '--decisions=DECISIONS_NONE.md'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60); self.assertIn('DECISIONS_NONE.md', r.stdout + r.stderr, '`=` is read, not dropped')
            with mock.patch.object(freeze.subprocess, 'run', return_value=cp) as run, mock.patch.object(freeze, '_is_partitioned_dsp', return_value=False) as part, contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit): freeze.cmd_freeze(['--root', d, '--decisions=DECISIONS_X.md'])
            self.assertEqual(part.call_args.args[1].get('board'), ['BX'], 'the = form names the ledger too')
            for cmd, tail in [(c, t) for c in ('freeze', 'check') for t in (['--decisions'], ['--decisions', '--all'], ['--decisions', ''], ['--decisions='])]:
                r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, cmd, '--root', d, *tail], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
                self.assertEqual(r.returncode, 1); self.assertIn('FAIL --decisions needs an argument', r.stderr); self.assertNotIn('Traceback', r.stderr)
    def test_check_that_died_shows_its_error(self):
        rc, o, runs = self.freeze(check=(1, '', 'Traceback\nValueError: died-here\n')); self.assertEqual((rc, runs), (1, [])); self.assertIn('died-here', o); self.assertRegex(o, r'(?m)^=> NOT FROZEN')
    def test_every_line_of_the_check_is_shown(self):
        """a line of `check` that blocks but holds no FAIL: a tool that died, an AMBIGUOUS part, a header that is no UTF-8"""
        lines = ("sync        FileNotFoundError: [Errno 2] No such file or directory: 'dsp/x.h'", "sync        AMBIGUOUS R7 in 2 sections", "sync        UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9 in position 900: invalid continuation byte", 'search_log  8 row(s): PASS')
        rc, o, runs = self.freeze(check=(1, '\n'.join(lines) + '\n=> FAIL (3)\n', 'warn-on-stderr\n')); self.assertEqual((rc, runs), (1, []))
        for l in (*lines, 'warn-on-stderr'): self.assertEqual(o.count(l), 1, l)
    def test_a_header_that_is_gone_or_no_utf8(self):
        """the same with the real `check` on the reference project"""
        ref = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(GMK))), 'fixtures', 'handwritten_ref')
        for name, change, want in (('gone', os.remove, 'FileNotFoundError'), ('no UTF-8', lambda f: put(f, '\n// caf\u00e9\n', 'a', 'latin-1'), 'decode')):
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                P = os.path.join(d, 'P'); shutil.copytree(ref, P); m = re.search(r'^- dsp: ([^\s+@]+)', read_text(os.path.join(P, 'DECISIONS.md')), re.M); change(os.path.join(P, m.group(1)))
                run = lambda *a: subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
                c, f = run('check', '--root', P, '--release'), run('freeze', '--root', P); self.assertEqual((c.returncode, f.returncode), (1, 1)); self.assertIn(want, c.stdout)
                self.assertEqual([l for l in c.stdout.splitlines() if l.strip() and l not in f.stdout], [])
    def test_all_goes_on(self):
        rc, o, runs = self.freeze('--all', check=(1, RED, '')); self.assertEqual((rc, len(runs)), (1, 1)); self.assertIn('MATCH', o); self.assertRegex(o, r'(?m)^=> NOT FROZEN')
    def test_list_and_times_come_first(self):
        rc, o, runs = self.freeze(took=('# took 412 s\n', '')); self.assertEqual((rc, len(runs)), (0, 2), o); before = runs[0][2]
        self.assertRegex(before, r'(?m)^freeze: re-runs 2 evidence file\(s\), 412 s last time \+ 1 with no time in it'); self.assertRegex(before, r'(?m)^ +tests/audit4b_a\.txt +412 s$'); self.assertRegex(before, r'(?m)^ +tests/audit4b_b\.txt +\?'); self.assertNotIn('MATCH', before)
    def test_limit_follows_the_last_time(self):
        self.assertEqual([r[1] for r in self.freeze(took=('# took 1145 s\n', '# took 5 s\n'))[2]], [3435.0, 900.0]); self.assertEqual([r[1] for r in self.freeze('--timeout', '7', took=('# took 1145 s\n', ''))[2]], [7.0, 7.0])

    def test_new_words_for_the_same_check_sync_verdict(self):
        """verify-cpp evidence written before check_sync said `no hand-written constant ...` holds the same PASS: no drift (fixtures/handwritten_ref was NOT FROZEN because of it)"""
        old = 'check_sync  : PASS (PASS 0 constants checked, 0 shadow, 0 mismatch, 22 lines skipped (gmk:off))\nMAIN : null -191.19 dB'; new = 'check_sync  : PASS (PASS no hand-written constant (made by dk emit: netlist, models and map sha256 checked), 0 shadow, 0 mismatch, 22 lines skipped (gmk:off))\nMAIN : null -191.19 dB'
        self.assertEqual(freeze.compare(old, new), ([], 2)); self.assertEqual(len(freeze.compare(old, new.replace(': PASS (PASS', ': FAIL (FAIL'))[0]), 1); self.assertEqual(len(freeze.compare(old, 'MAIN : null -191.19 dB')[0]), 1)
    def test_no_file_is_left_open(self):
        with warnings.catch_warnings(record=True) as seen:
            warnings.simplefilter('always', ResourceWarning); self.freeze('--all', took=('# took 5 s\n', '')); OsPick().freeze([('os_pick_A.txt', 4, 9, 'abcd1234', '')]); gc.collect()
        self.assertEqual(sorted({f'{os.path.basename(w.filename)}:{w.lineno}' for w in seen if issubclass(w.category, ResourceWarning) and os.path.basename(w.filename) != 'check_sync.py'}), [])

class OsPick(unittest.TestCase):
    """one os-pick file per setting: the one that chose the heaviest OS (the product has it) is measured again, not simply the newest"""
    def freeze(self, picks, tell='=> os-pick: use --os {os}\n', ledger=''):
        """picks = [(name, OS, seconds or None, netlist sha, extra lines)], oldest first -> (exit code, text, [names re-run])"""
        with tempfile.TemporaryDirectory() as d:
            w = lambda p, t: (os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True), put(os.path.join(d, p), t))
            w('dsp/source/CompModel.h', '#define GMK_DK_BRIDGE 1\n'); w('netlist/x.net', 'R1 R 1k 1=A 2=B\n'); w('DECISIONS.md', '# T\n\n## Netlist (nguồn duy nhất)\n| R1 | netlist/x.net | abcd1234 |\n\n## Gate\n- dsp_src: dsp/source/*\n' + ledger + '\n## Block\n### Block 1 — PASS\n- evidence/audit4b_a.txt\n')
            a4 = BODY.replace('@STAMP@', dsp_stamp_line(d)).replace('@TOOK@', ''); w('evidence/audit4b_a.txt', a4)
            for i, (nm, o_, s, sha_, more) in enumerate(picks):
                w(f'evidence/{nm}', f'# cmd: python3 -I kit/tools/gmk.py os-pick netlist/x.net --in IN --out OUT --set {nm}\n# gmk 1 os-pick | netlist netlist/x.net sha256 {sha_}\n{more}=> os-pick: use --os {o_} in dk bridge\n' + (f'# took {s} s\n' if s is not None else '')); os.utime(os.path.join(d, 'evidence', nm), (1e9 + i, 1e9 + i))
            runs, buf = [], io.StringIO()
            def fake(cmd, **k):
                if 'check' in cmd: return subprocess.CompletedProcess(cmd, 0, 'bằng chứng  evidence/audit4b_a.txt\n=> PASS\n', '')
                if 'os-pick' not in cmd: return subprocess.CompletedProcess(cmd, 0, a4, '')
                runs.append(cmd[cmd.index('--set') + 1]); return subprocess.CompletedProcess(cmd, 0, tell.format(os=cmd[cmd.index('--os-list') + 1]), '')
            with mock.patch.object(freeze.subprocess, 'run', side_effect=fake), contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as c: freeze.cmd_freeze(['--root', d])
            return c.exception.code, buf.getvalue(), runs
    N = 'abcd1234'
    def test_the_heaviest_not_the_newest(self):
        rc, o, runs = self.freeze([('os_pick_CLIP.txt', 8, 400, self.N, ''), ('os_pick_CLEAN.txt', 2, 400, self.N, '')]); self.assertEqual((rc, runs), (0, ['os_pick_CLIP.txt']), o); self.assertRegex(o, r'(?m)^ +evidence/os_pick_CLIP\.txt +400 s$'); self.assertRegex(o, r'not re-run.*os_pick_CLEAN\.txt'); self.assertRegex(o, r'(?m)^os_pick_CLIP\.txt +MATCH')
    def test_all_when_cheap(self):
        rc, o, runs = self.freeze([('os_pick_CLIP.txt', 8, 400, self.N, ''), ('os_pick_CLEAN.txt', 2, 60, self.N, ''), ('os_pick_MID.txt', 4, 90, self.N, '')]); self.assertEqual((rc, runs), (0, ['os_pick_CLIP.txt', 'os_pick_MID.txt', 'os_pick_CLEAN.txt']), o); self.assertNotIn('not re-run', o)
        self.assertEqual(self.freeze([('os_pick_CLIP.txt', 8, 400, self.N, ''), ('os_pick_CLEAN.txt', 2, None, self.N, '')])[2], ['os_pick_CLIP.txt'], 'no time in the file = not known to be cheap')
    def test_only_files_that_count(self):
        """another netlist, other constant parts, a failing file with an ACCEPT: the gate does not count them, so they are not the heaviest"""
        rc, o, runs = self.freeze([('os_pick_A.txt', 4, 9, self.N, ''), ('os_pick_OLD.txt', 16, 9, 'deadbeef', ''), ('os_pick_LIN.txt', 16, 9, self.N, 'product: --set - | --linearize Q1 (Oracle: full circuit)\n'), ('os_pick_BAD.txt', 16, 9, self.N, 'FAIL os-pick: x\n')]); self.assertEqual((rc, runs), (0, ['os_pick_A.txt']), o)
    def test_a_re_run_that_does_not_confirm(self):
        rc, o, runs = self.freeze([('os_pick_CLIP.txt', 8, 5, self.N, ''), ('os_pick_CLEAN.txt', 2, 5, self.N, '')], tell='=> os-pick: no tested OS reaches the limit\n'); self.assertEqual((rc, runs), (1, ['os_pick_CLIP.txt'])); self.assertRegex(o, r'(?m)^freeze +FAIL os_pick_CLIP\.txt: fresh os-pick does not confirm --os 8')

class Wrapper(unittest.TestCase):
    """the evidence that the plugin does what Engine does is made again too: with the build on disk when it is still the one the report names, else from a fresh build in a copy"""
    CMD = 'python3 -I ../kit/tools/extra/wrapper_check.py dsp --juce {juce} --save evidence/wrapper.txt'
    SAME = 'PLUGIN = ENGINE to the last bit: 30 settings of 3 control(s), stereo and mono, latency 69\nKNOBS do what their names say: drive, output, mix, bypass, 13 settings away from the defaults\n# daw_torture sha256 ' + torture_sha() + '\nDAW TORTURE: 4 session(s) of 24 step(s), 1 mode(s): clean'
    def freeze(self, *flags, cmd=CMD, juce=True, env=None, quick=0, fresh=SAME, stamp=None, check=0):
        """quick = the rc of the run without a build (3 = the build on disk cannot be used), fresh = what callback_rt finds -> (exit code, text, [arguments of each wrapper_check])"""
        from gmk.gate.wrapper_gate import harness_sha
        with tempfile.TemporaryDirectory() as d:
            P = os.path.join(d, 'P'); J = os.path.join(d, 'JUCE'); w = lambda p, t: (os.makedirs(os.path.dirname(os.path.join(P, p)), exist_ok=True), put(os.path.join(P, p), t)); os.makedirs(os.path.join(J, 'modules', 'juce_core'))
            w('dsp/source/CompModel.h', '#define GMK_DK_BRIDGE 1\n'); w('dsp/CMakeLists.txt', 'x\n'); w('dsp/build/plugin/CMakeCache.txt', f'VDL_JUCE_DIR:PATH={J if juce else "/none/JUCE"}\n'); w('DECISIONS.md', '# T\n\n## Gate\n- dsp_src: dsp/source/*\n\n## Block\n### Block 1 — PASS\n- evidence/audit4b_a.txt\n')
            st = dsp_stamp_line(P); a4 = BODY.replace('@STAMP@', st).replace('@TOOK@', ''); w('evidence/audit4b_a.txt', a4)
            rep = lambda line, vst='0123456789abcdef': f'{st}\n# vst3 T.vst3 sha256 {vst}\n# callback_rt sha256 {harness_sha()}\n{line}\n# callback_rt (rc {0 if "ENGINE" in line else 6})\n# took 212 s\n=> {"PASS" if "ENGINE" in line else "FAIL"}\n'
            w('evidence/wrapper.txt', (f'# cmd: {cmd.format(juce=J if juce else "/none/JUCE").replace("@P@", P)}\n' if cmd else '') + rep(self.SAME)); before = {f: read_text(os.path.join(P, f)) for f in ('evidence/wrapper.txt', 'dsp/build/plugin/CMakeCache.txt')}
            runs, buf = [], io.StringIO()
            def fake(c, **k):
                if 'check' in c: return subprocess.CompletedProcess(c, check, 'bằng chứng  evidence/audit4b_a.txt\n=> PASS\n', '')
                if not any(str(x).endswith('wrapper_check.py') for x in c): return subprocess.CompletedProcess(c, 0, a4, '')
                a = [str(x) for x in c[c.index(next(x for x in c if str(x).endswith('wrapper_check.py'))) + 1:]]; runs.append([x.replace(d, '@') for x in a]); D = os.path.join(k['cwd'], a[0])
                if '--no-build' in a and quick: return subprocess.CompletedProcess(c, quick, '', 'NOT RUN: no build here\n')
                if '--no-build' not in a: self.assertFalse(os.path.realpath(D).startswith(os.path.realpath(P) + os.sep), 'a build must not touch the project'); self.assertEqual(sorted(os.listdir(D)), ['CMakeLists.txt', 'source'])
                return subprocess.CompletedProcess(c, 0 if 'ENGINE' in fresh else 1, rep(fresh, '0123456789abcdef' if '--no-build' in a else 'fedcba9876543210'), '')
            with mock.patch.object(freeze.subprocess, 'run', side_effect=fake), mock.patch.dict(os.environ, {'JUCE_DIR': J if env else '', 'JUCE_PATH': ''}), contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as e: freeze.cmd_freeze(['--root', P, *flags])
            self.assertEqual({f: read_text(os.path.join(P, f)) for f in before}, before)
            return e.exception.code, buf.getvalue(), runs
    def test_the_build_on_disk_is_run_again_and_said(self):
        rc, o, runs = self.freeze(); self.assertEqual((rc, runs), (0, [['dsp', '--no-build', '--root', '.']]), o); self.assertRegex(o, r'(?m)^wrapper\.txt +MATCH .*30 settings.*not built again.*T\.vst3.*sha256'); self.assertRegex(o, r'(?m)^ +evidence/wrapper\.txt +212 s$')
    def test_no_usable_build_on_disk_a_fresh_one(self):
        rc, o, runs = self.freeze(quick=3); self.assertEqual((rc, len(runs)), (0, 2), o); self.assertEqual(runs[1][1:], ['--juce', '@/JUCE', '--root', '.']); self.assertRegex(o, r'(?m)^wrapper\.txt +MATCH .*built again')
    def test_a_command_without_juce_takes_the_one_of_the_last_build(self):
        rc, o, runs = self.freeze(cmd=self.CMD.replace(' --juce {juce}', ''), quick=3); self.assertEqual((rc, runs[1][1:3]), (0, ['--juce', '@/JUCE']), o)
    def test_juce_is_not_on_this_machine(self):
        for c in (self.CMD, self.CMD.replace(' --juce {juce}', '')):
            rc, o, runs = self.freeze(cmd=c, juce=False, quick=3); self.assertEqual((rc, len(runs)), (1, 1), o); self.assertRegex(o, r'(?m)^=> NOT FROZEN'); self.assertRegex(o, r'(?m)^freeze +FAIL wrapper\.txt: .*/none/JUCE')
            self.assertRegex(o, r'python3 -I \S*wrapper_check\.py dsp --juce <JUCE> --save evidence/wrapper\.txt'); self.assertRegex(o, r'(?m)JUCE_DIR=<.*modules/juce_core')
    def test_juce_named_by_the_environment(self):
        rc, o, runs = self.freeze(juce=False, env=True, quick=3); self.assertEqual((rc, runs[-1][1:3]), (0, ['--juce', '@/JUCE']), o)
    def test_the_fresh_run_disagrees(self):
        for q in (0, 3): rc, o, _ = self.freeze(quick=q, fresh='FAIL the plugin is not Engine: stereo channel 0, plugin = -0.1 x Engine, at drive=0'); self.assertEqual(rc, 1); self.assertRegex(o, r'(?m)^freeze +FAIL wrapper\.txt.*-0\.1 x Engine')
        rc, o, _ = self.freeze(fresh=self.SAME.replace('69', '70')); self.assertEqual(rc, 1); self.assertRegex(o, r'wrapper\.txt: DRIFT .*latency 69.*latency 70')
    def test_a_command_that_is_missing_or_another_one(self):
        rc, o, runs = self.freeze(cmd=''); self.assertEqual((rc, runs), (1, [])); self.assertRegex(o, r'wrapper\.txt: no `# cmd` line.*wrapper_check\.py dsp')
        for c in ('python3 -I x.py dsp', 'sh -c wrapper_check.py', 'python3 -I ../kit/tools/extra/wrapper_check.py ../other --juce {juce}', 'python3 -I wrapper_check.py dsp dsp2', 'python3 -I wrapper_check.py dsp --juce'):
            rc, o, runs = self.freeze(cmd=c); self.assertEqual((rc, runs), (1, []), c); self.assertRegex(o, r'wrapper\.txt: refused')
    def test_a_command_typed_outside_the_project(self):
        rc, o, runs = self.freeze(cmd='python3 -I kit/tools/extra/wrapper_check.py a/P/dsp --root a/P --juce {juce} --save a/P/evidence/wrapper.txt'); self.assertEqual((rc, runs), (0, [['dsp', '--no-build', '--root', '.']]), o)
        for c in ('python3 -I /k/wrapper_check.py @P@/dsp', 'python3 -I /k/wrapper_check.py /other/machine/P/dsp --root /other/machine/P'): rc, o, runs = self.freeze(cmd=c); self.assertEqual((rc, runs), (0, [['dsp', '--no-build', '--root', '.']]), c + o)
    def test_already_not_frozen_no_long_build(self):
        rc, o, runs = self.freeze('--all', check=1, quick=3); self.assertEqual((rc, len(runs)), (1, 1), o); self.assertRegex(o, r'(?m)^wrapper\.txt +NOT RUN .*already NOT FROZEN')

if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
