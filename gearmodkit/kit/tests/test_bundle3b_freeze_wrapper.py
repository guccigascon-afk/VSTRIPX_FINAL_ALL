#!/usr/bin/env python3
"""TDD tests for Bundle #3B:
  (a) Live `gmk.py freeze --root <two_ledger_copy_of_handwritten_ref> --decisions DECISIONS.md`
      must pass (rc=0, `=> FROZEN`) instead of failing when child evidence re-runs call
      `dsp_stamp_line` / `find_ledger` without knowing `--decisions DECISIONS.md`.
  (b) `wrapper_gate.py` W4c bypass: `GMK_DK_BRIDGE` placed after 500+ bytes of leading comments
      in `dsp/source/CompModel.h` must still be detected by `_bridge_dirs()`.
  (c) `wrapper_gate.py` W2 bypass: loose shadow DSP files named `shadow.bak-2.cpp` or
      `.bak-bypass.h` in `dsp/source/` must NOT be skipped by the loose-file check.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
TOOLS = os.path.join(KIT, 'tools')
GMK = os.path.join(TOOLS, 'gmk.py')
HANDWRITTEN_REF = os.path.join(KIT, '..', 'fixtures', 'handwritten_ref')

if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk.core import dsp_stamp_line, parse_dsp_stamp
from gmk.gate.validators import vst3_sha
from gmk.gate.wrapper_gate import _bridge_dirs, _wrapper_gate, harness_sha, torture_sha


def _wr(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)


def _good_wrapper(project_dir, vst_dir):
    return '\n'.join([
        dsp_stamp_line(project_dir),
        f'# vst3 T.vst3 sha256 {vst3_sha(vst_dir)}',
        f'# callback_rt sha256 {harness_sha()}',
        'PLUGIN = ENGINE to the last bit: 30 settings of 3 control(s), stereo and mono, latency 69',
        'KNOBS do what their names say: drive, output, mix, bypass, 13 settings away from the defaults',
        f'# daw_torture sha256 {torture_sha()}',
        'DAW TORTURE: 4 session(s) of 24 step(s), 1 mode(s): clean',
        '# callback_rt (rc 0)',
        '=> PASS',
    ]) + '\n'


def _make_bridge_project(td):
    p = os.path.join(td, 'proj')
    src = os.path.join(p, 'dsp', 'source')
    vst = os.path.join(p, 'dsp', 'build', 'plugin', 'T.vst3')
    ev = os.path.join(p, 'evidence', 'wrapper.txt')
    dec = '# T\n\n## Gate\n- board: MAIN\n- dsp: dsp/source/CompModel.h\n- dsp_src: dsp/source/*\n'
    _wr(os.path.join(p, 'DECISIONS.md'), dec)
    _wr(os.path.join(src, 'PluginProcessor.cpp'), 'int plugin;\n')
    _wr(os.path.join(src, 'CompModel.h'), '#pragma once\n#define GMK_DK_BRIDGE 1\n')
    _wr(os.path.join(vst, 'x.so'), 'binary')
    _wr(ev, _good_wrapper(p, vst))
    return p, src, vst, ev


class TestBundle3bFreezeWrapper(unittest.TestCase):
    def test_freeze_two_ledger_handwritten_ref_live(self):
        """Live gmk.py freeze on a 2-ledger copy of handwritten_ref with --decisions DECISIONS.md."""
        with tempfile.TemporaryDirectory(prefix='gmk_b3b_freeze_') as td:
            p = os.path.join(td, 'ref')
            shutil.copytree(HANDWRITTEN_REF, p)
            # Add a second ledger so find_ledger(root, None) fails with "several ledgers"
            _wr(os.path.join(p, 'DECISIONS_extra.md'), '# Extra ledger\n\n## Gate\n- board: MAIN\n')
            r = subprocess.run(
                [sys.executable, '-I', GMK, 'freeze', '--root', p, '--decisions', 'DECISIONS.md'],
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=300,
            )
            out = r.stdout + r.stderr
            assert r.returncode == 0, f'Expected rc=0, got rc={r.returncode}:\n{out}'
            assert '=> FROZEN' in r.stdout, f'Expected => FROZEN in stdout:\n{out}'
            assert 'several ledgers' not in out, f'Child command lost --decisions:\n{out}'

    def test_wrapper_gate_w4c_bridge_marker_after_500_bytes(self):
        """W4c: GMK_DK_BRIDGE after 500+ bytes of leading comments must still be detected."""
        with tempfile.TemporaryDirectory(prefix='gmk_b3b_w4c_') as td:
            p, src, _vst, _ev = _make_bridge_project(td)
            padding = '// ' + ('comment ' * 70) + '\n'
            assert len(padding) > 500
            _wr(os.path.join(src, 'CompModel.h'), padding + '#pragma once\n#define GMK_DK_BRIDGE 1\n')
            dirs = _bridge_dirs(p)
            assert dirs, f'Expected _bridge_dirs to detect CompModel.h with marker after 500B comments, got {dirs}'
            # Also verify check --release does NOT silently report NOT CHECKED
            n, bad = _wrapper_gate(p, parse_dsp_stamp(dsp_stamp_line(p)))
            assert n == 1, f'Expected n=1 (dk bridge product detected), got n={n}, bad={bad}'

    def test_wrapper_gate_w2_loose_shadow_bak_and_dot_files(self):
        """W2: shadow.bak-2.cpp and .bak-bypass.h in dsp/source/ must NOT be ignored by loose check."""
        with tempfile.TemporaryDirectory(prefix='gmk_b3b_w2_') as td:
            p, src, vst, ev = _make_bridge_project(td)
            for bad_name in ('shadow.bak-2.cpp', '.bak-bypass.h'):
                shadow_path = os.path.join(src, bad_name)
                _wr(shadow_path, 'int shadow_bypass() { return 0; }\n')
                # Re-stamp wrapper.txt with current dsp_stamp (which ignores .bak- files in dsp_stamp)
                _wr(ev, _good_wrapper(p, vst))
                n, bad = _wrapper_gate(p, parse_dsp_stamp(dsp_stamp_line(p)))
                msg = ' | '.join(bad)
                assert n == 1 and bad and bad_name in msg, (
                    f'Expected loose-file FAIL mentioning {bad_name!r}, got n={n}, bad={bad}'
                )
                os.remove(shadow_path)

    def test_attack_a_env_var_bypass_check_release(self):
        """Attack A: GMK_DECISIONS env var MUST NOT bypass CLI --decisions on check --release."""
        with tempfile.TemporaryDirectory(prefix='gmk_b3b_atk_a_') as td:
            p = os.path.join(td, 'ref')
            shutil.copytree(HANDWRITTEN_REF, p)
            _wr(os.path.join(p, 'DECISIONS_extra.md'), '# Extra ledger\n\n## Gate\n- board: MAIN\n')
            env = {**os.environ, 'GMK_DECISIONS': 'DECISIONS.md'}
            r = subprocess.run(
                [sys.executable, '-I', GMK, 'check', '--release', '--root', p],
                env=env,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=120,
            )
            out = r.stdout + r.stderr
            assert r.returncode == 1, f'Attack A bypassed check --release! Expected rc=1, got rc={r.returncode}:\n{out}'
            assert 'several ledgers' in out, f'Expected "several ledgers" in output, got:\n{out}'

    def test_attack_c_env_var_bypass_freeze(self):
        """Attack C: GMK_DECISIONS env var MUST NOT bypass CLI --decisions on freeze."""
        with tempfile.TemporaryDirectory(prefix='gmk_b3b_atk_c_') as td:
            p = os.path.join(td, 'ref')
            shutil.copytree(HANDWRITTEN_REF, p)
            _wr(os.path.join(p, 'DECISIONS_extra.md'), '# Extra ledger\n\n## Gate\n- board: MAIN\n')
            env = {**os.environ, 'GMK_DECISIONS': 'DECISIONS.md'}
            r = subprocess.run(
                [sys.executable, '-I', GMK, 'freeze', '--root', p],
                env=env,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=120,
            )
            out = r.stdout + r.stderr
            assert r.returncode == 1, f'Attack C bypassed freeze! Expected rc=1, got rc={r.returncode}:\n{out}'
            assert 'NOT FROZEN' in out, f'Expected "NOT FROZEN" in output, got:\n{out}'


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
