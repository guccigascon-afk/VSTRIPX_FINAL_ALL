#!/usr/bin/env python3
"""TDD test for N7: audit.ORACLE_OS must match ospick.ORACLE_OS (16)."""
import ast
import io
import os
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


def _ospick_oracle_os():
    path = os.path.join(TOOLS, 'gmk', 'ospick.py')
    with open(path, encoding='utf-8') as fh:
        tree = ast.parse(fh.read(), filename=path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == 'ORACLE_OS':
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, int):
                        return node.value.value
    raise AssertionError('ORACLE_OS not found in ospick.py')


class TestN7OracleOS(unittest.TestCase):
    def test_audit_oracle_os_is_16(self):
        from gmk import audit
        self.assertEqual(audit.ORACLE_OS, 16)

    def test_audit_matches_ospick_oracle_os(self):
        from gmk import audit
        self.assertEqual(audit.ORACLE_OS, _ospick_oracle_os())

    def test_oracle_is_rendered_at_that_rate(self):
        """the constant may say 16 while the render does not: read the rate and the sample count the model gets"""
        import numpy as np
        from scipy.io import wavfile
        from gmk import audit
        fs, n, model = 48000, 4800, mock.MagicMock(dc_ok=True, stats={'fail': 0})
        model.run.side_effect = lambda u: u
        model.drive_warn.return_value = []
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as td:
            net, wav = os.path.join(td, 'x.net'), os.path.join(td, 'p.wav')
            with open(net, 'w'):
                pass
            wavfile.write(wav, fs, (0.7745966692414834 * 2 ** 0.5 * np.sin(2 * np.pi * 1000 * np.arange(n) / fs)).astype(np.float32))
            with mock.patch.object(audit, 'dk_setup', return_value={'unsup': [], 'model': model}), \
                    mock.patch.object(audit, 'pots_not_set', return_value=[]), redirect_stdout(out):
                audit.cmd_audit_4b([net, '--in', 'IN', '--out', 'OUT', '--product', wav, '--allow-quiet'])
        model.set_fs.assert_called_once_with(fs * 16.0)
        self.assertEqual(len(model.run.call_args.args[0]), n * 16)
        self.assertIn('Oracle 16x', out.getvalue())


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
