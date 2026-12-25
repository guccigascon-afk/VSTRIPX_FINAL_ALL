#!/usr/bin/env python3
"""TDD test for gmk.py run (S3->S5 fail-fast pipeline runner)."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py')
)
TOOLS = os.path.dirname(GMK)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


class TestGmkRun(unittest.TestCase):
    def _cli(self, args, cwd=None):
        return subprocess.run(
            [sys.executable, '-X', 'utf8', '-I', GMK, 'run'] + args,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=30,
        )

    def test_help_flag_and_usage(self):
        for flag in ('--help', '-h'):
            r = self._cli([flag])
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('usage', r.stdout.lower())
            for opt in ('--root', '--from', '--to', '--decisions', '--dry-run', '--json'):
                self.assertIn(opt, r.stdout)

    def test_dry_run_and_json_output(self):
        with tempfile.TemporaryDirectory() as td:
            r = self._cli(['--root', td, '--dry-run', '--json'])
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(r.stdout)
            self.assertTrue(data['pass'])
            self.assertEqual(data['command'], 'run')
            self.assertTrue(data['dry_run'])
            self.assertEqual([s['stage'] for s in data['stages']], ['S3', 'S4', 'S5'])

    def test_from_to_subset(self):
        from gmk.runner import run_pipeline
        calls = []

        def fake_exec(stage, cmd, cwd):
            calls.append(stage)
            return 0, f'{stage} ok', ''

        with tempfile.TemporaryDirectory() as td:
            res = run_pipeline(root=td, from_stage='S4', to_stage='S5', executor=fake_exec)
        self.assertEqual(res['exit_code'], 0)
        self.assertEqual(calls, ['S4', 'S5'])

    def test_fail_fast_preserves_exact_rc(self):
        from gmk.runner import run_pipeline
        calls = []

        def fake_exec(stage, cmd, cwd):
            calls.append(stage)
            if stage == 'S4':
                return 7, 'out', 'S4 boom'
            return 0, f'{stage} ok', ''

        with tempfile.TemporaryDirectory() as td:
            res = run_pipeline(root=td, from_stage='S3', to_stage='S5', executor=fake_exec)
        self.assertEqual(calls, ['S3', 'S4'])
        self.assertFalse(res['pass'])
        self.assertEqual(res['exit_code'], 7)
        self.assertEqual(res['failed_stage'], 'S4')

    def test_default_executor_uses_env_timeout(self):
        from gmk.runner import _default_executor
        cp = subprocess.CompletedProcess(['echo'], 0, stdout='ok', stderr='')
        with mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': '42'}, clear=False):
            with mock.patch('gmk.runner.subprocess.run', return_value=cp) as m_run:
                rc, out, err = _default_executor('S3', [sys.executable, '-V'], os.getcwd())
        self.assertEqual(rc, 0)
        self.assertEqual(m_run.call_args.kwargs.get('timeout'), 42)

        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('GMK_RUN_STAGE_TIMEOUT', None)
            with mock.patch('gmk.runner.subprocess.run', return_value=cp) as m_run:
                _default_executor('S3', [sys.executable, '-V'], os.getcwd())
        self.assertEqual(m_run.call_args.kwargs.get('timeout'), 1800)

    def test_invalid_stage_range_exits_nonzero(self):
        r1 = self._cli(['--from', 'S9'])
        self.assertNotEqual(r1.returncode, 0)
        r2 = self._cli(['--from', 'S5', '--to', 'S3'])
        self.assertNotEqual(r2.returncode, 0)

    def test_cmd_run_json_exit_code_on_fail(self):
        from gmk import runner
        def fake_exec(stage, cmd, cwd):
            return (5, '', 'bad') if stage == 'S3' else (0, 'ok', '')
        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as td, redirect_stdout(buf):
            with self.assertRaises(SystemExit) as ctx:
                runner.cmd_run(['--root', td, '--json'], executor=fake_exec)
        self.assertEqual(ctx.exception.code, 5)
        data = json.loads(buf.getvalue())
        self.assertFalse(data['pass'])
        self.assertEqual(data['exit_code'], 5)
        self.assertEqual(len(data['stages']), 1)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
