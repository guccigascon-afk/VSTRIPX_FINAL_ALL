"""Regression tests for A9-TEMPLATES (A9.T1 + A9.T2 + A9.T3)."""

from __future__ import annotations

import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
REPO_DIR = KIT_DIR.parent
TOOLS_DIR = KIT_DIR / "tools"
EXTRA_DIR = TOOLS_DIR / "extra"
sys.path[:0] = [str(TOOLS_DIR), str(EXTRA_DIR)]

from gmk import core as gmk_core  # noqa: E402
from extra import hph_check  # noqa: E402
import dk_stress  # noqa: E402

SAT_CMAKE = REPO_DIR / "VDL_SAT_DSP_Base_1_0_0" / "CMakeLists.txt"
HPH_HEAP_C = EXTRA_DIR / "hph_heap.c"


class TestA9T1SatBaseJucePin(unittest.TestCase):
    def test_cmake_pins_juce_tag_and_not_904(self) -> None:
        text = SAT_CMAKE.read_text(encoding="utf-8")
        tag = gmk_core.JUCE_TAG
        self.assertEqual(tag, "8.0.12")
        self.assertNotIn("9.0.4", text, "VDL_SAT_DSP_Base_1_0_0/CMakeLists.txt still references 9.0.4")
        self.assertRegex(
            text,
            rf"\bGIT_TAG\s+{re.escape(tag)}\b",
            f"Expected GIT_TAG {tag} in {SAT_CMAKE}",
        )


class TestA9T2aHphHeapHardening(unittest.TestCase):
    def test_source_guards_all_hooks_and_uses_atomics(self) -> None:
        src = HPH_HEAP_C.read_text(encoding="utf-8")
        self.assertTrue(
            any(tok in src for tok in ("_Atomic", "__atomic_", "pthread_once")),
            "Expected atomic / thread-safe primitives in hph_heap.c",
        )
        self.assertNotIn(
            "static volatile int armed, owner;",
            src,
            "armed/owner must not be plain volatile ints",
        )
        for fn_sig in (
            r"void\s+\*realloc\s*\([^)]*\)\s*\{([^}]*)\}",
            r"void\s+\*memalign\s*\([^)]*\)\s*\{([^}]*)\}",
            r"int\s+posix_memalign\s*\([^)]*\)\s*\{([^}]*)\}",
            r"void\s+\*valloc\s*\([^)]*\)\s*\{([^}]*)\}",
            r"void\s+\*pvalloc\s*\([^)]*\)\s*\{([^}]*)\}",
            r"void\s+free\s*\([^)]*\)\s*\{([^}]*)\}",
        ):
            m = re.search(fn_sig, src, re.S)
            self.assertIsNotNone(m, f"Hook not found: {fn_sig}")
            body = m.group(1)
            self.assertIn("busy", body, f"Hook missing busy re-entrancy guard: {fn_sig}")

    def test_live_gcc_strict_compile(self) -> None:
        gcc = shutil.which("gcc")
        if not sys.platform.startswith("linux") or not gcc:
            self.skipTest("Linux gcc not available")
        with tempfile.TemporaryDirectory(prefix="gmk_a9t_hph_") as td:
            so_path = Path(td) / "hph_heap.so"
            comp = subprocess.run(
                [
                    gcc, "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-o", str(so_path), str(HPH_HEAP_C), "-ldl",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            self.assertEqual(
                comp.returncode,
                0,
                f"gcc strict compile failed:\n{comp.stderr}",
            )
            self.assertTrue(so_path.is_file())


class _ReconfigIO(io.StringIO):
    def reconfigure(self, *args, **kwargs) -> None:
        return None


class TestA9T2bHphCheckFailClosed(unittest.TestCase):
    def _make_stub_env(self, root: Path) -> tuple[Path, Path]:
        plugin = root / "P.vst3"
        plugin.mkdir()
        (plugin / "p.so").write_bytes(b"stub")
        hph = root / "hph"
        hph.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
        hph.chmod(0o755)
        return plugin, hph

    def test_main_fails_closed_when_heap_compile_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gmk_a9t_hc_rc_") as td:
            root = Path(td)
            plugin, hph = self._make_stub_env(root)
            calls: list[list[str]] = []

            def fake_run(cmd, **kw):
                calls.append(list(cmd))
                if cmd and str(cmd[0]).endswith("gcc"):
                    return subprocess.CompletedProcess(cmd, 1, "", "syntax error in hph_heap.c")
                return subprocess.CompletedProcess(cmd, 0, "unexpected hph run", "")

            out_buf, err_buf = _ReconfigIO(), _ReconfigIO()
            with mock.patch.object(sys, "platform", "linux"), \
                 mock.patch.object(hph_check.shutil, "which", return_value="/usr/bin/gcc"), \
                 mock.patch.object(hph_check.subprocess, "run", side_effect=fake_run), \
                 mock.patch.dict("os.environ", {"HPH": str(hph)}), \
                 mock.patch.object(sys, "stdout", out_buf), \
                 mock.patch.object(sys, "stderr", err_buf):
                rc = hph_check.main([str(plugin), "--root", str(root)])

            self.assertNotEqual(rc, 0, "Expected non-zero rc when hph_heap.c fails to compile")
            self.assertIn("FAIL", err_buf.getvalue() + out_buf.getvalue())
            hph_calls = [c for c in calls if c and str(c[0]) == str(hph)]
            self.assertEqual(hph_calls, [], "hph must NOT run without LD_PRELOAD after compile failure")

    def test_main_fails_closed_when_heap_compile_raises_oserror(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gmk_a9t_hc_os_") as td:
            root = Path(td)
            plugin, hph = self._make_stub_env(root)
            calls: list[list[str]] = []

            def fake_run(cmd, **kw):
                calls.append(list(cmd))
                if cmd and str(cmd[0]).endswith("gcc"):
                    raise OSError("exec failed")
                return subprocess.CompletedProcess(cmd, 0, "unexpected hph run", "")

            out_buf, err_buf = _ReconfigIO(), _ReconfigIO()
            with mock.patch.object(sys, "platform", "linux"), \
                 mock.patch.object(hph_check.shutil, "which", return_value="/usr/bin/gcc"), \
                 mock.patch.object(hph_check.subprocess, "run", side_effect=fake_run), \
                 mock.patch.dict("os.environ", {"HPH": str(hph)}), \
                 mock.patch.object(sys, "stdout", out_buf), \
                 mock.patch.object(sys, "stderr", err_buf):
                rc = hph_check.main([str(plugin), "--root", str(root)])

            self.assertNotEqual(rc, 0, "Expected non-zero rc when gcc raises OSError")
            self.assertIn("FAIL", err_buf.getvalue() + out_buf.getvalue())
            hph_calls = [c for c in calls if c and str(c[0]) == str(hph)]
            self.assertEqual(hph_calls, [], "hph must NOT run without LD_PRELOAD after OSError")


class TestA9T3DkStressReleaseIsolation(unittest.TestCase):
    def test_release_lane_does_not_overlap_with_sanitizers(self) -> None:
        lock = threading.Lock()
        active: set[str] = set()
        overlaps: list[tuple[str, set[str]]] = []

        def enter(name: str) -> None:
            with lock:
                if name == "release" and (active & {"asan_ubsan", "tsan"}):
                    overlaps.append((name, set(active)))
                elif name in {"asan_ubsan", "tsan"} and "release" in active:
                    overlaps.append((name, set(active)))
                active.add(name)

        def leave(name: str) -> None:
            with lock:
                active.discard(name)

        def fake_release(*args, **kwargs):
            enter("release")
            try:
                time.sleep(0.08)
                return {"compile_ok": True, "rc": 0, "pass": True}
            finally:
                leave("release")

        def fake_asan(*args, **kwargs):
            enter("asan_ubsan")
            try:
                time.sleep(0.08)
                return {"compile_ok": True, "rc": 0, "pass": True}
            finally:
                leave("asan_ubsan")

        def fake_tsan(*args, **kwargs):
            enter("tsan")
            try:
                time.sleep(0.08)
                return {"compile_ok": True, "rc": 0, "pass": True}
            finally:
                leave("tsan")

        with tempfile.TemporaryDirectory(prefix="gmk_a9t_dk_") as td:
            hdr = Path(td) / "m_dk.h"
            hdr.write_text("// stub\n", encoding="utf-8")
            buf = io.StringIO()
            with mock.patch.object(dk_stress, "_find_compiler", return_value=("posix", "/usr/bin/g++")), \
                 mock.patch.object(dk_stress, "_run_release_lane", side_effect=fake_release), \
                 mock.patch.object(dk_stress, "_run_asan_ubsan_lane", side_effect=fake_asan), \
                 mock.patch.object(dk_stress, "_run_tsan_lane", side_effect=fake_tsan), \
                 mock.patch.object(sys, "stdout", buf):
                rc = dk_stress.main(["--header", str(hdr), "--ns", "ce", "--sanitizers", "--json"])

        self.assertEqual(rc, 0)
        report = json.loads(buf.getvalue())
        self.assertTrue(report["pass"])
        self.assertEqual(overlaps, [], f"release lane overlapped with sanitizers: {overlaps}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
