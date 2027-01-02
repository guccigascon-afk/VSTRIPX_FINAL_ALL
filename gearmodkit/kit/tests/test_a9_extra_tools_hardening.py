#!/usr/bin/env python3
"""TDD hardening tests for A9-EXTRA-TOOLS (stdlib unittest only).

Covers:
  - A9.E1 bridge_suite.py: --null forwarding, CLI validation (rc=2),
    TimeoutExpired/OSError handling + tempdir cleanup.
  - A9.E2 daw_torture.py: readings() ignores non-numeric 2-token lines,
    judge() fails closed on missing/NaN/<1 modes, torture() catches OSError.
  - A9.E3 wrapper_check.py: torture() clean=False fails closed even without
    'FAIL' text, OSError during build/callback_rt fails closed with rc=1.
  - A9.E4 audit_mutate.py: trailing --board/--gnd exits cleanly via SystemExit,
    try/finally tempdir cleanup on mid-run exception, single-component M12
    mutation replaces ',1' -> ',1.5'.
Usage: python3 -I test_a9_extra_tools_hardening.py [path/to/gmk.py]
"""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
GMK = (
    os.path.abspath(sys.argv[1])
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-")
    else os.path.join(HERE, "..", "tools", "gmk.py")
)
TOOLS_DIR = os.path.dirname(GMK)
EXTRA_DIR = os.path.join(TOOLS_DIR, "extra")
for _p in (TOOLS_DIR, EXTRA_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_mutate  # noqa: E402
import bridge_suite  # noqa: E402
import daw_torture  # noqa: E402
import gmk.core as gmk_core  # noqa: E402
from gmk import admin as gmk_admin  # noqa: E402
from gmk.gate import validators as gmk_validators  # noqa: E402
from gmk.gate import wrapper_gate as gmk_wrapper_gate  # noqa: E402
import wrapper_check  # noqa: E402


def _res(rc=0, stdout="", stderr=""):
    return types.SimpleNamespace(returncode=rc, stdout=stdout, stderr=stderr)


def _make_fake_base(root_dir):
    base = Path(root_dir) / "fake_vdl_base"
    (base / "source").mkdir(parents=True, exist_ok=True)
    (base / "run.py").write_text("# stub\n", encoding="utf-8")
    (base / "source" / "DspCore.h").write_text("// stub\n", encoding="utf-8")
    return str(base)


class _ReconfigIO(io.StringIO):
    def reconfigure(self, *args, **kwargs):
        pass


def _make_wrapper_fixture(root: Path):
    dsp = root / "dsp"
    dsp.mkdir(parents=True, exist_ok=True)
    (dsp / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.20)\n", encoding="utf-8")
    harness_kit = root / "kit" / "harness_stub.cpp"
    harness_kit.parent.mkdir(parents=True, exist_ok=True)
    harness_kit.write_text("// harness\n", encoding="utf-8")
    harness_dsp = dsp / "tests" / "harness_stub.cpp"
    harness_dsp.parent.mkdir(parents=True, exist_ok=True)
    harness_dsp.write_text("// harness\n", encoding="utf-8")
    src_file = dsp / "source" / "Engine.cpp"
    src_file.parent.mkdir(parents=True, exist_ok=True)
    src_file.write_text("// engine\n", encoding="utf-8")
    build = dsp / "build" / "plugin"
    exe = build / "Release" / "callback_rt"
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    exe.chmod(0o755)
    vst = build / "P_artefacts" / "Release" / "VST3" / "P0.vst3"
    vst.mkdir(parents=True, exist_ok=True)
    juce = root / "JUCE"
    (juce / "modules" / "juce_core").mkdir(parents=True, exist_ok=True)
    proj = root / "project"
    proj.mkdir(parents=True, exist_ok=True)
    return {"dsp": dsp, "proj": proj, "juce": juce, "harness_kit": harness_kit}


class TestA9E1BridgeSuite(unittest.TestCase):
    def test_null_threshold_forwarded_to_audit4b(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)
            seen = []

            def fake_run(cmd, **k):
                seen.append(cmd)
                if "audit-4b" in cmd:
                    return _res(0, "Null (B-A re A rms) -90.0 dB\n")
                if os.path.basename(cmd[0]) == "cpu":
                    return _res(0, "1.23\n")
                return _res(0)

            buf = io.StringIO()
            with mock.patch.object(bridge_suite, "BASE", base), \
                 mock.patch.object(bridge_suite, "run", side_effect=fake_run), \
                 mock.patch.object(bridge_suite, "cpp_build", return_value=(0, "")), \
                 mock.patch.object(bridge_suite.shutil, "which", return_value="/usr/bin/g++"), \
                 mock.patch.object(bridge_suite.os, "name", "posix"), \
                 contextlib.redirect_stdout(buf):
                rc = bridge_suite.main(["--only", "ce_bjt", "--null", "-80"])

        self.assertEqual(rc, 0)
        audit_calls = [c for c in seen if "audit-4b" in c]
        self.assertEqual(len(audit_calls), 2)
        for c in audit_calls:
            self.assertEqual(c[c.index("--null") + 1], "-80")

    def test_invalid_cli_flags_return_2(self):
        cases = [
            ["--null", "nan"],
            ["--null", "inf"],
            ["--null"],
            ["--only"],
            ["--os"],
            ["--keep"],
            ["--only", "bogus"],
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                buf_out = io.StringIO()
                buf_err = io.StringIO()
                with mock.patch.object(bridge_suite, "run", return_value=_res(1, "", "mocked")), \
                     mock.patch.object(bridge_suite.shutil, "which", return_value=None), \
                     contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
                    rc = bridge_suite.main(argv)
                self.assertEqual(rc, 2, f"argv={argv} got rc={rc}")

    def test_timeout_and_oserror_fail_closed_and_clean_tempdir(self):
        for exc in (subprocess.TimeoutExpired(["dk"], 1), OSError("boom")):
            with self.subTest(exc=type(exc).__name__):
                with tempfile.TemporaryDirectory() as td:
                    base = _make_fake_base(td)
                    created_dirs = []
                    orig_mkdtemp = tempfile.mkdtemp

                    def track_mkdtemp(*args, **kwargs):
                        d = orig_mkdtemp(*args, **kwargs)
                        created_dirs.append(d)
                        return d

                    def fake_run(cmd, **k):
                        raise exc

                    buf = io.StringIO()
                    with mock.patch.object(bridge_suite, "BASE", base), \
                         mock.patch.object(bridge_suite, "run", side_effect=fake_run), \
                         mock.patch.object(bridge_suite.tempfile, "mkdtemp", side_effect=track_mkdtemp), \
                         mock.patch.object(bridge_suite.shutil, "which", return_value="/usr/bin/g++"), \
                         mock.patch.object(bridge_suite.os, "name", "posix"), \
                         contextlib.redirect_stdout(buf):
                        rc = bridge_suite.main(["--only", "ce_bjt"])

                self.assertEqual(rc, 1)
                self.assertIn("bridge_suite: FAIL", buf.getvalue())
                self.assertIn("1 problems", buf.getvalue())
                self.assertEqual(len(created_dirs), 1)
                self.assertFalse(os.path.exists(created_dirs[0]))


class TestA9E2DawTorture(unittest.TestCase):
    def test_readings_ignores_non_numeric_two_token_line(self):
        m = daw_torture.readings("Warning: foo\nend 1\nfinite 1\nmodes 2\n")
        self.assertEqual(m, {"end": 1.0, "finite": 1.0, "modes": 2.0})

    def test_judge_fails_closed_on_missing_nan_or_zero_modes(self):
        base = (
            "cut 0\nfinite 1\ntop 2.5\nfails 0\nprepare 0\nreset 0\n"
            "rest 1e-5\nclick 1e-9\nknobs 1e-7\nfails_end 0\nend 1\n"
        )
        for extra in ("", "modes nan\n", "modes 0\n", "modes -1\n"):
            with self.subTest(extra=extra.strip() or "<missing>"):
                errs = daw_torture.judge(base + extra)
                self.assertTrue(errs, f"expected failure for {extra!r}")

    def test_torture_fails_closed_on_oserror(self):
        with tempfile.TemporaryDirectory() as td:
            dsp = Path(td) / "dsp"
            (dsp / "source").mkdir(parents=True)
            with mock.patch.object(gmk_core, "build_cpp", return_value=(0, "", None)), \
                 mock.patch.object(daw_torture.subprocess, "run", side_effect=OSError("exec failed")):
                clean, text = daw_torture.torture(str(dsp), sessions=1)
        self.assertFalse(clean)
        self.assertIn("FAIL", text)


class TestA9E3WrapperCheck(unittest.TestCase):
    def test_torture_false_without_fail_text_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            fx = _make_wrapper_fixture(Path(td))
            stdout, stderr = _ReconfigIO(), _ReconfigIO()
            with mock.patch.object(sys, "stdout", stdout), \
                 mock.patch.object(sys, "stderr", stderr), \
                 mock.patch.object(gmk_wrapper_gate, "HARNESS", [str(fx["harness_kit"])]), \
                 mock.patch.object(gmk_wrapper_gate, "_validate_wrapper", return_value=[]), \
                 mock.patch.object(gmk_wrapper_gate, "harness_sha", return_value="b" * 64), \
                 mock.patch.object(gmk_validators, "vst3_sha", return_value="a" * 64), \
                 mock.patch.object(gmk_core, "dsp_stamp_line", return_value="# stamp ok"), \
                 mock.patch.object(gmk_admin, "find_juce", return_value=None), \
                 mock.patch.object(daw_torture, "torture", return_value=(False, "# daw_torture sha256 deadbeef\nDAW TORTURE: bad")), \
                 mock.patch.object(wrapper_check.shutil, "which", return_value="/usr/bin/cmake"), \
                 mock.patch.object(gmk_core, "effective_timeout", return_value=60.0), \
                 mock.patch.object(wrapper_check.subprocess, "run", return_value=subprocess.CompletedProcess(["cmd"], 0, "cb ok\n", "")):
                rc = wrapper_check.main([str(fx["dsp"]), "--root", str(fx["proj"]), "--no-build"])
        self.assertEqual(rc, 1)
        self.assertIn("=> FAIL", stdout.getvalue())

    def test_oserror_during_build_or_callback_rt_fails_closed(self):
        for extra_args in (["--juce"], ["--no-build"]):
            with self.subTest(mode=extra_args[0]):
                with tempfile.TemporaryDirectory() as td:
                    fx = _make_wrapper_fixture(Path(td))
                    argv = [str(fx["dsp"]), "--root", str(fx["proj"])]
                    if extra_args[0] == "--juce":
                        argv += ["--juce", str(fx["juce"])]
                    else:
                        argv += ["--no-build"]
                    stdout, stderr = _ReconfigIO(), _ReconfigIO()
                    with mock.patch.object(sys, "stdout", stdout), \
                         mock.patch.object(sys, "stderr", stderr), \
                         mock.patch.object(gmk_wrapper_gate, "HARNESS", [str(fx["harness_kit"])]), \
                         mock.patch.object(gmk_admin, "find_juce", return_value=None), \
                         mock.patch.object(wrapper_check.shutil, "which", return_value="/usr/bin/cmake"), \
                         mock.patch.object(gmk_core, "effective_timeout", return_value=60.0), \
                         mock.patch.object(wrapper_check.subprocess, "run", side_effect=OSError("no such binary")):
                        rc = wrapper_check.main(argv)
                self.assertEqual(rc, 1)
                self.assertIn("FAIL", stdout.getvalue())
                self.assertIn("=> FAIL", stdout.getvalue())


class TestA9E4AuditMutate(unittest.TestCase):
    def test_trailing_board_or_gnd_exits_with_system_exit(self):
        for flag in ("--board", "--gnd"):
            with self.subTest(flag=flag):
                with self.assertRaises(SystemExit) as cm:
                    audit_mutate.cmd_audit_mutate(["x.net", flag])
                self.assertIn("audit-mutate", str(cm.exception))

    def test_tempdir_cleaned_up_on_mid_run_exception(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "one.net"
            net.write_text(".section T 1\nR1 R 10k 1=IN 2=0V\n", encoding="utf-8")
            created_dirs = []
            orig_mkdtemp = tempfile.mkdtemp

            def track_mkdtemp(*args, **kwargs):
                d = orig_mkdtemp(*args, **kwargs)
                created_dirs.append(d)
                return d

            def boom(cmd, default_timeout=60.0, **kwargs):
                raise RuntimeError("mid-run explosion")

            with mock.patch.object(tempfile, "mkdtemp", side_effect=track_mkdtemp), \
                 mock.patch.object(gmk_core, "run_cmd", side_effect=boom):
                with self.assertRaises(RuntimeError):
                    audit_mutate.cmd_audit_mutate([str(net)])

            self.assertEqual(len(created_dirs), 1)
            self.assertFalse(os.path.exists(created_dirs[0]))

    def test_single_component_m12_mutates_qty(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "single.net"
            net.write_text(".section T 1\nR1 R 10k 1=IN 2=0V\n", encoding="utf-8")
            snaps = {}

            def fake_run_cmd(cmd, default_timeout=60.0, **kwargs):
                for tok in cmd:
                    if os.path.basename(tok) == "m12.csv" and os.path.isfile(tok):
                        snaps["m12.csv"] = Path(tok).read_text(encoding="utf-8")
                return types.SimpleNamespace(returncode=0, stdout="PASS", stderr="")

            buf = io.StringIO()
            with mock.patch.object(gmk_core, "run_cmd", side_effect=fake_run_cmd), \
                 contextlib.redirect_stdout(buf):
                with self.assertRaises(SystemExit):
                    audit_mutate.cmd_audit_mutate([str(net)])

            self.assertIn("m12.csv", snaps)
            self.assertIn(",1.5", snaps["m12.csv"])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
