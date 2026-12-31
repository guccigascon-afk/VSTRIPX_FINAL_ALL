#!/usr/bin/env python3
"""Stdlib unittest suite for gearmodkit/kit/tools/bundle_runtime.py.

Never writes to the real OUT_PATH or VENDORED_COPIES; all paths are patched
to a per-test tempfile.TemporaryDirectory().
"""
import contextlib
import hashlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(TESTS_DIR)
TOOL_PATH = os.path.join(KIT_DIR, "tools", "bundle_runtime.py")


def _load_bundle_runtime():
    spec = importlib.util.spec_from_file_location("bundle_runtime_sut", TOOL_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


br = _load_bundle_runtime()


def _write_bytes(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def _read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


class _SandboxCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = self._tmp.name
        self.parts_dir = os.path.join(self.base, "dk_rt")
        self.out_path = os.path.join(self.base, "gmk_dk_runtime.h")
        self.root = os.path.join(self.base, "repo")
        os.makedirs(self.parts_dir)
        os.makedirs(self.root)
        self.vendored = (
            os.path.join("pkg_a", "src", "gmk_dk_runtime.h"),
            os.path.join("pkg_b", "src", "gmk_dk_runtime.h"),
        )
        for p in (
            mock.patch.object(br, "PARTS_DIR", self.parts_dir),
            mock.patch.object(br, "OUT_PATH", self.out_path),
            mock.patch.object(br, "REPO", self.root),
            mock.patch.object(br, "VENDORED_COPIES", self.vendored),
        ):
            p.start()
            self.addCleanup(p.stop)

    def _run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = br.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def _seed_parts(self, mapping):
        chunks = []
        for name in sorted(mapping):
            data = mapping[name]
            _write_bytes(os.path.join(self.parts_dir, name), data)
            if name.endswith(".h"):
                chunks.append(data)
        return b"".join(chunks)


class TestBuildBundleBytes(_SandboxCase):
    def test_sorts_headers_and_ignores_non_headers(self):
        expected = self._seed_parts({
            "02_mid.h": b"// mid\n",
            "01_top.h": b"// top\n",
            "03_end.h": b"// end\n",
            "00_notes.txt": b"ignore me\n",
            "04_code.c": b"int x;\n",
        })
        self.assertEqual(br.build_bundle_bytes(), expected)
        self.assertEqual(expected, b"// top\n// mid\n// end\n")

    def test_empty_parts_dir_raises(self):
        with self.assertRaises(RuntimeError) as ctx:
            br.build_bundle_bytes()
        self.assertIn(self.parts_dir, str(ctx.exception))

    def test_only_non_header_files_raises(self):
        _write_bytes(os.path.join(self.parts_dir, "README.md"), b"not a header\n")
        _write_bytes(os.path.join(self.parts_dir, "helper.hpp"), b"// .hpp\n")
        with self.assertRaises(RuntimeError) as ctx:
            br.build_bundle_bytes()
        self.assertIn("No .h files found", str(ctx.exception))

    def test_preserves_raw_bytes_including_crlf(self):
        expected = self._seed_parts({"01_a.h": b"line1\r\nline2\n"})
        self.assertEqual(br.build_bundle_bytes(), expected)


class TestRootOption(_SandboxCase):
    def test_root_missing_value_fails(self):
        self._seed_parts({"01.h": b"// a\n"})
        rc, _, err = self._run_main(["--root"])
        self.assertEqual(rc, 1)
        self.assertIn("--root needs a directory argument", err)

    def test_root_empty_string_fails(self):
        self._seed_parts({"01.h": b"// a\n"})
        rc, _, err = self._run_main(["--root", ""])
        self.assertEqual(rc, 1)
        self.assertIn("--root needs a directory argument", err)

    def test_root_followed_by_flag_fails(self):
        self._seed_parts({"01.h": b"// a\n"})
        rc, _, err = self._run_main(["--root", "--check"])
        self.assertEqual(rc, 1)
        self.assertIn("--root needs a directory argument", err)

    def test_root_nonexistent_dir_fails(self):
        self._seed_parts({"01.h": b"// a\n"})
        missing = os.path.join(self.base, "does_not_exist")
        rc, _, err = self._run_main(["--root", missing])
        self.assertEqual(rc, 1)
        self.assertIn("no such directory", err)
        self.assertIn(missing, err)

    def test_root_overrides_default_repo_for_check(self):
        data = self._seed_parts({"01.h": b"// ok\n"})
        _write_bytes(self.out_path, data)
        # Put a stale copy in default self.root, but a fresh copy in alt_root.
        _write_bytes(os.path.join(self.root, self.vendored[0]), b"// stale\n")
        alt_root = os.path.join(self.base, "alt_repo")
        _write_bytes(os.path.join(alt_root, self.vendored[0]), data)
        rc, out, err = self._run_main(["--root", alt_root, "--check"])
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("PASS", out)


class TestCheckMode(_SandboxCase):
    def test_check_fresh_pass_and_sha_prefix(self):
        data = self._seed_parts({"01.h": b"int a;\n", "02.h": b"int b;\n"})
        _write_bytes(self.out_path, data)
        for rel in self.vendored:
            _write_bytes(os.path.join(self.root, rel), data)
        h12 = hashlib.sha256(data).hexdigest()[:12]
        rc, out, err = self._run_main(["--check"])
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("bundle_runtime check: PASS", out)
        self.assertIn(h12, out)

    def test_check_skips_missing_vendored_copies(self):
        data = self._seed_parts({"01.h": b"int a;\n"})
        _write_bytes(self.out_path, data)
        rc, out, err = self._run_main(["--check"])
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("PASS", out)

    def test_check_missing_out_path_fails(self):
        self._seed_parts({"01.h": b"int a;\n"})
        rc, _, err = self._run_main(["--check"])
        self.assertEqual(rc, 1)
        self.assertIn("missing", err)
        self.assertIn(self.out_path, err)

    def test_check_stale_out_path_fails(self):
        self._seed_parts({"01.h": b"int a;\n"})
        _write_bytes(self.out_path, b"int old;\n")
        rc, _, err = self._run_main(["--check"])
        self.assertEqual(rc, 1)
        self.assertIn("out of sync", err)

    def test_check_out_path_requires_exact_line_endings(self):
        self._seed_parts({"01.h": b"int a;\nint b;\n"})
        _write_bytes(self.out_path, b"int a;\r\nint b;\r\n")
        rc, _, err = self._run_main(["--check"])
        self.assertEqual(rc, 1)
        self.assertIn("out of sync", err)

    def test_check_single_and_multiple_vendored_mismatch(self):
        data = self._seed_parts({"01.h": b"int a;\n"})
        _write_bytes(self.out_path, data)
        _write_bytes(os.path.join(self.root, self.vendored[0]), b"int wrong0;\n")
        _write_bytes(os.path.join(self.root, self.vendored[1]), b"int wrong1;\n")
        rc, _, err = self._run_main(["--check"])
        self.assertEqual(rc, 1)
        self.assertIn("stale vendored copy(ies):", err)
        self.assertIn(self.vendored[0], err)
        self.assertIn(self.vendored[1], err)

    def test_check_vendored_crlf_matches_lf_bundle(self):
        data = self._seed_parts({"01.h": b"int a;\nint b;\n"})
        _write_bytes(self.out_path, data)
        _write_bytes(
            os.path.join(self.root, self.vendored[0]),
            b"int a;\r\nint b;\r\n",
        )
        rc, out, err = self._run_main(["--check"])
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("PASS", out)

    def test_check_vendored_lf_matches_crlf_bundle(self):
        data = self._seed_parts({"01.h": b"int a;\r\nint b;\r\n"})
        _write_bytes(self.out_path, data)
        _write_bytes(
            os.path.join(self.root, self.vendored[0]),
            b"int a;\nint b;\n",
        )
        rc, out, err = self._run_main(["--check"])
        self.assertEqual(rc, 0, msg=err)
        self.assertIn("PASS", out)

    def test_check_vendored_crlf_with_real_diff_still_fails(self):
        data = self._seed_parts({"01.h": b"int a;\nint b;\n"})
        _write_bytes(self.out_path, data)
        _write_bytes(
            os.path.join(self.root, self.vendored[0]),
            b"int a;\r\nint c;\r\n",
        )
        rc, _, err = self._run_main(["--check"])
        self.assertEqual(rc, 1)
        self.assertIn(self.vendored[0], err)

    def test_check_takes_precedence_over_sync(self):
        self._seed_parts({"01.h": b"int new_val;\n"})
        _write_bytes(self.out_path, b"int old_val;\n")
        vdst = os.path.join(self.root, self.vendored[0])
        _write_bytes(vdst, b"int old_val;\n")
        rc, _, err = self._run_main(["--check", "--sync"])
        self.assertEqual(rc, 1)
        self.assertIn("out of sync", err)
        self.assertEqual(_read_bytes(self.out_path), b"int old_val;\n")
        self.assertEqual(_read_bytes(vdst), b"int old_val;\n")

    def test_check_with_empty_parts_raises(self):
        with self.assertRaises(RuntimeError):
            self._run_main(["--check"])


class TestWriteAndSyncMode(_SandboxCase):
    def test_default_write_mode_creates_bundle_without_sync(self):
        data = self._seed_parts({"02.h": b"B\n", "01.h": b"A\n"})
        vdst = os.path.join(self.root, self.vendored[0])
        os.makedirs(os.path.dirname(vdst))
        h12 = hashlib.sha256(data).hexdigest()[:12]
        rc, out, err = self._run_main([])
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(_read_bytes(self.out_path), data)
        self.assertIn(f"({len(data)} bytes, sha256 {h12})", out)
        self.assertFalse(os.path.exists(vdst))

    def test_default_write_overwrites_stale_bundle(self):
        data = self._seed_parts({"01.h": b"fresh\n"})
        _write_bytes(self.out_path, b"stale_longer_content\n")
        rc, _, err = self._run_main([])
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(_read_bytes(self.out_path), data)

    def test_sync_copies_only_when_parent_dir_exists(self):
        data = self._seed_parts({"01.h": b"synced\n"})
        existing_dst = os.path.join(self.root, self.vendored[0])
        missing_dst = os.path.join(self.root, self.vendored[1])
        os.makedirs(os.path.dirname(existing_dst))
        rc, out, err = self._run_main(["--sync"])
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(_read_bytes(self.out_path), data)
        self.assertEqual(_read_bytes(existing_dst), data)
        self.assertIn(f"synced -> {self.vendored[0]}", out)
        self.assertFalse(os.path.exists(missing_dst))
        self.assertNotIn(f"synced -> {self.vendored[1]}", out)
        rc_chk, out_chk, err_chk = self._run_main(["--check"])
        self.assertEqual(rc_chk, 0, msg=err_chk)
        self.assertIn("PASS", out_chk)

    def test_main_uses_sys_argv_when_argv_is_none(self):
        data = self._seed_parts({"01.h": b"from_argv\n"})
        _write_bytes(self.out_path, data)
        with mock.patch.object(sys, "argv", [TOOL_PATH, "--check"]):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = br.main()
        self.assertEqual(rc, 0, msg=err.getvalue())
        self.assertIn("PASS", out.getvalue())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
