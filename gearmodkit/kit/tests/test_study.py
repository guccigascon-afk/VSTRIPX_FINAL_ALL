"""Unit tests for gmk.study (pure stdlib unittest, no bare open(), no network)."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import study


def _make_case_study_md(unfilled=(), missing=(), with_filter_noise=False):
    blocks = []
    headers = {
        "0": "## 0. Metadata",
        "S0": "## S0 — Recon",
        "S1": "## S1 — Netlist",
        "S2": "## S2 — Spice",
        "S3": "## S3 — DK",
        "S4": "## S4 — Bridge",
        "S5": "## S5 — Audit",
        "Tổng kết": "## Tổng kết",
    }
    for key in study.ALL_SECTIONS:
        if key in missing:
            continue
        if key in unfilled:
            body = f"- Suýt sót / Ma sát kit: <todo {key}>\n"
        elif key == "S2":
            body = (
                "- Suýt sót / Ma sát kit: cache hit fast\n"
                "- Tự tin (1–5): 5\n"
                + (
                    "- Suýt sót / Ma sát kit: <should-be-filtered>\n"
                    "- Phản hồi người test: điều gì khó nhất ở bộ kit?\n"
                    if with_filter_noise else ""
                )
            )
        elif key == "Tổng kết":
            body = (
                "- Top 3 điểm mạnh: stdlib only, fast\n"
                "- Phản hồi người test: mượt mà\n"
            )
        else:
            body = f"- Completed {key}\n"
        blocks.append(f"{headers[key]}\n{body}")
    return "\n".join(blocks)


def _write_telemetry(root, lines):
    ev_dir = root / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    raw = []
    for item in lines:
        raw.append(item if isinstance(item, str) else json.dumps(item))
    (ev_dir / "telemetry.jsonl").write_text("\n".join(raw) + "\n", encoding="utf-8")


class TestInspectCaseStudyAndTelemetry(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_inspect_case_study_missing_and_docs_fallback(self):
        res = study.inspect_case_study(str(self.root))
        self.assertFalse(res["exists"])
        self.assertEqual(res["sections"], {})

        # Fallback to docs/CASE_STUDY.md when root CASE_STUDY.md absent
        docs_dir = self.root / "docs"
        docs_dir.mkdir()
        (docs_dir / "CASE_STUDY.md").write_text(
            _make_case_study_md(unfilled=("S1",), missing=("S5",)),
            encoding="utf-8",
        )
        res2 = study.inspect_case_study(str(self.root))
        self.assertTrue(res2["exists"])
        self.assertEqual(Path(res2["path"]), docs_dir / "CASE_STUDY.md")
        self.assertTrue(res2["sections"]["0"]["filled"])
        self.assertTrue(res2["sections"]["S0"]["filled"])
        self.assertTrue(res2["sections"]["S1"]["present"])
        self.assertFalse(res2["sections"]["S1"]["filled"])
        self.assertEqual(res2["sections"]["S1"]["holes"], 1)
        self.assertFalse(res2["sections"]["S5"]["present"])
        self.assertFalse(res2["sections"]["S5"]["filled"])
        self.assertTrue(res2["sections"]["Tổng kết"]["filled"])

    def test_read_telemetry_missing_and_corrupt_lines(self):
        self.assertEqual(study.read_telemetry(str(self.root)), [])
        self.assertEqual(study.read_telemetry(str(self.root), return_bad=True), ([], 0))

        _write_telemetry(
            self.root,
            [
                "",
                {"stage": "S1", "subcmd": "check", "ok": True},
                "{bad-json",
                "[1, 2, 3]",
                '"just-a-string"',
                "   ",
                {"stage": "S2", "tool": "spice", "ok": False, "err": "timeout"},
            ],
        )
        events = study.read_telemetry(str(self.root))
        self.assertEqual(len(events), 2)
        events2, bad = study.read_telemetry(str(self.root), return_bad=True)
        self.assertEqual(events2, events)
        self.assertEqual(bad, 3)


class TestBuildDigestAndRetryLoops(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_build_digest_retry_loops_all_three_flush_paths(self):
        """Kills study.py:123 (subcmd switch), study.py:127 (ok flush), study.py:130 (EOF flush)."""
        _write_telemetry(
            self.root,
            [
                # Path 1 (line 123): 2 consecutive fails of 'check' flushed by switch to 'spice'
                {"stage": "S1", "subcmd": "check", "ok": False, "err": "bad node"},
                {"stage": "S1", "subcmd": "check", "ok": False, "err": "bad node"},
                # Single fail of 'spice' followed by ok -> must NOT create a retry loop
                {"stage": "S2", "subcmd": "spice", "ok": False, "err": None},
                {"stage": "S2", "subcmd": "spice", "ok": True},
                # Path 2 (line 127): 2 consecutive fails of 'dk' flushed by ok=True
                {"stage": "S3", "subcmd": "dk", "ok": False, "err": "x" * 150},
                {"stage": "S3", "subcmd": "dk", "ok": False, "err": "x" * 150},
                {"stage": "S3", "subcmd": "dk", "ok": True},
                # Path 3 (line 130): 2 consecutive fails of 'lock' flushed at EOF
                {"stage": "S4", "subcmd": "lock", "ok": False, "err": "sha mismatch"},
                {"stage": "S4", "subcmd": "lock", "ok": False, "err": "sha mismatch"},
            ],
        )
        dig = study.build_digest(str(self.root))
        self.assertEqual(dig["telemetry_events"], 9)
        self.assertEqual(dig["total_fails"], 7)
        self.assertEqual(
            dig["retry_loops"],
            [
                {"subcmd": "check", "consecutive_fails": 2},
                {"subcmd": "dk", "consecutive_fails": 2},
                {"subcmd": "lock", "consecutive_fails": 2},
            ],
        )
        # Verify error truncation to 120 chars and None -> 'failed'
        err_map = {(e["subcmd"], e["err"]): e["count"] for e in dig["top_errors"]}
        self.assertEqual(err_map[("spice", "failed")], 1)
        self.assertEqual(err_map[("dk", "x" * 120)], 2)

    def test_build_digest_single_eof_fail_not_a_loop(self):
        _write_telemetry(
            self.root,
            [
                {"stage": "S1", "subcmd": "check", "ok": True},
                {"stage": "S1", "subcmd": "check", "ok": False, "err": "once"},
            ],
        )
        dig = study.build_digest(str(self.root))
        self.assertEqual(dig["retry_loops"], [])

    def test_build_digest_decisions_probes_and_highlights(self):
        (self.root / "DECISIONS.md").write_text(
            "# Demo\n"
            "## Netlist lock\n"
            "| 2027-01-01 | `amp.net` | `deadbeef1234` | init |\n"
            "## Gate config\n"
            "dsp: true\n",
            encoding="utf-8",
        )
        (self.root / "CASE_STUDY.md").write_text(_make_case_study_md(with_filter_noise=True), encoding="utf-8")
        ev_dir = self.root / "evidence"
        ev_dir.mkdir(parents=True, exist_ok=True)
        (ev_dir / "probe_2027-01-01.txt").write_text("ok", encoding="utf-8")
        (ev_dir / "probe_2026-12-31.txt").write_text("ok", encoding="utf-8")
        (ev_dir / "probe_notes.txt").write_text("ignore", encoding="utf-8")

        dig = study.build_digest(str(self.root))
        self.assertTrue(dig["decisions"]["present"])
        self.assertEqual(dig["probes"], ["probe_2026-12-31.txt", "probe_2027-01-01.txt"])
        self.assertTrue(dig["case_study"]["exists"])
        hl = dig["case_study"]["highlights"]
        self.assertIn("S2: Suýt sót / Ma sát kit: cache hit fast", hl)
        self.assertIn("S2: Tự tin (1–5): 5", hl)
        self.assertIn("Tổng kết: Top 3 điểm mạnh: stdlib only, fast", hl)
        self.assertIn("Tổng kết: Phản hồi người test: mượt mà", hl)
        # Placeholder and prompt-question lines must be excluded
        self.assertFalse(any("<should-be-filtered>" in h for h in hl))
        self.assertFalse(any("nhất ở bộ kit?" in h for h in hl))


class TestCmdStudyCli(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def _run_cmd(self, args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            try:
                study.cmd_study(args)
                code = 0
            except SystemExit as exc:
                code = exc.code
        return code, buf.getvalue()

    def test_cmd_study_arg_and_root_errors(self):
        code, _ = self._run_cmd(["--root"])
        self.assertIsInstance(code, str)
        code_bad_mode, _ = self._run_cmd(["bogus"])
        self.assertIsInstance(code_bad_mode, str)

        missing_dir = str(self.root / "no_such_dir")
        code_txt, _ = self._run_cmd(["digest", "--root", missing_dir])
        self.assertIn("root directory not found", str(code_txt))

        code_json, out_json = self._run_cmd(["digest", "--root", missing_dir, "--json"])
        self.assertEqual(code_json, 1)
        payload = json.loads(out_json)
        self.assertFalse(payload["ok"])
        self.assertIn("root directory not found", payload["error"])

    def test_cmd_study_check_missing_invalid_stage_incomplete_and_pass(self):
        # Missing CASE_STUDY.md
        code, out = self._run_cmd(["check", "--root", str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("CASE_STUDY  missing", out)

        code_j, out_j = self._run_cmd(["check", "--root", str(self.root), "--json"])
        self.assertEqual(code_j, 1)
        self.assertFalse(json.loads(out_j)["pass"])

        # Invalid stage
        code_s, out_s = self._run_cmd(["check", "--root", str(self.root), "--stage", "S9", "--json"])
        self.assertEqual(code_s, 1)
        self.assertIn("unknown stage", json.loads(out_s)["issues"][0])

        code_st, _ = self._run_cmd(["check", "--root", str(self.root), "--stage", "S9"])
        self.assertIn("unknown stage", str(code_st))

        # Incomplete CASE_STUDY.md (S1 has <todo>, S5 missing)
        (self.root / "CASE_STUDY.md").write_text(
            _make_case_study_md(unfilled=("S1",), missing=("S5",)),
            encoding="utf-8",
        )
        code_inc, out_inc = self._run_cmd(["check", "--root", str(self.root)])
        self.assertEqual(code_inc, 1)
        self.assertIn("TODO (1 <...>)", out_inc)
        self.assertIn("MISSING", out_inc)
        self.assertIn("INCOMPLETE (2)", out_inc)

        # Case-insensitive --stage s0 passes even when S1 is incomplete
        code_s0, out_s0 = self._run_cmd(["check", "--root", str(self.root), "--stage", "s0", "--json"])
        self.assertEqual(code_s0, 0)
        self.assertTrue(json.loads(out_s0)["pass"])

        # Complete CASE_STUDY.md passes full check
        (self.root / "CASE_STUDY.md").write_text(
            _make_case_study_md(),
            encoding="utf-8",
        )
        code_ok, out_ok = self._run_cmd(["check", "--root", str(self.root)])
        self.assertEqual(code_ok, 0)
        self.assertIn("=> PASS", out_ok)

    def test_cmd_study_digest_text_and_json(self):
        # Text mode without CASE_STUDY.md
        code_a, out_a = self._run_cmd(["digest", "--root", str(self.root)])
        self.assertEqual(code_a, 0)
        self.assertIn("CASE_STUDY  absent", out_a)

        # Populated telemetry + CASE_STUDY.md
        (self.root / "CASE_STUDY.md").write_text(
            _make_case_study_md(),
            encoding="utf-8",
        )
        _write_telemetry(
            self.root,
            [
                "{corrupt",
                {"stage": "S2", "subcmd": "spice", "ok": False, "err": "conv fail"},
                {"stage": "S2", "subcmd": "spice", "ok": False, "err": "conv fail"},
            ],
        )
        code_t, out_t = self._run_cmd(["digest", "--root", str(self.root)])
        self.assertEqual(code_t, 0)
        self.assertIn("1 corrupt line(s) skipped", out_t)
        self.assertIn("By stage", out_t)
        self.assertIn("Friction", out_t)
        self.assertIn("Retry loops spice x2", out_t)
        self.assertIn("err [spice x2]: conv fail", out_t)
        self.assertIn("note: S2: Suýt sót / Ma sát kit: cache hit fast", out_t)

        code_j, out_j = self._run_cmd(["digest", "--root", str(self.root), "--json"])
        self.assertEqual(code_j, 0)
        data = json.loads(out_j)
        self.assertEqual(data["corrupt_events"], 1)
        self.assertEqual(data["retry_loops"], [{"subcmd": "spice", "consecutive_fails": 2}])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
