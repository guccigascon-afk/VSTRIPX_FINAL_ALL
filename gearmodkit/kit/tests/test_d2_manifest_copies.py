"""D2: `gmk.py manifest --check --verify-copies` scope (--root, --exclude), default `evidence/` skip, and zero-copy guard (--min-copies).

Run:
  python3 -I gearmodkit/kit/tests/test_d2_manifest_copies.py gearmodkit/kit/tools/gmk.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
KIT = os.path.dirname(os.path.dirname(GMK))


def run_gmk(gmk_path, cwd, *args):
    return subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', gmk_path, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=60,
    )


def make_temp_kit(td):
    """Copy KIT into td/kit and refresh MANIFEST only in the temp copy so positive cases
    verify true rc=0 independently of whether the repo MANIFEST has been regenerated yet."""
    tkit = os.path.join(td, 'kit')
    shutil.copytree(KIT, tkit, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'))
    tgmk = os.path.join(tkit, 'tools', 'gmk.py')
    r = run_gmk(tgmk, td, 'manifest', '--update')
    assert r.returncode == 0, f'temp manifest --update failed:\n{r.stdout}\n{r.stderr}'
    return tkit, tgmk


def write_file(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


class TestD2ManifestCopies(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_d2_')
        self.tkit, self.tgmk = make_temp_kit(self.td)
        self.canon_path = os.path.join(self.tkit, 'templates', 'gmk_dk_runtime.h')
        with open(self.canon_path, encoding='utf-8') as f:
            self.canon_text = f.read()
        self.stale_text = '// stale copy\n' + self.canon_text

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_d2_scope_and_guards(self):
        td, tgmk = self.td, self.tgmk
        canon_text, stale_text = self.canon_text, self.stale_text

        scan = os.path.join(td, 'scan')
        empty = os.path.join(td, 'empty')
        os.makedirs(empty, exist_ok=True)

        live_copy = os.path.join(scan, 'live', 'gmk_dk_runtime.h')
        parked_copy = os.path.join(scan, 'parked', 'old', 'gmk_dk_runtime.h')
        write_file(live_copy, stale_text)
        write_file(parked_copy, stale_text)

        # (a) stale live + stale parked, excluding parked -> FAIL naming live, NOT parked
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan, '--exclude', 'parked')
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn('FAIL', out)
        self.assertIn('live/gmk_dk_runtime.h', out)
        self.assertNotIn('parked/old/gmk_dk_runtime.h', out)

        # (a-json) same check with --json
        rj = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan, '--exclude', 'parked', '--json')
        pj = json.loads(rj.stdout)
        self.assertNotEqual(rj.returncode, 0)
        self.assertIs(pj.get('pass'), False)
        self.assertEqual(pj.get('copies_checked'), 1)
        self.assertEqual(pj.get('copies_changed'), ['live/gmk_dk_runtime.h'])

        # (b) sync live copy to canonical -> PASS reporting 1 copy ok, still ignoring parked/
        write_file(live_copy, canon_text)
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan, '--exclude', 'parked')
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, out)
        self.assertIn('PASS', out)
        self.assertIn('copies: 1 ok', out)
        self.assertNotIn('parked/old/gmk_dk_runtime.h', out)

        # (c) empty root with --min-copies 1 -> FAIL (0 < 1)
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', empty, '--min-copies', '1')
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn('FAIL', out)
        self.assertIn('0', out)
        self.assertIn('1', out)

        rj = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', empty, '--min-copies', '1', '--json')
        pj = json.loads(rj.stdout)
        self.assertNotEqual(rj.returncode, 0)
        self.assertIs(pj.get('pass'), False)
        self.assertEqual(pj.get('copies_checked'), 0)
        self.assertEqual(pj.get('min_copies'), 1)
        self.assertIs(pj.get('copies_below_min'), True)

        # (d) empty root without --min-copies -> PASS rc=0 with explicit WARN and count 0
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', empty)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, out)
        self.assertIn('PASS', out)
        self.assertIn('WARN', out)
        self.assertIn('0', out)

        rj = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', empty, '--json')
        pj = json.loads(rj.stdout)
        self.assertEqual(rj.returncode, 0)
        self.assertIs(pj.get('pass'), True)
        self.assertEqual(pj.get('copies_checked'), 0)
        self.assertTrue(bool(pj.get('warnings')))

        # (e) bad inputs: single FAIL line, rc != 0, no traceback
        bad_cases = [
            ('--min-copies abc', ['--check', '--verify-copies', '--root', empty, '--min-copies', 'abc'], '--min-copies'),
            ('--min-copies -1', ['--check', '--verify-copies', '--root', empty, '--min-copies', '-1'], '--min-copies'),
            ('--min-copies missing', ['--check', '--verify-copies', '--root', empty, '--min-copies'], '--min-copies'),
            ('--root /no/such/dir', ['--check', '--verify-copies', '--root', os.path.join(td, 'no_such_dir')], '--root'),
            ('--root missing', ['--check', '--verify-copies', '--root'], '--root'),
            ('--exclude missing', ['--check', '--verify-copies', '--root', empty, '--exclude'], '--exclude'),
        ]
        for label, args, want_flag in bad_cases:
            with self.subTest(bad_case=label):
                r = run_gmk(tgmk, td, 'manifest', *args)
                out = (r.stdout + r.stderr).strip()
                lines = [ln for ln in out.splitlines() if ln.strip()]
                self.assertNotEqual(r.returncode, 0, out)
                self.assertNotIn('Traceback', out)
                self.assertEqual(len(lines), 1, lines)
                self.assertTrue(lines[0].startswith('FAIL'), lines)
                self.assertIn(want_flag, lines[0])

        # (f) --exclude exact top-level name and relative prefix (no sibling prefix bleed)
        scan_f = os.path.join(td, 'scan_f')
        write_file(os.path.join(scan_f, 'live', 'gmk_dk_runtime.h'), canon_text)
        write_file(os.path.join(scan_f, 'parked', 'old', 'gmk_dk_runtime.h'), stale_text)
        write_file(os.path.join(scan_f, 'parked_live', 'gmk_dk_runtime.h'), stale_text)
        write_file(os.path.join(scan_f, 'sub', 'skip', 'gmk_dk_runtime.h'), stale_text)
        write_file(os.path.join(scan_f, 'sub', 'skip_keep', 'gmk_dk_runtime.h'), canon_text)
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_f, '--exclude', 'parked,sub/skip')
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn('parked_live/gmk_dk_runtime.h', out)
        self.assertNotIn('parked/old/gmk_dk_runtime.h', out)
        self.assertNotIn('sub/skip/gmk_dk_runtime.h', out)

        # sync parked_live -> all 3 non-excluded copies pass (live, parked_live, sub/skip_keep)
        write_file(os.path.join(scan_f, 'parked_live', 'gmk_dk_runtime.h'), canon_text)
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_f, '--exclude', 'parked,sub/skip')
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, out)
        self.assertIn('PASS', out)
        self.assertIn('copies: 3 ok', out)

        # (g) canonical symlink inside scan root is still skipped via realpath
        scan_g = os.path.join(td, 'scan_g')
        os.makedirs(scan_g, exist_ok=True)
        try:
            os.symlink(self.canon_path, os.path.join(scan_g, 'gmk_dk_runtime.h'))
            has_symlink = True
        except OSError:
            has_symlink = False
        if has_symlink:
            r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_g)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn('PASS', out)
            self.assertIn('WARN', out)
            self.assertIn('0', out)

    def test_evidence_dir_skipped_by_default(self):
        """Historical snapshots under evidence/ are skipped by default without --exclude,
        while stale copies outside evidence/ (including sibling prefixes) still FAIL."""
        td, tgmk = self.td, self.tgmk
        scan_ev = os.path.join(td, 'scan_ev')

        ev_copy = os.path.join(
            scan_ev, 'evidence', 'blind_rooms_20261225', '1176_s1_s3',
            'project', 'dsp', 'source', 'gmk_dk_runtime.h',
        )
        live_copy = os.path.join(scan_ev, 'live', 'gmk_dk_runtime.h')
        sibling_copy = os.path.join(scan_ev, 'evidence_live', 'gmk_dk_runtime.h')

        write_file(ev_copy, self.stale_text)
        write_file(live_copy, self.canon_text)

        # (h1) Stale copy inside evidence/ + synced live copy, NO --exclude -> PASS rc=0
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_ev)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, out)
        self.assertIn('PASS', out)
        self.assertIn('copies: 1 ok', out)
        self.assertNotIn('evidence/', out)

        rj = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_ev, '--json')
        pj = json.loads(rj.stdout)
        self.assertEqual(rj.returncode, 0, rj.stdout + rj.stderr)
        self.assertIs(pj.get('pass'), True)
        self.assertEqual(pj.get('copies_checked'), 1)
        self.assertEqual(pj.get('copies_changed'), [])

        # (h2) Stale copy outside evidence/ (and sibling evidence_live/) -> FAIL rc!=0
        write_file(live_copy, self.stale_text)
        write_file(sibling_copy, self.stale_text)
        r = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_ev)
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn('FAIL', out)
        self.assertIn('live/gmk_dk_runtime.h', out)
        self.assertIn('evidence_live/gmk_dk_runtime.h', out)
        self.assertNotIn('evidence/blind_rooms_20261225', out)

        rj = run_gmk(tgmk, td, 'manifest', '--check', '--verify-copies', '--root', scan_ev, '--json')
        pj = json.loads(rj.stdout)
        self.assertNotEqual(rj.returncode, 0)
        self.assertIs(pj.get('pass'), False)
        self.assertEqual(pj.get('copies_checked'), 2)
        self.assertEqual(
            sorted(pj.get('copies_changed', [])),
            ['evidence_live/gmk_dk_runtime.h', 'live/gmk_dk_runtime.h'],
        )


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
