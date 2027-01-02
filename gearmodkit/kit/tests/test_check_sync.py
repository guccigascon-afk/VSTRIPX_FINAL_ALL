"""Unit tests for check_sync.py (std-lib unittest only, zero external deps)."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TESTS_DIR.parent / 'tools'
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import check_sync


def _w(path: Path, text: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return str(path)


def _run(*argv: str) -> tuple[int, str]:
    buf = io.StringIO()
    with mock.patch.object(sys, 'argv', ['check_sync.py', *argv]), contextlib.redirect_stdout(buf):
        try:
            check_sync.main()
            return 0, buf.getvalue()
        except SystemExit as exc:
            if exc.code is None or isinstance(exc.code, int):
                return (0 if exc.code is None else exc.code), buf.getvalue()
            buf.write(str(exc.code))
            return 1, buf.getvalue()


class TestSi(unittest.TestCase):
    def test_plain_and_scientific_numbers(self):
        self.assertEqual(check_sync.si('0'), 0.0)
        self.assertEqual(check_sync.si('470'), 470.0)
        self.assertAlmostEqual(check_sync.si('1.5e-6'), 1.5e-6)
        self.assertAlmostEqual(check_sync.si('.25'), 0.25)

    def test_si_suffixes_and_shorthand(self):
        cases = [
            ('4k22', 4220.0), ('10k', 1e4), ('10K', 1e4), ('620R', 620.0),
            ('100n', 1e-7), ('4.7u', 4.7e-6), ('4.7µ', 4.7e-6), ('22p', 2.2e-11),
            ('100f', 1e-13), ('1mH', 1e-3), ('1M5', 1.5e6), ('2G', 2e9),
            ('1meg', 1e6), ('2MEG2', 2.2e6), ('10kA', 1e4), ('100kLOG', 1e5),
            ('50kLIN', 5e4), ('4.7ohm', 4.7), ('2.2Ω', 2.2), ('10uF', 1e-5), ('15V', 15.0),
        ]
        for raw, exp in cases:
            with self.subTest(raw=raw):
                got = check_sync.si(raw)
                self.assertIsNotNone(got)
                self.assertAlmostEqual(got, exp, delta=max(abs(exp) * 1e-12, 1e-30))

    def test_at_nominal_and_ratio(self):
        self.assertAlmostEqual(check_sync.si('10k@1k5'), 1500.0)
        self.assertAlmostEqual(check_sync.si('100kLOG@25k'), 25000.0)
        self.assertAlmostEqual(check_sync.si('1:2'), 2.0)
        self.assertAlmostEqual(check_sync.si('2:1'), 0.5)
        self.assertAlmostEqual(check_sync.si('1.5:3'), 2.0)

    def test_rejects_malformed(self):
        for bad in ('1.5meg2', '4.2k7', '1.2M3', '1.0n5', 'abc', '10x', '', '1:2:3'):
            with self.subTest(bad=bad):
                self.assertIsNone(check_sync.si(bad))


class TestSourceMarkers(unittest.TestCase):
    def test_valid_scoped_disable(self):
        with tempfile.TemporaryDirectory() as td:
            hdr = _w(Path(td) / 'd.h',
                'constexpr double R1 = 1000.0;\n// gmk:off lookup table\n'
                'constexpr double kTbl[2] = {1000.0, 2200.0};\n// gmk:on\n'
                'constexpr double R2 = 2200.0;\n')
            code, regions, errs = check_sync.source(hdr)
            self.assertEqual(errs, [])
            self.assertEqual(regions, [(2, 4, 'lookup table')])
            self.assertIn('R1', code)
            self.assertIn('R2', code)
            self.assertNotIn('kTbl', code)

    def test_nested_off_error(self):
        with tempfile.TemporaryDirectory() as td:
            hdr = _w(Path(td) / 'd.h', '// gmk:off outer\n// gmk:off inner\n// gmk:on\n// gmk:on\n')
            _, _, errs = check_sync.source(hdr)
            self.assertTrue(any('inside the region opened at line 1' in e for e in errs))
            self.assertTrue(any('gmk:on without gmk:off' in e for e in errs))

    def test_missing_reason_error(self):
        with tempfile.TemporaryDirectory() as td:
            hdr = _w(Path(td) / 'd.h', '// gmk:off\nconstexpr double x = 1000.0;\n// gmk:on\n')
            _, regions, errs = check_sync.source(hdr)
            self.assertEqual(regions, [])
            self.assertTrue(any('needs a reason' in e for e in errs))
            self.assertTrue(any('gmk:on without gmk:off' in e for e in errs))

    def test_orphan_on_error(self):
        with tempfile.TemporaryDirectory() as td:
            hdr = _w(Path(td) / 'd.h', 'constexpr double R1 = 1000.0;\n// gmk:on\n')
            _, _, errs = check_sync.source(hdr)
            self.assertEqual(len(errs), 1)
            self.assertIn('gmk:on without gmk:off', errs[0])

    def test_unclosed_off_error(self):
        with tempfile.TemporaryDirectory() as td:
            hdr = _w(Path(td) / 'd.h', '// gmk:off never ended\nconstexpr double R1 = 1000.0;\n')
            _, _, errs = check_sync.source(hdr)
            self.assertEqual(len(errs), 1)
            self.assertIn('never closed by gmk:on', errs[0])

    def test_markers_in_block_comment_or_string_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            hdr = _w(Path(td) / 'd.h', '/* // gmk:off fake */\nconst char* s = "// gmk:on";\nconstexpr double R1 = 1000.0;\n')
            code, regions, errs = check_sync.source(hdr)
            self.assertEqual(errs, [])
            self.assertEqual(regions, [])
            self.assertIn('R1', code)

    def test_strips_function_and_lambda_bodies_only(self):
        with tempfile.TemporaryDirectory() as td:
            hdr = _w(Path(td) / 'd.h',
                'namespace net {\nconstexpr double R1 = 1000.0;\n'
                'inline double f() { double R2 = 999.0; return R2; }\n'
                'auto g = [](double x) { double C1 = 1e-9; return x + C1; };\n'
                'constexpr double kArr[2] = {10.0, 20.0};\n}\n')
            code, _, errs = check_sync.source(hdr)
            self.assertEqual(errs, [])
            self.assertIn('R1 = 1000.0', code)
            self.assertIn('kArr[2] = {10.0, 20.0}', code)
            self.assertNotIn('999.0', code)
            self.assertNotIn('1e-9', code)


class TestHelpers(unittest.TestCase):
    def test_sha_file_normalizes_crlf_for_text_only(self):
        with tempfile.TemporaryDirectory() as td:
            lf = _w(Path(td) / 'lf.txt', 'a\nb\n')
            crlf_p = Path(td) / 'crlf.txt'
            with open(crlf_p, 'wb') as f:
                f.write(b'a\r\nb\r\n')
            self.assertEqual(check_sync.sha_file(lf), check_sync.sha_file(str(crlf_p)))
            blf, bcrlf = Path(td) / 'lf.bin', Path(td) / 'crlf.bin'
            with open(blf, 'wb') as f:
                f.write(b'\x00a\nb')
            with open(bcrlf, 'wb') as f:
                f.write(b'\x00a\r\nb')
            self.assertNotEqual(check_sync.sha_file(str(blf)), check_sync.sha_file(str(bcrlf)))

    def test_netlist_sections_dup_and_bad_values(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net',
                '.section A\nR1 R 1k a=b\nR2 R 4.2k7 a=b\n'
                '.section B\nR1 R 2k c=d\nC1 C 10n c=d\n')
            vals, dup, bad, _ = check_sync.netlist(net)
            self.assertEqual(dup, {'R1'})
            self.assertEqual(bad, ['R2 R 4.2k7'])
            self.assertAlmostEqual(vals['C1'], 1e-8)
            vb, dup_b, bad_b, _ = check_sync.netlist(net, board='B')
            self.assertEqual((dup_b, bad_b), (set(), []))
            self.assertAlmostEqual(vb['R1'], 2000.0)

    def test_gang_helper(self):
        self.assertEqual(check_sync.gang('P3', {'P3A': 1e4, 'P3B': 1e4}), (1e4, 'P3A/P3B'))
        self.assertIsNone(check_sync.gang('P3', {'P3A': 1e4, 'P3B': 2e4}))
        self.assertIsNone(check_sync.gang('P3', {'P3A': 1e4}))

    def test_eval_expr(self):
        vals = {'R1': 1000.0, 'R2': 2000.0}
        self.assertAlmostEqual(check_sync.eval_expr('(R1 + R2) * 2 / 3', vals), 2000.0)
        self.assertAlmostEqual(check_sync.eval_expr('-R1 + +500', vals), -500.0)
        with self.assertRaises(NameError):
            check_sync.eval_expr('R9', vals)
        with self.assertRaises(ValueError):
            check_sync.eval_expr('(R1 + R2', vals)
        with self.assertRaises(ValueError):
            check_sync.eval_expr('R1 R2', vals)

    def test_header_and_shadows(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 10k a=b\nR2 R 22k b=c\n')
            hdr = _w(Path(td) / 'd.h',
                "#define R3 500\nconstexpr double R1 = 10'000.0;\n"
                'constexpr double kScale = 2.0;\nconstexpr double kHidden = 22000.0;\n'
                '// gmk:off table\nconstexpr double R2 = 22000.0;\n// gmk:on\n')
            consts, declared, off_consts = check_sync.header(hdr)
            self.assertEqual(consts['R1'], 10000.0)
            self.assertIn('R3', declared)
            self.assertEqual(off_consts['R2'], 22000.0)
            self.assertEqual(check_sync.shadows(hdr, {'R1', 'R2'}, check_sync.part_values(net)),
                             [('kHidden', '22000.0', ['R2'])])


class TestMain(unittest.TestCase):
    def test_missing_args_exits_nonzero(self):
        rc, out = _run()
        self.assertNotEqual(rc, 0)
        self.assertIn('usage:', out)

    def test_fail_closed_when_zero_items_checked(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\n')
            hdr = _w(Path(td) / 'd.h', 'constexpr double kUnrelated = 3.14;\n')
            rc, out = _run(net, hdr)
            self.assertEqual(rc, 1)
            self.assertIn('nothing was checked', out)

    def test_valid_sync_pass(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 4k22 a=b\nC1 C 100n b=0\n')
            hdr = _w(Path(td) / 'd.h', 'constexpr double R1 = 4220.0;\nconstexpr double C1 = 100e-9;\n')
            rc, out = _run(net, hdr)
            self.assertEqual(rc, 0, out)
            self.assertIn('PASS 2 constants checked', out)
            self.assertIn(check_sync.sha_file(net, 8), out)

    def test_mismatch_fail(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 4k22 a=b\n')
            hdr = _w(Path(td) / 'd.h', 'constexpr double R1 = 4700.0;\n')
            rc, out = _run(net, hdr)
            self.assertEqual(rc, 1)
            self.assertIn('FAIL R1 = 4700 in DSP, netlist R1 = 4220', out)

    def test_tolerance_boundary_kills_line351(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\n')
            self.assertEqual(_run(net, _w(Path(td) / 'in.h', 'constexpr double R1 = 1000.0005;\n'))[0], 0)
            self.assertEqual(_run(net, _w(Path(td) / 'edge.h', 'constexpr double R1 = 1000.001;\n'))[0], 0)
            rc_out, out = _run(net, _w(Path(td) / 'out.h', 'constexpr double R1 = 1000.002;\n'))
            self.assertEqual(rc_out, 1)
            self.assertIn('FAIL R1', out)
            nz = _w(Path(td) / 'z.net', 'R1 R 0 a=b\n')
            self.assertEqual(_run(nz, _w(Path(td) / 'tok.h', 'constexpr double R1 = 5e-37;\n'))[0], 0)
            self.assertEqual(_run(nz, _w(Path(td) / 'tbad.h', 'constexpr double R1 = 2e-36;\n'))[0], 1)

    def test_gmk_off_still_checks_ref_and_reports_skipped(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\nR2 R 2k b=0\n')
            hdr_ok = _w(Path(td) / 'ok.h',
                'constexpr double R1 = 1000.0;\n// gmk:off gen\nconstexpr double R2 = 2000.0;\n// gmk:on\n')
            rc_ok, out_ok = _run(net, hdr_ok)
            self.assertEqual(rc_ok, 0, out_ok)
            self.assertIn('SKIPPED', out_ok)
            self.assertIn('1 lines skipped (gmk:off)', out_ok)
            hdr_bad = _w(Path(td) / 'bad.h',
                'constexpr double R1 = 1000.0;\n// gmk:off gen\nconstexpr double R2 = 9999.0;\n// gmk:on\n')
            rc_bad, out_bad = _run(net, hdr_bad)
            self.assertEqual(rc_bad, 1)
            self.assertIn('(in gmk:off)', out_bad)

    def test_unclosed_gmk_off_fails_main(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\n')
            hdr = _w(Path(td) / 'd.h', 'constexpr double R1 = 1000.0;\n// gmk:off missing close\n')
            rc, out = _run(net, hdr)
            self.assertEqual(rc, 1)
            self.assertIn('FAIL gmk marker', out)

    def test_sync_map_derived_and_exclusion(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\nR2 R 2k b=0\n')
            smap = _w(Path(td) / 's.tsv', '# note\nR_SUM\tR1+R2\tseries\nkNotPart\t-\tfixture\n')
            hdr = _w(Path(td) / 'd.h', 'constexpr double R_SUM = 3000.0;\nconstexpr double kNotPart = 2000.0;\n')
            rc, out = _run(net, hdr, smap)
            self.assertEqual(rc, 0, out)
            self.assertIn('PASS 1 constants checked', out)

    def test_sync_map_invalid_syntax_exits(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\n')
            hdr = _w(Path(td) / 'd.h', 'constexpr double R1 = 1000.0;\n')
            for name, content in (('nul.tsv', 'R1\t1000\x00\n'), ('notab.tsv', 'R1 1000\n'),
                                  ('badid.tsv', '1BAD\t1000\n'), ('empty.tsv', 'R1\t   \n')):
                with self.subTest(case=name):
                    rc, out = _run(net, hdr, _w(Path(td) / name, content))
                    self.assertEqual(rc, 1)
                    self.assertIn('FAIL sync_map', out)

    def test_board_flag_and_ambiguous_ref(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', '.section A\nR1 R 1k a=b\n.section B\nR1 R 2k c=d\n')
            hdr = _w(Path(td) / 'd.h', 'constexpr double R1 = 2000.0;\n')
            rc_amb, out_amb = _run(net, hdr)
            self.assertEqual(rc_amb, 1)
            self.assertIn('AMBIGUOUS R1', out_amb)
            self.assertEqual(_run(net, hdr, '--board', 'B')[0], 0)

    def test_shadow_and_unreadable_decl_fail(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\nR2 R 4k7 b=0\n')
            hdr = _w(Path(td) / 'd.h', '#define R1 1000\nconstexpr double kSneaky = 4700.0;\n')
            rc, out = _run(net, hdr)
            self.assertEqual(rc, 1)
            self.assertIn('UNREADABLE declaration of R1', out)
            self.assertIn('FAIL SHADOW kSneaky', out)

    def test_net_namespace_use_via_include(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\n')
            _w(Path(td) / 'vals.h', 'namespace net { constexpr double R1 = 1000.0; }\n')
            hdr_ok = _w(Path(td) / 'd.h', '#include "vals.h"\ninline double f() { return net::R1; }\n')
            rc, out = _run(net, hdr_ok)
            self.assertEqual(rc, 0, out)
            self.assertIn('PASS 1 constants checked', out)
            rc_m, out_m = _run(net, _w(Path(td) / 'm.h', 'inline double f() { return net::R9; }\n'))
            self.assertEqual(rc_m, 1)
            self.assertIn('net::R9', out_m)

    def test_dk_emit_stamp_allows_zero_constants_and_checks_sha(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\n')
            sha = check_sync.sha_file(net)
            hdr = _w(Path(td) / 'dk.h',
                f'// GENERATED by gmk 0.15 dk emit | netlist c.net sha256 {sha} |\n// gmk dk inputs\n')
            rc, out = _run(net, hdr)
            self.assertEqual(rc, 0, out)
            self.assertIn('made by dk emit', out)
            hdr_s = _w(Path(td) / 'ds.h',
                f'// GENERATED by gmk 0.15 dk emit | netlist c.net sha256 {"0" * 64} |\n// gmk dk inputs\n')
            rc_s, out_s = _run(net, hdr_s)
            self.assertEqual(rc_s, 1)
            self.assertIn('FAIL STALE', out_s)


class TestNonFinite(unittest.TestCase):
    def test_a8_1a_gmk_off_nan_expr_fails(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\nR2 R 2k b=0\n')
            smap = _w(Path(td) / 's.tsv', 'R2\t1e309 - 1e309\tnan probe\n')
            hdr = _w(Path(td) / 'd.h',
                'constexpr double R1 = 1000.0;\n'
                '// gmk:off gen\nconstexpr double R2 = 2000.0;\n// gmk:on\n')
            rc, out = _run(net, hdr, smap)
            self.assertEqual(rc, 1, out)
            self.assertIn('R2', out)
            self.assertIn('non-finite', out)

    def test_a8_1b_net_namespace_nan_expr_fails(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\n')
            smap = _w(Path(td) / 's.tsv', 'R1\t1e309 - 1e309\tnan probe\n')
            _w(Path(td) / 'vals.h', 'namespace net { constexpr double R1 = 1000.0; }\n')
            hdr = _w(Path(td) / 'd.h', '#include "vals.h"\ninline double f() { return net::R1; }\n')
            rc, out = _run(net, hdr, smap)
            self.assertEqual(rc, 1, out)
            self.assertIn('net::R1', out)
            self.assertIn('non-finite', out)

    def test_a8_1a_gmk_off_inf_and_header_overflow_fail(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1k a=b\nR2 R 2k b=0\n')
            smap = _w(Path(td) / 's.tsv', 'R2\t1e309\tinf probe\n')
            hdr = _w(Path(td) / 'd.h',
                'constexpr double R1 = 1000.0;\n'
                '// gmk:off gen\nconstexpr double R2 = 1e309;\n// gmk:on\n')
            rc, out = _run(net, hdr, smap)
            self.assertEqual(rc, 1, out)
            self.assertIn('non-finite', out)

    def test_a8_1b_net_namespace_header_overflow_fails(self):
        with tempfile.TemporaryDirectory() as td:
            net = _w(Path(td) / 'c.net', 'R1 R 1e309 a=b\n')
            _w(Path(td) / 'vals.h', 'namespace net { constexpr double R1 = 1e309; }\n')
            hdr = _w(Path(td) / 'd.h', '#include "vals.h"\ninline double f() { return net::R1; }\n')
            rc, out = _run(net, hdr)
            self.assertEqual(rc, 1, out)
            self.assertIn('net::R1', out)
            self.assertIn('non-finite', out)

    def test_eval_expr_rejects_non_finite(self):
        for expr in ('1e309 - 1e309', '1e309', '-1e309'):
            with self.subTest(expr=expr):
                with self.assertRaises(ValueError):
                    check_sync.eval_expr(expr, {})


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
