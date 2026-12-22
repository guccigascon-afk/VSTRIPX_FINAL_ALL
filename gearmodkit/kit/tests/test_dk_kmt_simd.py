#!/usr/bin/env python3
"""L3A_KMT SIMD test: 32-byte aligned transposed KmT/WiT/WiKT AVX2+FMA matvec in dk_rt/*.h.
Verifies:
  1. Compiles cleanly with -O2 -std=c++17 -Wall -Wextra -Werror (plain and -mavx2 -mfma on AVX2+FMA hosts),
     and with -DGMK_KMT_OFF (scalar fallback).
  2. On AVX2+FMA hosts, GMK_KMT_AVX2 path is actually compiled & executed (and disabled under -DGMK_KMT_OFF).
  3. KmT strictly equals Km^T after prepare(), setPotsRt(), and setPots(..., true) (no stale KmT).
  4. Time-domain null <= -140 dB (both RMS-relative and peak-relative) vs -DGMK_KMT_OFF across:
       (a) BJT + diode multi-device circuit (nv=8): silence, small, loud, clip, 15 kHz
       (b) Tube circuit (pentode + 2 triodes, nv=7): small, loud, 15 kHz
       (c) Tube circuit (2 triodes, nv=4) and (3 triodes, nv=6) covering all N <= 8 branches
       (d) Mid-signal live pot movement (setPotsRt() SMW updates + setPots(..., true) rebuild)
       (e) Stereo processStereo() parity with independent L/R phase
Usage: python3 -I kit/tests/test_dk_kmt_simd.py [path/to/gmk.py]"""
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(KIT, "tools", "gmk.py")

CC = shutil.which("g++") or shutil.which("clang++")
if not CC:
    print("NOT RUN: g++ or clang++ not installed")
    sys.exit(3)


def host_has_avx2_fma():
    try:
        with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        return ("avx2" in txt.split()) and ("fma" in txt.split())
    except OSError:
        return False


def null_db(ref, got):
    assert len(ref) == len(got) and len(ref) > 0
    s_ref = 0.0
    s_err = 0.0
    pk_ref = 0.0
    pk_err = 0.0
    for a, b in zip(ref, got):
        d = a - b
        if not (math.isfinite(a) and math.isfinite(b)):
            return (float("inf"), float("inf"))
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


BJT_LIB = (
    "* gmk: UNVERIFIED src=test\n"
    ".MODEL QTEST NPN (IS=1e-14 BF=200 NF=1.0 VAF=100)\n"
    "* gmk: UNVERIFIED src=test\n"
    ".MODEL DTEST D (IS=2.5e-9 N=1.75)\n"
)
# 3 BJTs (6 ports) + 2 antiparallel diodes (2 ports) = nv=8, with a live gain pot P1.
BJT_NET = (
    ".section MAIN 1\n"
    "C1 C 10u 1=IN 2=B1\n"
    "R1 R 47k 1=VCC 2=B1\n"
    "R2 R 10k 1=B1 2=0V\n"
    "Q1 NPN QTEST C=C1 B=B1 E=E1\n"
    "RC1 R 4k7 1=VCC 2=C1\n"
    "RE1 R 1k 1=E1 2=0V\n"
    "C2 C 10u 1=C1 2=P_HI\n"
    "P1 POT 10k HI=P_HI W=B2 LO=0V\n"
    "RB2A R 47k 1=VCC 2=B2\n"
    "RB2B R 10k 1=B2 2=0V\n"
    "Q2 NPN QTEST C=C2 B=B2 E=E2\n"
    "RC2 R 4k7 1=VCC 2=C2\n"
    "RE2 R 1k 1=E2 2=0V\n"
    "C3 C 10u 1=C2 2=B3\n"
    "RB3A R 47k 1=VCC 2=B3\n"
    "RB3B R 10k 1=B3 2=0V\n"
    "Q3 NPN QTEST C=C3 B=B3 E=E3\n"
    "RC3 R 4k7 1=VCC 2=C3\n"
    "RE3 R 1k 1=E3 2=0V\n"
    "C4 C 10u 1=C3 2=OUT\n"
    "D1 D DTEST A=OUT K=0V\n"
    "D2 D DTEST A=0V K=OUT\n"
    "RL R 100k 1=OUT 2=0V\n"
)
BJT_MAP = "VCC\t-\tfixture\tPROXY\t24\n"

TUBE_LIB = (
    "* gmk: VERIFIED src=KIT1\n"
    ".MODEL PEN PENTODE (MU=41.06 EX=1.07 KG1=647.3 KG2=2469 KP=216.3 KVB=12.15)\n"
    "* gmk: VERIFIED src=KIT1\n"
    ".MODEL TRI TRIODE (MU=33.46 EX=1.583 KG1=262 KP=241.5 KVB=1906)\n"
)
# 1 pentode (3 ports) + 2 triodes (4 ports) = nv=7, with live pot P1.
TUBE7_NET = (
    ".section MAIN 1\n"
    "C1 C 100n 1=IN 2=G1\n"
    "RG1 R 1M 1=G1 2=0V\n"
    "V1 PENTODE PEN P=P1 G2=B2 G=G1 K=K1\n"
    "RP1 R 220k 1=VCC 2=P1\n"
    "R2 R 1M 1=VCC 2=B2\n"
    "C2 C 100n 1=B2 2=0V\n"
    "RK1 R 2k2 1=K1 2=0V\n"
    "C3 C 47n 1=P1 2=PH\n"
    "P1 POT 500k HI=PH W=G2 LO=0V\n"
    "V2 TRIODE TRI P=P2 G=G2 K=K2\n"
    "RP2 R 100k 1=VCC 2=P2\n"
    "RK2 R 1k5 1=K2 2=0V\n"
    "C4 C 47n 1=P2 2=G3\n"
    "RG3 R 470k 1=G3 2=0V\n"
    "V3 TRIODE TRI P=P3 G=G3 K=K3\n"
    "RP3 R 100k 1=VCC 2=P3\n"
    "RK3 R 1k5 1=K3 2=0V\n"
    "C5 C 100n 1=P3 2=OUT\n"
    "RL R 1M 1=OUT 2=0V\n"
)
# 3 triodes = nv=6, with live pot P1.
TUBE6_NET = (
    ".section MAIN 1\n"
    "C1 C 100n 1=IN 2=G1\n"
    "RG1 R 1M 1=G1 2=0V\n"
    "V1 TRIODE TRI P=P1 G=G1 K=K1\n"
    "RP1 R 100k 1=VCC 2=P1\n"
    "RK1 R 1k5 1=K1 2=0V\n"
    "C2 C 47n 1=P1 2=PH\n"
    "P1 POT 500k HI=PH W=G2 LO=0V\n"
    "V2 TRIODE TRI P=P2 G=G2 K=K2\n"
    "RP2 R 100k 1=VCC 2=P2\n"
    "RK2 R 1k5 1=K2 2=0V\n"
    "C3 C 47n 1=P2 2=G3\n"
    "RG3 R 470k 1=G3 2=0V\n"
    "V3 TRIODE TRI P=P3 G=G3 K=K3\n"
    "RP3 R 100k 1=VCC 2=P3\n"
    "RK3 R 1k5 1=K3 2=0V\n"
    "C4 C 100n 1=P3 2=OUT\n"
    "RL R 1M 1=OUT 2=0V\n"
)
# 2 triodes = nv=4, with live pot P1.
TUBE4_NET = (
    ".section MAIN 1\n"
    "C1 C 100n 1=IN 2=G1\n"
    "RG1 R 1M 1=G1 2=0V\n"
    "V1 TRIODE TRI P=P1 G=G1 K=K1\n"
    "RP1 R 100k 1=VCC 2=P1\n"
    "RK1 R 1k5 1=K1 2=0V\n"
    "C2 C 47n 1=P1 2=PH\n"
    "P1 POT 500k HI=PH W=G2 LO=0V\n"
    "V2 TRIODE TRI P=P2 G=G2 K=K2\n"
    "RP2 R 100k 1=VCC 2=P2\n"
    "RK2 R 1k5 1=K2 2=0V\n"
    "C3 C 100n 1=P2 2=OUT\n"
    "RL R 1M 1=OUT 2=0V\n"
)
TUBE_MAP = "VCC\t-\tfixture\tPROXY\t250\n"

HARNESS_TMPL = r'''#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <chrono>
#include "{hdr}"

static bool checkKmTSync(const gmkdk::Model& m, const char* tag) {
#if defined(GMK_KMT_AVX2)
    if (m.nv > 0 && m.nv <= 8) {
        for (int q = 0; q < m.nv; ++q) {
            for (int j = 0; j < m.nv; ++j) {
                double expected = m.Km[size_t(q) * size_t(m.nv) + size_t(j)];
                double got = m.KmT[size_t(j) * 8 + size_t(q)];
                if (expected != got) {
                    std::fprintf(stderr, "KmT mismatch at %s (q=%d, j=%d): Km=%.17g KmT=%.17g\n", tag, q, j, expected, got);
                    return false;
                }
            }
        }
    }
#else
    (void)m; (void)tag;
#endif
    return true;
}

int main(int argc, char** argv) {
    const double fs = 96000.0;
    const bool benchMode = (argc > 1 && std::strcmp(argv[1], "bench") == 0);
    const bool probeMode = (argc > 1 && std::strcmp(argv[1], "probe") == 0);

    gmkdk::Model mL, mR;
    double pot = 0.5;
    mL.prepare(*{ns}::configs[0], fs, &pot);
    mR.prepare(*{ns}::configs[0], fs, &pot);
    if (!mL.dcok || !mR.dcok) { std::fprintf(stderr, "DC solve failed\n"); return 2; }

    if (probeMode) {
        int active = 0;
#if defined(GMK_KMT_AVX2)
        active = mL.hasAvx2 ? 1 : 0;
#endif
        std::printf("KMT %d NV %d\n", active, mL.nv);
        if (!checkKmTSync(mL, "prepare")) return 3;
        const double p1 = 0.85, p2 = 0.12, p3 = 0.67;
        mL.setPotsRt(&p1);
        if (!checkKmTSync(mL, "setPotsRt(0.85)")) return 4;
        mL.setPotsRt(&p2);
        if (!checkKmTSync(mL, "setPotsRt(0.12)")) return 5;
        mL.setPots(&p3, true);
        if (!checkKmTSync(mL, "setPots(0.67,true)")) return 6;
        return 0;
    }

    if (benchMode) {
        const double amp = {amp_loud};
        const double w = 6.283185307179586 * 15000.0 / fs;
        double sink = 0.0;
        for (int n = 0; n < 500; ++n) {
            double yL = 0.0, yR = 0.0;
            mL.processStereo(mR, amp * std::sin(w * n), amp * std::sin(w * n + 0.6457718), yL, yR);
            sink += yL + yR;
        }
        auto t0 = std::chrono::steady_clock::now();
        const int N = 4000;
        for (int n = 0; n < N; ++n) {
            double yL = 0.0, yR = 0.0;
            mL.processStereo(mR, amp * std::sin(w * n), amp * std::sin(w * n + 0.6457718), yL, yR);
            sink += yL + yR;
        }
        auto t1 = std::chrono::steady_clock::now();
        double ns = std::chrono::duration<double, std::nano>(t1 - t0).count() / double(N);
        std::printf("%.2f %.6g\n", ns, sink);
        return 0;
    }

    auto emitSample = [](double y) { std::fwrite(&y, sizeof(double), 1, stdout); };

    // Case 1: Mono sweep (silence, small, loud, clip, 15 kHz)
    const double amps[] = {0.0, {amp_small}, {amp_loud}, {amp_clip}, {amp_15k}};
    const double freqs[] = {1000.0, 1000.0, 1000.0, 1000.0, 15000.0};
    for (int ci = 0; ci < 5; ++ci) {
        mL.resetToDC();
        const double a = amps[ci];
        const double w = 6.283185307179586 * freqs[ci] / fs;
        for (int n = 0; n < 1200; ++n) {
            double y = mL.process(a * std::sin(w * n));
            emitSample(y);
        }
    }

    // Case 2: Mid-signal live pot movement via setPotsRt() (SMW) and setPots(..., true) (rebuild)
    mL.resetToDC();
    const double wPot = 6.283185307179586 * 1000.0 / fs;
    const double potSeq[] = {0.20, 0.80, 0.35, 0.90, 0.15, 0.55};
    for (int n = 0; n < 1200; ++n) {
        if (n % 100 == 0 && n > 0) {
            double px = potSeq[(n / 100) % 6];
            if ((n / 100) % 3 == 0) {
                mL.setPots(&px, true);
                if (!checkKmTSync(mL, "mid-setPots")) return 7;
            } else {
                mL.setPotsRt(&px);
                if (!checkKmTSync(mL, "mid-setPotsRt")) return 8;
            }
        }
        double y = mL.process({amp_loud} * std::sin(wPot * n));
        emitSample(y);
    }

    // Case 3: Stereo processStereo() parity with phase-shifted R channel
    double potStereo = 0.5;
    mL.setPots(&potStereo, true);
    mR.setPots(&potStereo, true);
    mL.resetToDC();
    mR.resetToDC();
    const double wSt = 6.283185307179586 * 15000.0 / fs;
    for (int n = 0; n < 1200; ++n) {
        double yL = 0.0, yR = 0.0;
        double xL = {amp_15k} * std::sin(wSt * n);
        double xR = {amp_15k} * std::sin(wSt * n + 0.6457718);
        mL.processStereo(mR, xL, xR, yL, yR);
        emitSample(yL);
        emitSample(yR);
    }
    return 0;
}
'''


def unpack_doubles(blob):
    return struct.unpack(f"<{len(blob) // 8}d", blob)


def emit_circuit(td, name, net, lib, map_tsv):
    cd = os.path.join(td, name)
    os.makedirs(cd, exist_ok=True)
    for fn, content in ((f"{name}.net", net), (f"{name}.lib", lib), (f"{name}.tsv", map_tsv)):
        with open(os.path.join(cd, fn), "w", encoding="utf-8") as f:
            f.write(content)
    outd = os.path.join(cd, "out")
    r = subprocess.run(
        [sys.executable, "-I", GMK, "dk", "emit", f"{name}.net",
         "--models", f"{name}.lib", "--map", f"{name}.tsv",
         "--gnd", "0V", "--in", "IN", "--out", "OUT",
         "--config", "MAIN=P1=0.5", "--name", name, "--outdir", outd],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cd, timeout=120
    )
    assert r.returncode == 0, f"dk emit {name} failed (rc={r.returncode}):\n{r.stdout}\n{r.stderr}"
    return outd


def compile_and_check(outd, name, expected_nv, amps, avx2_host):
    src = os.path.join(outd, f"run_{name}.cpp")
    src_code = (
        HARNESS_TMPL
        .replace("{hdr}", f"{name}_dk.h")
        .replace("{ns}", name)
        .replace("{amp_small}", str(amps[0]))
        .replace("{amp_loud}", str(amps[1]))
        .replace("{amp_clip}", str(amps[2]))
        .replace("{amp_15k}", str(amps[3]))
    )
    with open(src, "w", encoding="utf-8") as f:
        f.write(src_code)

    builds = [("off", ["-DGMK_KMT_OFF"]), ("on_o2", [])]
    if avx2_host:
        builds.append(("on_avx2", ["-mavx2", "-mfma"]))

    outputs = {}
    probes = {}
    exes = {}
    for tag, extra in builds:
        exe = os.path.join(outd, f"{name}_{tag}")
        cmd = [CC, "-O2", "-std=c++17", "-Wall", "-Wextra", "-Werror", *extra, "-I", outd, src, "-o", exe]
        # Clean strict build (no -fno-access-control) to guarantee header cleanliness under -Werror
        c_strict = subprocess.run(
            [CC, "-O2", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", *extra, "-I", outd,
             "-x", "c++", "-"],
            input=f'#include "{name}_dk.h"\nint main(){{gmkdk::Model m; m.prepare(*{name}::configs[0], 96000.0, nullptr); return m.dcok?0:1;}}\n',
            capture_output=True, text=True, timeout=120,
        )
        assert c_strict.returncode == 0, f"strict compile {name}/{tag} failed:\n{c_strict.stderr}"

        # Test binary needs -fno-access-control only to inspect private Km/KmT/hasAvx2 fields (like test_tube_eval_il.py)
        cmd_test = [CC, "-O2", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fno-access-control", *extra, "-I", outd, src, "-o", exe]
        c = subprocess.run(cmd_test, capture_output=True, text=True, timeout=120)
        assert c.returncode == 0, f"compile {name}/{tag} failed:\n{c.stderr}"
        exes[tag] = exe

        p = subprocess.run([exe, "probe"], capture_output=True, text=True, timeout=60)
        assert p.returncode == 0, f"probe {name}/{tag} failed (rc={p.returncode}):\n{p.stderr}"
        probes[tag] = p.stdout.strip()

        r = subprocess.run([exe], capture_output=True, timeout=120)
        assert r.returncode == 0, f"run {name}/{tag} failed (rc={r.returncode}):\n{r.stderr.decode(errors='replace')}"
        outputs[tag] = unpack_doubles(r.stdout)

    # Check probe values
    assert probes["off"] == f"KMT 0 NV {expected_nv}", f"unexpected off probe for {name}: {probes['off']!r}"
    if avx2_host:
        assert probes["on_o2"] == f"KMT 1 NV {expected_nv}", f"AVX2 path not active under plain -O2 for {name}: {probes['on_o2']!r}"
        assert probes["on_avx2"] == f"KMT 1 NV {expected_nv}", f"AVX2 path not active under -mavx2 -mfma for {name}: {probes['on_avx2']!r}"

    ref = outputs["off"]
    worst_rms = -300.0
    worst_pk = -300.0
    for tag in ("on_o2", "on_avx2"):
        if tag not in outputs:
            continue
        got = outputs[tag]
        rms_db, pk_db = null_db(ref, got)
        worst_rms = max(worst_rms, rms_db)
        worst_pk = max(worst_pk, pk_db)
        assert rms_db <= -140.0 and pk_db <= -140.0, (
            f"{name} ({tag}) null exceeded -140 dB: rms={rms_db:.2f} dB, pk={pk_db:.2f} dB"
        )
        # Also verify mid-signal pot section specifically (samples 5*1200 .. 6*1200)
        p_rms, p_pk = null_db(ref[5 * 1200:6 * 1200], got[5 * 1200:6 * 1200])
        assert p_rms <= -140.0 and p_pk <= -140.0, (
            f"{name} ({tag}) live-pot null exceeded -140 dB: rms={p_rms:.2f} dB, pk={p_pk:.2f} dB"
        )
        # And stereo section (samples 6*1200 .. end)
        s_rms, s_pk = null_db(ref[6 * 1200:], got[6 * 1200:])
        assert s_rms <= -140.0 and s_pk <= -140.0, (
            f"{name} ({tag}) stereo null exceeded -140 dB: rms={s_rms:.2f} dB, pk={s_pk:.2f} dB"
        )

    # Quick non-gating timing note (min of 2 runs)
    def bench_min(exe):
        vals = []
        for _ in range(2):
            b = subprocess.run([exe, "bench"], capture_output=True, text=True, timeout=60)
            assert b.returncode == 0
            vals.append(float(b.stdout.split()[0]))
        return min(vals)

    t_off = bench_min(exes["off"])
    t_on = bench_min(exes["on_avx2" if "on_avx2" in exes else "on_o2"])
    return worst_rms, worst_pk, t_off, t_on


def main():
    avx2_host = host_has_avx2_fma()
    specs = [
        ("bjt8", BJT_NET, BJT_LIB, BJT_MAP, 8, (0.01, 0.5, 2.0, 1.0)),
        ("tube7", TUBE7_NET, TUBE_LIB, TUBE_MAP, 7, (0.01, 0.15, 1.0, 0.5)),
        ("tube6", TUBE6_NET, TUBE_LIB, TUBE_MAP, 6, (0.01, 0.2, 1.5, 0.8)),
        ("tube4", TUBE4_NET, TUBE_LIB, TUBE_MAP, 4, (0.02, 0.5, 2.5, 1.0)),
    ]
    summary = []
    with tempfile.TemporaryDirectory(prefix="gmk_kmt_") as td:
        for name, net, lib, mp, nv, amps in specs:
            outd = emit_circuit(td, name, net, lib, mp)
            rms_db, pk_db, t_off, t_on = compile_and_check(outd, name, nv, amps, avx2_host)
            delta = (t_on / t_off - 1.0) * 100.0 if t_off > 0 else 0.0
            summary.append(f"{name}(nv={nv}): rms={rms_db:.1f}dB pk={pk_db:.1f}dB cpu={t_off:.0f}->{t_on:.0f}ns({delta:+.1f}%)")
    print(f"PASS test_dk_kmt_simd (avx2_host={int(avx2_host)}): " + " | ".join(summary))


if __name__ == "__main__":
    main()
