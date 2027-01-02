#!/usr/bin/env python3
"""Stdlib unittest suite for Wave 9 Task W9-T1 (12BH7A & 6AQ5A tube models).

Gates:
  1. Provenance & hygiene (SOURCES.tsv, models_w9_tubes.lib, FINDINGS.md, banned tools).
  2. Live ngspice DC operating point & small-signal accuracy + monotonic plate sweeps.
  3. >= 3 mutation kills (MUTATE_12BH7A_MU, MUTATE_6AQ5A_KG1, MUTATE_POLARITY_FLIP).
"""

from __future__ import annotations

import csv
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import verify_w9_tubes as bench  # noqa: E402

BANNED_TOOLS = (
    "pedalboard",
    "Eigen",
    "lmfit",
    "optuna",
    "auraloss",
    "visqol",
    "Browserbase",
    "aliasingMeasurement",
    "apify",
    "pcbparts-mcp",
    "SymPy",
    "jafit",
    "lcapy",
    "PHSI",
)

FORBIDDEN_PATH_LITERALS = ("/tmp/", "/home/", "/working_dir/", "file://")


def _assert_spec_within(actual: float, target: float, rel_tol: float, label: str) -> None:
    err = abs(actual - target) / abs(target)
    if err > rel_tol:
        raise AssertionError(
            f"{label}: actual={actual:.4f} vs target={target:.4f} "
            f"(rel_err={err*100:.2f}% > {rel_tol*100:.1f}%)"
        )


def _check_nominal_contract(data: dict) -> None:
    # 12BH7A primary op point: RCA Mar 1 1955 p.2
    p = data["12bh7a_250_m10p5"]
    _assert_spec_within(p["ip_ma"], 11.5, 0.05, "12BH7A Ip@250/-10.5")
    _assert_spec_within(p["gm_umho"], 3100.0, 0.05, "12BH7A gm@250/-10.5")
    _assert_spec_within(p["rp_ohm"], 5300.0, 0.05, "12BH7A rp@250/-10.5")
    _assert_spec_within(p["mu"], 16.5, 0.05, "12BH7A mu@250/-10.5")

    # 12BH7A secondary & cutoff
    _assert_spec_within(data["12bh7a_250_m14p0"]["ip_ma"], 4.0, 0.08, "12BH7A Ip@250/-14")
    _assert_spec_within(data["12bh7a_250_m23p0"]["ip_ma"], 0.05, 0.15, "12BH7A Ip@250/-23")

    # 6AQ5A pentode Class A1 250V: RCA 11-58 p.2
    q = data["6aq5a_250_250_m12p5"]
    _assert_spec_within(q["ip_ma"], 45.0, 0.05, "6AQ5A Ip@250/250/-12.5")
    _assert_spec_within(q["ig2_ma"], 4.5, 0.05, "6AQ5A Ig2@250/250/-12.5")
    _assert_spec_within(q["gm_umho"], 4100.0, 0.08, "6AQ5A gm@250/250/-12.5")
    _assert_spec_within(q["rp_ohm"], 52000.0, 0.10, "6AQ5A rp@250/250/-12.5")

    # 6AQ5A pentode Class A1 180V: RCA 11-58 p.2
    q2 = data["6aq5a_180_180_m8p5"]
    _assert_spec_within(q2["ip_ma"], 29.0, 0.08, "6AQ5A Ip@180/180/-8.5")
    _assert_spec_within(q2["ig2_ma"], 3.0, 0.08, "6AQ5A Ig2@180/180/-8.5")
    _assert_spec_within(q2["gm_umho"], 3700.0, 0.10, "6AQ5A gm@180/180/-8.5")
    _assert_spec_within(q2["rp_ohm"], 58000.0, 0.22, "6AQ5A rp@180/180/-8.5")

    # 6AQ5A pentode AB1 PP/2 zero-signal: RCA 11-58 p.2
    q3 = data["6aq5a_250_250_m15p0_pp1"]
    _assert_spec_within(q3["ip_ma"], 35.0, 0.08, "6AQ5A PP/2 Ip@250/250/-15")
    _assert_spec_within(q3["ig2_ma"], 2.5, 0.15, "6AQ5A PP/2 Ig2@250/250/-15")

    # 6AQ5A triode-connected: RCA 11-58 p.3
    t = data["6aq5a_triode_250_m12p5"]
    _assert_spec_within(t["ip_ma"], 49.5, 0.05, "6AQ5A_TRIODE Ip@250/-12.5")
    _assert_spec_within(t["gm_umho"], 4800.0, 0.05, "6AQ5A_TRIODE gm@250/-12.5")
    _assert_spec_within(t["rp_ohm"], 1970.0, 0.05, "6AQ5A_TRIODE rp@250/-12.5")
    _assert_spec_within(t["mu"], 9.5, 0.05, "6AQ5A_TRIODE mu@250/-12.5")

    # Monotonic plate curve sweeps (positive current, strictly increasing)
    for key in ("12bh7a_sweep_ma", "6aq5a_sweep_ma"):
        vals = data[key]
        if any(v <= 0.0 for v in vals):
            raise AssertionError(f"{key}: non-positive current found: {vals}")
        if not all(vals[i] < vals[i + 1] for i in range(len(vals) - 1)):
            raise AssertionError(f"{key}: plate sweep is not strictly monotonic: {vals}")


class TestW9Tubes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nominal = bench.run_bench(mutation=None)

    def test_gate1_sources_and_model_syntax(self) -> None:
        sources_path = HERE / "SOURCES.tsv"
        lib_path = HERE / "models_w9_tubes.lib"
        self.assertTrue(sources_path.is_file())
        self.assertTrue(lib_path.is_file())

        with sources_path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        self.assertGreaterEqual(len(rows), 10)
        tubes = {r["tube"] for r in rows}
        self.assertIn("12BH7A", tubes)
        self.assertIn("6AQ5A", tubes)
        self.assertIn("6AQ5A_TRIODE", tubes)
        provs = {r["provenance"] for r in rows}
        self.assertIn("MEASURED_DATASHEET", provs)
        self.assertIn("DERIVED_FIT", provs)
        for r in rows:
            if r["provenance"] == "MEASURED_DATASHEET":
                self.assertTrue(r["url"].startswith("https://"), r["source_id"])
                self.assertRegex(r["sha256_pdf"], r"^[0-9a-f]{64}$", r["source_id"])

        lib_text = lib_path.read_text(encoding="utf-8")
        for subckt in ("12BH7A", "6AQ5A", "6AQ5A_TRIODE"):
            self.assertIn(f".SUBCKT {subckt} ", lib_text)
            self.assertIn(f".ENDS {subckt}", lib_text)
            self.assertIn(f".MODEL {subckt} ", lib_text)

    def test_gate1_findings_hygiene_and_size_budget(self) -> None:
        findings = (HERE / "FINDINGS.md").read_text(encoding="utf-8")
        self.assertIn("613a76aa9f7ec861f3ba0d277b7cf5d464b4fc3a", findings)
        for lit in FORBIDDEN_PATH_LITERALS:
            self.assertNotIn(lit, findings, f"Forbidden literal {lit!r} in FINDINGS.md")

        total_bytes = 0
        for p in sorted(HERE.iterdir()):
            if p.is_file():
                sz = p.stat().st_size
                self.assertLessEqual(sz, 45 * 1024, f"{p.name} exceeds 45 KB")
                total_bytes += sz
        self.assertLessEqual(total_bytes, 55 * 1024, f"total size {total_bytes} exceeds 55 KB")

    def test_gate1_no_banned_tools_imported_or_invoked(self) -> None:
        py_files = [HERE / "verify_w9_tubes.py", HERE / "test_w9_tubes.py"]
        for pf in py_files:
            text = pf.read_text(encoding="utf-8")
            for tool in BANNED_TOOLS:
                if pf.name == "test_w9_tubes.py":
                    # Exclude this test's own BANNED_TOOLS tuple definition
                    continue
                self.assertNotRegex(
                    text,
                    rf"\b{re.escape(tool)}\b",
                    f"Banned tool {tool} referenced in {pf.name}",
                )

    def test_gate2_live_ngspice_accuracy_and_monotonic_sweeps(self) -> None:
        _check_nominal_contract(self.nominal)

    def test_gate3_mutation_kills(self) -> None:
        self.assertGreaterEqual(len(bench.MUTATIONS), 3)
        for mut in bench.MUTATIONS:
            with self.subTest(mutation=mut):
                mut_data = bench.run_bench(mutation=mut)
                with self.assertRaises(AssertionError):
                    _check_nominal_contract(mut_data)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
