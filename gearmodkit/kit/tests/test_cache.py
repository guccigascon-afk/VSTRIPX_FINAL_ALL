"""Unit tests for gmk.cache (pure stdlib unittest, no bare open(), no network)."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import cache


class _CacheEnvMixin:
    def _setup_cache_env(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)
        self._orig_env = {
            "GMK_CACHE_DIR": os.environ.get("GMK_CACHE_DIR"),
            "GMK_NO_CACHE": os.environ.get("GMK_NO_CACHE"),
        }
        os.environ["GMK_CACHE_DIR"] = str(self.tmp / "cache_root")
        os.environ.pop("GMK_NO_CACHE", None)
        cache._TOOL_ID_CACHE.clear()

    def _teardown_cache_env(self):
        cache._TOOL_ID_CACHE.clear()
        for k, v in self._orig_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._td.cleanup()


class TestCacheConfigAndToolId(unittest.TestCase, _CacheEnvMixin):
    def setUp(self):
        self._setup_cache_env()

    def tearDown(self):
        self._teardown_cache_env()

    def test_enabled_flags(self):
        self.assertTrue(cache.enabled())
        for val in ("", "0", "false", "no", "off", "random"):
            os.environ["GMK_NO_CACHE"] = val
            self.assertTrue(cache.enabled(), f"expected enabled for {val!r}")
        for val in ("1", "true", "TRUE", " yes ", "On"):
            os.environ["GMK_NO_CACHE"] = val
            self.assertFalse(cache.enabled(), f"expected disabled for {val!r}")

    def test_cache_root_env_and_default(self):
        custom = self.tmp / "my_cache" / ".." / "my_cache"
        os.environ["GMK_CACHE_DIR"] = f"  {custom}  "
        self.assertEqual(cache.cache_root(), os.path.abspath(str(custom)))
        os.environ.pop("GMK_CACHE_DIR", None)
        expected_default = os.path.join(os.path.expanduser("~"), ".gmk_cache")
        self.assertEqual(cache.cache_root(), expected_default)

    def test_tool_id_variants_and_cache(self):
        self.assertEqual(cache.tool_id(""), "missing")
        self.assertEqual(cache.tool_id(None), "missing")

        missing_path = str(self.tmp / "no_such_bin")
        self.assertEqual(cache.tool_id(missing_path), f"{missing_path}|missing")

        dir_path = self.tmp / "adir"
        dir_path.mkdir()
        self.assertEqual(cache.tool_id(str(dir_path)), f"{os.path.realpath(dir_path)}|missing")

        fake_bin = self.tmp / "fake_ngspice"
        fake_bin.write_bytes(b"binary-v1")
        expected_hash = hashlib.sha256(b"binary-v1").hexdigest()[:16]
        tid1 = cache.tool_id(str(fake_bin))
        self.assertEqual(tid1, f"{os.path.realpath(fake_bin)}|9|{expected_hash}")
        self.assertEqual(len(cache._TOOL_ID_CACHE), 1)
        # Cached lookup returns identical identity
        self.assertEqual(cache.tool_id(str(fake_bin)), tid1)

        # Updating file bytes (different size) produces a new hash
        fake_bin.write_bytes(b"binary-v2-longer")
        tid2 = cache.tool_id(str(fake_bin))
        self.assertNotEqual(tid1, tid2)
        self.assertTrue(tid2.endswith(f"|16|{hashlib.sha256(b'binary-v2-longer').hexdigest()[:16]}"))

        # Toolchain env affects identity only for _ENV_KEYS with non-None values
        tid_ign = cache.tool_id(str(fake_bin), env={"UNRELATED": "x", "CPATH": None})
        self.assertEqual(tid_ign, tid2)
        tid_env1 = cache.tool_id(str(fake_bin), env={"CPATH": "/inc/a", "INCLUDE": "/inc/b"})
        tid_env2 = cache.tool_id(str(fake_bin), env={"INCLUDE": "/inc/b", "CPATH": "/inc/a"})
        tid_env3 = cache.tool_id(str(fake_bin), env={"CPATH": "/inc/c", "INCLUDE": "/inc/b"})
        self.assertIn("|env=", tid_env1)
        self.assertEqual(tid_env1, tid_env2)
        self.assertNotEqual(tid_env1, tid_env3)


class TestSpiceAndCppKeys(unittest.TestCase, _CacheEnvMixin):
    def setUp(self):
        self._setup_cache_env()

    def tearDown(self):
        self._teardown_cache_env()

    def test_normalize_spice_deck_and_key_invariance(self):
        d1 = self.tmp / "run_a"
        d2 = self.tmp / "run_b"
        d1.mkdir()
        d2.mkdir()
        inc_body = b".model D1 D(Is=1e-14)\n"
        lib_body = b".lib sec\n.model Q1 NPN()\n.endl\n"
        (d1 / "models.inc").write_bytes(inc_body)
        (d2 / "other_name.inc").write_bytes(inc_body)
        (d1 / "tubes.lib").write_bytes(lib_body)
        (d2 / "tubes_copy.lib").write_bytes(lib_body)

        deck1 = (
            "* gmk 0.16 spice | netlist amp_v1.net sha256 0123abcd | temp=27\n"
            f'.include "{d1 / "models.inc"}"\n'
            ".inc 'models.inc'\n"
            ".lib tubes.lib sec\n"
            ".include missing_file.inc\n"
            "R1 in out 10k\n"
        )
        deck2 = (
            "* gmk 0.16 spice | netlist amp_v2.net sha256 0123abcd | temp=27\n"
            f'.include "{d2 / "other_name.inc"}"\n'
            ".inc 'other_name.inc'\n"
            ".lib tubes_copy.lib sec\n"
            ".include missing_file.inc\n"
            "R1 in out 10k\n"
        )
        n1 = cache.normalize_spice_deck(deck1, base_dir=str(d1))
        n2 = cache.normalize_spice_deck(deck2, base_dir=str(d2))
        self.assertEqual(n1, n2)
        self.assertIn("netlist <net> sha256 0123abcd", n1)
        inc_sha = hashlib.sha256(inc_body).hexdigest()
        lib_sha = hashlib.sha256(lib_body).hexdigest()
        self.assertIn(f'.include "sha256:{inc_sha}"', n1)
        self.assertIn(f".inc 'sha256:{inc_sha}'", n1)
        self.assertIn(f".lib sha256:{lib_sha} sec", n1)
        self.assertIn(".include missing_file.inc", n1)
        self.assertTrue(n1.endswith("\n"))
        self.assertFalse(cache.normalize_spice_deck("R1 1 0 1k").endswith("\n"))

        k1 = cache.spice_cache_key(deck1, ngspice_id="ng43", base_dir=str(d1))
        k2 = cache.spice_cache_key(deck2, ngspice_id="ng43", base_dir=str(d2))
        self.assertEqual(k1, k2)
        self.assertNotEqual(k1, cache.spice_cache_key(deck1, ngspice_id="ng44", base_dir=str(d1)))

        # Changing included file content invalidates the key
        (d1 / "models.inc").write_bytes(b".model D1 D(Is=2e-14)\n")
        self.assertNotEqual(k1, cache.spice_cache_key(deck1, ngspice_id="ng43", base_dir=str(d1)))

    def test_cpp_build_key_relocatable_nested_and_cyclic(self):
        def make_tree(root):
            src = root / "src"
            inc = root / "inc"
            src.mkdir(parents=True)
            inc.mkdir(parents=True)
            (src / "a.h").write_text('#include "b.h"\nint a = 1;\n', encoding="utf-8")
            (src / "b.h").write_text('#include "a.h"\nint b = 2;\n', encoding="utf-8")
            (inc / "ext.h").write_text("int ext = 3;\n", encoding="utf-8")
            cpp = src / "main.cpp"
            cpp.write_text('#include "a.h"\n#include <ext.h>\nint main(){return a+b+ext;}\n', encoding="utf-8")
            return cpp, inc

        cpp1, inc1 = make_tree(self.tmp / "build_one")
        cpp2, inc2 = make_tree(self.tmp / "build_two")

        k1 = cache.cpp_build_key("g++|1", ["-O2"], ["FOO=1"], str(cpp1), include_dirs=[str(inc1)])
        k2 = cache.cpp_build_key("g++|1", ["-O2"], ["FOO=1"], str(cpp2), include_dirs=[str(inc2)])
        self.assertEqual(k1, k2)

        # Mutating nested local header or angle-bracket header changes key
        (cpp1.parent / "b.h").write_text('#include "a.h"\nint b = 99;\n', encoding="utf-8")
        k_hdr = cache.cpp_build_key("g++|1", ["-O2"], ["FOO=1"], str(cpp1), include_dirs=[str(inc1)])
        self.assertNotEqual(k1, k_hdr)

        (inc2 / "ext.h").write_text("int ext = 42;\n", encoding="utf-8")
        k_ext = cache.cpp_build_key("g++|1", ["-O2"], ["FOO=1"], str(cpp2), include_dirs=[str(inc2)])
        self.assertNotEqual(k2, k_ext)

        # Changing compiler/flags/defs changes key
        self.assertNotEqual(k2, cache.cpp_build_key("clang++|1", ["-O2"], ["FOO=1"], str(cpp2), include_dirs=[str(inc2)]))
        self.assertNotEqual(k2, cache.cpp_build_key("g++|1", ["-O3"], ["FOO=1"], str(cpp2), include_dirs=[str(inc2)]))
        self.assertNotEqual(k2, cache.cpp_build_key("g++|1", ["-O2"], ["FOO=2"], str(cpp2), include_dirs=[str(inc2)]))

        # Missing source path uses MISSING fallback and differs per path
        km1 = cache.cpp_build_key("g++|1", [], [], str(self.tmp / "miss1.cpp"))
        km2 = cache.cpp_build_key("g++|1", [], [], str(self.tmp / "miss2.cpp"))
        self.assertNotEqual(km1, km2)


class TestReadyOkPutGetQuarantine(unittest.TestCase, _CacheEnvMixin):
    def setUp(self):
        self._setup_cache_env()

    def tearDown(self):
        self._teardown_cache_env()

    def _write_ready_entry(self, entry_dir, payload=b"hello", version=1):
        entry_dir.mkdir(parents=True, exist_ok=True)
        (entry_dir / "out.bin").write_bytes(payload)
        meta = {
            "v": version,
            "files": {
                "out.bin": {
                    "size": len(payload),
                    "sha256": hashlib.sha256(payload).hexdigest(),
                }
            },
        }
        (entry_dir / cache._READY_FILE).write_text(json.dumps(meta), encoding="utf-8")

    def test_ready_ok_version_and_integrity_checks(self):
        # Missing _READY
        d_empty = self.tmp / "empty"
        d_empty.mkdir()
        self.assertFalse(cache._ready_ok(str(d_empty)))

        # Corrupt JSON & non-dict JSON
        d_bad_json = self.tmp / "bad_json"
        d_bad_json.mkdir()
        (d_bad_json / cache._READY_FILE).write_text("{not-json", encoding="utf-8")
        self.assertFalse(cache._ready_ok(str(d_bad_json)))
        (d_bad_json / cache._READY_FILE).write_text("[1, 2, 3]", encoding="utf-8")
        self.assertFalse(cache._ready_ok(str(d_bad_json)))

        # Mutant kill for cache.py:200 (meta.get('v') != 1)
        d_v2 = self.tmp / "bad_v2"
        self._write_ready_entry(d_v2, b"ok-data", version=2)
        self.assertFalse(cache._ready_ok(str(d_v2)))

        d_no_v = self.tmp / "no_v"
        self._write_ready_entry(d_no_v, b"ok-data", version=1)
        meta_no_v = json.loads((d_no_v / cache._READY_FILE).read_text(encoding="utf-8"))
        del meta_no_v["v"]
        (d_no_v / cache._READY_FILE).write_text(json.dumps(meta_no_v), encoding="utf-8")
        self.assertFalse(cache._ready_ok(str(d_no_v)))

        # Valid v=1 entry passes, missing required fails
        d_ok = self.tmp / "good"
        self._write_ready_entry(d_ok, b"valid!", version=1)
        self.assertTrue(cache._ready_ok(str(d_ok)))
        self.assertTrue(cache._ready_ok(str(d_ok), required=("out.bin",)))
        self.assertFalse(cache._ready_ok(str(d_ok), required=("other.bin",)))

        # Same-size bit flip caught by SHA-256 check
        (d_ok / "out.bin").write_bytes(b"valid?")
        self.assertFalse(cache._ready_ok(str(d_ok)))

        # Size mismatch caught
        (d_ok / "out.bin").write_bytes(b"short")
        self.assertFalse(cache._ready_ok(str(d_ok)))

        # Missing file on disk caught
        (d_ok / "out.bin").unlink()
        self.assertFalse(cache._ready_ok(str(d_ok)))

        # Non-dict file record or non-dict files map caught
        d_bad_rec = self.tmp / "bad_rec"
        d_bad_rec.mkdir()
        (d_bad_rec / cache._READY_FILE).write_text(json.dumps({"v": 1, "files": {"a": "not-dict"}}), encoding="utf-8")
        self.assertFalse(cache._ready_ok(str(d_bad_rec)))
        (d_bad_rec / cache._READY_FILE).write_text(json.dumps({"v": 1, "files": []}), encoding="utf-8")
        self.assertFalse(cache._ready_ok(str(d_bad_rec)))

    def test_put_dir_get_dir_roundtrip_and_create_once(self):
        src_file = self.tmp / "artifact.txt"
        src_file.write_bytes(b"from-file")

        out = cache.put_dir("spice", "k1", {"raw.bin": b"abc123", "sub/from_path.txt": str(src_file)})
        self.assertIsNotNone(out)
        got = cache.get_dir("spice", "k1", required=("raw.bin", "sub/from_path.txt"))
        self.assertEqual(got, out)
        self.assertEqual((Path(got) / "raw.bin").read_bytes(), b"abc123")
        self.assertEqual((Path(got) / "sub" / "from_path.txt").read_bytes(), b"from-file")
        self.assertIsNone(cache.get_dir("spice", "k1", required=("missing.bin",)))

        # Create-once: subsequent put_dir on ready key keeps original content
        out2 = cache.put_dir("spice", "k1", {"raw.bin": b"overwrite-attempt"})
        self.assertEqual(out2, out)
        self.assertEqual((Path(out2) / "raw.bin").read_bytes(), b"abc123")

        # Invalid file value returns None and leaves no .tmp_* directory
        self.assertIsNone(cache.put_dir("spice", "k_bad", {"x": str(self.tmp / "nope.txt")}))
        ns_entries = [p.name for p in (Path(cache.cache_root()) / "spice").iterdir()]
        self.assertFalse(any(n.startswith(".tmp_") for n in ns_entries))

        # Disabled via GMK_NO_CACHE=1
        os.environ["GMK_NO_CACHE"] = "1"
        self.assertIsNone(cache.get_dir("spice", "k1"))
        self.assertIsNone(cache.put_dir("spice", "k_disabled", {"a": b"1"}))

    def test_quarantine_corrupt_dir_and_self_heal(self):
        ns_dir = Path(cache.cache_root()) / "cpp"
        final_dir = ns_dir / "k_corrupt"
        self._write_ready_entry(final_dir, b"stale", version=99)
        self.assertIsNone(cache.get_dir("cpp", "k_corrupt"))

        # put_dir quarantines corrupt final_dir and atomically replaces it
        healed = cache.put_dir("cpp", "k_corrupt", {"out.bin": b"fresh-data"})
        self.assertEqual(healed, str(final_dir))
        self.assertEqual((final_dir / "out.bin").read_bytes(), b"fresh-data")
        self.assertTrue(cache._ready_ok(str(final_dir), required=("out.bin",)))
        leftovers = [p.name for p in ns_dir.iterdir() if p.name.startswith((".corrupt_", ".tmp_"))]
        self.assertEqual(leftovers, [])

        # Direct _quarantine_corrupt_dir on a VALID ready dir restores it intact
        cache._quarantine_corrupt_dir(str(ns_dir), str(final_dir))
        self.assertTrue(final_dir.is_dir())
        self.assertEqual((final_dir / "out.bin").read_bytes(), b"fresh-data")

        # Direct _quarantine_corrupt_dir on a CORRUPT dir removes it completely
        bad_dir = ns_dir / "k_broken_only"
        bad_dir.mkdir(parents=True)
        (bad_dir / "junk.txt").write_text("incomplete", encoding="utf-8")
        cache._quarantine_corrupt_dir(str(ns_dir), str(bad_dir))
        self.assertFalse(bad_dir.exists())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
