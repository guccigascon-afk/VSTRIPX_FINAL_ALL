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


    def test_04_w7_t2_hardening_negative_probes(self) -> None:
        if not self.ready:
            self.fail("TDD RED: solver header and/or benchmark source do not exist yet")
        probe_cpp = self.tmpdir / "probe_w7_t2_hardening.cpp"
        probe_cpp.write_text(
            r"""
#include <atomic>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <new>
#include <vector>

#ifndef S13A_DISABLE_ALLOC_HOOK
static std::atomic<bool> gTrack{false};
static std::atomic<long> gAllocs{0};
void* operator new(std::size_t sz) {
    if (gTrack.load(std::memory_order_relaxed)) gAllocs.fetch_add(1, std::memory_order_relaxed);
    void* p = std::malloc(sz == 0 ? 1 : sz);
    if (!p) throw std::bad_alloc();
    return p;
}
void* operator new[](std::size_t sz) {
    if (gTrack.load(std::memory_order_relaxed)) gAllocs.fetch_add(1, std::memory_order_relaxed);
    void* p = std::malloc(sz == 0 ? 1 : sz);
    if (!p) throw std::bad_alloc();
    return p;
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }
#else
static std::atomic<bool> gTrack{false};
static std::atomic<long> gAllocs{0};
#endif

#include "gmk_dk_runtime.h"
#include "discrete_preamp_dk.h"
#define private public
#include "schur_block_solver.h"
#undef private

static gmkdk::Config makeValidSmallCfg() {
    gmkdk::Config c{};
    c.name = "VALID_2P";
    c.M = 2; c.ns = 1; c.nv = 2; c.npotgroups = 0;
    c.G0.push_back({0, 0, 1.0 / 100.0 + 1.0 / 1000.0});
    c.G0.push_back({1, 1, 2.0 / 1000.0});
    c.G0.push_back({0, 1, -1.0 / 1000.0});
    c.G0.push_back({1, 0, -1.0 / 1000.0});
    c.bu.push_back({0, 0, 1.0 / 100.0});
    c.d.push_back({1, 0, 1.0});
    c.U.push_back({0, 0, 1.0});
    c.Q.push_back({0, 0, 1e-8});
    c.Nv.push_back({0, 0, 1.0}); c.Ni.push_back({0, 0, 1.0});
    c.Nv.push_back({1, 1, 1.0}); c.Ni.push_back({1, 1, 1.0});
    gmkdk::Dev d0{}; d0.kind = 0; d0.k = 0; d0.p[0] = 2.52e-9; d0.p[1] = 1.752;
    gmkdk::Dev d1{}; d1.kind = 0; d1.k = 1; d1.p[0] = 2.52e-9; d1.p[1] = 1.752;
    c.dev.push_back(d0); c.dev.push_back(d1);
    return c;
}

static bool fail(const char* msg) {
    std::cerr << "PROBE_FAIL: " << msg << "\n";
    return false;
}

int main() {
    bool ok = true;
    constexpr double kFs = 96000.0;
    const gmkdk::Config cfgValid = makeValidSmallCfg();

    // ------------------------------------------------------------------
    // Probe 1 (Medium 1): Partial factorReducedLU failure clears jredLuValid_
    // ------------------------------------------------------------------
    {
        gmkrd::SchurBlockSolver<32> s;
        if (!s.prepare(cfgValid, kFs, nullptr)) ok = fail("prepare(cfgValid) failed");
        // First row valid pivot (2.0), second row becomes 0 after elimination (partial fail at k=1).
        s.JredLu_ = {2.0, 4.0, 1.0, 2.0};
        s.jredLuValid_ = true;
        if (s.factorReducedLU(2)) ok = fail("singular factorReducedLU should return false");
        if (s.jredLuValid_) ok = fail("singular partial factorReducedLU left jredLuValid_ == true");

        // Non-finite entry at k=1 after valid k=0 pivot.
        s.JredLu_ = {2.0, 1.0, 0.0, std::numeric_limits<double>::quiet_NaN()};
        s.jredLuValid_ = true;
        if (s.factorReducedLU(2)) ok = fail("NaN factorReducedLU should return false");
        if (s.jredLuValid_) ok = fail("NaN partial factorReducedLU left jredLuValid_ == true");

        // Overflowing reciprocal (1.0 / subnormal) check.
        s.JredLu_ = {2.0, 0.0, 0.0, 1e-320};
        s.jredLuValid_ = true;
        if (s.factorReducedLU(2)) ok = fail("subnormal factorReducedLU should return false");
        if (s.jredLuValid_) ok = fail("subnormal partial factorReducedLU left jredLuValid_ == true");
    }

    // ------------------------------------------------------------------
    // Probe 2 (Medium 2): Re-preparing valid solver with invalid config resets nv/ns/M and fails closed
    // ------------------------------------------------------------------
    auto checkInvalidPrepareResets = [&](const char* label, const gmkdk::Config& badCfg, double badFs) {
        gmkrd::SchurBlockSolver<32> s;
        if (!s.prepare(cfgValid, kFs, nullptr)) { ok = fail(label); return; }
        if (s.prepare(badCfg, badFs, nullptr)) {
            std::cerr << "PROBE_FAIL: " << label << " prepare() returned true\n";
            ok = false;
            return;
        }
        if (s.nv != 0 || s.ns != 0 || s.M != 0 || s.nr != 0 || s.dcok || s.schurReady || s.supportsConfig()) {
            std::cerr << "PROBE_FAIL: " << label << " stale state: nv=" << s.nv
                      << " ns=" << s.ns << " M=" << s.M << " nr=" << s.nr
                      << " dcok=" << s.dcok << " schurReady=" << s.schurReady
                      << " supported=" << s.supportsConfig() << "\n";
            ok = false;
            return;
        }
        double in[32]{};
        double out[32]{};
        for (int i = 0; i < 32; ++i) { in[i] = 0.25; out[i] = 123.0; }
        gAllocs.store(0, std::memory_order_relaxed);
        gTrack.store(true, std::memory_order_relaxed);
        s.processBuffer(in, out, 32);
        const double y0 = s.processFullNewton(0.5);
        gTrack.store(false, std::memory_order_relaxed);
        if (gAllocs.load(std::memory_order_relaxed) != 0) {
            std::cerr << "PROBE_FAIL: " << label << " RT allocs=" << gAllocs.load() << "\n";
            ok = false;
        }
        if (y0 != 0.0) {
            std::cerr << "PROBE_FAIL: " << label << " processFullNewton returned " << y0 << "\n";
            ok = false;
        }
        for (int i = 0; i < 32; ++i) {
            if (out[i] != 0.0) {
                std::cerr << "PROBE_FAIL: " << label << " out[" << i << "]=" << out[i] << "\n";
                ok = false;
                break;
            }
        }
    };

    { gmkdk::Config bad = cfgValid; bad.nv = 65; checkInvalidPrepareResets("nv_gt_64", bad, kFs); }
    { gmkdk::Config bad = cfgValid; bad.nv = -1; checkInvalidPrepareResets("nv_neg", bad, kFs); }
    { gmkdk::Config bad = cfgValid; bad.M = 0; checkInvalidPrepareResets("M_zero", bad, kFs); }
    { gmkdk::Config bad = cfgValid; bad.ns = -1; checkInvalidPrepareResets("ns_neg", bad, kFs); }
    { gmkdk::Config bad = cfgValid; bad.dev[0].kind = 99; checkInvalidPrepareResets("bad_dev_kind", bad, kFs); }
    { gmkdk::Config bad = cfgValid; checkInvalidPrepareResets("bad_fs_zero", bad, 0.0); }
    { gmkdk::Config bad = cfgValid; bad.dev[0].k = 2; checkInvalidPrepareResets("bad_dev_k_oob", bad, kFs); }

    return ok ? 0 : 1;
}
""",
            encoding="utf-8",
        )
        out_bin = self.tmpdir / "probe_w7_t2_asan"
        cmd = [
            "g++", "-std=c++17", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            f"-I{self.tmpdir}", f"-I{TEMPLATES_DIR}", f"-I{HERE}",
            "-DS13A_DISABLE_ALLOC_HOOK",
            str(probe_cpp), "-lm", "-o", str(out_bin),
        ]
        comp = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(comp.returncode, 0, f"Hardening probe compile failed:\n{comp.stderr}")
        env = os.environ.copy()
        env.update({"UBSAN_OPTIONS": "print_stacktrace=1:halt_on_error=1", "ASAN_OPTIONS": "detect_leaks=1:halt_on_error=1"})
        run = subprocess.run([str(out_bin)], capture_output=True, text=True, env=env, check=False, timeout=60)
        self.assertEqual(run.returncode, 0, f"Hardening probe failed (rc={run.returncode}):\n{run.stdout}\n{run.stderr}")
        self.assertNotIn("runtime error:", run.stderr)
        self.assertNotIn("ERROR: AddressSanitizer", run.stderr)
        self.assertNotIn("ERROR: LeakSanitizer", run.stderr)

    def test_05_findings_no_local_paths(self) -> None:
        findings = HERE / "FINDINGS.md"
        self.assertTrue(findings.is_file(), f"Missing FINDINGS.md: {findings}")
        text = findings.read_text(encoding="utf-8")
        for forbidden in ("/home/", "/tmp/", "file://", "/working_dir/"):
            self.assertNotIn(forbidden, text, f"Forbidden local path literal '{forbidden}' found in FINDINGS.md")

    def test_06_w11_t2_extreme_double_and_config_guards(self) -> None:
        if not self.ready:
            self.fail("TDD RED: solver header and/or benchmark source do not exist yet")
        probe_cpp = self.tmpdir / "probe_w11_t2_extreme_guards.cpp"
        probe_cpp.write_text(
            r"""
#include <atomic>
#include <cfloat>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <new>
#include <vector>

#ifndef S13A_DISABLE_ALLOC_HOOK
static std::atomic<bool> gTrack{false};
static std::atomic<long> gAllocs{0};
void* operator new(std::size_t sz) {
    if (gTrack.load(std::memory_order_relaxed)) gAllocs.fetch_add(1, std::memory_order_relaxed);
    void* p = std::malloc(sz == 0 ? 1 : sz);
    if (!p) throw std::bad_alloc();
    return p;
}
void* operator new[](std::size_t sz) {
    if (gTrack.load(std::memory_order_relaxed)) gAllocs.fetch_add(1, std::memory_order_relaxed);
    void* p = std::malloc(sz == 0 ? 1 : sz);
    if (!p) throw std::bad_alloc();
    return p;
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }
#else
static std::atomic<bool> gTrack{false};
static std::atomic<long> gAllocs{0};
#endif

#include "gmk_dk_runtime.h"
#include "discrete_preamp_dk.h"
#define private public
#include "schur_block_solver.h"
#undef private

static gmkdk::Config makeValidSmallCfg() {
    gmkdk::Config c{};
    c.name = "VALID_2P";
    c.M = 2; c.ns = 1; c.nv = 2; c.npotgroups = 0;
    c.G0.push_back({0, 0, 1.0 / 100.0 + 1.0 / 1000.0});
    c.G0.push_back({1, 1, 2.0 / 1000.0});
    c.G0.push_back({0, 1, -1.0 / 1000.0});
    c.G0.push_back({1, 0, -1.0 / 1000.0});
    c.bu.push_back({0, 0, 1.0 / 100.0});
    c.d.push_back({1, 0, 1.0});
    c.U.push_back({0, 0, 1.0});
    c.Q.push_back({0, 0, 1e-8});
    c.Nv.push_back({0, 0, 1.0}); c.Ni.push_back({0, 0, 1.0});
    c.Nv.push_back({1, 1, 1.0}); c.Ni.push_back({1, 1, 1.0});
    gmkdk::Dev d0{}; d0.kind = 0; d0.k = 0; d0.p[0] = 2.52e-9; d0.p[1] = 1.752;
    gmkdk::Dev d1{}; d1.kind = 0; d1.k = 1; d1.p[0] = 2.52e-9; d1.p[1] = 1.752;
    c.dev.push_back(d0); c.dev.push_back(d1);
    return c;
}

static int gFails = 0;
static void fail(const char* msg) {
    std::cerr << "PROBE_FAIL: " << msg << "\n";
    ++gFails;
}

int main() {
    constexpr double kFs = 96000.0;
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const double pinf = std::numeric_limits<double>::infinity();
    const double ninf = -pinf;
    const double dmax2 = DBL_MAX * 0.5;
    const double denorm = std::numeric_limits<double>::denorm_min();
    const gmkdk::Config cfgValid = makeValidSmallCfg();

    // ------------------------------------------------------------------
    // 1. Extreme signal inputs through processBuffer / processBlock / processFullNewton
    // ------------------------------------------------------------------
    {
        gmkrd::SchurBlockSolver<32> s;
        if (!s.prepare(cfgValid, kFs, nullptr)) fail("prepare(cfgValid) failed");

        const double extremes[] = {
            1e308, -1e308, dmax2, -dmax2, denorm, -denorm, 1e-320, -1e-320,
            qnan, pinf, ninf, 0.0
        };
        double inBuf[32]{};
        double outBuf[32]{};
        for (int i = 0; i < 32; ++i) inBuf[i] = extremes[i % 12];

        gAllocs.store(0, std::memory_order_relaxed);
        gTrack.store(true, std::memory_order_relaxed);
        s.processBuffer(inBuf, outBuf, 32);
        // Also test len > BlockSize path
        double bigIn[64]{}, bigOut[64]{};
        for (int i = 0; i < 64; ++i) bigIn[i] = extremes[i % 12];
        s.processBlock(bigIn, bigOut, 64);
        // Direct processFullNewton calls
        for (double x : extremes) {
            const double y = s.processFullNewton(x);
            if (!std::isfinite(y)) fail("processFullNewton returned non-finite on extreme input");
        }
        // Null/zero/negative lengths
        s.processBuffer(nullptr, outBuf, 8);
        s.processBuffer(inBuf, nullptr, 8);
        s.processBuffer(inBuf, outBuf, 0);
        s.processBuffer(inBuf, outBuf, -5);
        s.processBlock(inBuf, outBuf, 0);
        s.processBlock(inBuf, outBuf, -1);
        gTrack.store(false, std::memory_order_relaxed);

        if (gAllocs.load(std::memory_order_relaxed) != 0) fail("RT allocs != 0 on extreme signals");
        for (int i = 0; i < 32; ++i) {
            if (!std::isfinite(outBuf[i])) fail("processBuffer output non-finite on extreme signals");
        }
        for (int i = 0; i < 64; ++i) {
            if (!std::isfinite(bigOut[i])) fail("processBlock(len>B) output non-finite on extreme signals");
        }
        for (double sv : s.states()) {
            if (!std::isfinite(sv)) fail("state corrupted to non-finite after extreme signals");
        }
        for (double vv : s.ports()) {
            if (!std::isfinite(vv)) fail("port voltage corrupted to non-finite after extreme signals");
        }

        // Recovery: normal sine after extreme inputs must stay finite
        for (int i = 0; i < 32; ++i) inBuf[i] = 0.05 * std::sin(0.1 * double(i));
        s.processBuffer(inBuf, outBuf, 32);
        for (int i = 0; i < 32; ++i) {
            if (!std::isfinite(outBuf[i])) fail("recovery output non-finite after extreme signals");
        }
    }

    // ------------------------------------------------------------------
    // 2. Extreme setter inputs (theta, residTol)
    // ------------------------------------------------------------------
    {
        gmkrd::SchurBlockSolver<32> s;
        s.setTheta(qnan);
        if (!std::isfinite(s.theta()) || s.theta() < 0.0) fail("setTheta(NaN) accepted");
        s.setTheta(pinf);
        if (!std::isfinite(s.theta()) || s.theta() < 0.0) fail("setTheta(+Inf) accepted");
        s.setTheta(ninf);
        if (!std::isfinite(s.theta()) || s.theta() < 0.0) fail("setTheta(-Inf) accepted");
        s.setTheta(-1.0);
        if (!std::isfinite(s.theta()) || s.theta() < 0.0) fail("setTheta(-1) accepted");

        s.setResidualTol(qnan);
        if (!std::isfinite(s.residualTol()) || s.residualTol() <= 0.0) fail("setResidualTol(NaN) accepted");
        s.setResidualTol(pinf);
        if (!std::isfinite(s.residualTol()) || s.residualTol() <= 0.0) fail("setResidualTol(+Inf) accepted");
        s.setResidualTol(-1.0);
        if (!std::isfinite(s.residualTol()) || s.residualTol() <= 0.0) fail("setResidualTol(-1) accepted");
        s.setResidualTol(0.0);
        if (!std::isfinite(s.residualTol()) || s.residualTol() <= 0.0) fail("setResidualTol(0) accepted");
    }

    // ------------------------------------------------------------------
    // 3. Invalid / extreme prepare() configs must fail closed & reset state
    // ------------------------------------------------------------------
    auto checkBadPrepare = [&](const char* label, const gmkdk::Config& badCfg, double badFs, const double* potx = nullptr) {
        gmkrd::SchurBlockSolver<32> s;
        if (!s.prepare(cfgValid, kFs, nullptr)) { fail(label); return; }
        if (s.prepare(badCfg, badFs, potx)) {
            std::cerr << "PROBE_FAIL: " << label << " prepare() returned true\n";
            ++gFails;
            return;
        }
        if (s.nv != 0 || s.ns != 0 || s.M != 0 || s.nr != 0 || s.dcok || s.schurReady || s.supportsConfig()) {
            std::cerr << "PROBE_FAIL: " << label << " stale state after failed prepare\n";
            ++gFails;
            return;
        }
        double in[8]{0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8};
        double out[8]{9.0, 9.0, 9.0, 9.0, 9.0, 9.0, 9.0, 9.0};
        s.processBuffer(in, out, 8);
        for (int i = 0; i < 8; ++i) {
            if (out[i] != 0.0) {
                std::cerr << "PROBE_FAIL: " << label << " out[" << i << "] != 0.0\n";
                ++gFails;
                break;
            }
        }
    };

    // Extreme fs
    checkBadPrepare("fs_1e308", cfgValid, 1e308);
    checkBadPrepare("fs_dmax2", cfgValid, dmax2);
    checkBadPrepare("fs_subnormal", cfgValid, 1e-320);
    checkBadPrepare("fs_nan", cfgValid, qnan);
    checkBadPrepare("fs_pinf", cfgValid, pinf);
    checkBadPrepare("fs_ninf", cfgValid, ninf);
    checkBadPrepare("fs_neg", cfgValid, -96000.0);
    checkBadPrepare("fs_zero", cfgValid, 0.0);

    // Non-finite config scalars
    { gmkdk::Config b = cfgValid; b.gshift = qnan; checkBadPrepare("gshift_nan", b, kFs); }
    { gmkdk::Config b = cfgValid; b.gshift = pinf; checkBadPrepare("gshift_inf", b, kFs); }
    { gmkdk::Config b = cfgValid; b.dcOutSubtract = qnan; checkBadPrepare("dcOutSubtract_nan", b, kFs); }

    // Triplet non-finite values & OOB indices
    { gmkdk::Config b = cfgValid; b.G0[0].v = qnan; checkBadPrepare("G0_nan", b, kFs); }
    { gmkdk::Config b = cfgValid; b.G0[0].v = 1e308; checkBadPrepare("G0_1e308", b, kFs); }
    { gmkdk::Config b = cfgValid; b.G0[0].r = 2; checkBadPrepare("G0_r_oob", b, kFs); }
    { gmkdk::Config b = cfgValid; b.G0[0].c = -1; checkBadPrepare("G0_c_neg", b, kFs); }
    { gmkdk::Config b = cfgValid; b.U[0].v = pinf; checkBadPrepare("U_inf", b, kFs); }
    { gmkdk::Config b = cfgValid; b.U[0].c = 1; checkBadPrepare("U_c_oob", b, kFs); }
    { gmkdk::Config b = cfgValid; b.Q[0].v = qnan; checkBadPrepare("Q_nan", b, kFs); }
    { gmkdk::Config b = cfgValid; b.Nv[0].v = pinf; checkBadPrepare("Nv_inf", b, kFs); }
    { gmkdk::Config b = cfgValid; b.Ni[0].v = ninf; checkBadPrepare("Ni_ninf", b, kFs); }
    { gmkdk::Config b = cfgValid; b.bu[0].v = qnan; checkBadPrepare("bu_nan", b, kFs); }
    { gmkdk::Config b = cfgValid; b.d[0].v = pinf; checkBadPrepare("d_inf", b, kFs); }

    // Potentiometer edge cases
    {
        gmkdk::Config b = cfgValid;
        b.npotgroups = 1;
        b.pot0 = {0.5};
        gmkdk::Pot p{}; p.group = 0; p.a = 0; p.b = 1; p.tot = 0.0; p.hi = 0;
        b.pots.push_back(p);
        checkBadPrepare("pot_tot_zero", b, kFs);
    }
    {
        gmkdk::Config b = cfgValid;
        b.npotgroups = 1;
        b.pot0 = {0.5};
        double badPot[1] = {qnan};
        checkBadPrepare("potx_nan", b, kFs, badPot);
    }

    // Degenerate device parameters
    { gmkdk::Config b = cfgValid; b.dev[0].p[0] = 0.0; checkBadPrepare("diode_IS_zero", b, kFs); }
    { gmkdk::Config b = cfgValid; b.dev[0].p[0] = -1e-9; checkBadPrepare("diode_IS_neg", b, kFs); }
    { gmkdk::Config b = cfgValid; b.dev[0].p[0] = 1e-320; checkBadPrepare("diode_IS_subnormal", b, kFs); }
    { gmkdk::Config b = cfgValid; b.dev[0].p[1] = 0.0; checkBadPrepare("diode_N_zero", b, kFs); }
    { gmkdk::Config b = cfgValid; b.dev[0].p[1] = qnan; checkBadPrepare("diode_N_nan", b, kFs); }
    { gmkdk::Config b = cfgValid; b.dev[0].p[1] = 1e-320; checkBadPrepare("diode_N_subnormal", b, kFs); }
    {
        gmkdk::Config b = cfgValid;
        b.dev.clear();
        gmkdk::Dev d{}; d.kind = 1; d.k = 0;
        d.p[0] = 1e-14; d.p[1] = 0.0; d.p[2] = 1.0; d.p[3] = 1.0; d.p[4] = 1.0;
        b.dev.push_back(d);
        checkBadPrepare("bjt_BF_zero", b, kFs);
    }
    {
        gmkdk::Config b = cfgValid;
        b.dev.clear();
        gmkdk::Dev d{}; d.kind = 2; d.k = 0; d.p[0] = 0.0; d.p[1] = 1.0;
        b.dev.push_back(d);
        checkBadPrepare("core_ls_zero", b, kFs);
    }
    {
        gmkdk::Config b = cfgValid;
        b.dev.clear();
        gmkdk::Dev d{}; d.kind = 3; d.k = 0;
        d.p[0] = -2.0; d.p[1] = 1e-3; d.p[2] = 0.0; d.p[3] = 0.0; d.p[4] = 1.0;
        b.dev.push_back(d);
        checkBadPrepare("jfet_is_zero", b, kFs);
    }

    // ------------------------------------------------------------------
    // 4. refreshJFull partial / subnormal / NaN failure must clear luValid_
    // ------------------------------------------------------------------
    {
        gmkrd::SchurBlockSolver<32> s;
        if (!s.prepare(cfgValid, kFs, nullptr)) fail("prepare(cfgValid) for refreshJFull failed");
        s.Ji_ = {qnan, 0.0, 0.0, 1.0};
        s.luValid_ = true;
        s.refreshJFull();
        if (s.luValid_) fail("NaN refreshJFull left luValid_ == true");

        s.Km_ = {0.0, 0.0, 0.0, 0.0};
        s.Ji_ = {1e-320, 0.0, 0.0, 1.0};
        // Force pivot to be subnormal directly by setting Km to offset -1.0? Use inf in Ji_
        s.Km_ = {1.0, 0.0, 0.0, 1.0};
        s.Ji_ = {pinf, 0.0, 0.0, 1.0};
        s.luValid_ = true;
        s.refreshJFull();
        if (s.luValid_) fail("Inf refreshJFull left luValid_ == true");
    }

    return gFails == 0 ? 0 : 1;
}
""",
            encoding="utf-8",
        )
        out_bin = self.tmpdir / "probe_w11_t2_asan"
        cmd = [
            "g++", "-std=c++17", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            f"-I{self.tmpdir}", f"-I{TEMPLATES_DIR}", f"-I{HERE}",
            "-DS13A_DISABLE_ALLOC_HOOK",
            str(probe_cpp), "-lm", "-o", str(out_bin),
        ]
        comp = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(comp.returncode, 0, f"W11-T2 extreme probe compile failed:\n{comp.stderr}")
        env = os.environ.copy()
        env.update({"UBSAN_OPTIONS": "print_stacktrace=1:halt_on_error=1", "ASAN_OPTIONS": "detect_leaks=1:halt_on_error=1"})
        run = subprocess.run([str(out_bin)], capture_output=True, text=True, env=env, check=False, timeout=60)
        self.assertEqual(run.returncode, 0, f"W11-T2 extreme probe failed (rc={run.returncode}):\n{run.stdout}\n{run.stderr}")
        self.assertNotIn("runtime error:", run.stderr)
        self.assertNotIn("ERROR: AddressSanitizer", run.stderr)
        self.assertNotIn("ERROR: LeakSanitizer", run.stderr)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
