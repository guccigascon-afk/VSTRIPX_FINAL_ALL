#!/usr/bin/env python3
"""Stdlib unittest suite for S11a (E-10) discrete_preamp CPU audit deliverables."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
TEMPLATES_DIR = REPO / "gearmodkit" / "kit" / "templates"
RUNTIME_H = TEMPLATES_DIR / "gmk_dk_runtime.h"
FINDINGS_MD = HERE / "FINDINGS.md"
BENCH_PY = HERE / "bench_s11a_discrete_preamp.py"

FORBIDDEN_EXTS = {".pdf", ".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib", ".vst3"}
SIZE_LIMIT_BYTES = 45 * 1024


class TestS11aDiscretePreamp(unittest.TestCase):
    def test_required_files_present(self) -> None:
        self.assertTrue(FINDINGS_MD.is_file(), "FINDINGS.md missing")
        self.assertTrue(BENCH_PY.is_file(), "bench_s11a_discrete_preamp.py missing")
        self.assertTrue((HERE / "test_s11a_discrete_preamp.py").is_file())

    def test_no_forbidden_binaries_or_oversize(self) -> None:
        total = 0
        for p in HERE.rglob("*"):
            if p.is_file():
                self.assertNotIn(p.suffix.lower(), FORBIDDEN_EXTS, f"Forbidden file: {p}")
                if p.parent.name != "__pycache__":
                    total += p.stat().st_size
        self.assertLessEqual(total, SIZE_LIMIT_BYTES, f"Directory too large: {total} > {SIZE_LIMIT_BYTES}")

    def test_no_hardcoded_tmp_paths_in_deliverables(self) -> None:
        for p in (FINDINGS_MD, BENCH_PY):
            text = p.read_text(encoding="utf-8")
            self.assertNotIn("/tmp/", text, f"Forbidden literal /tmp/ found in {p.name}")

    def test_findings_schema_and_key_numbers(self) -> None:
        text = FINDINGS_MD.read_text(encoding="utf-8")
        for token in (
            "E-10",
            "discrete_preamp",
            "NV=18",
            "20.83",
            "19.0519",
            "39.5851",
            "1.8994",
            "1.2281",
            "pnjlim",
            "luFactor_col20_avx2",
            "luSolveCol20_N_avx2",
            "gemvT_col20_avx2",
            "-218.04 dB",
            "-181.72 dB",
            "```diff",
        ):
            self.assertIn(token, text, f"Missing expected token in FINDINGS.md: {token}")

    def test_mitigation_patch_applies_and_compiles(self) -> None:
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        import bench_s11a_discrete_preamp as bench  # noqa: E402

        orig = RUNTIME_H.read_text(encoding="utf-8")
        patched = bench.apply_col20_mitigation(orig)
        self.assertNotEqual(orig, patched)
        self.assertIn("luFactor_col20_avx2", patched)
        self.assertIn("luSolveCol20_N_avx2", patched)
        self.assertIn("gemvT_col20_avx2", patched)

        with tempfile.TemporaryDirectory(prefix="s11a_ut_") as td:
            tmp = Path(td)
            (tmp / "gmk_dk_runtime.h").write_text(patched, encoding="utf-8")
            model_h = bench.emit_discrete_preamp(tmp)
            self.assertTrue(model_h.is_file(), "gmk.py dk emit failed to produce header")
            model_txt = model_h.read_text(encoding="utf-8")
            self.assertIn("constexpr int NV = 18;", model_txt)

            probe = tmp / "compile_probe.cpp"
            probe.write_text(
                '#include "gmk_dk_runtime.h"\n#include "discrete_preamp_dk.h"\n'
                "int main(){ gmkdk::Model m; m.prepare(*discrete_preamp::configs[0], 48000.0, nullptr); "
                "return m.process(0.1) == m.process(0.1) ? 0 : 1; }\n",
                encoding="utf-8",
            )
            out_bin = tmp / "compile_probe"
            subprocess.run(
                ["g++", "-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror", f"-I{tmp}", f"-I{TEMPLATES_DIR}", str(probe), "-o", str(out_bin)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertTrue(out_bin.is_file())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
