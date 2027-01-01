#!/usr/bin/env python3
"""TDD hardening tests for FACTORY-2 package A9-CORE-B4."""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

TOOLS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import core, highway, inputs, runner
from gmk.gate import s1_gate


class TestS1GateHardening(unittest.TestCase):
    def test_netgen_fails_when_locked_netlist_missing_on_disk(self):
        with tempfile.TemporaryDirectory() as td:
            ev_dir = os.path.join(td, 'evidence')
            os.makedirs(ev_dir)
            read2 = os.path.join(td, 'read2.net')
            with open(read2, 'w', encoding='utf-8') as f:
                f.write('* read2\nR1 1 2 10k\n')
            read2_sha = core.sha(read2, 8)
            locked_sha = 'deadbeef'
            netgen_path = os.path.join(ev_dir, 'netgen.txt')
            with open(netgen_path, 'w', encoding='utf-8') as f:
                f.write(
                    f'# netlist main.net sha256 {locked_sha}\n'
                    f'# netlist read2.net sha256 {read2_sha}\n'
                    'Result: Circuits match uniquely.\n'
                    '=> PASS lvs\n'
                )
            gate_text = f'| main | main.net | {locked_sha}00000000000000000000000000000000000000000000000000000000 |\n'
            with mock.patch.object(s1_gate, 'net_rows', return_value=[{'name': 'main', 'file': 'main.net', 'sha': locked_sha}]):
                st, msg = s1_gate._netgen(td, gate_text)
            self.assertEqual(st, 'FAIL')
            self.assertIn('STALE', msg)
            self.assertIn('main.net', msg)

    def test_s1_evidence_audit_mutate_missing_netlist_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            res = s1_gate.s1_evidence(td, {}, '', 'missing.net', which=('audit-mutate',))
            self.assertEqual(len(res), 1)
            name, st, msg = res[0]
            self.assertEqual(name, 'audit-mutate')
            self.assertEqual(st, 'FAIL')
            self.assertTrue(msg)

            with mock.patch.object(s1_gate.audit_netlist, 'read', side_effect=OSError('permission denied')):
                res2 = s1_gate.s1_evidence(td, {}, '', 'missing.net', which=('audit-mutate',))
            self.assertEqual(res2[0][0], 'audit-mutate')
            self.assertEqual(res2[0][1], 'FAIL')
            self.assertIn('cannot read', res2[0][2])


class TestRunnerHardening(unittest.TestCase):
    def test_kill_tree_catches_timeout_and_oserror_on_kill(self):
        proc = mock.Mock(pid=12345)
        proc.kill.side_effect = ProcessLookupError('already exited')
        with mock.patch.object(runner.os, 'name', 'nt'), \
             mock.patch.object(runner.subprocess, 'run', side_effect=subprocess.TimeoutExpired('taskkill', 15)):
            runner._kill_tree(proc)
        proc.kill.assert_called_once_with()

        proc2 = mock.Mock(pid=67890)
        proc2.kill.side_effect = OSError('perm denied')
        with mock.patch.object(runner.os, 'name', 'posix'), \
             mock.patch.object(runner.os, 'killpg', side_effect=OSError('gone'), create=True):
            runner._kill_tree(proc2)
        proc2.kill.assert_called_once_with()

    def test_default_executor_missing_cwd_returns_tool_error(self):
        rc, out, err = runner._default_executor('S3', [sys.executable, '-c', 'pass'], '/nonexistent_dir_a9b4')
        self.assertEqual(rc, core.EXIT_TOOL_ERROR)
        self.assertEqual(out, '')
        self.assertIn('FAIL S3', err)

    def test_cmd_run_empty_equals_values_exit_2(self):
        for flag in ('--from=', '--to=', '--root=', '--decisions='):
            with self.subTest(flag=flag):
                err = io.StringIO()
                with redirect_stdout(io.StringIO()), redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                    runner.cmd_run([flag])
                self.assertEqual(cm.exception.code, 2)
                self.assertIn('FAIL', err.getvalue())

    def test_cmd_run_empty_separate_values_exit_2(self):
        for flag in ('--from', '--to', '--root', '--decisions'):
            with self.subTest(flag=flag):
                err = io.StringIO()
                with redirect_stdout(io.StringIO()), redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                    runner.cmd_run([flag, ''])
                self.assertEqual(cm.exception.code, 2)
                self.assertIn('FAIL', err.getvalue())


class TestInputsHardening(unittest.TestCase):
    def test_freq_range_rejects_unicode_superscript_digit(self):
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as cm:
            inputs.freq_range('10:100:\u00b2')
        self.assertEqual(cm.exception.code, 2)
        self.assertIn('FAIL', err.getvalue())

    def test_check_map_rejects_blank_name_and_empty_fixture_value(self):
        with tempfile.TemporaryDirectory() as td:
            p1 = os.path.join(td, 'blank_name.tsv')
            with open(p1, 'w', encoding='utf-8') as f:
                f.write('\t-\tsrc\tOK\t1.0\n')
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm1:
                inputs.check_map(p1)
            self.assertEqual(cm1.exception.code, 2)

            p2 = os.path.join(td, 'empty_val.tsv')
            with open(p2, 'w', encoding='utf-8') as f:
                f.write('GAIN\t-\tsrc\tOK\t\n')
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm2:
                inputs.check_map(p2)
            self.assertEqual(cm2.exception.code, 2)


class TestHighwayHardening(unittest.TestCase):
    def test_place_returns_false_when_cache_missing_and_outdir_corrupt_or_incomplete(self):
        with tempfile.TemporaryDirectory() as td:
            cache = os.path.join(td, 'empty_cache')
            outdir = os.path.join(td, 'out')
            os.makedirs(os.path.join(outdir, 'hwy'))
            with open(os.path.join(outdir, 'hwy', 'highway.h'), 'wb') as f:
                f.write(b'corrupted')
            out = io.StringIO()
            with mock.patch.dict(os.environ, {'GMK_HIGHWAY_DIR': cache}), redirect_stdout(out):
                ok = highway.place(outdir, 1 << 4)
            self.assertFalse(ok)
            self.assertIn('WARN', out.getvalue())

    def test_fetch_restores_backup_if_move_fails(self):
        with tempfile.TemporaryDirectory() as td:
            cache_base = os.path.join(td, 'gmk')
            d = os.path.join(cache_base, f'highway-{highway.VERSION}')
            os.makedirs(d)
            sentinel = os.path.join(d, 'old_marker.txt')
            with open(sentinel, 'wb') as f:
                f.write(b'keep-me')

            payload_by_url = {}
            fake_files = {}
            for rel in highway.FILES:
                raw = f'content-for-{rel}'.encode('utf-8')
                payload_by_url[highway.URL + rel] = raw
                fake_files[rel] = hashlib.sha256(raw).hexdigest()

            class FakeResp:
                def __init__(self, data):
                    self._data = data
                def __enter__(self):
                    return self
                def __exit__(self, *a):
                    return False
                def read(self):
                    return self._data

            real_move = shutil.move

            def flaky_move(src, dst):
                if os.path.basename(src) == 'h' and dst == d:
                    raise OSError('simulated rename failure')
                return real_move(src, dst)

            with mock.patch.dict(os.environ, {'XDG_CACHE_HOME': td, 'LOCALAPPDATA': td}, clear=False), \
                 mock.patch.dict(os.environ, {}, clear=False), \
                 mock.patch.object(highway, 'FILES', fake_files), \
                 mock.patch('urllib.request.urlopen', side_effect=lambda req, timeout=60: FakeResp(payload_by_url[req.full_url])), \
                 mock.patch.object(highway.shutil, 'move', side_effect=flaky_move):
                os.environ.pop('GMK_HIGHWAY_DIR', None)
                with self.assertRaises(OSError):
                    highway.fetch()

            self.assertTrue(os.path.isfile(sentinel))
            with open(sentinel, 'rb') as f:
                self.assertEqual(f.read(), b'keep-me')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
