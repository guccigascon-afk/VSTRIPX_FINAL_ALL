"""Unit tests for gmk.digitize (std-lib unittest only, zero external deps)."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TESTS_DIR.parent / 'tools'
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import digitize


def _make_wpd_tree(root: Path) -> Path:
    cli = root / 'scripts' / 'digitize' / 'cli.js'
    cli.parent.mkdir(parents=True, exist_ok=True)
    cli.write_text('// fake cli\n', encoding='utf-8')
    return cli


class TestFindWpdCli(unittest.TestCase):
    def test_precedence_wpd_dir_over_env_and_home(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            arg_dir = base / 'arg_wpd'
            env_dir = base / 'env_wpd'
            home_dir = base / 'home_root'
            arg_cli = _make_wpd_tree(arg_dir)
            _make_wpd_tree(env_dir)
            _make_wpd_tree(home_dir / 'WebPlotDigitizer')
            with mock.patch.dict(os.environ, {'WPD_DIR': str(env_dir)}, clear=False), \
                 mock.patch('gmk.digitize.os.path.expanduser', return_value=str(home_dir / 'WebPlotDigitizer')):
                found = digitize.find_wpd_cli(str(arg_dir))
            self.assertEqual(found, str(arg_cli.resolve()))

    def test_precedence_env_over_home(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            env_dir = base / 'env_wpd'
            home_dir = base / 'home_root'
            env_cli = _make_wpd_tree(env_dir)
            _make_wpd_tree(home_dir / 'WebPlotDigitizer')
            with mock.patch.dict(os.environ, {'WPD_DIR': str(env_dir)}, clear=False), \
                 mock.patch('gmk.digitize.os.path.expanduser', return_value=str(home_dir / 'WebPlotDigitizer')):
                found = digitize.find_wpd_cli(None)
            self.assertEqual(found, str(env_cli.resolve()))

    def test_fallback_to_home_when_arg_and_env_missing_or_empty(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            home_wpd = base / 'home' / 'WebPlotDigitizer'
            home_cli = _make_wpd_tree(home_wpd)
            empty_arg = base / 'empty_arg'
            empty_arg.mkdir()
            env = {k: v for k, v in os.environ.items() if k != 'WPD_DIR'}
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch('gmk.digitize.os.path.expanduser', return_value=str(home_wpd)):
                self.assertEqual(digitize.find_wpd_cli(str(empty_arg)), str(home_cli.resolve()))

    def test_missing_returns_none(self):
        with tempfile.TemporaryDirectory() as td:
            missing = str(Path(td) / 'nope')
            env = {k: v for k, v in os.environ.items() if k != 'WPD_DIR'}
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch('gmk.digitize.os.path.expanduser', return_value=missing):
                self.assertIsNone(digitize.find_wpd_cli(missing))

    def test_directory_named_cli_js_is_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / 'wpd'
            (root / 'scripts' / 'digitize' / 'cli.js').mkdir(parents=True)
            env = {k: v for k, v in os.environ.items() if k != 'WPD_DIR'}
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch('gmk.digitize.os.path.expanduser', return_value=str(Path(td) / 'absent')):
                self.assertIsNone(digitize.find_wpd_cli(str(root)))

    def test_relative_wpd_dir_resolves_to_absolute(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / 'rel_wpd'
            cli = _make_wpd_tree(root)
            prev_cwd = os.getcwd()
            try:
                os.chdir(td)
                found = digitize.find_wpd_cli('rel_wpd')
            finally:
                os.chdir(prev_cwd)
            self.assertEqual(found, str(cli.resolve()))


class TestStampCsvHeader(unittest.TestCase):
    def test_adds_default_header_when_absent(self):
        with tempfile.TemporaryDirectory() as td:
            csv_p = Path(td) / 'curve.csv'
            csv_p.write_text('0,1\n1,2\n', encoding='utf-8')
            changed = digitize.stamp_csv_header(str(csv_p), 'fig3')
            self.assertTrue(changed)
            self.assertEqual(
                csv_p.read_text(encoding='utf-8'),
                '# src=fig3 page=1 method=plot tool=WebPlotDigitizer\n0,1\n1,2\n',
            )

    def test_adds_custom_page_and_tool(self):
        with tempfile.TemporaryDirectory() as td:
            csv_p = Path(td) / 'curve.csv'
            csv_p.write_text('10,20\n', encoding='utf-8')
            changed = digitize.stamp_csv_header(str(csv_p), 'ds9', page='4', tool='CustomWPD')
            self.assertTrue(changed)
            self.assertEqual(
                csv_p.read_text(encoding='utf-8'),
                '# src=ds9 page=4 method=plot tool=CustomWPD\n10,20\n',
            )

    def test_idempotent_when_src_header_already_present(self):
        with tempfile.TemporaryDirectory() as td:
            csv_p = Path(td) / 'curve.csv'
            original = '# src=orig page=2 method=plot tool=WebPlotDigitizer\n0,1\n1,2\n'
            csv_p.write_text(original, encoding='utf-8')
            changed = digitize.stamp_csv_header(str(csv_p), 'other', page='9', tool='OtherTool')
            self.assertFalse(changed)
            self.assertEqual(csv_p.read_text(encoding='utf-8'), original)
            self.assertEqual(csv_p.read_text(encoding='utf-8').count('# src='), 1)

    def test_double_stamp_does_not_duplicate_header(self):
        with tempfile.TemporaryDirectory() as td:
            csv_p = Path(td) / 'curve.csv'
            csv_p.write_text('a,b\n1,2\n', encoding='utf-8')
            self.assertTrue(digitize.stamp_csv_header(str(csv_p), 'fig1', page='3'))
            after_first = csv_p.read_text(encoding='utf-8')
            self.assertFalse(digitize.stamp_csv_header(str(csv_p), 'fig1', page='3'))
            self.assertEqual(csv_p.read_text(encoding='utf-8'), after_first)
            self.assertEqual(after_first.count('# src='), 1)

    def test_other_hash_comment_still_gets_stamped(self):
        with tempfile.TemporaryDirectory() as td:
            csv_p = Path(td) / 'curve.csv'
            csv_p.write_text('# note=not a src header\n0,0\n', encoding='utf-8')
            self.assertTrue(digitize.stamp_csv_header(str(csv_p), 'fig2'))
            self.assertEqual(
                csv_p.read_text(encoding='utf-8'),
                '# src=fig2 page=1 method=plot tool=WebPlotDigitizer\n# note=not a src header\n0,0\n',
            )

    def test_empty_and_non_utf8_bytes_handled(self):
        with tempfile.TemporaryDirectory() as td:
            empty_p = Path(td) / 'empty.csv'
            empty_p.write_text('', encoding='utf-8')
            self.assertTrue(digitize.stamp_csv_header(str(empty_p), 'e1'))
            self.assertEqual(
                empty_p.read_text(encoding='utf-8'),
                '# src=e1 page=1 method=plot tool=WebPlotDigitizer\n',
            )

            bad_p = Path(td) / 'bad.csv'
            bad_p.write_bytes(b'0,1\n\xff\xfe\n')
            self.assertTrue(digitize.stamp_csv_header(str(bad_p), 'b1'))
            content = bad_p.read_text(encoding='utf-8')
            self.assertTrue(content.startswith('# src=b1 page=1 method=plot tool=WebPlotDigitizer\n'))


class TestFindOverlayPng(unittest.TestCase):
    def test_invalid_inputs_return_none(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / 'not_a_dir.png'
            f.write_bytes(b'png')
            self.assertIsNone(digitize.find_overlay_png(None))
            self.assertIsNone(digitize.find_overlay_png(''))
            self.assertIsNone(digitize.find_overlay_png(str(Path(td) / 'missing')))
            self.assertIsNone(digitize.find_overlay_png(str(f)))

    def test_direct_overlay_png_preferred(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            (out / 'a_overlay.png').write_bytes(b'alt')
            direct = out / 'overlay.png'
            direct.write_bytes(b'main')
            self.assertEqual(digitize.find_overlay_png(str(out)), str(direct))

    def test_nested_case_insensitive_overlay_png_found_sorted(self):
        with tempfile.TemporaryDirectory() as td:
            sub = Path(td) / 'sub'
            sub.mkdir()
            (sub / 'z_overlay.png').write_bytes(b'z')
            first = sub / 'a_OVERLAY_check.PNG'
            first.write_bytes(b'a')
            (sub / 'overlay.txt').write_text('not png', encoding='utf-8')
            (sub / 'plot.png').write_bytes(b'not overlay')
            self.assertEqual(digitize.find_overlay_png(td), str(first))

    def test_absent_or_non_file_overlay_returns_none(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            (out / 'overlay.png').mkdir()
            (out / 'regular.png').write_bytes(b'reg')
            (out / 'overlay.jpg').write_bytes(b'jpg')
            self.assertIsNone(digitize.find_overlay_png(str(out)))


class TestCmdDigitize(unittest.TestCase):
    def _run_cmd(self, args, *, node='/usr/bin/node', cli=None, sub_rc=0, timeout_exc=False, env_patch=None):
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        run_mock = mock.Mock()
        if timeout_exc:
            run_mock.side_effect = subprocess.TimeoutExpired(cmd=[node or 'node'], timeout=30)
        else:
            run_mock.return_value = subprocess.CompletedProcess(args=[node or 'node'], returncode=sub_rc)
        env = dict(os.environ)
        env.pop('GMK_TIMEOUT', None)
        if env_patch:
            env.update(env_patch)
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch('gmk.digitize.shutil.which', return_value=node), \
             mock.patch('gmk.digitize.find_wpd_cli', return_value=cli), \
             mock.patch('gmk.digitize.subprocess.run', run_mock), \
             contextlib.redirect_stdout(stdout_buf), \
             contextlib.redirect_stderr(stderr_buf):
            rc = None
            try:
                rc = digitize.cmd_digitize(args)
            except SystemExit as exc:
                rc = exc.code
        return rc, stdout_buf.getvalue(), stderr_buf.getvalue(), run_mock

    def test_missing_or_invalid_subcommand_exits_2(self):
        for bad_args in ([], ['--require-overlay'], ['bogus'], ['--wpd-dir']):
            rc, _out, err, run_mock = self._run_cmd(bad_args, cli='/x/scripts/digitize/cli.js')
            self.assertEqual(rc, 2)
            self.assertIn('digitize', err)
            run_mock.assert_not_called()

    def test_missing_node_exits_1(self):
        rc, _out, err, run_mock = self._run_cmd(['vectors'], node=None, cli='/x/scripts/digitize/cli.js')
        self.assertEqual(rc, 1)
        self.assertIn('Node.js', err)
        run_mock.assert_not_called()

    def test_missing_wpd_cli_exits_1(self):
        rc, _out, err, run_mock = self._run_cmd(['vectors'], node='/usr/bin/node', cli=None)
        self.assertEqual(rc, 1)
        self.assertIn(digitize.WPD_VERSION, err)
        run_mock.assert_not_called()

    def test_timeout_exits_3(self):
        with tempfile.TemporaryDirectory() as td:
            cli = str(_make_wpd_tree(Path(td) / 'wpd'))
            rc, _out, err, run_mock = self._run_cmd(
                ['draft', 'in.pdf'], cli=cli, timeout_exc=True, env_patch={'GMK_TIMEOUT': '45'}
            )
            self.assertEqual(rc, 3)
            self.assertIn('timed out after 45s', err)
            self.assertEqual(run_mock.call_args.kwargs['timeout'], 45)

    def test_nonzero_subprocess_returncode_propagated(self):
        with tempfile.TemporaryDirectory() as td:
            cli = str(_make_wpd_tree(Path(td) / 'wpd'))
            rc, _out, _err, _run_mock = self._run_cmd(['prepare', 'a.pdf'], cli=cli, sub_rc=7)
            self.assertEqual(rc, 7)

    def test_default_timeout_and_cwd_passed_to_subprocess(self):
        with tempfile.TemporaryDirectory() as td:
            wpd_root = Path(td) / 'wpd'
            cli = str(_make_wpd_tree(wpd_root))
            rc, _out, _err, run_mock = self._run_cmd(
                ['crop', 'a.pdf', '--wpd-dir', str(wpd_root)], cli=cli, sub_rc=0
            )
            self.assertEqual(rc, 0)
            self.assertEqual(run_mock.call_args.kwargs['timeout'], 300)
            self.assertEqual(run_mock.call_args.kwargs['cwd'], str(wpd_root))
            self.assertEqual(run_mock.call_args.args[0], ['/usr/bin/node', cli, 'crop', 'a.pdf'])

    def test_run_require_overlay_missing_png_exits_1(self):
        with tempfile.TemporaryDirectory() as td:
            cli = str(_make_wpd_tree(Path(td) / 'wpd'))
            out_dir = Path(td) / 'out'
            out_dir.mkdir()
            rc, _out, err, _run_mock = self._run_cmd(
                ['run', '--out', str(out_dir), '--require-overlay'], cli=cli, sub_rc=0
            )
            self.assertEqual(rc, 1)
            self.assertIn('expected overlay.png', err)
            self.assertIn(str(out_dir), err)

    def test_run_require_overlay_without_out_exits_1(self):
        with tempfile.TemporaryDirectory() as td:
            cli = str(_make_wpd_tree(Path(td) / 'wpd'))
            rc, _out, err, _run_mock = self._run_cmd(['run', '--require-overlay'], cli=cli, sub_rc=0)
            self.assertEqual(rc, 1)
            self.assertIn('expected overlay.png under .', err)

    def test_run_without_require_overlay_missing_png_returns_0(self):
        with tempfile.TemporaryDirectory() as td:
            cli = str(_make_wpd_tree(Path(td) / 'wpd'))
            out_dir = Path(td) / 'out'
            out_dir.mkdir()
            rc, out, err, _run_mock = self._run_cmd(['run', '--out', str(out_dir)], cli=cli, sub_rc=0)
            self.assertEqual(rc, 0)
            self.assertEqual(out, '')
            self.assertEqual(err, '')

    def test_run_with_overlay_and_csv_stamping(self):
        with tempfile.TemporaryDirectory() as td:
            cli = str(_make_wpd_tree(Path(td) / 'wpd'))
            out_dir = Path(td) / 'out'
            nested = out_dir / 'sub'
            nested.mkdir(parents=True)
            overlay = out_dir / 'overlay.png'
            overlay.write_bytes(b'png')
            csv_new = out_dir / 'a.csv'
            csv_new.write_text('0,1\n', encoding='utf-8')
            csv_upper = nested / 'B.CSV'
            csv_upper.write_text('2,3\n', encoding='utf-8')
            csv_pre = nested / 'c.csv'
            csv_pre.write_text('# src=keep page=1 method=plot tool=WebPlotDigitizer\n4,5\n', encoding='utf-8')

            rc, out, err, _run_mock = self._run_cmd(
                ['run', '--out', str(out_dir), '--src', 'ds7', '--page', '5', '--require-overlay'],
                cli=cli,
                sub_rc=0,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(err, '')
            self.assertIn(f'digitize: overlay -> {overlay}', out)
            self.assertIn('digitize: stamped 2 CSV file(s) with src=ds7 page=5', out)
            self.assertTrue(
                csv_new.read_text(encoding='utf-8').startswith('# src=ds7 page=5 method=plot tool=WebPlotDigitizer\n')
            )
            self.assertTrue(
                csv_upper.read_text(encoding='utf-8').startswith('# src=ds7 page=5 method=plot tool=WebPlotDigitizer\n')
            )
            self.assertEqual(
                csv_pre.read_text(encoding='utf-8'),
                '# src=keep page=1 method=plot tool=WebPlotDigitizer\n4,5\n',
            )

    def test_run_trailing_out_flag_without_value_does_not_crash(self):
        with tempfile.TemporaryDirectory() as td:
            cli = str(_make_wpd_tree(Path(td) / 'wpd'))
            rc, _out, err, _run_mock = self._run_cmd(
                ['run', '--require-overlay', '--out'], cli=cli, sub_rc=0
            )
            self.assertEqual(rc, 1)
            self.assertIn('expected overlay.png under .', err)

    def test_non_run_subcommand_skips_overlay_and_stamping(self):
        with tempfile.TemporaryDirectory() as td:
            cli = str(_make_wpd_tree(Path(td) / 'wpd'))
            out_dir = Path(td) / 'out'
            out_dir.mkdir()
            csv_p = out_dir / 'raw.csv'
            csv_p.write_text('0,1\n', encoding='utf-8')
            rc, out, err, _run_mock = self._run_cmd(
                ['vectors', '--out', str(out_dir), '--src', 'ds1', '--require-overlay'],
                cli=cli,
                sub_rc=0,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(out, '')
            self.assertEqual(err, '')
            self.assertEqual(csv_p.read_text(encoding='utf-8'), '0,1\n')


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
