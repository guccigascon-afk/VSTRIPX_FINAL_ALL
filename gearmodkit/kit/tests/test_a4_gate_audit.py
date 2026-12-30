#!/usr/bin/env python3
"""A4-GATE-AUDIT regression tests (stdlib unittest, 0 pytest, 0 bare open).

Covers confirmed silent-pass bugs in:
  - tools/gmk/audit.py (AUD-1..AUD-13)
  - tools/gmk/ospick.py (OSP-1..OSP-7; the pot=1 guard of _knob_positions is untouched)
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
                rc, out = self._run_diff(net, self._base_fake(thd_dk=dk_r, thd_sp=sp_r), ['--per', '240'])      # settled: no second process to be faked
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

    def test_aud6b_layer1a_says_which_node_and_why(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            one = 'v(in) = 0.0\n'; nan = one + 'v(out) = nan\n'
            rc, out = self._run_diff(net, self._base_fake(op_dk=one, op_sp=one))
            self.assertEqual(rc, 1); self.assertRegex(out, r'(?m)^OUT +FAIL no value on either side$')
            rc, out = self._run_diff(net, self._base_fake(op_dk=nan, op_sp=nan))
            self.assertEqual(rc, 1); self.assertRegex(out, r'(?m)^OUT +nan +nan +\+nan +FAIL$')

    def test_aud11_full_cards_and_match_step(self):
        """With --models: `dk match`, the full-card FR and the full-card THD each decide; a NaN there is a FAIL and never a MODEL GAP."""
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n'); lib = _write(os.path.join(td, 'm.lib'), '* m\n'); base = self._base_fake()
            def fake(csvs=(), match_rc=0):
                def run(cmd, **kw):
                    if cmd[2:4] == ['dk', 'match']: _write(cmd[5], '* m\n'); return _Res(match_rc, '', 'boom')
                    r = base(cmd, **kw)
                    p = cmd[cmd.index('--csv') + 1] if '--csv' in cmd else ''
                    for end, txt in dict(csvs).items():
                        if p.endswith(end): _write(p, txt)
                    return r
                return run
            arg = ['--models', lib, '--per', '240']
            rc, out = self._run_diff(net, fake(), arg)
            self.assertEqual(rc, 0, out)
            for f, word in ((fake(match_rc=1), 'FAIL dk match'), (fake({'.full': 'f_hz,db,deg\n20,0.0,0.0\n20000,0.0,0.0\n'}), 'inf dB at -?0 Hz  model  FAIL'),
                            (fake({'.full': 'f_hz,db,deg\n100,0.0,0.0\n1000,0.0,0.0\n5000,50.0,0.0\n'}), 'inf dB at -?0 Hz  model  FAIL'), (fake({'sp_thd.csv': '0.0,0.0,0.0,nan,-100.0\n'}), 'inf.*FAIL')):
                rc, out = self._run_diff(net, f, arg)
                self.assertEqual(rc, 1, out); self.assertRegex(out, word); self.assertNotIn('MODEL GAP', out)

    def test_aud11b_nan_side_is_not_the_nearest_of_an_opto_pair(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
            rc, out = self._run_diff(net, self._base_fake(ac_dk_hdr='# OPEN (x): Q1 *\n'), patch_ss=lambda *a, **k: [[float('nan')] * 2, [0.0, 0.0]])
            self.assertEqual(rc, 0, out)

    def test_aud2b_step_check_needs_a_gain(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n'); row = '0.0,0.0,{},{},-100.0\n'.format
            for g, want in (('0.0', 0), ('nan', 1)):
                steps = {('dk', 1024): row('0.0', -71.0), ('dk', 2048): row(g, -70.05), ('spice', 1024): row('0.0', -70.0), ('spice', 2048): row('0.0', -70.0)}
                rc, out = self._run_diff(net, self._base_fake(thd_dk=row('0.0', -75.0), thd_sp=row('0.0', -70.0), step_map=steps), ['--per', '240'])
                self.assertEqual(rc, want, out)

    ENGINE = ('import types\nimport numpy as np\nclass Probe:\n    settings = []\n    def __init__(self, base, params): self.lib = types.SimpleNamespace(probeLatency=lambda h: 0)\n'
              '    def create(self, fs): return 1\n    def process(self, h, x): return MODE(x)\n    def free(self, h): pass\n    def close(self): pass\n')

    def test_aud13_audit4b_wants_whole_finite_signals(self):
        from scipy.io import wavfile
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 't.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n'); wav = os.path.join(td, 'p.wav')
            def go(*args, y=None, oracle=lambda x: x):
                if y is not None: wavfile.write(wav, 48000, y.astype(np.float32))
                with mock.patch.object(audit_mod, 'dk_setup', return_value={'unsup': [], 'model': _FakeModel(oracle)}), mock.patch.object(audit_mod, 'dsp_stamp_line', return_value='# dsp'), \
                     contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                    audit_mod.cmd_audit_4b([net, '--in', 'IN', '--out', 'OUT', '--sec', '0.1', '--level', '-20', *args])
                return str(ctx.exception.code)
            tone = np.sqrt(2) * 0.7745966692414834 * 0.1 * np.sin(2 * np.pi * 1000 * np.arange(4800) / 48000); bad = tone.copy(); bad[7] = np.nan
            self.assertIn('all levels returned THD', go('--product', wav, y=tone), 'control: a pure tone has nothing wrong and nothing to show')
            self.assertIn('the product output at', go('--product', wav, y=bad))
            self.assertIn('the product output at', go('--product', wav, y=tone[:0]))
            self.assertIn('the Oracle output at', go('--product', wav, y=tone, oracle=lambda x: x * np.nan))
            for v in ('nan', '-5'):
                self.assertEqual(go('--product', wav, '--rs', v, y=tone), '2', '--rs ' + v)
            dsp = os.path.join(td, 'dsp')
            for mode, word in (('x[:-9]', 'the Engine gave 4791 of 4800'), ('x * np.nan', 'the product output at')):
                _write(os.path.join(dsp, 'tools', 'diagnostics.py'), self.ENGINE.replace('MODE(x)', mode))
                self.assertIn(word, go('--dsp', dsp))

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
            net = _write(os.path.join(td, 's.net'), '.section MAIN 1\nSW1 SWITCH SPDT C=IN HI=A LO=B\n')
            _write(os.path.join(src, 'a_dk.h'), '// MAIN: --set SW1=HI | end\n')
            _write(os.path.join(src, 'b_dk.h'), '// MAIN: --set SW1=LO | end\n')
            from gmk.inputs import parse_sets
            msg = audit_mod.other_switches(net, None, td, 'MAIN', parse_sets('SW1=HI'))
            self.assertIsNotNone(msg)
            self.assertIn('b_dk.h', msg)
            _write(os.path.join(src, 'b_dk.h'), '// MAIN: --set SW1=HI | end\n')
            self.assertIsNone(audit_mod.other_switches(net, None, td, 'MAIN', parse_sets('SW1=HI')), 'control')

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
        tone = np.sin(2 * np.pi * 1000 * np.arange(n) / fs)      # a constant has nothing in 20 Hz..20 kHz: no measure can hear it
        r_nan = 0.1 * tone
        r_nan[fs // 2] = np.nan
        r_big, y_big = 1e160 * tone, -1e160 * tone
        r_ov, y_ov = -1e308 * tone, 1e308 * tone
        for label, r_arr, y_arr, lim in [
            ('r_nan', r_nan, np.zeros(n), 0.0),
            ('r_1e160', r_big, y_big, 0.0),
            ('diff_overflow', r_ov, y_ov, 0.0),
            ('lim_nan', tone, tone, float('nan')),
            ('control', tone, tone, 0.0),
        ]:
            def fake_runs(gmk, net, opt, fs8, xs, strict=True, levels=None, step_timeout=None, _r=r_arr, _y=y_arr):
                arr = _r if opt.get('--linearize', '') == '' else _y
                return [arr.copy() for _ in xs]
            with mock.patch.object(ospick_mod, 'oracle_runs', side_effect=fake_runs), \
                 mock.patch('gmk.dk.dk_setup', return_value={'devs': [{'ref': 'Q1', 'kind': 'Q'}]}), \
                 mock.patch('scipy.signal.resample_poly', side_effect=lambda a, up, dn: a):
                keep, _ = ospick_mod.auto_linearize('gmk', 'x.net', {}, [''], 2, [0.0], 1.0, [ospick_mod.MUSIC[0]], lim)
            self.assertEqual(keep, ['Q1'] if label == 'control' else [], f'{label}: {keep}')

    def test_osp3_checkpoint_key_and_entries(self):
        with tempfile.TemporaryDirectory() as td, contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            for txt in ('[1, 2, 3]', '"abc"', '{"key": "abc", "completed": {"A": {"best": 2, "ok": {"2": "false"}}, "B": {"best": true, "ok": {}}, "C": 3}}'):
                self.assertEqual(ospick_mod._ckpt_load(_write(os.path.join(td, 'k.json'), txt), 'abc'), {}, txt)
            good = {'A': {'best': 2, 'ok': {'2': True}}, 'B': {'best': None, 'ok': {'2': False}}}
            self.assertEqual(ospick_mod._ckpt_load(_write(os.path.join(td, 'k.json'), json.dumps({'key': 'abc', 'completed': good})), 'abc'), good, 'control')
            net = _write(os.path.join(td, 'x.net'), '.section MAIN 1\nSW1 SWITCH SPDT C=IN HI=OUT LO=B\nR1 R 1k 1=OUT 2=0V\nR2 R 1k 1=B 2=0V\n')
            lib = _write(os.path.join(td, 'm.lib'), '* one\n')
            base = {'net': net, '--models': lib, '--map': '', '--board': None, '--in': 'IN', '--out': 'OUT', '--linearize': '', '--os-list': '2,4', '--wav': None, '--dsp': None, '--checkpoint': os.path.join(td, 'c.json')}
            calls = []
            def fake_pick(argv_sub, memo=None):
                calls.append(1); memo['ok'][2] = True; return 2
            def go(*flags):
                del calls[:]
                with mock.patch.object(ospick_mod, '_os_pick', side_effect=fake_pick), mock.patch.object(ospick_mod, 'vfs_advice', return_value=True), mock.patch.object(ospick_mod, 'nothing_left', return_value=''):
                    ospick_mod._os_pick_configs([net, '--models', lib, '--in', 'IN', '--checkpoint', base['--checkpoint'], *flags], base, [('A', {}, 'SW1=LO'), ('B', {}, 'SW1=HI')], False)
                return len(calls)
            self.assertEqual(go(), 2, 'control: first run measures both')
            self.assertEqual(go(), 0, 'control: the same run reads the checkpoint')
            self.assertEqual(go('--step-timeout', '900'), 0, 'control: a longer timeout is what a resume is for')
            for f in (('--nmr-limit', '6'), ('--strict',), ('--rs', '600')):
                self.assertEqual(go(*f), 2, f'checkpoint reused with {f}')
            go()
            _write(lib, '* two\n')
            self.assertEqual(go(), 2, 'checkpoint reused with other model cards')

    def test_osp4_oracle_runs_checks_finite_len_and_cpp_io(self):
        def go(y, strict):
            def fake_emit(gmk, net, opt, d, step_timeout=None):
                _write(os.path.join(d, 'orc_dk.h'), '// nl ports 1\n'); return _Res(0)
            def fake_step(cmd, timeout, **kw):
                np.asarray(y, dtype=np.float64).tofile(cmd[3]); return _Res(0, '0')
            with mock.patch.object(ospick_mod, 'emit_cmd', side_effect=fake_emit), mock.patch.object(ospick_mod, 'build_cpp', return_value=(0, '', '')), \
                 mock.patch.object(ospick_mod, '_run_step', side_effect=fake_step):
                return ospick_mod.oracle_runs('gmk', 'x.net', {}, 96000.0, [np.zeros(4)], strict=strict, step_timeout=60)
        for strict in (True, False):
            self.assertEqual(go([1, 2, 3, 4], strict)[0].tolist(), [1, 2, 3, 4], 'control')
        for y in ([1, 2, np.nan, 4], [1, 2, np.inf, 4], [1, 2]):
            self.assertIsNone(go(y, False), y)
            with self.assertRaises(SystemExit, msg=y) as ctx:
                go(y, True)
            self.assertIn('cut or holds NaN/inf', str(ctx.exception.code))
        self.assertIn('isfinite', ospick_mod.ORACLE_CPP)
        self.assertRegex(ospick_mod.ORACLE_CPP, r'put\s*=\s*std::fwrite')      # a full disk cut the file and the run said 0 failed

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

    def test_osp8_a_product_that_breaks_is_not_measured_as_clean(self):
        """The main loop with the product Engine and the Oracle replaced: product = input, except for what `mode` breaks."""
        probe = TestAuditSilentPass.ENGINE.replace('MODE(x)', 'mode(x.copy())') + 'def mode(x):\n    %s\n    return x\n'
        def go(mode, *flags):
            with tempfile.TemporaryDirectory() as td:
                net = _write(os.path.join(td, 'n.net'), '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n'); _write(os.path.join(td, 'base', 'tools', 'diagnostics.py'), probe % mode); out, err = io.StringIO(), io.StringIO()
                with mock.patch.object(ospick_mod, '_run_step', return_value=_Res(0)), mock.patch.object(ospick_mod, 'build_cpp', return_value=(1, '', '')), mock.patch.object(ospick_mod, 'vfs_advice', return_value=True), \
                     mock.patch.object(ospick_mod, 'oracle_runs', side_effect=lambda g, n, o, fs, xs, **k: [x[::16] for x in xs]), mock.patch('scipy.signal.resample_poly', side_effect=lambda y, u, d: y), \
                     mock.patch.object(ospick_mod, 'nothing_left', return_value=''), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    try: ospick_mod._os_pick([net, '--in', 'IN', '--out', 'OUT', '--base', os.path.join(td, 'base'), '--os-list', '2', '--no-auto', '--dbfs', '-18,0', *flags]); rc = 0
                    except SystemExit as e: rc = e.code
                return rc, out.getvalue() + (err.getvalue() if rc == 2 else '')
        rc, out = go('pass')
        self.assertEqual(rc, 0, out); self.assertIn('=> os-pick: use --os 2', out)
        for mode, word in (('x[60000] = np.nan', 'cut or holds NaN/inf'), ('x = x[:-9]', 'cut or holds NaN/inf'), ('x[-1] = np.inf', 'cut or holds NaN/inf'), ('x = x * np.nan if len(x) == 4800 else x', 'unstable at +6 dBFS')):
            rc, out = go(mode)
            self.assertEqual(rc, 1, out); self.assertIn(word, out); self.assertNotIn('PASS', out)
        rc, out = go('x = np.clip(x, -.05, .05) if abs(x).max() > .05 else x * np.nan if len(x) != 4800 else x')      # over at both levels, no output at the lower ones the bisection asks for
        self.assertEqual(rc, 1, out); self.assertRegex(out, r'2x: over at every level down to|2x: up to -18')
        for f in ('--vfs-in', '--vfs-out'):
            for v in ('nan', '0', '-1'):
                self.assertIn(f, go('pass', f, v)[1])


FIX = os.path.join(os.path.dirname(KIT), 'fixtures', 'handwritten_ref')


class TestAnchorSilentPass(unittest.TestCase):
    """Every fixture has a control row that must PASS, so a broken fixture (bad ledger, bad header) cannot look like a caught bug."""
    HEAD = '# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n'
    DIV = '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\n'

    def _opt(self, td, **extra):
        o = {
            '--root': td, '--set': '', '--close': '', '--gnd': '0V,GND',
            '--board': None, '--in': 'IN', '--out': 'OUT',
            '--models': None, '--map': '', '--load': '', '--rs': '0',
            '--core': 'on', '--fit': '',
        }
        o.update(extra)
        return o

    def _targets(self, td, *rows):
        """rows = (metric, role, cond, in_dbu, target, tol[, grade]); SRC1 is in the ledger."""
        _write(os.path.join(td, 'sources', 'manifest.tsv'),
               '# id\tkind\ttarget\tdate\tsha256\tpage\tnote\nSRC1\turl\thttps://example.invalid/doc\t2026-12-10\t-\t-\tdoc\n')
        txt = ''.join('\t'.join((f'T{i}', *map(str, r[:6]), 'SRC1', r[6] if len(r) > 6 else 'ap_bench', 'n')) + '\n' for i, r in enumerate(rows, 1))
        return _write(os.path.join(td, 'targets.tsv'), self.HEAD + txt)

    def _eval(self, td, net_text, *rows, **extra):
        net = _write(os.path.join(td, 'n.net'), net_text)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                return anchor_mod.evaluate_anchor(net, self._targets(td, *rows), self._opt(td, **extra))
            except SystemExit as e:
                return {'ok': False, 'errors': [str(e.code)], 'results': []}

    def _wavs(self, td, x, y, fs=48000):
        from scipy.io import wavfile
        wavfile.write(os.path.join(td, 'in.wav'), fs, x.astype(np.float32))
        wavfile.write(os.path.join(td, 'out.wav'), fs, y.astype(np.float32))

    def test_anc1_wav_fr_db_without_signal_in_band_fails(self):
        with tempfile.TemporaryDirectory() as td:
            t = np.arange(48000) / 48000
            row = ('wav_fr_db', 'holdout', 'in_wav=in.wav;out_wav=out.wav', '-', 0.5, 0.5, 'capture')
            x = 0.1 * np.sin(2 * np.pi * 1000 * t)
            self._wavs(td, x, 0.5 * x)
            res = self._eval(td, self.DIV, row)
            self.assertTrue(res['ok'], f'control: {res}')
            x = 0.1 * np.sin(2 * np.pi * 21000 * t)
            self._wavs(td, x, 0.5 * x)
            res = self._eval(td, self.DIV, row)
            self.assertFalse(res['ok'], f'empty 20 Hz..20 kHz band passed: {res}')
            self.assertIn('nothing between 20 Hz and 20 kHz', ' '.join(res['errors']))
            self._wavs(td, 0 * t + 0.1, 0 * t + 0.05)
            res = self._eval(td, self.DIV, row)
            self.assertFalse(res['ok'], f'a DC capture passed: {res}')
            self.assertIn('silence or DC', ' '.join(res['errors']))
            x = 0.1 * np.sin(2 * np.pi * 1000 * t)
            self._wavs(td, x, 0.5 * x)
            res = self._eval(td, '.section MAIN 1\nR1 R 1k 1=IN 2=0V\nR2 R 1k 1=OUT 2=0V\n', row)
            self.assertIn('no output at OUT', ' '.join(res['errors']))

    def test_anc2_wav_metrics_reject_percent_tol(self):
        with tempfile.TemporaryDirectory() as td:
            for m in ('wav_fr_db', 'wav_null_db'):
                row = (m, 'holdout', 'in_wav=a.wav;out_wav=b.wav', '-', 0.5)
                self.assertEqual(anchor_mod.parse_targets(self._targets(td, (*row, '1', 'capture')))[1], [], 'control')
                _, errs = anchor_mod.parse_targets(self._targets(td, (*row, '10%', 'capture')))
                self.assertIn('percentage', ' '.join(errs), f'{m} accepted % tol')
                self.assertFalse(anchor_mod._tol_check(m, 10.0, 0.5, '10%')[0])

    def test_anc3_op_cache_holds_the_input_node_when_rs_is_zero(self):
        net = '.section MAIN 1\nR1 R 1k 1=A 2=V+\nR2 R 1k 1=A 2=0V\nR3 R 1k 1=B 2=V+\nR4 R 1k 1=B 2=0V\n'
        with tempfile.TemporaryDirectory() as td:
            m = _write(os.path.join(td, 'm.tsv'), 'V+\t-\trail\tUNVERIFIED\t10\n')
            opt = {'--in': 'A', '--out': 'B', '--map': m}
            first = ('tp_v', 'fit', 'node=B;in=A;out=B', '-', 5.0, 0.1)
            res = self._eval(td, net, first, ('tp_v', 'holdout', 'node=A;in=B;out=A', '-', 5.0, 0.1), **opt)
            self.assertTrue(res['ok'], f'B is held by the source, A floats to 5 V: {res}')
            res = self._eval(td, net, first, ('tp_v', 'holdout', 'node=B;in=B;out=A', '-', 0.0, 0.1), **opt)
            self.assertEqual([round(r['measured'], 3) for r in res['results']], [5.0, 0.0], 'in=B reused the operating point of in=A')

    def test_anc4_fr_db_diode_is_measured_and_load_rs_count(self):
        with tempfile.TemporaryDirectory() as td:
            row = lambda cond, tgt: ('fr_db', 'holdout', cond, '-', tgt, 0.1)
            self.assertTrue(self._eval(td, self.DIV, row('f=1000', -6.02))['ok'], 'control')
            lib = _write(os.path.join(td, 'm.lib'), '* gmk: UNVERIFIED src=test\n.MODEL 1N4148 D (IS=2.52e-9 N=1.752 RS=0.568)\n'); m = _write(os.path.join(td, 'm.tsv'), 'V+\t-\trail\tUNVERIFIED\t10\n'); cards = {'--models': lib, '--map': m}
            shunt = self.DIV + 'D1 DIODE 1N4148 A=OUT K=0V\nD2 DIODE 1N4148 A=0V K=OUT\n'
            self.assertTrue(self._eval(td, shunt, row('f=1000', -6.02), row('f=2000;ref_f=1000', 0.0), **cards)['ok'], 'control: a clipper at rest is as good as open')
            for typ in ('D', 'DIODE'):      # `D` is the type of fixtures/handwritten_ref; a ground leg in --in is the same input
                for inp in ('IN', 'IN,0V'):
                    res = self._eval(td, shunt.replace(' DIODE ', f' {typ} '), row('f=1000', -6.02), **cards, **{'--in': inp})
                    self.assertTrue(res['ok'], f'{typ} --in {inp}: {res}')
            on = 'R1 R 1k 1=IN 2=OUT\nC1 C 1000u 1=OUT 2=X\nD1 DIODE 1N4148 A=X K=0V\nR2 R 1k 1=V+ 2=X\n'      # 9.4 mA: about 5 ohm
            res = self._eval(td, '.section MAIN 1\n' + on, row('f=1000', 0.0), **cards)
            self.assertFalse(res['ok'], f'a conducting diode was left open: {res}')
            self.assertLess(res['results'][0]['measured'], -43.0)
            res = self._eval(td, '.section MAIN 1\n' + on, row('f=1000;rs=1000', -51.8), **cards)
            self.assertLess(res['results'][0]['measured'], -49.0, 'rs did not reach the DK model')
            res = self._eval(td, self.DIV + 'M1 NMOS BS170 D=OUT G=IN S=0V\nD1 D 1N4148 A=OUT K=0V\n', row('f=1000', -6.02), **cards)
            self.assertRegex(' '.join(res['errors']), r'leaves D1, M1 OPEN')
            res = self._eval(td, self.DIV, row('f=1000', -6.02), **{'--set': 'BADTOKEN'})
            self.assertFalse(res['ok'], f'a --set token without = was dropped: {res}')
            # 1k into 1k || 1k = -9.54 dB; with 1k source impedance 2k into 500 = -13.98 dB
            for cond, extra, tgt in (('load=OUT,0V=1k', {}, -9.542), ('load=OUT,0V=1k;rs=1000', {}, -13.979), ('f=1000', {'--load': 'OUT,0V=1k', '--rs': '1000'}, -13.979)):
                res = self._eval(td, self.DIV, row(cond, tgt), **extra)
                self.assertTrue(res['ok'], f'{cond} {extra}: {res}')
                self.assertFalse(self._eval(td, self.DIV, row(cond, -6.02), **extra)['ok'], 'load/rs were ignored')
            res = self._eval(td, self.DIV, row('load=NOPE,0V=1k', -6.02))
            self.assertIn('NOPE', ' '.join(res['errors']))
            two = self._eval(td, self.DIV, row('f=1000', -6.02), ('fr_db', 'fit', 'load=OUT,0V=1k', '-', -9.542, 0.1))
            self.assertTrue(two['ok'], f'one cache entry for two loads: {two}')

    def test_anc5_thd_and_time_reject_negative_target_and_unmeasured(self):
        with tempfile.TemporaryDirectory() as td:
            for m in ('thd_pct', 'thd_max_pct', 'tau_atk_ms', 'tau_rel_ms'):
                self.assertEqual(anchor_mod.parse_targets(self._targets(td, (m, 'holdout', 'f=1000', 0, 5.0, '-')))[1], [], 'control')
                _, errs = anchor_mod.parse_targets(self._targets(td, (m, 'holdout', 'f=1000', 0, -5.0, '-')))
                self.assertIn('negative', ' '.join(errs), m)
        self.assertTrue(anchor_mod._tol_check('thd_pct', 0.01, 0.01, '-')[0], 'control')
        for m, v, tgt, tol in (('thd_pct', -10.0, 0.01, '-'), ('thd_pct', float('-inf'), 0.01, '-'), ('thd_max_pct', -1.0, 0.5, '-'),
                               ('wav_null_db', float('-inf'), -20.0, '-'), ('wav_fr_db', float('nan'), 0.5, '-'), ('out_dbu', float('nan'), 0.0, 'res=1')):
            r = anchor_mod._tol_check(m, v, tgt, tol)
            self.assertFalse(r[0], (m, v, r))
            self.assertGreater(anchor_mod._err_ratio({'pass': r[0], 'delta': r[1], 'tol': r[2]}), 1.0, 'ranked as a good netlist')

    def test_anc6_7_parse_targets_refuses_what_it_would_ignore(self):
        with tempfile.TemporaryDirectory() as td:
            fr = lambda cond, tol='0.5': ('fr_db', 'holdout', cond, '-', 0, tol)
            wav = lambda cond: ('wav_fr_db', 'holdout', 'in_wav=a.wav;out_wav=b.wav' + cond, '-', 0.5, 0.5, 'capture')
            for ok in (fr('f=1000;ref_f=100;set=SW1=HI,P1=0.5;load=OUT,0V=1k;rs=600'), wav(';vfs=2'), ('out_dbu', 'holdout', 'at=in', 0, 0, '-')):
                self.assertEqual(anchor_mod.parse_targets(self._targets(td, ok))[1], [], 'control')
            for row, word in ((fr('foo=bar'), 'foo'), (fr('f=100;f=1000'), 'twice'), (fr('f=1000', ''), 'empty tol'), (wav(';vfs=0'), 'vfs'), (wav(';vfs=nan'), 'vfs'),
                              (fr('rs=-5'), 'rs'), (fr('set=BADTOKEN'), 'BADTOKEN'), (('out_dbu', 'holdout', 'at=output', 0, 0, '-'), 'at='), (fr('core=of'), 'core')):
                _, errs = anchor_mod.parse_targets(self._targets(td, row))
                self.assertIn(word, ' '.join(errs), f'{row} was read without a word')
            p = self._targets(td, fr('f=1000'))
            _write(p, _read(p).rstrip('\n') + '\textra1\textra2\n')
            self.assertIn('12 columns', ' '.join(anchor_mod.parse_targets(p)[1]))

    def test_anc8_fit_physical_does_not_score_nan_as_a_perfect_fit(self):
        """max(0.0, nan) is 0.0: a step that measured nothing was the best one."""
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 'n.net'), self.DIV)
            seen = []
            row = {'id': 'T1', 'metric': 'wav_null_db', 'role': 'fit', 'measured': float('nan'), 'target': -40.0, 'pass': False, 'delta': 'x'}
            def fake_min(f, x0, **kw):
                seen.append(f(x0)); return mock.Mock(x=x0)
            with mock.patch.object(anchor_mod, 'evaluate_anchor', return_value={'ok': False, 'errors': [], 'results': [row]}), \
                 mock.patch('scipy.optimize.minimize', side_effect=fake_min), \
                 contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                anchor_mod._cmd_anchor_fit_physical([net, '--targets', self._targets(td, ('fr_db', 'holdout', 'f=1000', '-', 0, 1)), '--bounds', 'R=1:2', '--root', td])
            self.assertEqual(seen, [1e9])


class TestValidatorsSilentPass(unittest.TestCase):
    """Bodies are the real evidence of fixtures/handwritten_ref: each one passes, then one thing is changed."""
    def test_val1_verify_cpp_needs_the_header_line_of_the_shipped_header(self):
        sha = 'b6b4fb5a' + '0' * 56
        body = re.sub(r'(?m)^gear_dk\.h: .*\n', '', _read(os.path.join(FIX, 'tests', 'verify_cpp_ref.txt')))
        hdr = '# verify-cpp header: source/dut_dk.h sha256 b6b4fb5a\n'
        body = re.sub(r'(?m)^# verify-cpp header:.*\n', hdr, body)
        body = re.sub(r'(?m)^# cmd:.*$', '# cmd: gmk.py dk verify-cpp n.net --outdir source --name dut --oracle-spice', body)
        with tempfile.TemporaryDirectory() as td:
            check = lambda b: val_mod._validate_verify_cpp(b, 'v.txt', shipped_dk_headers=[('source/dut_dk.h', sha)], root=td)
            self.assertEqual(check(body), [], 'control')
            for label, b in (('missing', body.replace(hdr, '')), ('fenced', body.replace(hdr, '```\n' + hdr + '```\n'))):
                errs = check(b)
                self.assertTrue(errs, f'{label} header line passed')
                self.assertIn('missing `# verify-cpp header:`', errs[0], label)

    def test_val2_val3_pluginval_names_and_failed_lines(self):
        with tempfile.TemporaryDirectory() as td:
            real_b = _write(os.path.join(td, 'build', 'Real.vst3'), b'\x7fELF' + b'\x00' * 16)
            head = f'# vst3 Real.vst3 sha256 {val_mod.vst3_sha(real_b)}\n'
            run = f'Strictness level: 10\nStarted validating: {real_b}\n'
            check = lambda b: ' | '.join(val_mod._validate_pluginval(b, 'pv.txt', td))
            self.assertEqual(check(head + run + '12 tests, 0 FAILED\nSUCCESS\n'), '', 'control')
            self.assertIn('Fake.vst3', check(head + '# vst3 Fake.vst3 sha256 0000000000000000\n' + run + 'SUCCESS\n'))
            self.assertIn('1 FAILED line', check(head + run + 'FAILED: crash (0 FAILED tests reported earlier)\nSUCCESS\n'))
            self.assertIn('1 FAILED line', check(head + run + '10 FAILED\nSUCCESS\n'))
            other = _write(os.path.join(td, 'build', 'Untested.vst3'), b'\x7fELF' + b'\x01' * 16)
            self.assertIn('Untested.vst3', check(head + run + 'SUCCESS\n'))
            stamp, ran = f'# vst3 Untested.vst3 sha256 {val_mod.vst3_sha(other)}\n', f'Strictness level: 10\nStarted validating: {other}\n'
            log = os.path.join(td, 'evidence', 'pluginval_other.txt')
            for name, txt in (('stamp only', stamp), ('failed', stamp + ran + '*** FAILED: 1 test\n'), ('older build', '# vst3 Untested.vst3 sha256 0123456789abcdef\n' + ran + 'SUCCESS\n')):
                _write(log, txt)
                self.assertIn('Untested.vst3', check(head + run + 'SUCCESS\n'), f'{name}: a log that is no pass counted as a test')
            _write(log, stamp + ran + 'SUCCESS\n')
            self.assertEqual(check(head + run + 'SUCCESS\n'), '', 'control: one log per plugin, each is judged on its own')
            both = head + f'# vst3 Untested.vst3 sha256 {val_mod.vst3_sha(other)}\n' + run + 'SUCCESS\n'
            self.assertEqual(check(both + f'Started validating: {other}\nSUCCESS\n'), '', 'control: two runs in one log')
            self.assertIn('no SUCCESS after', check(both + f'Started validating: {other}\nStarting test\n'))

    def test_val4_val5_val15_release_verdict_bad(self):
        with tempfile.TemporaryDirectory() as td:
            for txt in (
                'Summary: 1 FAILED: Allocator crashed\n',
                'Summary: 9 FAILED: crash\n',
                'Summary: 10 FAILED: crash\n',
                '# diag => FAIL broken\n',
                '# diag Mutation score: 0 / 20\n',
                '# diag rc=1\n',
                'audit-diff not run: ngspice missing\n',
            ):
                p = _write(os.path.join(td, 'ev.txt'), txt)
                self.assertTrue(val_mod.release_verdict_bad(p, ''), f'missed: {txt!r}')
            for txt in ('# diag negative control: expected fail\n', 'Summary: 0 FAILED: none\n', '# diag verdict SỬA\n=> BỎ QUA\n', '# diag Mutation score: 20 / 20\n'):
                self.assertEqual(val_mod.release_verdict_bad(_write(os.path.join(td, 'ok.txt'), txt), ''), [], txt)

    def test_val6_val7_val8_audit4b_blocks_band_coverage(self):
        body = _read(os.path.join(FIX, 'tests', 'audit4b_ref.txt'))
        check = lambda b: ' | '.join(val_mod._validate_audit4b(b, 'a4b.txt'))
        self.assertEqual(check(body), '', 'control')
        tail = ' === 4B vs 4A ORACLE (4800 samples @ 48000 Hz, 1000 Hz @ 20 dBu, Oracle 16x) ===\nNull (B-A re A rms)           -90.0 dB  PASS\n=> PASS\n'
        self.assertIn('level block 4 incomplete', check(body + tail))
        self.assertIn('belong to no level', check(re.sub(r'(?m)^===.*\n', '', body)))
        for band in ('--band 20000 --band 5000', '--band 5000 --band 20000', '--band -100', '--band nan'):
            self.assertIn('judged the null only up to', check(re.sub(r'(?m)^(# cmd:.*)$', r'\1 ' + band, body)), band)
        self.assertEqual(check(re.sub(r'(?m)^(# cmd:.*)$', r'\1 --band 20000', body)), '', 'control')
        self.assertNotIn('different level(s)', ' '.join(val_mod.audit4b_coverage([body], {}, constant=True)), 'control')
        self.assertNotIn('different level(s)', ' '.join(val_mod.audit4b_coverage([body.replace('=== 4B', ' === 4B')], {}, constant=True)), 'the validator reads an indented header, so must the coverage')
        for lost in ('no level', 'nan dBu'):
            errs = val_mod.audit4b_coverage([body.replace('@ 6 dBu', '@ ' + lost)], {}, constant=True)
            self.assertIn('only 2 different level(s)', ' '.join(errs), lost)

    def test_val9_cpu_nan(self):
        self.assertEqual(val_mod._validate_cpu('host @ 48 kHz\n5.0% CPU\n', 'c.txt'), [], 'control')
        self.assertEqual(val_mod._validate_cpu('host @ 48 kHz\n5e-1% CPU\n', 'c.txt'), [], 'control')
        for bad in ('nan', 'inf', '-1.0', '1e3'):
            self.assertIn(f'CPU {bad}% CPU invalid', ' '.join(val_mod._validate_cpu(f'host @ 48 kHz\n5.0% CPU\n{bad}% CPU\n', 'c.txt')))

    def test_val10_harmonics_on_a_line_without_its_head(self):
        body = _read(os.path.join(FIX, 'tests', 'verify_cpp_ref.txt'))
        self.assertEqual(val_mod._validate_verify_cpp(body, 'v.txt'), [], 'control')
        bad = body + 'max harm diff (> -90 dBc) 50.0 dB, max residual -10.0 dBc\n'
        self.assertIn('harmonic/residual exceeds', ' '.join(val_mod._validate_verify_cpp(bad, 'v.txt')))

    def test_val11_val12_hph_reports_are_found(self):
        with tempfile.TemporaryDirectory() as td:
            far = _write(os.path.join(td, 'MP566_far.txt'), 'x' * 70000 + '\n# hph validate foo\n')
            p16 = _write(os.path.join(td, 'win_report.txt'), '# hph validate bar\n'.encode('utf-16'))
            note = _write(os.path.join(td, 'notes.md'), 'about hph validate\n')
            got = val_mod.hph_files(td)[0]
            self.assertIn(far, got, 'line behind the first 64 KB')
            self.assertIn(p16, got, 'UTF-16')
            self.assertNotIn(note, got, 'control')

    HPH = ('# vst3 MP566.vst3 sha256 ' + '0' * 16 + '\n# hph validate MP566.vst3 (rc 0)\n# heap calls inside process(): same thread 0, other threads 12\n'
           '=== Validation Report: MP566 (AB) ===\n' + ''.join(f'  [PASS] {c} | t (0.00 ms)\n         -> {t}\n' for c, t in (
               ('ABI & Extensions', '8/12'), ('Ports', '2'), ('Parameters', '7'), ('State & Determinism', 'State bytes: 356, post-reset max sample delta: 0.00e0'),
               ('DSP Invariance', 'Max delta across block sizes: 0.00e0'), ('Numerical Health', 'NaNs: 0, Infs: 0, Subnormals: 0'),
               ('Real-Time Safety', 'RT allocs: 0, RT frees: 0, bytes: 0, thread violations: 0'), ('Bypass & Smoothing', 'x'), ('Extended Contracts', 'x')))
           + '\nSummary: 9/9 checks passed (0 failed)\n=> PASS\n')

    def test_val13_val14_hph_every_figure_counts(self):
        self.assertEqual(val_mod._validate_hph(self.HPH, 'h.txt'), [], 'control')
        self.assertEqual(val_mod.hph_measured(self.HPH), [], 'control')
        blk = 'Max delta across block sizes: 0.00e0'
        self.assertIn('difference infinity', ' '.join(val_mod.hph_measured(self.HPH.replace(blk, 'Max delta across block sizes: infinity'))))
        for a, b, word in ((blk, blk + ' | Max delta across block sizes: 1.04e0', 'block-size difference 1.04e0'),
                           ('NaNs: 0, Infs: 0, Subnormals: 0', 'NaNs: 0, Infs: 0, Subnormals: 0 | NaNs: 3, Infs: 0, Subnormals: 0', 'NaNs: 3'),
                           ('bytes: 0, thread violations: 0', 'bytes: 0, thread violations: 0 | RT allocs: 0, RT frees: 0, bytes: 0, thread violations: 2', '2 thread violation')):
            self.assertIn(word, ' '.join(val_mod._validate_hph(self.HPH.replace(a, b), 'h.txt')))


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

    def _verify(self, td, csv_text, *flags, model='.MODEL D1 D (IS=1e-9 N=1.8 RS=0.1)\n', name='D1', kind='diode', vals=None):
        """-> (rc, stdout). vals: what ngspice writes per point (i(V1)); None = the run is not faked."""
        lib = _write(os.path.join(td, 'm.lib'), model); csv = _write(os.path.join(td, 'd.csv'), csv_text); out = io.StringIO()
        def fake(ng, cir, text, wd, timeout):
            _write(os.path.join(wd, 'ver_out.txt'), ''.join(f' 0.0 {v}\n' for v in vals)); return _Res(0, '')
        with mock.patch.object(fc_mod, '_find_ngspice', return_value='ngspice'), mock.patch.object(fc_mod, '_run_guarded', side_effect=fake), \
             mock.patch.object(sys, 'argv', ['fit_curve.py', 'verify', lib, name, csv, '--kind', kind, '--out', '-', '--json', *flags]), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                fc_mod.main(); rc = 0
            except SystemExit as e:
                rc = e.code
        return rc, out.getvalue()

    def test_fit2_verify_max_err_none_json_not_pass(self):
        with tempfile.TemporaryDirectory() as td:
            csv = '0.5,1e-5\n0.6,1e-4\n0.7,1e-3\n0.8,1e-2\n0.9,2e-2\n'; vals = (-1e-5, -1e-4, -1e-3, -1e-2, -2e-2)
            rc, out = self._verify(td, csv, vals=vals)
            obj = json.loads(out.splitlines()[-1])
            self.assertEqual((rc, obj['pass'], obj['status']), (0, True, 'PASS'), 'control: exact card, default threshold')
            rc, out = self._verify(td, csv, '--max-err', 'none', vals=vals)
            obj = json.loads(out.splitlines()[-1])
            self.assertEqual((rc, obj['pass'], obj['status'], obj['exit_code']), (0, False, 'NO_THRESHOLD', 0), 'nothing was checked, so not a PASS')

    def test_fit3_read_csv_rejects_nan_or_inf_first_row(self):
        with tempfile.TemporaryDirectory() as td:
            for txt in ('nan,0.001\n0.5,0.001\n0.6,0.005\n', 'inf,0.001\n0.5,0.001\n0.6,0.005\n'):
                p = _write(os.path.join(td, 'x.csv'), txt)
                with self.assertRaises(SystemExit, msg=txt):
                    fc_mod._read_csv(p, 2)

    def test_fit4_fit_opto_light_must_lower_the_resistance(self):
        self.assertGreater(fc_mod.fit_opto(np.array([[0.0, 1e6], [0.01, 1e3]]))[0]['R_ON'], 0, 'control')
        for lit in (2e5, 1e5):
            with self.assertRaises(SystemExit) as ctx, np.errstate(all='ignore'):
                fc_mod.fit_opto(np.array([[0.0, 1e5], [0.01, lit]]))
            self.assertIn('dark resistance', str(ctx.exception.code))
        rows = np.array([[0.0, 1e5], *([i, 1e5 * 10 ** (k / 3)] for k, i in enumerate((1e-4, 1e-3, 1e-2, 3e-2)))])
        with self.assertRaises(SystemExit):
            fc_mod.fit_opto(rows)

    def test_fit5_fit_zener_sections_temperature_and_nan_error(self):
        d = np.array([[-5.0, 1e-4], [-5.1, 1e-3], [-5.2, 5e-3], [-5.3, 1e-2], [-5.4, 2e-2], [-5.5, 4e-2]])
        self.assertTrue(math.isfinite(fc_mod.fit_zener_sections(d)[1]), 'control')
        for t in (-300.0, -273.15, float('nan'), float('inf')):
            with self.assertRaises(SystemExit, msg=t) as ctx, np.errstate(all='ignore'):
                fc_mod.fit_zener_sections(d, temp_c=t)
            self.assertIn('temperature', str(ctx.exception.code))
        fwd = np.vstack([d, [[0.5, 1e-5], [0.6, 1e-4], [0.7, 1e-3]]])
        with mock.patch.object(fc_mod, 'fit_device', return_value=('D (IS=1e-9 N=1.8 RS=0.1 )', float('nan'), [])), self.assertRaises(SystemExit):
            fc_mod.fit_zener_sections(fwd)

    def test_fit7_fit_device_too_few_points_and_nan_from_ngspice(self):
        def fake(val):
            def run(ng, cir, text, wd, timeout):
                _write(os.path.join(wd, 'fit_out.txt'), ''.join(f' 0.0 {val}\n' for _ in range(text.count('wrdata')))); return _Res(0, '')
            return run
        three = np.array([[0.6, 1e-4], [0.7, 1e-3], [0.8, 1e-2]])
        with mock.patch.object(fc_mod, '_find_ngspice', return_value='ngspice'):
            with mock.patch.object(fc_mod, '_run_guarded', side_effect=fake('-1e-3')):
                self.assertTrue(math.isfinite(fc_mod.fit_device('diode', three)[1]), 'control')
                for d in (three[:1], np.vstack([three[:2], three[:2]])):
                    with self.assertRaises(SystemExit) as ctx:
                        fc_mod.fit_device('diode', d)
                    self.assertIn('at least 3', str(ctx.exception.code))
            with mock.patch.object(fc_mod, '_run_guarded', side_effect=fake('nan')), self.assertRaises(SystemExit) as ctx:
                fc_mod.fit_device('diode', three)
            self.assertIn('no value', str(ctx.exception.code))

    def test_fit8_pentode_reads_only_the_printed_current(self):
        """A line with `vp` and `=` that is not the answer shifted every value by one point."""
        model = '.MODEL P1 PENTODE (MU=30 EX=1.35 KG1=1000 KP=200 KVB=20)\n'
        rows = '-1,140,0,100,1e-3\n-1,140,0,150,2e-3\n-1,140,0,200,3e-3\n-1,140,0,250,4e-3\n-1,140,0,300,5e-3\n'
        good = ''.join(f'-i(vp) = {i}e-3\n' for i in range(1, 6))
        with tempfile.TemporaryDirectory() as td:
            for txt, want in ((good, 0), ('Warning: vp: dc value used = 1e-3\n' + good.replace('-i(vp) = 5e-3\n', ''), 1)):
                lib = _write(os.path.join(td, 'm.lib'), model); csv = _write(os.path.join(td, 'd.csv'), rows); rc = 0
                with mock.patch.object(fc_mod, '_find_ngspice', return_value='ngspice'), mock.patch.object(fc_mod, '_run_guarded', return_value=_Res(0, txt)), \
                     mock.patch.object(sys, 'argv', ['fit_curve.py', 'verify', lib, 'P1', csv, '--kind', 'pentode', '--out', '-', '--max-err', '60']), contextlib.redirect_stdout(io.StringIO()) as o:
                    try: fc_mod.main()
                    except SystemExit as e: rc = e.code
                self.assertEqual(rc, want, o.getvalue())

    def test_fit11_ngspice_failed(self):
        with contextlib.redirect_stderr(io.StringIO()):
            for rc, err in ((1, 'run aborted'), (1, 'Fatal'), (-11, ''), (2, ''), (1, 'Error: x')):
                self.assertTrue(fc_mod._ngspice_failed(_Res(rc, '', err)), (rc, err))
            for rc, err in ((0, 'Error in a comment'), (1, '')):
                self.assertFalse(fc_mod._ngspice_failed(_Res(rc, '', err)), (rc, err))

    def test_fit12_13_cli_temp_pol_and_opto_rows(self):
        with tempfile.TemporaryDirectory() as td:
            csv = _write(os.path.join(td, 'd.csv'), '0.5,1,1e-5\n0.6,2,1e-4\n0.7,3,1e-3\n0.8,4,1e-2\n')
            for flags, word in ((('--t', 'nan'), '--t'), (('--t', '-300'), '--t'), (('--t', 'warm'), '--t'), (('--pol', 'INVALID'), '--pol')):
                err = io.StringIO()
                with mock.patch.object(sys, 'argv', ['fit_curve.py', 'bjt', csv, '--name', 'Q1', '--src', 'S1', *flags]), \
                     mock.patch.object(fc_mod, 'fit_device', return_value=('NPN (IS=1e-14)', 1.0, [])), \
                     contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as ctx:
                    fc_mod.main()
                self.assertEqual(ctx.exception.code, 2, flags)
                self.assertIn(word, err.getvalue())
            model = '.MODEL O1 OPTO (R_DARK=1e6 R_ON=1e3)\n'
            rc, _ = self._verify(td, '0,1e6\n1e-3,1e4\n2e-3,-5e3\n5e-3,2e3\n1e-2,1e3\n', kind='opto', name='O1', model=model, vals=())
            self.assertIn('resistance must be > 0', str(rc))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
