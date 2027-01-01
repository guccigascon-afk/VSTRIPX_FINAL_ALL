#!/usr/bin/env python3
"""Task 2 (Gói 2.1b) unit tests for P1 (nv=11,13..16 + Wi/WiK matvec) and P2
(evalSemiIL mixed batch + bjt4HighInjAvx2 for nbjt>=4).

Uses Python stdlib unittest only (no pytest).
"""
from concurrent.futures import ThreadPoolExecutor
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


def host_has_avx2_fma():
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        toks = set(txt.split())
        return ("avx2" in toks) and ("fma" in toks)
    except OSError:
        return False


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
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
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

static gmkdk::Dev makeDiode(int k, bool zener = false) {
    gmkdk::Dev d{};
    d.kind = 0;
    d.k = k;
    d.p[0] = 2.5e-9;   // IS
    d.p[1] = 1.75;     // N
    d.p[3] = zener ? 2.4 : 0.0; // BV
    d.p[4] = zener ? 1e-3 : 0.0;
    d.p[5] = zener ? 1.2 : 0.0;
    return d;
}

static gmkdk::Dev makeBjt(int k, bool highInj = true) {
    gmkdk::Dev d{};
    d.kind = 1;
    d.k = k;
    d.p[0] = 1.4e-14;  // IS
    d.p[1] = 220.0;    // BF
    d.p[2] = 2.0;      // BR
    d.p[3] = 1.0;      // NF
    d.p[4] = 1.0;      // NR
    d.p[5] = 80.0;     // VAF
    d.p[6] = 0.0;      // VAR
    d.p[7] = highInj ? 0.002 : 0.0;  // IKF
    d.p[8] = highInj ? 0.01  : 0.0;  // IKR
    d.p[9] = 1e-13;    // ISE
    d.p[10] = 1.5;     // NE
    d.p[11] = 0.0;     // ISC
    d.p[12] = 1.5;     // NC
    d.p[13] = 0.5;     // NKF
    d.p[17] = 5.0;     // BVbe
    d.p[18] = 0.5;     // NBVe
    d.p[19] = 1e-9;    // IBVe
    return d;
}

static gmkdk::Dev makeJfet(int k) {
    gmkdk::Dev d{};
    d.kind = 3;
    d.k = k;
    d.p[0] = -1.8;     // VTO
    d.p[1] = 1.2e-3;   // BETA
    d.p[2] = 0.01;     // LAMBDA
    d.p[3] = 1e-14;    // IS
    d.p[4] = 1.0;      // N
    return d;
}

static gmkdk::Dev makeOpamp(int k) {
    gmkdk::Dev d{};
    d.kind = 5;
    d.k = k;
    d.p[0] = 5000.0;   // A0
    d.p[1] = 12.0;     // VSL
    d.p[2] = 0.0;      // VMID
    d.p[3] = 12.0;     // VHALF
    return d;
}

static gmkdk::Dev makeCore(int k) {
    gmkdk::Dev d{};
    d.kind = 2;
    d.k = k;
    d.p[0] = 0.5;      // ls
    d.p[1] = 0.2;      // L
    d.p[2] = 0.0;      // l0
    d.p[3] = 0.0;      // hyst
    d.p[4] = 0.0;
    return d;
}

static gmkdk::Config buildConfig(const char* name, const std::vector<gmkdk::Dev>& devs, int nv) {
    gmkdk::Config cfg{};
    cfg.name = name;
    cfg.nv = nv;
    cfg.ns = 2;
    cfg.M = nv + 2; // nv port nodes + 2 state/coupling nodes
    cfg.dev = devs;
    cfg.npotgroups = 0;

    // Conductance matrix G0: diagonal positive + gentle off-diagonal coupling so Km is dense and well-conditioned.
    for (int q = 0; q < nv; ++q) {
        const double gq = 1.0 / (180.0 + 30.0 * (q % 4));
        cfg.G0.push_back({q, q, gq});
        const int nxt = (q + 1) % nv;
        const double gc = 1.0 / 2200.0;
        cfg.G0.push_back({q, q, gc});
        cfg.G0.push_back({nxt, nxt, gc});
        cfg.G0.push_back({q, nxt, -gc});
        cfg.G0.push_back({nxt, q, -gc});
        // Port incidence: Nv = I, Ni = I on node q
        cfg.Nv.push_back({q, q, 1.0});
        cfg.Ni.push_back({q, q, 1.0});
        // Input & DC bias drives into each port
        cfg.bu.push_back({q, 0, (q & 1 ? -0.3 : 1.0) / 330.0});
        cfg.bdc.push_back({q, 0, (q & 1 ? -0.05 : 0.25) / 1000.0});
        // Output taps every port node
        cfg.d.push_back({q, 0, (q & 1 ? -1.0 : 1.0) / double(nv)});
    }
    // Two reactive state branches (coupled to nodes 0 and min(1, nv-1))
    for (int s = 0; s < 2; ++s) {
        const int m = nv + s;
        const int p = s % nv;
        const double cs = (s == 0) ? 2.2e-7 : 1.0e-7;
        const double rs = (s == 0) ? 1000.0 : 1500.0;
        cfg.G0.push_back({m, m, 1.0 / rs});
        cfg.G0.push_back({p, m, -1.0 / 4700.0});
        cfg.G0.push_back({m, p, -1.0 / 4700.0});
        cfg.G0.push_back({p, p, 1.0 / 4700.0});
        cfg.U.push_back({m, s, 1.0});
        cfg.Q.push_back({s, m, cs});
        cfg.bu.push_back({m, 0, (s == 0 ? 0.5 : -0.3) / rs});
        cfg.d.push_back({m, 0, 0.15});
    }
    return cfg;
}

static void runAndDump(const char* name, const gmkdk::Config& cfg, int nSamples, FILE* out) {
    gmkdk::Model m;
    const double fs = 96000.0;
    m.prepare(cfg, fs, nullptr);
    std::vector<double> buf(size_t(nSamples), 0.0);
    for (int i = 0; i < nSamples; ++i) {
        double u = 0.0;
        if (i < 64) u = 0.0;                                                  // silence
        else if (i < 256) u = 0.05 * std::sin(2.0 * M_PI * 1000.0 * i / fs);  // small
        else if (i < 512) u = 0.8 * std::sin(2.0 * M_PI * 1000.0 * i / fs);   // loud
        else if (i < 768) u = 2.5 * std::sin(2.0 * M_PI * 2000.0 * i / fs);   // clip
        else u = 1.2 * std::sin(2.0 * M_PI * 15000.0 * i / fs);               // 15 kHz
        buf[size_t(i)] = m.process(u);
    }
    std::fwrite(buf.data(), sizeof(double), buf.size(), out);
    std::fprintf(stderr, "CASE %s nv=%d nd=%zu fails=%ld samples=%ld\n",
                 name, cfg.nv, cfg.dev.size(), m.fails, m.samples);
}

static gmkdk::Config makeNvCase(const char* name, int nv) {
    std::vector<gmkdk::Dev> devs;
    int k = 0;
    while (k + 2 <= nv) {
        devs.push_back(makeBjt(k, true));
        k += 2;
    }
    if (k < nv) {
        devs.push_back(makeDiode(k, false));
        k += 1;
    }
    return buildConfig(name, devs, nv);
}

static gmkdk::Config makeMixedP2() {
    std::vector<gmkdk::Dev> devs;
    int k = 0;
    for (int i = 0; i < 4; ++i) { devs.push_back(makeBjt(k, true)); k += 2; }
    devs.push_back(makeDiode(k, false)); k += 1;
    devs.push_back(makeDiode(k, false)); k += 1;
    devs.push_back(makeJfet(k)); k += 2;
    devs.push_back(makeDiode(k, true)); k += 1;
    devs.push_back(makeOpamp(k)); k += 2;
    devs.push_back(makeCore(k)); k += 1;
    return buildConfig("p2_mixed", devs, k);
}

static gmkdk::Config makeMultiBjtP2(const char* name, int nbjt) {
    std::vector<gmkdk::Dev> devs;
    int k = 0;
    for (int i = 0; i < nbjt; ++i) { devs.push_back(makeBjt(k, true)); k += 2; }
    return buildConfig(name, devs, k);
}

int main(int argc, char** argv) {
    const char* mode = (argc > 1) ? argv[1] : "all";
    const char* path = (argc > 2) ? argv[2] : "out.bin";
    FILE* out = std::fopen(path, "wb");
    if (!out) return 2;
    const int N = 1024;
    if (std::strcmp(mode, "p1") == 0) {
        const int nvs[] = {11, 13, 14, 15, 16};
        for (int nv : nvs) {
            char lbl[32];
            std::snprintf(lbl, sizeof(lbl), "p1_nv%d", nv);
            auto cfg = makeNvCase(lbl, nv);
            runAndDump(lbl, cfg, N, out);
        }
    } else if (std::strcmp(mode, "p2") == 0) {
        runAndDump("p2_mixed", makeMixedP2(), N, out);
        runAndDump("p2_bjt5", makeMultiBjtP2("p2_bjt5", 5), N, out);
        runAndDump("p2_bjt8", makeMultiBjtP2("p2_bjt8", 8), N, out);
    }
    std::fclose(out);
    return 0;
}
"""


def parse_fails(stderr_text):
    res = {}
    for line in stderr_text.splitlines():
        m = re.match(r"CASE\s+(\S+)\s+nv=(\d+)\s+nd=(\d+)\s+fails=(\d+)\s+samples=(\d+)", line)
        if m:
            res[m.group(1)] = int(m.group(4))
    return res


def read_doubles(path):
    with open(path, "rb") as f:
        data = f.read()
    return list(struct.unpack(f"<{len(data) // 8}d", data))


class TestP21bP1P2Simd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CC:
            raise unittest.SkipTest("g++ or clang++ not installed")
        cls.tmp = tempfile.mkdtemp(prefix="gmk_p21b_")
        cls.src = os.path.join(cls.tmp, "harness.cpp")
        with open(cls.src, "w", encoding="utf-8") as f:
            f.write(CPP_HARNESS)
        cls.has_avx2 = host_has_avx2_fma()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def _compile_static(cls, name, extra_flags):
        exe = os.path.join(cls.tmp, name)
        cmd = [CC, "-std=c++17", "-Wall", "-Wextra", "-Werror",
               f"-I{os.path.dirname(BUNDLE)}"] + extra_flags + [cls.src, "-o", exe, "-lm"]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise AssertionError(f"compile failed ({name}):\n{proc.stderr}")
        return exe

    def _compile(self, name, extra_flags):
        return self._compile_static(name, extra_flags)

    def _ensure_builds(self):
        if hasattr(self.__class__, "_builds"):
            return self.__class__._builds
        specs = [
            ("avx", ["-O2", "-mavx2", "-mfma"]),
            ("san", ["-O1", "-g", "-mavx2", "-mfma",
                     "-fsanitize=address,undefined", "-fno-omit-frame-pointer"]),
            ("p1_ref", ["-O2", "-DGMK_KMT_OFF"]),
            ("p2_ref", ["-O2", "-DGMK_KMT_OFF", "-DGMK_DK_LIBM_REF"]),
        ]
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = {name: ex.submit(self._compile_static, name, flags) for name, flags in specs}
            self.__class__._builds = {name: fut.result() for name, fut in futs.items()}
        return self.__class__._builds

    def _run(self, exe, mode, out_name):
        out_path = os.path.join(self.tmp, out_name)
        proc = subprocess.run([exe, mode, out_path], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"run failed ({mode}):\n{proc.stderr}")
        return read_doubles(out_path), parse_fails(proc.stderr), proc.stderr

    def test_p1_static_coverage(self):
        with open(os.path.join(DK_RT, "02_model_core.h"), encoding="utf-8") as f:
            core = f.read()
        with open(os.path.join(DK_RT, "04_model_newton.h"), encoding="utf-8") as f:
            newton = f.read()
        for n in (11, 13, 14, 15, 16):
            self.assertIn(f"case {n}: luSolveN<{n}>", core, f"missing luSolve case {n}")
            self.assertIn(f"case {n}: return newtonN<{n}>", newton, f"missing newton case {n}")
        self.assertIn("gemvT_N_avx2", core, "solveNonlinearStep should use gemvT_N_avx2 via wiMul")
        self.assertIn("wiMul(", core, "solveNonlinearStep should call wiMul when wiOk is true")

    def test_p2_static_coverage(self):
        with open(os.path.join(DK_RT, "04_model_newton.h"), encoding="utf-8") as f:
            newton = f.read()
        self.assertIn("bjtIdx[32]", newton, "evalSemiIL should support nbjt up to 32")
        self.assertIn("b0 + 4 <= nbjt", newton, "evalSemiIL should chunk high-inj BJTs by 4")
        self.assertIn("doneMask", newton, "evalSemiIL should pass doneMask for mixed batches")

    def test_safety_guards(self):
        with open(os.path.join(DK_RT, "01_preamble_simd.h"), encoding="utf-8") as f:
            pre = f.read()
        self.assertIn("constexpr double VT", pre)
        for fn in sorted(os.listdir(DK_RT)):
            if not fn.endswith(".h"):
                continue
            with open(os.path.join(DK_RT, fn), encoding="utf-8") as f:
                lines = f.readlines()
            in_fma = 0
            in_factor_solve = False
            fs_depth = 0
            for idx, ln in enumerate(lines, 1):
                if fn == "04_model_newton.h":
                    if not in_factor_solve and re.search(r"\bvoid\s+factorSolve\s*\(\s*\)", ln):
                        in_factor_solve = True
                        fs_depth = ln.count("{") - ln.count("}")
                    elif in_factor_solve:
                        fs_depth += ln.count("{") - ln.count("}")
                        if fs_depth <= 0:
                            in_factor_solve = False
                if re.search(r"#\s*if.*__FMA__", ln):
                    in_fma += 1
                elif re.search(r"#\s*endif", ln) and in_fma > 0:
                    in_fma -= 1
                # Off-audio-thread double-double residual refinement in factorSolve() (PR #74)
                if "std::fma(" in ln and in_fma == 0 and not in_factor_solve:
                    self.fail(f"bare std::fma() outside #if defined(__FMA__) at {fn}:{idx}")

    def test_p1_nv11_13_16_null_and_asan(self):
        if not self.has_avx2:
            self.skipTest("host lacks AVX2+FMA")
        builds = self._ensure_builds()
        with ThreadPoolExecutor(max_workers=3) as ex:
            f_avx = ex.submit(self._run, builds["avx"], "p1", "p1_avx.bin")
            f_ref = ex.submit(self._run, builds["p1_ref"], "p1", "p1_ref.bin")
            f_san = ex.submit(self._run, builds["san"], "p1", "p1_san.bin")
            y_avx, fails_avx, _ = f_avx.result()
            y_ref, fails_ref, _ = f_ref.result()
            y_san, fails_san, _ = f_san.result()

        nvs = [11, 13, 14, 15, 16]
        n = 1024
        for idx, nv in enumerate(nvs):
            name = f"p1_nv{nv}"
            self.assertEqual(fails_avx[name], 0, f"{name} AVX2 fails={fails_avx[name]}")
            self.assertEqual(fails_ref[name], 0, f"{name} ref fails={fails_ref[name]}")
            self.assertEqual(fails_san[name], 0, f"{name} ASan fails={fails_san[name]}")
            rms_db, pk_db = null_db(y_ref[idx * n:(idx + 1) * n], y_avx[idx * n:(idx + 1) * n])
            self.assertLessEqual(rms_db, -150.0, f"{name} RMS null {rms_db:.2f} dB > -150 dB")
            self.assertLessEqual(pk_db, -150.0, f"{name} peak null {pk_db:.2f} dB > -150 dB")
            rms_s, pk_s = null_db(y_ref[idx * n:(idx + 1) * n], y_san[idx * n:(idx + 1) * n])
            self.assertLessEqual(rms_s, -150.0, f"{name} ASan RMS null {rms_s:.2f} dB > -150 dB")
            self.assertLessEqual(pk_s, -150.0, f"{name} ASan peak null {pk_s:.2f} dB > -150 dB")
            print(f"PASS {name}: RMS={rms_db:.2f} dB peak={pk_db:.2f} dB fails=0")

    def test_p2_mixed_and_multibjt_null_and_asan(self):
        if not self.has_avx2:
            self.skipTest("host lacks AVX2+FMA")
        builds = self._ensure_builds()
        with ThreadPoolExecutor(max_workers=3) as ex:
            f_avx = ex.submit(self._run, builds["avx"], "p2", "p2_avx.bin")
            f_ref = ex.submit(self._run, builds["p2_ref"], "p2", "p2_ref.bin")
            f_san = ex.submit(self._run, builds["san"], "p2", "p2_san.bin")
            y_avx, fails_avx, _ = f_avx.result()
            y_ref, fails_ref, _ = f_ref.result()
            y_san, fails_san, _ = f_san.result()

        cases = ["p2_mixed", "p2_bjt5", "p2_bjt8"]
        n = 1024
        for idx, name in enumerate(cases):
            self.assertEqual(fails_avx[name], 0, f"{name} AVX2 fails={fails_avx[name]}")
            self.assertEqual(fails_ref[name], 0, f"{name} ref fails={fails_ref[name]}")
            self.assertEqual(fails_san[name], 0, f"{name} ASan fails={fails_san[name]}")
            rms_db, pk_db = null_db(y_ref[idx * n:(idx + 1) * n], y_avx[idx * n:(idx + 1) * n])
            self.assertLessEqual(rms_db, -140.0, f"{name} RMS null {rms_db:.2f} dB > -140 dB")
            self.assertLessEqual(pk_db, -140.0, f"{name} peak null {pk_db:.2f} dB > -140 dB")
            rms_s, pk_s = null_db(y_ref[idx * n:(idx + 1) * n], y_san[idx * n:(idx + 1) * n])
            self.assertLessEqual(rms_s, -140.0, f"{name} ASan RMS null {rms_s:.2f} dB > -140 dB")
            self.assertLessEqual(pk_s, -140.0, f"{name} ASan peak null {pk_s:.2f} dB > -140 dB")
            print(f"PASS {name}: RMS={rms_db:.2f} dB peak={pk_db:.2f} dB fails=0")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
