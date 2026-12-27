#!/usr/bin/env python3
"""Task 3 (Goi 2.1b) unit tests for P3: vTan warm-start bound guard +
1-2 Chord steps on mild pnjlim clamping in newtonN.

Uses Python stdlib unittest only (no pytest).
"""
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
DK_RT = os.path.join(KIT, "templates", "dk_rt")
BUNDLE = os.path.join(KIT, "templates", "gmk_dk_runtime.h")

CC = shutil.which("g++") or shutil.which("clang++")


def null_db(ref, got):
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


CPP_HARNESS = r"""
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#ifndef GMK_DEV_MASK
#define GMK_DEV_MASK ((1u<<0)|(1u<<1)|(1u<<4))
#endif
#ifndef GMK_DK_STEP_TOL
#define GMK_DK_STEP_TOL 1e-5
#endif
#ifndef GMK_DK_FASTPATH
#define GMK_DK_FASTPATH 0
#endif

#include "gmk_dk_runtime.h"

// 0: Diode anti-parallel clipper with RC coupling (M=3, ns=1, nv=2)
static gmkdk::Config makeDiodeClipper() {
    gmkdk::Config cfg{};
    cfg.M = 3; cfg.ns = 1; cfg.nv = 2;
    cfg.npotgroups = 0; cfg.hasEc = false; cfg.gshift = 0.0;
    // Nodes: 0=in (voltage source), 1=out (across diodes + Rload), 2=Isource
    cfg.G0 = {
        {0, 0, 1.0/1000.0}, {0, 1, -1.0/1000.0},
        {1, 0, -1.0/1000.0}, {1, 1, 1.0/1000.0 + 1.0/10000.0},
        {0, 2, 1.0}, {2, 0, 1.0}
    };
    cfg.bu = {{2, 0, 1.0}};
    cfg.d = {{1, 0, 1.0}};
    // Capacitor 10 nF on node 1 to ground (canonical U=1, Q=C scaling)
    const double C = 10e-9;
    cfg.U = {{1, 0, 1.0}};
    cfg.Q = {{0, 1, C}};
    // Anti-parallel silicon diodes on node 1
    cfg.Nv = {{0, 1, 1.0}, {1, 1, -1.0}};
    cfg.Ni = {{1, 0, 1.0}, {1, 1, -1.0}};
    gmkdk::Dev d0{}; d0.kind = 0; d0.k = 0; d0.p[0] = 2.5e-9; d0.p[1] = 1.75;
    gmkdk::Dev d1{}; d1.kind = 0; d1.k = 1; d1.p[0] = 2.5e-9; d1.p[1] = 1.75;
    cfg.dev = {d0, d1};
    return cfg;
}

// 1: Common-emitter BJT overdrive stage (M=5, ns=2, nv=2)
static gmkdk::Config makeBjtStage() {
    gmkdk::Config cfg{};
    cfg.M = 5; cfg.ns = 2; cfg.nv = 2;
    cfg.npotgroups = 0; cfg.hasEc = false; cfg.gshift = 0.0;
    // Nodes: 0=Vin, 1=Base, 2=Collector, 3=Emitter, 4=I_vin
    const double Rin = 2200.0, Rb1 = 100000.0, Rb2 = 22000.0, Rc = 4700.0, Re = 1000.0;
    auto addG = [&](int a, int b, double g) {
        if (a >= 0) cfg.G0.push_back({a, a, g});
        if (b >= 0) cfg.G0.push_back({b, b, g});
        if (a >= 0 && b >= 0) { cfg.G0.push_back({a, b, -g}); cfg.G0.push_back({b, a, -g}); }
    };
    addG(0, 1, 1.0 / Rin);
    addG(1, -1, 1.0 / Rb1 + 1.0 / Rb2);
    addG(2, -1, 1.0 / Rc);
    addG(3, -1, 1.0 / Re);
    cfg.G0.push_back({0, 4, 1.0});
    cfg.G0.push_back({4, 0, 1.0});
    cfg.bu = {{4, 0, 1.0}};
    cfg.bdc = {{1, 0, 12.0 / Rb1}, {2, 0, 12.0 / Rc}};
    cfg.d = {{2, 0, 1.0}};
    // Caps: Cin-like shunt on base (100pF) and Ce bypass on emitter (100nF)
    cfg.U = {{1, 0, 1.0}, {3, 1, 1.0}};
    cfg.Q = {{0, 1, 100e-12}, {1, 3, 100e-9}};
    // BJT: port 0 = Vbe = V(1)-V(3), port 1 = Vbc = V(1)-V(2)
    // Collector current enters node 2 (from port 0), base current enters node 1 (from port 1)
    cfg.Nv = {{0, 1, 1.0}, {0, 3, -1.0}, {1, 1, 1.0}, {1, 2, -1.0}};
    cfg.Ni = {{2, 0, 1.0}, {3, 0, -1.0}, {1, 1, 1.0}, {3, 1, -1.0}};
    gmkdk::Dev q{};
    q.kind = 1; q.k = 0;
    q.p[0] = 1.4e-14; q.p[1] = 200.0; q.p[2] = 2.0;
    q.p[3] = 1.0; q.p[4] = 1.0; q.p[5] = 80.0;
    q.p[7] = 0.002; q.p[8] = 0.01; q.p[9] = 1e-13; q.p[10] = 1.5; q.p[13] = 0.5;
    cfg.dev = {q};
    return cfg;
}

// 2: Koren triode gain stage with grid current (M=4, ns=1, nv=2)
static gmkdk::Config makeTubeStage() {
    gmkdk::Config cfg{};
    cfg.M = 4; cfg.ns = 1; cfg.nv = 2;
    cfg.npotgroups = 0; cfg.hasEc = false; cfg.gshift = 0.0;
    // Nodes: 0=Vin, 1=Grid, 2=Plate, 3=I_vin (cathode grounded via small bias)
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
    // Plate shunt cap 47pF (canonical U=1, Q=C scaling)
    cfg.U = {{2, 0, 1.0}};
    cfg.Q = {{0, 2, 47e-12}};
    // Triode: port 0 = Vpk = V(2), port 1 = Vgk = V(1)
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
    if (mode == 0) return 0.5 * std::sin(kTwoPi * 1000.0 * i / fs);    // 1 kHz nominal
    if (mode == 1) return 6.0 * std::sin(kTwoPi * 15000.0 * i / fs);   // 15 kHz loud
    // hard-clip step-on alternating every 64 samples
    if (i < 16) return 0.0;
    return ((i / 64) % 2 == 0) ? 12.0 : -12.0;
}

int main(int argc, char** argv) {
    if (argc < 5) {
        std::fprintf(stderr, "usage: %s <circuit 0..2> <fs> <mode 0..2> <N> [out.bin]\n", argv[0]);
        return 2;
    }
    const int cidx = std::atoi(argv[1]);
    const double fs = std::atof(argv[2]);
    const int mode = std::atoi(argv[3]);
    const int N = std::atoi(argv[4]);
    const char* outPath = (argc >= 6) ? argv[5] : nullptr;

    gmkdk::Config cfg = (cidx == 0) ? makeDiodeClipper() : (cidx == 1) ? makeBjtStage() : makeTubeStage();
    gmkdk::Model m;
    m.prepare(cfg, fs, nullptr);
    if (!m.dcok) {
        std::fprintf(stderr, "dc failed circuit=%d fs=%.0f\n", cidx, fs);
        return 3;
    }

    // Warm up briefly then measure
    std::vector<double> out(size_t(N), 0.0);
    const auto t0 = std::chrono::steady_clock::now();
    for (int i = 0; i < N; ++i) {
        out[size_t(i)] = m.process(makeSample(mode, i, fs));
    }
    const auto t1 = std::chrono::steady_clock::now();
    const double nsPerSample = std::chrono::duration<double, std::nano>(t1 - t0).count() / double(N);

    if (outPath) {
        FILE* f = std::fopen(outPath, "wb");
        if (!f) return 4;
        std::fwrite(out.data(), sizeof(double), out.size(), f);
        std::fclose(f);
    }
    std::printf("fails=%ld iters=%ld maxit=%ld avg_it=%.4f ns=%.2f\n",
                m.fails, m.iters, m.maxit, double(m.iters) / double(std::max(1, N)), nsPerSample);
    return 0;
}
"""


def parse_stats(stdout):
    d = {}
    for tok in stdout.strip().split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            d[k] = float(v)
    return d


def read_f64(path):
    with open(path, "rb") as f:
        data = f.read()
    return list(struct.unpack(f"<{len(data)//8}d", data))


class TestP21bP3ChordFlatness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CC:
            raise unittest.SkipTest("No C++ compiler found")
        cls.tmp = tempfile.mkdtemp(prefix="gmk_p21b_p3_")
        cls.src = os.path.join(cls.tmp, "harness.cpp")
        with open(cls.src, "w", encoding="utf-8") as f:
            f.write(CPP_HARNESS)
        cls.bin_opt = os.path.join(cls.tmp, "harness_opt")
        cls.bin_ref = os.path.join(cls.tmp, "harness_ref")
        cls.bin_san = os.path.join(cls.tmp, "harness_san")
        inc = os.path.dirname(BUNDLE)
        subprocess.run(
            [CC, "-O2", "-std=c++17", "-Wall", "-Wextra", "-Werror",
             "-DGMK_DK_STEP_TOL=1e-7",
             "-I", inc, cls.src, "-o", cls.bin_opt],
            check=True,
        )
        subprocess.run(
            [CC, "-O2", "-std=c++17", "-Wall", "-Wextra", "-Werror",
             "-DGMK_DK_STEP_TOL=0.0", "-DGMK_DK_LIBM_REF",
             "-I", inc, cls.src, "-o", cls.bin_ref],
            check=True,
        )
        subprocess.run(
            [CC, "-O1", "-std=c++17", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
             "-Wall", "-Wextra", "-Werror", "-I", inc, cls.src, "-o", cls.bin_san],
            check=True,
        )

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_static_p3_invariants(self):
        with open(os.path.join(DK_RT, "02_model_core.h"), "r", encoding="utf-8") as f:
            core = f.read()
        with open(os.path.join(DK_RT, "04_model_newton.h"), "r", encoding="utf-8") as f:
            newton = f.read()

        # P3 guards and invariants
        self.assertIn("std::isfinite(vtq) && std::fabs(vtq) < 1e5", core)
        self.assertIn("int chordOnClamp = 0;", newton)
        self.assertIn("clampDelta <= 0.1", newton)
        self.assertIn("chordOnClamp < 2", newton)
        self.assertIn("if (stepTol > 0.0 && !clamped && luValid)", newton)
        self.assertIn("if (dmax < tol && rmax < 1e-8)", newton)

        # No bare std::fma outside #if defined(__FMA__) in modified templates
        for name, txt in [("02_model_core.h", core), ("04_model_newton.h", newton)]:
            in_fma = False
            for ln, line in enumerate(txt.splitlines(), 1):
                s = line.strip()
                if s.startswith("#if") and "__FMA__" in s:
                    in_fma = True
                elif s.startswith("#endif") and in_fma:
                    in_fma = False
                if not in_fma and re.search(r"\bstd::fma\s*\(", line):
                    self.fail(f"Bare std::fma found in {name}:{ln}: {line}")

    def test_null_convergence_and_flatness(self):
        circuits = [(0, "diode"), (1, "bjt"), (2, "tube")]
        rates = [48000, 96000]
        modes = [(0, "1kHz_nom"), (1, "15kHz_loud"), (2, "step_clip")]
        n_samp = 4096

        for cidx, cname in circuits:
            for fs in rates:
                iter_map = {}
                ns_map = {}
                for midx, mname in modes:
                    opt_out = os.path.join(self.tmp, f"opt_{cname}_{fs}_{midx}.bin")
                    ref_out = os.path.join(self.tmp, f"ref_{cname}_{fs}_{midx}.bin")
                    r_opt = subprocess.run([self.bin_opt, str(cidx), str(fs), str(midx), str(n_samp), opt_out],
                                           check=True, capture_output=True, text=True)
                    r_ref = subprocess.run([self.bin_ref, str(cidx), str(fs), str(midx), str(n_samp), ref_out],
                                           check=True, capture_output=True, text=True)
                    so = parse_stats(r_opt.stdout)
                    sr = parse_stats(r_ref.stdout)
                    self.assertEqual(int(so["fails"]), 0, f"fails>0 on opt {cname} {fs} {mname}: {r_opt.stdout}")
                    self.assertEqual(int(sr["fails"]), 0, f"fails>0 on ref {cname} {fs} {mname}: {r_ref.stdout}")
                    rms_db, pk_db = null_db(read_f64(ref_out), read_f64(opt_out))
                    iter_map[mname] = so["avg_it"]
                    ns_map[mname] = so["ns"]
                    print(f"[{cname:5s} {fs:5d}Hz {mname:10s}] fails=0 "
                          f"opt_it={so['avg_it']:.3f}(max {int(so['maxit'])}) "
                          f"ref_it={sr['avg_it']:.3f} "
                          f"ns={so['ns']:.1f} null_rms={rms_db:.1f}dB null_pk={pk_db:.1f}dB")
                    self.assertLessEqual(rms_db, -120.0, f"RMS null > -120 dB on {cname} {fs} {mname}: {rms_db:.2f}")
                    self.assertLessEqual(pk_db, -120.0, f"Peak null > -120 dB on {cname} {fs} {mname}: {pk_db:.2f}")
                worst_it = max(iter_map.values())
                ratio_it = worst_it / max(iter_map["1kHz_nom"], 1e-9)
                worst_ns = max(ns_map.values())
                ratio_ns = worst_ns / max(ns_map["1kHz_nom"], 1e-9)
                print(f"  => FLATNESS {cname} {fs}Hz: worst/1kHz_iter={ratio_it:.2f}x  worst/1kHz_ns={ratio_ns:.2f}x")

    def test_asan_ubsan_step_clip(self):
        for cidx in (0, 1, 2):
            for midx in (1, 2):
                r = subprocess.run([self.bin_san, str(cidx), "96000", str(midx), "1024"],
                                   check=True, capture_output=True, text=True)
                s = parse_stats(r.stdout)
                self.assertEqual(int(s["fails"]), 0, f"ASAN/UBSAN fails>0 c={cidx} m={midx}: {r.stdout}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
