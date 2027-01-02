#!/usr/bin/env python3
"""TDD regression tests for M2 Iteration 2 --decisions guards (Findings 1 & 2)."""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import audit, core, freeze  # noqa: E402


class TestFreezeDecisionsGuards(unittest.TestCase):
    def test_with_decisions_strips_poisoned_flags_even_when_none(self):
        cases = [
            (['python3', '-I', 'gmk.py', 'audit-4b', 'n.net', '--decisions', 'EVIL.md'],
             ['python3', '-I', 'gmk.py', 'audit-4b', 'n.net']),
            (['python3', '-I', 'gmk.py', 'audit-4b', 'n.net', '--decisions=EVIL.md'],
             ['python3', '-I', 'gmk.py', 'audit-4b', 'n.net']),
            (['python3', '-I', 'gmk.py', 'audit-4b', 'n.net', '--decisions', 'E1.md', '--decisions=E2.md', '--dsp', 'dsp'],
             ['python3', '-I', 'gmk.py', 'audit-4b', 'n.net', '--dsp', 'dsp']),
            (['python3', '-I', 'gmk.py', 'audit-4b', 'n.net', '--decisions'],
             ['python3', '-I', 'gmk.py', 'audit-4b', 'n.net']),
        ]
        for argv, expected in cases:
            with self.subTest(argv=argv):
                self.assertEqual(freeze._with_decisions(argv, None), expected)
                self.assertEqual(freeze._with_decisions(argv, ''), expected)

    def test_with_decisions_replaces_when_set(self):
        argv = ['python3', '-I', 'gmk.py', 'audit-4b', 'n.net', '--decisions', 'EVIL.md', '--decisions=OLD.md']
        self.assertEqual(
            freeze._with_decisions(argv, 'GOOD.md'),
            ['python3', '-I', 'gmk.py', 'audit-4b', 'n.net', '--decisions', 'GOOD.md'],
        )

    def test_run_gmk_cmd_strips_evil_decisions_when_none_and_for_curve(self):
        td = tempfile.mkdtemp(prefix='gmk_dec_run_')
        self.addCleanup(shutil.rmtree, td, True)
        cases = [
            ('audit-4b', None, 'python3 -I gmk.py audit-4b n.net --dsp dsp --decisions EVIL.md', None),
            ('audit-4b', None, 'python3 -I gmk.py audit-4b n.net --dsp dsp --decisions=EVIL.md', None),
            ('verify_cpp', None, 'python3 -I gmk.py dk verify-cpp n.net --decisions EVIL.md', None),
            ('curve', None, 'python3 -I gmk.py curve-check m.lib D1 d.csv --kind diode --decisions EVIL.md', None),
            ('curve', 'GOOD.md', 'python3 -I gmk.py curve-check m.lib D1 d.csv --kind diode --decisions EVIL.md', None),
            ('audit-4b', 'GOOD.md', 'python3 -I gmk.py audit-4b n.net --dsp dsp --decisions EVIL.md', 'GOOD.md'),
        ]
        for kind, dec, cmdline, expect_dec in cases:
            with self.subTest(kind=kind, dec=dec, cmdline=cmdline):
                captured = []

                def fake_run(cmd, **kw):
                    captured.append(list(cmd))
                    if '--out' in cmd:
                        out_p = cmd[cmd.index('--out') + 1]
                        with open(out_p, 'w', encoding='utf-8') as fh:
                            fh.write('# curve ok\n')
                    return subprocess.CompletedProcess(cmd, 0, 'ok\n', '')

                with mock.patch.object(freeze.subprocess, 'run', side_effect=fake_run):
                    _out, err = freeze._run_gmk_cmd(cmdline, td, 30.0, kind=kind, decisions=dec)
                self.assertIsNone(err)
                self.assertEqual(len(captured), 1)
                cmd = captured[0]
                self.assertNotIn('EVIL.md', cmd)
                self.assertFalse(any(tok.startswith('--decisions=') for tok in cmd), cmd)
                if expect_dec is None:
                    self.assertNotIn('--decisions', cmd)
                else:
                    idx = cmd.index('--decisions')
                    self.assertEqual(cmd[idx + 1], expect_dec)

    def test_rerun_ospick_strips_evil_decisions_when_none(self):
        td = tempfile.mkdtemp(prefix='gmk_dec_os_')
        self.addCleanup(shutil.rmtree, td, True)
        fp = os.path.join(td, 'os_pick.txt')
        with open(fp, 'w', encoding='utf-8') as fh:
            fh.write(
                '# cmd: python3 -I gmk.py os-pick n.net --in IN --out OUT --decisions EVIL.md\n'
                '=> os-pick: use --os 4\n'
            )
        captured = []

        def fake_run(cmd, **kw):
            captured.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, '=> os-pick: use --os 4\n', '')

        with mock.patch.object(freeze.subprocess, 'run', side_effect=fake_run):
            err = freeze._rerun_ospick(fp, td, 30.0, decisions=None)
        self.assertIsNone(err)
        self.assertEqual(len(captured), 1)
        cmd = captured[0]
        self.assertNotIn('--decisions', cmd)
        self.assertNotIn('EVIL.md', cmd)

    def test_freeze_single_ledger_rejects_forged_evidence_matching_evil_stamp(self):
        td = tempfile.mkdtemp(prefix='gmk_dec_stamp_')
        self.addCleanup(shutil.rmtree, td, True)
        os.makedirs(os.path.join(td, 'dsp'), exist_ok=True)
        os.makedirs(os.path.join(td, 'evidence'), exist_ok=True)
        with open(os.path.join(td, 'dsp', 'real.h'), 'w', encoding='utf-8') as fh:
            fh.write('// real dsp\n')
        with open(os.path.join(td, 'dsp', 'fake.h'), 'w', encoding='utf-8') as fh:
            fh.write('// fake dsp\n')
        with open(os.path.join(td, 'DECISIONS.md'), 'w', encoding='utf-8') as fh:
            fh.write('# Real\n\n## Gate\n- dsp: dsp/real.h\n- dsp_src: dsp/real.h\n')
        evil_path = os.path.join(td, 'EVIL.md')
        with open(evil_path, 'w', encoding='utf-8') as fh:
            fh.write('# Evil\n\n## Gate\n- dsp: dsp/fake.h\n- dsp_src: dsp/fake.h\n')

        real_stamp = core.dsp_stamp_line(td, 'DECISIONS.md')
        evil_stamp = core.dsp_stamp_line(td, evil_path)
        self.assertNotEqual(core.parse_dsp_stamp(real_stamp), core.parse_dsp_stamp(evil_stamp))

        ev_file = os.path.join(td, 'evidence', 'audit4b_t.txt')
        ev_body = (
            '# cmd: python3 -I gmk.py audit-4b n.net --dsp dsp --decisions EVIL.md\n'
            f'{evil_stamp}\n'
            '=> PASS\n'
        )
        with open(ev_file, 'w', encoding='utf-8') as fh:
            fh.write(ev_body)

        fake_check = subprocess.CompletedProcess(
            ['check'], 0, 'bằng chứng evidence/audit4b_t.txt\n=> PASS\n', ''
        )
        buf = io.StringIO()
        with (
            mock.patch.object(freeze.subprocess, 'run', return_value=fake_check),
            mock.patch.object(freeze, '_run_gmk_cmd', return_value=(ev_body, None)),
            mock.patch.object(freeze, '_validate_audit4b', return_value=[]),
            mock.patch.object(freeze, 'release_verdict_bad', return_value=[]),
            contextlib.redirect_stdout(buf),
            self.assertRaises(SystemExit) as cm,
        ):
            freeze.cmd_freeze(['--root', td])
        self.assertEqual(cm.exception.code, 1)
        out = buf.getvalue()
        self.assertIn('NOT FROZEN', out)
        self.assertIn('dsp stamp differs from the DSP source on disk', out)


class TestAudit4bSuiteDecisionsForwarding(unittest.TestCase):
    def _make_two_ledger_dir(self):
        td = tempfile.mkdtemp(prefix='gmk_suite_dec_')
        self.addCleanup(shutil.rmtree, td, True)
        os.makedirs(os.path.join(td, 'dsp'), exist_ok=True)
        with open(os.path.join(td, 'dsp', 'a.h'), 'w', encoding='utf-8') as fh:
            fh.write('// a\n')
        net = os.path.join(td, 'n.net')
        with open(net, 'w', encoding='utf-8') as fh:
            fh.write('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n')
        with open(os.path.join(td, 'DECISIONS.md'), 'w', encoding='utf-8') as fh:
            fh.write('# Main\n\n## Gate\n- dsp: dsp/a.h\n- dsp_src: dsp/a.h\n')
        with open(os.path.join(td, 'DECISIONS_extra.md'), 'w', encoding='utf-8') as fh:
            fh.write('# Extra\n\n## Gate\n- dsp: dsp/a.h\n- dsp_src: dsp/a.h\n')
        return td, net

    def test_audit_4b_suite_forwards_decisions_to_every_child(self):
        td, net = self._make_two_ledger_dir()
        captured = []

        def fake_run_cmd(cmd, **kw):
            captured.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, '=> PASS\n', '')

        cwd = os.getcwd()
        os.chdir(td)
        self.addCleanup(os.chdir, cwd)
        buf = io.StringIO()
        with (
            mock.patch.object(audit, 'run_cmd', side_effect=fake_run_cmd),
            mock.patch.object(audit, 'product_controls', return_value=([], [])),
            contextlib.redirect_stdout(buf),
        ):
            audit._audit_4b_suite([
                net, '--in', 'IN', '--out', 'OUT', '--dsp', 'dsp',
                '--f', '1000,5000', '--levels', '-20', '--decisions', 'DECISIONS.md',
            ])
        self.assertEqual(len(captured), 2)
        for cmd in captured:
            self.assertIn('--decisions', cmd, f'child missing --decisions: {cmd}')
            idx = cmd.index('--decisions')
            self.assertEqual(cmd[idx + 1], 'DECISIONS.md')
        out = buf.getvalue()
        self.assertIn('# dsp sha256 dsp/a.h=', out)
        self.assertNotIn('several ledgers', out)

    def test_audit_4b_suite_omits_decisions_when_not_supplied(self):
        td, net = self._make_two_ledger_dir()
        captured = []

        def fake_run_cmd(cmd, **kw):
            captured.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, '=> PASS\n', '')

        cwd = os.getcwd()
        os.chdir(td)
        self.addCleanup(os.chdir, cwd)
        buf = io.StringIO()
        with (
            mock.patch.object(audit, 'run_cmd', side_effect=fake_run_cmd),
            mock.patch.object(audit, 'product_controls', return_value=([], [])),
            contextlib.redirect_stdout(buf),
        ):
            audit._audit_4b_suite([
                net, '--in', 'IN', '--out', 'OUT', '--dsp', 'dsp',
                '--f', '1000,5000', '--levels', '-20',
            ])
        self.assertEqual(len(captured), 2)
        for cmd in captured:
            self.assertNotIn('--decisions', cmd, cmd)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
