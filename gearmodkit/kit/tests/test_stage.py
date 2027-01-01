"""Unit tests for gmk.stage (S0-S2 stage gate evaluation and CLI)."""

import contextlib, io, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import core, stage


def _write_mf(root: Path, rows: str = "") -> Path:
    mf = root / "sources" / "manifest.tsv"
    mf.parent.mkdir(parents=True, exist_ok=True)
    mf.write_text("# id\tkind\ttarget\tdate\tsha256\tpage\tnote\n" + rows, encoding="utf-8")
    return mf


def _ledger(
    gate_extra="",
    goal="- Tham chiếu: manual\n- Sound brief: warm clean preamp\n",
    soul="| Stage | Role |\n|---|---|\n| Q1 | input |\n",
    net_rows="",
    gap_map="## Gap map\n| Item | Gap |\n|---|---|\n| R1 | ok |\n",
    gap_exact="",
    blocks="",
):
    parts = ["# DECISIONS\n", "## Gate\n- schematic: docs/schem.pdf\n" + gate_extra]
    for h, b in (("## Đích và cách đo\n", goal), ("## Bản đồ linh hồn\n", soul)):
        if b is not None:
            parts.append(h + b)
    if net_rows:
        parts.append("## Netlist (nguồn duy nhất)\n| Name | File | SHA | Note |\n|---|---|---|---|\n" + net_rows)
    for sec in (gap_map, gap_exact, blocks):
        if sec:
            parts.append(sec)
    return "\n\n".join(parts) + "\n"


def _net(root: Path, rel="netlist/TEST_R1.net", content="* net\nR1 IN 0 10k\n.end\n"):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return core.sha(str(p), 8)


def _proc(rc=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(args=["audit_netlist.py"], returncode=rc, stdout=stdout, stderr=stderr)


class TestStageHelpers(unittest.TestCase):
    def test_section_prefix_and_exact(self):
        t = "## Gap map\n| A | B |\n|---|---|\n| 1 | 2 |\n\n## Gap (R1)\n| X | Y |\n|---|---|\n| 3 | 4 |\n"
        self.assertIn("1 | 2", stage._section_prefix(t, "Gap map"))
        self.assertIn("3 | 4", stage._section_prefix(t, "Gap", exact=True))
        self.assertIsNone(stage._section_prefix("## Gap map\n| A | B |\n", "Gap", exact=True))
        self.assertIsNone(stage._section_prefix(t, "Missing"))

    def test_table_data_rows(self):
        rows = stage._table_data_rows("| Col1 | Col2 |\n|---|:---:|\n| a | b |\n| c | d |\n")
        self.assertEqual([r[1] for r in rows], [["a", "b"], ["c", "d"]])
        self.assertEqual(stage._table_data_rows("| H |\n|---|\n"), [])
        self.assertEqual(stage._table_data_rows(None), [])

    def test_strip_holes_preserves_code_span_and_links(self):
        out = stage._strip_holes("err `<0.08 dB` => PASS <https://example.com> THD<0.1% todo <fill me>")
        for keep in ("`<0.08 dB`", "=> PASS", "<https://example.com>", "THD<0.1%"):
            self.assertIn(keep, out)
        self.assertNotIn("<fill me>", out)

    def test_holes_ignores_fences_links_and_code_but_catches_backticked_placeholders(self):
        txt = (
            "```spice\n* comment <node> <ignored>\n```\n"
            "See <https://example.com/doc> and <mailto:a@b.com>\n"
            "Inline code `SWITCH MID=<node>` and THD<0.1% Zin>10k\n"
            "Real placeholder `<5 dòng>` and `<điền sau>`\n"
        )
        found = stage._holes(txt)
        for absent in ("<node>", "<ignored>", "<https://example.com/doc>", "<mailto:a@b.com>"):
            self.assertNotIn(absent, found)
        self.assertIn("<5 dòng>", found)
        self.assertIn("<điền sau>", found)

    def test_is_ear_mod_diff_variants(self):
        self.assertTrue(stage._is_ear_mod_diff(["# gmk ear | A pre.wav | B post.wav"]))
        self.assertFalse(stage._is_ear_mod_diff(["# gmk ear | A post.wav | B target.wav"]))
        self.assertFalse(stage._is_ear_mod_diff(["# gmk ear | A ref_hw.wav | B post.wav"]))
        self.assertFalse(stage._is_ear_mod_diff(["# gmk ear | A same.wav | B same.wav"]))
        self.assertFalse(stage._is_ear_mod_diff(["no header here"]))
        self.assertFalse(stage._is_ear_mod_diff(["1", "2", "3", "4", "5", "# gmk ear | A pre.wav | B post.wav"]))
        for tok in ("target", "ref", "reference", "spec", "manual", "capture", "hw", "real", "bench", "meas", "measured", "truth", "golden", "oracle"):
            self.assertFalse(stage._is_ear_mod_diff([f"# gmk ear | A post.wav | B {tok}_01.wav"]))


class TestCheckModels(unittest.TestCase):
    def test_missing_lib_file(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(stage._check_models(td, {"lib": ["spice/missing.lib"]}, {}, {}), ["lib spice/missing.lib missing"])

    def test_untagged_and_unknown_src_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "spice").mkdir()
            (root / "spice" / "models.lib").write_text(
                ".model D_UNTAGGED D (IS=1e-14)\n* gmk: VERIFIED src=UNKNOWN_ID\n.model D_BADSRC D (IS=1e-14)\n",
                encoding="utf-8",
            )
            issues = stage._check_models(str(root), {"lib": ["spice/models.lib"]}, {"S1": {"kind": "file", "page": "p.3"}}, {})
            self.assertTrue(any("D_UNTAGGED" in i and "missing `* gmk: STATUS src=<id>`" in i for i in issues))
            self.assertTrue(any("D_BADSRC" in i and "not in manifest" in i for i in issues))

    def test_verified_requires_opened_kind_and_page(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "spice").mkdir()
            (root / "spice" / "models.lib").write_text(
                "* gmk: VERIFIED src=WEB1\n.model D_WEB D (IS=1e-14)\n"
                "* gmk: VERIFIED src=NOPAGE\n.model D_NOPAGE D (IS=1e-14)\n"
                "* gmk: VERIFIED src=GOOD\n.model D_GOOD D (IS=1e-14)\n",
                encoding="utf-8",
            )
            mf = {"WEB1": {"kind": "web", "page": "p.1"}, "NOPAGE": {"kind": "file", "page": ""}, "GOOD": {"kind": "file", "page": "p.2"}}
            issues = stage._check_models(str(root), {"lib": ["spice/models.lib"]}, mf, {})
            self.assertTrue(any("D_WEB" in i and "kind=file or drawing" in i for i in issues))
            self.assertTrue(any("D_NOPAGE" in i and "page/coord" in i for i in issues))
            self.assertFalse(any("D_GOOD" in i for i in issues))


class TestStageEvaluation(unittest.TestCase):
    def test_missing_ledger_returns_fail_s0(self):
        with tempfile.TemporaryDirectory() as td:
            res = stage.evaluate_stages(td)
            self.assertFalse(res["ok"])
            self.assertEqual(res["current"], "S0")
            self.assertIsNone(res["decisions"])
            self.assertTrue(all(not res["stages"][k]["pass"] for k in ("S0", "S1", "S2")))

    def test_s0_missing_fields_and_holes(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "DECISIONS.md").write_text(_ledger(goal="- Tham chiếu: `<5 dòng>`\n", soul="| H |\n|---|\n"), encoding="utf-8")
            res = stage.evaluate_stages(td, schematic=False)
            issues = "\n".join(res["stages"]["S0"]["issues"])
            self.assertEqual(res["current"], "S0")
            for n in ("ô chưa điền", "thiếu Sound brief", "chưa có dòng dữ liệu", "sources/manifest.tsv missing"):
                self.assertIn(n, issues)

    def test_s0_pass_and_s1_audit_netlist_mocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_mf(root)
            nsha = _net(root)
            (root / "DECISIONS.md").write_text(_ledger(net_rows=f"| R1 | netlist/TEST_R1.net | {nsha} | golden |\n"), encoding="utf-8")
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(1, stdout="FAIL floating node N1\n")):
                rf = stage.evaluate_stages(td, schematic=False)
            self.assertTrue(rf["stages"]["S0"]["pass"])
            self.assertFalse(rf["stages"]["S1"]["pass"])
            self.assertEqual(rf["current"], "S1")
            self.assertTrue(any("audit_netlist FAIL: floating node N1" in i for i in rf["stages"]["S1"]["issues"]))
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(1, stderr="boom line\n")):
                re_ = stage.evaluate_stages(td, schematic=False)
            self.assertTrue(any("audit_netlist FAIL: boom line" in i for i in re_["stages"]["S1"]["issues"]))
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(0)):
                rp = stage.evaluate_stages(td, schematic=False)
            self.assertTrue(rp["stages"]["S1"]["pass"])
            self.assertEqual(rp["current"], "S2")

    def test_s1_sha_mismatch_and_gap_holes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_mf(root)
            _net(root)
            (root / "DECISIONS.md").write_text(
                _ledger(
                    net_rows="| R1 | netlist/TEST_R1.net | deadbeef | golden |\n",
                    gap_map="## Gap map\n| Item | Gap |\n|---|---|\n| R1 | <todo> |\n",
                    gap_exact="## Gap\n| Id | Note |\n|---|---|\n| G1 | `<fill>` |\n",
                ),
                encoding="utf-8",
            )
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(0)):
                issues = "\n".join(stage.evaluate_stages(td, schematic=False)["stages"]["S1"]["issues"])
            for n in ("netlist sha", "`## Gap map` còn ô chưa điền", "`## Gap` còn ô chưa điền"):
                self.assertIn(n, issues)

    def test_resolve_net_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            nsha = _net(Path(td), "netlist/ONLY.net")
            self.assertEqual(stage._resolve_net(td, {}, [{"file": "", "sha": nsha}]), os.path.join("netlist", "ONLY.net"))
            self.assertEqual(stage._resolve_net(td, {"netlist": ["a.net"]}, [{"file": "b.net", "sha": nsha}]), "a.net")

    def test_s2_mutant_kill_ear_sua_target_fails_and_mod_diff_passes(self):
        """MANDATORY MUTANT KILL for stage.py:260-262 (_eval_s2)."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_mf(root)
            nsha = _net(root)
            ear = root / "evidence" / "ear_check.txt"
            ear.parent.mkdir()
            (root / "DECISIONS.md").write_text(
                _ledger(net_rows=f"| R1 | netlist/TEST_R1.net | {nsha} | golden |\n", blocks="## Block\n### B1 tuning\nEvidence: evidence/ear_check.txt\n"),
                encoding="utf-8",
            )
            # Target token + `=> SỬA` MUST FAIL S2.
            ear.write_text(f"# gmk ear | A post.wav | B target.wav\n# netlist sha256 {nsha}\n=> SỬA\n", encoding="utf-8")
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(0)):
                rf = stage.evaluate_stages(td, schematic=False)
            self.assertTrue(rf["stages"]["S1"]["pass"])
            self.assertFalse(rf["stages"]["S2"]["pass"])
            self.assertTrue(any("=> SỬA" in i for i in rf["stages"]["S2"]["issues"]))
            # Pre vs post without target token + `=> SỬA` MUST PASS S2.
            ear.write_text(f"# gmk ear | A pre.wav | B post.wav\n# netlist sha256 {nsha}\n=> SỬA\n", encoding="utf-8")
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(0)):
                rp = stage.evaluate_stages(td, schematic=False)
            self.assertTrue(rp["stages"]["S2"]["pass"])
            self.assertEqual(rp["current"], "S3+")
            # Target token + `=> SỬA` allowed only when a valid ACCEPT line matches the file hash.
            ear.write_text(f"# gmk ear | A post.wav | B target.wav\n# netlist sha256 {nsha}\n=> SỬA\n", encoding="utf-8")
            ear_sha = core.sha(str(ear), 8)
            (root / "DECISIONS.md").write_text(
                _ledger(
                    net_rows=f"| R1 | netlist/TEST_R1.net | {nsha} | golden |\n",
                    blocks=f"## Block\n### B1 tuning\nEvidence: evidence/ear_check.txt\nACCEPT evidence/ear_check.txt sha256={ear_sha}: accepted known target difference\n",
                ),
                encoding="utf-8",
            )
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(0)):
                self.assertTrue(stage.evaluate_stages(td, schematic=False)["stages"]["S2"]["pass"])

    def test_s2_ear_sua_rejects_prose_fence_and_heading_accept_bypasses(self):
        """A7.5: prose, fenced ACCEPT, or GAP/FAIL/ACCEPT headings must not bypass => SỬA."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_mf(root)
            nsha = _net(root)
            ear = root / "evidence" / "ear_test.txt"
            ear.parent.mkdir()
            ear.write_text(f"# gmk ear | A post.wav | B target.wav\n# netlist sha256 {nsha}\n=> SỬA\n", encoding="utf-8")
            ear_sha = core.sha(str(ear), 8)
            valid_acc = f"ACCEPT evidence/ear_test.txt sha256={ear_sha}: accepted known hardware mismatch"

            bypass_blocks = {
                "prose_not_accept": "## Block\n### B1 tuning\nEvidence: evidence/ear_test.txt\ndo not ACCEPT this yet\n",
                "fenced_accept": f"## Block\n### B1 tuning\nEvidence: evidence/ear_test.txt\n```\n{valid_acc}\n```\n",
                "heading_gap": "## Block\n### B1 GAP check\nEvidence: evidence/ear_test.txt\n",
                "heading_fail": "## Block\n### B1 FAIL check\nEvidence: evidence/ear_test.txt\n",
                "heading_accept": "## Block\n### B1 ACCEPT gap\nEvidence: evidence/ear_test.txt\n",
            }
            for label, blk in bypass_blocks.items():
                with self.subTest(case=label):
                    (root / "DECISIONS.md").write_text(
                        _ledger(net_rows=f"| R1 | netlist/TEST_R1.net | {nsha} | golden |\n", blocks=blk),
                        encoding="utf-8",
                    )
                    with mock.patch.object(stage.subprocess, "run", return_value=_proc(0)):
                        res = stage.evaluate_stages(td, schematic=False)
                    self.assertFalse(res["stages"]["S2"]["pass"], f"{label} unexpectedly passed S2")
                    self.assertTrue(any("=> SỬA" in i for i in res["stages"]["S2"]["issues"]))

            # Valid ACCEPT outside code fences with matching sha256 and >=15 char reason MUST PASS.
            (root / "DECISIONS.md").write_text(
                _ledger(
                    net_rows=f"| R1 | netlist/TEST_R1.net | {nsha} | golden |\n",
                    blocks=f"## Block\n### B1 tuning\nEvidence: evidence/ear_test.txt\n{valid_acc}\n",
                ),
                encoding="utf-8",
            )
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(0)):
                self.assertTrue(stage.evaluate_stages(td, schematic=False)["stages"]["S2"]["pass"])

    def test_s2_mod_none_and_evidence_errors(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_mf(root)
            nsha = _net(root)
            (root / "DECISIONS.md").write_text(
                _ledger(gate_extra="- mod: none\n", net_rows=f"| R1 | netlist/TEST_R1.net | {nsha} | golden |\n"),
                encoding="utf-8",
            )
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(0)):
                res = stage.evaluate_stages(td, schematic=False)
            self.assertTrue(res["stages"]["S2"]["pass"])
            self.assertEqual(res["current"], "S3+")
            ev = root / "evidence"
            ev.mkdir()
            (ev / "bad.txt").write_text("# netlist sha256 00000000\nok\n", encoding="utf-8")
            (root / "DECISIONS.md").write_text(
                _ledger(net_rows=f"| R1 | netlist/TEST_R1.net | {nsha} | golden |\n", blocks="## Block\n### B1\nevidence/missing.txt evidence/bad.txt evidence/clip.wav\n"),
                encoding="utf-8",
            )
            with mock.patch.object(stage.subprocess, "run", return_value=_proc(0)):
                issues = "\n".join(stage.evaluate_stages(td, schematic=False)["stages"]["S2"]["issues"])
            self.assertIn("file bằng chứng thiếu: evidence/missing.txt", issues)
            self.assertIn("netlist sha 00000000", issues)

    def test_next_dsp_progression_s3_to_s5(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            nsha = _net(root)
            (root / "DECISIONS.md").write_text(_ledger(net_rows=f"| R1 | netlist/TEST_R1.net | {nsha} | golden |\n"), encoding="utf-8")
            rows = [{"name": "R1", "file": "netlist/TEST_R1.net", "sha": nsha}]
            ev = root / "evidence"
            ev.mkdir()
            self.assertTrue(stage._next_dsp(td, rows).startswith("S3:"))
            (ev / "audit_diff.txt").write_text(f"# {nsha}\n=> PASS audit-diff\n", encoding="utf-8")
            (ev / "verify_cpp.txt").write_text(f"# {nsha}\noracle ngspice ok\n", encoding="utf-8")
            (ev / "os_pick.txt").write_text(f"# {nsha}\n=> os-pick: use 4\n", encoding="utf-8")
            hdr = root / "dsp" / "source" / "test_dk.h"
            hdr.parent.mkdir(parents=True)
            hdr.write_text(f"// {nsha}\n", encoding="utf-8")
            self.assertTrue(stage._next_dsp(td, rows).startswith("S4:"))
            (ev / "cpu.txt").write_text("cpu ok\n", encoding="utf-8")
            (ev / "audit4b.txt").write_text(f"# {nsha}\n, 1000 Hz @ -10 dBu, Oracle\n, 5000 Hz @ -10 dBu, Oracle\n", encoding="utf-8")
            (ev / "wrapper.txt").write_text("wrapper ok\n", encoding="utf-8")
            (ev / "pluginval.txt").write_text("SUCCESS\n", encoding="utf-8")
            self.assertTrue(stage._next_dsp(td, rows).startswith("S5:"))


class TestCmdStageCli(unittest.TestCase):
    def _cli(self, args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            with self.assertRaises(SystemExit) as cm:
                stage.cmd_stage(args)
        return cm.exception.code, buf.getvalue()

    def test_bad_args_and_missing_opt_value(self):
        self.assertIsInstance(self._cli(["bogus"])[0], str)
        self.assertIsInstance(self._cli(["--root"])[0], str)

    def test_missing_ledger_cli_and_json(self):
        with tempfile.TemporaryDirectory() as td:
            rc, out = self._cli(["--root", td])
            self.assertEqual(rc, 1)
            self.assertIn("=> FAIL", out)
            rc_j, out_j = self._cli(["--root", td, "--json"])
            self.assertEqual(rc_j, 1)
            self.assertFalse(json.loads(out_j)["ok"])

    def test_status_check_next_and_json_cli(self):
        fake = {
            "ok": True, "version": stage.VERSION, "decisions": "DECISIONS.md",
            "netlist": {"name": "R1", "file": "netlist/TEST_R1.net", "sha": "abcd1234"},
            "stages": {
                "S0": {"pass": True, "issues": [], "notes": []},
                "S1": {"pass": False, "issues": ["missing op-compare"], "notes": []},
                "S2": {"pass": False, "issues": ["S1 chưa đạt"]},
            },
            "current": "S1", "next": "do S1",
        }
        with mock.patch.object(stage, "evaluate_stages", return_value=fake):
            rc_s, out_s = self._cli(["--root", "."])
            self.assertEqual(rc_s, 0)
            self.assertIn("current     S1", out_s)
            rc_n, out_n = self._cli(["next", "--root", "."])
            self.assertEqual(rc_n, 0)
            self.assertIn("next        do S1", out_n)
            rc_c0, out_c0 = self._cli(["check", "S0", "--root", ".", "--json"])
            self.assertEqual(rc_c0, 0)
            self.assertTrue(json.loads(out_c0)["pass"])
            rc_c1, out_c1 = self._cli(["check", "S1", "--root", "."])
            self.assertEqual(rc_c1, 1)
            self.assertIn("=> FAIL", out_c1)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
