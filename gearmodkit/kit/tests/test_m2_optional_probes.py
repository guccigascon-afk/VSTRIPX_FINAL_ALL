#!/usr/bin/env python3
"""TDD tests for optional out-of-process tool probes (DawDreamer, universal-netlist)
and S1/S4 stage doc references + 2048 LF byte cap. Usage: test_m2_optional_probes.py <gmk.py>."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

GMK = (
    os.path.abspath(sys.argv[1])
    if len(sys.argv) > 1
    else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py')
)
TOOLS_DIR = os.path.dirname(GMK)
KIT = os.path.dirname(TOOLS_DIR)

PROBE_RUNNER = """import importlib.util, os, shutil, sys
sys.path.insert(0, sys.argv[1])
root = sys.argv[2]
dd_ok = sys.argv[3] == '1'
un_mode = sys.argv[4]
orig_find = importlib.util.find_spec
orig_which = shutil.which
def fake_find(name, *a, **kw):
    if name == 'dawdreamer':
        return object() if dd_ok else None
    if name == 'universal_netlist':
        return object() if un_mode == 'mod' else None
    return orig_find(name, *a, **kw)
def fake_which(name, *a, **kw):
    if name == 'universal-netlist':
        return '/usr/local/bin/universal-netlist' if un_mode == 'bin' else None
    return orig_which(name, *a, **kw)
importlib.util.find_spec = fake_find
shutil.which = fake_which
from gmk import admin
admin.cmd_doctor(['--root', root])
"""


def _run_doctor_mocked(root, dd_ok, un_mode):
    env = {k: v for k, v in os.environ.items() if k not in ('GMK_PROBE_WINDOWS',)}
    r = subprocess.run(
        [sys.executable, '-X', 'utf8', '-I', '-c', PROBE_RUNNER, TOOLS_DIR, root, '1' if dd_ok else '0', un_mode],
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        env=env,
        timeout=60,
    )
    return r.returncode, r.stdout, r.stderr


def _read_probe(root):
    ev = os.path.join(root, 'evidence')
    files = sorted(f for f in os.listdir(ev) if f.startswith('probe_') and f.endswith('.txt'))
    with open(os.path.join(ev, files[-1]), encoding='utf-8') as fh:
        return fh.read()


class TestOptionalProbesAndStageDocs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='gmk_opt_')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_doctor_reports_optional_missing_without_requiring_install(self):
        rc, out, err = _run_doctor_mocked(self.tmp, dd_ok=False, un_mode='none')
        self.assertEqual(rc, 0, err + out)
        lines = out.splitlines()
        self.assertTrue(lines and lines[0].startswith('doctor: wrote ') and 'pluginval' in lines[0], lines[:2])
        opt_lines = [l for l in lines if 'dawdreamer=' in l and 'universal-netlist=' in l]
        self.assertEqual(len(opt_lines), 1, out)
        self.assertRegex(opt_lines[0], r'dawdreamer=MISSING')
        self.assertRegex(opt_lines[0], r'universal-netlist=MISSING')
        self.assertNotIn('pip install dawdreamer', out)
        self.assertNotIn('pip install universal', out)
        for line in lines:
            if line.startswith('tip:'):
                self.assertNotIn('dawdreamer', line.lower())
                self.assertNotIn('universal-netlist', line.lower())
            if line.startswith('toolchain:'):
                self.assertNotIn('dawdreamer', line.lower())
                self.assertNotIn('universal-netlist', line.lower())
        probe = _read_probe(self.tmp)
        self.assertIn('dawdreamer=MISSING', probe)
        self.assertIn('universal-netlist=MISSING', probe)
        self.assertRegex(out, r'digitizer=(OK|MISSING)')
        self.assertIn('numpy=', out)
        self.assertIn('scipy=', out)
        self.assertIn('juce=', out)

    def test_doctor_reports_dawdreamer_and_universal_netlist_bin_ok(self):
        rc, out, err = _run_doctor_mocked(self.tmp, dd_ok=True, un_mode='bin')
        self.assertEqual(rc, 0, err + out)
        opt_lines = [l for l in out.splitlines() if 'dawdreamer=' in l and 'universal-netlist=' in l]
        self.assertEqual(len(opt_lines), 1, out)
        self.assertIn('dawdreamer=OK', opt_lines[0])
        self.assertIn('universal-netlist=OK', opt_lines[0])
        probe = _read_probe(self.tmp)
        self.assertIn('dawdreamer=OK', probe)
        self.assertIn('universal-netlist=OK', probe)

    def test_doctor_reports_universal_netlist_python_module_ok(self):
        rc, out, err = _run_doctor_mocked(self.tmp, dd_ok=False, un_mode='mod')
        self.assertEqual(rc, 0, err + out)
        opt_lines = [l for l in out.splitlines() if 'dawdreamer=' in l and 'universal-netlist=' in l]
        self.assertEqual(len(opt_lines), 1, out)
        self.assertRegex(opt_lines[0], r'dawdreamer=MISSING')
        self.assertIn('universal-netlist=OK', opt_lines[0])

    def test_doctor_optional_probe_preserves_windows_output_contract(self):
        env = {k: v for k, v in os.environ.items() if k not in ('JUCE_DIR', 'JUCE_PATH')}
        env['GMK_PROBE_WINDOWS'] = '1'
        r = subprocess.run(
            [sys.executable, '-X', 'utf8', '-I', GMK, 'doctor', '--root', self.tmp],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            env=env,
            timeout=60,
        )
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn('msvc=', r.stdout)
        self.assertIn('juce=', r.stdout)
        self.assertNotIn('apt-get', r.stdout)
        self.assertIn('dawdreamer=', r.stdout)
        self.assertIn('universal-netlist=', r.stdout)

    def test_s1_stage_doc_mentions_universal_netlist_within_2kb(self):
        path = os.path.join(KIT, 'stages', 'S1_golden_netlist.md')
        with open(path, 'rb') as fh:
            raw = fh.read().replace(b'\r\n', b'\n')
        self.assertLessEqual(len(raw), 2048, f'S1_golden_netlist.md too large: {len(raw)} bytes')
        txt = raw.decode('utf-8')
        self.assertIn('universal-netlist', txt)
        for sec in ('## Vào', '## Bước', '## Ra', '## Cấm', '## Xử lý kẹt'):
            self.assertIn(sec, txt)
        self.assertIn('gmk.py tools', txt)
        self.assertIn('TOOLS.md', txt)

    def test_s4_stage_doc_mentions_dawdreamer_within_2kb(self):
        path = os.path.join(KIT, 'stages', 'S4_dsp_product.md')
        with open(path, 'rb') as fh:
            raw = fh.read().replace(b'\r\n', b'\n')
        self.assertLessEqual(len(raw), 2048, f'S4_dsp_product.md too large: {len(raw)} bytes')
        txt = raw.decode('utf-8')
        self.assertIn('DawDreamer', txt)
        for sec in ('## Vào', '## Bước', '## Ra', '## Cấm', '## Xử lý kẹt'):
            self.assertIn(sec, txt)
        self.assertIn('gmk.py tools', txt)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
