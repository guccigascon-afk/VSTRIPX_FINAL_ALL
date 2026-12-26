"""TDD tests for Wave 10 Slot 1 (Phase 2.0 remaining gate & model fixes).

Covers:
1. G14: .SUBCKT-only op-amp (e.g. OPA2134) in dk_setup warns about generic A0/GBW fallback.
2. audit-4b: explicit warning when product output hits ±16 clamp.
3. core._cap_audit: strip fenced code blocks via strip_fences() and catch 'chưa chạy ear'.
"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from scipy.io import wavfile

TOOLS = str(Path(__file__).resolve().parent.parent / 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk.core import _cap_audit
from gmk.dk.setup import dk_setup
from gmk.audit import cmd_audit_4b


OPAMP_NET = """\
# Minimal inverting unity-gain OPA2134 test netlist
U1  OPA2134  OPA2134  1=OUT 2=M 3=GND 4=V- 5=GND 6=V- 7=NC7 8=V+
R1  R  10k  1=IN 2=M
R2  R  10k  1=M 2=OUT
"""

OPA2134_SUBCKT_LIB = """\
.SUBCKT OPA2134 1 2 3 4 5
* dummy subckt model (no .MODEL OPA2134 OPAMP card)
.ENDS OPA2134
"""

OPA2134_CARD_LIB = """\
.MODEL OPA2134 OPAMP (A0=1e6 GBW=8e6 VHR=1.5 SR=20e6)
"""

EMPTY_LIB = """\
* empty lib
"""


def _write(path, content):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(content, encoding='utf-8')
    return str(path)


class TestG14SubcktFallbackWarning(unittest.TestCase):
    def _opt(self, models, map_file):
        return {
            '--models': models,
            '--map': map_file,
            '--set': '',
            '--gnd': 'GND,0V',
            '--load': '',
            '--in': 'IN',
            '--out': 'OUT',
            '--rs': '0',
            '--f': '1000',
            '--ppc': '64',
            '--linearize': '',
            '--core': 'off',
            '--board': None,
            '--close': '',
            '--fit': '',
            '--opamp': '',
            '--at': '',
            '--print': '',
        }

    def test_subckt_only_opamp_warns_generic_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 'amp.net'), OPAMP_NET)
            lib = _write(os.path.join(td, 'opa2134.lib'), OPA2134_SUBCKT_LIB)
            mp = _write(os.path.join(td, 'rails.map'), 'V+ = 15\nV- = -15\n')
            S = dk_setup(net, self._opt(lib, mp))
            warns = [l for l in S['head'] if 'WARN' in l and 'OPA2134' in l]
            self.assertTrue(
                warns,
                f'Expected WARN for .SUBCKT-only OPA2134 generic fallback, got head:\n'
                + '\n'.join(S['head']),
            )
            joined = ' '.join(warns)
            self.assertIn('A0', joined)
            self.assertIn('GBW', joined)
            self.assertIn('generic', joined.lower())

    def test_model_card_opamp_no_generic_fallback_warning(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 'amp.net'), OPAMP_NET)
            lib = _write(os.path.join(td, 'opa2134_card.lib'), OPA2134_CARD_LIB)
            mp = _write(os.path.join(td, 'rails.map'), 'V+ = 15\nV- = -15\n')
            S = dk_setup(net, self._opt(lib, mp))
            warns = [l for l in S['head'] if 'WARN' in l and 'generic' in l.lower()]
            self.assertEqual(warns, [], f'Unexpected generic fallback warning: {warns}')

    def test_missing_model_and_subckt_still_warns(self):
        with tempfile.TemporaryDirectory() as td:
            net = _write(os.path.join(td, 'amp.net'), OPAMP_NET)
            lib = _write(os.path.join(td, 'empty.lib'), EMPTY_LIB)
            mp = _write(os.path.join(td, 'rails.map'), 'V+ = 15\nV- = -15\n')
            S = dk_setup(net, self._opt(lib, mp))
            warns = [l for l in S['head'] if 'WARN' in l and 'OPA2134' in l]
            self.assertTrue(warns, f'Expected WARN for missing OPA2134 model, got: {S["head"]}')


class TestAudit4bClampReporting(unittest.TestCase):
    SIMPLE_NET = """\
# Simple passive voltage divider for audit-4b clamp reporting test
R1  R  1k  1=IN 2=OUT
R2  R  1k  1=OUT 2=GND
"""

    def _run_audit_4b(self, td, y_prod, fs=48000):
        net = _write(os.path.join(td, 'div.net'), self.SIMPLE_NET)
        lib = _write(os.path.join(td, 'empty.lib'), EMPTY_LIB)
        prod = os.path.join(td, 'prod.wav')
        wavfile.write(prod, fs, y_prod.astype(np.float32))
        buf = io.StringIO()
        args = [
            net, '--models', lib, '--in', 'IN', '--out', 'OUT', '--gnd', 'GND',
            '--product', prod, '--level', '0', '--f', '1000',
            '--band', '0',
        ]
        try:
            with redirect_stdout(buf):
                cmd_audit_4b(args)
        except SystemExit as exc:
            buf.write(f'\n[EXIT] {exc}\n')
        return buf.getvalue()

    def test_reports_plus_minus_16_clamp(self):
        fs = 48000
        n = 4800  # 0.1 s
        t = np.arange(n) / fs
        y = 0.5 * np.sqrt(2.0) * 0.7745966692414834 * np.sin(2.0 * np.pi * 1000.0 * t)
        # Inject synthetic ±16 clamp hits
        y[100] = 16.0
        y[101] = 16.0
        y[200] = -16.0
        with tempfile.TemporaryDirectory() as td:
            out = self._run_audit_4b(td, y, fs=fs)
        self.assertIn('clamp', out.lower(), f'Expected clamp warning in output:\n{out}')
        self.assertIn('16', out, f'Expected ±16 value in clamp warning:\n{out}')
        self.assertIn('3', out, f'Expected clamped sample count (3) in output:\n{out}')

    def test_no_clamp_warning_for_normal_signal(self):
        fs = 48000
        n = 4800
        t = np.arange(n) / fs
        y = -0.5 * np.sqrt(2.0) * 0.7745966692414834 * np.sin(2.0 * np.pi * 1000.0 * t)
        with tempfile.TemporaryDirectory() as td:
            out = self._run_audit_4b(td, y, fs=fs)
        self.assertNotIn('clamp', out.lower(), f'Unexpected clamp warning:\n{out}')


class TestCapAuditFencesAndEar(unittest.TestCase):
    def test_audits_khong_the_inside_fenced_code_block(self):
        with tempfile.TemporaryDirectory() as td:
            _write(
                os.path.join(td, 'DECISIONS.md'),
                "# Decisions\n\n```text\nkhông thể chạy ở đây là ví dụ log\n```\n",
            )
            n, bad = _cap_audit(td)
            self.assertEqual(n, 1, f'Expected fenced claim to be audited (Medium 3), got n={n}, bad={bad}')
            self.assertEqual(len(bad), 1, f'Expected 1 problem for fenced claim, got {bad}')

    def test_detects_chua_chay_ear_without_probe(self):
        with tempfile.TemporaryDirectory() as td:
            _write(
                os.path.join(td, 'DECISIONS.md'),
                "# Decisions\n\n- chưa chạy ear cho cấu hình mới\n",
            )
            n, bad = _cap_audit(td)
            self.assertEqual(n, 1, f'Expected 1 claim for "chưa chạy ear", got n={n}, bad={bad}')
            self.assertEqual(len(bad), 1, f'Expected 1 problem, got {bad}')

    def test_still_detects_khong_the_outside_fence(self):
        with tempfile.TemporaryDirectory() as td:
            _write(
                os.path.join(td, 'DECISIONS.md'),
                "# Decisions\n\n- không thể biên dịch plugin\n",
            )
            n, bad = _cap_audit(td)
            self.assertEqual(n, 1)
            self.assertEqual(len(bad), 1)

    def test_allows_chua_chay_ear_with_existing_probe(self):
        with tempfile.TemporaryDirectory() as td:
            _write(os.path.join(td, 'evidence', 'probe_2026-12-26.txt'), 'probe ok\n')
            _write(
                os.path.join(td, 'DECISIONS.md'),
                "# Decisions\n\n- chưa chạy ear (evidence/probe_2026-12-26.txt)\n",
            )
            n, bad = _cap_audit(td)
            self.assertEqual(n, 1)
            self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
