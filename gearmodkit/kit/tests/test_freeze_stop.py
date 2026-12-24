#!/usr/bin/env python3
"""`gmk freeze` (exam row 28): a red `check --release` ends it at once with its lines (--all goes on, as before); before the long part it lists what it re-runs and how long each took last time.
The processes are canned: only the order, the text and the time limits of freeze are under test. Usage: test_freeze_stop.py <gmk.py>"""
import contextlib, io, os, subprocess, sys, tempfile, unittest
from unittest import mock
GMK = os.path.abspath(sys.argv[1]); sys.path.insert(0, os.path.dirname(GMK))
from gmk import freeze
from gmk.core import dsp_stamp_line
BODY = ('# cmd: python3 -I kit/tools/gmk.py audit-4b netlist/x.net --in IN --out OUT --dsp dsp\n@STAMP@\n=== 4B vs 4A ORACLE (48000 samples @ 48000 Hz, 1000 Hz @ 0 dBu, Oracle 8x) ===\nNull (B-A re A rms)            -80.0 dB  PASS (ngưỡng -60)\n'
        'Gain tuyệt đối B/A             +0.000 dB  PASS\nH2   -90.0 /   -90.0 dBc  BỎ QUA\nH3   -90.0 /   -90.0 dBc  BỎ QUA\n@TOOK@=> BỎ QUA\n')
RED = 'kit         0.16 MANIFEST ok\nnetlist     R1 x.net abcd1234\nrelease     FAIL no evidence file for CPU table: cite cpu*.txt\nsearch_log  8 row(s): PASS\nbằng chứng  tests/audit4b_a.txt  => BỎ QUA\n=> FAIL (1)\n'

class Stop(unittest.TestCase):
    def freeze(self, *flags, check=None, took=('', '')):
        """-> (exit code, text, [(command, time limit, text printed before it)] of the re-runs)"""
        with tempfile.TemporaryDirectory() as d:
            w = lambda p, t: (os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True), open(os.path.join(d, p), 'w', encoding='utf-8').write(t))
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
        self.assertIn('no evidence file for CPU table', o); self.assertNotIn('search_log', o, 'only the failing lines'); self.assertRegex(o, r'(?m)^=> NOT FROZEN'); self.assertIn('check --release does not pass', o); self.assertIn('--all', o)
    def test_pending_accept_stops_and_says_why(self):
        rc, o, runs = self.freeze(check=(2, 'ACCEPT      ACCEPT tests/audit4b_a.txt sha256=12345678: x\n=> PASS (1 ACCEPT CHƯA duyệt)\n', '')); self.assertEqual((rc, runs), (1, [])); self.assertIn('ACCEPT CHƯA duyệt', o); self.assertIn('ACCEPT tests/audit4b_a.txt', o)
    def test_check_that_died_shows_its_error(self):
        rc, o, runs = self.freeze(check=(1, '', 'Traceback\nValueError: died-here\n')); self.assertEqual((rc, runs), (1, [])); self.assertIn('died-here', o); self.assertRegex(o, r'(?m)^=> NOT FROZEN')
    def test_all_goes_on(self):
        rc, o, runs = self.freeze('--all', check=(1, RED, '')); self.assertEqual((rc, len(runs)), (1, 1)); self.assertIn('MATCH', o); self.assertRegex(o, r'(?m)^=> NOT FROZEN')
    def test_list_and_times_come_first(self):
        rc, o, runs = self.freeze(took=('# took 412 s\n', '')); self.assertEqual((rc, len(runs)), (0, 2), o); before = runs[0][2]
        self.assertRegex(before, r'(?m)^freeze: re-runs 2 evidence file\(s\), 412 s last time \+ 1 with no time in it'); self.assertRegex(before, r'(?m)^ +tests/audit4b_a\.txt +412 s$'); self.assertRegex(before, r'(?m)^ +tests/audit4b_b\.txt +\?'); self.assertNotIn('MATCH', before)
    def test_limit_follows_the_last_time(self):
        self.assertEqual([r[1] for r in self.freeze(took=('# took 1145 s\n', '# took 5 s\n'))[2]], [3435.0, 900.0]); self.assertEqual([r[1] for r in self.freeze('--timeout', '7', took=('# took 1145 s\n', ''))[2]], [7.0, 7.0])

if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
