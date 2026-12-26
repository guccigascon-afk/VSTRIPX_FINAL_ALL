#!/usr/bin/env python3
"""TDD tests for Wave 12 hardening fixes (High Bypass A + High Bypass B).

High Bypass A: kit/tools/extra/check_deck.py must wire gmk.spice.check_deck_ngbehavior
  so disallowed ngbehavior modes (ps, ltpsa, hs, ki) fail closed (rc != 0).

High Bypass B: kit/tools/gmk/gate/approvals.py strip_fences + kit/tools/gmk/core.py _cap_audit:
  (a) tilde fences ~~~
  (b) 4-backtick fences ```` containing inner ``` fences
  (c) symlinked probe pointing outside root (/etc/hosts)
  (d) empty 0-byte probe file
  (e) ../other/evidence/probe_YYYY-MM-DD.txt prefix smuggling
  (f) NFD Unicode & double-space 'chưa  chạy  ear'
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
CHECK_DECK = os.path.join(TOOLS, 'extra', 'check_deck.py')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk.core import _cap_audit
from gmk.gate.approvals import strip_fences


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def _run_check_deck(deck_text):
    td = tempfile.mkdtemp(prefix='gmk_w12_cd_')
    try:
        dp = os.path.join(td, 'deck.cir')
        with open(dp, 'w', encoding='utf-8') as f:
            f.write(deck_text)
        return subprocess.run(
            [sys.executable, CHECK_DECK, dp],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
    finally:
        shutil.rmtree(td, ignore_errors=True)


class TestHighBypassACheckDeckNgbehavior(unittest.TestCase):
    def test_disallowed_ngbehavior_fails_closed(self):
        for mode in ('ps', 'ltpsa', 'hs', 'ki'):
            with self.subTest(mode=mode, loc='top'):
                deck = f'* test\n.options k=1\nset ngbehavior={mode}\nR1 in 0 10k\n.end\n'
                r = _run_check_deck(deck)
                self.assertNotEqual(r.returncode, 0, f'Expected rc!=0 for ngbehavior={mode}:\n{r.stdout}{r.stderr}')
                self.assertIn('ngbehavior', (r.stdout + r.stderr).lower())
            with self.subTest(mode=mode, loc='control'):
                deck = f'* test\nR1 in 0 10k\n.control\nset ngbehavior={mode}\nop\n.endc\n.end\n'
                r = _run_check_deck(deck)
                self.assertNotEqual(r.returncode, 0, f'Expected rc!=0 inside .control for ngbehavior={mode}:\n{r.stdout}{r.stderr}')
                self.assertIn('ngbehavior', (r.stdout + r.stderr).lower())

    def test_comment_and_none_ngbehavior_pass(self):
        deck = '* set ngbehavior=ps\nR1 in 0 10k\n.control\nset ngbehavior=none\nop\n.endc\n.end\n'
        r = _run_check_deck(deck)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestHighBypassBStripFences(unittest.TestCase):
    def test_tilde_fence_stripped(self):
        txt = '# H\n~~~text\nkhông thể chạy ở đây\n~~~\nvisible line\n'
        out = strip_fences(txt)
        self.assertNotIn('không thể', out)
        self.assertIn('visible line', out)

    def test_four_backtick_fence_with_inner_three_backtick(self):
        txt = (
            '# H\n'
            '````markdown\n'
            '```text\n'
            'inner\n'
            '```\n'
            'still fenced không thể\n'
            '````\n'
            'outside ok\n'
        )
        out = strip_fences(txt)
        self.assertNotIn('still fenced', out)
        self.assertNotIn('không thể', out)
        self.assertIn('outside ok', out)

    def test_unclosed_tilde_fence_hides_rest(self):
        txt = 'before\n~~~\nhidden ACCEPT foo\n'
        out = strip_fences(txt)
        self.assertIn('before', out)
        self.assertNotIn('ACCEPT', out)

    def test_shorter_closing_fence_does_not_close_longer(self):
        txt = '````\n```\nstill inside\n````\nafter\n'
        out = strip_fences(txt)
        self.assertNotIn('still inside', out)
        self.assertIn('after', out)


class TestHighBypassBCapAudit(unittest.TestCase):
    def test_a_tilde_fence_audited(self):
        with tempfile.TemporaryDirectory() as td:
            _write(
                os.path.join(td, 'DECISIONS.md'),
                '# D\n\n~~~text\nkhông thể chạy ở đây\n~~~\n',
            )
            n, bad = _cap_audit(td)
            self.assertEqual(n, 1, f'Expected claim inside tilde fence to be audited, got ({n}, {bad})')
            self.assertEqual(len(bad), 1, f'Expected 1 problem for fenced claim, got {bad}')

    def test_b_four_backtick_and_triple_fence_audited(self):
        for label, body in (
            ('triple', '```\n- pluginval NOT RUN\n```\n'),
            ('four_backtick', '````md\n```\nexample\n```\nkhông thể chạy ở đây\n````\n'),
        ):
            with self.subTest(fence=label), tempfile.TemporaryDirectory() as td:
                _write(os.path.join(td, 'DECISIONS.md'), '# D\n\n' + body)
                n, bad = _cap_audit(td)
                self.assertEqual(n, 1, f'[{label}] Expected 1 claim inside fence, got ({n}, {bad})')
                self.assertEqual(len(bad), 1, f'[{label}] Expected 1 problem, got {bad}')

    def test_g_dot_slash_probe_accepted_and_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            _write(os.path.join(td, 'evidence', 'probe_2026-12-26.txt'), 'probe ok\n')
            _write(os.path.join(td, 'DECISIONS.md'), '# D\n\n- pluginval NOT RUN (./evidence/probe_2026-12-26.txt)\n')
            n, bad = _cap_audit(td)
            self.assertEqual((n, bad), (1, []), f'Expected ./evidence/probe to pass, got ({n}, {bad})')
        with tempfile.TemporaryDirectory() as td:
            _write(os.path.join(td, 'evidence', 'probe_2026-12-26.txt'), 'probe ok\n')
            _write(os.path.join(td, 'DECISIONS.md'), '# D\n\n- pluginval NOT RUN (./../evidence/probe_2026-12-26.txt)\n')
            n, bad = _cap_audit(td)
            self.assertEqual(n, 1)
            self.assertTrue(bad, f'Expected ./../evidence/probe to be rejected, got bad={bad}')

    def test_c_symlinked_probe_outside_root_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev = os.path.join(td, 'evidence')
            os.makedirs(ev, exist_ok=True)
            link = os.path.join(ev, 'probe_2026-12-26.txt')
            if not os.path.exists('/etc/hosts'):
                self.skipTest('/etc/hosts not present')
            os.symlink('/etc/hosts', link)
            _write(
                os.path.join(td, 'DECISIONS.md'),
                '# D\n\n- NOT RUN (evidence/probe_2026-12-26.txt)\n',
            )
            n, bad = _cap_audit(td)
            self.assertEqual(n, 1)
            self.assertTrue(bad, f'Expected symlink outside root to be rejected, got bad={bad}')

    def test_d_empty_probe_file_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            _write(os.path.join(td, 'evidence', 'probe_2026-12-26.txt'), '')
            _write(
                os.path.join(td, 'DECISIONS.md'),
                '# D\n\n- NOT RUN (evidence/probe_2026-12-26.txt)\n',
            )
            n, bad = _cap_audit(td)
            self.assertEqual(n, 1)
            self.assertTrue(bad, f'Expected 0-byte probe to be rejected, got bad={bad}')

    def test_e_parent_traversal_prefix_smuggling_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            # Even if evidence/probe_2026-12-26.txt exists inside root, citing ../other/evidence/probe_2026-12-26.txt must fail!
            _write(os.path.join(td, 'evidence', 'probe_2026-12-26.txt'), 'probe ok\n')
            _write(
                os.path.join(td, 'DECISIONS.md'),
                '# D\n\n- NOT RUN (../other/evidence/probe_2026-12-26.txt)\n',
            )
            n, bad = _cap_audit(td)
            self.assertEqual(n, 1)
            self.assertTrue(bad, f'Expected ../other/evidence/probe smuggling to be rejected, got bad={bad}')

    def test_f_nfd_unicode_and_double_space_claim_detected(self):
        nfd_claim = unicodedata.normalize('NFD', 'chưa chạy ear')
        for label, text in (
            ('nfd', f'- {nfd_claim} cho cấu hình mới\n'),
            ('double_space', '- chưa  chạy  ear cho cấu hình mới\n'),
            ('nfd_double_space', f'- {unicodedata.normalize("NFD", "chưa  chạy  ear")} cho cấu hình mới\n'),
        ):
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as td:
                    _write(os.path.join(td, 'DECISIONS.md'), '# D\n\n' + text)
                    n, bad = _cap_audit(td)
                    self.assertEqual(n, 1, f'[{label}] Expected 1 claim, got n={n}, bad={bad}')
                    self.assertEqual(len(bad), 1, f'[{label}] Expected 1 problem, got {bad}')


class TestHphMeasuredCutNumber(unittest.TestCase):
    """Item 2 (PR #60 #issuecomment-8090820014): validators.py:551 must only drop truly truncated scientific/decimal tokens."""

    _HDR = (
        '# hph validate MP566.vst3 (rc 0)\n'
        '# hph compares the left channel only (block size, reset)\n'
        '# heap calls inside process(): same thread 0, other threads 0\n'
        '=== Validation Report: MP566 (ABCDEF019182FAEB5664616E4D353636) ===\n'
    )
    _BLK_ROW = '  [PASS] DSP Invariance     | Variable Block-Size Invariance (1, 17, 64, 512) (7.68 ms)\n'
    _RST_ROW = '  [PASS] State & Determinism | State Save/Load Roundtrip & Reset Determinism (18.88 ms)\n'

    def _run(self, row, tail):
        from gmk.gate.validators import hph_measured
        return hph_measured(self._HDR + row + tail)

    def test_hph_measured_keeps_plain_decimal_block_delta_1_04(self):
        errs = self._run(self._BLK_ROW, '         -> Max delta across block sizes: 1.04\n')
        self.assertTrue(errs, f'Expected plain decimal 1.04 to be kept and flagged, got {errs}')
        self.assertTrue(any('1.04' in e for e in errs), f'Expected 1.04 in errors, got {errs}')

    def test_hph_measured_keeps_plain_integer_block_delta_2(self):
        errs = self._run(self._BLK_ROW, '         -> Max delta across block sizes: 2\n')
        self.assertTrue(errs, f'Expected plain integer 2 to be kept and flagged, got {errs}')
        self.assertTrue(any('2' in e for e in errs), f'Expected 2 in errors, got {errs}')

    def test_hph_measured_keeps_plain_decimal_reset_delta_1_5(self):
        errs = self._run(self._RST_ROW, '         -> State bytes: 356, post-reset max sample delta: 1.5\n')
        self.assertTrue(errs, f'Expected plain decimal reset delta 1.5 to be kept and flagged, got {errs}')
        self.assertTrue(any('1.5' in e for e in errs), f'Expected 1.5 in errors, got {errs}')

    def test_hph_measured_drops_only_truncated_number_suffixes(self):
        for tok in ('0.00e', '9.0e-', '1.'):
            for label, row, line in (
                ('block', self._BLK_ROW, f'         -> Max delta across block sizes: {tok}\n'),
                ('reset', self._RST_ROW, f'         -> State bytes: 356, post-reset max sample delta: {tok}\n'),
            ):
                with self.subTest(label=label, tok=tok):
                    errs = self._run(row, line)
                    self.assertEqual(errs, [], f'Expected truncated token {tok!r} ({label}) to be dropped, got {errs}')


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
