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


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
