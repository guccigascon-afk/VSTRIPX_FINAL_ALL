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


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
