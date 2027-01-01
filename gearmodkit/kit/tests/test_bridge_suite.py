#!/usr/bin/env python3
"""Unit tests for gearmodkit/kit/tools/extra/bridge_suite.py (stdlib only).

All subprocess calls, C++ builds, and compiler lookups are mocked so the suite
runs deterministically in <1s without ngspice, g++, or VDL base builds.
Usage: python3 test_bridge_suite.py [path/to/gmk.py]
"""
import contextlib
import io
import os
from pathlib import Path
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
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
if EXTRA_DIR not in sys.path:
    sys.path.insert(0, EXTRA_DIR)

import gmk.core as gmk_core
import bridge_suite as B


def _res(rc=0, stdout="", stderr=""):
    return types.SimpleNamespace(returncode=rc, stdout=stdout, stderr=stderr)


def _make_fake_base(root_dir):
    base = Path(root_dir) / "fake_vdl_base"
    (base / "source").mkdir(parents=True)
    (base / "run.py").write_text("# stub\n", encoding="utf-8")
    (base / "source" / "DspCore.h").write_text("// stub\n", encoding="utf-8")
    return str(base)


def _run_main(argv, fake_run, base_dir, *, which=lambda _: "/usr/bin/g++",
              os_name="posix", cpp_build_ret=(0, ""), install_hint_ret="INSTALL_HINT_MOCK"):
    buf = io.StringIO()
    with mock.patch.object(B, "BASE", base_dir), \
         mock.patch.object(B, "run", side_effect=fake_run), \
         mock.patch.object(B, "cpp_build", return_value=cpp_build_ret) as m_cpp, \
         mock.patch.object(B.shutil, "which", side_effect=which), \
         mock.patch.object(B.os, "name", os_name), \
         mock.patch.object(gmk_core, "install_hint", return_value=install_hint_ret) as m_hint, \
         contextlib.redirect_stdout(buf):
        rc = B.main(argv)
    return rc, buf.getvalue(), m_cpp, m_hint


class TestSuiteConstants(unittest.TestCase):
    def test_suite_contains_all_five_reference_circuits(self):
        expected = {"ce_bjt", "jfet_cs", "xfmr_amp", "opto_comp", "triode_12ax7"}
        self.assertEqual(set(B.SUITE.keys()), expected)
        for name, spec in B.SUITE.items():
            self.assertEqual(len(spec), 6, name)
            in_n, out_n, set_arg, levs, freqs, vfs = spec
            self.assertTrue(in_n and out_n)
            self.assertIsInstance(set_arg, str)
            self.assertTrue(levs and freqs)
            self.assertGreater(float(vfs), 0.0)

    def test_triode_has_pot_set_arg(self):
        self.assertEqual(B.SUITE["triode_12ax7"][2], "P1=0.5")
        self.assertEqual(B.SUITE["ce_bjt"][2], "")

    def test_cpu_benchmark_snippet_contains_engine_calls(self):
        self.assertIn("vdl_comp::Engine", B.CPU)
        self.assertIn("e.prepare(48000)", B.CPU)
        self.assertIn("%.2f", B.CPU)


class TestHelpers(unittest.TestCase):
    def test_cpp_build_delegates_to_core_build_cpp(self):
        with mock.patch.object(gmk_core, "build_cpp", return_value=(0, "ok-log", "/out/bin")) as m_build:
            rc, log = B.cpp_build("/tmp/cpu.cpp", "/tmp/cpu", "/tmp/inc")
        self.assertEqual((rc, log), (0, "ok-log"))
        m_build.assert_called_once_with("/tmp/cpu.cpp", "/tmp/cpu", include=["/tmp/inc"], opt="-O3")

    def test_cpp_build_propagates_failure_and_none(self):
        with mock.patch.object(gmk_core, "build_cpp", return_value=(None, "no compiler", None)):
            self.assertEqual(B.cpp_build("a.cpp", "a", "inc"), (None, "no compiler"))

    def test_run_uses_default_timeout_and_utf8_replace(self):
        with mock.patch.object(B.subprocess, "run", return_value=_res(0, "hi", "")) as m_sub:
            res = B.run(["echo", "hi"])
        self.assertEqual(res.stdout, "hi")
        kwargs = m_sub.call_args.kwargs
        self.assertEqual(kwargs["timeout"], 1800)
        self.assertTrue(kwargs["capture_output"])
        self.assertTrue(kwargs["text"])
        self.assertEqual(kwargs["encoding"], "utf-8")
        self.assertEqual(kwargs["errors"], "replace")

    def test_run_allows_timeout_override(self):
        with mock.patch.object(B.subprocess, "run", return_value=_res(0, "", "")) as m_sub:
            B.run(["echo"], timeout=900, cwd="/tmp")
        kwargs = m_sub.call_args.kwargs
        self.assertEqual(kwargs["timeout"], 900)
        self.assertEqual(kwargs["cwd"], "/tmp")


class TestMainCompilerCheck(unittest.TestCase):
    def test_missing_gpp_and_clangpp_on_posix_returns_1_with_install_hint(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)
            calls = []
            rc, out, _, m_hint = _run_main(
                ["--only", "ce_bjt"],
                lambda cmd, **k: (calls.append(cmd), _res(0))[1],
                base,
                which=lambda _: None,
                os_name="posix",
                install_hint_ret="apt install g++",
            )
        self.assertEqual(rc, 1)
        self.assertEqual(calls, [])
        m_hint.assert_called_once_with("g++")
        self.assertIn("FAIL bridge_suite: no C++ compiler", out)
        self.assertIn("apt install g++", out)

    def test_clangpp_alone_passes_compiler_check(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)
            null_out = "Null (B-A re A rms) -91.5 dB\n"

            def fake_run(cmd, **k):
                if "audit-4b" in cmd:
                    return _res(0, null_out)
                if os.path.basename(cmd[0]) == "cpu":
                    return _res(0, "2.34\n")
                return _res(0)

            rc, out, _, m_hint = _run_main(
                ["--only", "ce_bjt"],
                fake_run,
                base,
                which=lambda tool: "/usr/bin/clang++" if tool == "clang++" else None,
                os_name="posix",
            )
        self.assertEqual(rc, 0)
        m_hint.assert_not_called()
        self.assertIn("bridge_suite: PASS (1 circuits, 0 problems)", out)

    def test_windows_skips_posix_compiler_which_check(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)
            null_out = "Null (B-A re A rms) -88.0 dB\n"

            def fake_run(cmd, **k):
                if "audit-4b" in cmd:
                    return _res(0, null_out)
                if os.path.basename(cmd[0]) == "cpu":
                    return _res(0, "1.11\n")
                return _res(0)

            rc, out, _, _ = _run_main(
                ["--only", "ce_bjt"],
                fake_run,
                base,
                which=lambda _: None,
                os_name="nt",
            )
        self.assertEqual(rc, 0)
        self.assertIn("bridge_suite: PASS", out)


class TestMainWorkflow(unittest.TestCase):
    def test_pass_path_extracts_worst_null_and_cpu_and_flags(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)
            seen = []

            def fake_run(cmd, **k):
                seen.append((cmd, k))
                if "audit-4b" in cmd:
                    freq = cmd[cmd.index("--f") + 1]
                    if freq == "1000":
                        return _res(0, "hdr\nNull (B-A re A rms)   -95.2 dB\nNull (B-A re A rms) -82.4 dB\n")
                    return _res(0, "Null (B-A re A rms) -74.5 dB\n")
                if os.path.basename(cmd[0]) == "cpu":
                    return _res(0, "  3.45  \n")
                return _res(0)

            rc, out, m_cpp, _ = _run_main(
                ["--only", "triode_12ax7", "--os", "4", "--null", "-55"],
                fake_run,
                base,
                cpp_build_ret=(0, ""),
            )

        self.assertEqual(rc, 0)
        self.assertEqual(m_cpp.call_count, 1)
        bridge_cmd = next(c for c, _ in seen if "bridge" in c)
        self.assertIn("--os", bridge_cmd)
        self.assertEqual(bridge_cmd[bridge_cmd.index("--os") + 1], "4")
        self.assertEqual(bridge_cmd[bridge_cmd.index("--vfs-out") + 1], "40")
        self.assertEqual(bridge_cmd[bridge_cmd.index("--set") + 1], "P1=0.5")

        audit_calls = [(c, k) for c, k in seen if "audit-4b" in c]
        self.assertEqual(len(audit_calls), 2)
        for c, k in audit_calls:
            self.assertEqual(k.get("timeout"), 900)
            self.assertEqual(c[c.index("--null") + 1], "-55")

        self.assertIn("worst null   -74.5 dB (limit -55)", out)
        self.assertIn("1000:ok 5000:ok", out)
        self.assertIn("CPU stereo 48k 3.45 % of one core, 4x", out)
        self.assertIn("bridge_suite: PASS (1 circuits, 0 problems)", out)

    def test_dk_bridge_nonzero_skips_runcheck_audit_and_cpu(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)
            seen = []

            def fake_run(cmd, **k):
                seen.append(cmd)
                return _res(2, stdout="BRIDGE_STDOUT", stderr="BRIDGE_STDERR")

            rc, out, m_cpp, _ = _run_main(["--only", "ce_bjt"], fake_run, base)

        self.assertEqual(rc, 1)
        self.assertEqual(len(seen), 1)
        self.assertIn("bridge", seen[0])
        self.assertFalse(any("run.py" in str(c) for c in seen))
        self.assertFalse(any("audit-4b" in c for c in seen))
        m_cpp.assert_not_called()
        self.assertIn("bridge FAIL | run.py check FAIL", out)
        self.assertIn("BRIDGE_STDERRBRIDGE_STDOUT", out)
        self.assertIn("CPU stereo 48k - %", out)
        self.assertIn("bridge_suite: FAIL (1 circuits, 1 problems)", out)

    def test_run_py_check_nonzero_skips_audit_and_cpu(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)
            seen = []

            def fake_run(cmd, **k):
                seen.append(cmd)
                if len(cmd) >= 2 and str(cmd[1]).endswith("run.py"):
                    return _res(1, stderr="check failed")
                return _res(0)

            rc, out, m_cpp, _ = _run_main(["--only", "jfet_cs"], fake_run, base)

        self.assertEqual(rc, 1)
        self.assertEqual(len(seen), 2)
        self.assertFalse(any("audit-4b" in c for c in seen))
        m_cpp.assert_not_called()
        self.assertIn("bridge ok | run.py check FAIL", out)
        self.assertIn("bridge_suite: FAIL (1 circuits, 1 problems)", out)

    def test_audit4b_empty_stdout_rc0_reports_no_data_and_fails(self):
        """Mutant guard for bridge_suite.py:49 (`if not nulls: ... bad += 1; continue`)."""
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)

            def fake_run(cmd, **k):
                if "audit-4b" in cmd:
                    return _res(0, stdout="")
                if os.path.basename(cmd[0]) == "cpu":
                    return _res(0, stdout="1.00\n")
                return _res(0)

            rc, out, _, _ = _run_main(["--only", "ce_bjt"], fake_run, base)

        self.assertEqual(rc, 1, "audit-4b with rc=0 and no Null line MUST fail")
        self.assertIn("1000:NO-DATA 5000:NO-DATA", out)
        self.assertIn("bridge_suite: FAIL (1 circuits, 2 problems)", out)

    def test_audit4b_missing_null_line_on_one_freq_only(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)

            def fake_run(cmd, **k):
                if "audit-4b" in cmd:
                    if cmd[cmd.index("--f") + 1] == "1000":
                        return _res(0, stdout="Null (B-A re A rms) -90.0 dB\n")
                    return _res(0, stdout="unrelated output without null line\n")
                if os.path.basename(cmd[0]) == "cpu":
                    return _res(0, stdout="0.50\n")
                return _res(0)

            rc, out, _, _ = _run_main(["--only", "ce_bjt"], fake_run, base)

        self.assertEqual(rc, 1)
        self.assertIn("1000:ok 5000:NO-DATA", out)
        self.assertIn("worst null   -90.0 dB", out)
        self.assertIn("bridge_suite: FAIL (1 circuits, 1 problems)", out)

    def test_audit4b_nonzero_with_null_line_marks_fail(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)

            def fake_run(cmd, **k):
                if "audit-4b" in cmd:
                    freq = cmd[cmd.index("--f") + 1]
                    if freq == "5000":
                        return _res(1, stdout="Null (B-A re A rms) -42.5 dB\n")
                    return _res(0, stdout="Null (B-A re A rms) -80.0 dB\n")
                if os.path.basename(cmd[0]) == "cpu":
                    return _res(0, stdout="1.20\n")
                return _res(0)

            rc, out, _, _ = _run_main(["--only", "opto_comp"], fake_run, base)

        self.assertEqual(rc, 1)
        self.assertIn("1000:ok 5000:FAIL", out)
        self.assertIn("worst null   -42.5 dB", out)
        self.assertIn("bridge_suite: FAIL (1 circuits, 1 problems)", out)

    def test_cpu_build_failure_leaves_cpu_dash(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)
            seen = []

            def fake_run(cmd, **k):
                seen.append(cmd)
                if "audit-4b" in cmd:
                    return _res(0, stdout="Null (B-A re A rms) -99.0 dB\n")
                return _res(0)

            rc, out, m_cpp, _ = _run_main(
                ["--only", "ce_bjt"],
                fake_run,
                base,
                cpp_build_ret=(1, "compile error"),
            )

        self.assertEqual(rc, 0)
        self.assertEqual(m_cpp.call_count, 1)
        self.assertFalse(any(os.path.basename(c[0]) == "cpu" for c in seen))
        self.assertIn("CPU stereo 48k - %", out)

    def test_keep_flag_copies_temp_dir_and_multiple_only_circuits(self):
        with tempfile.TemporaryDirectory() as td:
            base = _make_fake_base(td)
            keep_dir = Path(td) / "kept"

            def fake_run(cmd, **k):
                if "audit-4b" in cmd:
                    return _res(0, stdout="Null (B-A re A rms) -85.0 dB\n")
                if os.path.basename(cmd[0]) == "cpu":
                    return _res(0, stdout="2.00\n")
                return _res(0)

            rc, out, _, _ = _run_main(
                ["--only", "ce_bjt,xfmr_amp", "--keep", str(keep_dir)],
                fake_run,
                base,
            )

            self.assertEqual(rc, 0)
            self.assertIn("bridge_suite: PASS (2 circuits, 0 problems)", out)
            for name in ("ce_bjt", "xfmr_amp"):
                self.assertTrue((keep_dir / name / "cpu.cpp").is_file())
                self.assertTrue((keep_dir / name / "dsp" / "run.py").is_file())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
