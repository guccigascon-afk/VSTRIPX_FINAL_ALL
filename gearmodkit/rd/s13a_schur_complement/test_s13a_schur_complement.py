#!/usr/bin/env python3
"""TDD & 3-gate verification harness for S13a Schur Complement Block Solver.

Stdlib unittest only (zero pytest). Emits fixtures and compiles C++ strictly
inside tempfile.TemporaryDirectory() so zero binaries are left in the repo.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
GMK_PY = REPO_ROOT / "gearmodkit" / "kit" / "tools" / "gmk.py"
TEMPLATES_DIR = REPO_ROOT / "gearmodkit" / "kit" / "templates"
FIXTURE_NET = REPO_ROOT / "gearmodkit" / "fixtures" / "bridge_suite" / "discrete_preamp.net"
FIXTURE_MAP = REPO_ROOT / "gearmodkit" / "fixtures" / "bridge_suite" / "discrete_preamp_map.tsv"
MODELS_LIB = REPO_ROOT / "gearmodkit" / "kit" / "models" / "audio_std.lib"

HEADER = HERE / "schur_block_solver.h"
BENCH_CPP = HERE / "bench_s13a_schur.cpp"

MUTANTS = (
    "MUTATE_SCHUR_SIGN",
    "MUTATE_SKIP_INACTIVE_CHECK",
    "MUTATE_WRONG_BLOCK_FALLBACK",
)


def _emit_discrete_preamp(outdir: Path) -> None:
    cmd = [
        sys.executable, "-I", str(GMK_PY), "dk", "emit",
        str(FIXTURE_NET),
        "--models", str(MODELS_LIB),
        "--map", str(FIXTURE_MAP),
        "--gnd", "0V,GND",
        "--in", "IN",
        "--out", "OUT",
        "--outdir", str(outdir),
        "--name", "discrete_preamp",
        "--os", "2",
        "--config", "MAIN=",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(
            f"gmk.py dk emit failed (rc={res.returncode}):\n{res.stdout}\n{res.stderr}"
        )


def _compile_and_run(
    tmpdir: Path,
    bin_name: str,
    cxx_flags: list[str],
    extra_defs: list[str] | None = None,
    run_env: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess, subprocess.CompletedProcess | None]:
    out_bin = tmpdir / bin_name
    cmd = [
        "g++", "-std=c++17", *cxx_flags,
        f"-I{tmpdir}", f"-I{TEMPLATES_DIR}", f"-I{HERE}",
        *(extra_defs or []),
        str(BENCH_CPP),
        "-lm",
        "-o", str(out_bin),
    ]
    comp = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if comp.returncode != 0:
        return comp, None
    env = os.environ.copy()
    if run_env:
        env.update(run_env)
    run = subprocess.run([str(out_bin)], capture_output=True, text=True, env=env, check=False, timeout=120)
    return comp, run


def _parse_json_report(stdout: str) -> dict:
    match = re.search(r"JSON_BEGIN\s*(\{.*?\})\s*JSON_END", stdout, re.S)
    if not match:
        raise AssertionError(f"Missing JSON_BEGIN..JSON_END block in stdout:\n{stdout}")
    return json.loads(match.group(1))


class TestS13aSchurComplement(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._td = tempfile.TemporaryDirectory(prefix="s13a_schur_")
        cls.tmpdir = Path(cls._td.name)
        cls.ready = HEADER.exists() and BENCH_CPP.exists()
        if cls.ready:
            _emit_discrete_preamp(cls.tmpdir)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()

    def test_00_sources_exist(self) -> None:
        self.assertTrue(HEADER.is_file(), f"Missing solver header: {HEADER}")
        self.assertTrue(BENCH_CPP.is_file(), f"Missing benchmark harness: {BENCH_CPP}")

    def test_01_gate1_o2_werror_and_gate2_metrics(self) -> None:
        if not self.ready:
            self.fail("TDD RED: solver header and/or benchmark source do not exist yet")
        comp, run = _compile_and_run(
            self.tmpdir,
            "bench_o2",
            ["-O2", "-Wall", "-Wextra", "-Werror"],
        )
        self.assertEqual(comp.returncode, 0, f"O2 compile failed:\n{comp.stderr}")
        self.assertEqual(comp.stderr.strip(), "", f"Unexpected compiler warnings:\n{comp.stderr}")
        assert run is not None
        self.assertEqual(run.returncode, 0, f"O2 run failed (rc={run.returncode}):\n{run.stdout}\n{run.stderr}")

        data = _parse_json_report(run.stdout)
        print("\n=== GATE 2 JSON REPORT ===")
        print(json.dumps(data, indent=2))

        self.assertEqual(data["checks"]["nv18_dc_ok"], True)
        self.assertEqual(data["checks"]["nv36_dc_ok"], True)
        self.assertEqual(data["checks"]["nv36_nv"], 36)
        self.assertGreater(data["checks"]["nv36_nv"], 32)
        self.assertTrue(data["checks"]["nv36_active_set_used"])
        self.assertTrue(data["checks"]["active_set_partition_ok"])
        self.assertTrue(data["checks"]["overdrive_fallback_triggered"])
        self.assertTrue(data["checks"]["inactive_guard_ok"])
        self.assertTrue(data["checks"]["schur_strong_ok"])
        self.assertTrue(data["checks"]["linear_fast_path_ok"])
        self.assertEqual(data["checks"]["rt_allocs"], 0)
        self.assertEqual(data["checks"]["nan_inf_count"], 0)

        # Interleaved A/B benchmark integrity (>= 5 trials, B=32 & B=64 across 3 levels)
        self.assertGreaterEqual(data["bench"]["trials"], 5)
        for circuit in ("nv18_discrete_preamp", "nv36_diode_ladder"):
            cblk = data["bench"][circuit]
            for level in ("quiet_0p05", "moderate_0p5", "overdrive_2p0"):
                lvl = cblk[level]
                self.assertIn("baseline", lvl)
                self.assertIn("b32", lvl)
                self.assertIn("b64", lvl)
                for key in ("baseline", "b32", "b64"):
                    self.assertGreater(lvl[key]["median_us_per_smp"], 0.0)
                    self.assertGreater(lvl[key]["mean_us_per_smp"], 0.0)
                # Accuracy checks: verify finite, bounded null RMS dB vs baseline full Newton
                for key in ("b32", "b64"):
                    self.assertLessEqual(
                        lvl[key]["null_rms_db"],
                        -90.0,
                        f"{circuit}/{level}/{key} null too high: {lvl[key]['null_rms_db']} dB",
                    )

    def test_02_gate1_asan_ubsan(self) -> None:
        if not self.ready:
            self.fail("TDD RED: solver header and/or benchmark source do not exist yet")
        comp, run = _compile_and_run(
            self.tmpdir,
            "bench_asan",
            ["-O1", "-g", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"],
            extra_defs=["-DS13A_DISABLE_ALLOC_HOOK", "-DS13A_QUICK_BENCH"],
            run_env={"UBSAN_OPTIONS": "print_stacktrace=1:halt_on_error=1", "ASAN_OPTIONS": "detect_leaks=1:halt_on_error=1"},
        )
        self.assertEqual(comp.returncode, 0, f"ASan/UBSan compile failed:\n{comp.stderr}")
        assert run is not None
        self.assertEqual(run.returncode, 0, f"ASan/UBSan run failed (rc={run.returncode}):\n{run.stdout}\n{run.stderr}")
        self.assertNotIn("runtime error:", run.stderr)
        self.assertNotIn("ERROR: AddressSanitizer", run.stderr)
        self.assertNotIn("ERROR: LeakSanitizer", run.stderr)

    def test_03_gate3_mutation_proof(self) -> None:
        if not self.ready:
            self.fail("TDD RED: solver header and/or benchmark source do not exist yet")
        killed = 0
        survivors = []
        for mut in MUTANTS:
            comp, run = _compile_and_run(
                self.tmpdir,
                f"bench_{mut.lower()}",
                ["-O2", "-Wall", "-Wextra", "-Werror"],
                extra_defs=[f"-D{mut}", "-DS13A_QUICK_BENCH"],
            )
            self.assertEqual(comp.returncode, 0, f"Mutant {mut} failed to compile:\n{comp.stderr}")
            assert run is not None
            print(f"\n[MUTANT {mut}] rc={run.returncode}")
            if run.stdout:
                for line in run.stdout.splitlines():
                    if line.startswith("CHECK") or line.startswith("FAIL") or line.startswith("MUTANT"):
                        print(f"  {line}")
            if run.returncode != 0:
                killed += 1
            else:
                survivors.append(mut)
        print(f"\n[GATE 3] Mutants killed: {killed}/{len(MUTANTS)} survivors={survivors}")
        self.assertEqual(survivors, [], f"Survived mutant(s): {survivors}")
        self.assertEqual(killed, len(MUTANTS))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
