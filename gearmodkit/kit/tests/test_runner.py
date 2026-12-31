#!/usr/bin/env python3
"""Unit tests for gmk.runner (S3->S5 fail-fast pipeline runner)."""
import io
import json
import os
import signal
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py')
)
TOOLS = os.path.dirname(GMK)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import core, runner


class TestStageTimeout(unittest.TestCase):
    def test_unset_and_blank_return_default(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(runner._stage_timeout(), runner.DEFAULT_STAGE_TIMEOUT)
            self.assertEqual(runner._stage_timeout(default=42.9), 42)
        for val in ('', '   ', '\t\n'):
            with mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': val}, clear=True):
                self.assertEqual(runner._stage_timeout(default=75), 75)

    def test_valid_positive_ascii_integers(self):
        cap = int(core.MAX_TIMEOUT)
        for raw, exp in (('1', 1), (' 30 ', 30), (str(cap), cap)):
            with mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': raw}, clear=True):
                self.assertEqual(runner._stage_timeout(), exp)

    def test_rejects_invalid_and_unicode_digits(self):
        bad = ('0', '-1', '01', '1.5', '1e3', 'abc', '10s', str(int(core.MAX_TIMEOUT) + 1),
               '1\u0662', '\u0661\u0662', '\uff11\uff10', '\u0967')  # Arabic-Indic, fullwidth, Devanagari
        for raw in bad:
            with self.subTest(raw=raw), mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': raw}, clear=True):
                with self.assertRaises(ValueError) as ctx:
                    runner._stage_timeout()
                self.assertIn('GMK_RUN_STAGE_TIMEOUT', str(ctx.exception))


class TestStageCommands(unittest.TestCase):
    def test_commands_without_decisions(self):
        cmds = runner._stage_commands('/proj')
        base = [sys.executable, '-X', 'utf8', '-I', core.GMK]
        self.assertEqual(list(cmds.keys()), ['S3', 'S4', 'S5'])
        self.assertEqual(cmds['S3'], base + ['check', '--root', '/proj'])
        self.assertEqual(cmds['S4'], base + ['check', '--release', '--root', '/proj'])
        self.assertEqual(cmds['S5'], base + ['freeze', '--root', '/proj'])
        self.assertFalse(any('--decisions' in c for c in cmds.values()))

    def test_commands_with_decisions(self):
        for cmd in runner._stage_commands('/proj', decisions='dec.json').values():
            self.assertEqual(cmd[-2:], ['--decisions', 'dec.json'])


class TestKillTree(unittest.TestCase):
    def test_posix_uses_killpg_and_kill(self):
        proc = mock.Mock(pid=4321)
        with mock.patch.object(runner.os, 'name', 'posix'), \
             mock.patch.object(runner.os, 'killpg', create=True) as killpg, \
             mock.patch.object(runner.subprocess, 'run') as srun:
            runner._kill_tree(proc)
        killpg.assert_called_once_with(4321, signal.SIGKILL)
        srun.assert_not_called()
        proc.kill.assert_called_once_with()

    def test_windows_uses_taskkill_and_kill(self):
        proc = mock.Mock(pid=9876)
        with mock.patch.object(runner.os, 'name', 'nt'), \
             mock.patch.object(runner.subprocess, 'run') as srun:
            runner._kill_tree(proc)
        srun.assert_called_once_with(['taskkill', '/T', '/F', '/PID', '9876'], capture_output=True, timeout=15)
        proc.kill.assert_called_once_with()

    def test_oserror_suppressed_still_calls_kill(self):
        p1, p2 = mock.Mock(pid=111), mock.Mock(pid=222)
        with mock.patch.object(runner.os, 'name', 'posix'), \
             mock.patch.object(runner.os, 'killpg', side_effect=ProcessLookupError, create=True):
            runner._kill_tree(p1)
        with mock.patch.object(runner.os, 'name', 'nt'), \
             mock.patch.object(runner.subprocess, 'run', side_effect=OSError('missing')):
            runner._kill_tree(p2)
        p1.kill.assert_called_once_with()
        p2.kill.assert_called_once_with()


class TestDefaultExecutor(unittest.TestCase):
    def test_normal_completion(self):
        proc = mock.Mock(returncode=0)
        proc.communicate.return_value = ('ok out', 'ok err')
        with mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': '15'}, clear=True), \
             mock.patch.object(runner.subprocess, 'Popen', return_value=proc) as popen:
            res = runner._default_executor('S3', ['cmd'], '/cwd')
        self.assertEqual(res, (0, 'ok out', 'ok err'))
        proc.communicate.assert_called_once_with(timeout=15)
        self.assertTrue(popen.call_args.kwargs['start_new_session'])

    def test_timeout_kills_tree_and_returns_tool_error(self):
        proc = mock.Mock(pid=55)
        proc.communicate.side_effect = [subprocess.TimeoutExpired('cmd', 12), ('partial', 'err0')]
        with mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': '12'}, clear=True), \
             mock.patch.object(runner.subprocess, 'Popen', return_value=proc), \
             mock.patch.object(runner, '_kill_tree') as kt:
            rc, out, err = runner._default_executor('S4', ['cmd'], '/cwd')
        kt.assert_called_once_with(proc)
        self.assertEqual((rc, out), (core.EXIT_TOOL_ERROR, 'partial'))
        self.assertIn('err0', err)
        self.assertIn('FAIL S4 timeout after 12s', err)

    def test_double_timeout_decodes_bytes_and_handles_none(self):
        proc = mock.Mock(pid=66)
        proc.communicate.side_effect = [
            subprocess.TimeoutExpired('cmd', 8),
            subprocess.TimeoutExpired('cmd', 10, output=b'hi\xff', stderr=None),
        ]
        with mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': '8'}, clear=True), \
             mock.patch.object(runner.subprocess, 'Popen', return_value=proc), \
             mock.patch.object(runner, '_kill_tree') as kt:
            rc, out, err = runner._default_executor('S5', ['cmd'], '/cwd')
        kt.assert_called_once_with(proc)
        self.assertEqual((rc, out, err), (core.EXIT_TOOL_ERROR, 'hi\ufffd', 'FAIL S5 timeout after 8s'))

    def test_base_exception_kills_closes_streams_and_reraises(self):
        streams = (mock.Mock(), mock.Mock(), mock.Mock())
        proc = mock.Mock(pid=77, stdin=streams[0], stdout=streams[1], stderr=streams[2])
        proc.communicate.side_effect = KeyboardInterrupt()
        proc.wait.side_effect = OSError('wait failed')
        with mock.patch.object(runner.subprocess, 'Popen', return_value=proc), \
             mock.patch.object(runner, '_kill_tree') as kt:
            with self.assertRaises(KeyboardInterrupt):
                runner._default_executor('S3', ['cmd'], '/cwd')
        kt.assert_called_once_with(proc)
        for s in streams:
            s.close.assert_called_once_with()


class TestRunPipeline(unittest.TestCase):
    def test_invalid_stage_arguments(self):
        for kw in ({'from_stage': 'S2'}, {'to_stage': 'S9'}, {'from_stage': 'S5', 'to_stage': 'S3'}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                runner.run_pipeline(root='.', **kw)

    def test_dry_run_payload_pass_is_none_and_status_dry_run(self):
        exec_fn = mock.Mock()
        p = runner.run_pipeline(root='.', dry_run=True, executor=exec_fn)
        exec_fn.assert_not_called()
        self.assertIsNone(p['pass'])
        self.assertEqual(p['status'], 'DRY_RUN')
        self.assertTrue(p['dry_run'])
        self.assertEqual((p['exit_code'], p['failed_stage'], p['command']), (0, None, 'run'))
        self.assertEqual(p['root'], os.path.abspath('.'))
        self.assertEqual([s['stage'] for s in p['stages']], ['S3', 'S4', 'S5'])
        for st in p['stages']:
            self.assertEqual((st['rc'], st['status'], st['stdout'], st['stderr']), (0, 'DRY_RUN', '', ''))

    def test_all_pass_and_case_insensitive_subset(self):
        seen = []
        p = runner.run_pipeline(
            root='rel_dir', from_stage='s4', to_stage='s5', decisions='d.json',
            executor=lambda st, cmd, cwd: (seen.append((st, cwd)), (0, f'{st} ok', ''))[1],
        )
        self.assertIs(p['pass'], True)
        self.assertEqual((p['status'], p['exit_code'], p['dry_run'], p['failed_stage']), ('PASS', 0, False, None))
        self.assertEqual((p['from_stage'], p['to_stage'], p['decisions']), ('S4', 'S5', 'd.json'))
        self.assertEqual([s[0] for s in seen], ['S4', 'S5'])
        self.assertTrue(all(s[1] == os.path.abspath('rel_dir') for s in seen))
        self.assertEqual(p['stages'][0]['status'], 'PASS')

    def test_fail_fast_preserves_rc_and_stops(self):
        calls = []
        p = runner.run_pipeline(
            root='.',
            executor=lambda st, cmd, cwd: (calls.append(st), (7, 'out4', 'boom4') if st == 'S4' else (0, 'out3', ''))[1],
        )
        self.assertEqual(calls, ['S3', 'S4'])
        self.assertIs(p['pass'], False)
        self.assertEqual((p['status'], p['exit_code'], p['failed_stage']), ('FAIL', 7, 'S4'))
        self.assertEqual([(s['stage'], s['status'], s['rc']) for s in p['stages']], [('S3', 'PASS', 0), ('S4', 'FAIL', 7)])
        self.assertEqual(p['stages'][1]['stderr'], 'boom4')


class TestCmdRun(unittest.TestCase):
    def _invoke(self, args, executor=None):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as cm:
            runner.cmd_run(args, executor=executor)
        return cm.exception.code, out.getvalue(), err.getvalue()

    def test_help_and_bad_args(self):
        rc, out, _ = self._invoke(['--help'])
        self.assertEqual(rc, 0)
        self.assertIn('usage:', out.lower())
        for bad in (['--unknown'], ['--root'], ['--from', 'S1'], ['--from', 'S5', '--to', 'S3']):
            with self.subTest(bad=bad):
                rc, _, err = self._invoke(bad)
                self.assertEqual(rc, 2)
                self.assertIn('FAIL', err)

    def test_dry_run_json_and_equals_flags(self):
        rc, out, err = self._invoke(['--root=.', '--from=S4', '--to=S5', '--decisions=d.json', '--dry-run', '--json'])
        self.assertEqual(rc, 0, err)
        data = json.loads(out)
        self.assertIsNone(data['pass'])
        self.assertEqual(data['status'], 'DRY_RUN')
        self.assertEqual((data['from_stage'], data['to_stage'], data['decisions']), ('S4', 'S5', 'd.json'))

    def test_text_outputs_dry_run_pass_and_fail(self):
        rc, out, _ = self._invoke(['--dry-run'])
        self.assertEqual(rc, 0)
        self.assertIn('DRY_RUN S3->S5 plan (S3..S5)', out)
        rc, out, _ = self._invoke(['--from', 'S3', '--to', 'S3'], executor=lambda s, c, d: (0, 'line1', ''))
        self.assertEqual(rc, 0)
        self.assertIn('[S3] PASS (rc=0)', out)
        self.assertIn('line1', out)
        self.assertIn('PASS run S3..S3', out)
        rc, out, err = self._invoke([], executor=lambda s, c, d: (5, 'o', 'e') if s == 'S3' else (0, '', ''))
        self.assertEqual(rc, 5)
        self.assertIn('[S3] FAIL (rc=5)', out)
        self.assertIn('e', err)
        self.assertIn('FAIL run stopped at S3 (rc=5)', err)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
