"""Direct stdlib unittest suite for gmk.core.si_value and block_value_conflicts (K11)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TESTS_DIR.parent / 'tools'
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk.core import block_value_conflicts, si_value, xfmr_params


class TestSiValue(unittest.TestCase):
    """Tests for gmk.core.si_value."""

    def test_standard_si_suffixes(self):
        cases = [
            ('10p', 10e-12),
            ('680p', 680e-12),
            ('100n', 100e-9),
            ('4.7u', 4.7e-6),
            ('22m', 22e-3),
            ('620R', 620.0),
            ('10k', 10e3),
            ('1.5M', 1.5e6),
            ('2G', 2e9),
        ]
        for tok, expected in cases:
            with self.subTest(tok=tok):
                self.assertAlmostEqual(si_value(tok), expected, places=18)

    def test_rkm_notation(self):
        cases = [
            ('4k7', 4.7e3),
            ('2k8', 2.8e3),
            ('620R', 620.0),
            ('4R7', 4.7),
            ('0R1', 0.1),
            ('2m2', 2.2e-3),
            ('100n', 100e-9),
            ('1M6', 1.6e6),
            ('1G5', 1.5e9),
            ('0p5', 0.5e-12),
        ]
        for tok, expected in cases:
            with self.subTest(tok=tok):
                self.assertAlmostEqual(si_value(tok), expected, places=18)

    def test_plain_numbers_and_wrapping(self):
        self.assertEqual(si_value('0'), 0.0)
        self.assertEqual(si_value('15'), 15.0)
        self.assertEqual(si_value('182'), 182.0)
        self.assertAlmostEqual(si_value('3.25'), 3.25)
        self.assertAlmostEqual(si_value(' `680p` '), 680e-12)
        self.assertAlmostEqual(si_value('  10k\t'), 10e3)

    def test_case_sensitivity_milli_vs_mega(self):
        self.assertAlmostEqual(si_value('1m'), 1e-3)
        self.assertAlmostEqual(si_value('1M'), 1e6)
        self.assertNotEqual(si_value('1m'), si_value('1M'))

    def test_unsupported_or_invalid_tokens_return_none(self):
        bad_tokens = [
            None,
            '',
            '   ',
            '``',
            '1meg',
            '1MEG',
            '10K',
            '10P',
            '10N',
            '10U',
            '10g',
            '10r',
            '10kA',
            '100kB',
            'SPDT',
            'TL072',
            '1N4148',
            '10uF',
            '4.7 k',
            '-10k',
            '.5k',
            '—',
            '-',
            'spec TBD',
        ]
        for tok in bad_tokens:
            with self.subTest(tok=tok):
                self.assertIsNone(si_value(tok))

    def test_double_decimal_rkm_raises_value_error(self):
        # Documents current regex behavior: group(1)='4.7', group(2)='k', group(3)='2' -> '4.7.2'.
        with self.assertRaises(ValueError):
            si_value('4.7k2')

    def test_unicode_digits_rejected(self):
        for tok in ('١٠k', '²', '١٠٠', '4k٧'):
            with self.subTest(tok=tok):
                self.assertIsNone(si_value(tok))
        self.assertAlmostEqual(si_value('10k'), 10e3, places=18)
        self.assertAlmostEqual(si_value('4k7'), 4.7e3, places=18)


class TestXfmrParams(unittest.TestCase):
    """Tests for gmk.core.xfmr_params."""

    def test_invalid_ratio_raises_value_error(self):
        for bad in ('bad', '', '1:', ':2', '1:2:3', 'abc:def'):
            with self.subTest(val=bad):
                with self.assertRaises(ValueError):
                    xfmr_params('T1', bad, {}, [])


class TestBlockValueConflicts(unittest.TestCase):
    """Tests for gmk.core.block_value_conflicts."""

    def _write_net(self, root, name, content):
        netp = Path(root) / name
        netp.write_text(content, encoding='utf-8')
        return str(netp)

    def test_empty_block_or_missing_netlist_returns_empty(self):
        with tempfile.TemporaryDirectory() as td:
            netp = self._write_net(td, 'T.net', '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\n')
            self.assertEqual(block_value_conflicts('', '', netp, {'MAIN'}), [])
            self.assertEqual(block_value_conflicts('x', None, netp, {'MAIN'}), [])
            missing = str(Path(td) / 'does_not_exist.net')
            blk = '| Ref | Value |\n|---|---|\n| R1 | 1k |\n'
            self.assertEqual(block_value_conflicts(blk, blk, missing, {'MAIN'}), [])

    def test_matching_and_within_tolerance_no_conflict(self):
        net_txt = (
            '.section MAIN 1\n'
            'R1 R 4k7 1=IN 2=N1\n'
            'C1 C 100n 1=N1 2=0V\n'
            'R2 R 1M 1=N1 2=0V\n'
        )
        blk = (
            '| Ref | Cũ → mới | Lý do |\n'
            '|---|---|---|\n'
            '| R1 | 1k → 4.7k | match |\n'
            '| C1 | 10n → 100n | match |\n'
            '| R2 | 470k → 1000000.5 | within 1e-6 rel tol |\n'
        )
        text = '# Header\n\n' + blk
        with tempfile.TemporaryDirectory() as td:
            netp = self._write_net(td, 'T.net', net_txt)
            self.assertEqual(block_value_conflicts(text, blk, netp, {'MAIN'}), [])

    def test_beyond_tolerance_reports_conflict(self):
        net_txt = '.section MAIN 1\nR1 R 1000 1=IN 2=0V\n'
        # 1000.002 differs by 2e-6 > 1e-6 tolerance.
        blk = '| Ref | Value |\n|---|---|\n| R1 | 1000.002 |\n'
        with tempfile.TemporaryDirectory() as td:
            netp = self._write_net(td, 'T.net', net_txt)
            got = block_value_conflicts(blk, blk, netp, {'MAIN'})
            self.assertEqual(len(got), 1)
            self.assertIn('R1: block says 1000.002 (DECISIONS.md:3)', got[0])
            self.assertIn('T.net:2', got[0])

    def test_arrow_column_reports_exact_ref_values_and_lines(self):
        net_txt = (
            '.section MAIN 1\n'
            'RIN R 1M 1=IN 2=0V\n'
            'C_LPF C 680p 1=IN 2=N1\n'
            'R_L1 R 182 1=N1 2=0V\n'
        )
        blk = (
            '### Block 2\n'
            '| Ref | Cũ → mới | Pin |\n'
            '|---|---|---|\n'
            '| `C_LPF` | `1n5` → `68n` | 1:A |\n'
            '| R_L1 | — → 182 | added |\n'
            '| RIN | 1M → 2M → 1M | last arrow wins |\n'
            '| C_LPF | no arrow here | skipped |\n'
        )
        text = 'line1\nline2\n' + blk + '\n## CPU\n'
        with tempfile.TemporaryDirectory() as td:
            netp = self._write_net(td, 'MAIN.net', net_txt)
            got = block_value_conflicts(text, blk, netp, {'MAIN'}, dec_name='DEC_TEST.md')
            self.assertEqual(len(got), 1)
            self.assertEqual(
                got[0],
                'C_LPF: block says 68n (DEC_TEST.md:6) but locked netlist has 680p (MAIN.net:3)',
            )

    def test_header_aliases_and_case_insensitivity(self):
        net_txt = '.section MAIN 1\nR1 R 10k 1=IN 2=0V\n'
        headers = [
            '| ref | value |',
            '| Refs | VAL |',
            '| `Ref.` | `Giá trị` |',
            '| Linh kiện | Giá trị |',
            '| Part | cũ → mới |',
        ]
        with tempfile.TemporaryDirectory() as td:
            netp = self._write_net(td, 'H.net', net_txt)
            for hdr in headers:
                row = '| R1 | 1k → 22k |' if '→' in hdr else '| R1 | 22k |'
                blk = f'{hdr}\n|---|---|\n{row}\n'
                with self.subTest(header=hdr):
                    got = block_value_conflicts(blk, blk, netp, {'MAIN'})
                    self.assertEqual(len(got), 1)
                    self.assertIn('R1:', got[0])

    def test_board_filtering_and_multi_board_values(self):
        net_txt = (
            '.section A 1\n'
            'R1 R 10k 1=IN 2=N1\n'
            '.section B 2\n'
            'R1 R 22k 1=IN 2=N2\n'
            'R2 R 4k7 1=N2 2=0V\n'
        )
        blk = (
            '| Ref | Value |\n'
            '|---|---|\n'
            '| R1 | 22k |\n'
            '| R2 | 1k |\n'
        )
        with tempfile.TemporaryDirectory() as td:
            netp = self._write_net(td, 'MULTI.net', net_txt)
            # Only board A: R1=10k conflicts with 22k; R2 is not on A.
            got_a = block_value_conflicts(blk, blk, netp, {'A'})
            self.assertEqual(len(got_a), 1)
            self.assertIn('R1: block says 22k', got_a[0])
            self.assertIn('netlist has 10k ', got_a[0])
            # Only board B: R1=22k matches; R2=4k7 conflicts with 1k.
            got_b = block_value_conflicts(blk, blk, netp, {'B'})
            self.assertEqual(len(got_b), 1)
            self.assertIn('R2: block says 1k', got_b[0])
            # Empty/None boards includes both A and B: R1 matches 22k on B.
            got_all = block_value_conflicts(blk, blk, netp, None)
            self.assertEqual(len(got_all), 1)
            self.assertIn('R2:', got_all[0])
            # Conflict against multi-board ref joins both netlist values with '/'.
            blk_r1_bad = '| Ref | Value |\n|---|---|\n| R1 | 33k |\n'
            got_both = block_value_conflicts(blk_r1_bad, blk_r1_bad, netp, {'A', 'B'})
            self.assertEqual(len(got_both), 1)
            self.assertIn('netlist has 10k/22k', got_both[0])

    def test_unrecognised_table_resets_and_skips_bad_rows(self):
        net_txt = (
            '.section MAIN 1\n'
            'R1 R 10k 1=IN 2=N1\n'
            'P1 POT 10kA 1=IN 2=N1 W=N1\n'
            'U1 IC TL072 1=IN 2=N1\n'
        )
        blk = (
            '| Name | Value |\n'
            '|---|---|\n'
            '| R1 | 1k |\n'
            '\n'
            '| Ref | Value |\n'
            '|---|---|\n'
            '| R1 | spec TBD |\n'
            '| P1 | 50k |\n'
            '| U1 | NE5532 |\n'
            '| R1, R2 | 1k |\n'
            '| MAIN.R1 | 1k |\n'
            '| R99 | 1k |\n'
            '| R1 |\n'
            'non-table breaks state\n'
            '| R1 | 1k |\n'
            '\n'
            '| Ref | Notes |\n'
            '|---|---|\n'
            '| R1 | 1k |\n'
            '\n'
            '| Ref | Value |\n'
            '|---|---|\n'
            '| R1 | 4k7 |\n'
        )
        with tempfile.TemporaryDirectory() as td:
            netp = self._write_net(td, 'EDGE.net', net_txt)
            got = block_value_conflicts(blk, blk, netp, {'MAIN'})
            self.assertEqual(len(got), 1)
            self.assertIn('R1: block says 4k7 (DECISIONS.md:23)', got[0])

    def test_ref_lookup_is_case_sensitive(self):
        net_txt = '.section MAIN 1\nR1 R 10k 1=IN 2=0V\n'
        blk = '| Ref | Value |\n|---|---|\n| r1 | 1k |\n'
        with tempfile.TemporaryDirectory() as td:
            netp = self._write_net(td, 'CASE.net', net_txt)
            self.assertEqual(block_value_conflicts(blk, blk, netp, {'MAIN'}), [])

    def test_blk_not_substring_of_text_uses_base_line_1(self):
        net_txt = '.section MAIN 1\nR1 R 10k 1=IN 2=0V\n'
        blk = '| Ref | Value |\n|---|---|\n| R1 | 1k |\n'
        with tempfile.TemporaryDirectory() as td:
            netp = self._write_net(td, 'BASE.net', net_txt)
            got = block_value_conflicts('unrelated text', blk, netp, {'MAIN'})
            self.assertEqual(len(got), 1)
            self.assertIn('(DECISIONS.md:3)', got[0])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
