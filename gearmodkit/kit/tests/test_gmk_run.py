#!/usr/bin/env python3
"""TDD test for gmk.py run (S3->S5 fail-fast pipeline runner)."""
import gc
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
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
            self.assertIsNone(data['pass'], 'nothing ran, so nothing passed')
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

    def test_each_stage_runs_its_own_command(self):
        from gmk.runner import run_pipeline
        cmds = {}

        def fake_exec(stage, cmd, cwd):
            cmds[stage] = cmd[cmd.index(GMK) + 1:]
            return 0, '', ''

        with tempfile.TemporaryDirectory() as td:
            run_pipeline(root=td, decisions='X.md', executor=fake_exec)
            tail = ['--root', os.path.abspath(td), '--decisions', 'X.md']
        self.assertEqual(cmds, {'S3': ['check'] + tail, 'S4': ['check', '--release'] + tail, 'S5': ['freeze'] + tail})

    def test_freeze_stage_gets_the_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'DECISIONS.md'), 'w'):
                pass
            r = self._cli(['--root', td, '--from', 'S5', '--decisions', 'nope.md'])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('FAIL not found: nope.md', r.stdout)

    def test_default_executor_uses_env_timeout(self):
        from gmk.runner import _default_executor
        for env, want in (({'GMK_RUN_STAGE_TIMEOUT': '42'}, 42), ({}, 1800)):
            with mock.patch.dict(os.environ, env), mock.patch('gmk.runner.subprocess.Popen') as m:
                if not env:
                    os.environ.pop('GMK_RUN_STAGE_TIMEOUT', None)
                m.return_value.communicate.return_value = ('ok', '')
                m.return_value.returncode = 0
                self.assertEqual(_default_executor('S3', ['x'], os.getcwd()), (0, 'ok', ''))
                self.assertEqual(m.return_value.communicate.call_args.kwargs, {'timeout': want})

    def test_stage_timeout_rejects_invalid_and_handles_blank(self):
        from gmk.runner import _default_executor
        for env, want in (
            ({'GMK_RUN_STAGE_TIMEOUT': ''}, 1800),
            ({'GMK_RUN_STAGE_TIMEOUT': '   '}, 1800),
            ({'GMK_RUN_STAGE_TIMEOUT': ' 7 '}, 7),
        ):
            with self.subTest(env=env), mock.patch.dict(os.environ, env), mock.patch('gmk.runner.subprocess.Popen') as m:
                m.return_value.communicate.return_value = ('ok', '')
                m.return_value.returncode = 0
                self.assertEqual(_default_executor('S3', ['x'], os.getcwd()), (0, 'ok', ''))
                self.assertEqual(m.return_value.communicate.call_args.kwargs, {'timeout': want})
        for bad in ('abc', '0', '-5', 'nan', 'inf', '-inf', '1.5', '86401'):
            with self.subTest(bad=bad), mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': bad}), \
                    mock.patch('gmk.runner.subprocess.Popen') as m:
                m.return_value.communicate.return_value = ('ok', '')
                m.return_value.returncode = 0
                with self.assertRaises(ValueError):
                    _default_executor('S3', ['x'], os.getcwd())
                m.assert_not_called()

    def _tree(self, td):
        """a stage whose own child would write `alive` after 4 s"""
        mark = os.path.join(td, 'alive')
        kid = f'import time; time.sleep(4); open({mark!r}, "w").close()'
        return mark, [sys.executable, '-I', '-c', 'import subprocess, sys, time; '
                      f'subprocess.Popen([sys.executable, "-I", "-c", {kid!r}]); '
                      'print("partial-out", flush=True); print("partial-err", file=sys.stderr, flush=True); time.sleep(60)']

    def test_timeout_fails_keeps_output_and_kills_the_tree(self):
        from gmk.core import EXIT_TOOL_ERROR
        from gmk.runner import _default_executor
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': '2'}):
            mark, cmd = self._tree(td)
            rc, out, err = _default_executor('S4', cmd, td)
            time.sleep(4)
            alive = os.path.exists(mark)
        self.assertNotEqual(rc, 0)
        self.assertEqual(rc, EXIT_TOOL_ERROR)
        self.assertIn('FAIL S4 timeout after 2s', err)
        self.assertIn('partial-out', out)
        self.assertIn('partial-err', err)
        self.assertFalse(alive, 'a grandchild outlived the timeout')

    def test_ctrl_c_kills_the_tree(self):
        from gmk import runner

        def interrupted(p, *a, **k):
            time.sleep(1.5)
            raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as td, warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always', ResourceWarning)
            mark, cmd = self._tree(td)
            with mock.patch.object(subprocess.Popen, 'communicate', interrupted), self.assertRaises(KeyboardInterrupt):
                runner._default_executor('S4', cmd, td)
            gc.collect()
            time.sleep(4)
            self.assertFalse(os.path.exists(mark))
            rw = [w for w in caught if issubclass(w.category, ResourceWarning)]
            self.assertEqual(rw, [], f'Unexpected ResourceWarning(s): {rw!r}')

    def test_non_ascii_digits_rejected_fail_closed(self):
        from gmk import core, runner

        bad_digits = ('١٠', '１０', '१०', '1٠', '1０', '1०')
        for bad in bad_digits:
            with self.subTest(target='effective_timeout', bad=bad):
                with mock.patch.dict(os.environ, {'GMK_TIMEOUT': bad}), \
                        mock.patch.object(core, '_CLI_TIMEOUT', None):
                    with self.assertRaises(ValueError) as ctx:
                        core.effective_timeout()
                    self.assertIn('FAIL', str(ctx.exception))
                    self.assertIn('GMK_TIMEOUT', str(ctx.exception))

            with self.subTest(target='mem_ceiling_mb', bad=bad):
                err_buf = io.StringIO()
                with mock.patch.dict(os.environ, {'GMK_MEM_MB': bad}), redirect_stderr(err_buf):
                    with self.assertRaises(SystemExit) as ctx:
                        core.mem_ceiling_mb()
                    self.assertNotEqual(ctx.exception.code, 0)
                    self.assertIn('FAIL', err_buf.getvalue())

            with self.subTest(target='stage_timeout', bad=bad):
                with mock.patch.dict(os.environ, {'GMK_RUN_STAGE_TIMEOUT': bad}), \
                        mock.patch('gmk.runner.subprocess.Popen') as m:
                    with self.assertRaises(ValueError):
                        runner._stage_timeout()
                    with self.assertRaises(ValueError):
                        runner._default_executor('S3', ['x'], os.getcwd())
                    m.assert_not_called()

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
