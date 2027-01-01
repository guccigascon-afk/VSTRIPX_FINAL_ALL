#!/usr/bin/env python3
"""Regression tests for FACTORY-2 A9-CORE-B6 hardening fixes."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
TOOLS = os.path.join(KIT, 'tools')
AUDIT_NETLIST = os.path.join(TOOLS, 'audit_netlist.py')
BUNDLE_RUNTIME = os.path.join(TOOLS, 'bundle_runtime.py')
GEN_CONSTS = os.path.join(TOOLS, 'gen_consts.py')
GMK = os.path.join(TOOLS, 'gmk.py')

GOOD_NET = (
    'R1 R 1k 1=IN 2=OUT\n'
    'R2 R 2k 1=OUT 2=IN\n'
)


def _load_tool(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(script, *args, cwd=None):
    return subprocess.run(
        [sys.executable, '-I', script, *args],
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        cwd=cwd,
        timeout=20,
    )


class AuditNetlistHardeningTests(unittest.TestCase):
    def test_missing_golden_value_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            net = os.path.join(d, 'a.net')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(GOOD_NET)
            r = _run(AUDIT_NETLIST, net, '--golden')
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn('FAIL', r.stderr)
            self.assertNotIn('Traceback', r.stderr)

    def test_missing_report_value_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            net = os.path.join(d, 'a.net')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(GOOD_NET)
            r = _run(AUDIT_NETLIST, net, '--golden', net, '--report')
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn('FAIL', r.stderr)
            self.assertNotIn('Traceback', r.stderr)

    def test_missing_netlist_file_clean_fail_no_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            missing = os.path.join(d, 'does_not_exist.net')
            r = _run(AUDIT_NETLIST, missing)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('unavailable', r.stdout)
            self.assertIn('FAIL', r.stdout)
            self.assertNotIn('Traceback', r.stderr + r.stdout)

    def test_missing_golden_file_clean_fail_no_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            net = os.path.join(d, 'a.net')
            missing = os.path.join(d, 'missing_golden.net')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(GOOD_NET)
            r = _run(AUDIT_NETLIST, net, '--golden', missing)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('unavailable', r.stdout)
            self.assertIn('FAIL', r.stdout)
            self.assertNotIn('Traceback', r.stderr + r.stdout)

    def test_missing_and_non_utf8_report_clean_fail_no_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            net = os.path.join(d, 'a.net')
            bad_rep = os.path.join(d, 'bad.md')
            missing_rep = os.path.join(d, 'nope.md')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(GOOD_NET)
            with open(bad_rep, 'wb') as f:
                f.write(b'\xff\xfe\x00\x80')
            for rp in (missing_rep, bad_rep):
                r = _run(AUDIT_NETLIST, net, '--golden', net, '--report', rp)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn('FAIL', r.stdout)
                self.assertNotIn('Traceback', r.stderr + r.stdout)

    def test_report_refs_rejects_reversed_range(self):
        mod = _load_tool('audit_netlist_under_test', AUDIT_NETLIST)
        with tempfile.TemporaryDirectory() as d:
            rp = os.path.join(d, 'REPORT.md')
            with open(rp, 'w', encoding='utf-8') as f:
                f.write('## Thay \u0111\u1ed5i\n| Ref | Note |\n|---|---|\n| R5-R3 | bad |\n')
            with self.assertRaises(ValueError):
                mod.report_refs(rp)


class BundleRuntimeHardeningTests(unittest.TestCase):
    def test_unknown_flag_and_positional_exit_2(self):
        r1 = _run(BUNDLE_RUNTIME, '--bogus')
        self.assertEqual(r1.returncode, 2, r1.stdout + r1.stderr)
        self.assertIn('unknown argument', r1.stderr)

        r2 = _run(BUNDLE_RUNTIME, 'unexpected_pos')
        self.assertEqual(r2.returncode, 2, r2.stdout + r2.stderr)
        self.assertIn('unknown argument', r2.stderr)

    def test_missing_parts_dir_oserror_returns_1(self):
        mod = _load_tool('bundle_runtime_missing_dir', BUNDLE_RUNTIME)
        with tempfile.TemporaryDirectory() as d:
            missing = os.path.join(d, 'no_such_parts_dir')
            out = os.path.join(d, 'gmk_dk_runtime.h')
            with mock.patch.object(mod, 'PARTS_DIR', missing), \
                 mock.patch.object(mod, 'OUT_PATH', out):
                rc = mod.main(['--check'])
            self.assertEqual(rc, 1)

    def test_oserror_in_build_returns_1_cleanly(self):
        mod = _load_tool('bundle_runtime_under_test', BUNDLE_RUNTIME)
        with mock.patch.object(mod, 'build_bundle_bytes', side_effect=OSError('disk read error')):
            rc = mod.main([])
        self.assertEqual(rc, 1)

    def test_atomic_write_cleans_temp_on_replace_failure(self):
        mod = _load_tool('bundle_runtime_atomic_test', BUNDLE_RUNTIME)
        with tempfile.TemporaryDirectory() as d:
            parts = os.path.join(d, 'dk_rt')
            os.makedirs(parts)
            with open(os.path.join(parts, '01.h'), 'wb') as f:
                f.write(b'// part1\n')
            out = os.path.join(d, 'gmk_dk_runtime.h')
            with open(out, 'wb') as f:
                f.write(b'// original\n')
            with mock.patch.object(mod, 'PARTS_DIR', parts), \
                 mock.patch.object(mod, 'OUT_PATH', out), \
                 mock.patch.object(mod.os, 'replace', side_effect=OSError('replace denied')):
                rc = mod.main([])
            self.assertEqual(rc, 1)
            with open(out, 'rb') as f:
                self.assertEqual(f.read(), b'// original\n')
            leftover = [n for n in os.listdir(d) if n != 'dk_rt' and n != 'gmk_dk_runtime.h']
            self.assertEqual(leftover, [])


class GenConstsHardeningTests(unittest.TestCase):
    def test_missing_flag_value_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            net = os.path.join(d, 'a.net')
            out = os.path.join(d, 'out.h')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(GOOD_NET)
            for flag in ('--board', '--name', '--ns'):
                r = _run(GEN_CONSTS, net, out, flag)
                self.assertEqual(r.returncode, 2, f'{flag}: {r.stdout}{r.stderr}')
                self.assertIn('FAIL', r.stderr)
                self.assertNotIn('Traceback', r.stderr)

    def test_duplicate_or_empty_flag_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            net = os.path.join(d, 'a.net')
            out = os.path.join(d, 'out.h')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(GOOD_NET)
            r_dup = _run(GEN_CONSTS, net, out, '--ns', 'a', '--ns', 'b')
            self.assertEqual(r_dup.returncode, 2, r_dup.stdout + r_dup.stderr)
            r_emp = _run(GEN_CONSTS, net, out, '--ns', '')
            self.assertEqual(r_emp.returncode, 2, r_emp.stdout + r_emp.stderr)

    def test_render_rejects_invalid_namespace(self):
        mod = _load_tool('gen_consts_ns_test', GEN_CONSTS)
        with tempfile.TemporaryDirectory() as d:
            net = os.path.join(d, 'a.net')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(GOOD_NET)
            for bad_ns in ('123bad', 'foo;bar', 'foo::', '::foo', 'foo bar'):
                with self.assertRaises(ValueError, msg=bad_ns):
                    mod.render(net, ns=bad_ns)
            ok = mod.render(net, ns='gmk::net_1')
            self.assertIn('namespace gmk::net_1 {', ok)

    def test_render_rejects_non_finite_value(self):
        mod = _load_tool('gen_consts_inf_test', GEN_CONSTS)
        fake = ({'R1': float('inf')}, set(), [], {'R1': 'inf'})
        with mock.patch.object(mod.check_sync, 'netlist', return_value=fake):
            with self.assertRaises(ValueError):
                mod.render('dummy.net')

    def test_missing_netlist_and_unwritable_output_clean_fail(self):
        with tempfile.TemporaryDirectory() as d:
            missing = os.path.join(d, 'missing.net')
            out = os.path.join(d, 'out.h')
            r1 = _run(GEN_CONSTS, missing, out)
            self.assertEqual(r1.returncode, 1, r1.stdout + r1.stderr)
            self.assertIn('FAIL', r1.stderr)
            self.assertNotIn('Traceback', r1.stderr)

            net = os.path.join(d, 'a.net')
            with open(net, 'w', encoding='utf-8') as f:
                f.write(GOOD_NET)
            bad_out = os.path.join(d, 'no_such_dir', 'out.h')
            r2 = _run(GEN_CONSTS, net, bad_out)
            self.assertEqual(r2.returncode, 1, r2.stdout + r2.stderr)
            self.assertIn('FAIL', r2.stderr)
            self.assertNotIn('Traceback', r2.stderr)


class GmkHardeningTests(unittest.TestCase):
    def test_duplicate_timeout_flags_rejected(self):
        r1 = _run(GMK, '--timeout', '10', '--timeout', '20', 'version')
        self.assertEqual(r1.returncode, 3, r1.stdout + r1.stderr)
        self.assertIn('FAIL', r1.stderr)

        r2 = _run(GMK, '--timeout=10', '--timeout=20', 'version')
        self.assertEqual(r2.returncode, 3, r2.stdout + r2.stderr)
        self.assertIn('FAIL', r2.stderr)

        r3 = _run(GMK, '--timeout', '10', '--timeout=20', 'version')
        self.assertEqual(r3.returncode, 3, r3.stdout + r3.stderr)
        self.assertIn('FAIL', r3.stderr)

    def test_timeout_parsing_stops_before_double_dash(self):
        r = _run(GMK, 'version', '--', '--timeout')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_audit_diff_header_guards_sha_oserror(self):
        with open(GMK, 'r', encoding='utf-8') as f:
            src = f.read()
        self.assertIn('except OSError:', src)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
