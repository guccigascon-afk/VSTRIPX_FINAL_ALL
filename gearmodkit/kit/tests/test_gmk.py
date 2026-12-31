#!/usr/bin/env python3
"""Unit tests for gearmodkit/kit/tools/gmk.py CLI entry point (K51)."""
import contextlib
import importlib.util
import io
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
GMK_PATH = TOOLS_DIR / "gmk.py"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import admin as gmk_admin
from gmk import audit as gmk_audit
from gmk import core as gmk_core
from gmk import dk as gmk_dk


def _load_gmk_module():
    spec = importlib.util.spec_from_file_location("gmk_entry_under_test", str(GMK_PATH))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_main(args, **patches):
    """Execute gmk.py as __main__ with patched argv, stdout/stderr, and optional gmk.* callables."""
    out, err = io.StringIO(), io.StringIO()
    rc = None
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(sys, "argv", [str(GMK_PATH), *args]))
        stack.enter_context(contextlib.redirect_stdout(out))
        stack.enter_context(contextlib.redirect_stderr(err))
        for target, fn in patches.items():
            mod_name, attr = target.rsplit(".", 1)
            mod = {"core": gmk_core, "admin": gmk_admin, "dk": gmk_dk, "audit": gmk_audit}[mod_name]
            stack.enter_context(mock.patch.object(mod, attr, fn))
        try:
            runpy.run_path(str(GMK_PATH), run_name="__main__")
        except SystemExit as exc:
            rc = exc.code
    return rc, out.getvalue(), err.getvalue()


class TestHelpText(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_gmk_module()

    def test_known_cmd_with_usage_block_no_extra_flags(self):
        def _check(_args):
            """Run check without extra flags."""

        txt = self.mod.help_text("check", {"check": _check})
        self.assertTrue(txt.startswith("usage: gmk.py check ...\n"))
        self.assertIn("gmk.py check [--root DIR]", txt)
        self.assertNotIn("Run check without extra flags.", txt)

    def test_known_cmd_appends_doc_when_doc_names_extra_flag(self):
        def _check(_args):
            """Extra doc mentioning --brand-new-flag."""

        txt = self.mod.help_text("check", {"check": _check})
        self.assertIn("gmk.py check [--root DIR]", txt)
        self.assertIn("Extra doc mentioning --brand-new-flag.", txt)

    def test_known_cmd_without_block_uses_docstring(self):
        def _manifest(_args):
            """Manifest helper docstring."""

        txt = self.mod.help_text("manifest", {"manifest": _manifest})
        self.assertEqual(txt, "usage: gmk.py manifest ...\nManifest helper docstring.\n")

    def test_known_cmd_without_block_or_doc_uses_full_doc(self):
        txt = self.mod.help_text("manifest", {"manifest": lambda _a: None})
        self.assertTrue(txt.startswith("usage: gmk.py manifest ...\n"))
        self.assertIn("gmk.py check", txt)

    def test_unknown_cmd_uses_placeholder_and_full_doc(self):
        txt = self.mod.help_text("no-such-cmd", {"check": lambda _a: None})
        self.assertTrue(txt.startswith("usage: gmk.py <command> ...\n"))
        self.assertIn("gmk.py check", txt)

    def test_pipe_separated_cmd_matches_block(self):
        txt = self.mod.help_text("selftest", {"selftest": lambda _a: None})
        self.assertTrue(txt.startswith("usage: gmk.py selftest ...\n"))
        self.assertIn("gmk.py version | selftest [--fast]", txt)


class TestTimeoutParsing(unittest.TestCase):
    def test_timeout_missing_value_exits_tool_error(self):
        calls = []
        rc, _out, err = _run_main(
            ["version", "--timeout"],
            **{"core.set_cli_timeout": calls.append, "admin.cmd_version": lambda _a: None},
        )
        self.assertEqual(rc, gmk_core.EXIT_TOOL_ERROR)
        self.assertIn("FAIL --timeout requires a value in seconds", err)
        self.assertEqual(calls, [])

    def test_timeout_equals_empty_exits_tool_error(self):
        calls = []
        rc, _out, err = _run_main(
            ["--timeout=", "version"],
            **{"core.set_cli_timeout": calls.append, "admin.cmd_version": lambda _a: None},
        )
        self.assertEqual(rc, gmk_core.EXIT_TOOL_ERROR)
        self.assertIn("FAIL --timeout requires a value in seconds", err)
        self.assertEqual(calls, [])

    def test_timeout_space_form_sets_timeout_and_strips_args(self):
        timeouts, seen = [], []
        rc, _out, _err = _run_main(
            ["--timeout", "12", "version", "extra"],
            **{"core.set_cli_timeout": timeouts.append, "admin.cmd_version": seen.append},
        )
        self.assertIsNone(rc)
        self.assertEqual(timeouts, ["12"])
        self.assertEqual(seen, [["extra"]])

    def test_timeout_equals_form_sets_timeout_and_strips_arg(self):
        timeouts, seen = [], []
        rc, _out, _err = _run_main(
            ["version", "--timeout=7", "extra"],
            **{"core.set_cli_timeout": timeouts.append, "admin.cmd_version": seen.append},
        )
        self.assertIsNone(rc)
        self.assertEqual(timeouts, ["7"])
        self.assertEqual(seen, [["extra"]])


class TestHelpAndDkGuard(unittest.TestCase):
    def test_top_level_help_and_h_exit_zero(self):
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                rc, out, err = _run_main([flag])
                self.assertEqual(rc, 0)
                self.assertTrue(out.startswith("usage: gmk.py <command> ...\n"))
                self.assertEqual(err, "")

    def test_dk_help_at_argv1_prints_usage_without_calling_dk(self):
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                seen = []
                rc, out, _err = _run_main(["dk", flag], **{"dk.cmd_dk": seen.append})
                self.assertEqual(rc, 0)
                self.assertTrue(out.startswith("usage: gmk.py dk ...\n"))
                self.assertEqual(seen, [])

    def test_dk_subcommand_help_passes_through_to_cmd_dk(self):
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                seen = []
                rc, _out, _err = _run_main(["dk", "fr", flag], **{"dk.cmd_dk": seen.append})
                self.assertIsNone(rc)
                self.assertEqual(seen, [["fr", flag]])

    def test_non_dk_command_help_anywhere_in_argv_intercepted(self):
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                seen = []
                rc, out, _err = _run_main(
                    ["version", "arg", flag], **{"admin.cmd_version": seen.append}
                )
                self.assertEqual(rc, 0)
                self.assertTrue(out.startswith("usage: gmk.py version ...\n"))
                self.assertEqual(seen, [])


class TestDispatchAndErrors(unittest.TestCase):
    def test_no_args_prints_doc_and_exits_2(self):
        rc, out, err = _run_main([])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("gmk.py check", err)

    def test_unknown_command_prints_doc_and_exits_2(self):
        rc, out, err = _run_main(["does-not-exist"])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("gmk.py check", err)

    def test_removed_command_exits_2_with_reason(self):
        cmd_name = next(iter(gmk_core.REMOVED))
        rc, _out, err = _run_main([cmd_name])
        self.assertEqual(rc, 2)
        self.assertIn(f"FAIL `{cmd_name}` was removed from the kit:", err)

    def test_extra_command_prints_moved_and_exits_2(self):
        cmd_name, script = next(iter(gmk_core.EXTRA.items()))
        rc, out, _err = _run_main([cmd_name])
        self.assertEqual(rc, 2)
        self.assertIn(f"moved: python3 kit/tools/extra/{script} {cmd_name}", out)

    def test_valid_command_dispatches_remaining_args(self):
        seen = []
        rc, _out, _err = _run_main(["version", "a", "b"], **{"admin.cmd_version": seen.append})
        self.assertIsNone(rc)
        self.assertEqual(seen, [["a", "b"]])

    def test_audit_diff_prints_cmd_and_netlist_sha_header(self):
        seen = []
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "demo.net"
            net.write_text("R1 in out 1k\n", encoding="utf-8")
            expected_sha = gmk_core.sha(str(net), 8)
            rc, out, _err = _run_main(
                ["audit-diff", str(net)], **{"audit.cmd_audit_diff": seen.append}
            )
        self.assertIsNone(rc)
        self.assertEqual(seen, [[str(net)]])
        self.assertIn("# cmd: python3 -I ", out)
        self.assertIn(f"# netlist {net} sha256 {expected_sha}", out)

    def test_timeout_expired_prints_fail_and_exits_tool_error(self):
        def _boom(_args):
            raise subprocess.TimeoutExpired(cmd="ngspice", timeout=5)

        rc, _out, err = _run_main(["version"], **{"admin.cmd_version": _boom})
        self.assertEqual(rc, gmk_core.EXIT_TOOL_ERROR)
        self.assertIn("FAIL timeout after 5s", err)

    def test_timeout_expired_none_timeout_prints_question_mark(self):
        def _boom(_args):
            raise subprocess.TimeoutExpired(cmd="ngspice", timeout=None)

        rc, _out, err = _run_main(["version"], **{"admin.cmd_version": _boom})
        self.assertEqual(rc, gmk_core.EXIT_TOOL_ERROR)
        self.assertIn("FAIL timeout after ?s", err)

    def test_file_not_found_prints_fail_and_exits_tool_error(self):
        def _boom(_args):
            raise FileNotFoundError("ngspice")

        rc, _out, err = _run_main(["version"], **{"admin.cmd_version": _boom})
        self.assertEqual(rc, gmk_core.EXIT_TOOL_ERROR)
        self.assertIn("FAIL tool not found:", err)

    def test_missing_numpy_or_scipy_prints_hint_and_exits_tool_error(self):
        for name, base in (
            ("numpy", "numpy"),
            ("numpy.linalg", "numpy"),
            ("scipy", "scipy"),
            ("scipy.signal", "scipy"),
        ):
            with self.subTest(name=name):
                def _boom(_args, _n=name):
                    raise ModuleNotFoundError(f"No module named '{_n}'", name=_n)

                rc, _out, err = _run_main(["version"], **{"admin.cmd_version": _boom})
                self.assertEqual(rc, gmk_core.EXIT_TOOL_ERROR)
                self.assertIn(f"FAIL {base} is not installed for this Python:", err)
                self.assertIn(f"pip install {base}", err)

    def test_missing_other_module_reraises_mutant_kill_gmk_166(self):
        """Mutant kill for gmk.py:166: non-numpy/scipy ModuleNotFoundError MUST re-raise."""
        for name in ("foo_missing_mod", "foo_missing_mod.sub", None):
            with self.subTest(name=name):
                def _boom(_args, _n=name):
                    raise ModuleNotFoundError(f"No module named '{_n}'", name=_n)

                with self.assertRaises(ModuleNotFoundError) as ctx:
                    _run_main(["version"], **{"admin.cmd_version": _boom})
                self.assertEqual(ctx.exception.name, name)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
