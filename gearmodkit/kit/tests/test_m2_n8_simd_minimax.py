#!/usr/bin/env python3
"""M2 Item 1 (N8 SIMD nv<=16, minimax Exp/Tanh/Log, HiirUp2/Down2, solverFails) tests.

Stdlib-only, unittest-based, complies with test_selftest_contract.py.
"""
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(KIT))
RUNTIME_H = os.path.join(KIT, "templates", "gmk_dk_runtime.h")
BASE_SRC = os.path.join(REPO, "gearmodkit", "VDL_COMP_DSP_Base_1_0_4", "source")

CC = shutil.which("g++") or shutil.which("clang++")


def null_db(ref, got):
    assert len(ref) == len(got) and len(ref) > 0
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
        pk_ref = max(pk_ref, abs(a))
        pk_err = max(pk_err, abs(d))
    if s_ref == 0.0:
        return (-300.0 if s_err == 0.0 else 0.0, -300.0 if pk_err == 0.0 else 0.0)
    rms_db = -300.0 if s_err == 0.0 else 10.0 * math.log10(s_err / s_ref)
    pk_db = -300.0 if pk_err == 0.0 else 20.0 * math.log10(pk_err / pk_ref)
    return (rms_db, pk_db)


MINIMAX_CPP = r"""
#include <cmath>
#include <cstdio>
#include <limits>
#include "gmk_dk_runtime.h"

int main() {
    int fails = 0;
    double maxExpRel = 0.0, maxTanhErr = 0.0, maxLogRel = 0.0;

    // fastExp over [-45, 200]
    for (int i = 0; i <= 24500; ++i) {
        double x = -45.0 + 245.0 * (i / 24500.0);
        double got = gmkdk::fastExp(x);
        double ref = std::exp(x);
        double rel = std::fabs(got - ref) / ref;
        if (!(rel < 1e-12)) {
            if (fails < 5) std::printf("fastExp fail x=%.6f got=%.17g ref=%.17g rel=%.3e\n", x, got, ref, rel);
            ++fails;
        }
        if (rel > maxExpRel) maxExpRel = rel;
    }
    // Check wide range [-700, 700]
    for (int i = -700; i <= 700; ++i) {
        double x = double(i) + 0.37;
        double got = gmkdk::fastExp(x);
        double ref = std::exp(x);
        if (ref > 1e-300 && std::isfinite(ref)) {
            double rel = std::fabs(got - ref) / ref;
            if (!(rel < 1e-12)) {
                if (fails < 5) std::printf("fastExp wide fail x=%.6f rel=%.3e\n", x, rel);
                ++fails;
            }
            if (rel > maxExpRel) maxExpRel = rel;
        }
    }
    // Check upper finite boundary [709.0, 709.78] where k=1024 would overflow IEEE-754 exponent 2047 if unsplit
    for (double x : {709.0, 709.436, 709.437, 709.5, 709.78}) {
        double got = gmkdk::fastExp(x);
        double ref = std::exp(x);
        double rel = std::isfinite(got) ? std::fabs(got - ref) / ref : 1.0;
        if (!(std::isfinite(got) && rel < 1e-12)) {
            std::printf("fastExp hi-edge fail x=%.4f got=%.17g ref=%.17g rel=%.3e\n", x, got, ref, rel);
            ++fails;
        }
        if (rel > maxExpRel) maxExpRel = rel;
    }
    // expCutoff edge cases
    if (gmkdk::expCutoff(-45.0) != 0.0 || gmkdk::expCutoff(-100.0) != 0.0) {
        std::printf("expCutoff(-45) != 0\n"); ++fails;
    }
    double e200 = gmkdk::expCutoff(200.0), e250 = gmkdk::expCutoff(250.0);
    if (!std::isfinite(e200) || e200 != e250) {
        std::printf("expCutoff(200/250) clamp fail: %.17g vs %.17g\n", e200, e250); ++fails;
    }
    double enan = gmkdk::expCutoff(std::numeric_limits<double>::quiet_NaN());
    if (!std::isnan(enan)) {
        std::printf("expCutoff(NaN) expected NaN got %.17g\n", enan); ++fails;
    }
    // Also check -Inf / +Inf
    if (gmkdk::expCutoff(-std::numeric_limits<double>::infinity()) != 0.0) {
        std::printf("expCutoff(-Inf) != 0\n"); ++fails;
    }
    if (!std::isfinite(gmkdk::expCutoff(std::numeric_limits<double>::infinity()))) {
        std::printf("expCutoff(+Inf) not clamped finite\n"); ++fails;
    }

    // fastTanh over [-25, 25] + extremes
    for (int i = -25000; i <= 25000; ++i) {
        double x = i / 1000.0;
        double got = gmkdk::fastTanh(x);
        double ref = std::tanh(x);
        double err = std::fabs(got - ref);
        double rel = (std::fabs(ref) > 1e-30) ? err / std::fabs(ref) : err;
        double m = std::min(err, rel);
        if (!(err < 1e-12 && m < 1e-12)) {
            if (fails < 5) std::printf("fastTanh fail x=%.6f got=%.17g ref=%.17g err=%.3e\n", x, got, ref, err);
            ++fails;
        }
        if (err > maxTanhErr) maxTanhErr = err;
    }
    if (gmkdk::fastTanh(1000.0) != 1.0 || gmkdk::fastTanh(-1000.0) != -1.0) {
        std::printf("fastTanh extreme fail\n"); ++fails;
    }
    if (!std::isnan(gmkdk::fastTanh(std::numeric_limits<double>::quiet_NaN()))) {
        std::printf("fastTanh(NaN) fail\n"); ++fails;
    }

    // fastLog over [1e-15, 1e15] log-spaced + near 1.0
    for (int i = 0; i <= 20000; ++i) {
        double x = std::pow(10.0, -15.0 + 30.0 * (i / 20000.0));
        double got = gmkdk::fastLog(x);
        double ref = std::log(x);
        double denom = std::max(1.0, std::fabs(ref));
        double err = std::fabs(got - ref) / denom;
        if (!(err < 1e-12)) {
            if (fails < 5) std::printf("fastLog fail x=%.6e got=%.17g ref=%.17g err=%.3e\n", x, got, ref, err);
            ++fails;
        }
        if (err > maxLogRel) maxLogRel = err;
    }
    for (int i = -1000; i <= 1000; ++i) {
        double x = 1.0 + i * 1e-6;
        double got = gmkdk::fastLog(x);
        double ref = std::log(x);
        double err = std::fabs(got - ref);
        if (!(err < 1e-12)) {
            if (fails < 5) std::printf("fastLog near1 fail x=%.9f err=%.3e\n", x, err);
            ++fails;
        }
        if (err > maxLogRel) maxLogRel = err;
    }
    if (gmkdk::fastLog(0.0) != -std::numeric_limits<double>::infinity()) {
        std::printf("fastLog(0) fail\n"); ++fails;
    }
    if (!std::isnan(gmkdk::fastLog(-1.0))) {
        std::printf("fastLog(-1) fail\n"); ++fails;
    }

    std::printf("minimax maxExpRel=%.3e maxTanhErr=%.3e maxLogErr=%.3e fails=%d\n",
                maxExpRel, maxTanhErr, maxLogRel, fails);
    return fails ? 1 : 0;
}
"""

NV12_NULL_CPP = r"""
#include <cmath>
#include <cstdio>
#include <vector>
#include "gmk_dk_runtime.h"

static gmkdk::Config makeNv12() {
    gmkdk::Config c;
    c.name = "nv12_bjt_diode";
    // 10 nodes + 1 voltage source (VCC=12V) = M=11, 2 caps (ns=2), 4 BJTs + 2 diodes = nv=10;
    // make it 5 BJTs + 2 diodes = nv=12!
    // Simpler: 12 independent-ish diode/BJT ports coupled through a resistive ladder + 2 caps so nv=12, ns=2.
    c.M = 20;
    c.ns = 2;
    c.nv = 12;
    c.G0 = {
        {0, 0, 1e-3}, {1, 1, 1e-3},
    };
    // Build 4 BJTs (8 ports: k=0,2,4,6) + 2 diodes (2 ports: k=8,9) + 1 JFET (2 ports: k=10) = 12 ports!
    // Nodes: 0=IN, 1..6 = BJT/diode/JFET internal nodes, 18=OUT, 19=VCC(row)
    // Simpler coupled 12-port circuit: each BJT/diode/JFET has resistors to ground and coupling between adjacent nodes.
    c.G0.clear();
    c.M = 16; // 0=IN, 1..12=ports, 13=OUT, 14=VCC node, 15=VCC current
    for (int i = 0; i <= 13; ++i) c.G0.push_back({i, i, 1e-3});
    // Couple IN -> 1, chain 1..12 -> OUT
    auto addR = [&](int a, int b, double r) {
        double g = 1.0 / r;
        if (a >= 0) c.G0.push_back({a, a, g});
        if (b >= 0) c.G0.push_back({b, b, g});
        if (a >= 0 && b >= 0) { c.G0.push_back({a, b, -g}); c.G0.push_back({b, a, -g}); }
    };
    addR(0, 1, 1000.0);
    for (int i = 1; i < 12; ++i) addR(i, i + 1, 2200.0);
    addR(12, 13, 1000.0);
    for (int i = 1; i <= 12; ++i) addR(i, -1, 10000.0);
    addR(0, -1, 100000.0);
    addR(13, -1, 10000.0);
    // Bias some nodes from VCC (node 14)
    addR(14, 2, 15000.0);
    addR(14, 4, 15000.0);
    addR(14, 6, 15000.0);
    addR(14, 8, 15000.0);
    // Voltage source VCC = 12V at node 14
    c.G0.push_back({14, 15, 1.0});
    c.G0.push_back({15, 14, 1.0});
    c.bdc = {{15, 0, 12.0}};
    c.bu = {{0, 0, 1.0}};
    c.d = {{13, 0, 1.0}};
    // 2 reactive caps
    c.U = {{1, 0, 1.0}, {12, 1, 1.0}};
    c.Q = {{0, 1, 1e-7}, {1, 12, 1e-7}};
    // Ports: Nv * x, Ni * i
    for (int k = 0; k < 12; ++k) {
        c.Nv.push_back({k, k + 1, 1.0});
        c.Ni.push_back({k + 1, k, 1.0});
    }
    // 4 BJTs (0..7)
    for (int b = 0; b < 4; ++b) {
        gmkdk::Dev d;
        d.kind = 1;
        d.k = b * 2;
        double p[20] = {3.008e-13, 294.3, 7.946, 1.008, 1.004, 63.2, 25.9, 0.1357, 0.1144,
                        1.861e-14, 1.541, 6.27e-14, 1.243, 0.5, 1.0, 0.85, 0.4683, 6.0, 1.0, 1e-6};
        for (int j = 0; j < 20; ++j) d.p[j] = p[j];
        c.dev.push_back(d);
    }
    // 2 diodes (8, 9)
    for (int i = 0; i < 2; ++i) {
        gmkdk::Dev d;
        d.kind = 0;
        d.k = 8 + i;
        double p[20] = {8.7678782e-11, 1.5465632, 5.8943272, 0, 0.001};
        for (int j = 0; j < 20; ++j) d.p[j] = p[j];
        c.dev.push_back(d);
    }
    // 1 JFET (10, 11)
    {
        gmkdk::Dev d;
        d.kind = 3;
        d.k = 10;
        double p[20] = {-1.2516109, 0.00055858324, 0.01, 1e-14, 1.0};
        for (int j = 0; j < 20; ++j) d.p[j] = p[j];
        c.dev.push_back(d);
    }
    c.npotgroups = 0;
    c.gshift = 1e-6;
    return c;
}

int main() {
    auto cfg = makeNv12();
    gmkdk::Model mL, mR;
    mL.prepare(cfg, 384000.0, nullptr);
    mR.prepare(cfg, 384000.0, nullptr);
    if (!mL.dcok || !mR.dcok) { std::fprintf(stderr, "DC FAIL\n"); return 2; }
    const int N = 4096;
    for (int i = 0; i < N; ++i) {
        double uL = 0.5 * std::sin(6.283185307179586 * 15000.0 * i / 384000.0);
        double uR = 0.8 * std::sin(6.283185307179586 * 3000.0 * i / 384000.0 + 0.4);
        double yL = 0, yR = 0;
        mL.processStereo(mR, uL, uR, yL, yR);
        float fl = float(yL), fr = float(yR);
        std::fwrite(&fl, sizeof(float), 1, stdout);
        std::fwrite(&fr, sizeof(float), 1, stdout);
    }
    return (mL.fails || mR.fails) ? 3 : 0;
}
"""

HIIR_CPP = r"""
#include <cmath>
#include <cstdio>
#include <vector>
#include "Transport.h"

int main() {
    vdl::HiirUp2 up;
    vdl::HiirDown2 down;
    auto measure = [&](double fhz, double fs) -> double {
        up.reset(); down.reset();
        const int N = 8192, skip = 1024;
        double sumSq = 0.0;
        for (int i = 0; i < N; ++i) {
            float x = std::sin(float(6.283185307179586 * fhz * i / fs));
            float a, b;
            up.process(x, a, b);
            float y = down.process(a, b);
            if (i >= skip) sumSq += double(y) * double(y);
        }
        double rms = std::sqrt(sumSq / (N - skip));
        return 20.0 * std::log10(std::max(rms / 0.7071067811865475, 1e-12));
    };
    // Passband 100 Hz .. 18 kHz at 48 kHz
    double maxRipple = 0.0;
    for (double f : {100.0, 1000.0, 5000.0, 10000.0, 15000.0, 18000.0}) {
        double db = measure(f, 48000.0);
        maxRipple = std::max(maxRipple, std::fabs(db));
        std::printf("hiir passband %.0f Hz: %.5f dB\n", f, db);
    }
    // Stopband rejection of half-band image (measure Down2 directly on input near fs/2..fs of the 2x rate)
    down.reset();
    const int N = 8192, skip = 1024;
    double maxStopDb = -200.0;
    for (double f : {28000.0, 32000.0, 36000.0, 40000.0, 44000.0}) {
        down.reset();
        double sumSq = 0.0;
        for (int i = 0; i < N; ++i) {
            float a = static_cast<float>(std::sin(6.283185307179586 * f * (2 * i) / 96000.0));
            float b = static_cast<float>(std::sin(6.283185307179586 * f * (2 * i + 1) / 96000.0));
            float y = down.process(a, b);
            if (i >= skip) sumSq += double(y) * double(y);
        }
        double db = 20.0 * std::log10(std::max(std::sqrt(sumSq / (N - skip)) / 0.7071067811865475, 1e-12));
        maxStopDb = std::max(maxStopDb, db);
        std::printf("hiir stopband %.0f Hz: %.2f dB\n", f, db);
    }
    int fails = 0;
    if (!(maxRipple < 0.05)) { std::printf("FAIL passband ripple %.5f >= 0.05 dB\n", maxRipple); ++fails; }
    if (!(maxStopDb < -60.0)) { std::printf("FAIL stopband %.2f >= -60 dB\n", maxStopDb); ++fails; }
    return fails ? 1 : 0;
}
"""

SOLVER_FAILS_CPP = r"""
#include "CompModel.h"
int main() {
    vdl_comp::CompModel m;
    return m.solverFails() == 0 ? 0 : 1;
}
"""



NV12_KEPT_LU_CPP = r"""
#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstring>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>
#define private public
#include "gmk_dk_runtime.h"
#undef private

static gmkdk::Config makeNv12KeptLuConfig() {
    gmkdk::Config c;
    c.name = "nv12_kept_lu";
    c.M = 12;
    c.ns = 0;
    c.nv = 12;
    for (int i = 0; i < 12; ++i) {
        c.G0.push_back({i, i, 2.0e-3});
        if (i + 1 < 12) {
            c.G0.push_back({i, i + 1, -0.5e-3});
            c.G0.push_back({i + 1, i, -0.5e-3});
        }
        c.Nv.push_back({i, i, 1.0});
        c.Ni.push_back({i, i, 1.0});
        c.bu.push_back({i, 0, 1.0e-3 * (1.0 + 0.05 * i)});
        c.d.push_back({0, i, 1.0 / 12.0});
        gmkdk::Dev d{};
        d.kind = 0;
        d.k = i;
        d.p[0] = 2.5e-9 * (1.0 + 0.1 * i);
        d.p[1] = 1.75;
        d.p[2] = 0.0;
        c.dev.push_back(d);
    }
    return c;
}

int main() {
    auto cfg = makeNv12KeptLuConfig();
    gmkdk::Model m;
    m.prepare(cfg, 192000.0, nullptr);
    if (!m.dcok) { std::fprintf(stderr, "DC FAIL\n"); return 2; }
    bool sawWi = false;
    for (int i = 0; i < 64; ++i) {
        double u = 0.8 + 0.01 * std::sin(6.283185307179586 * 1000.0 * i / 192000.0);
        double y = m.processSample(u);
        (void)y;
        if (m.wiOk) { sawWi = true; break; }
    }
    if (!sawWi) { std::fprintf(stderr, "FAIL: wiOk never triggered\n"); return 3; }
#if defined(GMK_KMT_AVX2)
    if (m.hasAvx2) {
        double maxJluCol = 0.0;
        for (int i = 0; i < 16 * 16; ++i) maxJluCol = std::max(maxJluCol, std::fabs(m.JluCol[i]));
        if (!(maxJluCol > 0.0)) {
            std::fprintf(stderr, "FAIL: JluCol is all zeros while wiOk=1 on AVX2\n");
            return 4;
        }
    }
#endif
    std::fwrite(m.Wi.data(), sizeof(double), m.Wi.size(), stdout);
    std::fwrite(m.WiK.data(), sizeof(double), m.WiK.size(), stdout);
    return 0;
}
"""



MIXED_SIGN_LU_CPP = r"""
#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstring>
#include <memory>
#include <mutex>
#include <random>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>
#define private public
#include "gmk_dk_runtime.h"
#undef private

template <int N>
static int checkN() {
    std::mt19937_64 rng(0xC0FFEE123456789ULL + N);
    std::uniform_real_distribution<double> dist(-1.0, 1.0);
    int fails = 0;
    for (int trial = 0; trial < 20; ++trial) {
        std::vector<int> bk(N), bz(N);
        int pos = 0;
        while (pos < N) {
            int rem = N - pos;
            int nb = (trial == 0) ? 1 : (1 + static_cast<int>(rng() % std::min(3, rem)));
            for (int l = 0; l < nb; ++l) { bk[pos + l] = pos; bz[pos + l] = nb; }
            pos += nb;
        }
        std::vector<double> Km(N * N), Ji(N * N, 0.0), rhs(N);
        for (int i = 0; i < N * N; ++i) Km[i] = dist(rng);
        for (int j = 0; j < N; ++j) {
            for (int r = 0; r < bz[j]; ++r) Ji[(bk[j] + r) * N + j] = dist(rng);
            rhs[j] = dist(rng);
        }
        gmkdk::Model a, b;
        for (gmkdk::Model* m : {&a, &b}) {
            m->nv = N; m->Km = Km; m->Ji = Ji; m->blk = bk; m->bsz = bz;
            m->Jlu.assign(N * N, 0.0); m->invd.assign(N, 0.0); m->jpiv.assign(N, 0);
            m->Wi.assign(N * N, 0.0); m->WiK.assign(N * N, 0.0);
            m->syncKmT(); m->luValid = false; m->wiOk = false;
        }
        a.hasAvx2 = true; b.hasAvx2 = false;
        a.template refreshJN<N>();
        b.template refreshJN<N>();
        std::vector<double> xa = rhs, xb = rhs;
        a.template luSolveN<N>(xa.data());
        b.template luSolveN<N>(xb.data());
        double maxDiff = 0.0, maxNorm = 1.0;
        for (int i = 0; i < N; ++i) {
            maxDiff = std::max(maxDiff, std::fabs(xa[i] - xb[i]));
            maxNorm = std::max(maxNorm, std::fabs(xb[i]));
        }
        if (!(maxDiff / maxNorm < 1e-10)) {
            std::fprintf(stderr, "FAIL N=%d trial=%d rel=%.3e\n", N, trial, maxDiff / maxNorm);
            ++fails;
        }
    }
    return fails;
}

int main() {
    int fails = checkN<9>() + checkN<12>() + checkN<16>();
    return fails ? 1 : 0;
}
"""

class TestM2N8SimdMinimax(unittest.TestCase):
    def test_minimax_fast_math_accuracy_and_guards(self):
        self.assertIsNotNone(CC, "g++ or clang++ required")
        with tempfile.TemporaryDirectory(prefix="m2_mm_") as td:
            src = os.path.join(td, "mm.cpp")
            exe = os.path.join(td, "mm")
            with open(src, "w", encoding="utf-8") as f:
                f.write(MINIMAX_CPP)
            res = subprocess.run(
                [CC, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", f"-I{os.path.dirname(RUNTIME_H)}", src, "-o", exe],
                capture_output=True, text=True,
            )
            self.assertEqual(res.returncode, 0, f"compile failed:\n{res.stdout}\n{res.stderr}")
            run = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, f"minimax check failed:\n{run.stdout}\n{run.stderr}")

    def test_nv12_avx2_minimax_vs_libm_scalar_null_below_120db(self):
        self.assertIsNotNone(CC, "g++ or clang++ required")
        with tempfile.TemporaryDirectory(prefix="m2_nv12_") as td:
            src = os.path.join(td, "nv12.cpp")
            exe_fast = os.path.join(td, "nv12_fast")
            exe_ref = os.path.join(td, "nv12_ref")
            with open(src, "w", encoding="utf-8") as f:
                f.write(NV12_NULL_CPP)
            inc = f"-I{os.path.dirname(RUNTIME_H)}"
            r1 = subprocess.run([CC, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", "-DGMK_DK_STEP_TOL=1e-6", inc, src, "-o", exe_fast], capture_output=True, text=True)
            self.assertEqual(r1.returncode, 0, f"fast compile failed:\n{r1.stderr}")
            r2 = subprocess.run([CC, "-std=c++17", "-O1", "-DGMK_DK_STEP_TOL=1e-6", "-DGMK_DK_LIBM_REF", "-DGMK_KMT_OFF", inc, src, "-o", exe_ref], capture_output=True, text=True)
            self.assertEqual(r2.returncode, 0, f"ref compile failed:\n{r2.stderr}")
            o1 = subprocess.run([exe_fast], capture_output=True)
            o2 = subprocess.run([exe_ref], capture_output=True)
            self.assertEqual(o1.returncode, 0, f"fast run failed rc={o1.returncode} {o1.stderr}")
            self.assertEqual(o2.returncode, 0, f"ref run failed rc={o2.returncode} {o2.stderr}")
            fast_vals = list(struct.unpack(f"<{len(o1.stdout)//4}f", o1.stdout))
            ref_vals = list(struct.unpack(f"<{len(o2.stdout)//4}f", o2.stdout))
            rms_db, pk_db = null_db(ref_vals, fast_vals)
            self.assertLess(rms_db, -120.0, f"nv=12 RMS null {rms_db:.2f} dB >= -120 dB")
            self.assertLess(pk_db, -120.0, f"nv=12 peak null {pk_db:.2f} dB >= -120 dB")

    def test_hiir_v130_passband_and_stopband(self):
        self.assertIsNotNone(CC, "g++ or clang++ required")
        with tempfile.TemporaryDirectory(prefix="m2_hiir_") as td:
            src = os.path.join(td, "hiir.cpp")
            exe = os.path.join(td, "hiir")
            with open(src, "w", encoding="utf-8") as f:
                f.write(HIIR_CPP)
            res = subprocess.run([CC, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", f"-I{BASE_SRC}", src, "-o", exe], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"hiir compile failed:\n{res.stderr}")
            run = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, f"hiir test failed:\n{run.stdout}\n{run.stderr}")

    def test_comp_model_solver_fails_api(self):
        self.assertIsNotNone(CC, "g++ or clang++ required")
        with tempfile.TemporaryDirectory(prefix="m2_sf_") as td:
            src = os.path.join(td, "sf.cpp")
            exe = os.path.join(td, "sf")
            with open(src, "w", encoding="utf-8") as f:
                f.write(SOLVER_FAILS_CPP)
            res = subprocess.run([CC, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", f"-I{BASE_SRC}", src, "-o", exe], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"solverFails compile failed:\n{res.stderr}")
            run = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0)



    def test_nv12_kept_lu_wi_wik_matches_scalar_ref(self):
        self.assertIsNotNone(CC, "g++ or clang++ required")
        with tempfile.TemporaryDirectory(prefix="m2_nv12_wi_") as td:
            src = os.path.join(td, "wi.cpp")
            exe_fast = os.path.join(td, "wi_fast")
            exe_ref = os.path.join(td, "wi_ref")
            with open(src, "w", encoding="utf-8") as f:
                f.write(NV12_KEPT_LU_CPP)
            inc = f"-I{os.path.dirname(RUNTIME_H)}"
            r1 = subprocess.run([CC, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", "-DGMK_DK_STEP_TOL=1e-6", inc, src, "-o", exe_fast], capture_output=True, text=True)
            self.assertEqual(r1.returncode, 0, f"fast compile failed:\n{r1.stderr}")
            r2 = subprocess.run([CC, "-std=c++17", "-O1", "-DGMK_DK_STEP_TOL=1e-6", "-DGMK_KMT_OFF", inc, src, "-o", exe_ref], capture_output=True, text=True)
            self.assertEqual(r2.returncode, 0, f"ref compile failed:\n{r2.stderr}")
            o1 = subprocess.run([exe_fast], capture_output=True)
            o2 = subprocess.run([exe_ref], capture_output=True)
            self.assertEqual(o1.returncode, 0, f"fast run failed rc={o1.returncode} {o1.stderr.decode(errors='replace')}")
            self.assertEqual(o2.returncode, 0, f"ref run failed rc={o2.returncode} {o2.stderr.decode(errors='replace')}")
            v1 = struct.unpack(f"<{len(o1.stdout)//8}d", o1.stdout)
            v2 = struct.unpack(f"<{len(o2.stdout)//8}d", o2.stdout)
            self.assertEqual(len(v1), len(v2))
            max_diff = max(abs(a - b) for a, b in zip(v1, v2))
            self.assertLess(max_diff, 1e-11, f"Wi/WiK max diff {max_diff:.3e} >= 1e-11")



    def test_mixed_sign_avx2_lu_n9_n12_n16(self):
        self.assertIsNotNone(CC, "g++ or clang++ required")
        with tempfile.TemporaryDirectory(prefix="m2_mixlu_") as td:
            src = os.path.join(td, "mixlu.cpp")
            exe = os.path.join(td, "mixlu")
            with open(src, "w", encoding="utf-8") as f:
                f.write(MIXED_SIGN_LU_CPP)
            res = subprocess.run(
                [CC, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", f"-I{os.path.dirname(RUNTIME_H)}", src, "-o", exe],
                capture_output=True, text=True,
            )
            self.assertEqual(res.returncode, 0, f"mixlu compile failed:\n{res.stderr}")
            run = subprocess.run([exe], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, f"mixlu check failed:\n{run.stdout}\n{run.stderr}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
