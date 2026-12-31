"""Stdlib unit tests for kit/tools/extra/wrapper_check.py."""

import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from extra import wrapper_check
import daw_torture
from gmk import admin as gmk_admin
from gmk import core as gmk_core
from gmk.gate import validators as gmk_validators
from gmk.gate import wrapper_gate as gmk_wrapper_gate


class _ReconfigIO(io.StringIO):
    def __init__(self) -> None:
        super().__init__()
        self.reconf: list[tuple[tuple, dict]] = []

    def reconfigure(self, *args, **kwargs) -> None:
        self.reconf.append((args, kwargs))


def _utime(path: Path, ts: float) -> None:
    os.utime(path, (ts, ts))


def _make_dsp_fixture(
    root: Path,
    *,
    with_harness: bool = True,
    with_exe: bool = True,
    with_vst: int = 1,
    with_source: bool = True,
    with_cmake_cache: str | None = None,
    with_juce: bool = True,
    harness_name: str = "harness_stub.cpp",
    harness_text: str = "// harness\n",
) -> dict[str, Path]:
    dsp = root / "dsp"
    dsp.mkdir(parents=True, exist_ok=True)
    cmake_lists = dsp / "CMakeLists.txt"
    cmake_lists.write_text("cmake_minimum_required(VERSION 3.20)\n", encoding="utf-8")

    harness_kit = root / "kit" / harness_name
    harness_kit.parent.mkdir(parents=True, exist_ok=True)
    harness_kit.write_text(harness_text, encoding="utf-8")

    harness_dsp = dsp / "tests" / harness_name
    if with_harness:
        harness_dsp.parent.mkdir(parents=True, exist_ok=True)
        harness_dsp.write_text(harness_text, encoding="utf-8")

    src_file = dsp / "source" / "sub" / "Engine.cpp"
    if with_source:
        src_file.parent.mkdir(parents=True, exist_ok=True)
        src_file.write_text("// engine\n", encoding="utf-8")

    build = dsp / "build" / "plugin"
    build.mkdir(parents=True, exist_ok=True)
    if with_cmake_cache is not None:
        (build / "CMakeCache.txt").write_text(with_cmake_cache, encoding="utf-8")

    exe = build / "Release" / "callback_rt"
    if with_exe:
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        exe.chmod(0o755)

    for idx in range(with_vst):
        vst = build / "P_artefacts" / "Release" / "VST3" / f"P{idx}.vst3"
        vst.mkdir(parents=True, exist_ok=True)
        # Nested .vst3 dir inside a bundle must be ignored by wrapper_check.
        (vst / "Contents" / "nested.vst3").mkdir(parents=True, exist_ok=True)

    juce = root / "JUCE"
    if with_juce:
        (juce / "modules" / "juce_core").mkdir(parents=True, exist_ok=True)

    proj = root / "project"
    proj.mkdir(parents=True, exist_ok=True)

    return {
        "dsp": dsp,
        "proj": proj,
        "build": build,
        "cmake_lists": cmake_lists,
        "harness_kit": harness_kit,
        "harness_dsp": harness_dsp,
        "src_file": src_file,
        "exe": exe,
        "juce": juce,
    }


def _run_main(
    argv: list[str],
    *,
    harness: list[str],
    val_errs: list[str] | None = None,
    torture_ret: tuple[bool, str] = (True, "torture ok"),
    which_cmake: str | None = "/usr/bin/cmake",
    find_juce_ret: str | None = None,
    timeout_val: float | Exception = 3600.0,
    run_side_effect=None,
    run_return=None,
    vst_sha: str = "a" * 64,
    h_sha: str = "b" * 64,
) -> tuple[int, str, str, _ReconfigIO, _ReconfigIO, mock.Mock]:
    stdout, stderr = _ReconfigIO(), _ReconfigIO()
    run_kwargs = {}
    if run_side_effect is not None:
        run_kwargs["side_effect"] = run_side_effect
    else:
        run_kwargs["return_value"] = (
            run_return
            if run_return is not None
            else subprocess.CompletedProcess(["cmd"], 0, "cb ok\n", "")
        )
    if isinstance(timeout_val, Exception):
        eff_patch = mock.patch.object(gmk_core, "effective_timeout", side_effect=timeout_val)
    else:
        eff_patch = mock.patch.object(gmk_core, "effective_timeout", return_value=timeout_val)

    with mock.patch.object(sys, "stdout", stdout), mock.patch.object(
        sys, "stderr", stderr
    ), mock.patch.object(gmk_wrapper_gate, "HARNESS", harness), mock.patch.object(
        gmk_wrapper_gate, "_validate_wrapper", return_value=val_errs or []
    ), mock.patch.object(
        gmk_wrapper_gate, "harness_sha", return_value=h_sha
    ), mock.patch.object(
        gmk_validators, "vst3_sha", return_value=vst_sha
    ), mock.patch.object(
        gmk_core, "dsp_stamp_line", return_value="# stamp ok"
    ), mock.patch.object(
        gmk_admin, "find_juce", return_value=find_juce_ret
    ), mock.patch.object(
        daw_torture, "torture", return_value=torture_ret
    ), mock.patch.object(
        wrapper_check.shutil, "which", return_value=which_cmake
    ), eff_patch, mock.patch.object(
        wrapper_check.subprocess, "run", **run_kwargs
    ) as run_m:
        rc = wrapper_check.main(list(argv))
    return rc, stdout.getvalue(), stderr.getvalue(), stdout, stderr, run_m


class TestUsageAndValidation(unittest.TestCase):
    def test_reconfigures_stdout_and_stderr_utf8_replace(self) -> None:
        rc, _, err, stdout, stderr, _ = _run_main([], harness=[])
        self.assertEqual(rc, 2)
        self.assertIn("Usage:", err)
        self.assertEqual(stdout.reconf, [((), {"encoding": "utf-8", "errors": "replace"})])
        self.assertEqual(stderr.reconf, [((), {"encoding": "utf-8", "errors": "replace"})])

    def test_wrong_arity_and_flag_like_positional_return_2(self) -> None:
        for bad in (["--unknown"], ["a", "b"], ["-x"]):
            with self.subTest(argv=bad):
                rc, _, err, _, _, _ = _run_main(bad, harness=[])
                self.assertEqual(rc, 2)
                self.assertIn("Usage:", err)

    def test_missing_flag_value_returns_2(self) -> None:
        for flag in ("--juce", "--root", "--save", "--decisions"):
            with self.subTest(flag=flag):
                rc, _, err, _, _, _ = _run_main(["dsp_dir", flag], harness=[])
                self.assertEqual(rc, 2)
                self.assertIn("Usage:", err)

    def test_no_build_with_save_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fx = _make_dsp_fixture(Path(td))
            rc, _, err, _, _, run_m = _run_main(
                [str(fx["dsp"]), "--no-build", "--save", str(Path(td) / "out.txt")],
                harness=[str(fx["harness_kit"])],
            )
            self.assertEqual(rc, 2)
            self.assertIn("Usage:", err)
            run_m.assert_not_called()

    def test_missing_cmakelists_or_project_root_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            empty_dsp = root / "empty_dsp"
            empty_dsp.mkdir()
            rc, _, err, _, _, _ = _run_main([str(empty_dsp)], harness=[])
            self.assertEqual(rc, 2)
            self.assertIn("FAIL no CMakeLists.txt", err)

            fx = _make_dsp_fixture(root)
            rc, _, err, _, _, _ = _run_main(
                [str(fx["dsp"]), "--root", str(root / "missing_proj")],
                harness=[str(fx["harness_kit"])],
            )
            self.assertEqual(rc, 2)
            self.assertIn("FAIL no such project:", err)

    def test_effective_timeout_value_error_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fx = _make_dsp_fixture(Path(td))
            rc, _, err, _, _, _ = _run_main(
                [str(fx["dsp"]), "--root", str(fx["proj"])],
                harness=[str(fx["harness_kit"])],
                timeout_val=ValueError("bad timeout"),
            )
            self.assertEqual(rc, 2)
            self.assertIn("bad timeout", err)


class TestHarnessAndPrerequisites(unittest.TestCase):
    def test_harness_missing_or_mismatch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fx = _make_dsp_fixture(Path(td), with_harness=False)
            rc, out, _, _, _, run_m = _run_main(
                [str(fx["dsp"]), "--root", str(fx["proj"])],
                harness=[str(fx["harness_kit"])],
            )
            self.assertEqual(rc, 1)
            self.assertIn("is not the one of this kit", out)
            self.assertTrue(out.rstrip().endswith("=> FAIL"))
            run_m.assert_not_called()

            fx["harness_dsp"].parent.mkdir(parents=True, exist_ok=True)
            fx["harness_dsp"].write_text("// tampered\n", encoding="utf-8")
            rc, out, _, _, _, run_m = _run_main(
                [str(fx["dsp"]), "--root", str(fx["proj"])],
                harness=[str(fx["harness_kit"])],
            )
            self.assertEqual(rc, 1)
            self.assertIn("is not the one of this kit", out)
            run_m.assert_not_called()

    def test_missing_juce_or_cmake_returns_3(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fx = _make_dsp_fixture(Path(td), with_juce=False)
            rc, _, err, _, _, _ = _run_main(
                [str(fx["dsp"]), "--root", str(fx["proj"])],
                harness=[str(fx["harness_kit"])],
                which_cmake="/usr/bin/cmake",
                find_juce_ret=None,
            )
            self.assertEqual(rc, 3)
            self.assertIn("no JUCE source tree (--juce)", err)

            fx2 = _make_dsp_fixture(Path(td) / "b", with_juce=True)
            rc, _, err, _, _, _ = _run_main(
                [str(fx2["dsp"]), "--root", str(fx2["proj"]), "--juce", str(fx2["juce"])],
                harness=[str(fx2["harness_kit"])],
                which_cmake=None,
            )
            self.assertEqual(rc, 3)
            self.assertIn("no cmake on PATH", err)

    def test_juce_resolved_from_cmake_cache(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            juce = root / "cached_juce"
            (juce / "modules" / "juce_core").mkdir(parents=True)
            fx = _make_dsp_fixture(
                root,
                with_juce=False,
                with_cmake_cache=f"VDL_JUCE_DIR:PATH={juce}\n",
            )
            rc, out, _, _, _, run_m = _run_main(
                [str(fx["dsp"]), "--root", str(fx["proj"])],
                harness=[str(fx["harness_kit"])],
            )
            self.assertEqual(rc, 0)
            self.assertTrue(out.endswith("=> PASS\n"))
            cfg_cmd = run_m.call_args_list[0][0][0]
            self.assertIn(f"-DVDL_JUCE_DIR={os.path.abspath(juce)}", cfg_cmd)


class TestBuildAndNoBuildPaths(unittest.TestCase):
    def test_no_build_missing_exe_or_wrong_vst_count_returns_3(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fx_no_exe = _make_dsp_fixture(root / "no_exe", with_exe=False)
            rc, _, err, _, _, run_m = _run_main(
                [str(fx_no_exe["dsp"]), "--root", str(fx_no_exe["proj"]), "--no-build"],
                harness=[str(fx_no_exe["harness_kit"])],
            )
            self.assertEqual(rc, 3)
            self.assertIn("0 callback_rt and 1 .vst3", err)
            run_m.assert_not_called()

            fx_two_vst = _make_dsp_fixture(root / "two_vst", with_vst=2)
            rc, _, err, _, _, run_m = _run_main(
                [str(fx_two_vst["dsp"]), "--root", str(fx_two_vst["proj"]), "--no-build"],
                harness=[str(fx_two_vst["harness_kit"])],
            )
            self.assertEqual(rc, 3)
            self.assertIn("1 callback_rt and 2 .vst3", err)
            run_m.assert_not_called()

    def test_no_build_equal_mtime_proceeds_newer_returns_3(self) -> None:
        """Kills mutant `>` -> `>=` at wrapper_check.py:49."""
        with tempfile.TemporaryDirectory() as td:
            fx = _make_dsp_fixture(Path(td))
            t_eq = 1_700_000_000.0
            for p in (fx["cmake_lists"], fx["harness_dsp"], fx["src_file"], fx["exe"]):
                _utime(p, t_eq)
            # Equal mtime MUST proceed past staleness check and execute callback_rt.
            rc, out, err, _, _, run_m = _run_main(
                [str(fx["dsp"]), "--root", str(fx["proj"]), "--no-build"],
                harness=[str(fx["harness_kit"])],
            )
            self.assertEqual(rc, 0, msg=f"stderr={err!r}")
            self.assertTrue(out.endswith("=> PASS\n"))
            run_m.assert_called_once()

            # Source newer than exe MUST return rc=3 without executing callback_rt.
            _utime(fx["src_file"], t_eq + 1.0)
            rc, _, err, _, _, run_m = _run_main(
                [str(fx["dsp"]), "--root", str(fx["proj"]), "--no-build"],
                harness=[str(fx["harness_kit"])],
            )
            self.assertEqual(rc, 3)
            self.assertIn("a source file is newer than the build", err)
            run_m.assert_not_called()

    def test_build_failure_bad_artifacts_and_timeout_return_1(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fx = _make_dsp_fixture(root / "cfg_fail")
            rc, out, _, _, _, _ = _run_main(
                [str(fx["dsp"]), "--root", str(fx["proj"]), "--juce", str(fx["juce"])],
                harness=[str(fx["harness_kit"])],
                run_return=subprocess.CompletedProcess(["cmake"], 2, "X" * 3500 + "TAIL", ""),
            )
            self.assertEqual(rc, 1)
            self.assertIn("TAIL", out)
            self.assertIn("ended with rc 2", out)
            self.assertTrue(out.endswith("=> FAIL\n"))

            fx2 = _make_dsp_fixture(root / "bad_art", with_vst=0)
            rc, out, _, _, _, _ = _run_main(
                [str(fx2["dsp"]), "--root", str(fx2["proj"]), "--juce", str(fx2["juce"])],
                harness=[str(fx2["harness_kit"])],
            )
            self.assertEqual(rc, 1)
            self.assertIn("the build left 1 callback_rt and 0 .vst3", out)

            fx3 = _make_dsp_fixture(root / "timeout")
            rc, out, _, _, _, _ = _run_main(
                [str(fx3["dsp"]), "--root", str(fx3["proj"]), "--no-build"],
                harness=[str(fx3["harness_kit"])],
                timeout_val=12.0,
                run_side_effect=subprocess.TimeoutExpired(cmd=[str(fx3["exe"])], timeout=12.0),
            )
            self.assertEqual(rc, 1)
            self.assertIn("callback_rt did not finish in 12 s", out)
            self.assertTrue(out.endswith("=> FAIL\n"))

    def test_full_pass_save_and_validator_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fx = _make_dsp_fixture(root)
            save_path = root / "evidence" / "wrapper.txt"
            rc, out, _, _, _, run_m = _run_main(
                [
                    str(fx["dsp"]),
                    "--root",
                    str(fx["proj"]),
                    "--juce",
                    str(fx["juce"]),
                    "--save",
                    str(save_path),
                    "--decisions",
                    "DECISIONS.md",
                ],
                harness=[str(fx["harness_kit"])],
            )
            self.assertEqual(rc, 0)
            self.assertEqual(run_m.call_count, 3)  # configure, build, callback_rt
            self.assertIn("# vst3 P0.vst3 sha256 " + "a" * 64, out)
            self.assertIn("# callback_rt sha256 " + "b" * 64, out)
            self.assertIn("# callback_rt (rc 0)\ntorture ok\n", out)
            self.assertTrue(out.endswith("=> PASS\n"))
            self.assertEqual(save_path.read_text(encoding="utf-8"), out)

            rc, out, _, _, _, _ = _run_main(
                [str(fx["dsp"]), "--root", str(fx["proj"]), "--no-build"],
                harness=[str(fx["harness_kit"])],
                val_errs=["mismatch"],
            )
            self.assertEqual(rc, 1)
            self.assertTrue(out.endswith("=> FAIL\n"))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
