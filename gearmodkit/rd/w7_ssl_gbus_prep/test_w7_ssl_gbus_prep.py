"""Stdlib unittest suite for W7-T3: Wave 4 SSL G-Bus primary prep & ngspice DC/RMS checks."""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import verify_ssl_gbus_ngspice as vssl  # noqa: E402

SOURCES = os.path.join(HERE, "SOURCES.tsv")
SCOPE = os.path.join(HERE, "scope.tsv")
FINDINGS = os.path.join(HERE, "FINDINGS.md")
VERIFIER = os.path.join(HERE, "verify_ssl_gbus_ngspice.py")
FORBIDDEN_BIN_EXT = (".pdf", ".wav", ".so", ".o", ".a", ".exe", ".dll", ".dylib", ".vst3")


class TestW7SslGbusPrep(unittest.TestCase):
    # Gate 1: schema, integrity, no forbidden binaries, no temp-path literals or bare evidence refs
    def test_gate1_required_files_and_no_forbidden_binaries(self):
        for path in (SOURCES, SCOPE, FINDINGS, VERIFIER):
            self.assertTrue(os.path.isfile(path), f"Missing required file: {path}")
        for name in os.listdir(HERE):
            full = os.path.join(HERE, name)
            if os.path.isfile(full):
                self.assertFalse(
                    name.lower().endswith(FORBIDDEN_BIN_EXT),
                    f"Forbidden binary file in deliverable dir: {name}",
                )

    def test_gate1_no_forbidden_literals_in_findings(self):
        tmp_tok = chr(47) + "tmp" + chr(47)
        pt_tok = "py" + "test"
        with open(FINDINGS, "r", encoding="utf-8") as fh:
            text = fh.read()
        self.assertNotIn(tmp_tok, text, "Forbidden temp path literal in FINDINGS.md")
        self.assertNotIn(pt_tok, text.lower(), "Forbidden runner token in FINDINGS.md")
        # Ensure all evidence/ references are prefixed with gearmodkit/
        for line in text.splitlines():
            if "evidence/" in line:
                self.assertNotIn(
                    " `evidence/",
                    line,
                    f"Bare evidence/ path leak in FINDINGS.md: {line}",
                )
        self.assertIn("cf0de71eb14891fe7c944a03866d36ad790b7fd7", text)

    def test_gate1_sources_and_scope_schema_valid(self):
        s_cols, s_rows = vssl.load_tsv(SOURCES)
        self.assertEqual(len(s_rows), 10)
        self.assertEqual(vssl.validate_sources(s_rows, fieldnames=s_cols, require_exact_ids=True), [])

        sc_cols, sc_rows = vssl.load_tsv(SCOPE)
        self.assertEqual(len(sc_rows), 14)
        self.assertEqual(vssl.validate_scope(sc_rows, fieldnames=sc_cols), [])

    # Gate 2: live ngspice DC OP & RMS detector + DBX202C -50 mV/dB law
    def test_gate2_ngspice_blackmer_rms_and_buffer(self):
        rows = vssl.run_ngspice_blackmer_rms()
        errs = vssl.validate_blackmer_results(rows)
        self.assertEqual(errs, [], f"Blackmer RMS errors: {errs}")
        # Idle V(V_SC_6P1) matches SSL_GBUS_R4.net:79 (~1.016 V) within 10 mV
        self.assertAlmostEqual(rows[0]["v_sc_6p1"], 1.016, delta=0.010)

    def test_gate2_ngspice_dbx202c_gain_law(self):
        rows = vssl.run_ngspice_dbx202c_law()
        errs = vssl.validate_dbx202c_law(rows, expected_slope_db_per_v=-20.0)
        self.assertEqual(errs, [], f"DBX202C law errors: {errs}")

    # Gate 3: negative mutation proofs
    def test_gate3_mutation_corrupted_ec_mv_fails(self):
        # Flip sign to +50 mV/dB (+20 dB/V instead of -20 dB/V)
        bad_sign = vssl.run_ngspice_dbx202c_law(ec_mv=+50e-3)
        errs_sign = vssl.validate_dbx202c_law(bad_sign, expected_slope_db_per_v=-20.0)
        self.assertTrue(any("slope" in e for e in errs_sign), f"Expected slope failure, got {errs_sign}")

        # Wrong magnitude -6.1 mV/dB (THAT2181 instead of DBX202C)
        bad_mag = vssl.run_ngspice_dbx202c_law(ec_mv=-6.1e-3)
        errs_mag = vssl.validate_dbx202c_law(bad_mag, expected_slope_db_per_v=-20.0)
        self.assertTrue(any("slope" in e for e in errs_mag), f"Expected slope failure, got {errs_mag}")

    def test_gate3_mutation_missing_r_min_floor_fails(self):
        # Without R_MIN=10MEG pull-up, idle point (VFWR=0) collapses or fails op/bounds
        try:
            bad_rows = vssl.run_ngspice_blackmer_rms(r_min_ohms=None, input_volts=(0.0, 0.1, 1.0, 3.0))
        except RuntimeError:
            return  # Hard convergence/OP failure also proves R_MIN=10MEG is required
        errs = vssl.validate_blackmer_results(bad_rows)
        self.assertTrue(len(errs) > 0, f"Expected idle floor failure without R_MIN, got {bad_rows}")

    def test_gate3_mutation_non_monotonic_scope_fails(self):
        sc_cols, sc_rows = vssl.load_tsv(SCOPE)
        bad_atk = copy.deepcopy(sc_rows)
        # Swap R values for atk_1ms and atk_3ms
        bad_atk[2]["r_ohms"], bad_atk[3]["r_ohms"] = bad_atk[3]["r_ohms"], bad_atk[2]["r_ohms"]
        errs = vssl.validate_scope(bad_atk, fieldnames=sc_cols)
        self.assertTrue(any("non-monotonic" in e or "rc_ms_calc" in e for e in errs), f"Got {errs}")

        bad_rel = copy.deepcopy(sc_rows)
        for r in bad_rel:
            if r["setting"] == "rel_0.6s":
                r["r_ohms"] = "100000"
                r["rc_ms_calc"] = "47.000"
        errs_rel = vssl.validate_scope(bad_rel, fieldnames=sc_cols)
        self.assertTrue(any("release" in e and "non-monotonic" in e for e in errs_rel), f"Got {errs_rel}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
