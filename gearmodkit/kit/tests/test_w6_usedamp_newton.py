#!/usr/bin/env python3
"""W6-T1 unit tests for early Newton damping in gearmodkit/kit/templates/dk_rt/04_model_newton.h:
useDamp = damped || (it >= 12 && tubesOnly()). Tube-only circuits converge much faster with it; a circuit
with any other device must stay byte-identical to the runtime without it (TestW6TubeGate).

Uses Python stdlib unittest only (no pytest).
"""

from concurrent.futures import ThreadPoolExecutor
import math
import os
import re
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
DK_RT = os.path.join(KIT, "templates", "dk_rt")
NEWTON_H = os.path.join(DK_RT, "04_model_newton.h")
BUNDLE_H = os.path.join(KIT, "templates", "gmk_dk_runtime.h")

CC = shutil.which("g++") or shutil.which("clang++")

FS = 96000
N_SAMP = 4096
STIMULI = ((0, "1kHz_nom"), (1, "15kHz_loud"), (2, "step_clip"))

STATIC_TOKENS = (
    "const bool useDamp = damped || (it >= 12 && tubesOnly());",
    "const bool needJ = it == 1 || !luValid || useDamp || (it == 2 && prev > 1e-2);",
    "if (!useDamp && clamped) {",
    "if (useDamp) {",
    "if (!useDamp && luValid && !windupChanged(it) && clampDelta <= 0.1",
)

_USEDAMP_NEEDJ = (
    "            const bool needJ = it == 1 || !luValid || useDamp || (it == 2 && prev > 1e-2);\n"
)
_DAMPED_NEEDJ = (
    "            const bool needJ = it == 1 || !luValid || damped || (it == 2 && prev > 1e-2);\n"
)
_USEDAMP_DELTA_IF = "            if (!useDamp && clamped) {\n"
_DAMPED_DELTA_IF = "            if (!damped && clamped) {\n"
_USEDAMP_IF = "            if (useDamp) {\n"
_DAMPED_IF = "            if (damped) {\n"
_USEDAMP_P3 = (
    "                if (!useDamp && luValid && !windupChanged(it) && clampDelta <= 0.1"
    " && (dmax <= 0.25 * prev || it == 1) && chordOnClamp < 2) {\n"
)
_DAMPED_P3 = (
    "                if (!damped && luValid && !windupChanged(it) && clampDelta <= 0.1"
    " && (dmax <= 0.25 * prev || it == 1) && chordOnClamp < 2) {\n"
)

CPP_HARNESS = r"""
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <vector>

#ifdef GMK_TRACK_RT_ALLOC
static std::atomic<bool> g_track_alloc{false};
static std::atomic<long> g_rt_allocs{0};

static void* tracked_alloc(std::size_t sz) {
    if (g_track_alloc.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    if (sz == 0) sz = 1;
    void* p = std::malloc(sz);
    if (!p) throw std::bad_alloc();
    return p;
}

void* operator new(std::size_t sz) { return tracked_alloc(sz); }
void* operator new[](std::size_t sz) { return tracked_alloc(sz); }
void* operator new(std::size_t sz, const std::nothrow_t&) noexcept {
    if (g_track_alloc.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    if (sz == 0) sz = 1;
    return std::malloc(sz);
}
void* operator new[](std::size_t sz, const std::nothrow_t&) noexcept {
    if (g_track_alloc.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    if (sz == 0) sz = 1;
    return std::malloc(sz);
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }
void operator delete(void* p, const std::nothrow_t&) noexcept { std::free(p); }
void operator delete[](void* p, const std::nothrow_t&) noexcept { std::free(p); }
#else
static std::atomic<bool> g_track_alloc{false};
static std::atomic<long> g_rt_allocs{0};
#endif

#ifndef GMK_DEV_MASK
#define GMK_DEV_MASK ((1u<<0)|(1u<<1)|(1u<<4))
#endif
#ifndef GMK_DK_FASTPATH
#define GMK_DK_FASTPATH 0
#endif
#ifndef GMK_DK_STEP_TOL
#define GMK_DK_STEP_TOL 1e-7
#endif

#include "gmk_dk_runtime.h"

// Koren triode gain stage with grid diode (matching test_p21b_p3_chord_flatness.py)
static gmkdk::Config makeTubeStage() {
    gmkdk::Config cfg{};
    cfg.M = 4; cfg.ns = 1; cfg.nv = 2;
    cfg.npotgroups = 0; cfg.hasEc = false; cfg.gshift = 0.0;
    auto addG = [&](int a, int b, double g) {
        if (a >= 0) cfg.G0.push_back({a, a, g});
        if (b >= 0) cfg.G0.push_back({b, b, g});
        if (a >= 0 && b >= 0) { cfg.G0.push_back({a, b, -g}); cfg.G0.push_back({b, a, -g}); }
    };
    addG(0, 1, 1.0 / 68000.0);
    addG(1, -1, 1.0 / 1000000.0);
    addG(2, -1, 1.0 / 100000.0);
    cfg.G0.push_back({0, 3, 1.0});
    cfg.G0.push_back({3, 0, 1.0});
    cfg.bu = {{3, 0, 1.0}};
    cfg.bdc = {{1, 0, -1.5 / 1000000.0}, {2, 0, 250.0 / 100000.0}};
    cfg.d = {{2, 0, 1.0}};
    cfg.U = {{2, 0, 1.0}};
    cfg.Q = {{0, 2, 47e-12}};
    cfg.Nv = {{0, 2, 1.0}, {1, 1, 1.0}};
    cfg.Ni = {{2, 0, 1.0}, {1, 1, 1.0}};
    gmkdk::Dev t{};
    t.kind = 4; t.k = 0;
    t.p[0] = 100.0;  // mu
    t.p[1] = 1.4;    // ex
    t.p[2] = 1060.0; // kg1
    t.p[3] = 600.0;  // kp
    t.p[4] = 300.0;  // kvb
    t.p[5] = 1e-9;   // isg (grid diode)
    t.p[6] = 1.5;    // ng
    cfg.dev = {t};
    return cfg;
}

static double makeSample(int mode, int i, double fs) {
    constexpr double kTwoPi = 6.28318530717958647692;
    if (mode == 0) return 0.5 * std::sin(kTwoPi * 1000.0 * i / fs);
    if (mode == 1) return 6.0 * std::sin(kTwoPi * 15000.0 * i / fs);
    if (i < 16) return 0.0;
    return ((i / 64) % 2 == 0) ? 12.0 : -12.0;
}

int main(int argc, char** argv) {
    if (argc < 4) {
        std::fprintf(stderr, "usage: %s <fs> <mode 0..2> <N> [--dump]\n", argv[0]);
        return 2;
    }
    const double fs = std::atof(argv[1]);
    const int mode = std::atoi(argv[2]);
    const int N = std::atoi(argv[3]);
    const bool dump = (argc >= 5 && std::strcmp(argv[4], "--dump") == 0);

    gmkdk::Config cfg = makeTubeStage();
    gmkdk::Model m;
    m.prepare(cfg, fs, nullptr);
    if (!m.dcok) {
        std::fprintf(stderr, "dc failed fs=%.0f\n", fs);
        return 3;
    }

    std::vector<double> out(size_t(N), 0.0);
    std::vector<double> stim(size_t(N), 0.0);
    for (int i = 0; i < N; ++i) stim[size_t(i)] = makeSample(mode, i, fs);

    long hits_ge_100 = 0;
    long max_it = 0;
    long nan_inf = 0;
    long prev_iters = m.iters;

    g_rt_allocs.store(0, std::memory_order_relaxed);
    g_track_alloc.store(true, std::memory_order_relaxed);
    const auto t0 = std::chrono::steady_clock::now();
    for (int i = 0; i < N; ++i) {
        const double y = m.process(stim[size_t(i)]);
        const long it_s = m.iters - prev_iters;
        prev_iters = m.iters;
        if (it_s >= 100) ++hits_ge_100;
        if (it_s > max_it) max_it = it_s;
        if (!std::isfinite(y)) ++nan_inf;
        out[size_t(i)] = y;
    }
    const auto t1 = std::chrono::steady_clock::now();
    g_track_alloc.store(false, std::memory_order_relaxed);

    const double ns_per_smp =
        std::chrono::duration<double, std::nano>(t1 - t0).count() / double(std::max(1, N));
    const double mean_it = double(m.iters) / double(std::max(1, N));

    std::printf(
        "fails=%ld nan_inf=%ld rt_allocs=%ld hits_ge_100=%ld max_it=%ld mean_it=%.6f ns=%.3f\n",
        m.fails, nan_inf, g_rt_allocs.load(std::memory_order_relaxed),
        hits_ge_100, max_it, mean_it, ns_per_smp);
    if (dump) {
        for (int i = 0; i < N; ++i) {
            std::printf("%.17g\n", out[size_t(i)]);
        }
    }
    return 0;
}
"""


def _read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _check_static_invariants(newton_txt):
    return [tok for tok in STATIC_TOKENS if tok not in newton_txt]


def _revert_usedamp(txt):
    """Revert full W6-T1 useDamp hunk back to damped. Return (text, reverted)."""
    decl = re.findall(r"^ +const bool useDamp = [^;\n]+;\n", txt, re.M)
    if len(decl) != 1:
        return txt, False
    replacements = (
        (decl[0], ""),
        (_USEDAMP_NEEDJ, _DAMPED_NEEDJ),
        (_USEDAMP_DELTA_IF, _DAMPED_DELTA_IF),
        (_USEDAMP_IF, _DAMPED_IF),
        (_USEDAMP_P3, _DAMPED_P3),
    )
    if not all(txt.count(old) == 1 for old, _ in replacements):
        return txt, False
    out = txt
    for old, new in replacements:
        out = out.replace(old, new, 1)
    return out, True


def _make_m2_partial_usedamp(txt):
    """M2: keep if (useDamp) only; revert needJ, clampDelta guard, and P3 guard to damped."""
    replacements = (
        (_USEDAMP_NEEDJ, _DAMPED_NEEDJ),
        (_USEDAMP_DELTA_IF, _DAMPED_DELTA_IF),
        (_USEDAMP_P3, _DAMPED_P3),
    )
    if "const bool useDamp = " not in txt or _USEDAMP_IF not in txt:
        return txt, False
    if not all(txt.count(old) == 1 for old, _ in replacements):
        return txt, False
    out = txt
    for old, new in replacements:
        out = out.replace(old, new, 1)
    return out, True


def _make_m3_corrupt_threshold(txt):
    """M3: corrupt early-damping threshold it >= 12 -> it >= 100."""
    target = "(it >= 12 && tubesOnly())"
    if txt.count(target) != 1:
        return txt, False
    return txt.replace(target, "(it >= 100 && tubesOnly())", 1), True


def _compile_harness(src_path, inc_dir, out_bin, extra_flags):
    cmd = [CC, "-std=c++17", "-Wall", "-Wextra", "-Werror", *extra_flags, "-I", inc_dir, src_path, "-o", out_bin]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Compile failed ({res.returncode}): {' '.join(cmd)}\n{res.stderr}")
    return out_bin


def _run_harness(bin_path, mode, dump=False):
    cmd = [bin_path, str(FS), str(mode), str(N_SAMP)]
    if dump:
        cmd.append("--dump")
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Run failed ({res.returncode}): {' '.join(cmd)}\nstderr={res.stderr}")
    lines = res.stdout.splitlines()
    if not lines:
        raise RuntimeError(f"Empty stdout from {' '.join(cmd)}")
    stats = {}
    for tok in lines[0].split():
        k, v = tok.split("=", 1)
        stats[k] = float(v)
    samples = [float(x) for x in lines[1:]] if dump else None
    return stats, samples, res.stderr


def _null_db(ref, got):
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


class TestW6UseDampNewton(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CC:
            raise unittest.SkipTest("No C++ compiler found")
        cls._tmpdir = tempfile.TemporaryDirectory(prefix="gmk_w6_usedamp_")
        cls.tmp = cls._tmpdir.name
        cls.src = os.path.join(cls.tmp, "harness.cpp")
        _write_text(cls.src, CPP_HARNESS)
        cls.inc_cur = os.path.dirname(BUNDLE_H)
        cls.bundle_txt = _read_text(BUNDLE_H)
        cls.newton_txt = _read_text(NEWTON_H)

        base_flags = [
            "-O3",
            "-DGMK_DEV_MASK=((1u<<0)|(1u<<1)|(1u<<4))",
            "-DGMK_DK_FASTPATH=0",
        ]
        san_flags = [
            "-O1",
            "-g",
            "-fsanitize=address,undefined",
            "-fno-omit-frame-pointer",
            "-fno-sanitize-recover=all",
            "-DGMK_TRACK_RT_ALLOC",
            "-DGMK_DEV_MASK=((1u<<0)|(1u<<1)|(1u<<4))",
            "-DGMK_DK_FASTPATH=0",
            "-DGMK_DK_STEP_TOL=1e-7",
        ]

        jobs = {
            "san": (cls.inc_cur, os.path.join(cls.tmp, "h_san"), san_flags),
            "cur": (cls.inc_cur, os.path.join(cls.tmp, "h_cur"), base_flags + ["-DGMK_DK_STEP_TOL=1e-7"]),
            "ref": (
                cls.inc_cur,
                os.path.join(cls.tmp, "h_ref"),
                base_flags + ["-DGMK_DK_STEP_TOL=0.0", "-DGMK_DK_LIBM_REF"],
            ),
        }

        base_txt, cls.base_reverted = _revert_usedamp(cls.bundle_txt)
        if cls.base_reverted:
            base_dir = os.path.join(cls.tmp, "base")
            os.makedirs(base_dir, exist_ok=True)
            _write_text(os.path.join(base_dir, "gmk_dk_runtime.h"), base_txt)
            jobs["base"] = (base_dir, os.path.join(cls.tmp, "h_base"), base_flags + ["-DGMK_DK_STEP_TOL=1e-7"])

        cls.bins = {}
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = {
                name: ex.submit(_compile_harness, cls.src, inc, out_bin, flags)
                for name, (inc, out_bin, flags) in jobs.items()
            }
            for name, fut in futs.items():
                cls.bins[name] = fut.result()

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def test_gate1_static_invariants_and_sanitizers(self):
        missing = _check_static_invariants(self.newton_txt)
        self.assertEqual(missing, [], f"Missing useDamp invariants in 04_model_newton.h: {missing}")

        for mode, name in STIMULI:
            stats, _, stderr = _run_harness(self.bins["san"], mode, dump=False)
            self.assertEqual(stderr, "", f"Unexpected sanitizer stderr on {name}: {stderr}")
            self.assertEqual(int(stats["fails"]), 0, f"fails>0 on {name}: {stats}")
            self.assertEqual(int(stats["nan_inf"]), 0, f"nan_inf>0 on {name}: {stats}")
            self.assertEqual(int(stats["rt_allocs"]), 0, f"rt_allocs>0 on {name}: {stats}")
            print(
                f"[GATE1 SAN {name:10s}] fails=0 nan_inf=0 rt_allocs=0 "
                f"hits_ge_100={int(stats['hits_ge_100'])} max_it={int(stats['max_it'])} "
                f"mean_it={stats['mean_it']:.4f}"
            )

    def test_gate2_convergence_fidelity_and_interleaved_ab(self):
        cur_stats = {}
        cur_out = {}
        ref_out = {}
        for mode, name in STIMULI:
            sc, yc, err_c = _run_harness(self.bins["cur"], mode, dump=True)
            sr, yr, err_r = _run_harness(self.bins["ref"], mode, dump=True)
            self.assertEqual(err_c, "")
            self.assertEqual(err_r, "")
            self.assertEqual(int(sr["fails"]), 0, f"REF fails>0 on {name}: {sr}")
            cur_stats[name] = sc
            cur_out[name] = yc
            ref_out[name] = yr

        # Verify CUR convergence contracts first (produces direct behavioral RED if unpatched).
        s_loud = cur_stats["15kHz_loud"]
        s_nom = cur_stats["1kHz_nom"]
        s_step = cur_stats["step_clip"]
        iter_ratio_cur = s_loud["mean_it"] / max(s_nom["mean_it"], 1e-9)

        self.assertEqual(int(s_loud["fails"]), 0, f"CUR 15kHz_loud fails>0: {s_loud}")
        self.assertEqual(int(s_loud["nan_inf"]), 0, f"CUR 15kHz_loud nan_inf>0: {s_loud}")
        self.assertEqual(int(s_loud["hits_ge_100"]), 0, f"CUR 15kHz_loud hits_ge_100!=0: {s_loud}")
        self.assertLess(s_loud["mean_it"], 9.0, f"CUR 15kHz_loud mean_it>=9.0: {s_loud}")
        self.assertLess(int(s_loud["max_it"]), 30, f"CUR 15kHz_loud max_it>=30: {s_loud}")
        self.assertLess(iter_ratio_cur, 5.0, f"CUR iter_ratio>=5.0: {iter_ratio_cur:.4f}")

        self.assertEqual(int(s_nom["fails"]), 0, f"CUR 1kHz_nom fails>0: {s_nom}")
        self.assertEqual(int(s_step["fails"]), 0, f"CUR step_clip fails>0: {s_step}")
        self.assertEqual(int(s_step["nan_inf"]), 0, f"CUR step_clip nan_inf>0: {s_step}")
        self.assertLessEqual(int(s_step["max_it"]), 13, f"CUR step_clip max_it>13: {s_step}")
        self.assertLess(s_step["mean_it"], 1.3, f"CUR step_clip mean_it>=1.3: {s_step}")

        for _, name in STIMULI:
            rms_ref, pk_ref = _null_db(ref_out[name], cur_out[name])
            self.assertLessEqual(rms_ref, -120.0, f"CUR vs REF RMS > -120dB on {name}: {rms_ref:.2f}")
            self.assertLessEqual(pk_ref, -120.0, f"CUR vs REF Peak > -120dB on {name}: {pk_ref:.2f}")

        self.assertTrue(
            self.base_reverted,
            "Cannot construct BASE by reverting useDamp in gmk_dk_runtime.h (patch not yet present)",
        )

        # Interleaved ABABAB (5 trials, alternating order) across all 3 stimuli.
        base_out = {}
        base_stats = {}
        print("\n=== GATE2 INTERLEAVED ABABAB (5 trials, alternating order, 96kHz, N=4096) ===")
        for mode, name in STIMULI:
            base_ns = []
            cur_ns = []
            for t in range(5):
                if t % 2 == 0:
                    sb, yb, _ = _run_harness(self.bins["base"], mode, dump=(t == 0))
                    sc, _, _ = _run_harness(self.bins["cur"], mode, dump=False)
                else:
                    sc, _, _ = _run_harness(self.bins["cur"], mode, dump=False)
                    sb, yb, _ = _run_harness(self.bins["base"], mode, dump=False)
                base_ns.append(sb["ns"])
                cur_ns.append(sc["ns"])
                if t == 0:
                    base_out[name] = yb
                    base_stats[name] = sb

            rms_base, pk_base = _null_db(base_out[name], cur_out[name])
            rms_ref, pk_ref = _null_db(ref_out[name], cur_out[name])
            med_base = statistics.median(base_ns)
            med_cur = statistics.median(cur_ns)
            print(
                f"[AB {name:10s}] BASE={med_base:.1f}ns(it={base_stats[name]['mean_it']:.4f},"
                f"max={int(base_stats[name]['max_it'])},h100={int(base_stats[name]['hits_ge_100'])}) "
                f"CUR={med_cur:.1f}ns(it={cur_stats[name]['mean_it']:.4f},"
                f"max={int(cur_stats[name]['max_it'])},h100={int(cur_stats[name]['hits_ge_100'])}) "
                f"null_base={rms_base:.1f}/{pk_base:.1f}dB null_ref={rms_ref:.1f}/{pk_ref:.1f}dB"
            )
            self.assertLessEqual(rms_base, -120.0, f"CUR vs BASE RMS > -120dB on {name}: {rms_base:.2f}")
            self.assertLessEqual(pk_base, -120.0, f"CUR vs BASE Peak > -120dB on {name}: {pk_base:.2f}")

        rms_nom_b, pk_nom_b = _null_db(base_out["1kHz_nom"], cur_out["1kHz_nom"])
        self.assertEqual(rms_nom_b, -300.0, f"1kHz_nom not bit-identical RMS vs BASE: {rms_nom_b}")
        self.assertEqual(pk_nom_b, -300.0, f"1kHz_nom not bit-identical Peak vs BASE: {pk_nom_b}")

        iter_ratio_base = base_stats["15kHz_loud"]["mean_it"] / max(base_stats["1kHz_nom"]["mean_it"], 1e-9)
        self.assertGreaterEqual(int(base_stats["15kHz_loud"]["hits_ge_100"]), 200)
        self.assertLess(cur_stats["15kHz_loud"]["mean_it"], base_stats["15kHz_loud"]["mean_it"] * 0.65)
        self.assertLess(iter_ratio_cur, iter_ratio_base * 0.65)
        print(f"  => iter_ratio BASE={iter_ratio_base:.4f}x -> CUR={iter_ratio_cur:.4f}x")

    def test_gate3_runtime_mutations_killed(self):
        # Baseline CUR must pass both static invariants and behavioral contract first.
        missing = _check_static_invariants(self.newton_txt)
        self.assertEqual(missing, [], f"Baseline 04_model_newton.h missing static invariants: {missing}")
        cur_s, _, _ = _run_harness(self.bins["cur"], 1, dump=False)
        self.assertEqual(int(cur_s["fails"]), 0)
        self.assertEqual(int(cur_s["nan_inf"]), 0)
        self.assertEqual(int(cur_s["hits_ge_100"]), 0)
        self.assertLess(cur_s["mean_it"], 8.5)
        self.assertLess(int(cur_s["max_it"]), 30)

        m1_bundle, m1_ok = _revert_usedamp(self.bundle_txt)
        m2_bundle, m2_ok = _make_m2_partial_usedamp(self.bundle_txt)
        m2_newton, m2_n_ok = _make_m2_partial_usedamp(self.newton_txt)
        m3_bundle, m3_ok = _make_m3_corrupt_threshold(self.bundle_txt)
        self.assertTrue(m1_ok, "Failed to generate M1 mutant")
        self.assertTrue(m2_ok and m2_n_ok, "Failed to generate M2 mutant")
        self.assertTrue(m3_ok, "Failed to generate M3 mutant")

        # Non-benchmarking mutation checks: -O1 preserves exact Newton iteration counts
        # while avoiding redundant -O3 codegen; m1 reuses the identical BASE binary.
        flags = [
            "-O1",
            "-DGMK_DEV_MASK=((1u<<0)|(1u<<1)|(1u<<4))",
            "-DGMK_DK_FASTPATH=0",
            "-DGMK_DK_STEP_TOL=1e-7",
        ]
        mut_specs = [
            ("m2", m2_bundle),
            ("m3", m3_bundle),
        ]
        mut_bins = {}
        if self.base_reverted and "base" in self.bins:
            mut_bins["m1"] = self.bins["base"]
        else:
            mut_specs.insert(0, ("m1", m1_bundle))
        with tempfile.TemporaryDirectory(prefix="gmk_w6_mut_") as mtmp:
            jobs = {}
            for name, txt in mut_specs:
                d = os.path.join(mtmp, name)
                os.makedirs(d, exist_ok=True)
                _write_text(os.path.join(d, "gmk_dk_runtime.h"), txt)
                jobs[name] = (d, os.path.join(mtmp, f"h_{name}"))

            with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
                futs = {
                    name: ex.submit(_compile_harness, self.src, d, out_bin, flags)
                    for name, (d, out_bin) in jobs.items()
                }
                for name, fut in futs.items():
                    mut_bins[name] = fut.result()

            # M1: full revert useDamp -> damped must hit >= 200 maxiter=100 samples and mean_it >= 10.0.
            s1, _, _ = _run_harness(mut_bins["m1"], 1, dump=False)
            self.assertGreaterEqual(int(s1["hits_ge_100"]), 200, f"M1 survived: {s1}")
            self.assertGreaterEqual(s1["mean_it"], 10.0, f"M1 survived: {s1}")
            print(f"[GATE3 M1 KILLED] hits_ge_100={int(s1['hits_ge_100'])} mean_it={s1['mean_it']:.4f} max_it={int(s1['max_it'])}")

            # M2: partial useDamp must fail static invariants AND behavioral stale-LU chord check.
            m2_missing = _check_static_invariants(m2_newton)
            self.assertTrue(m2_missing, "M2 unexpectedly passed static invariants")
            s2, _, _ = _run_harness(mut_bins["m2"], 1, dump=False)
            self.assertTrue(
                s2["mean_it"] > 8.5 or int(s2["max_it"]) >= 30,
                f"M2 survived behavioral check: {s2}",
            )
            print(
                f"[GATE3 M2 KILLED] static_missing={len(m2_missing)} "
                f"mean_it={s2['mean_it']:.4f} max_it={int(s2['max_it'])} hits_ge_100={int(s2['hits_ge_100'])}"
            )

            # M3: corrupt threshold it >= 12 -> it >= 100 must hit >= 200 maxiter=100 samples.
            s3, _, _ = _run_harness(mut_bins["m3"], 1, dump=False)
            self.assertGreaterEqual(int(s3["hits_ge_100"]), 200, f"M3 survived: {s3}")
            print(f"[GATE3 M3 KILLED] hits_ge_100={int(s3['hits_ge_100'])} mean_it={s3['mean_it']:.4f} max_it={int(s3['max_it'])}")


# ---- the gate: damping early is for tube-only circuits ----
GMK_PY = os.path.join(KIT, "tools", "gmk.py")
BRIDGE = os.path.join(os.path.dirname(KIT), "fixtures", "bridge_suite")

FIXTURE_CARDS = """* gmk: UNVERIFIED src=test_fixture
.MODEL TT TRIODE (MU=100 EX=1.4 KG1=1060 KP=600 KVB=300 RGI=2000)
* gmk: UNVERIFIED src=test_fixture
.MODEL PEN PENTODE (MU=41.06 EX=1.07 KG1=647.3 KG2=2469 KP=216.3 KVB=12.15)
"""
# A triode stage beside discrete_preamp, both fed from IN: the BJT half still needs the undamped steps.
MIXED_TUBE = """RGS9 R 68k 1=IN 2=G9
V9 TRIODE TT P=P9 G=G9 K=K9
RP9 R 100k 1=B2 2=P9
RK9 R 1k5 1=K9 2=0V
C9 C 100n 1=P9 2=X9
RX9 R 1M 1=X9 2=OUT
"""
PENTODE_NET = """# pentode stage
.section MAIN 1
RIN R 1M 1=IN 2=0V
RGS R 68k 1=IN 2=G
V1 PENTODE PEN P=OUT G2=S G=G K=K
RP R 100k 1=B2 2=OUT
RS R 470k 1=B2 2=S
CS C 100n 1=S 2=0V
RK R 1k5 1=K 2=0V
CK C 47n 1=K 2=0V
RL R 1M 1=OUT 2=0V
"""
GATE_CPP = r"""
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include MODEL_HEADER

int main(int argc, char** argv) {
    if (argc < 6) return 2;
    const double fs = std::atof(argv[1]), freq = std::atof(argv[2]), amp = std::atof(argv[3]);
    const int n = std::atoi(argv[4]);
    constexpr double kTwoPi = 6.28318530717958647692;
    gmkdk::Model m;
    m.prepare(*MODEL_NS::configs[0], fs, nullptr);
    std::FILE* f = std::fopen(argv[5], "wb");
    if (!f) return 3;
    long hits = 0, mx = 0;
    for (int i = 0; i < n; ++i) {
        const long before = m.iters;
        const double y = m.process(amp * std::sin(kTwoPi * freq * i / fs));
        const long it = m.iters - before;
        hits += it >= 100;
        mx = it > mx ? it : mx;
        std::fwrite(&y, sizeof y, 1, f);
    }
    std::fclose(f);
    std::printf("dcok=%d iters=%ld hits=%ld max_it=%ld fails=%ld\n", m.dcok ? 1 : 0, m.iters, hits, mx, m.fails);
    return 0;
}
"""
# circuit -> (fs, freq, amp, samples)
GATE_CASES = {
    "preamp": ((48000, 15000, 2.0, 48000), (96000, 15000, 2.0, 4096), (48000, 1000, 2.0, 4096)),
    "mixed": ((48000, 15000, 6.0, 4096), (96000, 15000, 3.0, 4096), (48000, 1000, 6.0, 4096)),
    "pentode": ((48000, 15000, 6.0, 4096), (96000, 15000, 6.0, 4096)),
}
_GATE_CALL = "(it >= 12 && tubesOnly())"
_GATE_BODY = "for (const auto& d : dev) if (d.kind != 4 && d.kind != 9) return false; return true;"


class TestW6TubeGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CC:
            raise unittest.SkipTest("No C++ compiler found")
        cls._tmpdir = tempfile.TemporaryDirectory(prefix="gmk_w6_gate_")
        cls.tmp = cls._tmpdir.name
        cls.src = os.path.join(cls.tmp, "gate.cpp")
        _write_text(cls.src, GATE_CPP)
        preamp = _read_text(os.path.join(BRIDGE, "discrete_preamp.net"))
        nets = {"preamp": preamp, "mixed": preamp.rstrip("\n") + "\n" + MIXED_TUBE, "pentode": PENTODE_NET}
        lib = os.path.join(cls.tmp, "cards.lib")
        _write_text(lib, FIXTURE_CARDS + _read_text(os.path.join(KIT, "models", "audio_std.lib")))
        rails = os.path.join(cls.tmp, "map.tsv")
        _write_text(rails, _read_text(os.path.join(BRIDGE, "discrete_preamp_map.tsv")).rstrip("\n") + "\nB2\t-\ttest rail\tUNVERIFIED\t250\n")
        cls.headers = {}
        for name, text in nets.items():
            net = os.path.join(cls.tmp, name + ".net")
            out = os.path.join(cls.tmp, name)
            _write_text(net, text)
            cmd = [sys.executable, "-I", GMK_PY, "dk", "emit", net, "--models", lib, "--map", rails, "--gnd", "0V,GND",
                   "--in", "IN", "--out", "OUT", "--name", name, "--config", "MAIN=", "--outdir", out]
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if res.returncode != 0:
                raise RuntimeError(f"dk emit {name} rc={res.returncode}\n{res.stdout}\n{res.stderr}")
            stale = os.path.join(out, "gmk_dk_runtime.h")                      # emit drops its own copy next to the header: the -I one must win
            if os.path.exists(stale):
                os.remove(stale)
            cls.headers[name] = os.path.join(out, name + "_dk.h")
        cls.bundle_txt = _read_text(BUNDLE_H)
        base_txt, ok = _revert_usedamp(cls.bundle_txt)
        if not ok:
            raise RuntimeError("cannot build BASE: the useDamp hunk is not in gmk_dk_runtime.h")
        cls.out = cls._run_all({"base": base_txt, "cur": cls.bundle_txt}, GATE_CASES)

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    @classmethod
    def _run_all(cls, runtimes, cases, pairs=None):
        """{(runtime, circuit, case index): (stats, output bytes)}, builds and runs in parallel."""
        def one(rt, circuit):
            tag = f"{rt}_{circuit}"
            exe = os.path.join(cls.tmp, tag)
            inc = os.path.join(cls.tmp, "rt_" + rt)
            _compile_harness(cls.src, inc, exe, ["-O1", f'-DMODEL_HEADER="{cls.headers[circuit]}"', f"-DMODEL_NS={circuit}"])
            got = {}
            for i, case in enumerate(cases[circuit]):
                raw = f"{exe}_{i}.f64"
                res = subprocess.run([exe, *map(str, case), raw], capture_output=True, text=True, check=False)
                if res.returncode != 0:
                    raise RuntimeError(f"{tag} case {case} rc={res.returncode} {res.stderr}")
                with open(raw, "rb") as f:
                    data = f.read()
                got[(rt, circuit, i)] = ({k: int(v) for k, v in (x.split("=") for x in res.stdout.split())}, data)
            return got

        for rt, txt in runtimes.items():
            inc = os.path.join(cls.tmp, "rt_" + rt)
            os.makedirs(inc, exist_ok=True)
            _write_text(os.path.join(inc, "gmk_dk_runtime.h"), txt)
        merged = {}
        work = list(pairs) if pairs is not None else [(rt, circuit) for rt in runtimes for circuit in cases]
        with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
            for fut in [ex.submit(one, rt, circuit) for rt, circuit in work]:
                merged.update(fut.result())
        return merged

    def _assert_same_as_base(self, circuit):
        for i, case in enumerate(GATE_CASES[circuit]):
            (sb, yb), (sc, yc) = self.out[("base", circuit, i)], self.out[("cur", circuit, i)]
            print(f"[GATE {circuit} {case}] BASE={sb} CUR={sc} identical={yb == yc}")
            self.assertEqual(sb["dcok"], 1)
            self.assertEqual(sc, sb, f"{circuit} {case}: solver work changed")
            self.assertTrue(yb == yc, f"{circuit} {case}: output is not byte-identical to BASE")

    def test_bjt_preamp_is_byte_identical_to_base(self):
        self._assert_same_as_base("preamp")

    def test_mixed_tube_and_bjt_is_byte_identical_to_base(self):
        self._assert_same_as_base("mixed")

    def test_pentode_stage_is_damped_early(self):
        for i, case in enumerate(GATE_CASES["pentode"]):
            (sb, yb), (sc, yc) = self.out[("base", "pentode", i)], self.out[("cur", "pentode", i)]
            rms, pk = _null_db(*([x[0] for x in struct.iter_unpack("<d", y)] for y in (yb, yc)))
            print(f"[GATE pentode {case}] BASE={sb} CUR={sc} null={rms:.1f}/{pk:.1f}dB")
            self.assertEqual((sc["dcok"], sc["fails"]), (1, 0))
            self.assertLess(sc["max_it"], sb["max_it"])
            self.assertLess(sc["iters"], sb["iters"])
            self.assertLessEqual(max(rms, pk), -120.0)

    def test_gate_mutants_are_killed(self):
        txt = self.bundle_txt
        self.assertEqual((txt.count(_GATE_CALL), txt.count(_GATE_BODY)), (1, 1), "gate not found in gmk_dk_runtime.h")
        mutants = {
            "nogate": txt.replace(_GATE_CALL, "it >= 12"),
            "anytube": txt.replace(_GATE_BODY, "for (const auto& d : dev) if (d.kind == 4 || d.kind == 9) return true; return false;"),
            "notpentode": txt.replace(_GATE_BODY, "for (const auto& d : dev) if (d.kind != 4) return false; return true;"),
        }
        cases = {"preamp": GATE_CASES["preamp"][1:2], "mixed": GATE_CASES["mixed"][:1], "pentode": GATE_CASES["pentode"][:1]}
        got = self._run_all(
            mutants,
            cases,
            pairs=(("nogate", "preamp"), ("anytube", "mixed"), ("anytube", "preamp"), ("notpentode", "pentode")),
        )
        for mutant, circuit, i in (("nogate", "preamp", 1), ("anytube", "mixed", 0)):
            stats, y = got[(mutant, circuit, 0)]
            base_stats, base_y = self.out[("base", circuit, i)]
            print(f"[GATE MUTANT {mutant}] {circuit} BASE={base_stats} MUTANT={stats}")
            self.assertGreater(stats["iters"], 2 * base_stats["iters"], f"{mutant} survived")
            self.assertFalse(y == base_y, f"{mutant} survived")
        self.assertEqual(got[("anytube", "preamp", 0)][1], self.out[("base", "preamp", 1)][1], "only the mixed circuit can kill anytube")
        self.assertEqual(got[("notpentode", "pentode", 0)][1], self.out[("base", "pentode", 0)][1])
        self.assertFalse(got[("notpentode", "pentode", 0)][1] == self.out[("cur", "pentode", 0)][1], "notpentode survived")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
