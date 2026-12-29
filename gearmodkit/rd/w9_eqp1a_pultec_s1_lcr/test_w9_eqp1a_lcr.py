#!/usr/bin/env python3
"""TDD unittest suite for W9-T2 Pultec EQP-1A / EQP-1A3 S1 LCR + ngspice bench."""
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(HERE, "bench_w9_eqp1a_lcr.py")
SOURCES = os.path.join(HERE, "SOURCES.tsv")
LCR = os.path.join(HERE, "lcr_s1.tsv")
FINDINGS = os.path.join(HERE, "FINDINGS.md")

ALLOWED_PROV = {"MEASURED_SCHEMATIC", "MEASURED_DATASHEET", "BOUND", "UNVERIFIED"}
FORBIDDEN_WORDS = ("PLACEHOLDER", "MODEL_NOMINAL", "TBD", "TODO")
FORBIDDEN_PATH_TOKENS = ("/tmp/", "/home/", "/working_dir/", "file://")


def _run_bench(mutate="NONE"):
    cmd = [sys.executable, "-I", BENCH, "--json", "--mutate", mutate]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


class TestW9Eqp1aLcr(unittest.TestCase):
    def test_gate1_sources_and_lcr_schema(self):
        self.assertTrue(os.path.isfile(SOURCES), "SOURCES.tsv missing")
        self.assertTrue(os.path.isfile(LCR), "lcr_s1.tsv missing")

        with open(SOURCES, encoding="utf-8") as f:
            src_lines = [ln.rstrip("\n") for ln in f if ln.strip()]
        self.assertGreaterEqual(len(src_lines), 6)
        src_ids = set()
        for ln in src_lines[1:]:
            cols = ln.split("\t")
            self.assertEqual(len(cols), 8, f"Bad SOURCES col count: {ln}")
            src_ids.add(cols[0])
            self.assertTrue(cols[3].startswith("https://"), f"Non-HTTPS URL: {cols[3]}")

        with open(LCR, encoding="utf-8") as f:
            lcr_lines = [ln.rstrip("\n") for ln in f if ln.strip()]
        self.assertGreaterEqual(len(lcr_lines), 30)
        for ln in lcr_lines[1:]:
            cols = ln.split("\t")
            self.assertEqual(len(cols), 9, f"Bad LCR col count: {ln}")
            prov = cols[6]
            self.assertIn(prov, ALLOWED_PROV, f"Bad provenance tag: {prov}")
            self.assertIn(cols[7], src_ids, f"Unknown source_id: {cols[7]}")
            for fw in FORBIDDEN_WORDS:
                self.assertNotIn(fw, ln, f"Forbidden token {fw} in lcr_s1.tsv: {ln}")

        if os.path.isfile(FINDINGS):
            with open(FINDINGS, encoding="utf-8") as f:
                txt = f.read()
            for tok in FORBIDDEN_PATH_TOKENS:
                self.assertNotIn(tok, txt, f"Forbidden path token {tok} in FINDINGS.md")
            self.assertIn("613a76aa9f7ec861f3ba0d277b7cf5d464b4fc3a", txt)

    def test_gate2_live_ngspice_ac_responses(self):
        data = _run_bench("NONE")
        self.assertEqual(data["mutate"], "NONE")
        m = data["metrics"]

        # Flat bypass-equivalent passive insertion loss & ripple
        self.assertGreaterEqual(m["flat_il_1khz_db"], -23.0)
        self.assertLessEqual(m["flat_il_1khz_db"], -18.0)
        self.assertLess(m["flat_ripple_20_20k_db"], 0.1)

        # LF Boost & Cut at 60 Hz & 100 Hz
        self.assertGreater(m["lf_boost_60hz_db"], 8.0)
        self.assertGreater(m["lf_boost_100hz_db"], 8.0)
        self.assertLess(m["lf_cut_60hz_db"], -10.0)
        self.assertLess(m["lf_cut_100hz_db"], -10.0)

        # Signature Pultec low-end trick at 60 Hz (boost peak + mid-bass dip notch)
        self.assertLess(m["pultec_trick_60hz_dip_db"], -3.0)
        self.assertGreater(m["pultec_trick_60hz_dip_hz"], 80.0)
        self.assertLess(m["pultec_trick_60hz_dip_hz"], 400.0)
        self.assertGreater(m["pultec_trick_60hz_bump_db"], 4.0)

        # HF Boost resonant peak shift across 3k, 8k, 16k + bandwidth Q shift
        self.assertGreater(m["hf_3k_sharp_hz"], 2600.0)
        self.assertLess(m["hf_3k_sharp_hz"], 3500.0)
        self.assertGreater(m["hf_8k_sharp_hz"], 7000.0)
        self.assertLess(m["hf_8k_sharp_hz"], 9200.0)
        self.assertGreater(m["hf_16k_sharp_hz"], 14500.0)
        self.assertLess(m["hf_16k_sharp_hz"], 18500.0)
        self.assertGreater(m["hf_8k_sharp_db"] - m["hf_8k_broad_db"], 5.0)

        # HF Attenuation shelf across 5k, 10k, 20k
        self.assertLess(m["hf_cut_5k_at_5k_db"], -8.0)
        self.assertLess(m["hf_cut_10k_at_10k_db"], -10.0)
        self.assertLess(m["hf_cut_20k_at_20k_db"], -12.0)

    def test_gate3_mutation_kills(self):
        # 1. Open inductor -> 8 kHz resonant peak collapses
        d1 = _run_bench("MUTATE_OPEN_INDUCTOR")
        self.assertLess(d1["metrics"]["hf_8k_sharp_db"], 3.0)

        # 2. Swap LF boost caps (use 100 Hz cap at 20 Hz / 60 Hz) -> 60 Hz boost drops
        base = _run_bench("NONE")["metrics"]
        d2 = _run_bench("MUTATE_SWAP_LF_CAPS")
        self.assertLess(d2["metrics"]["lf_boost_60hz_db"], base["lf_boost_60hz_db"] - 1.5)

        # 3. Short bandwidth pot (broad == sharp) -> sharp-to-broad delta collapses
        d3 = _run_bench("MUTATE_SHORT_BANDWIDTH_POT")
        self.assertLess(abs(d3["metrics"]["hf_8k_sharp_db"] - d3["metrics"]["hf_8k_broad_db"]), 0.5)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
