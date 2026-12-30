#!/usr/bin/env python3
"""A4-GATE-AUDIT regression tests (stdlib unittest, 0 pytest, 0 bare open).

Covers confirmed silent-pass bugs in:
  - tools/gmk/audit.py (AUD-1..AUD-13)
  - tools/gmk/ospick.py (OSP-1..OSP-7; lines 264-270 untouched)
  - tools/gmk/anchor.py (ANC-1..ANC-9)
  - tools/gmk/gate/validators.py (VAL-1..VAL-15)
  - tools/fit_curve.py (FIT-1..FIT-13; loss='linear' default, no fit_pentode, no wrdata -i(VC) -i(VB))
"""
import contextlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import gmk.audit as audit_mod
import gmk.ospick as ospick_mod
import gmk.anchor as anchor_mod
import gmk.gate.validators as val_mod
import fit_curve as fc_mod


def _write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = 'wb' if isinstance(content, (bytes, bytearray)) else 'w'
    kw = {} if mode == 'wb' else {'encoding': 'utf-8'}
    with open(path, mode, **kw) as fh:
        fh.write(content)
    return path


def _read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def _make_fake_dsp(td, include_pots=False):
    dsp = os.path.join(td, 'dsp')
    for d in ('tests', 'tools', 'source'):
        os.makedirs(os.path.join(dsp, d), exist_ok=True)
    _write(os.path.join(dsp, 'tests', 'render_wav.cpp'), '// stub\n')
    if include_pots:
        _write(os.path.join(dsp, 'tests', 'pots_probe.cpp'), '// stub\n')
    _write(os.path.join(dsp, 'tools', 'compiler.py'), 'def compile_cpp(src, out, inc):\n    return out\n')
    return dsp


class _FakeModel:
    def __init__(self, y_fn):
        self.dc_ok = True
        self.stats = {'fail': 0}
        self._y_fn = y_fn

    def set_fs(self, fs):
        pass

    def run(self, x):
        return self._y_fn(x)

    def drive_warn(self):
        return []


class _Res:
    def __init__(self, rc=0, stdout='', stderr=''):
        self.returncode = rc
        self.stdout = stdout
        self.stderr = stderr


class TestAuditSilentPass(unittest.TestCase):
    def _run_diff(self, net, fake_run, extra_args=None, patch_ss=None):
        buf = io.StringIO()
        args = [net, '--in', 'IN', '--out', 'OUT'] + (extra_args or [])
        ctxs = [
            mock.patch.object(audit_mod, 'ngspice_bin', return_value='ngspice'),
            mock.patch.object(audit_mod, 'run_cmd', side_effect=fake_run),
            contextlib.redirect_stdout(buf),
        ]
        if patch_ss is not None:
            ctxs.append(mock.patch.object(audit_mod, 'small_signal_db', side_effect=patch_ss))
        with contextlib.ExitStack() as st:
            for c in ctxs:
                st.enter_context(c)
            try:
                audit_mod.cmd_audit_diff(args)
                rc = 0
            except SystemExit as e:
                rc = e.code if isinstance(e.code, int) else 1
        return rc, buf.getvalue()

    def _base_fake(self, op_dk='v(in) = 0.0\nv(out) = 0.0\n', op_sp='v(in) = 0.0\nv(out) = 0.0\n',
                   ac_dk='100,0.0,0.0\n1000,0.0,0.0\n', ac_sp='100,0.0,0.0\n1000,0.0,0.0\n',
                   thd_dk='0.0,0.0,0.0,-100.0,-100.0\n', thd_sp='0.0,0.0,0.0,-100.0,-100.0\n',
                   step_map=None, ac_dk_hdr='f_hz,db,deg\n'):
        def fake_run(cmd, **kw):
            sub = cmd[2:4]
            if sub == ['dk', 'op']:
                return _Res(0, op_dk)
            if sub == ['spice', 'op']:
                return _Res(0, op_sp)
            if sub == ['spice', 'ac']:
                _write(cmd[cmd.index('--csv') + 1], 'f_hz,db,deg\n' + ac_sp)
                return _Res(0)
            if sub[0] == 'ac':
                _write(cmd[cmd.index('--csv') + 1], ac_dk_hdr + ac_dk)
                return _Res(0)
            if sub in (['dk', 'thd'], ['spice', 'thd']):
                ppc = int(cmd[cmd.index('--ppc') + 1])
                row = step_map[(sub[0], ppc)] if (step_map and ppc > 512) else (thd_dk if sub[0] == 'dk' else thd_sp)
                _write(cmd[cmd.index('--csv') + 1], 'level,thd,gain,h2,h3\n' + row)
                return _Res(0)
            return _Res(0)
        return fake_run

    def test_aud1_thd_nan_and_truncated_rows_fail(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            for label, dk_r, sp_r in [
                ('dk_h2_nan', '0.0,0.0,0.0,nan,-100.0\n', '0.0,0.0,0.0,-20.0,-100.0\n'),
                ('sp_h2_nan', '0.0,0.0,0.0,-20.0,-100.0\n', '0.0,0.0,0.0,nan,-100.0\n'),
                ('dk_gain_nan', '0.0,0.0,nan,-100.0,-100.0\n', '0.0,0.0,0.0,-100.0,-100.0\n'),
                ('truncated', '0.0,0.0,0.0\n', '0.0,0.0,0.0\n'),
            ]:
                rc, out = self._run_diff(net, self._base_fake(thd_dk=dk_r, thd_sp=sp_r))
                self.assertNotEqual(rc, 0, f'{label} silently passed:\n{out}')
                self.assertNotIn('=> PASS audit-diff', out, label)

    def test_aud2_step_noise_rejects_nan(self):
        self.assertEqual(audit_mod.step_noise([-20.0], [float('nan')], [-30.0], [-30.0], 0.2), (False, None))
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            step_map = {
                ('dk', 1024): '0.0,0.0,0.0,-20.0,-100.0\n',
                ('dk', 2048): '0.0,0.0,0.0,nan,-100.0\n',
                ('spice', 1024): '0.0,0.0,0.0,-30.0,-100.0\n',
                ('spice', 2048): '0.0,0.0,0.0,-30.0,-100.0\n',
            }
            rc, out = self._run_diff(
                net,
                self._base_fake(thd_dk='0.0,0.0,0.0,-20.0,-100.0\n', thd_sp='0.0,0.0,0.0,-30.0,-100.0\n', step_map=step_map),
                extra_args=['--per', '240'],
            )
            self.assertNotEqual(rc, 0, out)

    def test_aud3_layer1b_nonlinear_fr_rejects_nan(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            rc, out = self._run_diff(
                net,
                self._base_fake(ac_dk_hdr='# OPEN (x): Q1 *\n'),
                patch_ss=lambda *a, **k: [[float('nan'), float('nan')]],
            )
            self.assertNotEqual(rc, 0, out)

    def test_aud4_pots_probe_rejects_nan_and_malformed_tokens(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            dsp = _make_fake_dsp(td, include_pots=True)
            fs = 48000
            n_s = 4800
            x_prod = np.sin(2 * np.pi * 1000 * np.arange(n_s) / fs).astype('<f4')
            y_match = np.sin(2 * np.pi * 1000 * np.arange(n_s * audit_mod.ORACLE_OS) / (fs * audit_mod.ORACLE_OS))
            for pp_out in ('P1=nan', 'P1=0.5,GARBAGE,P2=0.5=extra'):
                def fake_run(cmd, _pp=pp_out, **kw):
                    exe = os.path.basename(cmd[0])
                    if exe == 'lat':
                        return _Res(0, '0')
                    if exe == 'pots_probe':
                        return _Res(0, _pp)
                    return _Res(0, x_prod.tobytes())
                with mock.patch.object(audit_mod, 'run_cmd', side_effect=fake_run), \
                     mock.patch.object(audit_mod, 'dk_setup', return_value={'unsup': [], 'model': _FakeModel(lambda x: y_match)}), \
                     mock.patch.object(audit_mod, 'dsp_stamp_line', return_value='# dsp stub'), \
                     contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit, msg=pp_out) as ctx:
                        audit_mod.cmd_audit_4b([net, '--dsp', dsp, '--in', 'IN', '--out', 'OUT',
                                                '--set', 'P1=0.5', '--fs', '48000', '--sec', '0.1',
                                                '--band', '0', '--allow-quiet'])
                    self.assertNotEqual(ctx.exception.code, 0)

    def test_aud5_audit4b_rejects_truncated_sat_render(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            dsp = _make_fake_dsp(td)
            fs = 48000
            n_s = 4800
            x_prod = np.sin(2 * np.pi * 1000 * np.arange(n_s) / fs).astype('<f4')
            def fake_run(cmd, **kw):
                return _Res(0, '0' if os.path.basename(cmd[0]) == 'lat' else x_prod[:100].tobytes())
            with mock.patch.object(audit_mod, 'run_cmd', side_effect=fake_run), \
                 mock.patch.object(audit_mod, 'dk_setup', return_value={'unsup': [], 'model': _FakeModel(lambda x: x / (np.sqrt(2) * 0.7745966692414834))}), \
                 mock.patch.object(audit_mod, 'dsp_stamp_line', return_value='# dsp stub'), \
                 contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    audit_mod.cmd_audit_4b([net, '--dsp', dsp, '--in', 'IN', '--out', 'OUT',
                                            '--set', 'P1=0.5', '--fs', '48000', '--sec', '0.1', '--band', '0'])
                self.assertNotEqual(ctx.exception.code, 0)

    def test_aud6_layer1a_dc_op_rejects_both_nan_and_inf(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            for label, op in [
                ('both_nan', 'v(in) = 0.0\nv(out) = nan\n'),
                ('both_inf', 'v(in) = 0.0\nv(out) = 1e309\n'),
            ]:
                rc, out = self._run_diff(net, self._base_fake(op_dk=op, op_sp=op))
                self.assertNotEqual(rc, 0, f'{label}:\n{out}')

    def test_aud7_openloop_balanced_rejects_nan(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 'ol.net'), '.section MAIN 1\nU1 OPAMP NE5532 1=OUT 2=INN 3=INP\n')
            self.assertIsNone(audit_mod.openloop_balanced(
                net, None, {}, None, {'0V', 'GND'}, 'OUT',
                {'inp': 0.0, 'inn': 0.0, 'out': 0.0},
                {'inp': float('nan'), 'inn': 0.0, 'out': -12.0},
            ))
            self.assertIsNone(audit_mod.openloop_balanced(
                net, None, {}, None, {'0V', 'GND'}, 'OUT',
                {'inp': float('nan'), 'inn': 0.0, 'out': 0.0},
                {'inp': 0.0, 'inn': 0.0, 'out': -12.0},
            ))

    def test_aud8_layer1b_linear_fr_rejects_len_or_freq_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            rc1, out1 = self._run_diff(net, self._base_fake(
                ac_sp='100,0.0,0.0\n1000,0.0,0.0\n5000,50.0,90.0\n',
                ac_dk='100,0.0,0.0\n1000,0.0,0.0\n',
            ))
            self.assertNotEqual(rc1, 0, out1)
            rc2, out2 = self._run_diff(net, self._base_fake(
                ac_sp='20,0.0,0.0\n20000,0.0,0.0\n',
                ac_dk='100,0.0,0.0\n1000,0.0,0.0\n',
            ))
            self.assertNotEqual(rc2, 0, out2)

    def test_aud9_dk_circuit_mismatch_and_audit4b_rs_nan(self):
        with tempfile.TemporaryDirectory() as td:
            h = os.path.join(td, 'm_dk.h')
            _write(h, '// gmk dk circuit | rs nan | load -\n')
            self.assertIsNotNone(audit_mod.dk_circuit_mismatch(td, {'--rs': '150', '--load': ''}))
            _write(h, '// gmk dk circuit | rs 150 | load -\n')
            self.assertIsNotNone(audit_mod.dk_circuit_mismatch(td, {'--rs': 'nan', '--load': ''}))
            _write(h, '// gmk dk circuit | rs inf | load -\n')
            self.assertIsNotNone(audit_mod.dk_circuit_mismatch(td, {'--rs': 'inf', '--load': ''}))
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            dsp = _make_fake_dsp(td)
            with mock.patch.object(audit_mod, 'dk_setup', side_effect=AssertionError('should reject --rs nan before dk_setup')), \
                 contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    audit_mod.cmd_audit_4b([net, '--dsp', dsp, '--in', 'IN', '--out', 'OUT', '--rs', 'nan'])
                self.assertNotEqual(ctx.exception.code, 0)

    def test_aud10_other_switches_checks_all_headers(self):
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, 'source')
            os.makedirs(src)
            net = _write(os.path.join(td, 's.net'), '.section MAIN 1\nSW1 SWITCH 1=A 2=B\n')
            _write(os.path.join(src, 'a_dk.h'), '// MAIN: --set SW1=HI | end\n')
            _write(os.path.join(src, 'b_dk.h'), '// MAIN: --set SW1=LO | end\n')
            from gmk.inputs import parse_sets
            msg = audit_mod.other_switches(net, None, td, 'MAIN', parse_sets('SW1=HI'))
            self.assertIsNotNone(msg)
            self.assertIn('b_dk.h', msg)

    def test_aud12_params_json_no_nan_and_config_here_no_bool(self):
        with self.assertRaises(SystemExit):
            audit_mod.params_json('drive=nan')
        with self.assertRaises(SystemExit):
            audit_mod.params_json('{"drive": NaN}')
        with self.assertRaises(SystemExit):
            audit_mod.config_here(['A', 'B'], {'config': True})


class TestOspickSilentPass(unittest.TestCase):
    def test_osp1_nmr_and_linear_and_alias_reject_nonfinite_and_overflow(self):
        fs = 48000
        t = np.arange(fs) / fs
        ref = 0.5 * np.sin(2 * np.pi * 1000 * t)
        err_nan = np.zeros_like(ref)
        err_nan[10] = np.nan
        err_inf = np.zeros_like(ref)
        err_inf[10] = np.inf
        ref_nan = ref.copy()
        ref_nan[10] = np.nan
        with self.assertRaises(ValueError):
            ospick_mod.nmr(ref, err_nan, fs, music=True)
        with self.assertRaises(ValueError):
            ospick_mod.nmr(ref, err_inf, fs, music=True)
        with self.assertRaises(ValueError):
            ospick_mod.nmr(ref_nan, 0.1 * ref, fs, music=True)
        with self.assertRaises(ValueError):
            ospick_mod.linear_and_alias(ref, err_nan, fs)
        with self.assertRaises(ValueError):
            ospick_mod.linear_and_alias(ref, err_inf, fs)
        big = 1e160 * np.sin(2 * np.pi * 1000 * t)
        score, _ = ospick_mod.nmr(big, -big, fs, music=True)
        self.assertGreater(score, 0.0)
        la = ospick_mod.linear_and_alias(big, -big, fs)
        self.assertNotEqual(la['lin_db'], 0.0)

    def test_osp2_auto_linearize_rejects_bad_oracle_overflow_and_nan_lim(self):
        fs = 48000
        n = int(fs * 1.5)
        r_nan = np.full(n, 0.1)
        r_nan[fs // 2] = np.nan
        r_big = np.full(n, 1e160)
        y_big = np.full(n, -1e160)
        r_ov = np.full(n, -1e308)
        y_ov = np.full(n, 1e308)
        for label, r_arr, y_arr, lim in [
            ('r_nan', r_nan, np.zeros(n), 0.0),
            ('r_1e160', r_big, y_big, 0.0),
            ('diff_overflow', r_ov, y_ov, 0.0),
            ('lim_nan', np.zeros(n), np.ones(n), float('nan')),
        ]:
            def fake_runs(gmk, net, opt, fs8, xs, strict=True, levels=None, step_timeout=None, _r=r_arr, _y=y_arr):
                arr = _r if opt.get('--linearize', '') == '' else _y
                return [arr.copy() for _ in xs]
            with mock.patch.object(ospick_mod, 'oracle_runs', side_effect=fake_runs), \
                 mock.patch('gmk.dk.dk_setup', return_value={'devs': [{'ref': 'Q1', 'kind': 'Q'}]}), \
                 mock.patch('scipy.signal.resample_poly', side_effect=lambda a, up, dn: a):
                keep, _ = ospick_mod.auto_linearize('gmk', 'x.net', {}, [''], 2, [0.0], 1.0, ['s'], lim)
            self.assertEqual(keep, [], f'{label} wrongly linearized Q1: {keep}')

    def test_osp3_checkpoint_key_bool_validation_and_corrupt_json(self):
        with tempfile.TemporaryDirectory() as td:
            p = _write(os.path.join(td, 'ckpt.json'), '[1, 2, 3]')
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ospick_mod._ckpt_load(p, 'abc'), {})
            ckpt = os.path.join(td, 'c2.json')
            calls = []
            def fake_pick(argv_sub, memo=None):
                calls.append(list(argv_sub))
                if memo is not None:
                    memo['best'] = 2
                    memo['ok'][2] = True
                return 2, 'ok', ''
            with mock.patch.object(ospick_mod, '_os_pick', side_effect=fake_pick), \
                 contextlib.redirect_stdout(io.StringIO()), \
                 contextlib.redirect_stderr(io.StringIO()):
                ospick_mod._os_pick_configs(
                    ['x.net', '--nmr-limit', '6', '--in', 'IN', '--out', 'OUT', '--ckpt', ckpt],
                    {'--nmr-limit': '6', '--in': 'IN', '--out': 'OUT', '--ckpt': ckpt},
                    [('A', 'SW1=LO')], auto=False,
                )
            calls.clear()
            with mock.patch.object(ospick_mod, '_os_pick', side_effect=fake_pick), \
                 contextlib.redirect_stdout(io.StringIO()), \
                 contextlib.redirect_stderr(io.StringIO()):
                ospick_mod._os_pick_configs(
                    ['x.net', '--nmr-limit', '0', '--strict', '--in', 'OTHER', '--out', 'OUT', '--ckpt', ckpt],
                    {'--nmr-limit': '0', '--in': 'OTHER', '--out': 'OUT', '--ckpt': ckpt},
                    [('A', 'SW1=LO')], auto=False,
                )
            self.assertEqual(len(calls), 1, 'ckpt reused across changed --nmr-limit/--strict/--in')
            data = json.loads(_read(ckpt))
            data['completed']['A']['ok']['2'] = 'false'
            _write(ckpt, json.dumps(data))
            calls.clear()
            with mock.patch.object(ospick_mod, '_os_pick', side_effect=fake_pick), \
                 contextlib.redirect_stdout(io.StringIO()), \
                 contextlib.redirect_stderr(io.StringIO()):
                ospick_mod._os_pick_configs(
                    ['x.net', '--nmr-limit', '0', '--strict', '--in', 'OTHER', '--out', 'OUT', '--ckpt', ckpt],
                    {'--nmr-limit': '0', '--in': 'OTHER', '--out': 'OUT', '--ckpt': ckpt},
                    [('A', 'SW1=LO')], auto=False,
                )
            self.assertEqual(len(calls), 1, 'string "false" must not pass as bool True')

    def test_osp4_oracle_runs_checks_finite_len_and_cpp_io(self):
        self.assertIn('isfinite', ospick_mod.ORACLE_CPP)
        self.assertIn('fwrite', ospick_mod.ORACLE_CPP)
        with tempfile.TemporaryDirectory() as td:
            def fake_emit(gmk, net, opt, d, step_timeout=None):
                return os.path.join(d, 'm.h'), 'stub'
            def fake_step(cmd, timeout, **kw):
                if os.path.basename(cmd[0]) == 'o':
                    y_path = cmd[3]
                    np.array([np.nan, 1.0], dtype=np.float64).tofile(y_path)
                    return _Res(0, '0')
                return _Res(0)
            with mock.patch.object(ospick_mod, 'emit_cmd', side_effect=fake_emit), \
                 mock.patch.object(ospick_mod, '_run_step', side_effect=fake_step), \
                 mock.patch.object(ospick_mod, 'find_compiler', return_value='g++'):
                res = ospick_mod.oracle_runs('gmk', 'x.net', {'--gnd': '0V', '--in': 'IN', '--out': 'OUT'}, 96000.0, [np.zeros(4)], strict=False)
            self.assertIsNone(res)

    def test_osp5_onset_rejects_nan_and_inf_without_hanging(self):
        class NaNModel:
            dc_ok = True
            stats = {'fail': 0}
            def run(self, u):
                amp = float(np.max(np.abs(u)))
                if amp > 1e-4:
                    return np.full(len(u), np.nan)
                return u.copy()
        class InfModel:
            dc_ok = True
            stats = {'fail': 0}
            def run(self, u):
                y = np.zeros(len(u))
                y[-2:] = [np.inf, -np.inf]
                return y
        res_nan = ospick_mod._onset.__globals__
        with mock.patch('gmk.dk.dk_setup', return_value={'model': NaNModel()}):
            out = ospick_mod._onset('x.net', {}, '')
        self.assertIsNotNone(out)
        self.assertTrue(out[2], f'expected failure reason on NaN output, got {out!r}')
        with mock.patch('gmk.dk.dk_setup', return_value={'model': InfModel()}):
            out2 = ospick_mod._onset('x.net', {}, '')
        self.assertIsNone(out2)

    def test_osp6_cmd_os_pick_does_not_save_partial_pass_on_crash(self):
        with tempfile.TemporaryDirectory() as td:
            save = os.path.join(td, 'ev.txt')
            def boom(args):
                print('  2x: worst NMR -10.0 dB @ 1000 Hz | PASS')
                raise RuntimeError('simulated crash')
            with mock.patch.object(ospick_mod, '_os_pick', side_effect=boom), \
                 contextlib.redirect_stdout(io.StringIO()), \
                 contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(RuntimeError):
                    ospick_mod.cmd_os_pick(['x.net', '--save', save])
            self.assertFalse(os.path.exists(save), 'partial PASS evidence saved on crash')

    def test_osp7_dbfs_to_dbu_and_pareto_front_reject_nonfinite(self):
        with self.assertRaises(ValueError):
            ospick_mod.dbfs_to_dbu([0.0], float('nan'))
        with self.assertRaises(ValueError):
            ospick_mod.dbfs_to_dbu([0.0], 0.0)
        pf = ospick_mod.pareto_front([
            {'osf': 2, 'nmr_db': float('nan'), 'cpu': '0.1', 'ok': False},
            {'osf': 4, 'nmr_db': -20.0, 'cpu': '1.0', 'ok': True},
        ])
        for row in pf:
            self.assertFalse(math.isnan(row['nmr_db']))


class TestAnchorSilentPass(unittest.TestCase):
    def _opt(self, td, **extra):
        o = {
            '--root': td, '--set': '', '--close': '', '--gnd': '0V,GND',
            '--board': None, '--in': 'IN', '--out': 'OUT',
            '--models': None, '--map': None, '--load': '', '--rs': '0',
            '--core': 'on', '--fit': '', '--opamp': '', '--temp': '27',
        }
        o.update(extra)
        return o

    def _simple_div(self, td):
        net = _write(os.path.join(td, 'div.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\n')
        doc = _write(os.path.join(td, 'sources', 'doc.txt'), 'ok\n')
        import hashlib
        sha = hashlib.sha256(_read(doc).encode('utf-8')).hexdigest()
        _write(os.path.join(td, 'sources', 'manifest.tsv'),
               f'id\tpath\tsha256\tgrade\ttitle\nSRC1\tsources/doc.txt\t{sha}\tcapture\tdoc\n')
        return net

    def test_anc1_wav_fr_db_empty_band_and_nan_gain_fail(self):
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as td:
            net = self._simple_div(td)
            fs = 48000
            t = np.arange(fs) / fs
            x = (0.1 * np.sin(2 * np.pi * 21000 * t)).astype(np.float64)
            in_w = os.path.join(td, 'in.wav')
            out_w = os.path.join(td, 'out.wav')
            wavfile.write(in_w, fs, x.astype(np.float32))
            wavfile.write(out_w, fs, (0.1 * x).astype(np.float32))
            tgt = _write(
                os.path.join(td, 'targets.tsv'),
                'id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\twav_fr_db\tholdout\tin_wav=in.wav;out_wav=out.wav\t-\t0.5\t0.5\tSRC1\tcapture\tsubsonic\n',
            )
            res = anchor_mod.evaluate_anchor(net, tgt, self._opt(td))
            self.assertFalse(res['ok'], f'empty 20..20k band passed: {res}')

    def test_anc2_wav_metrics_reject_percent_tol(self):
        with tempfile.TemporaryDirectory() as td:
            self._simple_div(td)
            tgt = _write(
                os.path.join(td, 'targets.tsv'),
                'id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\twav_fr_db\tholdout\tin_wav=a.wav;out_wav=b.wav\t-\t0.5\t10%\tSRC1\tcapture\tbad\n',
            )
            _, errs = anchor_mod.parse_targets(tgt)
            self.assertTrue(errs, 'wav_fr_db accepted % tol')
            ok, *_ = anchor_mod._tol_check('wav_fr_db', 10.0, 0.5, '10%')
            self.assertFalse(ok)

    def test_anc3_op_cache_includes_ni_when_rs_zero(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 'two.net'), '.section MAIN 1\nR1 R 1k 1=A 2=0V\nR2 R 1k 1=B 2=V+\nR3 R 1k 1=B 2=0V\n')
            m_tsv = _write(os.path.join(td, 'm.tsv'), 'V+\t-\trail\tUNVERIFIED\t10\n')
            doc = _write(os.path.join(td, 'sources', 'doc.txt'), 'ok\n')
            import hashlib
            sha = hashlib.sha256(_read(doc).encode('utf-8')).hexdigest()
            _write(os.path.join(td, 'sources', 'manifest.tsv'),
                   f'id\tpath\tsha256\tgrade\ttitle\nSRC1\tsources/doc.txt\t{sha}\tservice_manual\tdoc\n')
            tgt = _write(
                os.path.join(td, 'targets.tsv'),
                'id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\ttp_v\tfit\tnode=A;in=A\t-\t0.0\t0.1\tSRC1\tservice_manual\tin=A\n'
                'T2\ttp_v\tholdout\tnode=B;in=B\t-\t5.0\t0.1\tSRC1\tservice_manual\tin=B\n',
            )
            res = anchor_mod.evaluate_anchor(net, tgt, self._opt(td, **{'--in': 'A', '--out': 'B', '--rs': '0', '--map': m_tsv}))
            self.assertFalse(res['ok'], f'op_cache reused in=A for in=B: {res}')

    def test_anc4_fr_db_rejects_diode_bjt_and_ignores_load_rs(self):
        with tempfile.TemporaryDirectory() as td:
            doc = _write(os.path.join(td, 'sources', 'doc.txt'), 'ok\n')
            import hashlib
            sha = hashlib.sha256(_read(doc).encode('utf-8')).hexdigest()
            _write(os.path.join(td, 'sources', 'manifest.tsv'),
                   f'id\tpath\tsha256\tgrade\ttitle\nSRC1\tsources/doc.txt\t{sha}\tap_bench\tdoc\n')
            net_d = _write(os.path.join(td, 'd.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\nD1 D 1N4148 A=OUT K=0V\n')
            tgt = _write(
                os.path.join(td, 'targets.tsv'),
                'id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\tfr_db\tholdout\tf=1000\t-\t-6.02\t0.5\tSRC1\tap_bench\tdiode\n',
            )
            res_d = anchor_mod.evaluate_anchor(net_d, tgt, self._opt(td))
            self.assertFalse(res_d['ok'], f'fr_db accepted DIODE: {res_d}')
            net_r = _write(os.path.join(td, 'r.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\n')
            tgt_l = _write(
                os.path.join(td, 'targets_l.tsv'),
                'id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\tfr_db\tholdout\tf=1000;load=OUT,0V=1000;rs=1000\t-\t-6.02\t0.5\tSRC1\tap_bench\tloaded\n',
            )
            res_l = anchor_mod.evaluate_anchor(net_r, tgt_l, self._opt(td))
            self.assertFalse(res_l['ok'], f'fr_db silently ignored load/rs: {res_l}')

    def test_anc5_thd_pct_rejects_negative_target_and_meas(self):
        with tempfile.TemporaryDirectory() as td:
            tgt = _write(
                os.path.join(td, 'targets.tsv'),
                'id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\tthd_pct\tholdout\tf=1000\t0\t-5.0\t-\tSRC1\tap_bench\tneg\n',
            )
            _, errs = anchor_mod.parse_targets(tgt)
            self.assertTrue(errs)
            self.assertFalse(anchor_mod._tol_check('thd_pct', -10.0, 0.01, '-')[0])
            self.assertFalse(anchor_mod._tol_check('thd_pct', float('-inf'), 0.01, '-')[0])

    def test_anc6_7_parse_targets_cond_keys_cols_tol_vfs_and_malformed_set(self):
        with tempfile.TemporaryDirectory() as td:
            tgt = _write(
                os.path.join(td, 'targets.tsv'),
                'id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\tfr_db\tholdout\tfoo=bar;f=100;f=1000\t-\t0\t0.5\tSRC1\tap_bench\tn\n'
                'T2\tfr_db\tholdout\tf=1000\t-\t0\t\tSRC1\tap_bench\tempty_tol\n'
                'T3\twav_fr_db\tholdout\tin_wav=a.wav;out_wav=b.wav;vfs=0\t-\t0.5\t0.5\tSRC1\tcapture\tvfs0\n'
                'T4\tfr_db\tholdout\tf=1000\t-\t0\t0.5\tSRC1\tap_bench\tn\textra1\textra2\n',
            )
            _, errs = anchor_mod.parse_targets(tgt)
            self.assertGreaterEqual(len(errs), 4, errs)
            net_r = _write(os.path.join(td, 'r.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\n')
            doc = _write(os.path.join(td, 'sources', 'doc.txt'), 'ok\n')
            import hashlib
            sha = hashlib.sha256(_read(doc).encode('utf-8')).hexdigest()
            _write(os.path.join(td, 'sources', 'manifest.tsv'),
                   f'id\tpath\tsha256\tgrade\ttitle\nSRC1\tsources/doc.txt\t{sha}\tap_bench\tdoc\n')
            tgt_s = _write(
                os.path.join(td, 'targets_s.tsv'),
                'id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
                'T1\tfr_db\tholdout\tf=1000;set=BADTOKEN\t-\t-6.02\t0.5\tSRC1\tap_bench\tbad_set\n',
            )
            res_s = anchor_mod.evaluate_anchor(net_r, tgt_s, self._opt(td))
            self.assertFalse(res_s['ok'], f'fr_db dropped malformed set token: {res_s}')


class TestValidatorsSilentPass(unittest.TestCase):
    def test_val1_verify_cpp_missing_or_fenced_header_fails(self):
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, 'source')
            os.makedirs(src)
            _write(os.path.join(src, 'dut_dk.h'), '// shipped\n')
            body_missing = 'compile : PASS\nPASS\n# cmd: echo --outdir .\n'
            errs1 = val_mod._validate_verify_cpp(body_missing, 'v.txt', shipped_dk_headers=['dut_dk.h'], root=td)
            self.assertTrue(errs1, 'missing # verify-cpp header passed')
            body_fenced = (
                '```\n# verify-cpp header: dut_dk.h sha256 deadbeef\n```\n'
                'compile : PASS\nPASS\n# cmd: gmk dk verify-cpp --outdir source --name dut\n'
            )
            errs2 = val_mod._validate_verify_cpp(body_fenced, 'v.txt', shipped_dk_headers=['dut_dk.h'], root=td)
            self.assertTrue(errs2, 'fenced # verify-cpp header passed')

    def test_val2_val3_pluginval_header_spoof_and_failed_with_0_failed(self):
        with tempfile.TemporaryDirectory() as td:
            bdir = os.path.join(td, 'build')
            os.makedirs(bdir)
            real_b = _write(os.path.join(bdir, 'Real.vst3'), b'\x7fELF' + b'\x00' * 16)
            _write(os.path.join(bdir, 'Untested.vst3'), b'\x7fELF' + b'\x01' * 16)
            real_sha = val_mod.vst3_sha(real_b)
            body = (
                f'# vst3 Real.vst3 sha256 {real_sha}\n'
                '# vst3 Fake.vst3 sha256 0000000000000000\n'
                'Started validating: /tmp/Fake.vst3\n'
                'SUCCESS\n'
            )
            errs = val_mod._validate_pluginval(body, 'pv.txt', td)
            self.assertTrue(errs, 'spoofed pluginval header + untested vst3 passed')
            body_fail = (
                f'# vst3 Real.vst3 sha256 {real_sha}\n'
                f'Started validating: {real_b}\n'
                'FAILED: crash (0 FAILED tests reported earlier)\n'
                'SUCCESS\n'
            )
            self.assertTrue(val_mod._validate_pluginval(body_fail, 'pv.txt', td))
            body_ok = (
                f'# vst3 Real.vst3 sha256 {real_sha}\n'
                f'Started validating: {real_b}\n'
                '12 tests, 0 FAILED\n'
                'SUCCESS\n'
            )
            untested = os.path.join(bdir, 'Untested.vst3')
            os.remove(untested)
            self.assertEqual(val_mod._validate_pluginval(body_ok, 'pv.txt', td), [])

    def test_val4_val5_val15_release_verdict_bad(self):
        with tempfile.TemporaryDirectory() as td:
            for txt in (
                'Summary: 1 FAILED: Allocator crashed\n',
                'Summary: 9 FAILED: crash\n',
                '# diag => FAIL broken\n',
                '# diag Mutation score: 0 / 20\n',
                '# diag rc=1\n',
                'audit-diff not run: ngspice missing\n',
            ):
                p = _write(os.path.join(td, 'ev.txt'), txt)
                self.assertTrue(val_mod.release_verdict_bad(p, ''), f'missed: {txt!r}')
            p_ok = _write(os.path.join(td, 'ev_ok.txt'), '# diag negative control: expected fail\n')
            self.assertEqual(val_mod.release_verdict_bad(p_ok, ''), [])

    def test_val6_val7_val8_audit4b_blocks_band_coverage(self):
        body = (
            '=== 4B vs 4A ORACLE (-20 dBu) ===\nNull -90.0 dB\nGain 0.0 dB\nH2 -100.0 dBc\nH3 -100.0 dBc\n'
            '=== 4B vs 4A ORACLE (0 dBu) ===\nNull -90.0 dB\nGain 0.0 dB\nH2 -100.0 dBc\nH3 -100.0 dBc\n'
            '=== 4B vs 4A ORACLE (10 dBu) ===\nNull -90.0 dB\nGain 0.0 dB\nH2 -100.0 dBc\nH3 -100.0 dBc\n'
            ' === 4B vs 4A ORACLE (20 dBu) ===\nNull -90.0 dB\n=> PASS\n'
        )
        self.assertTrue(val_mod._validate_audit4b(body, 'a4b.txt'))
        body_band = (
            '# cmd: gmk.py audit-4b --band 20000 --band 5000\n'
            '=== 4B vs 4A ORACLE (0 dBu) ===\nNull -90.0 dB\nGain 0.0 dB\nH2 -100.0 dBc\nH3 -100.0 dBc\n=> PASS\n'
        )
        self.assertTrue(val_mod._validate_audit4b(body_band, 'a4b.txt'))
        body_neg_band = (
            '# cmd: gmk.py audit-4b --band -100\n'
            '=== 4B vs 4A ORACLE (0 dBu) ===\nNull -90.0 dB\nGain 0.0 dB\nH2 -100.0 dBc\nH3 -100.0 dBc\n=> PASS\n'
        )
        self.assertTrue(val_mod._validate_audit4b(body_neg_band, 'a4b.txt'))
        cov_body = (
            '=== 4B vs 4A ORACLE (-20 dBu) ===\n'
            '=== 4B vs 4A ORACLE (0 dBu) ===\n'
            '=== 4B vs 4A ORACLE (no unit) ===\n'
        )
        self.assertTrue(val_mod.audit4b_coverage([cov_body], {}, constant=True))

    def test_val9_val10_val11_val12_val14(self):
        self.assertTrue(val_mod._validate_cpu('host @ 48 kHz\n5.0% CPU\nnan% CPU\n', 'c.txt'))
        self.assertTrue(val_mod._validate_verify_cpp(
            '# compile : PASS\nPASS\nmax harm diff (> -90 dBc) -50.0 dB, max residual -10.0 dBc\n',
            'v.txt',
        ))
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, 'MP566_hph.txt')
            _write(p, ('x' * 70000 + '\n# hph validate foo\n').encode('utf-8'))
            self.assertIn(p, val_mod.hph_files(td)[0])
            p16 = os.path.join(td, 'win_hph.txt')
            _write(p16, ('# hph validate bar\n').encode('utf-16'))
            self.assertIn(p16, val_mod.hph_files(td)[0])
        self.assertTrue(val_mod.hph_measured('# hph validate x\n-> block-size difference infinity (limit 0.0001; ...)\n'))
        bad_hph = (
            '# hph validate x\n'
            'Summary: 9 / 9 passed\n'
            'Max delta across block sizes: 0.00e0 | Max delta across block sizes: 1.04e0\n'
            'NaNs: 0\nthread violations: 0\n'
        )
        self.assertTrue(val_mod._validate_hph(bad_hph, 'h.txt'))


class TestFitCurveSilentPass(unittest.TestCase):
    def test_fit1_main_propagates_verify_with_ngspice_rc(self):
        with tempfile.TemporaryDirectory() as td:
            csv = _write(os.path.join(td, 'd.csv'), 'v,i\n0.5,1e-5\n0.6,1e-4\n0.7,1e-3\n0.8,1e-2\n')
            with mock.patch.object(fc_mod, 'verify_with_ngspice', return_value=False), \
                 mock.patch.object(sys, 'argv', ['fit_curve.py', 'diode', csv, '--name', 'D1', '--src', 'S1', '--verify-spice']), \
                 contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    fc_mod.main()
                self.assertEqual(ctx.exception.code, 1)
            with mock.patch.object(fc_mod, 'verify_with_ngspice', return_value=None), \
                 mock.patch.object(sys, 'argv', ['fit_curve.py', 'diode', csv, '--name', 'D1', '--src', 'S1', '--verify-spice']), \
                 contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    fc_mod.main()
                self.assertEqual(ctx.exception.code, 3)

    def test_fit2_verify_max_err_none_json_not_pass(self):
        with tempfile.TemporaryDirectory() as td:
            lib = _write(os.path.join(td, 'm.lib'), '.MODEL D1 D (IS=1e-14 N=1 RS=1)\n')
            csv = _write(os.path.join(td, 'd.csv'), '0.5,1e-5\n0.6,1e-4\n0.7,1e-3\n0.8,1e-2\n')
            buf = io.StringIO()
            with mock.patch.object(fc_mod, '_run_guarded', return_value=_Res(0, '0.0 1e-12\n0.1 1e-12\n0.2 1e-12\n0.3 1e-12\n')), \
                 mock.patch.object(sys, 'argv', ['fit_curve.py', 'verify', lib, 'D1', csv, '--kind', 'diode', '--max-err', 'none', '--out', '-', '--json']), \
                 contextlib.redirect_stdout(buf):
                try:
                    fc_mod.main()
                except SystemExit:
                    pass
            jlines = [l for l in buf.getvalue().splitlines() if l.strip().startswith('{')]
            self.assertTrue(jlines, buf.getvalue())
            obj = json.loads(jlines[-1])
            self.assertFalse(obj['pass'], f'--max-err none returned pass=True: {obj}')
            self.assertNotEqual(obj['status'], 'PASS')

    def test_fit3_read_csv_rejects_nan_or_inf_first_row(self):
        with tempfile.TemporaryDirectory() as td:
            for txt in ('nan,0.001\n0.5,0.001\n0.6,0.005\n', 'inf,0.001\n0.5,0.001\n0.6,0.005\n'):
                p = _write(os.path.join(td, 'x.csv'), txt)
                with self.assertRaises(SystemExit, msg=txt):
                    fc_mod._read_csv(p, 2)

    def test_fit4_fit_opto_rejects_negative_or_huge_ron(self):
        with self.assertRaises(SystemExit):
            fc_mod.fit_opto(np.array([[0.0, 1e5], [0.01, 2e5]]))
        with self.assertRaises(SystemExit):
            fc_mod.fit_opto(np.array([[0.0, 1e5], [0.01, 1e5]]))

    def test_fit5_fit_zener_sections_rejects_abs_zero_and_nan(self):
        d = np.array([[-5.1, 1e-3], [-5.2, 5e-3], [-5.3, 1e-2], [-5.4, 2e-2], [-5.5, 4e-2]])
        with self.assertRaises((SystemExit, ValueError)):
            fc_mod.fit_zener_sections(d, temp_c=-300.0)

    def test_fit7_fit_device_rejects_too_few_points_and_wrdata_nan(self):
        with self.assertRaises(SystemExit):
            fc_mod.fit_device('diode', np.array([[0.7, 1e-2]]))
        with mock.patch.object(fc_mod, '_run_guarded', return_value=_Res(0, '0.0 nan\n')):
            with self.assertRaises((SystemExit, RuntimeError, ValueError)):
                fc_mod._run_wrdata_batch('.end\n', 'out.txt', 't')

    def test_fit11_12_13_cli_pol_temp_opto_and_ngspice_failed(self):
        self.assertTrue(fc_mod._ngspice_failed(_Res(1, '', 'aborted')))
        self.assertTrue(fc_mod._ngspice_failed(_Res(-11, '', '')))
        with tempfile.TemporaryDirectory() as td:
            csv = _write(os.path.join(td, 'd.csv'), '0.5,1e-5\n0.6,1e-4\n0.7,1e-3\n0.8,1e-2\n')
            with mock.patch.object(sys, 'argv', ['fit_curve.py', 'diode', csv, '--name', 'D1', '--src', 'S1', '--t', 'nan']), \
                 contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    fc_mod.main()
                self.assertNotEqual(ctx.exception.code, 0)
            with mock.patch.object(sys, 'argv', ['fit_curve.py', 'bjt', csv, '--name', 'Q1', '--src', 'S1', '--pol', 'INVALID']), \
                 contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    fc_mod.main()
                self.assertNotEqual(ctx.exception.code, 0)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
