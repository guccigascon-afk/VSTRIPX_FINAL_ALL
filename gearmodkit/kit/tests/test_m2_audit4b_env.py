#!/usr/bin/env python3
"""M2 Item 5 TDD tests:
1. audit.py settled rerun calls run_cmd with default_timeout=2400.0 so CLI --timeout propagates,
   and timeout prints `=> FAIL audit-diff (settled rerun timed out after ...)` with rc=1.
2. pots_not_set and pots_probe check accept ganged `--set R1=0.5` for R1A/R1B via core.setpos,
   and still FAIL when truly missing or mismatched or non-finite.
3. core.dsp_stamp_line ignores GMK_DECISIONS env var when decisions=None.
"""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, '..', 'tools'))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import audit, core


class TestAuditDiffSettledTimeout(unittest.TestCase):
    def test_settled_rerun_uses_run_cmd_and_timeout_message(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_ad_') as td:
            net = os.path.join(td, 't.net')
            with open(net, 'w', encoding='utf-8') as _f:
                _f.write('R1 R 1k 1=IN 2=OUT\n')
            calls = []

            def fake_run_cmd(cmd, **kw):
                calls.append((cmd, kw))
                if 'dc' in cmd:
                    return subprocess.CompletedProcess(cmd, 0, '', '')
                if 'ac' in cmd:
                    return subprocess.CompletedProcess(cmd, 0, '', '')
                if 'thd' in cmd:
                    # write THD CSV with mismatch to force settled rerun
                    csv_p = cmd[cmd.index('--csv') + 1]
                    if os.path.basename(csv_p) == 'dk_thd.csv':
                        with open(csv_p, 'w', encoding='utf-8') as fh:
                            fh.write('0,0,0.0,-40.0\n')
                    else:
                        with open(csv_p, 'w', encoding='utf-8') as fh:
                            fh.write('0,0,0.0,-20.0\n')
                    return subprocess.CompletedProcess(cmd, 0, '', '')
                if 'audit-diff' in cmd:
                    # simulate timeout returned by run_cmd
                    return subprocess.CompletedProcess(cmd, core.EXIT_TOOL_ERROR, '', 'FAIL timeout after 7s (python3)')
                return subprocess.CompletedProcess(cmd, 0, '', '')

            buf = io.StringIO()
            with (
                mock.patch.object(audit, 'run_cmd', side_effect=fake_run_cmd),
                mock.patch.object(audit, 'ngspice_bin', return_value='/usr/bin/ngspice'),
                mock.patch.object(audit, 'dk_setup', return_value={'unsup': []}),
                mock.patch.object(audit, 'read_fr', return_value=([1000.0], [0.0], [0.0])),
                mock.patch.object(audit, 'openloop_balanced', return_value=None),
                contextlib.redirect_stdout(buf),
                self.assertRaises(SystemExit) as cm,
            ):
                audit.cmd_audit_diff([net, '--in', 'IN', '--out', 'OUT', '--levels', '0'])
            self.assertEqual(cm.exception.code, 1)
            settled = [(c, kw) for c, kw in calls if 'audit-diff' in c]
            self.assertEqual(len(settled), 1, f'expected run_cmd call for settled audit-diff rerun, calls={calls}')
            _cmd, kw = settled[0]
            self.assertEqual(kw.get('default_timeout'), 2400.0)
            self.assertIs(kw.get('capture_output'), False)
            out = buf.getvalue()
            self.assertIn('=> FAIL audit-diff (settled rerun timed out after 7s)', out)


class TestAudit4bGangedPots(unittest.TestCase):
    def test_pots_not_set_accepts_ganged_ref(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_pot_') as td:
            net = os.path.join(td, 'g.net')
            with open(net, 'w', encoding='utf-8') as _f:
                _f.write(
                    '.section MAIN 1\n'
                    'R1A POT 10k HI=IN W=W1 LO=0V\n'
                    'R1B POT 10k HI=IN2 W=W2 LO=0V\n'
                    'R2 POT 10k HI=W1 W=OUT LO=0V\n'
                )
            self.assertEqual(audit.pots_not_set(net, 'MAIN', 'R1=0.5,R2=0.2'), [])
            self.assertEqual(audit.pots_not_set(net, 'MAIN', 'R2=0.2'), ['R1A', 'R1B'])
            self.assertEqual(audit.pots_not_set(net, 'MAIN', 'R1A=0.5,R2=0.2'), ['R1B'])

    def test_pots_probe_accepts_ganged_set_and_rejects_mismatch_or_missing(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_pp_') as td:
            net = os.path.join(td, 'g.net')
            dsp = os.path.join(td, 'dsp')
            os.makedirs(os.path.join(dsp, 'source'), exist_ok=True)
            os.makedirs(os.path.join(dsp, 'tests'), exist_ok=True)
            os.makedirs(os.path.join(dsp, 'tools'), exist_ok=True)
            with open(net, 'w', encoding='utf-8') as _f:
                _f.write(
                    'R1A POT 10k HI=IN W=W1 LO=0V\n'
                    'R1B POT 10k HI=IN W=OUT LO=0V\n'
                )
            with open(os.path.join(dsp, 'tests', 'render_wav.cpp'), 'w', encoding='utf-8') as _f:
                _f.write('// stub\n')
            with open(os.path.join(dsp, 'tests', 'pots_probe.cpp'), 'w', encoding='utf-8') as _f:
                _f.write('// stub\n')
            with open(os.path.join(dsp, 'tools', 'compiler.py'), 'w', encoding='utf-8') as _f:
                _f.write('def compile_cpp(src, out, inc): return out\n')

            def run_case(set_str, probe_out='R1A=0.500000,R1B=0.500000\n'):
                def fake_run_cmd(cmd, **kw):
                    exe = os.path.basename(cmd[0])
                    if exe == 'lat':
                        return subprocess.CompletedProcess(cmd, 0, '0', '')
                    if exe == 'pots_probe':
                        return subprocess.CompletedProcess(cmd, 0, probe_out, '')
                    if exe == 'render':
                        # trigger early stop after pots check by returning rc 1
                        return subprocess.CompletedProcess(cmd, 1, b'', b'stop_after_pots')
                    return subprocess.CompletedProcess(cmd, 0, '', '')

                buf = io.StringIO()
                with (
                    mock.patch.object(audit, 'run_cmd', side_effect=fake_run_cmd),
                    contextlib.redirect_stdout(buf),
                ):
                    try:
                        audit.cmd_audit_4b([
                            net, '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
                            '--dsp', dsp, '--set', set_str, '--sec', '0.05', '--levels', '-20',
                        ])
                        return 0, buf.getvalue()
                    except SystemExit as e:
                        return e.code, buf.getvalue() + (str(e.code) if isinstance(e.code, str) else '')

            # Ganged --set R1=0.5 satisfies R1A and R1B in pots_probe!
            _code, out_ok = run_case('R1=0.5')
            self.assertIn('pots: product R1A=0.500000,R1B=0.500000 = --set (tol 1e-3)', out_ok, out_ok)
            self.assertNotIn('POT R1A', out_ok)
            # Mismatched ganged value still FAILs
            _code, out_mis = run_case('R1=0.7')
            self.assertIn('POT R1A: --set 0.7', out_mis, out_mis)
            # Missing pot still FAILs
            _code, out_miss = run_case('R1A=0.5')
            self.assertIn('POT R1B not', out_miss, out_miss)
            # Non-finite nan still FAILs
            _code, out_nan = run_case('R1=nan')
            self.assertIn('POT R1A not a number', out_nan, out_nan)


class TestDspStampIgnoresEnvVar(unittest.TestCase):
    def test_dsp_stamp_line_ignores_gmk_decisions_env(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_env_') as td:
            os.makedirs(os.path.join(td, 'dsp'), exist_ok=True)
            with open(os.path.join(td, 'dsp', 'a.h'), 'w', encoding='utf-8') as _f:
                _f.write('// a\n')
            with open(os.path.join(td, 'DECISIONS.md'), 'w', encoding='utf-8') as _f:
                _f.write('# D1\n\n## Gate\n- dsp: dsp/a.h\n- dsp_src: dsp/a.h\n')
            with open(os.path.join(td, 'DECISIONS_alt.md'), 'w', encoding='utf-8') as _f:
                _f.write('# D2\n\n## Gate\n- dsp: dsp/a.h\n- dsp_src: dsp/a.h\n')
            with mock.patch.dict(os.environ, {'GMK_DECISIONS': 'DECISIONS.md'}):
                line = core.dsp_stamp_line(td)
            self.assertTrue(line.startswith('# dsp stamp: none ('), f'expected none when two ledgers exist even with GMK_DECISIONS env, got {line!r}')
            self.assertIn('several ledgers', line)


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
