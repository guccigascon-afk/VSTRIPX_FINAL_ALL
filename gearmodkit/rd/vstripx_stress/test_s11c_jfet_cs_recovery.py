#!/usr/bin/env python3
"""S11c (E-12): Standalone stdlib unittest & C++17 S4 DC-overload recovery gate for jfet_cs.

Compiles a standalone C++17 driver in a temporary directory against the emitted
jfet_cs DK header with:
  - Release lane: -std=c++17 -O3 -Wall -Wextra -Werror + RT alloc guard
  - Sanitizer lane: -std=c++17 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined

Matches EC7 S4 stimulus verbatim at 48 kHz:
  ±2.0 FS Nyquist square (2048) -> +5.0 FS DC (2048) -> -5.0 FS DC (2048)
  -> +5.0 FS Dirac (1) -> 1.0 s silence (48000) -> probe burst (2048)
Gate: non_finite == 0, fails == 0, recovery_null_db <= -40.0 dB, allocs == frees == 0.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
GMK = REPO / "gearmodkit" / "kit" / "tools" / "gmk.py"
INC_DIR = REPO / "gearmodkit" / "kit" / "templates"
BRIDGE = REPO / "gearmodkit" / "fixtures" / "bridge_suite"
NETLIST = BRIDGE / "jfet_cs.net"
MODELS = BRIDGE / "models.lib"
SYNC_MAP = BRIDGE / "sync_map.tsv"

S4_NULL_LIMIT_DB = -40.0
FR_DELTA_LIMIT_DB = 0.1
DC_OP_TOL_V = 1e-4

CPP_DRIVER = r"""
#ifndef MODEL_HEADER
#error "MODEL_HEADER must be defined"
#endif

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <new>
#include <vector>

#include "gmk_dk_runtime.h"
#include MODEL_HEADER

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr double kSr = 48000.0;
constexpr double kS4NullLimitDb = -40.0;

std::atomic<bool> g_rt_active{false};
std::atomic<int64_t> g_rt_allocs{0};
std::atomic<int64_t> g_rt_frees{0};

} // namespace

#if !defined(__SANITIZE_ADDRESS__) && !defined(__SANITIZE_THREAD__)
#define GMK_CUSTOM_NEW_GUARD 1

__attribute__((noinline)) void* operator new(std::size_t n) {
    if (g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    void* p = std::malloc(n ? n : 1);
    if (!p) throw std::bad_alloc();
    return p;
}

__attribute__((noinline)) void* operator new[](std::size_t n) {
    if (g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_allocs.fetch_add(1, std::memory_order_relaxed);
    }
    void* p = std::malloc(n ? n : 1);
    if (!p) throw std::bad_alloc();
    return p;
}

__attribute__((noinline)) void operator delete(void* p) noexcept {
    if (p && g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_frees.fetch_add(1, std::memory_order_relaxed);
    }
    std::free(p);
}

__attribute__((noinline)) void operator delete[](void* p) noexcept {
    if (p && g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_frees.fetch_add(1, std::memory_order_relaxed);
    }
    std::free(p);
}

__attribute__((noinline)) void operator delete(void* p, std::size_t) noexcept {
    if (p && g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_frees.fetch_add(1, std::memory_order_relaxed);
    }
    std::free(p);
}

__attribute__((noinline)) void operator delete[](void* p, std::size_t) noexcept {
    if (p && g_rt_active.load(std::memory_order_relaxed)) {
        g_rt_frees.fetch_add(1, std::memory_order_relaxed);
    }
    std::free(p);
}
#else
#define GMK_CUSTOM_NEW_GUARD 0
#endif

namespace {

const double* pot0Ptr(const gmkdk::Config& cfg) {
    return cfg.npotgroups > 0 ? cfg.pot0.data() : nullptr;
}

std::vector<double> makeProbeBurst(int n, double sr) {
    std::vector<double> x(static_cast<std::size_t>(n), 0.0);
    for (int i = 0; i < n; ++i) {
        x[static_cast<std::size_t>(i)] = 0.25 * std::sin(2.0 * kPi * 1000.0 * i / sr);
    }
    if (n > 10) x[10] += 0.25;
    return x;
}

std::vector<double> runBuf(gmkdk::Model& m, const std::vector<double>& in, int& nonFinite) {
    std::vector<double> out(in.size(), 0.0);
    for (std::size_t i = 0; i < in.size(); ++i) {
        const double y = m.process(in[i]);
        if (!std::isfinite(y)) ++nonFinite;
        out[i] = y;
    }
    return out;
}

double rmsOf(const std::vector<double>& v) {
    double acc = 0.0;
    for (double x : v) acc += x * x;
    return std::sqrt(acc / static_cast<double>(std::max<std::size_t>(1, v.size())));
}

double nullDb(const std::vector<double>& a, const std::vector<double>& b) {
    const std::size_t n = std::min(a.size(), b.size());
    double diff2 = 0.0;
    double ref2 = 0.0;
    for (std::size_t i = 0; i < n; ++i) {
        if (!std::isfinite(a[i]) || !std::isfinite(b[i])) {
            return std::numeric_limits<double>::infinity();
        }
        const double d = a[i] - b[i];
        diff2 += d * d;
        ref2 += b[i] * b[i];
    }
    const double rd = std::sqrt(diff2 / static_cast<double>(std::max<std::size_t>(1, n)));
    const double rr = std::sqrt(ref2 / static_cast<std::size_t>(std::max<std::size_t>(1, n)));
    if (rd == 0.0) return -300.0;
    return 20.0 * std::log10(rd / (rr + 1e-30));
}

} // namespace

int main() {
    const gmkdk::Config& cfg = *jfet_cs::configs[0];
    const auto probe = makeProbeBurst(2048, kSr);
    const std::vector<double> sil1s(static_cast<std::size_t>(kSr), 0.0);

    int nonFinite = 0;

    // Clean steady-state reference: 1s silence + probe
    gmkdk::Model mRef;
    mRef.prepare(cfg, kSr, pot0Ptr(cfg));
    const long refFails0 = mRef.fails;
    (void)runBuf(mRef, sil1s, nonFinite);
    const auto yRef = runBuf(mRef, probe, nonFinite);
    const long refFails = mRef.fails - refFails0;

    // Pre-allocate recovery buffer outside the RT allocation guard
    std::vector<double> yRec(probe.size(), 0.0);

    // Stressed model: exact EC7 S4 stimulus sequence under RT alloc guard
    gmkdk::Model m;
    m.prepare(cfg, kSr, pot0Ptr(cfg));
    const long fails0 = m.fails;

    g_rt_allocs.store(0, std::memory_order_relaxed);
    g_rt_frees.store(0, std::memory_order_relaxed);
    g_rt_active.store(true, std::memory_order_seq_cst);

    for (int i = 0; i < 2048; ++i) {
        const double u = (i & 1) ? -2.0 : 2.0;
        if (!std::isfinite(m.process(u))) ++nonFinite;
    }
    for (int i = 0; i < 2048; ++i) {
        if (!std::isfinite(m.process(5.0))) ++nonFinite;
    }
    for (int i = 0; i < 2048; ++i) {
        if (!std::isfinite(m.process(-5.0))) ++nonFinite;
    }
    if (!std::isfinite(m.process(5.0))) ++nonFinite;

    for (std::size_t i = 0; i < sil1s.size(); ++i) {
        if (!std::isfinite(m.process(sil1s[i]))) ++nonFinite;
    }
    for (std::size_t i = 0; i < probe.size(); ++i) {
        const double y = m.process(probe[i]);
        if (!std::isfinite(y)) ++nonFinite;
        yRec[i] = y;
    }

    g_rt_active.store(false, std::memory_order_seq_cst);

    const long fails = (m.fails - fails0) + refFails;
    const int64_t allocs = g_rt_allocs.load(std::memory_order_relaxed);
    const int64_t frees = g_rt_frees.load(std::memory_order_relaxed);
    const bool allocGuard = (GMK_CUSTOM_NEW_GUARD != 0);
    const double recRms = rmsOf(yRec);
    const double refRms = rmsOf(yRef);
    const double recDb = nullDb(yRec, yRef);
    const bool pass =
        mRef.dcok &&
        m.dcok &&
        (nonFinite == 0) &&
        (fails == 0) &&
        (refRms > 1e-3) &&
        (recDb <= kS4NullLimitDb) &&
        (!allocGuard || (allocs == 0 && frees == 0));

    std::printf(
        "{\"pass\":%s,\"dcok\":%s,\"non_finite\":%d,\"fails\":%ld,"
        "\"alloc_guard\":%s,\"allocs\":%lld,\"frees\":%lld,"
        "\"ref_rms\":%.8g,\"recovery_rms\":%.8g,\"recovery_null_db\":%.4f}\n",
        pass ? "true" : "false",
        (mRef.dcok && m.dcok) ? "true" : "false",
        nonFinite,
        fails,
        allocGuard ? "true" : "false",
        static_cast<long long>(allocs),
        static_cast<long long>(frees),
        refRms,
        recRms,
        recDb);
    return pass ? 0 : 1;
}
"""


def _emit_header(net_path: Path, outdir: Path) -> Path:
    r = subprocess.run(
        [
            sys.executable,
            "-I",
            str(GMK),
            "dk",
            "emit",
            str(net_path),
            "--models",
            str(MODELS),
            "--map",
            str(SYNC_MAP),
            "--gnd",
            "0V,GND",
            "--in",
            "IN",
            "--out",
            "OUT",
            "--name",
            "jfet_cs",
            "--config",
            "MAIN=",
            "--outdir",
            str(outdir),
        ],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=180,
    )
    if r.returncode != 0:
        raise AssertionError(f"dk emit failed (rc={r.returncode}):\n{r.stdout}\n{r.stderr}")
    return outdir / "jfet_cs_dk.h"


def _compile_and_run_s4(hdr_path: Path, workdir: Path, lane: str) -> tuple[int, dict, str]:
    src = workdir / "s4_driver.cpp"
    src.write_text(CPP_DRIVER, encoding="utf-8")
    bin_path = workdir / f"s4_jfet_cs_{lane}"
    cmd = ["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror"]
    env = os.environ.copy()
    if lane == "release":
        cmd += ["-O3"]
    elif lane == "asan_ubsan":
        cmd += ["-O1", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
        env["ASAN_OPTIONS"] = "detect_leaks=1:halt_on_error=1"
        env["UBSAN_OPTIONS"] = "print_stacktrace=1:halt_on_error=1"
    else:
        raise ValueError(f"Unknown lane: {lane}")
    cmd += [f"-I{INC_DIR}", f'-DMODEL_HEADER="{hdr_path}"', str(src), "-o", str(bin_path)]
    rc_cc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if rc_cc.returncode != 0:
        raise AssertionError(f"g++ ({lane}) failed (rc={rc_cc.returncode}):\n{rc_cc.stderr}")
    r = subprocess.run([str(bin_path)], capture_output=True, text=True, env=env, timeout=120)
    line = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "{}"
    payload = json.loads(line)
    return r.returncode, payload, r.stderr


def _run_ngspice_ac_op(c2_val: str) -> dict[str, float]:
    models_text = MODELS.read_text(encoding="utf-8")
    cir = f"""* jfet_cs AC/OP check C2={c2_val}
{models_text}
VCC VCC 0 DC 15
VIN IN 0 DC 0 AC 1
RG IN G 1Meg
J1 D G S 2N4416
RS S 0 470
RD VCC D 4.7k
C2 D OUT {c2_val}
RL OUT 0 100k
.control
op
print v(D) v(G) v(S) v(OUT)
ac dec 200 1 100k
meas ac mag20 find vdb(OUT) at=20
meas ac mag100 find vdb(OUT) at=100
meas ac mag1k find vdb(OUT) at=1000
meas ac mag20k find vdb(OUT) at=20000
quit 0
.endc
.end
"""
    with tempfile.TemporaryDirectory(prefix="s11c_ngspice_") as td:
        p = Path(td) / "ac_op.cir"
        p.write_text(cir, encoding="utf-8")
        r = subprocess.run(["ngspice", "-b", str(p)], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise AssertionError(f"ngspice failed (rc={r.returncode}):\n{r.stdout}\n{r.stderr}")
    vals: dict[str, float] = {}
    for line in r.stdout.splitlines():
        m = re.match(r"^\s*(v\([a-z]+\)|mag(?:20|100|1k|20k))\s*=\s*([-+0-9.eE]+)", line.lower())
        if m:
            vals[m.group(1)] = float(m.group(2))
    required = {"v(d)", "v(g)", "v(s)", "v(out)", "mag20", "mag100", "mag1k", "mag20k"}
    missing = required - set(vals)
    if missing:
        raise AssertionError(f"Missing ngspice measurements {sorted(missing)} in:\n{r.stdout}")
    return vals


def _extract_c2(net_text: str) -> str:
    m = re.search(r"^C2\s+C\s+(\S+)\s+1=D\s+2=OUT\s*$", net_text, re.M)
    if not m:
        raise AssertionError(f"Could not find C2 coupling capacitor line in:\n{net_text}")
    return m.group(1)


class TestS11cJfetCsRecovery(unittest.TestCase):
    def test_s4_recovery_release_and_asan_ubsan(self) -> None:
        self.assertIsNotNone(shutil.which("g++"), "g++ is required")
        with tempfile.TemporaryDirectory(prefix="s11c_s4_") as td:
            td_p = Path(td)
            hdr = _emit_header(NETLIST, td_p / "emit")

            rc_rel, rel, err_rel = _compile_and_run_s4(hdr, td_p, "release")
            self.assertEqual(rc_rel, 0, f"release failed: {rel}\n{err_rel}")
            self.assertTrue(rel["pass"], rel)
            self.assertTrue(rel["dcok"], rel)
            self.assertEqual(rel["non_finite"], 0, rel)
            self.assertEqual(rel["fails"], 0, rel)
            self.assertTrue(rel["alloc_guard"], rel)
            self.assertEqual(rel["allocs"], 0, rel)
            self.assertEqual(rel["frees"], 0, rel)
            self.assertLessEqual(rel["recovery_null_db"], S4_NULL_LIMIT_DB, rel)

            rc_san, san, err_san = _compile_and_run_s4(hdr, td_p, "asan_ubsan")
            self.assertEqual(rc_san, 0, f"asan_ubsan failed: {san}\n{err_san}")
            self.assertTrue(san["pass"], san)
            self.assertEqual(san["non_finite"], 0, san)
            self.assertEqual(san["fails"], 0, san)
            self.assertLessEqual(san["recovery_null_db"], S4_NULL_LIMIT_DB, san)

    def test_mutation_c2_10u_fails_s4_gate(self) -> None:
        orig_text = NETLIST.read_text(encoding="utf-8")
        mut_text, count = re.subn(r"^C2\s+C\s+\S+", "C2 C 10u", orig_text, count=1, flags=re.M)
        self.assertEqual(count, 1, "Failed to mutate C2 to 10u")
        with tempfile.TemporaryDirectory(prefix="s11c_mut_") as td:
            td_p = Path(td)
            mut_net = td_p / "jfet_cs_10u.net"
            mut_net.write_text(mut_text, encoding="utf-8")
            hdr = _emit_header(mut_net, td_p / "emit")
            rc, res, err = _compile_and_run_s4(hdr, td_p, "release")
            self.assertNotEqual(rc, 0, f"RED control expected failure on C2=10u, got: {res}\n{err}")
            self.assertFalse(res["pass"], res)
            self.assertGreater(res["recovery_null_db"], S4_NULL_LIMIT_DB, res)

    def test_ngspice_dc_op_and_passband_flatness_vs_10u(self) -> None:
        self.assertIsNotNone(shutil.which("ngspice"), "ngspice is required")
        c2_cur = _extract_c2(NETLIST.read_text(encoding="utf-8"))
        ref = _run_ngspice_ac_op("10u")
        cur = _run_ngspice_ac_op(c2_cur)
        for node in ("v(d)", "v(g)", "v(s)", "v(out)"):
            self.assertAlmostEqual(
                cur[node],
                ref[node],
                delta=DC_OP_TOL_V,
                msg=f"DC op shift on {node}: {cur[node]} vs {ref[node]}",
            )
        for key in ("mag20", "mag100", "mag1k", "mag20k"):
            delta = abs(cur[key] - ref[key])
            self.assertLessEqual(
                delta,
                FR_DELTA_LIMIT_DB,
                f"FR delta at {key} exceeds {FR_DELTA_LIMIT_DB} dB: {cur[key]:.6f} vs {ref[key]:.6f} (delta={delta:.6f} dB)",
            )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
