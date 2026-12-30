"""Standalone contract, C++17 compile/runtime, ASan/UBSan, and mutation-kill tests for templates/gmk_reset_guard.h."""

from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
HEADER_PATH = KIT_DIR / "templates" / "gmk_reset_guard.h"

FORBIDDEN_TOKENS = (
    "/working_dir/",
    "/tmp/",
    "/home/",
    "file://",
    "pytest",
)

CPP_HARNESS = r'''
// Simulate <windows.h> min/max macros before including the header under test.
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))

#include "gmk_reset_guard.h"

#include <atomic>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <new>
#include <vector>

#if defined(__SANITIZE_ADDRESS__)
#define GMK_TEST_HAS_ASAN 1
#elif defined(__has_feature)
#if __has_feature(address_sanitizer)
#define GMK_TEST_HAS_ASAN 1
#else
#define GMK_TEST_HAS_ASAN 0
#endif
#else
#define GMK_TEST_HAS_ASAN 0
#endif

namespace {

#if !GMK_TEST_HAS_ASAN
std::atomic<bool> g_track_alloc{false};
std::atomic<std::int64_t> g_alloc_count{0};
std::atomic<std::int64_t> g_free_count{0};

void reset_alloc_counters() noexcept {
    g_alloc_count.store(0, std::memory_order_relaxed);
    g_free_count.store(0, std::memory_order_relaxed);
}

#if defined(_MSC_VER)
#define GMK_TEST_NOINLINE __declspec(noinline)
#elif defined(__GNUC__) || defined(__clang__)
#define GMK_TEST_NOINLINE __attribute__((noinline))
#else
#define GMK_TEST_NOINLINE
#endif

GMK_TEST_NOINLINE void* tracked_malloc(std::size_t n) {
    if (g_track_alloc.load(std::memory_order_relaxed)) {
        g_alloc_count.fetch_add(1, std::memory_order_relaxed);
    }
    return std::malloc(n == 0 ? 1 : n);
}

GMK_TEST_NOINLINE void tracked_free(void* p) noexcept {
    if (!p) return;
    if (g_track_alloc.load(std::memory_order_relaxed)) {
        g_free_count.fetch_add(1, std::memory_order_relaxed);
    }
    std::free(p);
}
#endif

} // namespace

#if !GMK_TEST_HAS_ASAN
void* operator new(std::size_t n) {
    void* p = tracked_malloc(n);
    if (!p) throw std::bad_alloc();
    return p;
}
void* operator new[](std::size_t n) {
    void* p = tracked_malloc(n);
    if (!p) throw std::bad_alloc();
    return p;
}
void* operator new(std::size_t n, const std::nothrow_t&) noexcept {
    return tracked_malloc(n);
}
void* operator new[](std::size_t n, const std::nothrow_t&) noexcept {
    return tracked_malloc(n);
}
void operator delete(void* p) noexcept { tracked_free(p); }
void operator delete[](void* p) noexcept { tracked_free(p); }
void operator delete(void* p, std::size_t) noexcept { tracked_free(p); }
void operator delete[](void* p, std::size_t) noexcept { tracked_free(p); }
void operator delete(void* p, const std::nothrow_t&) noexcept { tracked_free(p); }
void operator delete[](void* p, const std::nothrow_t&) noexcept { tracked_free(p); }
#endif

namespace {

using gmkguard::BUG_ALL_STALE;
using gmkguard::BUG_STALE_CAPACITOR;
using gmkguard::BUG_STALE_NEWTON;
using gmkguard::BUG_STALE_OVERSAMPLER;
using gmkguard::BUG_STALE_SIDECHAIN;
using gmkguard::ResetAuditReport;
using gmkguard::ResetScenarioResult;
using gmkguard::RudeTubeReferenceStage;
using gmkguard::evaluateDiff;
using gmkguard::fillHotBurst;
using gmkguard::fillProbeSignal;
using gmkguard::runResetAudit;

constexpr double kSampleRate = 48000.0;
constexpr double kParityThresholdDb = -160.0;
constexpr double kBuggyFireThresholdDb = -60.0;

struct ToyStatefulStage {
    explicit ToyStatefulStage(bool leaky = false) : leaky_(leaky) {}

    void prepare(double sr) noexcept {
        coeff_ = (sr > 1.0 && std::isfinite(sr)) ? (1.0 / (1.0 + 0.005 * sr)) : 0.01;
        reset();
    }

    void reset() noexcept {
        if (!leaky_) {
            state_ = 0.0;
        }
    }

    double processSample(double x) noexcept {
        state_ += coeff_ * (x - state_);
        return 0.5 * x + 0.5 * state_;
    }

    bool leaky_ = false;
    double coeff_ = 0.01;
    double state_ = 0.0;
};

bool check_reference_audit() {
    const ResetAuditReport report = runResetAudit(
        []() { return RudeTubeReferenceStage(kSampleRate); },
        kSampleRate,
        kParityThresholdDb
    );

    if (!report.coldVsRestart.allFinite ||
        !report.coldVsRestart.passed ||
        report.coldVsRestart.maxAbsDiff != 0.0 ||
        !(report.coldVsRestart.nullDb == -std::numeric_limits<double>::infinity())) {
        std::fprintf(stderr,
                     "[FAIL:COLD_RESTART] maxAbsDiff=%.12g nullDb=%.6g finite=%d passed=%d\n",
                     report.coldVsRestart.maxAbsDiff,
                     report.coldVsRestart.nullDb,
                     report.coldVsRestart.allFinite ? 1 : 0,
                     report.coldVsRestart.passed ? 1 : 0);
        return false;
    }

    if (!report.idempotence.allFinite ||
        !report.idempotence.passed ||
        report.idempotence.maxAbsDiff != 0.0 ||
        !(report.idempotence.nullDb == -std::numeric_limits<double>::infinity())) {
        std::fprintf(stderr,
                     "[FAIL:IDEMPOTENCE] maxAbsDiff=%.12g nullDb=%.6g finite=%d passed=%d\n",
                     report.idempotence.maxAbsDiff,
                     report.idempotence.nullDb,
                     report.idempotence.allFinite ? 1 : 0,
                     report.idempotence.passed ? 1 : 0);
        return false;
    }

    if (!report.poisonConfirmed ||
        !report.nanRecovery.allFinite ||
        !report.nanRecovery.passed ||
        report.nanRecovery.maxAbsDiff != 0.0 ||
        !(report.nanRecovery.nullDb == -std::numeric_limits<double>::infinity())) {
        std::fprintf(stderr,
                     "[FAIL:NAN_RECOVERY] poison=%d maxAbsDiff=%.12g nullDb=%.6g finite=%d passed=%d\n",
                     report.poisonConfirmed ? 1 : 0,
                     report.nanRecovery.maxAbsDiff,
                     report.nanRecovery.nullDb,
                     report.nanRecovery.allFinite ? 1 : 0,
                     report.nanRecovery.passed ? 1 : 0);
        return false;
    }

    if (!report.allPassed()) {
        std::fprintf(stderr, "[FAIL:ALL_PASSED] allPassed() returned false\n");
        return false;
    }

    return true;
}

bool check_negative_controls() {
    std::vector<double> hot(2048, 0.0);
    std::vector<double> probe(1024, 0.0);
    fillHotBurst(hot, kSampleRate);
    fillProbeSignal(probe, kSampleRate);

    RudeTubeReferenceStage cold(kSampleRate);
    std::vector<double> refOut(probe.size(), 0.0);
    for (std::size_t i = 0; i < probe.size(); ++i) {
        refOut[i] = cold.processSample(probe[i]);
    }

    auto runBugMask = [&](std::uint32_t mask) -> ResetScenarioResult {
        RudeTubeReferenceStage st(kSampleRate);
        for (double s : hot) {
            (void)st.processSample(s);
        }
        st.resetBuggyStale(mask);
        std::vector<double> out(probe.size(), 0.0);
        for (std::size_t i = 0; i < probe.size(); ++i) {
            out[i] = st.processSample(probe[i]);
        }
        return evaluateDiff(refOut, out, kParityThresholdDb);
    };

    const ResetScenarioResult allRes = runBugMask(BUG_ALL_STALE);
    if (!allRes.allFinite || allRes.passed || !std::isfinite(allRes.nullDb) ||
        !(allRes.nullDb > kBuggyFireThresholdDb)) {
        std::fprintf(stderr,
                     "[FAIL:NEG_ALL_STALE] maxAbsDiff=%.12g nullDb=%.6g finite=%d passed=%d\n",
                     allRes.maxAbsDiff,
                     allRes.nullDb,
                     allRes.allFinite ? 1 : 0,
                     allRes.passed ? 1 : 0);
        return false;
    }

    struct MaskCase {
        const char* name;
        std::uint32_t mask;
    };
    const MaskCase cases[4] = {
        {"BUG_STALE_CAPACITOR", BUG_STALE_CAPACITOR},
        {"BUG_STALE_SIDECHAIN", BUG_STALE_SIDECHAIN},
        {"BUG_STALE_OVERSAMPLER", BUG_STALE_OVERSAMPLER},
        {"BUG_STALE_NEWTON", BUG_STALE_NEWTON},
    };
    for (const auto& c : cases) {
        const ResetScenarioResult r = runBugMask(c.mask);
        if (r.passed || !(r.maxAbsDiff > 0.0) || !r.allFinite) {
            std::fprintf(stderr,
                         "[FAIL:NEG_SINGLE] %s maxAbsDiff=%.12g nullDb=%.6g finite=%d passed=%d\n",
                         c.name,
                         r.maxAbsDiff,
                         r.nullDb,
                         r.allFinite ? 1 : 0,
                         r.passed ? 1 : 0);
            return false;
        }
    }

    std::printf("OK negative_controls all_stale=%.2f dB\n", allRes.nullDb);
    return true;
}

bool check_generic_reusability() {
    const ResetAuditReport good = runResetAudit(
        []() { return ToyStatefulStage(false); },
        kSampleRate,
        kParityThresholdDb
    );
    if (!good.allPassed() || good.coldVsRestart.maxAbsDiff != 0.0 ||
        good.idempotence.maxAbsDiff != 0.0 || good.nanRecovery.maxAbsDiff != 0.0 ||
        !good.poisonConfirmed) {
        std::fprintf(stderr, "[FAIL:GENERIC_GOOD] ToyStatefulStage(clean) failed audit\n");
        return false;
    }

    const ResetAuditReport bad = runResetAudit(
        []() { return ToyStatefulStage(true); },
        kSampleRate,
        kParityThresholdDb
    );
    if (bad.coldVsRestart.passed || bad.allPassed() || !(bad.coldVsRestart.maxAbsDiff > 0.0)) {
        std::fprintf(stderr,
                     "[FAIL:GENERIC_BAD] ToyStatefulStage(leaky) unexpectedly passed (diff=%.12g)\n",
                     bad.coldVsRestart.maxAbsDiff);
        return false;
    }

    return true;
}

bool check_rt_safety() {
#if !GMK_TEST_HAS_ASAN
    RudeTubeReferenceStage st(kSampleRate);
    double sink = 0.0;

    reset_alloc_counters();
    g_track_alloc.store(true, std::memory_order_relaxed);
    st.reset();
    for (int i = 0; i < 512; ++i) {
        sink += st.processSample(0.25 * std::sin(0.05 * static_cast<double>(i)));
    }
    st.reset();
    sink += st.processSample(0.1);
    g_track_alloc.store(false, std::memory_order_relaxed);

    const std::int64_t a = g_alloc_count.load(std::memory_order_relaxed);
    const std::int64_t f = g_free_count.load(std::memory_order_relaxed);
    if (!std::isfinite(sink) || a != 0 || f != 0) {
        std::fprintf(stderr, "[FAIL:RT_ALLOC] allocs=%lld frees=%lld finite=%d\n",
                     static_cast<long long>(a),
                     static_cast<long long>(f),
                     std::isfinite(sink) ? 1 : 0);
        return false;
    }
#endif
    return true;
}

} // namespace

int main() {
    if (!check_reference_audit()) return 2;
    if (!check_negative_controls()) return 3;
    if (!check_generic_reusability()) return 4;
    if (!check_rt_safety()) return 5;
    std::printf("ALL_CHECKS_PASSED\n");
    return 0;
}
'''


def _find_cpp17_compiler():
    """Return (kind, exe) for available C++17 compiler, or (None, None)."""
    for name in ("g++", "clang++"):
        exe = shutil.which(name)
        if exe:
            return ("posix", exe)
    cl_exe = shutil.which("cl")
    if cl_exe:
        return ("msvc", cl_exe)
    return (None, None)


def _compile_harness(
    header_dir: Path,
    tmp_dir: Path,
    sanitizers: bool = False,
) -> tuple[subprocess.CompletedProcess, Path]:
    kind, exe = _find_cpp17_compiler()
    if kind is None:
        raise unittest.SkipTest("No C++17 compiler (g++, clang++, cl) available")
    if sanitizers and kind != "posix":
        raise unittest.SkipTest("ASan/UBSan test requires POSIX g++ or clang++")

    src = tmp_dir / "harness.cpp"
    src.write_text(CPP_HARNESS, encoding="utf-8")

    if kind == "msvc":
        out_exe = tmp_dir / "harness.exe"
        obj_file = tmp_dir / "harness.obj"
        cmd = [
            exe, "/nologo", "/std:c++17", "/O2", "/W4", "/WX", "/EHsc",
            f"/I{header_dir}", str(src), f"/Fo:{obj_file}", f"/Fe:{out_exe}",
        ]
    else:
        out_exe = tmp_dir / ("harness_asan" if sanitizers else "harness")
        cmd = [
            exe, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
        ]
        if sanitizers:
            cmd.extend(["-fsanitize=address,undefined", "-fno-omit-frame-pointer"])
        cmd.extend([f"-I{header_dir}", str(src), "-o", str(out_exe)])

    comp = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    return comp, out_exe


def _run_exe(exe: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(exe)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


def _asan_runtime_available(tmp_dir: Path) -> bool:
    kind, exe = _find_cpp17_compiler()
    if kind != "posix":
        return False
    probe = tmp_dir / "asan_probe.cpp"
    probe_bin = tmp_dir / "asan_probe"
    probe.write_text("int main() { return 0; }\n", encoding="utf-8")
    comp = subprocess.run(
        [
            exe, "-std=c++17", "-fsanitize=address,undefined",
            "-fno-omit-frame-pointer", str(probe), "-o", str(probe_bin),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    return comp.returncode == 0


class TestGmkResetGuard(unittest.TestCase):
    def test_static_header_hygiene(self) -> None:
        self.assertTrue(HEADER_PATH.is_file(), f"Missing header template: {HEADER_PATH}")
        raw = HEADER_PATH.read_bytes()
        size = len(raw)
        self.assertGreater(size, 2_000, f"Header unexpectedly small: {size} bytes")
        self.assertLessEqual(size, 30_000, f"Header exceeds 30 KB budget: {size} bytes")

        non_ascii = sum(1 for b in raw if b >= 128)
        self.assertEqual(
            non_ascii,
            0,
            f"Header must be pure ASCII (MSVC C4819 safety), found {non_ascii} non-ASCII byte(s)",
        )

        text = raw.decode("ascii")
        self.assertIn("#pragma once", text)
        self.assertIn("namespace gmkguard", text)
        self.assertNotIn('#include "..', text, "Header must be standalone with no relative '..' includes")
        self.assertIsNone(re.search(r"\bM_PI\b", text), "Header must not rely on non-standard M_PI")
        for tok in FORBIDDEN_TOKENS:
            self.assertNotIn(tok, text, f"Header contains forbidden token: {tok!r}")
        self.assertIsNone(
            re.search(r"\bstd::max\s*\(", text),
            "Bare std::max( found; wrap as (std::max)(...) for <windows.h> macro safety",
        )
        self.assertIsNone(
            re.search(r"\bstd::min\s*\(", text),
            "Bare std::min( found; wrap as (std::min)(...) for <windows.h> macro safety",
        )

    def test_cpp17_strict_compile_windows_macros_and_audit_scenarios(self) -> None:
        self.assertTrue(HEADER_PATH.is_file(), f"Missing header template: {HEADER_PATH}")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            comp, out_exe = _compile_harness(HEADER_PATH.parent, tmp, sanitizers=False)
            self.assertEqual(
                comp.returncode,
                0,
                f"C++17 strict compile failed (rc={comp.returncode}):\n"
                f"STDOUT:\n{comp.stdout}\nSTDERR:\n{comp.stderr}",
            )
            run = _run_exe(out_exe)
            self.assertEqual(
                run.returncode,
                0,
                f"Harness failed (rc={run.returncode}):\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}",
            )
            self.assertIn("ALL_CHECKS_PASSED", run.stdout)

    def test_asan_ubsan_clean(self) -> None:
        self.assertTrue(HEADER_PATH.is_file(), f"Missing header template: {HEADER_PATH}")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            if not _asan_runtime_available(tmp):
                self.skipTest("ASan/UBSan runtime not available on this host")
            comp, out_exe = _compile_harness(HEADER_PATH.parent, tmp, sanitizers=True)
            self.assertEqual(
                comp.returncode,
                0,
                f"ASan/UBSan compile failed (rc={comp.returncode}):\n"
                f"STDOUT:\n{comp.stdout}\nSTDERR:\n{comp.stderr}",
            )
            run = _run_exe(out_exe)
            self.assertEqual(
                run.returncode,
                0,
                f"ASan/UBSan run failed (rc={run.returncode}):\n"
                f"STDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}",
            )
            self.assertIn("ALL_CHECKS_PASSED", run.stdout)

    def _run_mutant(self, old_snippet: str, new_snippet: str, expected_diag: str) -> None:
        self.assertTrue(HEADER_PATH.is_file(), f"Missing header template: {HEADER_PATH}")
        orig = HEADER_PATH.read_text(encoding="utf-8")
        count = orig.count(old_snippet)
        self.assertEqual(
            count,
            1,
            f"Expected exactly 1 match for mutant target {old_snippet!r}, got {count}",
        )
        mutated = orig.replace(old_snippet, new_snippet, 1)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "gmk_reset_guard.h").write_text(mutated, encoding="utf-8")
            comp, out_exe = _compile_harness(tmp, tmp, sanitizers=False)
            self.assertEqual(
                comp.returncode,
                0,
                f"Mutant failed to compile (false compile kill, rc={comp.returncode}):\n"
                f"STDOUT:\n{comp.stdout}\nSTDERR:\n{comp.stderr}",
            )
            run = _run_exe(out_exe)
            combined = run.stdout + "\n" + run.stderr
            self.assertNotEqual(
                run.returncode,
                0,
                f"Mutant survived! Expected {expected_diag!r} failure.\nOUTPUT:\n{combined}",
            )
            self.assertIn(
                expected_diag,
                combined,
                f"Mutant failed with wrong diagnostic (expected {expected_diag!r}):\n{combined}",
            )

    def test_mutation_kill_skip_sidechain_reset(self) -> None:
        self._run_mutant(
            "        scEnvFast_ = 0.0;\n        scEnvSlow_ = 0.0;\n        scGrV_ = 0.0;",
            "        // mutant: skipped sidechain reset",
            "[FAIL:COLD_RESTART]",
        )

    def test_mutation_kill_skip_oversampler_reset(self) -> None:
        self._run_mutant(
            "        osUpHist_.fill(0.0);\n        osDownHist_.fill(0.0);",
            "        // mutant: skipped oversampler delay reset",
            "[FAIL:COLD_RESTART]",
        )

    def test_mutation_kill_skip_newton_guess_reset(self) -> None:
        self._run_mutant(
            "        // 4. Newton-Raphson warm-start guess & diagnostics\n        newtonVGuess_ = kQuiescentNewtonGuess;",
            "        // 4. Newton-Raphson warm-start guess & diagnostics\n        // mutant: skipped newton warm-start reset",
            "[FAIL:COLD_RESTART]",
        )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
