"""Regression tests for A8-B2: DK bridge NaN/Inf env guard, scan_curve OCR/series, dk_stress sanitizer/sr."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
TOOLS_DIR = KIT_DIR / "tools"
EXTRA_DIR = TOOLS_DIR / "extra"
sys.path[:0] = [str(TOOLS_DIR), str(EXTRA_DIR)]

from gmk.dk import bridge  # noqa: E402
import dk_stress  # noqa: E402

try:
    import numpy as np  # noqa: E402
    from PIL import Image  # noqa: E402
    import scan_curve  # noqa: E402
    _HAS_SCAN_DEPS = True
except ModuleNotFoundError:
    np = None
    Image = None
    scan_curve = None
    _HAS_SCAN_DEPS = False


class TestA8B2BridgeEnvHardening(unittest.TestCase):
    def _bridge_source(self) -> str:
        return Path(bridge.__file__).read_text(encoding="utf-8")

    def test_emitted_bridge_includes_cmath_and_isfinite_guards(self) -> None:
        src = self._bridge_source()
        self.assertIn("#include <cmath>", src)
        sc_m = re.search(r"struct SidechainDetector \{(.*?)\n    \};", src, re.S)
        self.assertIsNotNone(sc_m, "SidechainDetector not found in bridge.py")
        sc_body = sc_m.group(1)
        self.assertIn("std::isfinite", sc_body)

        env_idx = src.find("inEnv += envCoeff")
        self.assertGreater(env_idx, 0, "inEnv update not found in bridge.py")
        env_window = src[max(0, env_idx - 400):env_idx + 400]
        self.assertIn("std::isfinite", env_window)

    def test_live_cpp_recovery_from_nan_and_inf(self) -> None:
        cxx = shutil.which("g++") or shutil.which("clang++")
        if not cxx:
            self.skipTest("no C++ compiler available")

        src = self._bridge_source()
        sc_m = re.search(r"(struct SidechainDetector \{.*?\n    \};)", src, re.S)
        self.assertIsNotNone(sc_m)
        sc_code = sc_m.group(1)

        in_sq_m = re.search(r"(const double xIn = .*?outSq \+= .*?;)", src, re.S)
        self.assertIsNotNone(in_sq_m, "sanitized inSq/outSq block not found in bridge.py")
        in_sq_code = in_sq_m.group(1)

        env_m = re.search(
            r"(const double inMeanSq = .*?)(?=\s*if \(\+\+grTick_ >= 32\))",
            src,
            re.S,
        )
        self.assertIsNotNone(env_m, "sanitized inEnv/outEnv block not found in bridge.py")
        env_code = env_m.group(1)

        harness = (
            "#include <algorithm>\n"
            "#include <cmath>\n"
            "#include <iostream>\n"
            "#include <limits>\n"
            "int main() {\n"
            f"    {sc_code}\n"
            "    SidechainDetector sc;\n"
            "    sc.prepare(48000.0);\n"
            "    const double qnan = std::numeric_limits<double>::quiet_NaN();\n"
            "    const double pinf = std::numeric_limits<double>::infinity();\n"
            "    const double ninf = -std::numeric_limits<double>::infinity();\n"
            "    const double seq[] = {0.5, qnan, pinf, ninf, 0.5, 0.5, 0.5, 0.5};\n"
            "    double envOut = 0.0;\n"
            "    for (double x : seq) {\n"
            "        envOut = sc.process(x);\n"
            "        if (!std::isfinite(envOut) || !std::isfinite(sc.env)) return 1;\n"
            "    }\n"
            "    if (!(sc.env > 0.0)) return 2;\n"
            "    double inEnv = 0.0, outEnv = 0.0;\n"
            "    const double envCoeff = 1.0 - std::exp(-1.0 / (0.010 * 48000.0));\n"
            "    const int n = 1;\n"
            "    for (double x : seq) {\n"
            "        const float input[1] = {static_cast<float>(x)};\n"
            "        const float yOut = static_cast<float>(x);\n"
            "        double inSq = 0.0, outSq = 0.0;\n"
            "        for (int c = 0; c < n; ++c) {\n"
            f"            {in_sq_code}\n"
            "        }\n"
            f"        {env_code}\n"
            "        if (!std::isfinite(inEnv) || !std::isfinite(outEnv)) return 3;\n"
            "    }\n"
            "    if (!(inEnv > 0.0 && outEnv > 0.0)) return 4;\n"
            "    return 0;\n"
            "}\n"
        )
        with tempfile.TemporaryDirectory(prefix="gmk_a8b2_bridge_") as td:
            cpp = Path(td) / "test_env.cpp"
            exe = Path(td) / "test_env"
            cpp.write_text(harness, encoding="utf-8")
            comp = subprocess.run(
                [cxx, "-std=c++17", "-O2", "-Wall", "-Wextra", str(cpp), "-o", str(exe)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            self.assertEqual(comp.returncode, 0, f"compile failed:\n{comp.stderr}")
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, 0, f"harness failed rc={run.returncode}")


@unittest.skipUnless(_HAS_SCAN_DEPS, "numpy/Pillow not installed")
class TestA8B2ScanCurveHardening(unittest.TestCase):
    def test_ocr_raises_on_nonzero_tesseract_exit(self) -> None:
        img = np.zeros((16, 16, 3), dtype=np.uint8)
        fail_proc = subprocess.CompletedProcess(
            ["tesseract"], 1, stdout="", stderr="tesseract failed badly"
        )
        with mock.patch.object(scan_curve.shutil, "which", return_value="/usr/bin/tesseract"), \
             mock.patch.object(scan_curve.subprocess, "run", return_value=fail_proc):
            with self.assertRaisesRegex(RuntimeError, "rc=1"):
                scan_curve.ocr(img)

    def test_one_word_missing_tesseract_raises_file_not_found(self) -> None:
        img = np.zeros((16, 16, 3), dtype=np.uint8)
        with mock.patch.object(scan_curve.shutil, "which", return_value=None):
            with self.assertRaises(FileNotFoundError):
                scan_curve.one_word(img)

    def test_series_rejects_non_finite_values(self) -> None:
        for bad, count in (
            ("nan", 1),
            ("inf", 1),
            ("-inf", 1),
            ("0,nan", 2),
            ("0,inf", 2),
            ("nan:1:1", 2),
            ("0:inf:1", 2),
            ("0:1:nan", 2),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    scan_curve.series(bad, count)


class TestA8B2DkStressHardening(unittest.TestCase):
    def test_skipped_sanitizer_lanes_fail_closed(self) -> None:
        with mock.patch.object(dk_stress, "_probe_sanitizer", return_value=False):
            asan = dk_stress._run_asan_ubsan_lane(
                "posix", "g++", Path("h.cpp"), Path("m.h"), "m", "m", Path("."), 48000.0
            )
            tsan = dk_stress._run_tsan_lane(
                "posix", "g++", Path("h.cpp"), Path("m.h"), "m", "m", Path("."), 48000.0
            )
        self.assertTrue(asan.get("skipped"))
        self.assertFalse(asan.get("pass"))
        self.assertTrue(tsan.get("skipped"))
        self.assertFalse(tsan.get("pass"))

    def test_main_sanitizers_skipped_overall_pass_false(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gmk_a8b2_stress_") as td:
            hdr = Path(td) / "m_dk.h"
            hdr.write_text("// stub\n", encoding="utf-8")
            rel_ok = {"compile_ok": True, "rc": 0, "pass": True}
            san_skip = {"skipped": True, "compile_ok": False, "pass": False, "reason": "missing"}
            with mock.patch.object(dk_stress, "_find_compiler", return_value=("posix", "/usr/bin/g++")), \
                 mock.patch.object(dk_stress, "_run_release_lane", return_value=rel_ok), \
                 mock.patch.object(dk_stress, "_run_asan_ubsan_lane", return_value=san_skip), \
                 mock.patch.object(dk_stress, "_run_tsan_lane", return_value=san_skip):
                proc = subprocess.CompletedProcess([], 0)
                self.assertEqual(proc.returncode, 0)
                from io import StringIO
                buf = StringIO()
                with mock.patch.object(sys, "stdout", buf):
                    rc = dk_stress.main(["--header", str(hdr), "--ns", "ce", "--sanitizers", "--json"])
                self.assertNotEqual(rc, 0)
                report = json.loads(buf.getvalue())
                self.assertFalse(report["pass"])
                self.assertFalse(report["lanes"]["asan_ubsan"]["pass"])
                self.assertFalse(report["lanes"]["tsan"]["pass"])

    def test_main_without_sanitizers_still_passes(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gmk_a8b2_stress_ok_") as td:
            hdr = Path(td) / "m_dk.h"
            hdr.write_text("// stub\n", encoding="utf-8")
            rel_ok = {"compile_ok": True, "rc": 0, "pass": True}
            from io import StringIO
            buf = StringIO()
            with mock.patch.object(dk_stress, "_find_compiler", return_value=("posix", "/usr/bin/g++")), \
                 mock.patch.object(dk_stress, "_run_release_lane", return_value=rel_ok), \
                 mock.patch.object(sys, "stdout", buf):
                rc = dk_stress.main(["--header", str(hdr), "--ns", "ce", "--json"])
            self.assertEqual(rc, 0)
            report = json.loads(buf.getvalue())
            self.assertTrue(report["pass"])

    def test_main_rejects_non_finite_and_non_positive_sr(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gmk_a8b2_sr_") as td:
            hdr = Path(td) / "m_dk.h"
            hdr.write_text("// stub\n", encoding="utf-8")
            for bad_sr in ("inf", "-inf", "nan", "-48000", "0"):
                with self.subTest(sr=bad_sr):
                    with mock.patch.object(dk_stress, "_find_compiler", return_value=("posix", "/usr/bin/g++")):
                        rc = dk_stress.main(["--header", str(hdr), "--ns", "ce", f"--sr={bad_sr}"])
                    self.assertEqual(rc, 2, f"expected rc=2 for --sr {bad_sr}, got {rc}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
