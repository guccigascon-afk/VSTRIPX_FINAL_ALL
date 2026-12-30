#!/usr/bin/env python3
"""M2 Item 3 TDD tests:
1. ospick.py uses opt='-O2' in trial CPU build (matching _cpu_product) and core.build_cpp maps MSVC opt flags.
2. ospick.py maintains Pareto candidates across evaluated runs, computes the non-dominated front
   (lower cpu vs lower nmr_db), emits `# pareto: ...`, and preserves `product:` + `=> os-pick: use --os ...`.
3. dk/partition.py preserves --linearize refs belonging to each stage (and merges --linearize-stage1 on stage 0;
   drops refs belonging to other stages; handles globs).
"""
import contextlib
import io
import os
import re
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

from gmk import core, ospick
from gmk.dk import partition as dk_part


class TestBuildCppMsvcOpt(unittest.TestCase):
    def test_msvc_opt_mapping(self):
        cases = (
            ('-O0', '/Od'),
            ('-O1', '/O1'),
            ('-O2', '/O2'),
            ('-O3', '/O2'),
            ('-Os', '/O2'),
            ('-Ofast', '/O2'),
        )
        for gcc_opt, want_msvc in cases:
            seen = []

            def fake_run_cmd(cmd, **kw):
                seen.append(cmd)
                return subprocess.CompletedProcess(cmd, 0, '', '')

            fake_compiler = types.SimpleNamespace(toolchain=lambda: ('cl.exe', None))
            fake_spec = types.SimpleNamespace(loader=types.SimpleNamespace(exec_module=lambda m: setattr(m, 'toolchain', fake_compiler.toolchain)))
            with (
                mock.patch.object(core.os, 'name', 'nt'),
                mock.patch.object(core.os.path, 'isfile', side_effect=lambda p: str(p).endswith('compiler.py')),
                mock.patch.dict(os.environ, {'GMK_NO_CACHE': '1'}),
                mock.patch.object(core.shutil, 'which', return_value=None),
                mock.patch('importlib.util.spec_from_file_location', return_value=fake_spec),
                mock.patch('importlib.util.module_from_spec', return_value=types.SimpleNamespace()),
                mock.patch.object(core, 'run_cmd', side_effect=fake_run_cmd),
            ):
                rc, _log, label = core.build_cpp('x.cpp', 'x.exe', opt=gcc_opt)
            self.assertEqual(rc, 0)
            self.assertTrue(seen, f'expected run_cmd call for {gcc_opt}')
            self.assertIn(want_msvc, seen[0], f'{gcc_opt} -> expected {want_msvc} in {seen[0]}')
            self.assertIn(want_msvc, label, f'{gcc_opt} -> expected {want_msvc} in label {label!r}')


class TestOspickO2AndPareto(unittest.TestCase):
    def test_ospick_trial_build_uses_o2(self):
        with open(ospick.__file__, encoding='utf-8') as fh:
            src = fh.read()
        self.assertIn("opt='-O2'", src, 'ospick.py trial build must use opt=-O2 to match _cpu_product')
        self.assertNotIn("opt='-O3'", src, 'ospick.py must not compile trial CPU bench with -O3')

    def test_pareto_front_helper(self):
        self.assertTrue(hasattr(ospick, 'pareto_front'), 'ospick.pareto_front helper missing')
        cands = [
            {'osf': 2, 'lin': '', 'nmr_db': 5.0, 'cpu': '10.0', 'ok': False},
            {'osf': 2, 'lin': 'D9', 'nmr_db': 6.0, 'cpu': '15.0', 'ok': False},   # dominated by 2x
            {'osf': 4, 'lin': '', 'nmr_db': -2.0, 'cpu': '20.0', 'ok': True},
            {'osf': 4, 'lin': 'D3', 'nmr_db': -1.0, 'cpu': '12.0', 'ok': True},
            {'osf': 8, 'lin': '', 'nmr_db': -1.5, 'cpu': '35.0', 'ok': True},    # dominated by 4x
            {'osf': 16, 'lin': '', 'nmr_db': -2.5, 'cpu': '-', 'ok': True},      # unmeasured cpu -> inf, non-dominated by nmr
        ]
        front = ospick.pareto_front(cands)
        keys = [(c['osf'], c['lin']) for c in front]
        self.assertEqual(keys, [(2, ''), (4, 'D3'), (4, ''), (16, '')], front)

    def test_ospick_prints_pareto_and_preserves_contract(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_osp_') as td:
            net = os.path.join(td, 't.net')
            lib = os.path.join(td, 'm.lib')
            base = os.path.join(td, 'base')
            os.makedirs(os.path.join(base, 'source'), exist_ok=True)
            os.makedirs(os.path.join(base, 'tools'), exist_ok=True)
            with open(net, 'w', encoding='utf-8') as fh:
                fh.write('R1 R 1k 1=IN 2=OUT\n')
            with open(lib, 'w', encoding='utf-8') as fh:
                fh.write('* empty\n')
            with open(os.path.join(base, 'tools', 'diagnostics.py'), 'w', encoding='utf-8') as fh:
                fh.write(
                    'import numpy as np\n'
                    'class _Lib:\n'
                    '    def probeLatency(self, h): return 0\n'
                    'class Probe:\n'
                    '    def __init__(self, d, p): self.lib = _Lib()\n'
                    '    def create(self, fs): return 1\n'
                    '    def process(self, h, x): return x\n'
                    '    def free(self, h): pass\n'
                    '    def close(self): pass\n'
                )

            import numpy as np
            opts_seen = []

            def fake_build_cpp(src, out, inc=(), warn=False, opt='-O2', defs=()):
                opts_seen.append(opt)
                return 0, '', f'g++ {opt}'

            run_calls = []

            def fake_subproc_run(cmd, **kw):
                run_calls.append(cmd)
                if 'bridge' in cmd:
                    return subprocess.CompletedProcess(cmd, 0, '', '')
                # cpu bench exe: 2x cheapest (9.0%), 4x lighter (11.5%), 4x full (22.0%)
                prev = str(run_calls[-2])
                if "'--os', '2'" in prev:
                    cpu_val = '9.0\n'
                elif '--linearize' in prev:
                    cpu_val = '11.5\n'
                else:
                    cpu_val = '22.0\n'
                return subprocess.CompletedProcess(cmd, 0, cpu_val, '')

            nmr_seq = iter([
                (4.0, 1000.0),   # 2x over
                (-2.0, 2000.0),  # 4x full PASS
                (-1.2, 2000.0),  # 4x lighter PASS
            ])
            n_sig = len(ospick.MUSIC)
            first_pass = {'count': 0}

            def fake_nmr(ref, err, fs, music=False):
                # Each candidate runs len(MUSIC) signals; pick worst once per candidate
                idx = first_pass['count']
                first_pass['count'] += 1
                if idx < n_sig:
                    return (4.0 if idx == 0 else -10.0, 1000.0)
                if idx < 2 * n_sig:
                    return (-2.0 if idx == n_sig else -10.0, 2000.0)
                return (-1.2 if idx == 2 * n_sig else -10.0, 2000.0)

            buf = io.StringIO()
            err_buf = io.StringIO()
            with (
                mock.patch.object(ospick, 'oracle_runs', side_effect=lambda g, n, o, fs, xs, levels=None: [np.zeros(len(x)) for x in xs]),
                mock.patch.object(ospick, 'build_cpp', side_effect=fake_build_cpp),
                mock.patch.object(ospick.subprocess, 'run', side_effect=fake_subproc_run),
                mock.patch.object(ospick, 'nmr', side_effect=fake_nmr),
                mock.patch.object(ospick, 'linear_and_alias', return_value={'lin_db': 0.0, 'lin_deg': 0.0, 'alias_nmr': -80.0}),
                mock.patch.object(ospick, 'auto_linearize', return_value=(['D3'], ['auto-linearize: D3'])),
                mock.patch.object(ospick, 'nothing_left', return_value=''),
                mock.patch.object(ospick, 'vfs_advice', return_value=True),
                mock.patch('gmk.audit.pots_not_set', return_value=[]),
                contextlib.redirect_stdout(buf),
                contextlib.redirect_stderr(err_buf),
            ):
                ospick._os_pick([
                    net, '--models', lib, '--in', 'IN', '--out', 'OUT',
                    '--os-list', '2,4,8', '--base', base, '--levels', '-6',
                ])
            out = buf.getvalue()
            self.assertEqual(opts_seen, ['-O2', '-O2', '-O2'], f'expected -O2 for all trial builds, got {opts_seen}')
            self.assertRegex(out, r'(?m)^# pareto: .*2x.*\|.*4x\(D3\).*\|.*4x', f'missing pareto summary:\n{out}')
            self.assertRegex(out, r'(?m)^product: --set .* \| --linearize D3 \(Oracle: full circuit\)$', out)
            self.assertRegex(out.splitlines()[-1], r'^=> os-pick: use --os 4 --linearize D3 in dk bridge', out)

    def test_ospick_memo_mode_still_returns_best_and_tracks_ok(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_osp_memo_') as td:
            net = os.path.join(td, 't.net')
            lib = os.path.join(td, 'm.lib')
            base = os.path.join(td, 'base')
            os.makedirs(os.path.join(base, 'source'), exist_ok=True)
            os.makedirs(os.path.join(base, 'tools'), exist_ok=True)
            with open(net, 'w', encoding='utf-8') as fh:
                fh.write('R1 R 1k 1=IN 2=OUT\n')
            with open(lib, 'w', encoding='utf-8') as fh:
                fh.write('* empty\n')
            with open(os.path.join(base, 'tools', 'diagnostics.py'), 'w', encoding='utf-8') as fh:
                fh.write(
                    'class _Lib:\n'
                    '    def probeLatency(self, h): return 0\n'
                    'class Probe:\n'
                    '    def __init__(self, d, p): self.lib = _Lib()\n'
                    '    def create(self, fs): return 1\n'
                    '    def process(self, h, x): return x\n'
                    '    def free(self, h): pass\n'
                    '    def close(self): pass\n'
                )
            import numpy as np
            memo = {'ok': {}}
            with (
                mock.patch.object(ospick, 'oracle_runs', side_effect=lambda g, n, o, fs, xs, levels=None: [np.zeros(len(x)) for x in xs]),
                mock.patch.object(ospick, 'build_cpp', return_value=(0, '', 'g++ -O2')),
                mock.patch.object(ospick.subprocess, 'run', side_effect=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, '' if 'bridge' in cmd else '15.0\n', '')),
                mock.patch.object(ospick, 'nmr', return_value=(-3.0, 1000.0)),
                mock.patch.object(ospick, 'linear_and_alias', return_value={'lin_db': 0.0, 'lin_deg': 0.0, 'alias_nmr': -80.0}),
                mock.patch.object(ospick, 'vfs_advice', return_value=True),
                mock.patch('gmk.audit.pots_not_set', return_value=[]),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                got = ospick._os_pick([
                    net, '--models', lib, '--in', 'IN', '--out', 'OUT',
                    '--os-list', '2,4', '--base', base, '--levels', '-6', '--no-auto',
                ], memo=memo)
            self.assertEqual(got, 2)
            self.assertEqual(memo['ok'], {2: True})


class TestPartitionLinearize(unittest.TestCase):
    def test_filter_linearize_helper(self):
        self.assertTrue(hasattr(dk_part, '_filter_linearize'), 'dk.partition._filter_linearize helper missing')
        self.assertEqual(dk_part._filter_linearize('D1,D2,Q3', {'D1', 'R1', 'C1'}), 'D1')
        self.assertEqual(dk_part._filter_linearize('D1,D2,Q3', {'D2', 'Q3', 'R9'}), 'D2,Q3')
        self.assertEqual(dk_part._filter_linearize('D*,Q1,D1', {'D1', 'D2', 'R1'}), 'D*,D1')
        self.assertEqual(dk_part._filter_linearize('D1,D2', {'R1', 'C1'}), '')
        self.assertEqual(dk_part._filter_linearize('', {'D1', 'D2'}), '')

    def test_partition_preserves_linearize_across_stages(self):
        with tempfile.TemporaryDirectory(prefix='gmk_m2_part_') as td:
            net = os.path.join(td, 'two_stage.net')
            lib = os.path.join(td, 'm.lib')
            with open(net, 'w', encoding='utf-8') as fh:
                fh.write(
                    'R1 R 10k 1=IN 2=N1\n'
                    'D1 D 1N4148 A=N1 K=0V\n'
                    'D2 D 1N4148 A=0V K=N1\n'
                    'R2 R 10k 1=N1 2=OUT\n'
                    'D3 D 1N4148 A=OUT K=0V\n'
                    'D4 D 1N4148 A=0V K=OUT\n'
                )
            with open(lib, 'w', encoding='utf-8') as fh:
                fh.write(
                    '* gmk: UNVERIFIED src=test\n'
                    '.model 1N4148 D(Is=2.52n Rs=0.568 N=1.752)\n'
                )
            captured = []
            real_setup = dk_part.dk_setup

            def spy_setup(path, o):
                captured.append((os.path.basename(path), o.get('--linearize', '')))
                return real_setup(path, o)

            buf = io.StringIO()
            with (
                mock.patch.object(dk_part, '_st_setup', side_effect=spy_setup),
                mock.patch.object(dk_part, 'dk_setup', side_effect=spy_setup),
                contextlib.redirect_stdout(buf),
            ):
                dk_part.dk_partition(net, {
                    '--cut': 'N1',
                    '--models': lib,
                    '--map': '',
                    '--in': 'IN',
                    '--out': 'OUT',
                    '--gnd': '0V',
                    '--board': None,
                    '--set': '',
                    '--config': '',
                    '--rs': '0',
                    '--load': '',
                    '--core': 'on',
                    '--fit': '',
                    '--close': '',
                    '--linearize': 'D1,D3',
                    '--linearize-stage1': 'D2',
                    '--cut-check': 'off',
                    '--cut-load': 'off',
                    '--no-sym-fold': True,
                    '--name': 'pt',
                })
            # Stage 0 subnet must have D1,D2 (D3 dropped)
            s0 = [lin for name, lin in captured if '_s0.net' in name]
            # Final stage subnet must have D3 (D1 and D2 dropped)
            s1 = [lin for name, lin in captured if '_rem0.net' in name]
            self.assertTrue(s0 and all(set(x.split(',')) == {'D1', 'D2'} for x in s0 if x is not None), f'stage0 lin: {captured}')
            self.assertTrue(s1 and all(x == 'D3' for x in s1), f'stage1 lin: {captured}')


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
