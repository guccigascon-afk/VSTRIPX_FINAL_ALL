#!/usr/bin/env python3
"""S13b Chan (1991) Ferromagnetic Hysteresis Core — 3-Gate Test Suite.

Stdlib unittest only (zero pytest). Compiles C++17 solely into TemporaryDirectory().
Gates:
  1. Strict compile (-Wall -Wextra -Werror) + ASan/UBSan clean run.
  2. Physics invariants, analytic Jacobian FD parity, pure eval/commit separation,
     0 RT allocs, Python-vs-C++ null (< -200 dB), real ngspice transient parity
     (30 Hz, 100 Hz, 1 kHz), and interleaved A/B CPU benchmark vs kind==2 baseline.
  3. Mutation proof: 3/3 mutants killed (MUTATE_CHAN_JACOBIAN,
     MUTATE_FLIP_HC_SIGN, MUTATE_DROP_REVERSAL).
"""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

CXX = os.environ.get("CXX", "g++")
NGSPICE = shutil.which("ngspice")


def _compile_bench(tmp_dir: str, out_name: str, extra_flags: list[str] | None = None) -> tuple[str, subprocess.CompletedProcess]:
    src = os.path.join(HERE, "bench_s13b_chan.cpp")
    exe = os.path.join(tmp_dir, out_name)
    cmd = [CXX, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", HERE]
    if extra_flags:
        cmd.extend(extra_flags)
    cmd.extend([src, "-o", exe])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return exe, proc


def _run_exe(exe: str, args: list[str] | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    cmd = [exe] + (args or [])
    return subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)


class TestS13bChanHysteresis(unittest.TestCase):
    """Gate 1, Gate 2, and Gate 3 verification for S13b Chan (1991) core."""

    def _require_files(self) -> None:
        for fname in ("chan_core.h", "chan_core.py", "bench_s13b_chan.cpp"):
            path = os.path.join(HERE, fname)
            self.assertTrue(os.path.isfile(path), f"Missing required file: {path}")

    # ------------------------------------------------------------------
    # Gate 1: Strict compile + ASan/UBSan
    # ------------------------------------------------------------------
    def test_gate1_strict_compile_and_asan_ubsan(self) -> None:
        self._require_files()
        with tempfile.TemporaryDirectory(prefix="s13b_g1_") as td:
            exe_rel, c_rel = _compile_bench(td, "bench_rel", ["-O2"])
            self.assertEqual(c_rel.returncode, 0, f"Release compile failed:\n{c_rel.stderr}")
            r_rel = _run_exe(exe_rel, ["--mode=verify"])
            self.assertEqual(r_rel.returncode, 0, f"Release verify failed:\n{r_rel.stdout}\n{r_rel.stderr}")

            exe_san, c_san = _compile_bench(
                td,
                "bench_san",
                ["-O1", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"],
            )
            self.assertEqual(c_san.returncode, 0, f"ASan/UBSan compile failed:\n{c_san.stderr}")
            env = dict(os.environ)
            env["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
            env["ASAN_OPTIONS"] = "halt_on_error=1:detect_leaks=1"
            r_san = _run_exe(exe_san, ["--mode=verify"], env=env)
            self.assertEqual(r_san.returncode, 0, f"ASan/UBSan verify failed:\n{r_san.stdout}\n{r_san.stderr}")

    # ------------------------------------------------------------------
    # Gate 2a: Python reference invariants & parameter validation
    # ------------------------------------------------------------------
    def test_gate2_python_validation_and_bh_invariants(self) -> None:
        self._require_files()
        import chan_core as cc

        # Invalid parameters must raise ValueError
        bad_cases = [
            dict(Bs=0.5, Br=0.6, Hc=4.0),   # Bs <= Br
            dict(Bs=0.75, Br=0.0, Hc=4.0),  # Br <= 0 with Hc > 0
            dict(Bs=0.75, Br=0.45, Hc=-1.0),
            dict(Bs=0.75, Br=0.45, Hc=4.0, A=0.0),
            dict(Bs=0.75, Br=0.45, Hc=4.0, Lm=-0.1),
            dict(Bs=0.75, Br=0.45, Hc=4.0, Lg=-1e-5),
            dict(Bs=0.75, Br=0.45, Hc=4.0, N=0.0),
        ]
        for kw in bad_cases:
            with self.assertRaises(ValueError, msg=f"Should reject {kw}"):
                cc.ChanParams(**kw)

        params = cc.sowter_line_params()
        core = cc.ChanCore(params)

        # Major loop: check Br, Hc, passivity, and analytic Jacobian vs FD
        res = cc.measure_major_loop(params, h_peak_mult=60.0, steps_per_quarter=400)
        self.assertLess(abs(res["Br_pos"] - params.Br) / params.Br, 0.02, f"Br_pos mismatch: {res}")
        self.assertLess(abs(res["Br_neg"] + params.Br) / params.Br, 0.02, f"Br_neg mismatch: {res}")
        self.assertLess(abs(res["Hc_pos"] - params.Hc) / params.Hc, 0.02, f"Hc_pos mismatch: {res}")
        self.assertLess(abs(res["Hc_neg"] + params.Hc) / params.Hc, 0.02, f"Hc_neg mismatch: {res}")
        self.assertGreater(res["loop_area"], 0.0, f"Major loop area not passive: {res}")

        # Minor loops strictly inside major loop and passive
        for amp_frac in (0.15, 0.35, 0.65):
            mres = cc.measure_minor_loop(params, b_peak=amp_frac * params.Bs, n_cycles=20, steps_per_cycle=256)
            self.assertGreater(mres["loop_area"], 0.0, f"Minor loop {amp_frac} not passive: {mres}")
            self.assertLessEqual(mres["max_major_violation"], 1e-12, f"Minor loop escaped major loop: {mres}")
            self.assertLess(mres["dc_ratchet"], 1e-12, f"Minor loop DC ratcheting: {mres}")

        # Reset restores virgin state and identical trajectory
        lam_seq = [0.02 * math.sin(2.0 * math.pi * k / 64.0) for k in range(128)]
        core.reset()
        i0, _ = core.eval(0.0)
        self.assertEqual(i0, 0.0)
        out1 = []
        for lam in lam_seq:
            iv, _ = core.eval(lam)
            core.commit(lam)
            out1.append(iv)
        core.reset()
        out2 = []
        for lam in lam_seq:
            iv, _ = core.eval(lam)
            core.commit(lam)
            out2.append(iv)
        self.assertEqual(out1, out2)

        # Pure eval() invariant: wild Newton trial probes must NOT corrupt state
        core.reset()
        ref_out = []
        for lam in lam_seq:
            iv, _ = core.eval(lam)
            core.commit(lam)
            ref_out.append(iv)
        core.reset()
        probe_out = []
        for lam in lam_seq:
            _ = core.eval(+0.9 * params.N * params.A * params.Bs)
            _ = core.eval(-0.9 * params.N * params.A * params.Bs)
            _ = core.eval(0.0)
            iv, _ = core.eval(lam)
            core.commit(lam)
            probe_out.append(iv)
        self.assertEqual(ref_out, probe_out)

        # Smooth anhysteretic limit Hc -> 0 with fixed a_override
        a_fixed = params.a_eff
        areas = []
        for hc in (params.Hc, params.Hc * 0.25, params.Hc * 0.05, 0.0):
            p_hc = cc.ChanParams(
                Bs=params.Bs, Br=params.Br, Hc=hc,
                A=params.A, Lm=params.Lm, Lg=params.Lg, N=params.N,
                k_minor=params.k_minor, a_override=a_fixed,
            )
            ar = cc.measure_minor_loop(p_hc, b_peak=0.6 * params.Bs, n_cycles=10, steps_per_cycle=200)["loop_area"]
            areas.append(ar)
        self.assertGreater(areas[0], areas[1])
        self.assertGreater(areas[1], areas[2])
        self.assertGreater(areas[2], areas[3])
        self.assertLess(abs(areas[3]), 1e-15, f"Hc=0 must have zero area, got {areas[3]}")

        # H1: Virgin B == 0 central FD Jacobian (Hc>0 and Hc==0, Lg=5e-6 and Lg=0)
        for hc_val in (params.Hc, 0.0):
            for lg_val in (params.Lg, 0.0):
                pv = cc.ChanParams(
                    Bs=params.Bs, Br=params.Br, Hc=hc_val,
                    A=params.A, Lm=params.Lm, Lg=lg_val, N=params.N,
                    k_minor=params.k_minor, a_override=(a_fixed if hc_val == 0.0 else 0.0),
                )
                cv = cc.ChanCore(pv)
                _, dh0 = cv.eval_H(0.0)
                eps_b = 1.0e-9 * pv.Bs
                hp, _ = cv.eval_H(+eps_b)
                hm, _ = cv.eval_H(-eps_b)
                fd_h = (hp - hm) / (2.0 * eps_b)
                self.assertLess(abs(dh0 - fd_h) / max(abs(fd_h), 1e-18), 1e-6, f"Virgin eval_H(0) FD fail hc={hc_val} lg={lg_val}")
                _, di0 = cv.eval(0.0)
                eps_l = 1.0e-9 * pv.N * pv.A * pv.Bs
                ip, _ = cv.eval(+eps_l)
                im, _ = cv.eval(-eps_l)
                fd_i = (ip - im) / (2.0 * eps_l)
                self.assertLess(abs(di0 - fd_i) / max(abs(fd_i), 1e-18), 1e-6, f"Virgin eval(0) FD fail hc={hc_val} lg={lg_val}")

        # M1: Extreme |B|=1e200 and non-finite guards
        ce = cc.ChanCore(params)
        for b_big in (1.0e200, -1.0e200):
            hv, dhv = ce.eval_H(b_big)
            self.assertTrue(math.isfinite(hv) and math.isfinite(dhv) and dhv > 0.0)
            self.assertLess(abs(dhv - 1.0 / cc.MU0) / (1.0 / cc.MU0), 1e-6)
        ce.commit(0.25 * params.Bs * params.N * params.A)
        saved_b = ce.B_prev
        for bad in (float("nan"), float("inf"), float("-inf")):
            hv, dhv = ce.eval_H(bad)
            self.assertTrue(math.isfinite(hv) and math.isfinite(dhv) and dhv > 0.0)
            iv, div = ce.eval(bad)
            self.assertTrue(math.isfinite(iv) and math.isfinite(div) and div > 0.0)
            ce.commit(bad)
            self.assertEqual(ce.B_prev, saved_b)

    # ------------------------------------------------------------------
    # Gate 2b: C++ internal checks, 0 RT allocs, Py-vs-C++ null (< -200 dB)
    # ------------------------------------------------------------------
    def test_gate2_cpp_verify_null_and_ab_bench(self) -> None:
        self._require_files()
        import chan_core as cc

        with tempfile.TemporaryDirectory(prefix="s13b_g2_") as td:
            exe, c_proc = _compile_bench(td, "bench_rel", ["-O2"])
            self.assertEqual(c_proc.returncode, 0, c_proc.stderr)

            r_ver = _run_exe(exe, ["--mode=verify"])
            self.assertEqual(r_ver.returncode, 0, f"{r_ver.stdout}\n{r_ver.stderr}")
            ver = json.loads(r_ver.stdout)
            print("\n[S13b VERIFY JSON]", r_ver.stdout.strip())
            self.assertEqual(ver["rt_allocs"], 0)
            self.assertLess(ver["jacobian_max_rel_err"], 1e-6)
            self.assertLess(ver["virgin_jacobian_max_rel_err"], 1e-6)
            self.assertEqual(ver["extreme_ok"], 1)
            self.assertEqual(ver["config_valid_ok"], 1)
            self.assertGreater(ver["major_loop_area"], 0.0)
            self.assertGreater(ver["minor_loop_area"], 0.0)
            self.assertLessEqual(ver["minor_max_major_violation"], 1e-12)
            self.assertLess(ver["dc_ratchet_120_cycles"], 1e-12)
            self.assertLess(ver["reversal_continuity_err"], 1e-12)
            self.assertLess(ver["anhyst_loop_area"], 1e-15)
            self.assertEqual(ver["eval_pure_ok"], 1)
            self.assertEqual(ver["reset_ok"], 1)

            # Bit-level Python vs C++ waveform null check (< -200 dB)
            r_wav = _run_exe(exe, ["--mode=dump_wave"])
            self.assertEqual(r_wav.returncode, 0, r_wav.stderr)
            py_wave = cc.generate_parity_waveform(cc.sowter_line_params())
            cpp_rows = [line.strip().split(",") for line in r_wav.stdout.strip().splitlines() if line.strip()]
            self.assertEqual(len(cpp_rows), len(py_wave))

            err_sq = 0.0
            sig_sq = 0.0
            max_abs = 0.0
            max_di_abs = 0.0
            for (lam_p, i_p, di_p), row in zip(py_wave, cpp_rows):
                lam_c, i_c, di_c = float(row[0]), float(row[1]), float(row[2])
                self.assertEqual(lam_p, lam_c)
                d_i = i_c - i_p
                d_di = di_c - di_p
                err_sq += d_i * d_i
                sig_sq += i_p * i_p
                if abs(d_i) > max_abs:
                    max_abs = abs(d_i)
                if abs(d_di) > max_di_abs:
                    max_di_abs = abs(d_di)
            rms_err = math.sqrt(err_sq / len(py_wave))
            rms_sig = math.sqrt(sig_sq / len(py_wave))
            null_db = -math.inf if rms_err == 0.0 else 20.0 * math.log10(rms_err / max(rms_sig, 1e-30))
            print(f"[S13b PY-VS-CPP NULL] max_abs_i={max_abs:.3e} A, max_abs_di={max_di_abs:.3e} A/Wb, null_db={null_db:.2f} dB")
            self.assertLess(null_db, -200.0, f"Py-vs-C++ null too high: {null_db} dB")

            # Interleaved A/B CPU benchmark (>= 5 trials)
            r_bench = _run_exe(exe, ["--mode=bench"])
            self.assertEqual(r_bench.returncode, 0, f"{r_bench.stdout}\n{r_bench.stderr}")
            bench = json.loads(r_bench.stdout)
            print("[S13b AB BENCH JSON]", r_bench.stdout.strip())
            self.assertGreaterEqual(bench["trials"], 5)
            self.assertGreater(bench["chan_median_ns"], 0.0)
            self.assertGreater(bench["baseline_median_ns"], 0.0)

    # ------------------------------------------------------------------
    # Gate 2c: Real ngspice transient parity (30 Hz, 100 Hz, 1 kHz)
    # ------------------------------------------------------------------
    def test_gate2_ngspice_transient_parity(self) -> None:
        self._require_files()
        self.assertIsNotNone(NGSPICE, "ngspice binary not found on PATH")
        import chan_core as cc

        parity = cc.run_ngspice_parity_suite()
        print("\n[S13b NGSPICE PARITY JSON]", json.dumps(parity, sort_keys=True))
        for freq_key in ("30Hz", "100Hz", "1000Hz"):
            self.assertIn(freq_key, parity["anhysteretic"])
            self.assertIn(freq_key, parity["hysteretic"])
            anh = parity["anhysteretic"][freq_key]
            hys = parity["hysteretic"][freq_key]
            self.assertEqual(anh["ngspice_rc"], 0)
            self.assertEqual(hys["ngspice_rc"], 0)
            # Anhysteretic ODE parity between Python/C++ DK solver and ngspice must be very tight
            self.assertLess(anh["rms_db"], -50.0, f"Anhysteretic parity failed at {freq_key}: {anh}")
            # Hysteretic transient parity (reversal-point Chan vs ngspice smooth B+/B- macro)
            self.assertLess(hys["rms_db"], -25.0, f"Hysteretic parity failed at {freq_key}: {hys}")
            self.assertGreater(hys["loop_area_chan"], 0.0)
            self.assertGreater(hys["loop_area_ngspice"], 0.0)

    # ------------------------------------------------------------------
    # Gate 3: Mutation Testing (3/3 mutants MUST be killed)
    # ------------------------------------------------------------------
    def test_gate3_mutation_proof(self) -> None:
        self._require_files()
        mutants = [
            ("MUTATE_CHAN_JACOBIAN", "jacobian"),
            ("MUTATE_FLIP_HC_SIGN", "passivity_hc"),
            ("MUTATE_DROP_REVERSAL", "reversal"),
        ]
        results = {}
        with tempfile.TemporaryDirectory(prefix="s13b_g3_") as td:
            for macro, kind in mutants:
                exe, c_proc = _compile_bench(td, f"bench_{macro}", ["-O2", f"-D{macro}=1"])
                self.assertEqual(c_proc.returncode, 0, f"Mutant {macro} failed to compile:\n{c_proc.stderr}")
                r = _run_exe(exe, ["--mode=verify"])
                self.assertNotEqual(r.returncode, 0, f"Mutant {macro} SURVIVED (rc=0)! stdout={r.stdout}")
                results[macro] = {"rc": r.returncode, "kind": kind, "killed": True, "detail": r.stdout.strip()}
        print("\n[S13b MUTATION PROOF JSON]", json.dumps(results, sort_keys=True))
        self.assertEqual(len(results), 3)

    # ------------------------------------------------------------------
    # W10-T1: Extreme-double & degenerate-parameter guards (C++ ASan/UBSan)
    # ------------------------------------------------------------------
    def test_gate2_cpp_extreme_double_and_degenerate_guards(self) -> None:
        self._require_files()
        harness = r"""
#include "chan_core.h"
#include <cmath>
#include <cstdio>
#include <limits>

int main() {
    using gmk_rd::ChanCore;
    using gmk_rd::ChanParams;
    const double qnan = std::numeric_limits<double>::quiet_NaN();
    const double pinf = std::numeric_limits<double>::infinity();
    const double ninf = -pinf;
    const double dmax = std::numeric_limits<double>::max();
    const double dmin = std::numeric_limits<double>::denorm_min();
    const ChanParams base = ChanCore::sowterLineParams();

    int failures = 0;
    auto check = [&](bool cond, const char* msg) {
        if (!cond) {
            std::fprintf(stderr, "FAIL: %s\n", msg);
            ++failures;
        }
    };

    // 1. Degenerate & overflow-inducing ChanParams must be rejected by configure()
    auto must_reject = [&](ChanParams q, const char* name) {
        ChanCore c{};
        c.configure(base);
        c.commit(0.25 * base.Bs * base.N * base.A);
        const auto saved_st = c.st;
        const auto saved_p = c.p;
        const double saved_a = c.a_eff;
        if (c.configure(q)) {
            std::fprintf(stderr, "FAIL: configure accepted invalid %s\n", name);
            ++failures;
        }
        if (c.p.Bs != saved_p.Bs || c.a_eff != saved_a ||
            c.st.B_prev != saved_st.B_prev || c.st.dir != saved_st.dir ||
            c.st.h_prev != saved_st.h_prev || c.st.x_prev != saved_st.x_prev) {
            std::fprintf(stderr, "FAIL: failed configure mutated state for %s\n", name);
            ++failures;
        }
    };

    { ChanParams q = base; q.Bs = 0.0; must_reject(q, "Bs=0"); }
    { ChanParams q = base; q.Bs = -0.5; must_reject(q, "Bs<0"); }
    { ChanParams q = base; q.Br = 0.0; q.Hc = 4.0; must_reject(q, "Br=0,Hc>0"); }
    { ChanParams q = base; q.Br = -0.1; q.Hc = 0.0; must_reject(q, "Br<0,Hc=0"); }
    { ChanParams q = base; q.Br = base.Bs; must_reject(q, "Br==Bs"); }
    { ChanParams q = base; q.Br = base.Bs * 1.1; must_reject(q, "Br>Bs"); }
    { ChanParams q = base; q.Hc = -1e-6; must_reject(q, "Hc<0"); }
    { ChanParams q = base; q.A = 0.0; must_reject(q, "A=0"); }
    { ChanParams q = base; q.A = -1e-4; must_reject(q, "A<0"); }
    { ChanParams q = base; q.Lm = 0.0; must_reject(q, "Lm=0"); }
    { ChanParams q = base; q.Lm = -0.1; must_reject(q, "Lm<0"); }
    { ChanParams q = base; q.Lg = -1e-9; must_reject(q, "Lg<0"); }
    { ChanParams q = base; q.N = 0.0; must_reject(q, "N=0"); }
    { ChanParams q = base; q.N = -10.0; must_reject(q, "N<0"); }
    { ChanParams q = base; q.k_minor = 0.0; must_reject(q, "k_minor=0"); }
    { ChanParams q = base; q.k_minor = -1.0; must_reject(q, "k_minor<0"); }
    { ChanParams q = base; q.a_override = -1.0; must_reject(q, "a_override<0"); }
    // Derived overflow / underflow
    { ChanParams q = base; q.N = 1e200; q.A = 1e200; must_reject(q, "N*A overflow"); }
    { ChanParams q = base; q.N = 1e-200; q.A = 1e-200; must_reject(q, "N*A underflow"); }
    { ChanParams q = base; q.N = 1e150; q.A = 1e100; must_reject(q, "N*N*A overflow"); }
    { ChanParams q = base; q.Hc = 1e307; q.Bs = 0.75; q.Br = 0.01; must_reject(q, "a_eff overflow"); }
    { ChanParams q = base; q.Bs = 1e308; q.Br = 1e-10; must_reject(q, "Bs/Br overflow"); }
    { ChanParams q = base; q.Lg = 1e305; must_reject(q, "Lg/mu0 overflow"); }
    { ChanParams q = base; q.Lm = 1e308; q.N = 1e-10; must_reject(q, "Lm/N overflow"); }
    { ChanParams q = base; q.k_minor = 1e308; must_reject(q, "2*k_minor*Hc overflow"); }
    // Non-finite fields
    { ChanParams q = base; q.Bs = qnan; must_reject(q, "Bs=NaN"); }
    { ChanParams q = base; q.Br = pinf; must_reject(q, "Br=+Inf"); }
    { ChanParams q = base; q.Hc = ninf; must_reject(q, "Hc=-Inf"); }
    { ChanParams q = base; q.A = qnan; must_reject(q, "A=NaN"); }
    { ChanParams q = base; q.Lm = pinf; must_reject(q, "Lm=+Inf"); }
    { ChanParams q = base; q.Lg = qnan; must_reject(q, "Lg=NaN"); }
    { ChanParams q = base; q.N = pinf; must_reject(q, "N=+Inf"); }
    { ChanParams q = base; q.k_minor = qnan; must_reject(q, "k_minor=NaN"); }
    { ChanParams q = base; q.a_override = pinf; must_reject(q, "a_override=+Inf"); }

    // 2. Extreme / non-finite / subnormal inputs to helpers, evalH, eval, commit
    ChanCore core{};
    check(core.configure(base), "base configure");
    core.commit(0.25 * base.Bs * base.N * base.A);
    const auto st_ref = core.st;

    const double extremes[] = {
        qnan, pinf, ninf,
        1e308, -1e308,
        0.5 * dmax, -0.5 * dmax,
        1e200, -1e200,
        dmin, -dmin,
        1e-308, -1e-308,
    };

    for (double x : extremes) {
        check(std::isfinite(core.bUpperMajor(x)), "bUpperMajor finite");
        check(std::isfinite(core.bLowerMajor(x)), "bLowerMajor finite");
        check(std::isfinite(core.hAscMajorFromBCore(x)), "hAscMajorFromBCore finite");
        check(std::isfinite(core.hDescMajorFromBCore(x)), "hDescMajorFromBCore finite");

        double H = -1.0, dH = -1.0;
        core.evalH(x, H, dH);
        check(std::isfinite(H) && std::isfinite(dH) && dH > 0.0, "evalH finite & positive slope");

        double i_v = -1.0, di_v = -1.0;
        core.eval(x, i_v, di_v);
        check(std::isfinite(i_v) && std::isfinite(di_v) && di_v > 0.0, "eval finite & positive slope");
    }

    // commit() on non-finite and overflow-B inputs must preserve state
    const double no_commit[] = { qnan, pinf, ninf, 1e308, -1e308, 0.5 * dmax, -0.5 * dmax };
    for (double bad : no_commit) {
        core.commit(bad);
        check(core.st.B_prev == st_ref.B_prev && core.st.dir == st_ref.dir &&
              core.st.h_prev == st_ref.h_prev && core.st.x_prev == st_ref.x_prev,
              "commit preserves state on extreme/non-finite");
    }

    // mDiff overflow check at 1e308
    check(std::isfinite(core.mDiff(1e308, 1e200)), "mDiff(1e308,1e200) finite");
    check(std::isfinite(core.mDiff(-1e308, -1e200)), "mDiff(-1e308,-1e200) finite");
    check(std::isfinite(core.mDiff(qnan, 0.0)), "mDiff(NaN,0) finite");
    check(std::isfinite(core.mDiff(pinf, 0.0)), "mDiff(+Inf,0) finite");

    // phiAndDeriv overflow / non-finite check
    double phi = -1.0, dphi = 1.0;
    core.phiAndDeriv(qnan, phi, dphi);
    check(std::isfinite(phi) && std::isfinite(dphi), "phiAndDeriv(NaN) finite");
    core.phiAndDeriv(pinf, phi, dphi);
    check(std::isfinite(phi) && std::isfinite(dphi), "phiAndDeriv(+Inf) finite");
    core.phiAndDeriv(1e308, phi, dphi);
    check(std::isfinite(phi) && std::isfinite(dphi), "phiAndDeriv(1e308) finite");

    // 3. Large valid bUpperMajor/bLowerMajor with Bs > 1.0 and H = 1e308
    ChanParams big_bs = base;
    big_bs.Bs = 2.0;
    big_bs.Br = 1.0;
    ChanCore cb{};
    check(cb.configure(big_bs), "big_bs configure");
    check(std::isfinite(cb.bUpperMajor(1e308)), "big_bs bUpperMajor(1e308) finite");
    check(std::isfinite(cb.bLowerMajor(-1e308)), "big_bs bLowerMajor(-1e308) finite");

    // 4. Verify |B|=1e200 still approaches 1/mu0 slope accurately
    double h200 = 0.0, dh200 = 0.0;
    core.evalH(1e200, h200, dh200);
    check(std::fabs(dh200 - 1.0 / ChanCore::kMu0) / (1.0 / ChanCore::kMu0) < 1e-6, "evalH(1e200) slope == 1/mu0");

    // 5. Verify normal virgin B==0 still produces exact finite H=0 and dH>0
    ChanCore cv{};
    cv.configure(base);
    double h0 = 1.0, dh0 = 0.0;
    cv.evalH(0.0, h0, dh0);
    check(h0 == 0.0 && std::isfinite(dh0) && dh0 > 0.0, "virgin evalH(0)");

    return failures == 0 ? 0 : 1;
}
"""
        with tempfile.TemporaryDirectory(prefix="s13b_w10_") as td:
            src = os.path.join(td, "harness.cpp")
            exe = os.path.join(td, "harness")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write(harness)
            cmd = [
                CXX, "-std=c++17", "-O1", "-g",
                "-Wall", "-Wextra", "-Werror",
                "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                "-I", HERE, src, "-o", exe,
            ]
            c_proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            self.assertEqual(c_proc.returncode, 0, f"W10-T1 C++ compile failed:\n{c_proc.stderr}")
            env = dict(os.environ)
            env["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
            env["ASAN_OPTIONS"] = "halt_on_error=1:detect_leaks=1"
            r_proc = _run_exe(exe, env=env)
            self.assertEqual(r_proc.returncode, 0, f"W10-T1 C++ harness failed:\n{r_proc.stderr}")

    # ------------------------------------------------------------------
    # W10-T1: Extreme-double & degenerate-parameter guards (Python)
    # ------------------------------------------------------------------
    def test_gate2_python_extreme_double_and_degenerate_guards(self) -> None:
        self._require_files()
        import chan_core as cc

        base = cc.sowter_line_params()
        bad_param_cases = [
            dict(Bs=0.0),
            dict(Bs=-0.5),
            dict(Br=0.0, Hc=4.0),
            dict(Br=-0.1, Hc=0.0),
            dict(Br=base.Bs),
            dict(Br=base.Bs * 1.1),
            dict(Hc=-1e-6),
            dict(A=0.0),
            dict(Lm=-0.1),
            dict(Lg=-1e-9),
            dict(N=0.0),
            dict(k_minor=0.0),
            dict(a_override=-1.0),
            # Derived overflow / underflow
            dict(N=1e200, A=1e200),
            dict(N=1e-200, A=1e-200),
            dict(N=1e150, A=1e100),
            dict(Hc=1e307, Bs=0.75, Br=0.01),
            dict(Bs=1e308, Br=1e-10),
            dict(Lg=1e305),
            dict(Lm=1e308, N=1e-10),
            dict(k_minor=1e308),
            # Non-finite
            dict(Bs=float("nan")),
            dict(Br=float("inf")),
            dict(Hc=float("-inf")),
            dict(k_minor=float("nan")),
        ]
        for kw in bad_param_cases:
            with self.assertRaises(ValueError, msg=f"Should reject ChanParams({kw})"):
                cc.ChanParams(**kw)

        core = cc.ChanCore(base)
        core.commit(0.25 * base.Bs * base.N * base.A)
        saved_b = core.B_prev
        saved_dir = core.dir
        saved_h = core.h_prev
        saved_x = core.x_prev

        dmax = sys.float_info.max
        dmin = sys.float_info.min * sys.float_info.epsilon
        extremes = (
            float("nan"), float("inf"), float("-inf"),
            1e308, -1e308, 0.5 * dmax, -0.5 * dmax,
            1e200, -1e200, dmin, -dmin, 1e-308, -1e-308,
        )
        for x in extremes:
            self.assertTrue(math.isfinite(core.b_upper_major(x)), f"b_upper_major({x})")
            self.assertTrue(math.isfinite(core.b_lower_major(x)), f"b_lower_major({x})")
            self.assertTrue(math.isfinite(core.h_asc_major_from_b_core(x)), f"h_asc({x})")
            self.assertTrue(math.isfinite(core.h_desc_major_from_b_core(x)), f"h_desc({x})")
            hv, dhv = core.eval_H(x)
            self.assertTrue(math.isfinite(hv) and math.isfinite(dhv) and dhv > 0.0, f"eval_H({x})={(hv, dhv)}")
            iv, div = core.eval(x)
            self.assertTrue(math.isfinite(iv) and math.isfinite(div) and div > 0.0, f"eval({x})={(iv, div)}")

        for bad in (float("nan"), float("inf"), float("-inf"), 1e308, -1e308, 0.5 * dmax, -0.5 * dmax):
            core.commit(bad)
            self.assertEqual(core.B_prev, saved_b, f"commit({bad}) mutated B_prev")
            self.assertEqual(core.dir, saved_dir, f"commit({bad}) mutated dir")
            self.assertEqual(core.h_prev, saved_h, f"commit({bad}) mutated h_prev")
            self.assertEqual(core.x_prev, saved_x, f"commit({bad}) mutated x_prev")

        self.assertTrue(math.isfinite(core._m_diff(1e308, 1e200)))
        self.assertTrue(math.isfinite(core._m_diff(-1e308, -1e200)))
        self.assertTrue(math.isfinite(core._m_diff(float("nan"), 0.0)))
        for u in (float("nan"), float("inf"), 1e308):
            phi, dphi = core._phi_and_deriv(u)
            self.assertTrue(math.isfinite(phi) and math.isfinite(dphi), f"_phi_and_deriv({u})")

        big_bs = cc.ChanCore(cc.ChanParams(Bs=2.0, Br=1.0))
        self.assertTrue(math.isfinite(big_bs.b_upper_major(1e308)))
        self.assertTrue(math.isfinite(big_bs.b_lower_major(-1e308)))

        # _solve_xfmr_trap degenerate parameter guards
        bad_trap_cases = [
            dict(freq=0.0, v_pk=1.0, r_src=600.0, r_load=10000.0, dt=1e-4, t_stop=1e-3),
            dict(freq=100.0, v_pk=1.0, r_src=0.0, r_load=10000.0, dt=1e-4, t_stop=1e-3),
            dict(freq=100.0, v_pk=1.0, r_src=600.0, r_load=-1.0, dt=1e-4, t_stop=1e-3),
            dict(freq=100.0, v_pk=1.0, r_src=600.0, r_load=10000.0, dt=0.0, t_stop=1e-3),
            dict(freq=100.0, v_pk=1.0, r_src=600.0, r_load=10000.0, dt=-1e-4, t_stop=1e-3),
            dict(freq=100.0, v_pk=1.0, r_src=600.0, r_load=10000.0, dt=1e-4, t_stop=0.0),
            dict(freq=100.0, v_pk=float("nan"), r_src=600.0, r_load=10000.0, dt=1e-4, t_stop=1e-3),
            dict(freq=100.0, v_pk=1.0, r_src=600.0, r_load=10000.0, dt=1e-4, t_stop=1e-3, v_sw=0.0),
        ]
        for kw in bad_trap_cases:
            with self.assertRaises(ValueError, msg=f"_solve_xfmr_trap should reject {kw}"):
                cc._solve_xfmr_trap(base, **kw)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
