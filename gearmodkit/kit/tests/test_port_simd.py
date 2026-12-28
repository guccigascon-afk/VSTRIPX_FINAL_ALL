#!/usr/bin/env python3
"""Port solver of 11 and 13..16 ports, and the batch evaluation of diodes, transistors and JFETs in a circuit that also has parts it cannot batch (zener,
op-amp, core): the AVX2 build gives the scalar libm build to -140 dB, and is clean under ASan/UBSan. Usage: test_port_simd.py [gmk.py]."""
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


class PortSimd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CC:
            raise unittest.SkipTest("g++ or clang++ not installed")
        if not host_has_avx2_fma():
            raise unittest.SkipTest("host lacks AVX2+FMA")
        cls.tmp = tempfile.mkdtemp(prefix="gmk_port_simd_")
        src = os.path.join(cls.tmp, "harness.cpp")
        with open(src, "w", encoding="utf-8") as f:
            f.write(CPP_HARNESS)
        avx = ["-mavx2", "-mfma"]
        builds = {"avx": ["-O2"] + avx, "ref": ["-O2", "-DGMK_KMT_OFF", "-DGMK_DK_LIBM_REF"],
                  "san": ["-O1"] + avx + ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]}
        jobs = {k: subprocess.Popen([CC, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I" + os.path.dirname(BUNDLE)] + fl
                                    + [src, "-o", os.path.join(cls.tmp, k), "-lm"], stderr=subprocess.PIPE, text=True) for k, fl in builds.items()}
        errs = {k: j.communicate(timeout=900)[1] for k, j in jobs.items()}
        bad = {k: errs[k] for k, j in jobs.items() if j.returncode}
        if bad:
            raise AssertionError("compile failed: " + repr(bad)[:3000])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def same(self, mode, names, n=1024):
        out = {}
        for k in ("ref", "avx", "san"):
            path = os.path.join(self.tmp, mode + k)
            r = subprocess.run([os.path.join(self.tmp, k), mode, path], capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, f"{mode} {k}: {r.stderr[-2000:]}")
            self.assertEqual(parse_fails(r.stderr), {x: 0 for x in names}, f"{mode} {k}: samples that did not converge")
            out[k] = read_doubles(path)
            self.assertEqual(len(out[k]), n * len(names))
        for i, name in enumerate(names):
            for k in ("avx", "san"):
                rms, pk = null_db(out["ref"][i * n:(i + 1) * n], out[k][i * n:(i + 1) * n])
                self.assertLessEqual(max(rms, pk), -140.0, f"{name} {k}: null rms {rms:.1f} dB, peak {pk:.1f} dB")
                print(f"{name} {k}: null rms {rms:.1f} dB, peak {pk:.1f} dB")

    def test_11_and_13_to_16_ports(self):
        self.same("p1", [f"p1_nv{n}" for n in (11, 13, 14, 15, 16)])

    def test_batch_with_parts_it_cannot_take(self):
        self.same("p2", ["p2_mixed", "p2_bjt5", "p2_bjt8"])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
