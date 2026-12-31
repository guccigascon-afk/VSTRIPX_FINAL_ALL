"""Stdlib unit tests for kit/tools/extra/hph_check.py."""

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

from extra import hph_check
from gmk import core as gmk_core
from gmk.gate import validators as gmk_validators


class _ReconfigIO(io.StringIO):
    def __init__(self) -> None:
        super().__init__()
        self.reconf: list[tuple[tuple, dict]] = []

    def reconfigure(self, *args, **kwargs) -> None:
        self.reconf.append((args, kwargs))


def _exec_file(path: Path, body: str = "#!/bin/sh\nexit 0\n") -> Path:
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)
    return path


def _utime(path: Path, ts: float) -> None:
    os.utime(path, (ts, ts))


class TestBuildHeapCounter(unittest.TestCase):
    def test_returns_false_on_non_linux(self) -> None:
        with tempfile.TemporaryDirectory() as td, mock.patch.object(
            sys, "platform", "darwin"
        ), mock.patch.object(
            hph_check.shutil, "which", return_value="/usr/bin/gcc"
        ), mock.patch.object(hph_check.subprocess, "run") as run_m:
            self.assertFalse(hph_check.build_heap_counter(td))
            run_m.assert_not_called()

    def test_returns_false_when_no_compiler(self) -> None:
        with tempfile.TemporaryDirectory() as td, mock.patch.object(
            sys, "platform", "linux"
        ), mock.patch.object(
            hph_check.shutil, "which", return_value=None
        ), mock.patch.object(hph_check.subprocess, "run") as run_m:
            self.assertFalse(hph_check.build_heap_counter(td))
            run_m.assert_not_called()

    def test_compiler_fallback_selects_clang_and_succeeds(self) -> None:
        ok = subprocess.CompletedProcess(["clang"], 0, "", "")
        which_map = {"gcc": None, "cc": None, "clang": "/usr/bin/clang"}
        with tempfile.TemporaryDirectory() as td, mock.patch.object(
            sys, "platform", "linux"
        ), mock.patch.object(
            hph_check.shutil, "which", side_effect=which_map.get
        ), mock.patch.object(hph_check.subprocess, "run", return_value=ok) as run_m:
            self.assertTrue(hph_check.build_heap_counter(td))
            cmd = run_m.call_args[0][0]
            kw = run_m.call_args[1]
            self.assertEqual(cmd[0], "/usr/bin/clang")
            self.assertIn("-shared", cmd)
            self.assertIn("-fPIC", cmd)
            self.assertIn("hph_heap.so", cmd)
            self.assertTrue(cmd[-2].endswith("hph_heap.c"))
            self.assertEqual(cmd[-1], "-ldl")
            self.assertEqual(kw["cwd"], td)
            self.assertEqual(kw["timeout"], 120)

    def test_compile_failure_warns_with_truncated_stderr(self) -> None:
        fail = subprocess.CompletedProcess(["gcc"], 1, "", "E" * 400 + "tail_marker")
        stderr = _ReconfigIO()
        with tempfile.TemporaryDirectory() as td, mock.patch.object(
            sys, "platform", "linux"
        ), mock.patch.object(
            hph_check.shutil, "which", return_value="/usr/bin/gcc"
        ), mock.patch.object(
            hph_check.subprocess, "run", return_value=fail
        ), mock.patch.object(sys, "stderr", stderr):
            self.assertFalse(hph_check.build_heap_counter(td))
        msg = stderr.getvalue()
        self.assertIn("WARN hph_heap.c did not compile:", msg)
        self.assertIn("tail_marker", msg)
        self.assertLessEqual(len(msg.strip().split(": ", 1)[1]), 300)


class TestOlderThanSource(unittest.TestCase):
    def _patch_core(self, ledger: str | None, files: list[str] | None, err: str | None = None):
        return (
            mock.patch.object(gmk_core, "find_ledger", return_value=(ledger, err)),
            mock.patch.object(gmk_core, "gate_cfg", return_value={}),
            mock.patch.object(gmk_core, "dsp_stamp", return_value=(files, "stamp")),
        )

    def test_returns_none_when_ledger_error(self) -> None:
        with tempfile.TemporaryDirectory() as td, mock.patch.object(
            gmk_core, "find_ledger", return_value=(None, "no ledger")
        ):
            self.assertIsNone(hph_check.older_than_source(td, td))

    def test_returns_none_when_no_source_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ledger = root / "DECISIONS.md"
            ledger.write_text("cfg\n", encoding="utf-8")
            plugin = root / "P.vst3"
            plugin.write_bytes(b"bin")
            p1, p2, p3 = self._patch_core(str(ledger), [])
            with p1, p2, p3:
                self.assertIsNone(hph_check.older_than_source(str(plugin), str(root)))

    def test_strict_mtime_equal_returns_none_kills_ge_mutant(self) -> None:
        # Mutant kill for hph_check.py:27: `>` MUST be strict (fails if mutated to `>=`).
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ledger = root / "DECISIONS.md"
            ledger.write_text("cfg\n", encoding="utf-8")
            src = root / "dsp.cpp"
            src.write_text("// dsp\n", encoding="utf-8")
            plugin = root / "P.vst3"
            plugin.mkdir()
            binary = plugin / "bin"
            binary.write_bytes(b"ok")
            t = 1_700_000_000.0
            _utime(src, t)
            _utime(binary, t)
            _utime(plugin, t)
            p1, p2, p3 = self._patch_core(str(ledger), ["dsp.cpp"])
            with p1, p2, p3:
                self.assertIsNone(hph_check.older_than_source(str(plugin), str(root)))

    def test_returns_newest_source_when_strictly_newer_than_dir_plugin(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ledger = root / "DECISIONS.md"
            ledger.write_text("cfg\n", encoding="utf-8")
            old_src, new_src = root / "a.cpp", root / "b.cpp"
            old_src.write_text("// old\n", encoding="utf-8")
            new_src.write_text("// new\n", encoding="utf-8")
            plugin = root / "P.vst3"
            plugin.mkdir()
            f1, f2 = plugin / "old_part", plugin / "new_part"
            f1.write_bytes(b"1")
            f2.write_bytes(b"2")
            _utime(f1, 1_700_000_000.0)
            _utime(f2, 1_700_000_100.0)
            _utime(old_src, 1_700_000_050.0)
            _utime(new_src, 1_700_000_101.0)
            p1, p2, p3 = self._patch_core(str(ledger), ["a.cpp", "b.cpp"])
            with p1, p2, p3:
                self.assertEqual(hph_check.older_than_source(str(plugin), str(root)), "b.cpp")

    def test_returns_none_when_source_older_than_file_plugin(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ledger = root / "DECISIONS.md"
            ledger.write_text("cfg\n", encoding="utf-8")
            src = root / "a.cpp"
            src.write_text("// old\n", encoding="utf-8")
            plugin = root / "P.vst3"
            plugin.write_bytes(b"bin")
            _utime(src, 1_700_000_000.0)
            _utime(plugin, 1_700_000_010.0)
            p1, p2, p3 = self._patch_core(str(ledger), ["a.cpp"])
            with p1, p2, p3:
                self.assertIsNone(hph_check.older_than_source(str(plugin), str(root)))


class TestMain(unittest.TestCase):
    def _run(self, argv: list[str], extra_env: dict[str, str | None] | None = None):
        out, err = _ReconfigIO(), _ReconfigIO()
        env = dict(os.environ)
        env.pop("HPH", None)
        for k, v in (extra_env or {}).items():
            env.pop(k, None) if v is None else env.__setitem__(k, v)
        with mock.patch.object(sys, "stdout", out), mock.patch.object(
            sys, "stderr", err
        ), mock.patch.dict(os.environ, env, clear=True):
            return hph_check.main(argv), out, err

    def _run_with_hph(self, side_effect=None, result=None, heap_built=False, stale=None, val_errs=None, timeout=None, save=None):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin = root / "P.vst3"
            plugin.write_bytes(b"ok")
            exe = _exec_file(root / "hph")
            save_p = root / save if save else None
            argv = [str(plugin), "--root", str(root)] + (["--save", str(save_p)] if save_p else [])
            run_kw = {"side_effect": side_effect} if side_effect is not None else {"return_value": result}
            patches = [
                mock.patch.object(hph_check, "build_heap_counter", return_value=heap_built),
                mock.patch.object(hph_check.subprocess, "run", **run_kw),
                mock.patch.object(hph_check, "older_than_source", return_value=stale),
                mock.patch.object(gmk_core, "dsp_stamp_line", return_value="# dsp abc"),
                mock.patch.object(gmk_validators, "vst3_sha", return_value="deadbeef"),
                mock.patch.object(gmk_validators, "_validate_hph", return_value=val_errs or []),
            ]
            if timeout is not None:
                patches.append(mock.patch.object(gmk_core, "effective_timeout", return_value=timeout))
            for p in patches:
                p.start()
            try:
                rc, out, err = self._run(argv, {"HPH": str(exe)})
            finally:
                for p in reversed(patches):
                    p.stop()
            saved = save_p.read_text(encoding="utf-8") if save_p and save_p.is_file() else None
            return rc, out.getvalue(), err.getvalue(), saved, str(exe), str(plugin)

    def test_usage_errors_return_2(self) -> None:
        for bad in [[], ["--root"], ["p.vst3", "--save"], ["a.vst3", "b.vst3"], ["--unknown"]]:
            with self.subTest(argv=bad):
                rc, out, err = self._run(list(bad))
                self.assertEqual(rc, 2)
                self.assertTrue(out.reconf and err.reconf)
                self.assertIn("Usage:", err.getvalue())

    def test_mutates_argv_list_in_place(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            args = ["--root", td, "--save", os.path.join(td, "o.txt"), "missing.vst3"]
            rc, _, err = self._run(args)
            self.assertEqual(rc, 2)
            self.assertEqual(args, ["missing.vst3"])
            self.assertIn("FAIL no such plugin:", err.getvalue())

    def test_bad_root_dir_save_and_missing_plugin_return_2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plugin = root / "P.vst3"
            plugin.write_bytes(b"ok")
            save_dir = root / "save_dir"
            save_dir.mkdir()
            rc1, _, err1 = self._run([str(plugin), "--root", str(root / "nope")])
            rc2, _, err2 = self._run([str(plugin), "--root", str(root), "--save", str(save_dir)])
            rc3, _, err3 = self._run([str(root / "missing.vst3"), "--root", str(root)])
            self.assertEqual((rc1, rc2, rc3), (2, 2, 2))
            self.assertIn("FAIL no such project:", err1.getvalue())
            self.assertIn("is a folder", err2.getvalue())
            self.assertIn("FAIL no such plugin:", err3.getvalue())

    def test_invalid_timeout_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plugin = Path(td) / "P.vst3"
            plugin.write_bytes(b"ok")
            with mock.patch.object(gmk_core, "effective_timeout", side_effect=ValueError("bad timeout")):
                rc, _, err = self._run([str(plugin), "--root", td])
            self.assertEqual(rc, 2)
            self.assertIn("bad timeout", err.getvalue())

    def test_missing_hph_returns_3(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plugin = Path(td) / "P.vst3"
            plugin.write_bytes(b"ok")
            non_exec = Path(td) / "hph_noexec"
            non_exec.write_text("#!/bin/sh\n", encoding="utf-8")
            non_exec.chmod(0o644)
            with mock.patch.object(hph_check.shutil, "which", return_value=None):
                rc1, _, err1 = self._run([str(plugin), "--root", td])
            rc2, _, err2 = self._run([str(plugin), "--root", td], {"HPH": str(non_exec)})
            self.assertEqual((rc1, rc2), (3, 3))
            self.assertIn("NOT RUN: no runnable hph", err1.getvalue())
            self.assertIn("NOT RUN: no runnable hph", err2.getvalue())

    def test_pass_path_sets_ld_preload_reads_heap_and_saves(self) -> None:
        seen: dict = {}

        def fake_run(cmd, **kw):
            seen["cmd"], seen["env"] = cmd, kw["env"]
            Path(kw["env"]["GMK_HPH_HEAP"]).write_text("same thread 0\n", encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, "metric ok", "")

        rc, body, _, saved, exe, plugin = self._run_with_hph(
            side_effect=fake_run, heap_built=True, save="nested/hph.txt"
        )
        self.assertEqual(rc, 0)
        self.assertEqual(seen["cmd"], [exe, "validate", plugin])
        self.assertEqual(seen["env"]["LD_PRELOAD"], "./hph_heap.so")
        self.assertIn("# dsp abc\n# vst3 P.vst3 sha256 deadbeef\n# hph validate P.vst3 (rc 0)\n", body)
        self.assertIn("same thread 0\nmetric ok\n=> PASS\n", body)
        self.assertEqual(saved, body)

    def test_rc1_without_validator_errors_still_passes(self) -> None:
        rc, body, _, _, _, _ = self._run_with_hph(
            result=subprocess.CompletedProcess(["hph"], 1, "ok\n", "")
        )
        self.assertEqual(rc, 0)
        self.assertIn("# hph validate P.vst3 (rc 1)\n", body)
        self.assertTrue(body.endswith("=> PASS\n"))

    def test_bad_rc_empty_out_stale_and_validator_errors_return_1(self) -> None:
        rc, body, _, _, _, _ = self._run_with_hph(
            result=subprocess.CompletedProcess(["hph"], 5, "   ", "boom err"),
            stale="dsp.cpp",
            val_errs=["ERR bad metric"],
        )
        self.assertEqual(rc, 1)
        self.assertIn("FAIL hph ended with rc 5: boom err", body)
        self.assertIn("FAIL P.vst3 is older than dsp.cpp (file times): build it again", body)
        self.assertIn("FAIL bad metric", body)
        self.assertTrue(body.endswith("=> FAIL (3)\n"))

    def test_timeout_records_rc_minus_9(self) -> None:
        rc, body, _, _, _, _ = self._run_with_hph(
            side_effect=subprocess.TimeoutExpired(cmd=["hph"], timeout=10.0), timeout=10.0
        )
        self.assertEqual(rc, 1)
        self.assertIn("# hph validate P.vst3 (rc -9)\n", body)
        self.assertIn("FAIL hph did not finish in 10 s", body)
        self.assertTrue(body.endswith("=> FAIL (1)\n"))

    def test_oserror_records_rc_126(self) -> None:
        rc, body, _, _, _, _ = self._run_with_hph(side_effect=OSError("exec format error"))
        self.assertEqual(rc, 1)
        self.assertIn("# hph validate P.vst3 (rc 126)\n", body)
        self.assertIn("FAIL hph did not start: exec format error", body)
        self.assertTrue(body.endswith("=> FAIL (1)\n"))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
