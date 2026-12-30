#!/usr/bin/env python3
"""L2_SYM5 test: automatic exact parallel-device symmetry fold in dk Python emitter.
Verifies:
  (a) Matched parallel triodes with separate matched 1k grid stoppers, shared plate/cathode,
      and a live output volume pot fold nv 4 -> 2 by default (with sym-fold audit comment),
      and stay nv == 4 with --no-sym-fold.
  (b) Positive control accuracy: compiled folded (nv=2) vs unfolded (nv=4) C++ models across
      live pot positions (0.1, 0.5, 0.9) with 1 kHz loud & 15 kHz signals -> null <= -140 dB
      (both RMS-relative and peak-relative), tested via both setPotsRt (SMW) and setPots rebuild.
  (c) Negative control 1: mismatched tube MU (+1%) -> MUST NOT fold (nv == 4).
  (d) Negative control 2: asymmetric grid stoppers (1k vs 2k) -> MUST NOT fold (nv == 4).
  (e) Negative control 3: live pot touching only one of the two tubes -> MUST NOT fold (nv == 4).
  (f) Negative control 4: --no-sym-fold disables folding even on symmetric tubes (nv == 4).
  (g) Negative control 5: asymmetric reactive cap (identical DC, differs at AC) -> MUST NOT fold.
  (h) Partition parity: dk partition folds symmetric stage (nv 4 -> 2) and respects --no-sym-fold.
Usage: python3 -I kit/tests/test_dk_parallel_symmetry.py [path/to/gmk.py]"""
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(KIT, "tools", "gmk.py")

CC = shutil.which("g++") or shutil.which("clang++")
if not CC:
    print("NOT RUN: g++ or clang++ not installed")
    sys.exit(3)


LIB_MATCHED = (
    "* gmk: UNVERIFIED src=test\n"
    ".MODEL T_A TRIODE (MU=33.46 EX=1.583 KG1=262 KP=241.5 KVB=1906 ISG=1e-6 NG=1.5)\n"
)
LIB_MISMATCH_MU = (
    "* gmk: UNVERIFIED src=test\n"
    ".MODEL T_A TRIODE (MU=33.46 EX=1.583 KG1=262 KP=241.5 KVB=1906 ISG=1e-6 NG=1.5)\n"
    "* gmk: UNVERIFIED src=test\n"
    ".MODEL T_B TRIODE (MU=33.7946 EX=1.583 KG1=262 KP=241.5 KVB=1906 ISG=1e-6 NG=1.5)\n"
)

SYNC_MAP = "VP\t-\tsetup\ttest\t250\n"


def make_net(
    val_v1="T_A",
    val_v2="T_A",
    rg1="1k",
    rg2="1k",
    extra="",
    pot_mode="output",
):
    lines = [
        ".section MAIN 1",
        "CIN C 100n 1=IN 2=G",
        "RG R 470k 1=G 2=0V",
        f"RG1 R {rg1} 1=G 2=G1",
        f"RG2 R {rg2} 1=G 2=G2",
        f"V1 TRIODE {val_v1} P=PL G=G1 K=KA",
        f"V2 TRIODE {val_v2} P=PL G=G2 K=KA",
        "RP R 47k 1=VP 2=PL",
        "RK R 1k 1=KA 2=0V",
        "CK C 22u 1=KA 2=0V",
        "COUT C 100n 1=PL 2=PO",
    ]
    if pot_mode == "output":
        lines += [
            "PVOL POT 100k HI=PO W=OUT LO=0V",
            "RLOAD R 1M 1=OUT 2=0V",
        ]
    elif pot_mode == "asym_grid":
        # Live pot loads only V1's grid (breaks symmetry between V1 and V2)
        lines += [
            "PASYM POT 100k HI=G1 W=PW LO=0V",
            "ROUT R 100k 1=PO 2=OUT",
        ]
    else:
        lines += [
            "ROUT R 100k 1=PO 2=OUT",
        ]
    if extra:
        lines.append(extra)
    return "\n".join(lines) + "\n"


def run_gmk(args):
    return subprocess.run(
        [sys.executable, "-I", GMK, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


def parse_nv(header_text):
    m = re.search(r"constexpr\s+int\s+NV\s*=\s*(\d+)\s*;", header_text)
    if not m:
        raise AssertionError(f"NV not found in header:\n{header_text[:600]}")
    return int(m.group(1))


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
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "folded_dk.h"
#include "unfolded_dk.h"

static void run_case(double fs, double potVal, double freqHz, double amp, bool useRt,
                     std::vector<double>& outRef, std::vector<double>& outFold) {
    constexpr int kWarm = 1000;
    constexpr int kMeas = 4000;
    constexpr double kPi = 3.14159265358979323846;

    double p0[1] = {0.5};
    double pt[1] = {potVal};

    gmkdk::Model mRef, mFold;
    mRef.prepare(*unfolded::configs[0], fs, p0);
    mFold.prepare(*folded::configs[0], fs, p0);

    if (useRt) {
        mRef.setPotsRt(pt);
        mFold.setPotsRt(pt);
    } else {
        mRef.setPots(pt, true);
        mFold.setPots(pt, true);
    }
    mRef.recomputeDC();
    mFold.recomputeDC();
    mRef.resetStatesToDC();
    mFold.resetStatesToDC();

    outRef.resize(kMeas);
    outFold.resize(kMeas);
    for (int i = 0; i < kWarm + kMeas; ++i) {
        const double x = amp * std::sin(2.0 * kPi * freqHz * double(i) / fs);
        const double yr = mRef.process(x);
        const double yf = mFold.process(x);
        if (i >= kWarm) {
            outRef[size_t(i - kWarm)] = yr;
            outFold[size_t(i - kWarm)] = yf;
        }
    }
}

int main(int argc, char** argv) {
    if (argc != 5) {
        std::fprintf(stderr, "usage: harness pot freq amp mode(rt|rb)\n");
        return 2;
    }
    const double potVal = std::atof(argv[1]);
    const double freqHz = std::atof(argv[2]);
    const double amp = std::atof(argv[3]);
    const bool useRt = (argv[4][0] == 'r' && argv[4][1] == 't');
    const double fs = 96000.0;

    std::vector<double> yr, yf;
    run_case(fs, potVal, freqHz, amp, useRt, yr, yf);
    fwrite(yr.data(), sizeof(double), yr.size(), stdout);
    fwrite(yf.data(), sizeof(double), yf.size(), stdout);
    return 0;
}
"""


def main():
    fails = 0
    td = tempfile.mkdtemp(prefix="gmk_symfold_")
    try:
        def check(name, cond, detail=""):
            nonlocal fails
            print(f"{name}: {'PASS' if cond else 'FAIL'} {detail}".rstrip())
            if not cond:
                fails += 1

        mp = os.path.join(td, "sync_map.tsv")
        with open(mp, "w", encoding="utf-8") as f:
            f.write(SYNC_MAP)
        lib_m = os.path.join(td, "matched.lib")
        with open(lib_m, "w", encoding="utf-8") as f:
            f.write(LIB_MATCHED)
        lib_mu = os.path.join(td, "mismatch_mu.lib")
        with open(lib_mu, "w", encoding="utf-8") as f:
            f.write(LIB_MISMATCH_MU)

        # (a) Symmetric dual parallel triodes + live output pot
        net_sym = os.path.join(td, "sym.net")
        with open(net_sym, "w", encoding="utf-8") as f:
            f.write(make_net())

        dir_fold = os.path.join(td, "fold")
        dir_unfold = os.path.join(td, "unfold")
        r_f = run_gmk([
            "dk", "emit", net_sym, "--models", lib_m, "--map", mp,
            "--in", "IN", "--out", "OUT", "--config", "MAIN=",
            "--name", "folded", "--outdir", dir_fold,
        ])
        check("(a) emit folded rc==0", r_f.returncode == 0, r_f.stderr.strip()[-200:])
        if r_f.returncode == 0:
            with open(os.path.join(dir_fold, "folded_dk.h"), encoding="utf-8") as f:
                hdr_f = f.read()
        else:
            hdr_f = ""
        nv_f = parse_nv(hdr_f) if hdr_f else -1
        check("(a) default folds nv 4 -> 2", nv_f == 2, f"(got nv={nv_f})")
        has_sym_note = "sym-fold:" in hdr_f or "sym-fold:" in (r_f.stdout + r_f.stderr)
        check(
            "(a) sym-fold audit line present",
            has_sym_note,
            "" if has_sym_note else "(missing sym-fold comment/log)",
        )

        # (f) --no-sym-fold disables folding even on symmetric tubes
        r_u = run_gmk([
            "dk", "emit", net_sym, "--models", lib_m, "--map", mp,
            "--in", "IN", "--out", "OUT", "--config", "MAIN=",
            "--name", "unfolded", "--outdir", dir_unfold, "--no-sym-fold",
        ])
        check("(f) emit --no-sym-fold rc==0", r_u.returncode == 0, r_u.stderr.strip()[-200:])
        if r_u.returncode == 0:
            with open(os.path.join(dir_unfold, "unfolded_dk.h"), encoding="utf-8") as f:
                hdr_u = f.read()
        else:
            hdr_u = ""
        nv_u = parse_nv(hdr_u) if hdr_u else -1
        check("(f) --no-sym-fold keeps nv == 4", nv_u == 4, f"(got nv={nv_u})")

        # (b) Compile and verify null <= -140 dB across pot sweep & signals
        if r_f.returncode == 0 and r_u.returncode == 0:
            h_src = os.path.join(td, "harness.cpp")
            h_bin = os.path.join(td, "harness")
            with open(h_src, "w", encoding="utf-8") as f:
                f.write(CPP_HARNESS)
            comp = subprocess.run(
                [CC, "-O2", "-std=c++17", "-I", dir_fold, "-I", dir_unfold, h_src, "-o", h_bin],
                capture_output=True, text=True, timeout=120,
            )
            check("(b) C++ harness compile", comp.returncode == 0, comp.stderr.strip()[-300:])
            if comp.returncode == 0:
                worst_rms = -300.0
                worst_pk = -300.0
                for pv in (0.1, 0.5, 0.9):
                    for freq, amp in ((1000.0, 5.0), (15000.0, 3.0)):
                        for mode in ("rt", "rb"):
                            run = subprocess.run(
                                [h_bin, str(pv), str(freq), str(amp), mode],
                                capture_output=True, timeout=60,
                            )
                            if run.returncode != 0 or len(run.stdout) != 2 * 4000 * 8:
                                check(f"(b) run pot={pv} f={freq} {mode}", False, f"rc={run.returncode} bytes={len(run.stdout)}")
                                continue
                            vals = struct.unpack("<" + "d" * (2 * 4000), run.stdout)
                            rms_db, pk_db = null_db(vals[:4000], vals[4000:])
                            worst_rms = max(worst_rms, rms_db)
                            worst_pk = max(worst_pk, pk_db)
                            ok_c = rms_db <= -140.0 and pk_db <= -140.0
                            check(
                                f"(b) null pot={pv} f={freq:g}Hz amp={amp:g}V {mode}",
                                ok_c,
                                f"(rms={rms_db:.1f} dB, pk={pk_db:.1f} dB)",
                            )
                print(f"    (b) worst null across all pot/signal/mode cases: rms={worst_rms:.1f} dB, pk={worst_pk:.1f} dB")

        # (c) Negative control 1: mismatched MU (+1%)
        net_mu = os.path.join(td, "mismatch_mu.net")
        with open(net_mu, "w", encoding="utf-8") as f:
            f.write(make_net(val_v1="T_A", val_v2="T_B"))
        dir_mu = os.path.join(td, "dir_mu")
        r_mu = run_gmk([
            "dk", "emit", net_mu, "--models", lib_mu, "--map", mp,
            "--in", "IN", "--out", "OUT", "--config", "MAIN=",
            "--name", "neg_mu", "--outdir", dir_mu,
        ])
        if r_mu.returncode == 0:
            with open(os.path.join(dir_mu, "neg_mu_dk.h"), encoding="utf-8") as f:
                nv_mu = parse_nv(f.read())
        else:
            nv_mu = -1
        check("(c) neg control: +1% MU mismatch keeps nv == 4", r_mu.returncode == 0 and nv_mu == 4, f"(got nv={nv_mu})")

        # (d) Negative control 2: asymmetric grid stoppers (1k vs 2k)
        net_rg = os.path.join(td, "asym_rg.net")
        with open(net_rg, "w", encoding="utf-8") as f:
            f.write(make_net(rg1="1k", rg2="2k"))
        dir_rg = os.path.join(td, "dir_rg")
        r_rg = run_gmk([
            "dk", "emit", net_rg, "--models", lib_m, "--map", mp,
            "--in", "IN", "--out", "OUT", "--config", "MAIN=",
            "--name", "neg_rg", "--outdir", dir_rg,
        ])
        if r_rg.returncode == 0:
            with open(os.path.join(dir_rg, "neg_rg_dk.h"), encoding="utf-8") as f:
                nv_rg = parse_nv(f.read())
        else:
            nv_rg = -1
        check("(d) neg control: 1k vs 2k grid stoppers keep nv == 4", r_rg.returncode == 0 and nv_rg == 4, f"(got nv={nv_rg})")

        # (e) Negative control 3: live pot touching only one tube
        net_pot = os.path.join(td, "asym_pot.net")
        with open(net_pot, "w", encoding="utf-8") as f:
            f.write(make_net(pot_mode="asym_grid"))
        dir_pot = os.path.join(td, "dir_pot")
        r_pot = run_gmk([
            "dk", "emit", net_pot, "--models", lib_m, "--map", mp,
            "--in", "IN", "--out", "OUT", "--config", "MAIN=",
            "--name", "neg_pot", "--outdir", dir_pot,
        ])
        if r_pot.returncode == 0:
            with open(os.path.join(dir_pot, "neg_pot_dk.h"), encoding="utf-8") as f:
                nv_pot = parse_nv(f.read())
        else:
            nv_pot = -1
        check("(e) neg control: live pot on V1 grid only keeps nv == 4", r_pot.returncode == 0 and nv_pot == 4, f"(got nv={nv_pot})")

        # (g) Negative control 5: asymmetric capacitor (identical at DC, differs at AC!)
        net_cap = os.path.join(td, "asym_cap.net")
        with open(net_cap, "w", encoding="utf-8") as f:
            f.write(make_net(extra="CG1 C 100p 1=G1 2=0V"))
        dir_cap = os.path.join(td, "dir_cap")
        r_cap = run_gmk([
            "dk", "emit", net_cap, "--models", lib_m, "--map", mp,
            "--in", "IN", "--out", "OUT", "--config", "MAIN=",
            "--name", "neg_cap", "--outdir", dir_cap,
        ])
        if r_cap.returncode == 0:
            with open(os.path.join(dir_cap, "neg_cap_dk.h"), encoding="utf-8") as f:
                nv_cap = parse_nv(f.read())
        else:
            nv_cap = -1
        check("(g) neg control: asymmetric cap (same DC, diff AC) keeps nv == 4", r_cap.returncode == 0 and nv_cap == 4, f"(got nv={nv_cap})")

        # (h) dk partition symmetry fold + --no-sym-fold
        net_part = os.path.join(td, "part.net")
        with open(net_part, "w", encoding="utf-8") as f:
            f.write(
                ".section MAIN 1\n"
                "RPRE R 10k 1=IN 2=MID\n"
                "CPRE C 100n 1=MID 2=G\n"
                "RG R 470k 1=G 2=0V\n"
                "RG1 R 1k 1=G 2=G1\n"
                "RG2 R 1k 1=G 2=G2\n"
                "V1 TRIODE T_A P=PL G=G1 K=KA\n"
                "V2 TRIODE T_A P=PL G=G2 K=KA\n"
                "RP R 47k 1=VP 2=PL\n"
                "RK R 1k 1=KA 2=0V\n"
                "CK C 22u 1=KA 2=0V\n"
                "COUT C 100n 1=PL 2=PO\n"
                "PVOL POT 100k HI=PO W=OUT LO=0V\n"
                "RLOAD R 1M 1=OUT 2=0V\n"
            )
        dir_pf = os.path.join(td, "part_fold")
        dir_pu = os.path.join(td, "part_unfold")
        r_pf = run_gmk([
            "dk", "partition", net_part, "--models", lib_m, "--map", mp,
            "--in", "IN", "--out", "OUT", "--cut", "MID", "--cut-check", "off",
            "--config", "MAIN=", "--name", "pfold", "--outdir", dir_pf,
        ])
        if r_pf.returncode == 0:
            with open(os.path.join(dir_pf, "pfold_dk.h"), encoding="utf-8") as f:
                nv_pf = parse_nv(f.read())
        else:
            nv_pf = -1
        check("(h) partition default folds nv 4 -> 2", r_pf.returncode == 0 and nv_pf == 2, f"(rc={r_pf.returncode} nv={nv_pf})")
        r_pu = run_gmk([
            "dk", "partition", net_part, "--models", lib_m, "--map", mp,
            "--in", "IN", "--out", "OUT", "--cut", "MID", "--cut-check", "off",
            "--config", "MAIN=", "--name", "punfold", "--outdir", dir_pu, "--no-sym-fold",
        ])
        if r_pu.returncode == 0:
            with open(os.path.join(dir_pu, "punfold_dk.h"), encoding="utf-8") as f:
                nv_pu = parse_nv(f.read())
        else:
            nv_pu = -1
        check("(h) partition --no-sym-fold keeps nv == 4", r_pu.returncode == 0 and nv_pu == 4, f"(rc={r_pu.returncode} nv={nv_pu})")

    finally:
        shutil.rmtree(td, ignore_errors=True)

    print(f"test_dk_parallel_symmetry: {'PASS' if fails == 0 else f'FAIL ({fails})'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
