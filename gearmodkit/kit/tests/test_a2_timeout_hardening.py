"""TDD tests for A2 netgen-lvs abs-path and --timeout / GMK_TIMEOUT hardening."""
import os
import subprocess
import sys
import unittest
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.normpath(os.path.join(TESTS_DIR, '..', 'tools'))
GMK_PY = os.path.join(TOOLS_DIR, 'gmk.py')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import core, freeze


def _run_gmk(*args, env_extra=None):
    env = dict(os.environ)
    env.pop('GMK_TIMEOUT', None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, '-I', GMK_PY, *args],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        env=env, timeout=30,
    )


class TestTimeoutEqualsForm(unittest.TestCase):
    def test_timeout_equals_version_ok(self):
        r = _run_gmk('--timeout=5', 'version')
        self.assertEqual(r.returncode, 0, f'stdout={r.stdout!r} stderr={r.stderr!r}')
        self.assertNotIn('Traceback', r.stderr)

    def test_timeout_equals_empty_fails_closed(self):
        r = _run_gmk('--timeout=', 'version')
        self.assertNotEqual(r.returncode, 0, f'stdout={r.stdout!r} stderr={r.stderr!r}')
        self.assertIn('timeout', (r.stdout + r.stderr).lower())

    def test_timeout_equals_invalid_fails_closed(self):
        r = _run_gmk('--timeout=abc', 'version')
        self.assertNotEqual(r.returncode, 0, f'stdout={r.stdout!r} stderr={r.stderr!r}')
        self.assertIn('timeout', (r.stdout + r.stderr).lower())

    def test_timeout_space_version_ok(self):
        r = _run_gmk('--timeout', '5', 'version')
        self.assertEqual(r.returncode, 0, f'stdout={r.stdout!r} stderr={r.stderr!r}')


class TestGmkTimeoutValidation(unittest.TestCase):
    def setUp(self):
        self._orig_cli = core._CLI_TIMEOUT
        core._CLI_TIMEOUT = None

    def tearDown(self):
        core._CLI_TIMEOUT = self._orig_cli

    def test_invalid_env_raises_value_error(self):
        for bad in ('0', '-5', 'abc', 'nan', 'inf', '-inf'):
            with self.subTest(GMK_TIMEOUT=bad):
                with mock.patch.dict(os.environ, {'GMK_TIMEOUT': bad}):
                    with self.assertRaises(ValueError) as ctx:
                        core.effective_timeout(120.0)
                    self.assertIn('GMK_TIMEOUT', str(ctx.exception))

    def test_valid_env_returns_float(self):
        with mock.patch.dict(os.environ, {'GMK_TIMEOUT': '42.5'}):
            self.assertEqual(core.effective_timeout(120.0), 42.5)

    def test_empty_env_returns_default(self):
        with mock.patch.dict(os.environ, {'GMK_TIMEOUT': ''}):
            self.assertEqual(core.effective_timeout(120.0), 120.0)


class TestFreezeReceivesGlobalTimeout(unittest.TestCase):
    def test_gmk_prefix_timeout_reaches_freeze(self):
        seen = []

        def fake_run(cmd, *a, **kw):
            seen.append(kw.get('timeout'))
            return subprocess.CompletedProcess(cmd, 1, stdout='FAIL fake\n', stderr='')

        with mock.patch('gmk.freeze.subprocess.run', side_effect=fake_run):
            old_cli = core._CLI_TIMEOUT
            try:
                core.set_cli_timeout('90')
                with self.assertRaises(SystemExit):
                    freeze.cmd_freeze(['--root', '.'])
            finally:
                core._CLI_TIMEOUT = old_cli

        self.assertTrue(seen, 'freeze never invoked subprocess.run')
        self.assertEqual(seen[0], 90.0, f'expected timeout=90.0, got {seen}')

    def test_gmk_prefix_timeout_equals_reaches_freeze_via_cli(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix='gmk_to_freeze_') as td:
            r = _run_gmk('--timeout=90', 'freeze', '--root', td)
            # Even when check --release fails, gmk must accept --timeout=90 and run freeze (not rc=2 usage error)
            self.assertEqual(r.returncode, 1, f'stdout={r.stdout!r} stderr={r.stderr!r}')
            self.assertIn('NOT FROZEN', r.stdout)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
