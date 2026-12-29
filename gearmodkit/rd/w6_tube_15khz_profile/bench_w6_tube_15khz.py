#!/usr/bin/env python3
"""W6-T1: Root-cause profiler & interleaved A/B benchmark for tube 96kHz 15kHz_loud.

Runs strictly on isolated tempfile.TemporaryDirectory() copies of
gearmodkit/kit/templates/gmk_dk_runtime.h without touching gearmodkit/kit/.
"""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
RUNTIME_H = os.path.join(REPO_ROOT, "gearmodkit", "kit", "templates", "gmk_dk_runtime.h")

STIM_NAMES = ["1kHz_nom", "15kHz_loud", "step_clip"]

TUBE_CIRCUIT_CPP = r"""
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "gmk_dk_runtime.h"

static constexpr double kPi = 3.14159265358979323846;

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
    t.p[0] = 100.0; t.p[1] = 1.4; t.p[2] = 1060.0; t.p[3] = 600.0; t.p[4] = 300.0;
    t.p[5] = 1e-9; t.p[6] = 1.5;
    cfg.dev = {t};
    return cfg;
}

static double makeSample(int mode, int i, double fs) {
    if (mode == 0) return 0.5 * std::sin(2.0 * kPi * 1000.0 * i / fs);
    if (mode == 1) return 6.0 * std::sin(2.0 * kPi * 15000.0 * i / fs);
    return (i < 16) ? 0.0 : (((i / 64) % 2 == 0) ? 12.0 : -12.0);
}
"""

PROBE_MAIN_CPP = TUBE_CIRCUIT_CPP + r"""
static int pct(std::vector<int>& v, double q) {
    if (v.empty()) return 0;
    std::sort(v.begin(), v.end());
    size_t idx = size_t(std::clamp(q * (v.size() - 1), 0.0, double(v.size() - 1)));
    return v[idx];
}

int main() {
    const double fs = 96000.0;
    const int N = 4096;
    const gmkdk::Config cfg = makeTubeStage();
    std::printf("{\n  \"telemetry\": {\n");
    for (int mode = 0; mode < 3; ++mode) {
        gmkdk::Model m;
        m.prepare(cfg, fs, nullptr);
        if (!m.dcok) { std::fprintf(stderr, "dc failed\n"); return 3; }
        std::vector<int> per;
        per.reserve(N);
        int hits20 = 0, hits100 = 0, fail100 = 0, dampedCnt = 0, srcCnt = 0;
        long clamps = 0, vgkClamps = 0, dmaxGrow = 0, maxIt = 0, maxSmp = -1;
        double maxCD = 0.0;
        int nanInf = 0;
        for (int i = 0; i < N; ++i) {
            gmkdk::w6_reset_sample();
            gmkdk::w6_cur_sample = i;
            gmkdk::w6_trace_on = (mode == 1 && i == 13);
            double x = makeSample(mode, i, fs);
            double y = m.process(x);
            if (!std::isfinite(y)) ++nanInf;
            int it = int(gmkdk::w6_smp_iters);
            per.push_back(it);
            if (it >= 20) ++hits20;
            if (it >= 100) ++hits100;
            if (it > maxIt) { maxIt = it; maxSmp = i; }
            if (gmkdk::w6_smp_fail100) ++fail100;
            if (gmkdk::w6_smp_damped) ++dampedCnt;
            if (gmkdk::w6_smp_srcstep) ++srcCnt;
            clamps += gmkdk::w6_smp_clamps;
            vgkClamps += gmkdk::w6_smp_vgk_clamps;
            dmaxGrow += gmkdk::w6_smp_dmax_grow;
            if (gmkdk::w6_smp_max_cd > maxCD) maxCD = gmkdk::w6_smp_max_cd;
        }
        double sum = 0.0;
        for (int x : per) sum += x;
        double mean = sum / double(N);
        const char* names[3] = {"1kHz_nom", "15kHz_loud", "step_clip"};
        std::printf("    \"%s\": {\"mean_it\": %.4f, \"p50\": %d, \"p95\": %d, \"p99\": %d, \"max_it\": %ld, "
                    "\"max_sample\": %ld, \"hits_ge_20\": %d, \"hits_ge_100\": %d, \"fail100\": %d, "
                    "\"damped_entries\": %d, \"src_step_calls\": %d, \"clamps\": %ld, \"vgk_clamps\": %ld, "
                    "\"dmax_grow\": %ld, \"max_clamp_delta\": %.6f, \"fails\": %ld, \"nan_inf\": %d}%s\n",
                    names[mode], mean, pct(per, 0.50), pct(per, 0.95), pct(per, 0.99), maxIt, maxSmp,
                    hits20, hits100, fail100, dampedCnt, srcCnt, clamps, vgkClamps, dmaxGrow, maxCD,
                    long(m.fails), nanInf, (mode < 2) ? "," : "");
    }
    std::printf("  },\n  \"orbit_trace_s13\": [\n");
    bool first = true;
    for (const auto& rec : gmkdk::w6_trace_records) {
        if (!first) std::printf(",\n");
        first = false;
        std::printf("    {\"pass\": \"%s\", \"it\": %d, \"v_pk\": %.6f, \"v_gk\": %.6f, "
                    "\"dv_pk\": %.6e, \"dv_gk\": %.6e, \"post_pk\": %.6f, \"post_gk\": %.6f, "
                    "\"clamped\": %d, \"clamp_delta\": %.6f, \"rmax\": %.6e}",
                    rec.damped ? "damped" : "undamped", rec.it,
                    rec.v0, rec.v1, rec.dv0, rec.dv1, rec.p0, rec.p1,
                    rec.clamped ? 1 : 0, rec.cd, rec.rmax);
    }
    std::printf("\n  ]\n}\n");
    return 0;
}
"""

BENCH_MAIN_CPP = TUBE_CIRCUIT_CPP + r"""
int main(int argc, char** argv) {
    const double fs = 96000.0;
    const int N = 4096;
    const int mode = (argc > 1) ? std::atoi(argv[1]) : 1;
    const char* outPath = (argc > 2) ? argv[2] : nullptr;
    const int reps = (argc > 3) ? std::atoi(argv[3]) : 5;
    const gmkdk::Config cfg = makeTubeStage();

    gmkdk::Model m;
    m.prepare(cfg, fs, nullptr);
    if (!m.dcok) { std::fprintf(stderr, "dc failed\n"); return 3; }
    std::vector<double> out(N);

    // Capture waveform and iteration count
    m.iters = 0; m.samples = 0; m.maxit = 0; m.fails = 0;
    int h100 = 0;
    int nanInf = 0;
    for (int i = 0; i < N; ++i) {
        long prevIt = m.iters;
        double y = m.process(makeSample(mode, i, fs));
        if (!std::isfinite(y)) ++nanInf;
        long dit = m.iters - prevIt;
        if (dit >= 100) ++h100;
        out[i] = y;
    }
    double meanIt = double(m.iters) / double(N);
    long maxIt = long(m.maxit);
    long fails = long(m.fails);

    if (outPath && outPath[0]) {
        FILE* f = std::fopen(outPath, "wb");
        if (f) {
            std::fwrite(out.data(), sizeof(double), size_t(N), f);
            std::fclose(f);
        }
    }

    // Timing across `reps` passes (take median)
    std::vector<double> nsPerSmp;
    nsPerSmp.reserve(size_t(reps));
    volatile double sink = 0.0;
    for (int r = 0; r < reps; ++r) {
        gmkdk::Model mt;
        mt.prepare(cfg, fs, nullptr);
        auto t0 = std::chrono::steady_clock::now();
        double acc = 0.0;
        for (int i = 0; i < N; ++i) acc += mt.process(makeSample(mode, i, fs));
        auto t1 = std::chrono::steady_clock::now();
        sink = acc;
        double ns = std::chrono::duration<double, std::nano>(t1 - t0).count() / double(N);
        nsPerSmp.push_back(ns);
    }
    (void)sink;
    std::sort(nsPerSmp.begin(), nsPerSmp.end());
    double medNs = nsPerSmp[nsPerSmp.size() / 2];

    std::printf("{\"mean_it\": %.4f, \"max_it\": %ld, \"hits_ge_100\": %d, \"fails\": %ld, "
                "\"nan_inf\": %d, \"ns_per_smp\": %.2f}\n",
                meanIt, maxIt, h100, fails, nanInf, medNs);
    return 0;
}
"""


def instrument_runtime(src: str) -> str:
    """Add per-sample telemetry and s=13 orbit trace hooks to a temp copy of gmk_dk_runtime.h."""
    hooks = r"""
struct W6TraceRec { bool damped; int it; double v0, v1, dv0, dv1, p0, p1, cd, rmax; bool clamped; };
inline int w6_cur_sample = -1;
inline bool w6_trace_on = false;
inline long w6_smp_iters = 0;
inline bool w6_smp_fail100 = false;
inline bool w6_smp_damped = false;
inline bool w6_smp_srcstep = false;
inline long w6_smp_clamps = 0;
inline long w6_smp_vgk_clamps = 0;
inline long w6_smp_dmax_grow = 0;
inline double w6_smp_max_cd = 0.0;
inline std::vector<W6TraceRec> w6_trace_records;
inline void w6_reset_sample() {
    w6_smp_iters = 0; w6_smp_fail100 = false; w6_smp_damped = false; w6_smp_srcstep = false;
    w6_smp_clamps = 0; w6_smp_vgk_clamps = 0; w6_smp_dmax_grow = 0; w6_smp_max_cd = 0.0;
}
"""
    anchor_struct = "struct Trip { int r, c; double v; };"
    assert anchor_struct in src, "anchor struct Trip not found"
    src = src.replace(anchor_struct, hooks + "\n" + anchor_struct, 1)

    anchor_sp = "if (!newton(pin.data(), 100, GMK_DK_NEWTON_TOL, false, kStepTol)) {"
    assert anchor_sp in src, "anchor solvePorts newton call not found"
    src = src.replace(
        anchor_sp,
        "if (!newton(pin.data(), 100, GMK_DK_NEWTON_TOL, false, kStepTol)) {\n"
        "            w6_smp_fail100 = true; w6_smp_damped = true;",
        1,
    )

    anchor_ss = "if (!newton(pin.data(), 200, GMK_DK_NEWTON_TOL, true) && !sourceStep()) {"
    assert anchor_ss in src, "anchor sourceStep call not found"
    src = src.replace(
        anchor_ss,
        "if (!newton(pin.data(), 200, GMK_DK_NEWTON_TOL, true) && (w6_smp_srcstep = true, !sourceStep())) {",
        1,
    )

    anchor_cl = "bool clamped = limit(vn.data(), v.data());"
    assert src.count(anchor_cl) == 1, f"expected 1 limit() anchor in newtonN, got {src.count(anchor_cl)}"
    inst_cl = """double w6_pre0 = vn[0], w6_pre1 = (n > 1 ? vn[1] : 0.0);
            bool clamped = limit(vn.data(), v.data());
            double w6_cd = 0.0;
            if (clamped) {
                ++w6_smp_clamps;
                if (n > 1 && vn[1] != w6_pre1) ++w6_smp_vgk_clamps;
                for (int q = 0; q < n; ++q) {
                    double pre = (q == 0 ? w6_pre0 : (q == 1 ? w6_pre1 : vn[q]));
                    w6_cd = std::max(w6_cd, std::fabs(vn[q] - pre));
                }
                if (w6_cd > w6_smp_max_cd) w6_smp_max_cd = w6_cd;
            }
            if (w6_trace_on && ((!damped && it <= 12) || (damped && it <= 30))) {
                w6_trace_records.push_back({damped, it, v[0], (n > 1 ? v[1] : 0.0),
                    dv[0], (n > 1 ? dv[1] : 0.0), vn[0], (n > 1 ? vn[1] : 0.0),
                    w6_cd, rmax, clamped});
            }"""
    src = src.replace(anchor_cl, inst_cl, 1)

    anchor_upd = "if (clamped) {\n                if (!damped && luValid && !windupChanged(it) && clampDelta <= 0.1"
    assert src.count(anchor_upd) == 1, "expected 1 post-P3 luValid invalidation anchor"
    src = src.replace(
        anchor_upd,
        "if (dmax > 0.25 * prev) ++w6_smp_dmax_grow;\n            " + anchor_upd,
        1,
    )

    # Track per-sample iterations across both undamped and damped newtonN calls
    src = src.replace(
        "++samples; iters += it; maxit = std::max<long>(maxit, it); return true;",
        "w6_smp_iters += it; ++samples; iters += it; maxit = std::max<long>(maxit, it); return true;",
    )
    src = src.replace(
        "++samples; iters += maxiter; maxit = std::max<long>(maxit, maxiter); ++fails; return false;",
        "w6_smp_iters += maxiter; ++samples; iters += maxiter; maxit = std::max<long>(maxit, maxiter); ++fails; return false;",
    )
    return src


def patch_runtime(src: str, variant: str) -> str:
    """Apply an isolated A/B mitigation patch to a temp copy of gmk_dk_runtime.h."""
    if variant == "BASE":
        return src
    if variant in ("MIT_D_early_damp_only", "MIT_B_bt_early_damp"):
        anchor_j = "            const bool needJ = it == 1 || !luValid || damped || (it == 2 && prev > 1e-2);\n"
        assert src.count(anchor_j) == 1, f"expected 1 needJ anchor in newtonN, got {src.count(anchor_j)}"
        src = src.replace(
            anchor_j,
            "            const bool useDamp = damped || it >= 12;\n"
            "            const bool needJ = it == 1 || !luValid || useDamp || (it == 2 && prev > 1e-2);\n",
            1,
        )
        anchor_d = "            if (damped) {\n"
        assert src.count(anchor_d) == 1, f"expected 1 `if (damped)` anchor in newtonN, got {src.count(anchor_d)}"
        src = src.replace(anchor_d, "            if (useDamp) {\n", 1)
        anchor_c = "                if (!damped && luValid && !windupChanged(it) && clampDelta <= 0.1"
        assert src.count(anchor_c) == 1, f"expected 1 P3 chordOnClamp anchor, got {src.count(anchor_c)}"
        src = src.replace(
            anchor_c,
            "                if (!useDamp && luValid && !windupChanged(it) && clampDelta <= 0.1",
            1,
        )
        if variant == "MIT_D_early_damp_only":
            return src
        anchor_pre = "            bool clamped = limit(vn.data(), v.data());\n"
        assert src.count(anchor_pre) == 1, "expected 1 limit anchor"
        bt_block = (
            "            bool clamped = limit(vn.data(), v.data());\n"
            "            if (!damped && it >= 2 && it < 12) {\n"
            "                double dtry = 0.0;\n"
            "                for (int q = 0; q < n; ++q) dtry = std::max(dtry, std::fabs(vn[q] - v[q]));\n"
            "                double lam = 1.0;\n"
            "                int bt = 0;\n"
            "                while (dtry > 2.0 * prev && bt < 12) {\n"
            "                    lam *= 0.5; ++bt;\n"
            "                    for (int q = 0; q < n; ++q) vn[q] = v[q] + lam * dv[q];\n"
            "                    clamped = limit(vn.data(), v.data());\n"
            "                    dtry = 0.0;\n"
            "                    for (int q = 0; q < n; ++q) dtry = std::max(dtry, std::fabs(vn[q] - v[q]));\n"
            "                }\n"
            "            }\n"
        )
        return src.replace(anchor_pre, bt_block, 1)
    raise ValueError(f"Unknown variant: {variant}")


def compile_bin(inc_dir: str, cpp_path: str, out_bin: str, extra_flags=None) -> None:
    cmd = [
        "g++", "-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror",
        "-I", inc_dir,
        "-DGMK_DEV_MASK=((1u<<0)|(1u<<1)|(1u<<4))",
        "-DGMK_DK_FASTPATH=0",
    ]
    if extra_flags:
        cmd.extend(extra_flags)
    else:
        cmd.append("-DGMK_DK_STEP_TOL=1e-7")
    cmd.extend([cpp_path, "-o", out_bin, "-lm"])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Compile failed ({cmd}):\n{res.stderr}")


def read_f64(path: str):
    import array
    a = array.array("d")
    with open(path, "rb") as f:
        a.frombytes(f.read())
    return a


def null_db(a, b):
    assert len(a) == len(b)
    sum_sq = 0.0
    ref_sq = 0.0
    peak_err = 0.0
    ref_pk = 0.0
    for x, y in zip(a, b):
        d = x - y
        sum_sq += d * d
        ref_sq += y * y
        ad = abs(d)
        if ad > peak_err:
            peak_err = ad
        ay = abs(y)
        if ay > ref_pk:
            ref_pk = ay
    rms_err = math.sqrt(sum_sq / len(a))
    rms_ref = max(math.sqrt(ref_sq / len(a)), 1e-30)
    rms_db = -300.0 if rms_err == 0.0 else 20.0 * math.log10(rms_err / rms_ref)
    pk_db = -300.0 if peak_err == 0.0 else 20.0 * math.log10(peak_err / max(ref_pk, 1e-30))
    return round(rms_db, 2), round(pk_db, 2)


def run_benchmark(trials: int = 5) -> dict:
    with open(RUNTIME_H, "r", encoding="utf-8") as f:
        orig_src = f.read()

    results = {
        "trials": trials,
        "fs": 96000,
        "samples": 4096,
        "variants": {},
        "ab_interleaved_ns_per_smp": {},
    }

    with tempfile.TemporaryDirectory() as td:
        # 1. Instrumented root-cause probe
        inst_dir = os.path.join(td, "inst")
        os.makedirs(inst_dir)
        with open(os.path.join(inst_dir, "gmk_dk_runtime.h"), "w", encoding="utf-8") as f:
            f.write(instrument_runtime(orig_src))
        probe_cpp = os.path.join(inst_dir, "probe.cpp")
        with open(probe_cpp, "w", encoding="utf-8") as f:
            f.write(PROBE_MAIN_CPP)
        probe_bin = os.path.join(inst_dir, "probe")
        compile_bin(inst_dir, probe_cpp, probe_bin)
        p_res = subprocess.run([probe_bin], capture_output=True, text=True, check=True)
        probe_data = json.loads(p_res.stdout)
        results["root_cause"] = probe_data
        t_nom = probe_data["telemetry"]["1kHz_nom"]["mean_it"]
        t_loud = probe_data["telemetry"]["15kHz_loud"]["mean_it"]
        results["root_cause"]["iter_ratio_15k_over_1k"] = round(t_loud / t_nom, 4)

        # 2. Build REF, BASE, MIT_B_bt_early_damp, MIT_D_early_damp_only
        variants = ["BASE", "MIT_B_bt_early_damp", "MIT_D_early_damp_only"]
        bins = {}
        waves = {}

        # Reference build (unpatched, step_tol=0, libm_ref)
        ref_dir = os.path.join(td, "REF")
        os.makedirs(ref_dir)
        with open(os.path.join(ref_dir, "gmk_dk_runtime.h"), "w", encoding="utf-8") as f:
            f.write(orig_src)
        ref_cpp = os.path.join(ref_dir, "bench.cpp")
        with open(ref_cpp, "w", encoding="utf-8") as f:
            f.write(BENCH_MAIN_CPP)
        ref_bin = os.path.join(ref_dir, "bench")
        compile_bin(ref_dir, ref_cpp, ref_bin, ["-DGMK_DK_STEP_TOL=0.0", "-DGMK_DK_LIBM_REF"])
        waves["REF"] = {}
        for mode, sname in enumerate(STIM_NAMES):
            wp = os.path.join(ref_dir, f"{sname}.f64")
            subprocess.run([ref_bin, str(mode), wp, "1"], capture_output=True, text=True, check=True)
            waves["REF"][sname] = read_f64(wp)

        for var in variants:
            vdir = os.path.join(td, var)
            os.makedirs(vdir)
            with open(os.path.join(vdir, "gmk_dk_runtime.h"), "w", encoding="utf-8") as f:
                f.write(patch_runtime(orig_src, var))
            vcpp = os.path.join(vdir, "bench.cpp")
            with open(vcpp, "w", encoding="utf-8") as f:
                f.write(BENCH_MAIN_CPP)
            vbin = os.path.join(vdir, "bench")
            compile_bin(vdir, vcpp, vbin)
            bins[var] = vbin
            waves[var] = {}
            results["variants"][var] = {}
            for mode, sname in enumerate(STIM_NAMES):
                wp = os.path.join(vdir, f"{sname}.f64")
                r = subprocess.run([vbin, str(mode), wp, "1"], capture_output=True, text=True, check=True)
                data = json.loads(r.stdout)
                waves[var][sname] = read_f64(wp)
                results["variants"][var][sname] = data
            r_nom = results["variants"][var]["1kHz_nom"]["mean_it"]
            r_loud = results["variants"][var]["15kHz_loud"]["mean_it"]
            results["variants"][var]["iter_ratio_15k_over_1k"] = round(r_loud / r_nom, 4)

        # 3. Fidelity nulls vs BASE and vs REF
        for var in variants:
            for sname in STIM_NAMES:
                rb, pb = null_db(waves[var][sname], waves["BASE"][sname])
                rr, pr = null_db(waves[var][sname], waves["REF"][sname])
                results["variants"][var][sname]["null_vs_base_rms_db"] = rb
                results["variants"][var][sname]["null_vs_base_peak_db"] = pb
                results["variants"][var][sname]["null_vs_ref_rms_db"] = rr
                results["variants"][var][sname]["null_vs_ref_peak_db"] = pr

        # 4. Interleaved ABABAB timing (trials rounds, alternating order)
        for var in variants:
            results["ab_interleaved_ns_per_smp"][var] = {s: [] for s in STIM_NAMES}

        for t in range(trials):
            order = variants if (t % 2 == 0) else list(reversed(variants))
            for var in order:
                for mode, sname in enumerate(STIM_NAMES):
                    r = subprocess.run([bins[var], str(mode), "", "3"], capture_output=True, text=True, check=True)
                    d = json.loads(r.stdout)
                    results["ab_interleaved_ns_per_smp"][var][sname].append(d["ns_per_smp"])

        results["ab_median_ns_per_smp"] = {}
        for var in variants:
            results["ab_median_ns_per_smp"][var] = {}
            for sname in STIM_NAMES:
                arr = sorted(results["ab_interleaved_ns_per_smp"][var][sname])
                results["ab_median_ns_per_smp"][var][sname] = arr[len(arr) // 2]

    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    ap.add_argument("--trials", type=int, default=5, help="Number of interleaved AB trials (>= 5)")
    args = ap.parse_args()

    res = run_benchmark(trials=max(1, args.trials))
    if args.json:
        print(json.dumps(res, indent=2))
        return

    print("=== W6-T1 Root-Cause Telemetry (tube 96kHz, N=4096) ===")
    for sname in STIM_NAMES:
        d = res["root_cause"]["telemetry"][sname]
        print(
            f"  {sname:10s}: mean={d['mean_it']:.3f} p50={d['p50']} p95={d['p95']} p99={d['p99']} "
            f"max={d['max_it']}(s={d['max_sample']}) h>=20={d['hits_ge_20']} h>=100={d['hits_ge_100']} "
            f"fail100={d['fail100']} damped={d['damped_entries']} srcStep={d['src_step_calls']} "
            f"clamps={d['clamps']} vgkClamps={d['vgk_clamps']} dmaxGrow={d['dmax_grow']} "
            f"maxCD={d['max_clamp_delta']:.3f} fails={d['fails']} nan={d['nan_inf']}"
        )
    print(f"  iter_ratio (15kHz_loud / 1kHz_nom): {res['root_cause']['iter_ratio_15k_over_1k']:.3f}x")
    print(f"\n=== Interleaved A/B Results ({res['trials']} trials, median ns/smp) ===")
    for var in ["BASE", "MIT_B_bt_early_damp", "MIT_D_early_damp_only"]:
        print(f"  [{var}] iter_ratio={res['variants'][var]['iter_ratio_15k_over_1k']:.3f}x")
        for sname in STIM_NAMES:
            d = res["variants"][var][sname]
            ns = res["ab_median_ns_per_smp"][var][sname]
            print(
                f"    {sname:10s}: mean={d['mean_it']:.3f} max={d['max_it']:3d} h100={d['hits_ge_100']:3d} "
                f"fails={d['fails']} nan={d['nan_inf']} med_ns={ns:.1f} "
                f"vs_base={d['null_vs_base_rms_db']:.1f}/{d['null_vs_base_peak_db']:.1f}dB "
                f"vs_ref={d['null_vs_ref_rms_db']:.1f}/{d['null_vs_ref_peak_db']:.1f}dB"
            )


if __name__ == "__main__":
    main()
