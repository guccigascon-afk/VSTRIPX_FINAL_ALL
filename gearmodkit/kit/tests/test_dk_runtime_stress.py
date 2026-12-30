"""Standalone adversarial stress gate (S1-S5, s11c overload recovery, ASan/UBSan, 4/4 mutation kills) for gmk_dk_runtime.h.

Promotes the core invariants from rd/vstripx_stress/ into kit/tests/ with zero
dependency on rd/ or fixtures/ so it runs inside both the full repo and the
slim portable zip. Pure stdlib unittest (0 pytest, 0 numpy, 0 bare open()).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
GMK_PY = KIT_DIR / "tools" / "gmk.py"
TEMPLATES_DIR = KIT_DIR / "templates"
MODELS_LIB = KIT_DIR / "models" / "audio_std.lib"

S1_NULL_LIMIT_DB = -120.0
S3_NULL_LIMIT_DB = -120.0
S4_NULL_LIMIT_DB = -40.0

SYNC_MAP_TSV = (
    "VCC\t-\tkit stress rail\tUNVERIFIED\t15\n"
    "BPLUS\t-\tkit stress rail\tUNVERIFIED\t250\n"
)

TRIODE_POT_NET = (
    "# 12AX7 triode stage with log volume pot (S1/S2/S3/S5 stress circuit)\n"
    ".section MAIN 1\n"
    "J1 EDGE IO 1=IN 2=OUT 3=0V 4=BPLUS\n"
    "C1 C 22n 1=IN 2=G0\n"
    "RG R 1M 1=G0 2=0V\n"
    "RGS R 68k 1=G0 2=G\n"
    "V1 TRIODE 12AX7 P=P G=G K=K\n"
    "RP R 100k 1=BPLUS 2=P\n"
    "RK R 1k5 1=K 2=0V\n"
    "CK C 22u 1=K 2=0V\n"
    "C2 C 22n 1=P 2=N1\n"
    "P1 POT 1MA HI=N1 W=OUT LO=0V\n"
)

JFET_CS_NET_TMPL = (
    "# Self-biased 2N4416 JFET common-source stage (S4/s11c DC-overload recovery)\n"
    ".section MAIN 1\n"
    "RG R 1M 1=IN 2=G\n"
    "J1 NJF 2N4416 D=D G=G S=S\n"
    "RS R 470 1=S 2=0V\n"
    "RD R 4k7 1=VCC 2=D\n"
    "C2 C {c2_val} 1=D 2=OUT\n"
    "RL R 100k 1=OUT 2=0V\n"
)

CPP_STRESS_HARNESS = r'''
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <new>
#include <string>
#include <vector>

#include "gmk_dk_runtime.h"
#include "triode_stress_dk.h"
#include "jfet_s4_ok_dk.h"
#include "jfet_s4_bad_dk.h"

#if defined(__SANITIZE_ADDRESS__) || defined(__SANITIZE_THREAD__)
#define GMK_STRESS_HAS_SAN 1
#elif defined(__has_feature)
#if __has_feature(address_sanitizer) || __has_feature(thread_sanitizer)
#define GMK_STRESS_HAS_SAN 1
#else
#define GMK_STRESS_HAS_SAN 0
#endif
#else
#define GMK_STRESS_HAS_SAN 0
#endif

namespace {

constexpr double kPi = 3.14159265358979323846;

std::atomic<bool> g_rt_active{false};
std::atomic<std::int64_t> g_rt_allocs{0};
std::atomic<std::int64_t> g_rt_frees{0};

#if !GMK_STRESS_HAS_SAN
#if defined(_MSC_VER)
#define GMK_STRESS_NOINLINE __declspec(noinline)
#elif defined(__GNUC__) || defined(__clang__)
#define GMK_STRESS_NOINLINE __attribute__((noinline))
#else
#define GMK_STRESS_NOINLINE
#endif

GMK_STRESS_NOINLINE void* tracked_malloc(std::size_t n) {
    if (g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    void* p = std::malloc(n == 0 ? 1 : n);
    if (!p) throw std::bad_alloc();
    return p;
}

GMK_STRESS_NOINLINE void tracked_free(void* p) noexcept {
    if (p && g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_frees.fetch_add(1, std::memory_order_relaxed);
    }
    std::free(p);
}
#endif

} // namespace

#if !GMK_STRESS_HAS_SAN
void* operator new(std::size_t n) { return tracked_malloc(n); }
void* operator new[](std::size_t n) { return tracked_malloc(n); }
void operator delete(void* p) noexcept { tracked_free(p); }
void operator delete[](void* p) noexcept { tracked_free(p); }
void operator delete(void* p, std::size_t) noexcept { tracked_free(p); }
void operator delete[](void* p, std::size_t) noexcept { tracked_free(p); }
#endif

namespace {

const double* pot0_ptr(const gmkdk::Config& cfg) {
    return cfg.pot0.empty() ? nullptr : cfg.pot0.data();
}

double rms_null_db(const std::vector<double>& a, const std::vector<double>& b) {
    if (a.size() != b.size() || a.empty()) return 999.0;
    double err2 = 0.0;
    double ref2 = 0.0;
    for (std::size_t i = 0; i < a.size(); ++i) {
        if (!std::isfinite(a[i]) || !std::isfinite(b[i])) return 999.0;
        const double d = a[i] - b[i];
        err2 += d * d;
        ref2 += b[i] * b[i];
    }
    if (err2 == 0.0) return -300.0;
    const double denom = (std::max)(ref2, 1e-30);
    return 10.0 * std::log10(err2 / denom);
}

std::vector<double> make_probe(std::size_t n, double sr, double amp) {
    std::vector<double> x(n, 0.0);
    for (std::size_t i = 0; i < n; ++i) {
        const double t = static_cast<double>(i) / sr;
        x[i] = amp * (0.7 * std::sin(2.0 * kPi * 1000.0 * t)
                    + 0.3 * std::sin(2.0 * kPi * 3100.0 * t));
    }
    return x;
}

bool run_suite_triode(const std::string& mutant) {
    constexpr double kSr = 48000.0;
    constexpr std::size_t kProbeN = 1024;
    const std::vector<double> probe = make_probe(kProbeN, kSr, 0.25);
    const gmkdk::Config& cfg = *triode_stress::configs[0];

    gmkdk::Model m;
    m.prepare(cfg, kSr, pot0_ptr(cfg));
    if (!m.dcok) {
        std::printf("[FAIL:INIT] model DC init failed\n");
        return false;
    }

    // Reference clean run for S1
    std::vector<double> ref(kProbeN, 0.0);
    for (std::size_t i = 0; i < kProbeN; ++i) ref[i] = m.process(probe[i]);

    // S1: Drive hard, then resetStatesToDC(), then replay -> must match bit-exact (<= -120 dB)
    for (int i = 0; i < 2048; ++i) {
        const double u = (i & 1) ? 4.0 : -4.0;
        (void)m.process(u);
    }
    if (mutant != "skip_reset") {
        m.resetStatesToDC();
    }
    std::vector<double> after_reset(kProbeN, 0.0);
    for (std::size_t i = 0; i < kProbeN; ++i) after_reset[i] = m.process(probe[i]);
    const double s1_db = rms_null_db(after_reset, ref);
    if (!(s1_db <= -120.0)) {
        std::printf("[FAIL:S1_RESET] s1_db=%.3f\n", s1_db);
        return false;
    }

    // S2 + S5: Adversarial inputs (NaN, Inf, 1e19, step pot automation) + RT zero-alloc guard
    m.resetStatesToDC();
    const int npots = cfg.npotgroups;
    std::vector<double> pot_vals(static_cast<std::size_t>(npots > 0 ? npots : 1), 0.5);
    g_rt_allocs.store(0, std::memory_order_relaxed);
    g_rt_frees.store(0, std::memory_order_relaxed);
    g_rt_active.store(true, std::memory_order_relaxed);

    int non_finite = 0;
    volatile std::uintptr_t alloc_sink = 0;

    for (int i = 0; i < 2048; ++i) {
        if (npots > 0 && (i % 16 == 0)) {
            const double p = ((i / 16) % 2 == 0) ? 0.05 : 0.95;
            for (int k = 0; k < npots; ++k) pot_vals[static_cast<std::size_t>(k)] = p;
            m.setPotsRt(pot_vals.data());
        }
        double u = 0.25 * std::sin(2.0 * kPi * 1000.0 * static_cast<double>(i) / kSr);
        if (i == 100) u = std::numeric_limits<double>::quiet_NaN();
        else if (i == 101) u = std::numeric_limits<double>::infinity();
        else if (i == 102) u = -std::numeric_limits<double>::infinity();
        else if (i == 103) u = 1e19;
        else if (i == 104) u = -1e19;

        if (mutant == "rt_alloc" && i == 256) {
            auto* leaked_probe = new std::uint8_t[64];
            alloc_sink ^= reinterpret_cast<std::uintptr_t>(leaked_probe);
            delete[] leaked_probe;
        }

        const double y = m.process(u);
        if (!std::isfinite(y)) ++non_finite;
    }
    g_rt_active.store(false, std::memory_order_relaxed);
    (void)alloc_sink;

    const std::int64_t allocs = g_rt_allocs.load(std::memory_order_relaxed);
    const std::int64_t frees = g_rt_frees.load(std::memory_order_relaxed);
    if (non_finite != 0) {
        std::printf("[FAIL:S2_NONFINITE] non_finite=%d\n", non_finite);
        return false;
    }
    if (!GMK_STRESS_HAS_SAN && (allocs != 0 || frees != 0)) {
        std::printf("[FAIL:S5_RT_ALLOC] allocs=%lld frees=%lld\n",
                    static_cast<long long>(allocs), static_cast<long long>(frees));
        return false;
    }

    // S3: Block-size invariance (1 vs 32 vs 64 vs 512) & multi-SR (44.1k, 48k, 96k)
    const double srs[3] = {44100.0, 48000.0, 96000.0};
    const std::size_t blocks[3] = {32, 64, 512};
    double worst_s3_db = -300.0;
    for (double sr : srs) {
        const std::vector<double> sig = make_probe(1024, sr, 0.25);
        gmkdk::Model m_ref;
        m_ref.prepare(cfg, sr, pot0_ptr(cfg));
        if (!m_ref.dcok) {
            std::printf("[FAIL:S3_INIT] sr=%.1f\n", sr);
            return false;
        }
        std::vector<double> y1(sig.size(), 0.0);
        for (std::size_t i = 0; i < sig.size(); ++i) y1[i] = m_ref.process(sig[i]);

        for (std::size_t blk : blocks) {
            gmkdk::Model m_blk;
            m_blk.prepare(cfg, sr, pot0_ptr(cfg));
            if (!m_blk.dcok) {
                std::printf("[FAIL:S3_INIT_BLK] sr=%.1f blk=%zu\n", sr, blk);
                return false;
            }
            std::vector<double> yb(sig.size(), 0.0);
            for (std::size_t off = 0; off < sig.size(); off += blk) {
                if (mutant == "block_bug" && off == blk) {
                    m_blk.resetStatesToDC();
                }
                const std::size_t end = (std::min)(off + blk, sig.size());
                for (std::size_t i = off; i < end; ++i) {
                    yb[i] = m_blk.process(sig[i]);
                }
            }
            const double db = rms_null_db(yb, y1);
            if (db > worst_s3_db) worst_s3_db = db;
            if (!(db <= -120.0)) {
                std::printf("[FAIL:S3_BLOCK] sr=%.1f blk=%zu db=%.3f\n", sr, blk, db);
                return false;
            }
        }
    }

    std::printf(
        "{\"suite\":\"triode_stress\",\"pass\":true,\"s1_db\":%.3f,\"s3_worst_db\":%.3f,"
        "\"non_finite\":%d,\"allocs\":%lld,\"frees\":%lld,\"alloc_guard\":%s}\n",
        s1_db, worst_s3_db, non_finite,
        static_cast<long long>(allocs), static_cast<long long>(frees),
        GMK_STRESS_HAS_SAN ? "false" : "true"
    );
    return true;
}

bool run_suite_s4_overload(const gmkdk::Config& cfg) {
    constexpr double kSr = 48000.0;
    constexpr std::size_t kProbeN = 2048;
    const std::vector<double> probe = make_probe(kProbeN, kSr, 0.25);

    gmkdk::Model m_ref;
    m_ref.prepare(cfg, kSr, pot0_ptr(cfg));
    if (!m_ref.dcok) {
        std::printf("[FAIL:S4_INIT_REF]\n");
        return false;
    }
    std::vector<double> ref(kProbeN, 0.0);
    for (std::size_t i = 0; i < kProbeN; ++i) ref[i] = m_ref.process(probe[i]);

    gmkdk::Model m;
    m.prepare(cfg, kSr, pot0_ptr(cfg));
    if (!m.dcok) {
        std::printf("[FAIL:S4_INIT]\n");
        return false;
    }

    std::vector<double> out(kProbeN, 0.0);

    g_rt_allocs.store(0, std::memory_order_relaxed);
    g_rt_frees.store(0, std::memory_order_relaxed);
    g_rt_active.store(true, std::memory_order_relaxed);

    int non_finite = 0;
    auto feed = [&](double u) -> double {
        const double y = m.process(u);
        if (!std::isfinite(y)) ++non_finite;
        return y;
    };

    // EC7 / S11c S4 stimulus verbatim at 48 kHz:
    // +-2.0 FS Nyquist square (2048) -> +5.0 FS DC (2048) -> -5.0 FS DC (2048)
    // -> +5.0 FS Dirac (1) -> 1.0 s silence (48000) -> probe burst (2048)
    for (int i = 0; i < 2048; ++i) (void)feed((i & 1) ? 2.0 : -2.0);
    for (int i = 0; i < 2048; ++i) (void)feed(5.0);
    for (int i = 0; i < 2048; ++i) (void)feed(-5.0);
    (void)feed(5.0);
    for (int i = 0; i < 48000; ++i) (void)feed(0.0);

    for (std::size_t i = 0; i < kProbeN; ++i) out[i] = feed(probe[i]);

    g_rt_active.store(false, std::memory_order_relaxed);

    const std::int64_t allocs = g_rt_allocs.load(std::memory_order_relaxed);
    const std::int64_t frees = g_rt_frees.load(std::memory_order_relaxed);
    const double rec_db = rms_null_db(out, ref);

    if (non_finite != 0) {
        std::printf("[FAIL:S4_NONFINITE] non_finite=%d\n", non_finite);
        return false;
    }
    if (!GMK_STRESS_HAS_SAN && (allocs != 0 || frees != 0)) {
        std::printf("[FAIL:S4_RT_ALLOC] allocs=%lld frees=%lld\n",
                    static_cast<long long>(allocs), static_cast<long long>(frees));
        return false;
    }
    if (!(rec_db <= -40.0)) {
        std::printf("[FAIL:S4_RECOVERY] recovery_null_db=%.3f\n", rec_db);
        return false;
    }

    std::printf(
        "{\"suite\":\"s4_overload\",\"pass\":true,\"recovery_null_db\":%.3f,"
        "\"non_finite\":%d,\"allocs\":%lld,\"frees\":%lld,\"alloc_guard\":%s}\n",
        rec_db, non_finite,
        static_cast<long long>(allocs), static_cast<long long>(frees),
        GMK_STRESS_HAS_SAN ? "false" : "true"
    );
    return true;
}

} // namespace

int main(int argc, char** argv) {
    std::string mode = "triode";
    std::string mutant = "none";
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--mode") == 0 && i + 1 < argc) {
            mode = argv[++i];
        } else if (std::strcmp(argv[i], "--mutant") == 0 && i + 1 < argc) {
            mutant = argv[++i];
        }
    }
    if (mode == "s4_ok") {
        return run_suite_s4_overload(*jfet_s4_ok::configs[0]) ? 0 : 1;
    }
    if (mode == "s4_bad") {
        return run_suite_s4_overload(*jfet_s4_bad::configs[0]) ? 0 : 1;
    }
    return run_suite_triode(mutant) ? 0 : 1;
}
'''


def _find_cpp17_compiler() -> tuple[str | None, str | None]:
    for name in ("g++", "clang++"):
        exe = shutil.which(name)
        if exe:
            return ("posix", exe)
    cl_exe = shutil.which("cl")
    if cl_exe:
        return ("msvc", cl_exe)
    return (None, None)


def _asan_runtime_available(tmp_dir: Path) -> bool:
    kind, exe = _find_cpp17_compiler()
    if kind != "posix" or exe is None:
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


def _emit_dk_header(net_text: str, name: str, inc_dir: Path, tmp_dir: Path) -> Path:
    net_path = tmp_dir / f"{name}.net"
    map_path = tmp_dir / "sync_map.tsv"
    net_path.write_text(net_text, encoding="utf-8")
    map_path.write_text(SYNC_MAP_TSV, encoding="utf-8")

    cmd = [
        sys.executable, "-I", str(GMK_PY), "dk", "emit",
        str(net_path),
        "--models", str(MODELS_LIB),
        "--map", str(map_path),
        "--gnd", "0V,GND",
        "--in", "IN",
        "--out", "OUT",
        "--name", name,
        "--config", "MAIN=",
        "--outdir", str(inc_dir),
    ]
    r = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    hdr = inc_dir / f"{name}_dk.h"
    if r.returncode != 0 or not hdr.is_file():
        raise AssertionError(
            f"dk emit failed for {name} (rc={r.returncode}):\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"
        )
    return hdr


def _compile_stress_bin(
    inc_dir: Path,
    tmp_dir: Path,
    tag: str,
    sanitizers: bool = False,
) -> tuple[subprocess.CompletedProcess, Path]:
    kind, exe = _find_cpp17_compiler()
    if kind is None or exe is None:
        raise unittest.SkipTest("No C++17 compiler (g++, clang++, cl) available")
    if sanitizers and kind != "posix":
        raise unittest.SkipTest("ASan/UBSan test requires POSIX g++ or clang++")

    src = tmp_dir / f"stress_{tag}.cpp"
    src.write_text(CPP_STRESS_HARNESS, encoding="utf-8")

    if kind == "msvc":
        out_exe = tmp_dir / f"stress_{tag}.exe"
        obj_file = tmp_dir / f"stress_{tag}.obj"
        cmd = [
            exe, "/nologo", "/std:c++17", "/O2", "/W4", "/WX", "/EHsc",
            f"/I{TEMPLATES_DIR}",
            f"/I{inc_dir}",
            str(src),
            f"/Fo:{obj_file}",
            f"/Fe:{out_exe}",
        ]
    else:
        out_exe = tmp_dir / f"stress_{tag}"
        opt_flag = "-O1" if sanitizers else "-O2"
        cmd = [
            exe, "-std=c++17", opt_flag, "-Wall", "-Wextra", "-Werror",
        ]
        if sanitizers:
            cmd.extend(["-fsanitize=address,undefined", "-fno-omit-frame-pointer"])
        cmd.extend([
            f"-I{TEMPLATES_DIR}",
            f"-I{inc_dir}",
            str(src),
            "-o", str(out_exe),
        ])

    comp = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    return comp, out_exe


def _run_bin(
    exe: Path,
    args: list[str],
    sanitizers: bool = False,
) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    if sanitizers:
        env["ASAN_OPTIONS"] = "detect_leaks=1:halt_on_error=1"
        env["UBSAN_OPTIONS"] = "print_stacktrace=1:halt_on_error=1"
    return subprocess.run(
        [str(exe), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=120,
    )


class TestDkRuntimeStressGate(unittest.TestCase):
    _td: tempfile.TemporaryDirectory | None = None
    _tmp: Path
    _inc_dir: Path
    _rel_exe: Path | None = None
    _rel_comp: subprocess.CompletedProcess | None = None

    @classmethod
    def setUpClass(cls) -> None:
        cls._td = tempfile.TemporaryDirectory(prefix="gmk_dk_stress_")
        cls._tmp = Path(cls._td.name)
        cls._inc_dir = cls._tmp / "emitted"
        cls._inc_dir.mkdir(parents=True, exist_ok=True)
        _emit_dk_header(TRIODE_POT_NET, "triode_stress", cls._inc_dir, cls._tmp)
        _emit_dk_header(JFET_CS_NET_TMPL.format(c2_val="1u"), "jfet_s4_ok", cls._inc_dir, cls._tmp)
        _emit_dk_header(JFET_CS_NET_TMPL.format(c2_val="10u"), "jfet_s4_bad", cls._inc_dir, cls._tmp)
        kind, _ = _find_cpp17_compiler()
        if kind is not None:
            cls._rel_comp, cls._rel_exe = _compile_stress_bin(
                cls._inc_dir, cls._tmp, "rel", sanitizers=False
            )

    @classmethod
    def tearDownClass(cls) -> None:
        if cls._td is not None:
            cls._td.cleanup()
            cls._td = None

    def _require_rel_exe(self) -> Path:
        if self._rel_comp is None or self._rel_exe is None:
            self.skipTest("No C++17 compiler (g++, clang++, cl) available")
        self.assertEqual(
            self._rel_comp.returncode, 0,
            f"Release compile failed (rc={self._rel_comp.returncode}):\n"
            f"STDOUT:\n{self._rel_comp.stdout}\nSTDERR:\n{self._rel_comp.stderr}",
        )
        return self._rel_exe

    def test_s1_s2_s3_s5_and_mutation_kills_on_triode_pot(self) -> None:
        exe = self._require_rel_exe()

        # Positive baseline: S1 + S2 + S3 + S5 must PASS
        run = _run_bin(exe, ["--mode", "triode"])
        self.assertEqual(
            run.returncode, 0,
            f"Triode stress failed (rc={run.returncode}):\nSTDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}",
        )
        payload = json.loads(run.stdout.strip().splitlines()[-1])
        self.assertTrue(payload["pass"], payload)
        self.assertLessEqual(payload["s1_db"], S1_NULL_LIMIT_DB, payload)
        self.assertLessEqual(payload["s3_worst_db"], S3_NULL_LIMIT_DB, payload)
        self.assertEqual(payload["non_finite"], 0, payload)
        self.assertTrue(payload["alloc_guard"], payload)
        self.assertEqual(payload["allocs"], 0, payload)
        self.assertEqual(payload["frees"], 0, payload)

        # Gate 3 Mutation Kills (M1-M3): prove every gate fails on a real fault
        for mut_name, expected_tag in (
            ("skip_reset", "[FAIL:S1_RESET]"),
            ("rt_alloc", "[FAIL:S5_RT_ALLOC]"),
            ("block_bug", "[FAIL:S3_BLOCK]"),
        ):
            rm = _run_bin(exe, ["--mode", "triode", "--mutant", mut_name])
            combined = rm.stdout + "\n" + rm.stderr
            self.assertNotEqual(
                rm.returncode, 0,
                f"Mutant {mut_name!r} survived! Expected {expected_tag!r}.\nOUTPUT:\n{combined}",
            )
            self.assertIn(
                expected_tag, combined,
                f"Mutant {mut_name!r} failed with wrong diagnostic:\n{combined}",
            )

    def test_s4_s11c_jfet_overload_recovery_and_c2_10u_mutation_kill(self) -> None:
        exe = self._require_rel_exe()

        # Positive baseline: C2=1u must recover <= -40 dB within 1s with 0 RT allocs
        run_ok = _run_bin(exe, ["--mode", "s4_ok"])
        self.assertEqual(
            run_ok.returncode, 0,
            f"S4 recovery failed (rc={run_ok.returncode}):\nSTDOUT:\n{run_ok.stdout}\nSTDERR:\n{run_ok.stderr}",
        )
        payload = json.loads(run_ok.stdout.strip().splitlines()[-1])
        self.assertTrue(payload["pass"], payload)
        self.assertLessEqual(payload["recovery_null_db"], S4_NULL_LIMIT_DB, payload)
        self.assertEqual(payload["non_finite"], 0, payload)
        self.assertTrue(payload["alloc_guard"], payload)
        self.assertEqual(payload["allocs"], 0, payload)
        self.assertEqual(payload["frees"], 0, payload)

        # M4 (s11c RED control): C2=10u must FAIL S4 recovery (> -40 dB)
        run_bad = _run_bin(exe, ["--mode", "s4_bad"])
        combined = run_bad.stdout + "\n" + run_bad.stderr
        self.assertNotEqual(
            run_bad.returncode, 0,
            f"M4 s11c mutant (C2=10u) survived!\nOUTPUT:\n{combined}",
        )
        self.assertIn("[FAIL:S4_RECOVERY]", combined, combined)

    def test_asan_ubsan_clean_on_triode_and_s4(self) -> None:
        if not _asan_runtime_available(self._tmp):
            self.skipTest("ASan/UBSan runtime not available on this host")
        comp, exe = _compile_stress_bin(self._inc_dir, self._tmp, "asan", sanitizers=True)
        self.assertEqual(
            comp.returncode, 0,
            f"ASan/UBSan compile failed (rc={comp.returncode}):\nSTDOUT:\n{comp.stdout}\nSTDERR:\n{comp.stderr}",
        )
        for mode in ("triode", "s4_ok"):
            run = _run_bin(exe, ["--mode", mode], sanitizers=True)
            self.assertEqual(
                run.returncode, 0,
                f"ASan/UBSan run failed for {mode} (rc={run.returncode}):\n"
                f"STDOUT:\n{run.stdout}\nSTDERR:\n{run.stderr}",
            )
            payload = json.loads(run.stdout.strip().splitlines()[-1])
            self.assertTrue(payload["pass"], payload)
            self.assertEqual(payload["non_finite"], 0, payload)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
