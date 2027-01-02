#!/usr/bin/env python3
"""M2 Item 8 & Item 9 (Gate) tests:
- Item 8: Regression tests for extra/s1_check.py cmd_lvs:
  1) Fake netgen-lvs shim verifies absolute forward-slash paths inside `{...} top`.
  2) Real netgen-lvs passes matching netlists (rc=0, => PASS lvs) and fails mismatched netlists (rc=1, => FAIL lvs).
- Item 9 (Gate): validators._validate_pluginval rejects logs where vst3 validator was skipped.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), 'tools')
S1_CHECK = os.path.join(TOOLS, 'extra', 's1_check.py')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk.gate import validators as _validators
from gmk.gate.validators import _validate_pluginval, vst3_sha


def _run_lvs(*args, env=None):
    return subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', S1_CHECK, 'lvs', *args],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        env=env, timeout=120,
    )


class TestCmdLvsRegression(unittest.TestCase):
    def _write_matching_pair(self, td):
        a = os.path.join(td, 'a.net')
        b = os.path.join(td, 'b.net')
        with open(a, 'w', encoding='utf-8') as f:
            f.write(
                '.section MAIN 1\n'
                'R1 R 10k 1=IN 2=MID\n'
                'R2 R 10k 1=MID 2=GND\n'
                'C1 C 100n 1=MID 2=OUT\n'
            )
        # Same topology, renamed nets (so one_reading recognizes two independent readings)
        with open(b, 'w', encoding='utf-8') as f:
            f.write(
                '.section MAIN 1\n'
                'R1 R 10k 1=SIG_IN 2=NODE_M\n'
                'R2 R 10k 1=NODE_M 2=0V\n'
                'C1 C 100n 1=NODE_M 2=SIG_OUT\n'
            )
        return a, b

    def _write_mismatched_pair(self, td):
        a = os.path.join(td, 'a.net')
        b = os.path.join(td, 'b.net')
        with open(a, 'w', encoding='utf-8') as f:
            f.write(
                '.section MAIN 1\n'
                'R1 R 10k 1=IN 2=MID\n'
                'R2 R 10k 1=MID 2=GND\n'
            )
        with open(b, 'w', encoding='utf-8') as f:
            f.write(
                '.section MAIN 1\n'
                'R1 R 10k 1=SIG_IN 2=NODE_M\n'
                'R2 R 22k 1=NODE_M 2=0V\n'
            )
        return a, b

    def test_cmd_lvs_passes_abs_forward_slash_braced_paths_to_netgen(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_lvs_shim_') as td:
            a, b = self._write_matching_pair(td)
            log_file = os.path.join(td, 'argv.json')
            shim_dir = os.path.join(td, 'bin')
            os.makedirs(shim_dir)
            shim = os.path.join(shim_dir, 'netgen-lvs')
            with open(shim, 'w', encoding='utf-8') as f:
                f.write(
                    '#!/usr/bin/env python3\n'
                    'import json, sys\n'
                    f'open({log_file!r}, "w").write(json.dumps(sys.argv[1:]))\n'
                    'print("Result: Circuits match uniquely.")\n'
                )
            os.chmod(shim, os.stat(shim).st_mode | stat.S_IXUSR)
            env = dict(os.environ, PATH=shim_dir + os.pathsep + os.environ.get('PATH', ''))
            r = _run_lvs(a, b, env=env)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, f'out={out}')
            self.assertIn('=> PASS lvs', out)
            with open(log_file, encoding='utf-8') as f:
                argv = json.load(f)
            self.assertEqual(argv[:2], ['-batch', 'lvs'])
            for idx in (2, 3):
                m = re.fullmatch(r'\{(.+)\} top', argv[idx])
                self.assertIsNotNone(m, f'arg[{idx}] not braced top: {argv[idx]!r}')
                p = m.group(1)
                self.assertTrue(os.path.isabs(p), f'not abs: {p!r}')
                self.assertNotIn('\\', p, f'backslash in path: {p!r}')
            for idx in (4, 5):
                self.assertTrue(os.path.isabs(argv[idx]), f'not abs: {argv[idx]!r}')
                self.assertNotIn('\\', argv[idx], f'backslash in path: {argv[idx]!r}')

    def test_cmd_lvs_real_netgen_match_and_mismatch(self):
        self.assertIsNotNone(shutil.which('netgen-lvs'), 'netgen-lvs must be installed on PATH')
        with tempfile.TemporaryDirectory(prefix='gmk_m2_lvs_real_') as td:
            a, b = self._write_matching_pair(td)
            r_ok = _run_lvs(a, b)
            out_ok = r_ok.stdout + r_ok.stderr
            self.assertEqual(r_ok.returncode, 0, f'Expected PASS lvs, got rc={r_ok.returncode}: {out_ok}')
            self.assertIn('=> PASS lvs', out_ok)

            a2, b2 = self._write_mismatched_pair(td)
            r_bad = _run_lvs(a2, b2)
            out_bad = r_bad.stdout + r_bad.stderr
            self.assertEqual(r_bad.returncode, 1, f'Expected FAIL lvs, got rc={r_bad.returncode}: {out_bad}')
            self.assertIn('=> FAIL lvs', out_bad)


class TestPluginvalVst3ValidatorGate(unittest.TestCase):
    def test_pluginval_with_vst3_validator_clean_passes(self):
        body = (
            '# vst3 MyPlugin.vst3 sha256 0123456789abcdef\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Strictness level: 10\n'
            'Running vst3 validator...\n'
            'SUCCESS\n'
        )
        errs = _validate_pluginval(body, 'evidence/pluginval.txt')
        self.assertEqual(errs, [], f'Unexpected errors: {errs}')

    def test_pluginval_skipping_vst3_validator_is_rejected(self):
        body = (
            '# vst3 MyPlugin.vst3 sha256 0123456789abcdef\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Strictness level: 10\n'
            "INFO: Skipping vst3 validator as validator path hasn't been set\n"
            'SUCCESS\n'
        )
        errs = _validate_pluginval(body, 'evidence/pluginval.txt')
        self.assertTrue(errs, 'Expected error when vst3 validator is skipped')
        joined = ' | '.join(errs)
        self.assertIn('--vst3validator', joined)

    def _make_plugin_and_log(self, root, name, log_rel, strictness=10, success=True):
        vst3 = os.path.join(root, name)
        with open(vst3, 'wb') as f:
            f.write(b'\x7fELF' + name.encode('utf-8'))
        sha = vst3_sha(vst3)
        lines = [
            f'# vst3 {name} sha256 {sha}',
            f'Started validating: {vst3}',
            f'Strictness level: {strictness}',
            'Running vst3 validator...',
        ]
        if success:
            lines.append('SUCCESS')
        body = '\n'.join(lines) + '\n'
        log_path = os.path.join(root, log_rel)
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, 'w', encoding='utf-8') as f:
            f.write(body)
        return vst3, log_path, body

    def test_pluginval_strictness_9_fails_and_10_passes(self):
        body_9 = (
            '# vst3 MyPlugin.vst3 sha256 0123456789abcdef\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Strictness level: 9\n'
            'Running vst3 validator...\n'
            'SUCCESS\n'
        )
        errs_9 = _validate_pluginval(body_9, 'evidence/pluginval.txt')
        self.assertTrue(errs_9, 'Expected strictness 9 to fail')
        self.assertIn('strictness 10 SUCCESS', ' | '.join(errs_9))

        body_10 = body_9.replace('Strictness level: 9', 'Strictness level: 10')
        errs_10 = _validate_pluginval(body_10, 'evidence/pluginval.txt')
        self.assertEqual(errs_10, [], f'Expected strictness 10 to pass, got: {errs_10}')

    def test_pluginval_missing_success_fails(self):
        body_no_success = (
            '# vst3 MyPlugin.vst3 sha256 0123456789abcdef\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Strictness level: 10\n'
            'Running vst3 validator...\n'
        )
        errs = _validate_pluginval(body_no_success, 'evidence/pluginval.txt')
        self.assertTrue(errs, 'Expected missing SUCCESS to fail')
        joined = ' | '.join(errs)
        self.assertIn('strictness 10 SUCCESS', joined)
        self.assertIn('no SUCCESS after', joined)

    def test_pluginval_recursive_passes_each_file_basename(self):
        with tempfile.TemporaryDirectory(prefix='gmk_k4_pv_') as td:
            _, log_a, body_a = self._make_plugin_and_log(
                td, 'Alpha.vst3', os.path.join('evidence', 'pluginval_alpha.txt')
            )
            _, log_b, _ = self._make_plugin_and_log(
                td, 'Beta.vst3', os.path.join('evidence', 'sub', 'pluginval_beta.log')
            )
            seen_bns = []
            orig = _validators._validate_pluginval

            def spy(body, bn, root=None):
                if root is None:
                    seen_bns.append(bn)
                return orig(body, bn, root=root)

            with mock.patch.object(_validators, '_validate_pluginval', side_effect=spy):
                errs = _validators._validate_pluginval(body_a, 'caller/pluginval_alpha.txt', root=td)

            self.assertEqual(errs, [], f'Unexpected errors for valid multi-plugin logs: {errs}')
            expected = {os.path.basename(log_a), os.path.basename(log_b)}
            self.assertEqual(
                set(seen_bns), expected,
                f'Recursive _validate_pluginval must receive os.path.basename(f)={sorted(expected)}, got {seen_bns!r}',
            )
            self.assertNotIn('caller/pluginval_alpha.txt', seen_bns)

    def test_pluginval_multifile_invalid_sibling_reports_untested(self):
        with tempfile.TemporaryDirectory(prefix='gmk_k4_pv_bad_') as td:
            _, _, body_a = self._make_plugin_and_log(
                td, 'Alpha.vst3', os.path.join('evidence', 'pluginval_alpha.txt'), strictness=10, success=True
            )
            self._make_plugin_and_log(
                td, 'Beta.vst3', os.path.join('evidence', 'pluginval_beta.txt'), strictness=9, success=True
            )
            errs = _validate_pluginval(body_a, 'evidence/pluginval_alpha.txt', root=td)
            self.assertTrue(errs, 'Expected invalid sibling log to leave Beta.vst3 untested')
            self.assertIn('Beta.vst3', ' | '.join(errs))
            self.assertIn('never tested', ' | '.join(errs))


    def test_pluginval_multirun_missing_strictness_in_second_run_fails(self):
        body = (
            '# vst3 MyPlugin.vst3 sha256 0123456789abcdef\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Strictness level: 10\n'
            'SUCCESS\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Running vst3 validator...\n'
            'SUCCESS\n'
        )
        errs = _validate_pluginval(body, 'evidence/pluginval.txt')
        self.assertTrue(errs, 'Expected run 2 without Strictness level: 10 to fail')

    def test_pluginval_multirun_missing_success_in_second_run_fails(self):
        body = (
            '# vst3 MyPlugin.vst3 sha256 0123456789abcdef\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Strictness level: 10\n'
            'SUCCESS\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Strictness level: 10\n'
            'Running vst3 validator...\n'
        )
        errs = _validate_pluginval(body, 'evidence/pluginval.txt')
        self.assertTrue(errs, 'Expected run 2 without SUCCESS to fail')

    def test_pluginval_preamble_10_run2_missing_strictness_fails(self):
        body = (
            '# vst3 Foo.vst3 sha256 0123456789abcdef\n'
            '# vst3 Bar.vst3 sha256 0123456789abcdef\n'
            'Strictness level: 10\n'
            'Started validating: /tmp/Foo.vst3\n'
            'Strictness level: 10\n'
            'SUCCESS\n'
            'Started validating: /tmp/Bar.vst3\n'
            'Running vst3 validator...\n'
            'SUCCESS\n'
        )
        errs = _validate_pluginval(body, 'evidence/pluginval.txt')
        self.assertTrue(errs, 'Expected run 2 without Strictness level: 10 to fail even with preamble 10')
        self.assertIn('Bar.vst3', ' | '.join(errs))

    def test_pluginval_multirun_both_complete_passes(self):
        body = (
            '# vst3 MyPlugin.vst3 sha256 0123456789abcdef\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Strictness level: 10\n'
            'SUCCESS\n'
            'Started validating: /tmp/MyPlugin.vst3\n'
            'Strictness level: 10\n'
            'SUCCESS\n'
        )
        errs = _validate_pluginval(body, 'evidence/pluginval.txt')
        self.assertEqual(errs, [], f'Expected 2 valid runs to pass, got: {errs}')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])

