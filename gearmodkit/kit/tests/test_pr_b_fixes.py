#!/usr/bin/env python3
"""Unit tests for PR-B bug fixes and friction reductions.
Compatible with selftest_standalone(): accepts optional sys.argv[1] = path/to/gmk.py.
Usage: python3 -X utf8 -I gearmodkit/kit/tests/test_pr_b_fixes.py [<path/to/gmk.py>]
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

_HERE = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_GMK = os.path.normpath(os.path.join(_HERE, '..', 'tools', 'gmk.py'))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else _DEFAULT_GMK
TOOLS = os.path.dirname(GMK)
KIT = os.path.dirname(TOOLS)
BUNDLE = os.path.join(TOOLS, 'bundle_runtime.py')

if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk.gate import commands as gmk_commands
from gmk.gate import s1_gate as gmk_s1_gate
from gmk import selftest as gmk_selftest
from gmk import sources as gmk_sources


def _load_bundle_module():
    spec = importlib.util.spec_from_file_location('bundle_runtime', BUNDLE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestBundleRuntime(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_prb_br_')
        self.br = _load_bundle_module()

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run(
            [sys.executable, '-X', 'utf8', '-I', BUNDLE, *args],
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30,
        )

    def test_check_root_missing_value_rejected(self):
        r = self._run('--check', '--root')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('--root', r.stderr + r.stdout)

    def test_check_root_flag_like_value_rejected(self):
        r = self._run('--check', '--root', '--sync')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('--root', r.stderr + r.stdout)

    def test_check_root_matching_vendored_copies_pass(self):
        data = self.br.build_bundle_bytes()
        for rel in self.br.VENDORED_COPIES:
            dst = os.path.join(self.td, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as f:
                f.write(data)
        r = self._run('--check', '--root', self.td)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('PASS', r.stdout)

    def test_check_root_stale_vendored_copy_fails(self):
        data = self.br.build_bundle_bytes()
        rel = self.br.VENDORED_COPIES[0]
        dst = os.path.join(self.td, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as f:
            f.write(data + b'\n// stale\n')
        r = self._run('--check', '--root', self.td)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('stale', (r.stdout + r.stderr).lower())
        self.assertIn(os.path.basename(rel), r.stdout + r.stderr)

    def test_check_copy_with_crlf_is_the_same_header(self):
        dst = os.path.join(self.td, self.br.VENDORED_COPIES[0])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as f:
            f.write(self.br.build_bundle_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
        r = self._run('--check', '--root', self.td)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_root_that_is_no_directory_rejected(self):
        for mode in ('--check', '--sync'):
            r = self._run(mode, '--root', os.path.join(self.td, 'nowhere'))
            self.assertNotEqual(r.returncode, 0, mode)
            self.assertIn('nowhere', r.stderr)


class TestGapUnwrittenDecimal(unittest.TestCase):
    def test_round_half_up_1_25_matches_1_3(self):
        # Float round(1.25, 1) == 1.2 in Python (banker's rounding);
        # Decimal ROUND_HALF_UP quantizes 1.25 -> 1.3.
        report = '=> MODEL GAP: H2 1.25 dB\n'
        ledger = '- MODEL GAP: H2 1.3 dB (recorded)\n'
        self.assertEqual(gmk_commands.gap_unwritten(report, ledger), [])

    def test_round_half_up_2_35_matches_2_4(self):
        report = '=> MODEL GAP: response 2.35 dB\n'
        ledger = '- MODEL GAP: response 2.4 dB (recorded)\n'
        self.assertEqual(gmk_commands.gap_unwritten(report, ledger), [])

    def test_mismatch_still_reported(self):
        report = '=> MODEL GAP: H2 1.25 dB\n'
        ledger = '- MODEL GAP: H2 1.1 dB (recorded)\n'
        self.assertEqual(gmk_commands.gap_unwritten(report, ledger), ['1.25'])


class TestCmdLockGuards(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_prb_lk_')
        os.makedirs(os.path.join(self.td, 'netlist'), exist_ok=True)
        with open(os.path.join(self.td, 'DECISIONS.md'), 'w', encoding='utf-8') as f:
            f.write('## Gate\n- board: MAIN\n\n## Netlist (nguồn duy nhất)\n\n## Block\n')

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run(
            [sys.executable, '-X', 'utf8', '-I', GMK, 'lock', *args],
            cwd=self.td, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30,
        )

    def test_missing_or_flaglike_option_values_rejected(self):
        cases = [
            ('netlist/a.net', '--name'),
            ('netlist/a.net', '--name', '--root', '.'),
            ('netlist/a.net', '--name', ''),
            ('netlist/a.net', '--root'),
            ('netlist/a.net', '--root', '--name', 'R1'),
            ('netlist/a.net', '--root', ''),
            ('netlist/a.net', '--decisions'),
            ('netlist/a.net', '--decisions', '--name', 'R1'),
            ('netlist/a.net', '--decisions', ''),
            ('netlist/a.net', '--note'),
            ('netlist/a.net', '--note', '--name', 'R1'),
            ('netlist/a.net', '--note', ''),
        ]
        for args in cases:
            with self.subTest(args=args):
                r = self._run(*args)
                self.assertNotEqual(r.returncode, 0, f'expected FAIL for {args}')
                self.assertNotIn('Traceback', r.stderr)

    def test_missing_netlist_rejected_before_reading_ledger(self):
        # Remove DECISIONS.md so we verify missing netlist is reported first.
        os.remove(os.path.join(self.td, 'DECISIONS.md'))
        r = self._run('netlist/does_not_exist.net', '--name', 'R1')
        self.assertNotEqual(r.returncode, 0)
        out = r.stdout + r.stderr
        self.assertNotIn('Traceback', out)
        self.assertIn('does_not_exist.net', out)
        self.assertNotIn('DECISIONS', out)

    def test_note_text_reaches_the_change_table(self):
        net = '.section MAIN 1\nJ1 EDGE T 1=IN 2=OUT 3=0V\nR1 R %s 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\n'
        for name, val, extra in (('R1', '10k', ()), ('R2', '12k', ('--note', 'read twice 7f3a'))):
            with open(os.path.join(self.td, 'netlist', name + '.net'), 'w', encoding='utf-8') as f:
                f.write(net % val)
            r = self._run(f'netlist/{name}.net', '--name', name, *extra)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.td, 'DECISIONS.md'), encoding='utf-8') as f:
            rows = [l for l in f if 'R1' in l and '12k' in l]
        self.assertTrue(rows and 'read twice 7f3a' in rows[0], rows)


class TestSourcesFetchUAAndGuards(unittest.TestCase):
    def _fetch(self, ua):
        """a real capture, with the network replaced: -> (user agents sent, evidence text)"""
        seen = []
        def fake_get(url, agent, timeout=40, **k):
            seen.append(agent)
            return 200, 'text/plain', ('measured on the bench with a sine of 1 kHz. ' * 60).encode()
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(os.environ, {'GMK_FETCH_UA': ua}), mock.patch.object(gmk_sources, '_http_get', side_effect=fake_get):
            gmk_sources._src_fetch_cmd(td, ['web', 'https://example.com/p', '--quote', 'measured on the bench with a sine of 1 kHz.'])
            ev = os.path.join(td, 'sources', 'ev'); fn = [f for f in os.listdir(ev) if f.endswith('.txt')][0]
            with open(os.path.join(ev, fn), encoding='utf-8') as f:
                return seen, f.read()

    def test_a_changed_user_agent_is_sent_and_written_in_the_evidence(self):
        seen, ev = self._fetch('Custom Browser/9.9')
        self.assertEqual(set(seen), {'Custom Browser/9.9'})
        self.assertIn('ua="Custom Browser/9.9"', ev.split('# ---')[0])

    def test_the_default_user_agent_names_the_kit(self):
        seen, ev = self._fetch('')
        self.assertEqual(set(seen), {'gmk-sources/1.0'})
        self.assertNotIn('ua=', ev.split('# ---')[0])

    def test_fetch_ua_env_and_fallback(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('GMK_FETCH_UA', None)
            self.assertEqual(gmk_sources._fetch_ua(), gmk_sources._UA_DEFAULT)
        with mock.patch.dict(os.environ, {'GMK_FETCH_UA': 'custom-ua/2.0'}, clear=False):
            self.assertEqual(gmk_sources._fetch_ua(), 'custom-ua/2.0')
        with mock.patch.dict(os.environ, {'GMK_FETCH_UA': '   '}, clear=False):
            self.assertEqual(gmk_sources._fetch_ua(), gmk_sources._UA_DEFAULT)

    def test_fetch_ua_used_by_save_imgs_and_robots_ok(self):
        seen_uas = []

        def fake_get(url, ua, timeout=40, **k):
            seen_uas.append(ua)
            return 404, '', b''

        with mock.patch.dict(os.environ, {'GMK_FETCH_UA': 'gmk-test-agent/9.9'}, clear=False):
            with mock.patch.object(gmk_sources, '_http_get', side_effect=fake_get):
                gmk_sources._robots_ok('https://example.com/page')
                gmk_sources._src_save_imgs(tempfile.gettempdir(), 'S001', 'https://example.com', ['a.png'])
        self.assertEqual(seen_uas, ['gmk-test-agent/9.9', 'gmk-test-agent/9.9'])

    def test_sources_missing_option_values_rejected(self):
        cases = [
            ('sources', 'grep', '--plan'),
            ('sources', 'grep', '--plan', '--root', '.'),
            ('sources', 'fetch', 'web', 'https://example.com', '--plan'),
            ('sources', 'fetch', 'web', 'https://example.com', '--quote'),
            ('sources', 'fetch', 'web', 'https://example.com', '--quote', '--plan', 'P0001'),
            ('sources', 'log', 'project', 'q', '--note'),
            ('sources', 'log', 'project', 'q', '--plan'),
            ('sources', 'add', 's1', 'https://example.com', '--page'),
            ('sources', 'add', 's1', 'https://example.com', '--note'),
        ]
        for args in cases:
            with self.subTest(args=args):
                r = subprocess.run(
                    [sys.executable, '-X', 'utf8', '-I', GMK, *args],
                    capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30,
                )
                self.assertNotEqual(r.returncode, 0, f'expected FAIL for {args}')
                out = r.stdout + r.stderr
                self.assertNotIn('Traceback', out)
                self.assertNotIn('IndexError', out)


class TestS1GateOpCompareForwarding(unittest.TestCase):
    def test_op_compare_forwards_models_and_map_when_absent(self):
        calls = []

        def fake_tool(root, script, *args):
            calls.append((script, args))
            return 0, ['PASS'], ''

        cfg = {
            'board': ['MAIN'],
            'op_args': ['tp.tsv'],
            'lib': ['spice/models.lib'],
            'map': ['sync_map.tsv', 'extra_map.tsv'],
        }
        with mock.patch.object(gmk_s1_gate, '_tool', side_effect=fake_tool):
            res = gmk_s1_gate.s1_evidence('/tmp/fake_root', cfg, '', 'netlist/T.net', which=('op-compare',))
        self.assertEqual(res[0][1], 'PASS')
        self.assertEqual(len(calls), 1)
        args = calls[0][1]
        self.assertIn('--models', args)
        self.assertEqual(args[args.index('--models') + 1], 'spice/models.lib')
        self.assertIn('--map', args)
        self.assertEqual(args[args.index('--map') + 1], 'sync_map.tsv,extra_map.tsv')
        self.assertIn('--board', args)

    def test_op_compare_does_not_duplicate_existing_models_or_map(self):
        calls = []

        def fake_tool(root, script, *args):
            calls.append((script, args))
            return 0, ['PASS'], ''

        cfg = {
            'board': ['MAIN'],
            'op_args': ['tp.tsv', '--models', 'custom.lib', '--map', 'custom.tsv'],
            'lib': ['spice/models.lib'],
            'map': ['sync_map.tsv'],
        }
        with mock.patch.object(gmk_s1_gate, '_tool', side_effect=fake_tool):
            gmk_s1_gate.s1_evidence('/tmp/fake_root', cfg, '', 'netlist/T.net', which=('op-compare',))
        args = calls[0][1]
        self.assertEqual(args.count('--models'), 1)
        self.assertEqual(args[args.index('--models') + 1], 'custom.lib')
        self.assertEqual(args.count('--map'), 1)
        self.assertEqual(args[args.index('--map') + 1], 'custom.tsv')


class TestSelftestHeavyTests(unittest.TestCase):
    def test_release_attacks_in_heavy_tests(self):
        self.assertIn('test_release_attacks.py', gmk_selftest.HEAVY_TESTS)

    def test_a_test_over_its_time_fails_by_name_and_leaves_the_others(self):
        with tempfile.TemporaryDirectory() as td:
            for f, body in (('test_slow.py', 'import time; print("step 7", flush=True); time.sleep(30)'), ('test_ok.py', 'pass')):
                with open(os.path.join(td, f), 'w', encoding='utf-8') as fh:
                    fh.write(body)
            with mock.patch.object(gmk_selftest, 'TEST_LIMIT_S', 2, create=True):
                got = [gmk_selftest._run_one_standalone_test((f, os.path.join(td, f), GMK, td)) for f in ('test_slow.py', 'test_ok.py')]
        self.assertEqual([(f, ok) for f, ok, _ in got], [('test_slow.py', False), ('test_ok.py', True)])
        self.assertIn('2 s', got[0][2]); self.assertIn('step 7', got[0][2])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
