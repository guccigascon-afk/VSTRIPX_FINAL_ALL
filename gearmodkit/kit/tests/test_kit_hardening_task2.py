#!/usr/bin/env python3
"""TDD tests for PR #67 Task 2: kit hardening (audit-4b, os-pick, doctor, digitize)."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, '..', 'tools'))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import admin, audit, digitize, ospick


class TestAudit4bAllBoQuaFailClosed(unittest.TestCase):
    def test_single_quiet_level_all_bo_qua_fails_closed(self):
        td = tempfile.mkdtemp(prefix='gmk_t2_a4b_')
        self.addCleanup(shutil.rmtree, td, ignore_errors=True)
        net = os.path.join(td, 't.net')
        lib = os.path.join(td, 'm.lib')
        prod = os.path.join(td, 'prod.wav')
        with open(net, 'w', encoding='utf-8') as f:
            f.write('R1 R 1k 1=IN 2=OUT\n')
        with open(lib, 'w', encoding='utf-8') as f:
            f.write('* empty\n')
        from scipy.io import wavfile
        fs = 48000
        n = fs // 8
        t = np.arange(n) / fs
        wavfile.write(prod, fs, (0.001 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32))

        class FakeModel:
            stats = {'fail': 0}
            dc_ok = True
            def set_fs(self, _fs): pass
            def run(self, x): return x
            def drive_warn(self): return []

        buf = io.StringIO()
        with (
            mock.patch.object(audit, 'dk_setup', return_value={'model': FakeModel(), 'unsup': []}),
            mock.patch.object(audit, 'cmd_ear', side_effect=['PASS', 'BỎ QUA']),
            mock.patch.object(audit, 'loudest', return_value=None),
            mock.patch.object(audit, 'harmonics', return_value=([], [])),
            mock.patch.object(audit, 'dsp_stamp_line', return_value='# dsp sha256 test'),
            mock.patch.object(audit, 'pots_not_set', return_value=[]),
            contextlib.redirect_stdout(buf),
        ):
            with self.assertRaises(SystemExit) as ctx:
                audit.cmd_audit_4b([
                    net, '--models', lib, '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
                    '--levels', '-60', '--band', '0', '--product', prod, '--json',
                ])
        out = buf.getvalue()
        msg = str(ctx.exception.code)
        self.assertIn('BỎ QUA', msg)
        json_line = next(l for l in reversed(out.splitlines()) if l.strip().startswith('{'))
        payload = json.loads(json_line)
        self.assertFalse(payload['pass'], payload)
        self.assertTrue(payload.get('inconclusive'), payload)


class TestOspickTimeoutAndCheckpoint(unittest.TestCase):
    def test_step_timeout_helper_catches_timeout_expired(self):
        self.assertTrue(hasattr(ospick, '_run_step'), 'ospick._run_step helper missing')
        with mock.patch.object(
            ospick.subprocess, 'run',
            side_effect=subprocess.TimeoutExpired(['fake_cmd'], timeout=12),
        ):
            with self.assertRaises(SystemExit) as ctx:
                ospick._run_step(['fake_cmd'], 12, capture_output=True, text=True)
        msg = str(ctx.exception.code)
        self.assertIn('FAIL os-pick:', msg)
        self.assertIn('12', msg)
        self.assertNotIn('Traceback', msg)

    def test_parse_step_timeout_env_and_validation(self):
        self.assertTrue(hasattr(ospick, '_resolve_step_timeout'), 'ospick._resolve_step_timeout helper missing')
        with mock.patch.dict(os.environ, {'GMK_OSPICK_TIMEOUT': '180'}):
            self.assertEqual(ospick._resolve_step_timeout(None), 180)
            self.assertEqual(ospick._resolve_step_timeout('45'), 45)
        for bad in ('0', '-5', 'abc'):
            with self.assertRaises(SystemExit):
                ospick._resolve_step_timeout(bad)

    def test_emit_cmd_uses_configured_step_timeout(self):
        seen = {}
        def fake_run(cmd, **kw):
            seen['timeout'] = kw.get('timeout')
            return subprocess.CompletedProcess(cmd, 0, '', '')
        opt = {
            '--models': 'm.lib', '--in': 'IN', '--out': 'OUT', '--gnd': '0V',
            '--set': '',
        }
        with mock.patch.object(ospick.subprocess, 'run', side_effect=fake_run):
            ospick.emit_cmd('gmk.py', 't.net', opt, '/tmp', step_timeout=77)
        self.assertEqual(seen.get('timeout'), 77)

    def test_ospick_configs_writes_and_reuses_checkpoint(self):
        td = tempfile.mkdtemp(prefix='gmk_t2_ckpt_')
        self.addCleanup(shutil.rmtree, td, ignore_errors=True)
        net = os.path.join(td, 'c.net')
        ckpt = os.path.join(td, 'ckpt.json')
        with open(net, 'w', encoding='utf-8') as f:
            f.write('R1 R 1k 1=IN 2=OUT\n')
        calls = []

        state = {'hi_failed': False}

        def fake_one(argv, memo):
            st = argv[argv.index('--set') + 1]
            calls.append(st)
            if st == 'SW1=HI' and not state['hi_failed']:
                state['hi_failed'] = True
                raise SystemExit('FAIL os-pick: step timed out after 10s: simulated')
            memo['ok'][2] = True
            return 2

        opt = {
            '--board': None, 'net': net, '--linearize': '', '--os-list': '2,4',
            '--wav': None, '--dsp': None, '--save': os.path.join(td, 'out.txt'),
            '--checkpoint': ckpt,
        }
        cfgs = [('LOW', {}, 'SW1=LO'), ('HIGH', {}, 'SW1=HI')]

        with (
            mock.patch.object(ospick, '_os_pick', side_effect=fake_one),
            mock.patch.object(ospick, 'nothing_left', return_value=''),
            mock.patch.object(ospick, 'vfs_advice', return_value=True),
            mock.patch('gmk.audit.pots_not_set', return_value=[]),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(SystemExit) as ctx:
                ospick._os_pick_configs(['c.net', '--vfs-in', '1'], opt, cfgs, auto=False)
        self.assertIn('timed out', str(ctx.exception.code))
        self.assertTrue(os.path.isfile(ckpt), 'checkpoint file should exist after first config completed')
        with open(ckpt, encoding='utf-8') as f:
            data = json.loads(f.read())
        self.assertIn('LOW', data.get('completed', {}))

        # Resume: LOW must not be re-run
        calls.clear()
        buf = io.StringIO()
        with (
            mock.patch.object(ospick, '_os_pick', side_effect=lambda argv, memo: (calls.append(argv[argv.index('--set') + 1]), memo['ok'].__setitem__(2, True), 2)[-1]),
            mock.patch.object(ospick, 'nothing_left', return_value=''),
            mock.patch.object(ospick, 'vfs_advice', return_value=True),
            mock.patch('gmk.audit.pots_not_set', return_value=[]),
            contextlib.redirect_stdout(buf),
        ):
            ospick._os_pick_configs(['c.net', '--vfs-in', '1'], opt, cfgs, auto=False)
        self.assertNotIn('SW1=LO', calls, f'LOW should have been loaded from checkpoint, got {calls}')
        self.assertIn('SW1=HI', calls)
        self.assertIn('use --os 2', buf.getvalue())


class TestDoctorPreflightGaps(unittest.TestCase):
    def test_doctor_summary_includes_netgen_and_optional_probes(self):
        td = tempfile.mkdtemp(prefix='gmk_t2_doc_')
        self.addCleanup(shutil.rmtree, td, ignore_errors=True)
        orig_which = shutil.which

        def fake_which(name, *a, **kw):
            if name in ('netgen-lvs', 'vst3validator', 'pdftotext'):
                return None
            return orig_which(name, *a, **kw)

        buf = io.StringIO()
        with (
            mock.patch.object(shutil, 'which', side_effect=fake_which),
            mock.patch.dict(os.environ, {}, clear=False),
            contextlib.redirect_stdout(buf),
        ):
            admin.cmd_doctor(['--root', td])
        out = buf.getvalue()
        tc_line = next(l for l in out.splitlines() if l.startswith('toolchain:'))
        opt_lines = [l for l in out.splitlines() if l.startswith('optional:')]
        self.assertIn('netgen-lvs=MISSING', tc_line, tc_line)
        self.assertEqual(len(opt_lines), 1, out)
        self.assertIn('vst3validator=MISSING (optional)', opt_lines[0])
        self.assertIn('pdftotext=MISSING (optional)', opt_lines[0])
        self.assertNotIn('vst3validator', tc_line)
        self.assertNotIn('pdftotext', tc_line)

    def test_doctor_hph_glibc_check_helper(self):
        self.assertTrue(hasattr(admin, 'check_glibc_for_hph'), 'admin.check_glibc_for_hph helper missing')
        with mock.patch('platform.system', return_value='Linux'):
            ok, msg = admin.check_glibc_for_hph('2.39')
            self.assertTrue(ok, msg)
            ok_low, msg_low = admin.check_glibc_for_hph('2.35')
            self.assertFalse(ok_low, msg_low)
            self.assertIn('2.39', msg_low)


class TestDigitizeTimeout(unittest.TestCase):
    def test_digitize_passes_timeout_and_exits_3_on_timeout(self):
        td = tempfile.mkdtemp(prefix='gmk_t2_dig_')
        self.addCleanup(shutil.rmtree, td, ignore_errors=True)
        cli = os.path.join(td, 'scripts', 'digitize', 'cli.js')
        os.makedirs(os.path.dirname(cli), exist_ok=True)
        with open(cli, 'w', encoding='utf-8') as f:
            f.write('// stub\n')
        seen = {}

        def fake_run(cmd, **kw):
            seen.update(kw)
            raise subprocess.TimeoutExpired(cmd, kw.get('timeout'))

        err_buf = io.StringIO()
        with (
            mock.patch.object(digitize.shutil, 'which', return_value='/usr/bin/node'),
            mock.patch.dict(os.environ, {'GMK_TIMEOUT': '42'}),
            mock.patch.object(digitize.subprocess, 'run', side_effect=fake_run),
            contextlib.redirect_stderr(err_buf),
        ):
            with self.assertRaises(SystemExit) as ctx:
                digitize.cmd_digitize(['vectors', '--wpd-dir', td])
        self.assertEqual(ctx.exception.code, 3)
        self.assertEqual(seen.get('timeout'), 42)
        self.assertIs(seen.get('capture_output'), False)
        self.assertIn('timed out', err_buf.getvalue().lower())


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
