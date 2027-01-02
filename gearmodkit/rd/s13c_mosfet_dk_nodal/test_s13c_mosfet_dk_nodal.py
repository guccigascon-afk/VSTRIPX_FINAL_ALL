"""S13c Enhanced MOSFET in DK Nodal — Mechanical Gate 1/2/3 verification suite.

Stdlib unittest only (zero pytest). Compiles C++ strictly inside tempfile.TemporaryDirectory().
"""

import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BENCH_CPP = os.path.join(HERE, "bench_s13c_mosfet.cpp")
HEADER_H = os.path.join(HERE, "mosfet_dk_nodal.h")
PY_MOD = os.path.join(HERE, "mosfet_dk_nodal.py")
KIT_TEMPLATES = os.path.join(REPO_ROOT, "gearmodkit", "kit", "templates")


def _compile_bench(out_bin, extra_flags=()):
    cmd = [
        "g++",
        "-std=c++17",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-I", HERE,
        "-I", KIT_TEMPLATES,
        *extra_flags,
        BENCH_CPP,
        "-o", out_bin,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return cmd, proc


class TestS13cMosfetDkNodal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.path.isfile(PY_MOD):
            if HERE not in sys.path:
                sys.path.insert(0, HERE)
            import mosfet_dk_nodal  # noqa: PLC0415
            cls.mod = mosfet_dk_nodal
        else:
            cls.mod = None

    def test_01_files_present(self):
        """Required S13c source files must exist."""
        for p in (HEADER_H, PY_MOD, BENCH_CPP):
            self.assertTrue(os.path.isfile(p), f"Missing required file: {p}")

    def test_02_gate1_compile_strict(self):
        """Gate 1: -Wall -Wextra -Werror clean compile into TemporaryDirectory."""
        self.assertTrue(os.path.isfile(BENCH_CPP), f"Missing {BENCH_CPP}")
        with tempfile.TemporaryDirectory() as td:
            out_bin = os.path.join(td, "bench_s13c")
            cmd, proc = _compile_bench(out_bin, extra_flags=("-O2",))
            self.assertEqual(
                proc.returncode, 0,
                f"Compile failed ({cmd}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            self.assertEqual(proc.stderr.strip(), "", f"Unexpected warnings:\n{proc.stderr}")

    def test_03_gate1_asan_ubsan(self):
        """Gate 1: ASan + UBSan build and full verification run must exit 0."""
        self.assertTrue(os.path.isfile(BENCH_CPP), f"Missing {BENCH_CPP}")
        with tempfile.TemporaryDirectory() as td:
            out_bin = os.path.join(td, "bench_s13c_san")
            cmd, cproc = _compile_bench(
                out_bin,
                extra_flags=("-O1", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"),
            )
            self.assertEqual(
                cproc.returncode, 0,
                f"ASan/UBSan compile failed:\n{cproc.stderr}",
            )
            rproc = subprocess.run(
                [out_bin, "--mode=verify"],
                capture_output=True,
                text=True,
                env={**os.environ, "UBSAN_OPTIONS": "print_stacktrace=1:halt_on_error=1"},
            )
            self.assertEqual(
                rproc.returncode, 0,
                f"ASan/UBSan run failed:\nSTDOUT:\n{rproc.stdout}\nSTDERR:\n{rproc.stderr}",
            )
            data = json.loads(rproc.stdout)
            self.assertTrue(data["verify_pass"], f"Verify failed: {data}")
            self.assertEqual(data["rt_allocs"], 0, f"Heap allocs detected on RT path: {data['rt_allocs']}")

    def test_04_gate2_cpp_jacobian_continuity_and_rt_allocs(self):
        """Gate 2: FD Jacobian < 1e-5 across all 5 regions + body + subthreshold + continuity + 0 RT allocs."""
        self.assertTrue(os.path.isfile(BENCH_CPP), f"Missing {BENCH_CPP}")
        with tempfile.TemporaryDirectory() as td:
            out_bin = os.path.join(td, "bench_s13c")
            _, cproc = _compile_bench(out_bin, extra_flags=("-O2",))
            self.assertEqual(cproc.returncode, 0, cproc.stderr)
            rproc = subprocess.run([out_bin, "--mode=verify"], capture_output=True, text=True)
            self.assertEqual(rproc.returncode, 0, f"{rproc.stdout}\n{rproc.stderr}")
            res = json.loads(rproc.stdout)
            self.assertLess(res["max_jac_rel_err"], 1e-5, f"Jacobian rel err too high: {res}")
            self.assertTrue(res["regions_covered"]["cutoff"])
            self.assertTrue(res["regions_covered"]["triode"])
            self.assertTrue(res["regions_covered"]["saturation"])
            self.assertTrue(res["regions_covered"]["reverse_triode"])
            self.assertTrue(res["regions_covered"]["reverse_saturation"])
            self.assertTrue(res["regions_covered"]["body_diode_forward"])
            self.assertTrue(res["regions_covered"]["body_effect"])
            self.assertTrue(res["regions_covered"]["smooth_subthreshold"])
            self.assertTrue(res["regions_covered"]["pmos"])
            self.assertLess(res["pinchoff_id_jump"], 1e-12)
            self.assertLess(res["pinchoff_gm_jump"], 1e-12)
            self.assertLess(res["pinchoff_gds_jump"], 1e-12)
            self.assertLess(res["vds0_id_jump"], 1e-12)
            self.assertLess(res["vds0_gds_jump"], 1e-12)
            self.assertLess(res["subth_kink_gm_jump"], 1e-9)
            self.assertEqual(res["is_bd_zero_leak"], 0.0)
            self.assertEqual(res["rt_allocs"], 0)
            self.assertTrue(res["cap_trap_ok"])
            self.assertTrue(res["cap_be_ok"])

    def test_05_gate2_ngspice_parity_all_4_circuits(self):
        """Gate 2: Real ngspice-42 Level-1 parity across all 4 circuits (DC/AC/transient)."""
        self.assertIsNotNone(self.mod, "mosfet_dk_nodal.py missing")
        report = self.mod.run_ngspice_parity_suite()
        # 1. NMOS common-source (2N7000-class with RD, RS, CGSO, CGDO): DC, AC Miller, transient
        cs_n = report["nmos_cs"]
        self.assertLess(cs_n["dc_vout_err_v"], 1e-4, f"NMOS CS DC mismatch: {cs_n}")
        self.assertLess(cs_n["ac_max_mag_err_db"], 0.25, f"NMOS CS AC mismatch: {cs_n}")
        self.assertGreater(cs_n["ac_miller_rolloff_db"], 3.0, f"Miller rolloff not exercised: {cs_n}")
        self.assertLess(cs_n["tran_null_rms_db"], -55.0, f"NMOS CS transient null too high: {cs_n}")

        # 2. PMOS common-source (BS250-class): DC + transient
        cs_p = report["pmos_cs"]
        self.assertLess(cs_p["dc_vout_err_v"], 1e-4, f"PMOS CS DC mismatch: {cs_p}")
        self.assertLess(cs_p["tran_null_rms_db"], -55.0, f"PMOS CS transient null too high: {cs_p}")

        # 3. Complementary NMOS+PMOS push-pull source follower: DC + transient
        pp = report["push_pull"]
        self.assertLess(pp["dc_vout_err_v"], 1e-4, f"Push-pull DC mismatch: {pp}")
        self.assertLess(pp["tran_null_rms_db"], -55.0, f"Push-pull transient null too high: {pp}")

        # 4. Negative-Vds overdrive with body-diode conduction: DC + transient
        bd = report["neg_vds_body_diode"]
        self.assertLess(bd["dc_vout_err_v"], 1e-3, f"Body-diode DC mismatch: {bd}")
        self.assertLess(bd["tran_null_rms_db"], -45.0, f"Body-diode transient null too high: {bd}")
        self.assertGreater(bd["max_body_diode_current_a"], 1e-4, f"Body diode did not conduct: {bd}")

    def test_06_gate2_python_vs_cpp_null_db(self):
        """Gate 2: Python reference vs C++ header waveform null RMS dB < -150 dB on all 4 circuits."""
        self.assertIsNotNone(self.mod, "mosfet_dk_nodal.py missing")
        self.assertTrue(os.path.isfile(BENCH_CPP), f"Missing {BENCH_CPP}")
        with tempfile.TemporaryDirectory() as td:
            out_bin = os.path.join(td, "bench_s13c")
            _, cproc = _compile_bench(out_bin, extra_flags=("-O2",))
            self.assertEqual(cproc.returncode, 0, cproc.stderr)
            nulls = self.mod.run_python_vs_cpp_null(out_bin)
            for name, stats in nulls.items():
                self.assertLess(
                    stats["null_rms_db"], -150.0,
                    f"Python-vs-C++ null too high for {name}: {stats}",
                )

    def test_07_gate2_interleaved_ab_cpu_benchmark(self):
        """Gate 2: Interleaved ABABAB... (>=5 trials) A/B CPU benchmark vs baseline gmk_dk_runtime.h kind==11."""
        self.assertTrue(os.path.isfile(BENCH_CPP), f"Missing {BENCH_CPP}")
        with tempfile.TemporaryDirectory() as td:
            out_bin = os.path.join(td, "bench_s13c")
            _, cproc = _compile_bench(out_bin, extra_flags=("-O3",))
            self.assertEqual(cproc.returncode, 0, cproc.stderr)
            rproc = subprocess.run([out_bin, "--mode=bench"], capture_output=True, text=True)
            self.assertEqual(rproc.returncode, 0, f"{rproc.stdout}\n{rproc.stderr}")
            bench = json.loads(rproc.stdout)
            self.assertGreaterEqual(bench["trials"], 5)
            for key in ("cs_exact", "cs_smooth_cap", "pp_exact", "pp_smooth_cap"):
                self.assertIn(key, bench["cases"])
                c = bench["cases"][key]
                self.assertGreater(c["baseline_ns_per_sample"], 0.0)
                self.assertGreater(c["enhanced_ns_per_sample"], 0.0)
                self.assertTrue(math.isfinite(c["ratio"]))

    def test_08_gate3_mutation_kill_all_3(self):
        """Gate 3: All 3 mutation macros must be killed by the verification binary."""
        self.assertTrue(os.path.isfile(BENCH_CPP), f"Missing {BENCH_CPP}")
        mutants = (
            "MUTATE_MOS_JACOBIAN",
            "MUTATE_DROP_BODY_DIODE",
            "MUTATE_FLIP_PMOS_POL",
        )
        with tempfile.TemporaryDirectory() as td:
            for macro in mutants:
                out_bin = os.path.join(td, f"bench_{macro.lower()}")
                _, cproc = _compile_bench(out_bin, extra_flags=("-O2", f"-D{macro}"))
                self.assertEqual(cproc.returncode, 0, f"Mutant {macro} failed to compile:\n{cproc.stderr}")
                rproc = subprocess.run([out_bin, "--mode=verify"], capture_output=True, text=True)
                self.assertNotEqual(
                    rproc.returncode, 0,
                    f"Mutant {macro} SURVIVED! Output:\n{rproc.stdout}\n{rproc.stderr}",
                )

    def test_09_gate2_python_nan_and_param_guards(self):
        """W7-T1 Hardening: Python guards for NaN/Inf expm1/eval_intrinsic/eval_4term and model params."""
        self.assertIsNotNone(self.mod, "mosfet_dk_nodal.py missing")
        m = self.mod
        nan = float("nan")
        inf = float("inf")
        ninf = float("-inf")

        # 1. exp_cutoff & expm1_cutoff must fail closed on NaN/Inf
        for bad in (nan, inf, ninf):
            v = m.exp_cutoff(bad)
            self.assertTrue(math.isfinite(v) and v == 0.0, f"exp_cutoff({bad}) = {v}")
            em1 = m.expm1_cutoff(bad)
            self.assertTrue(math.isfinite(em1) and em1 == 0.0, f"expm1_cutoff({bad}) = {em1}")

        # 2. Parameter validation: valid baseline & n_sub==0
        p_ok = m.MosfetParams(kp=1.2e-3, w=100e-6, l=10e-6, vto=2.0, lambda_=0.015, is_bd=1e-14, n_bd=1.0, phi=0.3, n_sub=0.0)
        self.assertTrue(p_ok.is_valid())
        p_sub = m.MosfetParams(kp=1.2e-3, w=100e-6, l=10e-6, vto=2.0, lambda_=0.015, is_bd=1e-14, n_bd=1.0, phi=0.3, n_sub=1.5)
        self.assertTrue(p_sub.is_valid())

        # Positive-only params must reject <= 0 and non-finite
        for field in ("w", "l", "kp", "phi", "n_bd"):
            for bad in (0.0, -1.0, nan, inf, ninf):
                kw = {field: bad}
                p_bad = m.MosfetParams(**kw)
                self.assertFalse(p_bad.is_valid(), f"{field}={bad} should be invalid")
                res = m.eval_intrinsic(p_bad, 5.0, 3.5, 0.0, -0.7)
                for k, val in res.items():
                    self.assertTrue(math.isfinite(val) and val == 0.0, f"{field}={bad} leaked {k}={val}")

        # Non-negative params must reject < 0 and non-finite
        for field in ("lambda_", "is_bd", "rd", "rs", "gamma", "n_sub", "cgso", "cgdo", "cbd", "cbs", "gmin"):
            for bad in (-1e-6, nan, inf, ninf):
                kw = {field: bad}
                p_bad = m.MosfetParams(**kw)
                self.assertFalse(p_bad.is_valid(), f"{field}={bad} should be invalid")
                res = m.eval_intrinsic(p_bad, 5.0, 3.5, 0.0, -0.7)
                for k, val in res.items():
                    self.assertTrue(math.isfinite(val) and val == 0.0, f"{field}={bad} leaked {k}={val}")

        # 3. NaN/Inf terminal voltages in eval_intrinsic & eval_4term
        p_bd = m.MosfetParams(kp=1.2e-3, w=100e-6, l=10e-6, vto=2.0, lambda_=0.02, is_bd=1e-12, n_bd=1.05, phi=0.3)
        for bad in (nan, inf, ninf):
            for idx in range(4):
                args = [5.0, 3.5, 0.0, 0.7]
                args[idx] = bad
                res = m.eval_intrinsic(p_bd, *args)
                for k, val in res.items():
                    self.assertTrue(math.isfinite(val) and val == 0.0, f"eval_intrinsic arg[{idx}]={bad} leaked {k}={val}")
                i4, J4, _ = m.eval_4term(p_bd, *args)
                self.assertTrue(all(math.isfinite(x) and x == 0.0 for x in i4), f"eval_4term i leaked for arg[{idx}]={bad}: {i4}")
                self.assertTrue(all(math.isfinite(x) and x == 0.0 for x in J4.ravel()), f"eval_4term J leaked for arg[{idx}]={bad}: {J4}")

    def test_10_gate2_cpp_nan_and_param_guards(self):
        """W7-T1 Hardening: C++ guards for NaN/Inf expm1/evalIntrinsic/eval4Term/evalKind11 and model params."""
        self.assertTrue(os.path.isfile(HEADER_H), f"Missing {HEADER_H}")
        harness = r"""
#include "mosfet_dk_nodal.h"
#include <cmath>
#include <cstdio>
#include <limits>

static bool allZeroIntrinsic(const gmk_s13c::MosfetEval& e) {
    return e.id_ch == 0.0 && e.i_bd == 0.0 && e.id_total == 0.0 &&
           e.gm == 0.0 && e.gds == 0.0 && e.gmb == 0.0 &&
           e.g_bd == 0.0 && e.vth_eff == 0.0 &&
           e.region == gmk_s13c::MosRegion::Cutoff;
}

int main() {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const double inf = std::numeric_limits<double>::infinity();
    const double ninf = -inf;
    const double bads[3] = {nan, inf, ninf};

    // 1. expCutoff / expm1Cutoff fail closed on NaN/Inf
    for (double b : bads) {
        if (gmk_s13c::expCutoff(b) != 0.0) return 1;
        if (gmk_s13c::expm1Cutoff(b) != 0.0) return 2;
    }

    // 2. isValid() baseline & n_sub == 0 allowed
    gmk_s13c::MosfetParams p_ok;
    p_ok.kp = 1.2e-3; p_ok.w = 100e-6; p_ok.l = 10e-6; p_ok.vto = 2.0;
    p_ok.lambda = 0.015; p_ok.is_bd = 1e-12; p_ok.n_bd = 1.05; p_ok.phi = 0.3; p_ok.n_sub = 0.0;
    if (!p_ok.isValid()) return 3;
    auto p_sub = p_ok; p_sub.n_sub = 1.5;
    if (!p_sub.isValid()) return 4;

    // 3. Strictly positive params reject <= 0 and non-finite
    const double pos_bads[5] = {0.0, -1.0, nan, inf, ninf};
    for (double b : pos_bads) {
        auto check = [&](gmk_s13c::MosfetParams p) {
            if (p.isValid()) return false;
            if (!allZeroIntrinsic(gmk_s13c::evalIntrinsic(p, 5.0, 3.5, 0.0, 0.7))) return false;
            return true;
        };
        { auto p = p_ok; p.w = b; if (!check(p)) return 10; }
        { auto p = p_ok; p.l = b; if (!check(p)) return 11; }
        { auto p = p_ok; p.kp = b; if (!check(p)) return 12; }
        { auto p = p_ok; p.phi = b; if (!check(p)) return 13; }
        { auto p = p_ok; p.n_bd = b; if (!check(p)) return 14; }
    }

    // 4. Non-negative params reject < 0 and non-finite
    const double nn_bads[4] = {-1e-6, nan, inf, ninf};
    for (double b : nn_bads) {
        auto check = [&](gmk_s13c::MosfetParams p) {
            if (p.isValid()) return false;
            if (!allZeroIntrinsic(gmk_s13c::evalIntrinsic(p, 5.0, 3.5, 0.0, 0.7))) return false;
            return true;
        };
        { auto p = p_ok; p.lambda = b; if (!check(p)) return 20; }
        { auto p = p_ok; p.is_bd = b; if (!check(p)) return 21; }
        { auto p = p_ok; p.rd = b; if (!check(p)) return 22; }
        { auto p = p_ok; p.rs = b; if (!check(p)) return 23; }
        { auto p = p_ok; p.gamma = b; if (!check(p)) return 24; }
        { auto p = p_ok; p.n_sub = b; if (!check(p)) return 25; }
        { auto p = p_ok; p.cgso = b; if (!check(p)) return 26; }
        { auto p = p_ok; p.cgdo = b; if (!check(p)) return 27; }
        { auto p = p_ok; p.cbd = b; if (!check(p)) return 28; }
        { auto p = p_ok; p.cbs = b; if (!check(p)) return 29; }
        { auto p = p_ok; p.gmin = b; if (!check(p)) return 30; }
    }

    // 5. NaN/Inf terminal voltages in evalIntrinsic, eval4Term, evalKind11
    for (double b : bads) {
        for (int idx = 0; idx < 4; ++idx) {
            double v[4] = {5.0, 3.5, 0.0, 0.7};
            v[idx] = b;
            if (!allZeroIntrinsic(gmk_s13c::evalIntrinsic(p_ok, v[0], v[1], v[2], v[3]))) return 40;
            const auto e4 = gmk_s13c::eval4Term(p_ok, v[0], v[1], v[2], v[3]);
            for (int r = 0; r < 4; ++r) {
                if (e4.i[r] != 0.0) return 41;
                for (int c = 0; c < 4; ++c) {
                    if (e4.J[r][c] != 0.0) return 42;
                }
            }
        }
        double i0 = 1.0, i1 = 1.0, J00 = 1.0, J01 = 1.0, J10 = 1.0, J11 = 1.0;
        gmk_s13c::evalKind11(p_ok, b, 3.5, i0, i1, J00, J01, J10, J11);
        if (i0 != 0.0 || i1 != 0.0 || J00 != 0.0 || J01 != 0.0 || J10 != 0.0 || J11 != 0.0) return 43;
        gmk_s13c::evalKind11(p_ok, 5.0, b, i0, i1, J00, J01, J10, J11);
        if (i0 != 0.0 || i1 != 0.0 || J00 != 0.0 || J01 != 0.0 || J10 != 0.0 || J11 != 0.0) return 44;
    }

    // 6. pnjlim fails closed on NaN/Inf
    for (double b : bads) {
        if (gmk_s13c::pnjlim(b, 0.5, 0.025, 0.7) != 0.0) return 50;
        if (gmk_s13c::pnjlim(0.5, b, 0.025, 0.7) != 0.0) return 51;
    }

    std::puts("OK");
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "test_guards.cpp")
            out_bin = os.path.join(td, "test_guards")
            with open(src, "w", encoding="utf-8") as f:
                f.write(harness)
            cmd = [
                "g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                "-I", HERE, src, "-o", out_bin,
            ]
            cproc = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(cproc.returncode, 0, f"Guard harness compile failed:\n{cproc.stderr}")
            rproc = subprocess.run([out_bin], capture_output=True, text=True)
            self.assertEqual(rproc.returncode, 0, f"Guard harness run failed (rc={rproc.returncode}):\n{rproc.stdout}\n{rproc.stderr}")

    def test_11_gate2_cpp_extreme_double_and_beta_guards(self):
        """W9-T3 Hardening: C++ extreme-double (+/-1e308, DBL_MAX/2) guards in eval4Term, pnjlim, kp/w/l under ASan+UBSan."""
        self.assertTrue(os.path.isfile(HEADER_H), f"Missing {HEADER_H}")
        harness = r"""
#include "mosfet_dk_nodal.h"
#include <cfloat>
#include <cmath>
#include <cstdio>
#include <limits>

static bool isFinite4Term(const gmk_s13c::Mosfet4TermEval& e4) {
    for (int r = 0; r < 4; ++r) {
        if (!std::isfinite(e4.i[r])) return false;
        for (int c = 0; c < 4; ++c) {
            if (!std::isfinite(e4.J[r][c])) return false;
        }
    }
    return std::isfinite(e4.core.id_ch) && std::isfinite(e4.core.i_bd) &&
           std::isfinite(e4.core.id_total) && std::isfinite(e4.core.gm) &&
           std::isfinite(e4.core.gds) && std::isfinite(e4.core.gmb) &&
           std::isfinite(e4.core.g_bd) && std::isfinite(e4.core.vth_eff);
}

static bool isZero4Term(const gmk_s13c::Mosfet4TermEval& e4) {
    for (int r = 0; r < 4; ++r) {
        if (e4.i[r] != 0.0) return false;
        for (int c = 0; c < 4; ++c) {
            if (e4.J[r][c] != 0.0) return false;
        }
    }
    return true;
}

int main() {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const double inf = std::numeric_limits<double>::infinity();
    const double half_max = 0.5 * DBL_MAX;

    gmk_s13c::MosfetParams p;
    p.kp = 1.2e-3; p.w = 100e-6; p.l = 10e-6; p.vto = 2.0;
    p.lambda = 0.015; p.is_bd = 1e-12; p.n_bd = 1.05;
    p.gamma = 0.4; p.phi = 0.3; p.n_sub = 1.5;

    // 1. Extreme terminal voltages in eval4Term (subtraction overflow & squaring overflow)
    const double extremes[6] = {1e308, -1e308, half_max, -half_max, 0.0, 5.0};
    for (double vD : extremes) {
        for (double vG : extremes) {
            for (double vS : extremes) {
                for (double vB : extremes) {
                    const auto e4 = gmk_s13c::eval4Term(p, vD, vG, vS, vB);
                    if (!isFinite4Term(e4)) return 10;
                }
            }
        }
    }

    // Specific subtraction overflow case: vD - vS = +inf
    {
        const auto e4 = gmk_s13c::eval4Term(p, 1e308, 0.0, -1e308, 0.0);
        if (!isFinite4Term(e4) || !isZero4Term(e4)) return 11;
    }

    // 2. Extreme inputs in pnjlim
    const double vt_list[4] = {0.02585, 1e-308, 1e308, 1.0};
    const double v_list[6] = {1e308, -1e308, half_max, -half_max, 0.0, 1.0};
    for (double vt : vt_list) {
        for (double vnew : v_list) {
            for (double vold : v_list) {
                const double r = gmk_s13c::pnjlim(vnew, vold, vt, 0.7);
                if (!std::isfinite(r)) return 20;
            }
        }
    }
    // Specific overflow check: vnew=1e308, vold=1.0, vt=0.02585
    {
        const double r = gmk_s13c::pnjlim(1e308, 1.0, 0.02585, 0.7);
        if (!std::isfinite(r)) return 21;
    }

    // 3. Extreme kp/w/l overflow/underflow/invalid combinations
    struct BadGeo { double kp, w, l; };
    const BadGeo bad_geos[] = {
        {1.2e-3, 1e308, 1e-308},  // w/l overflow
        {1e308, 10.0, 1.0},       // kp*(w/l) overflow
        {1e-308, 1e-308, 1e308},  // w/l underflow to 0
        {0.0, 100e-6, 10e-6},
        {-1.0, 100e-6, 10e-6},
        {nan, 100e-6, 10e-6},
        {inf, 100e-6, 10e-6},
        {1.2e-3, 0.0, 10e-6},
        {1.2e-3, -1.0, 10e-6},
        {1.2e-3, nan, 10e-6},
        {1.2e-3, inf, 10e-6},
        {1.2e-3, 100e-6, 0.0},
        {1.2e-3, 100e-6, -1.0},
        {1.2e-3, 100e-6, nan},
        {1.2e-3, 100e-6, inf},
    };
    for (const auto& bg : bad_geos) {
        auto pb = p;
        pb.kp = bg.kp; pb.w = bg.w; pb.l = bg.l;
        if (pb.isValid()) return 30;
        if (pb.effectiveBeta() != 0.0) return 31;
        const auto e4 = gmk_s13c::eval4Term(pb, 5.0, 3.5, 0.0, 0.0);
        if (!isFinite4Term(e4) || !isZero4Term(e4)) return 32;
    }

    // 4. Normal physical point still evaluates accurately (saturation > 0)
    {
        auto pn = p;
        pn.n_sub = 0.0;
        const auto e4 = gmk_s13c::eval4Term(pn, 5.0, 3.5, 0.0, 0.0);
        if (!isFinite4Term(e4)) return 40;
        if (!(e4.core.id_ch > 0.0) || !(e4.core.gm > 0.0)) return 41;
    }

    std::puts("OK");
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "test_extreme_guards.cpp")
            out_bin = os.path.join(td, "test_extreme_guards")
            with open(src, "w", encoding="utf-8") as f:
                f.write(harness)
            cmd = [
                "g++", "-std=c++17", "-O1", "-g",
                "-Wall", "-Wextra", "-Werror",
                "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                "-I", HERE, src, "-o", out_bin,
            ]
            cproc = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(cproc.returncode, 0, f"Extreme guard harness compile failed:\n{cproc.stderr}")
            rproc = subprocess.run(
                [out_bin],
                capture_output=True,
                text=True,
                env={**os.environ, "UBSAN_OPTIONS": "print_stacktrace=1:halt_on_error=1"},
            )
            self.assertEqual(
                rproc.returncode, 0,
                f"Extreme guard harness failed (rc={rproc.returncode}):\n{rproc.stdout}\n{rproc.stderr}",
            )

    def test_12_gate2_python_cap_companion_and_extreme_guards(self):
        """W9-T3 Hardening: Python CapCompanion ValueError guards and extreme-double checks."""
        self.assertIsNotNone(self.mod, "mosfet_dk_nodal.py missing")
        m = self.mod
        nan = float("nan")
        inf = float("inf")
        ninf = float("-inf")

        # 1. CapCompanion invalid c
        for bad_c in (nan, inf, ninf, -1.0, -1e-12):
            with self.assertRaises(ValueError, msg=f"CapCompanion should reject c={bad_c}"):
                m.CapCompanion(bad_c, 48000.0, 0, -1)

        # 2. CapCompanion invalid fs
        for bad_fs in (0.0, -1.0, -48000.0, nan, inf, ninf):
            with self.assertRaises(ValueError, msg=f"CapCompanion should reject fs={bad_fs}"):
                m.CapCompanion(1e-9, bad_fs, 0, -1)

        # 3. CapCompanion invalid dt
        for bad_dt in (0.0, -1.0, -1e-6, nan, inf, ninf):
            with self.assertRaises(ValueError, msg=f"CapCompanion should reject dt={bad_dt}"):
                m.CapCompanion(1e-9, 48000.0, 0, -1, dt=bad_dt)

        # 4. CapCompanion C/dt (and K*C) overflow
        with self.assertRaises(ValueError, msg="CapCompanion should reject C=1e308, dt=1e-12 overflow"):
            m.CapCompanion(1e308, 48000.0, 0, -1, dt=1e-12)
        with self.assertRaises(ValueError, msg="CapCompanion should reject C=1e308, fs=1e12 overflow"):
            m.CapCompanion(1e308, 1e12, 0, -1)

        # 5. Valid CapCompanion still works
        cc = m.CapCompanion(1e-9, 48000.0, 0, -1)
        self.assertTrue(math.isfinite(cc.geq) and cc.geq > 0.0)
        cc_dt = m.CapCompanion(1e-9, 48000.0, 0, -1, dt=1e-6)
        self.assertTrue(math.isfinite(cc_dt.geq) and cc_dt.geq > 0.0)

        # 6. Python extreme-double eval_4term, pnjlim, effective_beta
        p = m.MosfetParams(kp=1.2e-3, w=100e-6, l=10e-6, vto=2.0, lambda_=0.015, is_bd=1e-12, n_bd=1.05, gamma=0.4, phi=0.3, n_sub=1.5)
        for vD in (1e308, -1e308, 0.0):
            for vS in (1e308, -1e308, 0.0):
                i4, J4, _ = m.eval_4term(p, vD, 3.5, vS, 0.0)
                self.assertTrue(all(math.isfinite(x) for x in i4), f"eval_4term non-finite i for vD={vD}, vS={vS}: {i4}")
                self.assertTrue(all(math.isfinite(x) for x in J4.ravel()), f"eval_4term non-finite J for vD={vD}, vS={vS}: {J4}")

        self.assertTrue(math.isfinite(m.pnjlim(1e308, 1.0, 0.02585, 0.7)))
        self.assertTrue(math.isfinite(m.pnjlim(1e308, -1e308, 0.02585, 0.7)))

        for kp, w, l in (
            (1.2e-3, 1e308, 1e-308),
            (1e308, 10.0, 1.0),
            (1e-308, 1e-308, 1e308),
        ):
            pb = m.MosfetParams(kp=kp, w=w, l=l)
            self.assertFalse(pb.is_valid())
            self.assertEqual(pb.effective_beta(), 0.0)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
