#!/usr/bin/env python3
"""Regression test: freeze and dsp_stamp_line respect --decisions when two DECISIONS*.md exist."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

_HERE = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_GMK = os.path.normpath(os.path.join(_HERE, '..', 'tools', 'gmk.py'))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else _DEFAULT_GMK
TOOLS = os.path.dirname(GMK)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import freeze
from gmk.core import dsp_stamp_line, sha


def _put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)


class TestFreezeTwoDecisions(unittest.TestCase):
    def _make_project(self, d):
        _put(os.path.join(d, 'dsp', 'x.h'), '// dsp x\n')
        _put(os.path.join(d, 'dsp', 'other.h'), '// dsp other\n')
        _put(
            os.path.join(d, 'DECISIONS.md'),
            '# Default\n\n## Gate\n- dsp: dsp/other.h\n- dsp_src: dsp/other.h\n',
        )
        _put(
            os.path.join(d, 'DECISIONS_alt.md'),
            '# Alt\n\n## Gate\n- dsp: dsp/x.h\n- dsp_src: dsp/x.h\n'
            '\n## Block\n### Block 1 — PASS\n- evidence/cpu_a.txt\n',
        )
        hx = sha(os.path.join(d, 'dsp', 'x.h'), 8)
        cpu_body = (
            '# cmd: python3 -I kit/tools/gmk.py os-pick --cpu-only --dsp dsp/x.h\n'
            f'# dsp sha256 dsp/x.h={hx}\n'
            'CPU: 1.0% CPU @ 48k\n'
        )
        _put(os.path.join(d, 'evidence', 'cpu_a.txt'), cpu_body)
        return hx, cpu_body

    def test_dsp_stamp_line_uses_given_decisions(self):
        with tempfile.TemporaryDirectory() as d:
            hx, _ = self._make_project(d)
            line = dsp_stamp_line(d, decisions='DECISIONS_alt.md')
            self.assertTrue(line.startswith('# dsp sha256 '), line)
            self.assertIn(f'dsp/x.h={hx}', line)
            self.assertNotIn('several ledgers', line)

    def test_freeze_with_two_decisions_passes_given_to_dsp_stamp_line(self):
        with tempfile.TemporaryDirectory() as d:
            _, cpu_body = self._make_project(d)
            buf = io.StringIO()

            def fake_run(cmd, **kwargs):
                return subprocess.CompletedProcess(
                    cmd, 0, 'bằng chứng  evidence/cpu_a.txt\n=> PASS\n', ''
                )

            with (
                mock.patch.object(freeze.subprocess, 'run', side_effect=fake_run),
                mock.patch.object(freeze, '_rerun_cpu', return_value=(cpu_body, None)),
                mock.patch.object(freeze, '_validate_cpu', return_value=[]),
                mock.patch.object(freeze, '_uncited_bridge', return_value=([], [], [])),
                contextlib.redirect_stdout(buf),
                self.assertRaises(SystemExit) as cm,
            ):
                freeze.cmd_freeze(['--root', d, '--decisions', 'DECISIONS_alt.md'])
            out = buf.getvalue()
            self.assertEqual(cm.exception.code, 0, out)
            self.assertNotIn('several ledgers', out)
            self.assertNotIn('NOT FROZEN', out)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])