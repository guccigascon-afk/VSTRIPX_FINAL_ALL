"""TDD hardening tests for A9-CORE-B5 (cache, dk.emit, study)."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import cache, study
from gmk.dk import emit


class TestCacheHardening(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name) / "cache"
        self._env = mock.patch.dict(os.environ, {"GMK_CACHE_DIR": str(self.root), "GMK_NO_CACHE": "0"})
        self._env.start()

    def tearDown(self):
        self._env.stop()
        self._td.cleanup()

    def test_safe_segment(self):
        for bad in (None, 123, "", ".", "..", "a/b", "a\\b", "a\x00b"):
            self.assertFalse(cache._safe_segment(bad), f"expected False for {bad!r}")
        for good in ("spice", "abc123", "v1_key-0.1"):
            self.assertTrue(cache._safe_segment(good), f"expected True for {good!r}")

    def test_safe_rel_path(self):
        base = str(self.root)
        for bad in (None, 123, "", "a\x00b", os.path.abspath("/etc/passwd"), "_READY", "./_READY", "../escape", "sub/../../escape", "."):
            self.assertFalse(cache._safe_rel_path(base, bad), f"expected False for {bad!r}")
        for good in ("a.bin", "sub/b.bin"):
            self.assertTrue(cache._safe_rel_path(base, good), f"expected True for {good!r}")

    def test_get_put_reject_bad_segments_and_rel(self):
        self.assertIsNone(cache.get_dir("../bad", "k"))
        self.assertIsNone(cache.get_dir("ns", "a/b"))
        self.assertIsNone(cache.put_dir("../bad", "k", {"a.bin": b"1"}))
        self.assertIsNone(cache.put_dir("ns", "a\\b", {"a.bin": b"1"}))
        self.assertIsNone(cache.put_dir("ns", "k1", {"../escape": b"1"}))
        self.assertIsNone(cache.put_dir("ns", "k2", {"_READY": b"1"}))
        ns_dir = self.root / "ns"
        if ns_dir.exists():
            leftovers = [p.name for p in ns_dir.iterdir() if p.name.startswith(".tmp_")]
            self.assertEqual(leftovers, [])

    def test_ready_ok_rejects_traversal_and_ready(self):
        d = self.root / "ns" / "okdir"
        d.mkdir(parents=True)
        outside = self.root / "ns" / "out.bin"
        outside.write_bytes(b"abc")
        import hashlib
        sha = hashlib.sha256(b"abc").hexdigest()
        (d / "_READY").write_text(json.dumps({"v": 1, "files": {"../out.bin": {"size": 3, "sha256": sha}}}), encoding="utf-8")
        self.assertFalse(cache._ready_ok(str(d)))
        (d / "_READY").write_text(json.dumps({"v": 1, "files": {"_READY": {"size": 3, "sha256": sha}}}), encoding="utf-8")
        self.assertFalse(cache._ready_ok(str(d)))


class TestDkEmitHardening(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.out = Path(self._td.name) / "out"

    def tearDown(self):
        self._td.cleanup()

    def test_dk_emit_rejects_invalid_config(self):
        base_opt = {"--config": "NOEQ", "--outdir": str(self.out), "--name": "ns", "--models": "", "--map": ""}
        with self.assertRaises(SystemExit) as cm:
            emit.dk_emit("dummy.net", base_opt)
        self.assertIn("invalid --config entry", str(cm.exception))

        base_opt["--config"] = "=VAL"
        with self.assertRaises(SystemExit) as cm2:
            emit.dk_emit("dummy.net", base_opt)
        self.assertIn("invalid --config entry", str(cm2.exception))

    def test_emit_tables_validates_spec_and_fs(self):
        opt = {"--table": "bad", "--table-fs": "", "--table-vin": "", "--os": "8"}
        for bad_spec in ("bad", "1,2", "0,3,512", "2,-1,512", "2,3,0"):
            opt["--table"] = bad_spec
            with self.assertRaises(SystemExit):
                emit._emit_tables(["line};"], [(0, False, True, "M", False)], opt, str(self.out), "ns", "net", [])
        opt["--table"] = "2,3,64"
        for bad_fs in ("abc", "0", "-48000", "nan", "inf"):
            opt["--table-fs"] = bad_fs
            with self.assertRaises(SystemExit):
                emit._emit_tables(["line};"], [(0, False, True, "M", False)], opt, str(self.out), "ns", "net", [])

    def test_emit_tables_cleans_tmps_on_base_exception(self):
        created = []
        import gmk.tablegen as tablegen

        def fake_make(build, ns_, idx, rates, k, r, N, vin, log=print):
            created.append(build({}))
            raise KeyboardInterrupt("boom")

        opt = {"--table": "2,3,64", "--table-fs": "48000", "--table-vin": "", "--os": "8"}
        with mock.patch.object(tablegen, "make", side_effect=fake_make):
            with self.assertRaises(KeyboardInterrupt):
                emit._emit_tables(["line};"], [(0, False, True, "M", False)], opt, str(self.out), "ns", "net", [])
        self.assertEqual(len(created), 1)
        self.assertFalse(os.path.exists(created[0]))

    def test_with_tables_apply_raises_without_assert_stmt(self):
        with self.assertRaises(AssertionError):
            emit.with_tables_apply(["bad_tail"], [(0, False, True, "M", False)], 0, {"48000": "{1}"})
        with self.assertRaises(AssertionError):
            emit.with_tables_apply(["inline Config c = {1};"], [(0, False, True, "M", True)], 0, {"48000": "{1}"})


class TestStudyHardening(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_inspect_and_telemetry_handle_oserror(self):
        (self.root / "CASE_STUDY.md").write_text("## 0. Meta\nok\n", encoding="utf-8")
        ev = self.root / "evidence"
        ev.mkdir()
        (ev / "telemetry.jsonl").write_text('{"stage":"S0","ok":true}\n', encoding="utf-8")
        with mock.patch("builtins.open", side_effect=OSError("perm")):
            cs = study.inspect_case_study(str(self.root))
            self.assertFalse(cs["exists"])
            self.assertEqual(cs["sections"], {})
            self.assertEqual(study.read_telemetry(str(self.root)), [])
            self.assertEqual(study.read_telemetry(str(self.root), return_bad=True), ([], 0))

    def test_build_digest_oserror_and_unhashable_fields(self):
        (self.root / "DECISIONS.md").write_text("# dec\n", encoding="utf-8")
        ev = self.root / "evidence"
        ev.mkdir()
        (ev / "telemetry.jsonl").write_text(
            json.dumps({"stage": ["S1"], "subcmd": {"k": "v"}, "ok": False, "err": "e"}) + "\n",
            encoding="utf-8",
        )
        orig_listdir = os.listdir
        ev_str = str(ev)
        def _ld(p):
            if str(p) == ev_str:
                raise OSError("denied")
            return orig_listdir(p)
        with mock.patch("os.listdir", side_effect=_ld):
            dig = study.build_digest(str(self.root))
        self.assertEqual(dig["probes"], [])
        self.assertEqual(dig["total_fails"], 1)
        self.assertIn("['S1']", dig["by_stage"])
        self.assertIs(os.listdir, orig_listdir)

        with mock.patch.object(study, "find_ledger", return_value=(str(self.root / "DECISIONS.md"), None)):
            with mock.patch("builtins.open", side_effect=OSError("locked")):
                dig2 = study.build_digest(str(self.root))
        self.assertFalse(dig2["decisions"]["present"])

    def test_cmd_study_missing_or_empty_flag_values(self):
        for args in (["check", "--root"], ["check", "--root", "   "], ["check", "--stage"], ["check", "--stage", ""], ["digest", "--decisions"], ["digest", "--decisions", "  "]):
            buf = io.StringIO()
            with mock.patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as cm:
                    study.cmd_study(args)
            self.assertIn("requires a non-empty value", str(cm.exception.code), f"expected non-empty error for {args}")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
