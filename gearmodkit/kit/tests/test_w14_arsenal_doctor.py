#!/usr/bin/env python3
"""Wave 14 TDD tests for primary LICENSE audit (LICENSES.tsv / tools.tsv) and doctor --arsenal."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(TESTS_DIR)
TOOLS_DIR = os.path.join(KIT_DIR, "tools")
GMK_PY = os.path.join(TOOLS_DIR, "gmk.py")
TOOLS_TSV = os.path.join(KIT_DIR, "tools.tsv")
LICENSES_TSV = os.path.join(KIT_DIR, "LICENSES.tsv")

if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import admin as gmk_admin

EXPECTED_LICENSES = {
    "tube-models": ("NONE", "no-bundle"),
    "neural-amp-modeler": ("MIT", "allow-ref"),
    "hyperfine": ("Apache-2.0 OR MIT", "oop"),
    "ctrack": ("MIT", "header-ok"),
    "dsp-props": ("BSD-3-Clause", "dep-ok"),
    "ARC-AudioBench": ("NOASSERTION", "no-bundle"),
}

BANNED_TOOLS = (
    "pedalboard", "eigen", "lmfit", "optuna", "auraloss",
    "visqol", "browserbase mcp", "aliasingmeasurement",
    "apify--rag-web-browser", "pcbparts-mcp",
    "sympy", "jafit", "lcapy", "phsi",
)


def _read_tsv(path):
    with open(path, encoding="utf-8") as f:
        lines = [l for l in f.read().splitlines() if l and not l.startswith("#")]
    header = lines[0].split("\t")
    rows = [dict(zip(header, l.split("\t"))) for l in lines[1:]]
    return header, rows


class TestLicensesAndToolsAudit(unittest.TestCase):
    def test_licenses_tsv_exists_and_has_all_six_repos(self):
        self.assertTrue(os.path.isfile(LICENSES_TSV), "LICENSES.tsv must exist")
        header, rows = _read_tsv(LICENSES_TSV)
        for col in ("name", "repo", "upstream_url", "spdx_license", "license_file_url",
                    "bytes", "sha256", "fetch_date", "isolation", "bundle_policy", "notes"):
            self.assertIn(col, header)
        by_name = {r["name"]: r for r in rows}
        for name, (spdx_sub, policy_sub) in EXPECTED_LICENSES.items():
            self.assertIn(name, by_name, f"missing {name} in LICENSES.tsv")
            row = by_name[name]
            self.assertIn(spdx_sub, row["spdx_license"])
            self.assertIn(policy_sub, row["bundle_policy"])
            self.assertNotIn("UNVERIFIED", row["spdx_license"].upper())
            self.assertTrue(row["upstream_url"].startswith("https://github.com/"))

    def test_tools_tsv_schema_and_zero_active_banned_tools(self):
        header, rows = _read_tsv(TOOLS_TSV)
        self.assertEqual(len(header), 11)
        for r in rows:
            self.assertEqual(len(r), 11, f"bad column count on {r.get('name')}")
            nl = r["name"].lower()
            note = " ".join(v for k, v in r.items() if k not in ("name", "state")).lower()
            matched = [b for b in BANNED_TOOLS if b in nl]
            if matched:
                if all(b in gmk_admin.SCOPED_BANNED_TOOLS for b in matched):
                    self.assertIn(r["state"], ("NO", "OPTION"), f"scoped banned tool cannot be {r['state']}: {r['name']}")
                    if r["state"] == "OPTION":
                        for b in matched:
                            self.assertIn(gmk_admin.SCOPED_BANNED_TOOLS[b], note, f"missing tube-ban caveat: {r['name']}")
                else:
                    self.assertEqual(r["state"], "NO", f"banned tool must be NO: {r['name']}")
        names_lower = [r["name"].lower() for r in rows]
        self.assertTrue(any("neural-amp-modeler" in n for n in names_lower))
        self.assertTrue(any("neuralampmodelercore" in n for n in names_lower))

    def test_mutation_scoped_pcbparts_mcp_use_or_missing_caveat_caught(self):
        with tempfile.TemporaryDirectory() as td:
            bad_use = os.path.join(td, "tools_use.tsv")
            with open(bad_use, "w", encoding="utf-8") as f:
                f.write("name\twhat\tstage\turl\tlicense\tinstall_type\tlinux\twin\tstate\tnote\tsrc\n")
                f.write("pcbparts-mcp\tpinout\tS1\thttps://pcbparts.dev\tMIT\tMCP\tx\tx\tUSE\tCẤM dùng cho bóng cổ\tx\n")
            r1 = gmk_admin.audit_arsenal_tables(bad_use, LICENSES_TSV)
            self.assertFalse(r1["ok"])
            self.assertTrue(any("pcbparts-mcp" in h for h in r1["banned_hits"]))

            bad_note = os.path.join(td, "tools_nocaveat.tsv")
            with open(bad_note, "w", encoding="utf-8") as f:
                f.write("name\twhat\tstage\turl\tlicense\tinstall_type\tlinux\twin\tstate\tnote\tsrc\n")
                f.write("pcbparts-mcp\tpinout\tS1\thttps://pcbparts.dev\tMIT\tMCP\tx\tx\tOPTION\tno ban note here\tx\n")
            r2 = gmk_admin.audit_arsenal_tables(bad_note, LICENSES_TSV)
            self.assertFalse(r2["ok"])
            self.assertTrue(any("pcbparts-mcp" in h for h in r2["banned_hits"]))

    def test_audit_arsenal_tables_passes_on_repo_files(self):
        res = gmk_admin.audit_arsenal_tables(TOOLS_TSV, LICENSES_TSV)
        self.assertTrue(res["ok"], f"expected ok, got: {res}")
        self.assertEqual(res["banned_hits"], [])
        self.assertEqual(res["missing_oop_tags"], [])
        self.assertGreaterEqual(res["license_count"], 6)


class TestArsenalMutationsAndMocks(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="gmk_w14_")

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_mutation_banned_tool_injection_caught(self):
        mut_tools = os.path.join(self.td, "tools.tsv")
        with open(TOOLS_TSV, encoding="utf-8") as f:
            data = f.read()
        injected = "pedalboard\tRun VST3\tS4\thttps://github.com/spotify/pedalboard\tGPL-3.0\tpython\tpip\tpip\tUSE\tinjected\ttest\n"
        with open(mut_tools, "w", encoding="utf-8") as f:
            f.write(data + injected)
        res = gmk_admin.audit_arsenal_tables(mut_tools, LICENSES_TSV)
        self.assertFalse(res["ok"])
        self.assertTrue(any("pedalboard" in h.lower() for h in res["banned_hits"]))

    def test_mutation_missing_gplv3_oop_tag_caught(self):
        mut_lic = os.path.join(self.td, "LICENSES.tsv")
        with open(mut_lic, "w", encoding="utf-8") as f:
            f.write(
                "name\trepo\tupstream_url\tspdx_license\tlicense_file_url\tbytes\tsha256\tfetch_date\tisolation\tbundle_policy\tnotes\n"
                "badgpl\torg/badgpl\thttps://github.com/org/badgpl\tGPL-3.0-only\thttps://github.com/org/badgpl/blob/main/LICENSE\t100\tabcd\t2026-12-30\tstatic-link\tno-bundle\ttest\n"
            )
        res = gmk_admin.audit_arsenal_tables(TOOLS_TSV, mut_lic)
        self.assertFalse(res["ok"])
        self.assertTrue(any("badgpl" in h for h in res["missing_oop_tags"]))

    def test_banned_arsenal_tools_has_all_14_entries(self):
        expected_14 = (
            "pedalboard", "Eigen", "lmfit", "optuna", "auraloss",
            "visqol", "Browserbase MCP", "aliasingMeasurement",
            "apify--rag-web-browser", "pcbparts-mcp",
            "SymPy", "jafit", "lcapy", "PHSI",
        )
        self.assertEqual(len(gmk_admin.BANNED_ARSENAL_TOOLS), 14)
        self.assertEqual(set(gmk_admin.BANNED_ARSENAL_TOOLS), set(expected_14))

    def test_mutation_banned_aliasing_and_browserbase_ok_caught(self):
        for tool_name, url in (
            ("aliasingMeasurement", "https://github.com/example/aliasingMeasurement"),
            ("Browserbase MCP", "https://github.com/browserbase/mcp-server-browserbase"),
        ):
            with self.subTest(tool=tool_name):
                mut_tools = os.path.join(self.td, f"tools_{tool_name.replace(' ', '_')}.tsv")
                with open(TOOLS_TSV, encoding="utf-8") as f:
                    data = f.read()
                injected = f"{tool_name}\tProhibited\tS4\t{url}\tMIT\tcli\tmanual\tmanual\tOK\tinjected\ttest\n"
                with open(mut_tools, "w", encoding="utf-8") as f:
                    f.write(data + injected)
                res = gmk_admin.audit_arsenal_tables(mut_tools, LICENSES_TSV)
                self.assertFalse(res["ok"], f"expected failure for {tool_name}")
                self.assertTrue(any(tool_name.lower() in h.lower() for h in res["banned_hits"]))

    def test_dawdreamer_uses_find_spec_without_import(self):
        with mock.patch("importlib.util.find_spec", return_value=None) as m_spec:
            self.assertFalse(gmk_admin.detect_dawdreamer())
            m_spec.assert_called_once_with("dawdreamer")
        with mock.patch("importlib.util.find_spec", return_value=object()) as m_spec:
            self.assertTrue(gmk_admin.detect_dawdreamer())
            m_spec.assert_called_once_with("dawdreamer")

    def test_vtspicer_nodejs_detection(self):
        fake_vt = os.path.join(self.td, "vtspicer")
        os.makedirs(os.path.join(fake_vt, "lib"))
        with open(os.path.join(fake_vt, "lib", "tube.js"), "w", encoding="utf-8") as f:
            f.write("// stub\n")
        with mock.patch.dict(os.environ, {"VTSPICER_DIR": fake_vt}):
            ok_no_node, _ = gmk_admin.detect_vtspicer(node_exe=None)
            self.assertFalse(ok_no_node)
            ok_with_node, path_found = gmk_admin.detect_vtspicer(node_exe="/usr/bin/node")
            self.assertTrue(ok_with_node)
            self.assertEqual(path_found, fake_vt)


class TestDoctorArsenalCLI(unittest.TestCase):
    def test_doctor_arsenal_reports_audit_and_oop_tags(self):
        r = subprocess.run(
            [sys.executable, "-I", GMK_PY, "doctor", "--arsenal"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = r.stdout
        self.assertIn("arsenal audit: OK", out)
        self.assertIn("hph (MIT) (oop)", out)
        self.assertNotIn("aliasingMeasurement", out)
        for line in out.splitlines():
            if any(tag in line for tag in ("GPL", "AGPL")) and ":" in line:
                self.assertIn("(oop)", line, f"missing (oop) on GPL/AGPL line: {line}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
