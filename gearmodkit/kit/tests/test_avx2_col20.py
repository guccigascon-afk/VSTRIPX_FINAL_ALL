#!/usr/bin/env python3
"""Priority 3 tests: AVX2 col20 LU/solve/gemvT for 17 <= NV <= 20 in dk_rt/*.h.

Covers:
  - Static invariants in dk_rt/{01_preamble_simd,02_model_core,04_model_newton}.h
  - Gate 1 compile matrix (-O2, -O3, -O2 -DGMK_KMT_OFF, ASan+UBSan -O1 -g),
    all with -std=c++17 -Wall -Wextra -Werror and zero warning suppressions
  - Gate 2 functional + null (<= -140 dB vs -DGMK_KMT_OFF) across synthetic
    nonlinear diode-ladder circuits for NV=17,18,19,20 + real emitted
    discrete_preamp (NV=18), positive control hasKmT20 == true on AVX2+FMA hosts,
    and interleaved ABABAB... (>=5 trials, 48000 samples @ 48 kHz, -O3) A/B CPU
    benchmark on discrete_preamp (1 kHz 0.1 FS, 15 kHz 0.5 FS, 15 kHz 2.0 FS)
  - Gate 3 mutation proof (3/3 mutants killed in temp copies)

Stdlib unittest only (no pytest). All compilation happens in TemporaryDirectory().
"""
from __future__ import annotations

import concurrent.futures
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
REPO = KIT.parent.parent
DK_RT = KIT / "templates" / "dk_rt"
TEMPLATES_DIR = KIT / "templates"
BUNDLE = TEMPLATES_DIR / "gmk_dk_runtime.h"
GMK_PY = KIT / "tools" / "gmk.py"
PREAMP_NET = REPO / "gearmodkit" / "fixtures" / "bridge_suite" / "discrete_preamp.net"
PREAMP_MAP = REPO / "gearmodkit" / "fixtures" / "bridge_suite" / "discrete_preamp_map.tsv"
AUDIO_LIB = KIT / "models" / "audio_std.lib"

CC = shutil.which("g++")


def host_has_avx2_fma() -> bool:
    try:
        toks = set(Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore").split())
        return ("avx2" in toks) and ("fma" in toks)
    except OSError:
        return False


def null_db(ref: list[float], got: list[float]) -> tuple[float, float]:
    if len(ref) != len(got) or not ref:
        return (float("inf"), float("inf"))
    s_ref = 0.0
    s_err = 0.0
    pk_ref = 0.0
    pk_err = 0.0
    for a, b in zip(ref, got):
        if not (math.isfinite(a) and math.isfinite(b)):
            return (float("inf"), float("inf"))
        d = a - b
        s_ref += a * a
        s_err += d * d
        if abs(a) > pk_ref:
            pk_ref = abs(a)
        if abs(d) > pk_err:
            pk_err = abs(d)
    if s_ref == 0.0:
        return (-300.0 if s_err == 0.0 else 0.0, -300.0 if pk_err == 0.0 else 0.0)
    rms_db = -300.0 if s_err == 0.0 else 10.0 * math.log10(s_err / s_ref)
    pk_db = -300.0 if pk_err == 0.0 else 20.0 * math.log10(pk_err / pk_ref)
    return (rms_db, pk_db)


def read_f64(path: Path) -> list[float]:
    data = path.read_bytes()
    return list(struct.unpack(f"<{len(data) // 8}d", data))


def emit_discrete_preamp(outdir: Path) -> Path:
    cmd = [
        sys.executable, "-I", str(GMK_PY), "dk", "emit",
        str(PREAMP_NET),
        "--models", str(AUDIO_LIB),
        "--map", str(PREAMP_MAP),
        "--gnd", "0V,GND", "--in", "IN", "--out", "OUT",
        "--name", "discrete_preamp", "--config", "MAIN=",
        "--outdir", str(outdir),
    ]
    res = subprocess.run(cmd, cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"dk emit failed rc={res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}")
    return outdir / "discrete_preamp_dk.h"


def _guarded_by_kmt_avx2(text: str, needle: str) -> bool:
    """Return True if at least one occurrence of needle lies inside an active
    `#if defined(GMK_KMT_AVX2)` (or `#ifdef GMK_KMT_AVX2`) block."""
    stack: list[bool] = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#if ") or s.startswith("#ifdef ") or s.startswith("#ifndef "):
            is_kmt = bool(re.match(r"#if(?:def)?\s+(?:defined\(GMK_KMT_AVX2\)|GMK_KMT_AVX2)(?:\s|$)", s))
            stack.append(is_kmt)
        elif s.startswith("#else") or s.startswith("#elif"):
            if stack:
                is_kmt = bool(re.match(r"#elif\s+(?:defined\(GMK_KMT_AVX2\)|GMK_KMT_AVX2)(?:\s|$)", s))
                stack[-1] = is_kmt
        elif s.startswith("#endif"):
            if stack:
                stack.pop()
        if needle in line and any(stack):
            return True
    return False


# Shared synthetic diode-ladder harness (NV = 17, 18, 19, 20) + real discrete_preamp (NV = 18)
FUNC_CPP = r"""
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#ifndef GMK_DEV_MASK
#define GMK_DEV_MASK ((1u<<0)|(1u<<1)|(1u<<2)|(1u<<3)|(1u<<5))
#endif
#ifndef GMK_DK_STEP_TOL
#define GMK_DK_STEP_TOL 1e-5
#endif
#ifndef GMK_DK_FASTPATH
#define GMK_DK_FASTPATH 0
#endif

#include "gmk_dk_runtime.h"
#include MODEL_HEADER

static gmkdk::Dev makeDiode(int k, bool zener = false) {
    gmkdk::Dev d{};
    d.kind = 0;
    d.k = k;
    d.p[0] = 2.5e-9;             // IS
    d.p[1] = 1.75;               // N
    d.p[3] = zener ? 2.4 : 0.0;  // BV
    d.p[4] = zener ? 1e-3 : 0.0; // IBV
    d.p[5] = zener ? 1.2 : 0.0;  // NBV
    return d;
}

static gmkdk::Config buildDiodeLadder(const char* name, int nv) {
    gmkdk::Config cfg{};
    cfg.name = name;
    cfg.nv = nv;
    cfg.ns = 2;
    cfg.M = nv + 2;
    cfg.npotgroups = 0;
    for (int q = 0; q < nv; ++q) {
        cfg.dev.push_back(makeDiode(q, (q % 5) == 0));
        // Diagonal + ladder + cross coupling so Km is dense and LU pivoting is non-trivial.
        const double gq = 1.0 / (160.0 + 25.0 * (q % 4));
        cfg.G0.push_back({q, q, gq});
        const int nxt = (q + 1) % nv;
        const double gc = 1.0 / 1800.0;
        cfg.G0.push_back({q, q, gc});
        cfg.G0.push_back({nxt, nxt, gc});
        cfg.G0.push_back({q, nxt, -gc});
        cfg.G0.push_back({nxt, q, -gc});
        const int skip = (q + 3) % nv;
        const double gs = 1.0 / 3300.0;
        cfg.G0.push_back({q, q, gs});
        cfg.G0.push_back({skip, skip, gs});
        cfg.G0.push_back({q, skip, -gs});
        cfg.G0.push_back({skip, q, -gs});
        cfg.Nv.push_back({q, q, 1.0});
        cfg.Ni.push_back({q, q, 1.0});
        cfg.bu.push_back({q, 0, ((q & 1) ? -0.45 : 1.0) / 300.0});
        cfg.bdc.push_back({q, 0, ((q % 3 == 0) ? 0.35 : -0.15) / 1200.0});
        cfg.d.push_back({q, 0, ((q & 1) ? -1.0 : 1.0) / double(nv)});
    }
    for (int s = 0; s < 2; ++s) {
        const int m = nv + s;
        const int p = (s * 7) % nv;
        const double cs = (s == 0) ? 2.2e-7 : 1.0e-7;
        const double rs = (s == 0) ? 1000.0 : 1500.0;
        cfg.G0.push_back({m, m, 1.0 / rs});
        cfg.G0.push_back({p, m, -1.0 / 4700.0});
        cfg.G0.push_back({m, p, -1.0 / 4700.0});
        cfg.G0.push_back({p, p, 1.0 / 4700.0});
        cfg.U.push_back({m, s, 1.0});
        cfg.Q.push_back({s, m, cs});
        cfg.bu.push_back({m, 0, (s == 0 ? 0.6 : -0.4) / rs});
        cfg.d.push_back({m, 0, 0.12});
    }
    return cfg;
}

static bool runCase(const char* name, const gmkdk::Config& cfg, double fs, int nSamples,
                    double freq, double amp, bool mixed, FILE* out) {
    gmkdk::Model m;
    m.prepare(cfg, fs, nullptr);
    int kmt20_flag = -1;
#if defined(GMK_KMT_AVX2) && defined(GMK_INSPECT_PRIVATE)
    kmt20_flag = m.hasKmT20 ? 1 : 0;
#endif
    std::vector<double> buf(static_cast<size_t>(nSamples), 0.0);
    const double kPi = 3.14159265358979323846;
    bool allFinite = true;
    for (int i = 0; i < nSamples; ++i) {
        double u = 0.0;
        if (mixed) {
            if (i < 64) u = 0.0;
            else if (i < 256) u = 0.05 * std::sin(2.0 * kPi * 1000.0 * i / fs);
            else if (i < 512) u = 0.9 * std::sin(2.0 * kPi * 1000.0 * i / fs);
            else if (i < 768) u = 2.8 * std::sin(2.0 * kPi * 2000.0 * i / fs);
            else u = 1.8 * std::sin(2.0 * kPi * 15000.0 * i / fs);
        } else {
            u = amp * std::sin(2.0 * kPi * freq * i / fs);
        }
        const double y = m.process(u);
        if (!std::isfinite(y)) allFinite = false;
        buf[static_cast<size_t>(i)] = y;
    }
    if (out) {
        std::fwrite(buf.data(), sizeof(double), buf.size(), out);
    }
    std::fprintf(stderr, "CASE %s nv=%d dcok=%d fails=%ld samples=%ld iters=%ld finite=%d hasKmT20=%d\n",
                 name, m.nv, m.dcok ? 1 : 0, m.fails, m.samples, m.iters, allFinite ? 1 : 0, kmt20_flag);
    return m.dcok && m.fails == 0 && allFinite;
}

int main(int argc, char** argv) {
    const char* outDir = (argc > 1) ? argv[1] : "";
    const int nSynth = (argc > 2) ? std::atoi(argv[2]) : 2048;
    const int nPreamp = (argc > 3) ? std::atoi(argv[3]) : 4096;
    bool ok = true;
    const int nvs[4] = {17, 18, 19, 20};
    for (int nv : nvs) {
        char cname[32];
        std::snprintf(cname, sizeof(cname), "diode_nv%d", nv);
        gmkdk::Config cfg = buildDiodeLadder(cname, nv);
        FILE* f = nullptr;
        if (outDir[0] != '\0') {
            std::string p = std::string(outDir) + "/" + cname + ".f64";
            f = std::fopen(p.c_str(), "wb");
            if (!f) return 3;
        }
        ok &= runCase(cname, cfg, 48000.0, nSynth, 0.0, 0.0, true, f);
        if (f) std::fclose(f);
    }
    const gmkdk::Config& pcfg = *discrete_preamp::configs[0];
    const struct { const char* name; double freq; double amp; } pcases[2] = {
        {"preamp_1k_0p1", 1000.0, 0.1},
        {"preamp_15k_2p0", 15000.0, 2.0},
    };
    for (const auto& pc : pcases) {
        FILE* f = nullptr;
        if (outDir[0] != '\0') {
            std::string p = std::string(outDir) + "/" + pc.name + ".f64";
            f = std::fopen(p.c_str(), "wb");
            if (!f) return 4;
        }
        ok &= runCase(pc.name, pcfg, 48000.0, nPreamp, pc.freq, pc.amp, false, f);
        if (f) std::fclose(f);
    }
    return ok ? 0 : 1;
}
"""

BENCH_CPP = r"""
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <vector>

#include "gmk_dk_runtime.h"
#include MODEL_HEADER

static inline double nowNs() {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return double(ts.tv_sec) * 1e9 + double(ts.tv_nsec);
}

int main(int argc, char** argv) {
    if (argc < 4) return 2;
    const double freq = std::atof(argv[1]);
    const double amp = std::atof(argv[2]);
    const int n = std::atoi(argv[3]);
    const double sr = 48000.0;
    const double kPi = 3.14159265358979323846;
    const gmkdk::Config& cfg = *discrete_preamp::configs[0];
    gmkdk::Model m;
    m.prepare(cfg, sr, nullptr);
    const double w = 2.0 * kPi * freq / sr;
    // Warm up 512 samples
    volatile double sink = 0.0;
    for (int i = 0; i < 512; ++i) sink = m.process(amp * std::sin(w * i));
    m.prepare(cfg, sr, nullptr);
    double acc = 0.0;
    const double t0 = nowNs();
    for (int i = 0; i < n; ++i) acc += m.process(amp * std::sin(w * i));
    const double t1 = nowNs();
    sink = acc;
    (void)sink;
    const double usPerSmp = (t1 - t0) / (1000.0 * double(n));
    std::printf("%.6f %d %ld\n", usPerSmp, m.dcok ? 1 : 0, m.fails);
    return (m.dcok && m.fails == 0) ? 0 : 1;
}
"""


def parse_case_lines(stderr_text: str) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for line in stderr_text.splitlines():
        if not line.startswith("CASE "):
            continue
        toks = line.split()
        name = toks[1]
        d: dict[str, int] = {}
        for tok in toks[2:]:
            if "=" in tok:
                k, v = tok.split("=", 1)
                d[k] = int(v)
        out[name] = d
    return out


def compile_cpp(src: Path, out: Path, flags: list[str], inc_dirs: list[Path], model_h: Path) -> subprocess.CompletedProcess[str]:
    cmd = [CC or "g++", *flags]
    for inc in inc_dirs:
        cmd.append(f"-I{inc}")
    cmd.extend([f'-DMODEL_HEADER="{model_h}"', str(src), "-o", str(out), "-lm"])
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


class TestAvx2Col20(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not CC:
            raise unittest.SkipTest("g++ not installed")
        cls._td = tempfile.TemporaryDirectory(prefix="test_avx2_col20_")
        cls.tmp = Path(cls._td.name)
        emit_dir = cls.tmp / "emit"
        emit_dir.mkdir()
        cls.model_h = emit_discrete_preamp(emit_dir)
        # Remove the emitted copy of gmk_dk_runtime.h so #include "gmk_dk_runtime.h"
        # always resolves strictly from -I<inc_dir> (critical for Gate 3 mutants).
        shadow_rt = emit_dir / "gmk_dk_runtime.h"
        if shadow_rt.exists():
            shadow_rt.unlink()
        src_dir = cls.tmp / "src"
        src_dir.mkdir()
        cls.func_cpp = src_dir / "func_col20.cpp"
        cls.func_cpp.write_text(FUNC_CPP, encoding="utf-8")
        cls.bench_cpp = src_dir / "bench_col20.cpp"
        cls.bench_cpp.write_text(BENCH_CPP, encoding="utf-8")
        cls.has_avx2 = host_has_avx2_fma()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()

    def test_01_static_invariants(self) -> None:
        p01 = (DK_RT / "01_preamble_simd.h").read_text(encoding="utf-8")
        p02 = (DK_RT / "02_model_core.h").read_text(encoding="utf-8")
        p04 = (DK_RT / "04_model_newton.h").read_text(encoding="utf-8")

        for sym in ("luFactor_col20_avx2", "luSolveCol20_N_avx2", "gemvT_col20_avx2"):
            self.assertTrue(sym in p01, f"missing {sym} in 01_preamble_simd.h")
            self.assertTrue(
                _guarded_by_kmt_avx2(p01, sym),
                f"{sym} must be guarded by #if defined(GMK_KMT_AVX2) in 01_preamble_simd.h",
            )

        for sym in ("KmT20", "JluCol20", "hasKmT20"):
            self.assertTrue(sym in p02, f"missing {sym} in 02_model_core.h")
            self.assertTrue(
                _guarded_by_kmt_avx2(p02, sym),
                f"{sym} must be guarded by #if defined(GMK_KMT_AVX2) in 02_model_core.h",
            )

        for sym in (
            "luFactor_col20_avx2<20>",
            "case 17: luSolveCol20_N_avx2<17>",
            "case 18: luSolveCol20_N_avx2<18>",
            "case 19: luSolveCol20_N_avx2<19>",
            "case 20: luSolveCol20_N_avx2<20>",
            "gemvT_col20_avx2",
        ):
            self.assertTrue(sym in p04, f"missing {sym} in 04_model_newton.h")
            self.assertTrue(
                _guarded_by_kmt_avx2(p04, sym),
                f"{sym} must be guarded by #if defined(GMK_KMT_AVX2) in 04_model_newton.h",
            )

    def test_02_gate1_compile_matrix_and_asan_ubsan(self) -> None:
        matrix = [
            ("o2_avx2", ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror"]),
            ("o3_avx2", ["-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror"]),
            ("o2_scalar", ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-DGMK_KMT_OFF"]),
            (
                "asan_ubsan",
                [
                    "-std=c++17", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                ],
            ),
        ]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            futs = {
                label: ex.submit(compile_cpp, self.func_cpp, self.tmp / f"func_{label}", flags, [TEMPLATES_DIR], self.model_h)
                for label, flags in matrix
            }
            for label, _ in matrix:
                res = futs[label].result()
                self.assertEqual(
                    res.returncode, 0,
                    f"Gate 1 compile failed ({label}) rc={res.returncode}\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}",
                )
        run = subprocess.run([str(self.tmp / "func_asan_ubsan"), "", "512", "1024"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(
            run.returncode, 0,
            f"Gate 1 ASan+UBSan run failed rc={run.returncode}\nstdout:\n{run.stdout}\nstderr:\n{run.stderr}",
        )
        cases = parse_case_lines(run.stderr)
        for cname in ("diode_nv17", "diode_nv18", "diode_nv19", "diode_nv20", "preamp_1k_0p1", "preamp_15k_2p0"):
            self.assertIn(cname, cases)
            self.assertEqual(cases[cname]["dcok"], 1, f"{cname} dcok!=1")
            self.assertEqual(cases[cname]["fails"], 0, f"{cname} fails!=0")
            self.assertEqual(cases[cname]["finite"], 1, f"{cname} non-finite")

    def test_03_gate2_functional_null_and_positive_control(self) -> None:
        p01 = (DK_RT / "01_preamble_simd.h").read_text(encoding="utf-8")
        if "luFactor_col20_avx2" not in p01:
            self.fail("col20 kernels missing in 01_preamble_simd.h")

        bin_avx = self.tmp / "func_inspect_avx"
        bin_sca = self.tmp / "func_inspect_sca"
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            f1 = ex.submit(
                compile_cpp, self.func_cpp, bin_avx,
                ["-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror", "-fno-access-control", "-DGMK_INSPECT_PRIVATE"],
                [TEMPLATES_DIR], self.model_h,
            )
            f2 = ex.submit(
                compile_cpp, self.func_cpp, bin_sca,
                ["-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror", "-DGMK_KMT_OFF"],
                [TEMPLATES_DIR], self.model_h,
            )
            r1, r2 = f1.result(), f2.result()
        self.assertEqual(r1.returncode, 0, f"compile avx failed:\n{r1.stderr}")
        self.assertEqual(r2.returncode, 0, f"compile scalar failed:\n{r2.stderr}")

        dir_avx = self.tmp / "out_avx"
        dir_sca = self.tmp / "out_sca"
        dir_avx.mkdir(exist_ok=True)
        dir_sca.mkdir(exist_ok=True)

        run_avx = subprocess.run([str(bin_avx), str(dir_avx), "2048", "4096"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        run_sca = subprocess.run([str(bin_sca), str(dir_sca), "2048", "4096"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(run_avx.returncode, 0, f"avx run failed:\n{run_avx.stderr}")
        self.assertEqual(run_sca.returncode, 0, f"scalar run failed:\n{run_sca.stderr}")

        cases_avx = parse_case_lines(run_avx.stderr)
        cases_sca = parse_case_lines(run_sca.stderr)
        expected = ("diode_nv17", "diode_nv18", "diode_nv19", "diode_nv20", "preamp_1k_0p1", "preamp_15k_2p0")
        print("\n[Gate 2 Null & Positive Control]")
        for cname in expected:
            self.assertIn(cname, cases_avx)
            self.assertIn(cname, cases_sca)
            self.assertEqual(cases_avx[cname]["dcok"], 1, f"{cname} avx dcok!=1")
            self.assertEqual(cases_avx[cname]["fails"], 0, f"{cname} avx fails!=0")
            self.assertEqual(cases_sca[cname]["dcok"], 1, f"{cname} sca dcok!=1")
            self.assertEqual(cases_sca[cname]["fails"], 0, f"{cname} sca fails!=0")
            if self.has_avx2:
                self.assertEqual(
                    cases_avx[cname]["hasKmT20"], 1,
                    f"Positive control failed: {cname} did not activate hasKmT20 on AVX2+FMA host",
                )
            ref = read_f64(dir_sca / f"{cname}.f64")
            got = read_f64(dir_avx / f"{cname}.f64")
            rms_db, pk_db = null_db(ref, got)
            print(f"  {cname:16s} nv={cases_avx[cname]['nv']:2d} hasKmT20={cases_avx[cname]['hasKmT20']} "
                  f"fails={cases_avx[cname]['fails']} rms_null_db={rms_db:.2f} pk_null_db={pk_db:.2f}")
            self.assertLessEqual(rms_db, -140.0, f"{cname} rms null {rms_db:.2f} dB > -140 dB")

    def test_04_gate2_interleaved_ab_cpu(self) -> None:
        if not self.has_avx2:
            self.skipTest("host lacks AVX2+FMA; skipping CPU threshold benchmark")
        p01 = (DK_RT / "01_preamble_simd.h").read_text(encoding="utf-8")
        if "luFactor_col20_avx2" not in p01:
            self.fail("col20 kernels missing in 01_preamble_simd.h")

        bin_on = self.tmp / "bench_col20_on"
        bin_off = self.tmp / "bench_col20_off"
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            f1 = ex.submit(compile_cpp, self.bench_cpp, bin_on, ["-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror"], [TEMPLATES_DIR], self.model_h)
            f2 = ex.submit(compile_cpp, self.bench_cpp, bin_off, ["-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror", "-DGMK_KMT_OFF"], [TEMPLATES_DIR], self.model_h)
            r1, r2 = f1.result(), f2.result()
        self.assertEqual(r1.returncode, 0, f"bench ON compile failed:\n{r1.stderr}")
        self.assertEqual(r2.returncode, 0, f"bench OFF compile failed:\n{r2.stderr}")

        n_smp = 48000
        # On a shared CPU 10-14 % of the runs take twice as long. The median of 5 then fell below 1.15 in 2 of 44 groups
        # with no change in the code; the fastest run of each build never did, so that is what is compared.
        cases = [
            ("1kHz_0.1FS", 1000.0, 0.1, 11),
            ("15kHz_0.5FS", 15000.0, 0.5, 11),
            ("15kHz_2.0FS", 15000.0, 2.0, 5),
        ]
        print("\n[Gate 2 Interleaved A/B CPU @ 48kHz, 48000 samples, fastest of 11/11/5 (-O3)]")
        min_speedups = {
            "1kHz_0.1FS": 1.15,
            "15kHz_0.5FS": 1.35,
            "15kHz_2.0FS": 1.50,
        }
        speedups: dict[str, float] = {}
        for label, freq, amp, trials in cases:
            times_off: list[float] = []
            times_on: list[float] = []
            for _ in range(trials):
                ro = subprocess.run([str(bin_off), str(freq), str(amp), str(n_smp)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                self.assertEqual(ro.returncode, 0, f"bench OFF failed ({label}): {ro.stderr}")
                times_off.append(float(ro.stdout.split()[0]))
                rn = subprocess.run([str(bin_on), str(freq), str(amp), str(n_smp)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                self.assertEqual(rn.returncode, 0, f"bench ON failed ({label}): {rn.stderr}")
                times_on.append(float(rn.stdout.split()[0]))
            best_off = min(times_off)
            best_on = min(times_on)
            spd = best_off / best_on if best_on > 0 else 0.0
            budget_pct = (best_on / 20.83) * 100.0
            speedups[label] = spd
            print(f"  {label:12s} OFF={best_off:.3f} us/smp  ON={best_on:.3f} us/smp ({budget_pct:.1f}% of 20.83us)  "
                  f"speedup={spd:.2f}x  raw_off={[round(x, 3) for x in times_off]}  raw_on={[round(x, 3) for x in times_on]}")
        for label, req in min_speedups.items():
            self.assertGreaterEqual(
                speedups[label], req,
                f"{label} relative speedup {speedups[label]:.2f}x < {req:.2f}x",
            )

    def test_05_gate3_mutation_proof(self) -> None:
        if not self.has_avx2:
            self.skipTest("host lacks AVX2+FMA; skipping AVX2 mutation proof")
        orig = BUNDLE.read_text(encoding="utf-8")

        mutants = [
            (
                "m1_flip_diag_luFactor_col20",
                "cj[j] -= 1.0;",
                "cj[j] += 1.0;",
            ),
            (
                "m2_skip_invd_luSolveCol20",
                "__m256d& vb = (kb==0?v0:(kb==1?v1:(kb==2?v2:(kb==3?v3:v4)))); \\\n"
                "            const __m256d vbk = _mm256_mul_pd(_mm256_permute4x64_pd(vb, pm), _mm256_set1_pd(invd[k]));",
                "__m256d& vb = (kb==0?v0:(kb==1?v1:(kb==2?v2:(kb==3?v3:v4)))); \\\n"
                "            (void)invd; const __m256d vbk = _mm256_permute4x64_pd(vb, pm);",
            ),
            (
                "m3_zero_s0_gemvT_col20",
                "alignas(32) double t[20];\n    _mm256_store_pd(t + 0,  s0);",
                "alignas(32) double t[20];\n    s0 = _mm256_setzero_pd();\n    _mm256_store_pd(t + 0,  s0);",
            ),
        ]

        for mname, old, new in mutants:
            self.assertTrue(old in orig, f"mutant anchor missing in bundled gmk_dk_runtime.h for {mname}")
            self.assertEqual(orig.count(old), 1, f"mutant anchor not unique in gmk_dk_runtime.h for {mname}")

        # Compile scalar ref (reuse func_o2_scalar if already built by test_02) and 3 mutants in parallel
        bin_sca = self.tmp / "func_o2_scalar"
        need_sca = not bin_sca.exists()
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            futs: dict[str, concurrent.futures.Future[subprocess.CompletedProcess[str]]] = {}
            if need_sca:
                futs["sca"] = ex.submit(
                    compile_cpp, self.func_cpp, bin_sca,
                    ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-DGMK_KMT_OFF"],
                    [TEMPLATES_DIR], self.model_h,
                )
            for mname, old, new in mutants:
                mdir = self.tmp / mname
                mdir.mkdir(exist_ok=True)
                (mdir / "gmk_dk_runtime.h").write_text(orig.replace(old, new, 1), encoding="utf-8")
                futs[mname] = ex.submit(
                    compile_cpp, self.func_cpp, self.tmp / f"bin_{mname}",
                    ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror"],
                    [mdir], self.model_h,
                )
            if need_sca:
                rs = futs["sca"].result()
                self.assertEqual(rs.returncode, 0, f"scalar ref compile failed:\n{rs.stderr}")
            for mname, _, _ in mutants:
                rcmp = futs[mname].result()
                self.assertEqual(rcmp.returncode, 0, f"mutant {mname} failed to compile:\n{rcmp.stderr}")

        dir_ref = self.tmp / "mut_ref_out"
        dir_ref.mkdir(exist_ok=True)
        run_ref = subprocess.run([str(bin_sca), str(dir_ref), "512", "1024"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(run_ref.returncode, 0, f"scalar ref run failed:\n{run_ref.stderr}")

        print("\n[Gate 3 Mutation Proof]")
        killed = 0
        for mname, _, _ in mutants:
            mbin = self.tmp / f"bin_{mname}"
            mout = self.tmp / f"out_{mname}"
            mout.mkdir(exist_ok=True)
            rrun = subprocess.run([str(mbin), str(mout), "512", "1024"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            max_rms_db = -300.0
            reason = ""
            if rrun.returncode != 0:
                reason = f"rc={rrun.returncode}"
                killed += 1
            else:
                cases = parse_case_lines(rrun.stderr)
                fail_hit = any(c["fails"] > 0 or c["dcok"] != 1 or c["finite"] != 1 for c in cases.values())
                for cname in ("diode_nv17", "diode_nv18", "diode_nv19", "diode_nv20", "preamp_1k_0p1", "preamp_15k_2p0"):
                    rms_db, _ = null_db(read_f64(dir_ref / f"{cname}.f64"), read_f64(mout / f"{cname}.f64"))
                    max_rms_db = max(max_rms_db, rms_db)
                if fail_hit:
                    reason = "solver_fail"
                    killed += 1
                elif max_rms_db > -140.0:
                    reason = f"max_rms_null_db={max_rms_db:.2f}"
                    killed += 1
                else:
                    reason = f"SURVIVED max_rms_null_db={max_rms_db:.2f}"
            print(f"  {mname:30s} -> KILLED={reason != '' and not reason.startswith('SURVIVED')} ({reason})")
            self.assertFalse(reason.startswith("SURVIVED"), f"mutant {mname} survived!")
        self.assertEqual(killed, 3)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
