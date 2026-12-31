"""Offline unit tests for gearmodkit/kit/tools/gmk/highway.py."""

import contextlib
import hashlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock
import urllib.error

TOOLS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"
)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import highway

_HWY_DATA = b"// synthetic highway header\n"
_LIC_DATA = b"Apache-2.0 synthetic license\n"
_SYNTH_DATA = {"hwy/highway.h": _HWY_DATA, "LICENSE": _LIC_DATA}
_SYNTH_FILES = {k: hashlib.sha256(v).hexdigest() for k, v in _SYNTH_DATA.items()}
_ENV_KEYS = ("GMK_HIGHWAY_DIR", "XDG_CACHE_HOME", "LOCALAPPDATA")


class _FakeResp:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self) -> bytes:
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> bool:
        return False


def _write_tree(root: str, mapping: dict[str, bytes]) -> None:
    for rel, data in mapping.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)


def _clean_env(**extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in _ENV_KEYS}
    env.update(extra)
    return env


class _HighwayCase(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.root = self._td.name
        self.cache_base = os.path.join(self.root, "xdg")
        self.cache_path = os.path.join(
            self.cache_base, "gmk", f"highway-{highway.VERSION}"
        )
        self._fp = mock.patch.dict(highway.FILES, _SYNTH_FILES, clear=True)
        self._fp.start()

    def tearDown(self) -> None:
        self._fp.stop()
        self._td.cleanup()

    def _env(self, **extra: str) -> dict[str, str]:
        return _clean_env(XDG_CACHE_HOME=self.cache_base, **extra)

    def _urlopen_for(self, payload: dict[str, bytes]):
        def _fake(req, timeout=None):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            for rel, data in payload.items():
                if url == highway.URL + rel:
                    return _FakeResp(data)
            raise AssertionError(f"Unexpected URL: {url}")

        return _fake


class TestHighwayCacheDir(unittest.TestCase):
    def test_cache_dir_gmk_highway_dir_override(self) -> None:
        custom = os.path.join(os.sep, "tmp", "custom-hwy")
        with mock.patch.dict(os.environ, _clean_env(GMK_HIGHWAY_DIR=custom), clear=True):
            self.assertEqual(highway.cache_dir(), custom)

    def test_cache_dir_posix_xdg_cache_home(self) -> None:
        xdg = os.path.join(os.sep, "tmp", "xdg-cache")
        with mock.patch.object(os, "name", "posix"), mock.patch.dict(
            os.environ, _clean_env(XDG_CACHE_HOME=xdg), clear=True
        ):
            self.assertEqual(
                highway.cache_dir(),
                os.path.join(xdg, "gmk", f"highway-{highway.VERSION}"),
            )

    def test_cache_dir_posix_default_home_cache(self) -> None:
        fake_home = os.path.join(os.sep, "tmp", "fake-home")
        with (
            mock.patch.object(os, "name", "posix"),
            mock.patch.object(os.path, "expanduser", return_value=fake_home),
            mock.patch.dict(os.environ, _clean_env(), clear=True),
        ):
            self.assertEqual(
                highway.cache_dir(),
                os.path.join(fake_home, ".cache", "gmk", f"highway-{highway.VERSION}"),
            )

    def test_cache_dir_nt_localappdata(self) -> None:
        local = os.path.join("C:", "Users", "dev", "AppData", "Local")
        with mock.patch.object(os, "name", "nt"), mock.patch.dict(
            os.environ, _clean_env(LOCALAPPDATA=local), clear=True
        ):
            self.assertEqual(
                highway.cache_dir(),
                os.path.join(local, "gmk", f"highway-{highway.VERSION}"),
            )


class TestHighwayFilesAndPlace(_HighwayCase):
    def test_problems_missing_files(self) -> None:
        empty = os.path.join(self.root, "empty")
        os.makedirs(empty)
        probs = highway.problems(empty)
        self.assertEqual(len(probs), len(_SYNTH_FILES))
        for rel in _SYNTH_FILES:
            self.assertIn(f"{rel} missing", probs)

    def test_problems_hash_mismatch(self) -> None:
        bad_dir = os.path.join(self.root, "bad")
        _write_tree(bad_dir, {"hwy/highway.h": b"corrupted", "LICENSE": _LIC_DATA})
        self.assertEqual(
            highway.problems(bad_dir),
            ["hwy/highway.h differs from the pinned release"],
        )

    def test_problems_all_valid_empty(self) -> None:
        good_dir = os.path.join(self.root, "good")
        _write_tree(good_dir, _SYNTH_DATA)
        self.assertEqual(highway.problems(good_dir), [])

    def test_copy_places_files_and_maps_license(self) -> None:
        src, dst = os.path.join(self.root, "src"), os.path.join(self.root, "dst")
        _write_tree(src, _SYNTH_DATA)
        highway._copy(src, dst)
        with open(os.path.join(dst, "hwy", "highway.h"), "rb") as fh:
            self.assertEqual(fh.read(), _HWY_DATA)
        with open(os.path.join(dst, "hwy", "LICENSE"), "rb") as fh:
            self.assertEqual(fh.read(), _LIC_DATA)

    def test_place_no_tube_bits_returns_false_silently(self) -> None:
        outdir = os.path.join(self.root, "out-notube")
        os.makedirs(outdir)
        out, err = io.StringIO(), io.StringIO()
        non_tube_mask = ~highway.TUBES & 0xFFFF
        with (
            mock.patch.object(highway, "cache_dir") as mock_cd,
            mock.patch("urllib.request.urlopen") as mock_open,
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            self.assertFalse(highway.place(outdir, 0))
            self.assertFalse(highway.place(outdir, non_tube_mask))
        mock_cd.assert_not_called()
        mock_open.assert_not_called()
        self.assertEqual((out.getvalue(), err.getvalue()), ("", ""))
        self.assertEqual(os.listdir(outdir), [])

    def test_place_with_tube_bit_copies_when_cached(self) -> None:
        _write_tree(self.cache_path, _SYNTH_DATA)
        with mock.patch.object(os, "name", "posix"), mock.patch.dict(
            os.environ, self._env(), clear=True
        ):
            for kind_bit in (1 << 4, 1 << 9):
                outdir = os.path.join(self.root, f"out-{kind_bit}")
                os.makedirs(outdir)
                self.assertTrue(highway.place(outdir, kind_bit))
                self.assertTrue(os.path.isfile(os.path.join(outdir, "hwy", "highway.h")))
                self.assertTrue(os.path.isfile(os.path.join(outdir, "hwy", "LICENSE")))

    def test_place_with_tube_bit_warns_when_cache_missing(self) -> None:
        outdir = os.path.join(self.root, "out-miss")
        os.makedirs(outdir)
        out = io.StringIO()
        with (
            mock.patch.object(os, "name", "posix"),
            mock.patch.dict(os.environ, self._env(), clear=True),
            contextlib.redirect_stdout(out),
        ):
            res = highway.place(outdir, 1 << 4)
        self.assertFalse(res)
        self.assertIn("WARN tube kernel off", out.getvalue())


class TestHighwayFetchAndCli(_HighwayCase):
    def test_fetch_success_populates_cache_and_sets_ua(self) -> None:
        seen_uas: list[str] = []

        def _fake(req, timeout=None):
            seen_uas.append(req.get_header("User-agent"))
            return _FakeResp(_SYNTH_DATA[req.full_url[len(highway.URL) :]])

        with (
            mock.patch.object(os, "name", "posix"),
            mock.patch.dict(os.environ, self._env(), clear=True),
            mock.patch("urllib.request.urlopen", side_effect=_fake),
            mock.patch("time.sleep") as mock_sleep,
        ):
            dest = highway.fetch()
        self.assertEqual(dest, self.cache_path)
        self.assertEqual(highway.problems(dest), [])
        self.assertEqual(seen_uas, [f"gmk-highway-fetch/{highway.VERSION}"] * 2)
        mock_sleep.assert_not_called()

    def test_fetch_already_cached_fast_path_skips_network(self) -> None:
        _write_tree(self.cache_path, _SYNTH_DATA)
        with (
            mock.patch.object(os, "name", "posix"),
            mock.patch.dict(os.environ, self._env(), clear=True),
            mock.patch("urllib.request.urlopen") as mock_open,
            mock.patch("time.sleep") as mock_sleep,
        ):
            self.assertEqual(highway.fetch(), self.cache_path)
        mock_open.assert_not_called()
        mock_sleep.assert_not_called()

    def test_fetch_retries_transient_oserror_then_succeeds(self) -> None:
        calls = {"hwy/highway.h": 0, "LICENSE": 0}

        def _fake(req, timeout=None):
            rel = req.full_url[len(highway.URL) :]
            calls[rel] += 1
            if rel == "hwy/highway.h" and calls[rel] <= 2:
                raise urllib.error.URLError("transient reset")
            return _FakeResp(_SYNTH_DATA[rel])

        with (
            mock.patch.object(os, "name", "posix"),
            mock.patch.dict(os.environ, self._env(), clear=True),
            mock.patch("urllib.request.urlopen", side_effect=_fake),
            mock.patch("time.sleep") as mock_sleep,
        ):
            dest = highway.fetch()
        self.assertEqual(highway.problems(dest), [])
        self.assertEqual(calls["hwy/highway.h"], 3)
        self.assertEqual(mock_sleep.call_args_list, [mock.call(1.0), mock.call(2.0)])

    def test_fetch_exhausted_retries_raises_system_exit(self) -> None:
        with (
            mock.patch.object(os, "name", "posix"),
            mock.patch.dict(os.environ, self._env(), clear=True),
            mock.patch(
                "urllib.request.urlopen", side_effect=urllib.error.URLError("offline")
            ) as mock_open,
            mock.patch("time.sleep") as mock_sleep,
        ):
            with self.assertRaises(SystemExit) as cm:
                highway.fetch()
        self.assertIn("FAIL highway fetch", str(cm.exception))
        self.assertEqual(mock_open.call_count, 3)
        self.assertEqual(mock_sleep.call_args_list, [mock.call(1.0), mock.call(2.0)])
        self.assertFalse(os.path.exists(self.cache_path))

    def test_fetch_bad_sha256_raises_system_exit_no_write(self) -> None:
        target = os.path.join(self.cache_path, "hwy", "highway.h")
        bad_payload = {"hwy/highway.h": b"tampered bytes", "LICENSE": _LIC_DATA}
        with (
            mock.patch.object(os, "name", "posix"),
            mock.patch.dict(os.environ, self._env(), clear=True),
            mock.patch("urllib.request.urlopen", side_effect=self._urlopen_for(bad_payload)),
            mock.patch("time.sleep"),
        ):
            with self.assertRaises(SystemExit) as cm:
                highway.fetch()
        self.assertIn("sha256", str(cm.exception))
        self.assertFalse(os.path.exists(target))
        self.assertFalse(os.path.exists(self.cache_path))

    def test_fetch_bad_sha256_does_not_overwrite_existing_file(self) -> None:
        stale = b"old stale content"
        _write_tree(self.cache_path, {"hwy/highway.h": stale, "LICENSE": _LIC_DATA})
        bad_payload = {"hwy/highway.h": b"tampered bytes", "LICENSE": _LIC_DATA}
        with (
            mock.patch.object(os, "name", "posix"),
            mock.patch.dict(os.environ, self._env(), clear=True),
            mock.patch("urllib.request.urlopen", side_effect=self._urlopen_for(bad_payload)),
            mock.patch("time.sleep"),
        ):
            with self.assertRaises(SystemExit) as cm:
                highway.fetch()
        self.assertIn("sha256", str(cm.exception))
        with open(os.path.join(self.cache_path, "hwy", "highway.h"), "rb") as fh:
            self.assertEqual(fh.read(), stale)

    def test_fetch_gmk_highway_dir_invalid_fails_without_network(self) -> None:
        bad_dir = os.path.join(self.root, "override-missing")
        os.makedirs(bad_dir)
        with (
            mock.patch.dict(os.environ, self._env(GMK_HIGHWAY_DIR=bad_dir), clear=True),
            mock.patch("urllib.request.urlopen") as mock_open,
        ):
            with self.assertRaises(SystemExit) as cm:
                highway.fetch()
        self.assertIn("GMK_HIGHWAY_DIR", str(cm.exception))
        mock_open.assert_not_called()

    def test_cmd_highway_status_missing_and_present(self) -> None:
        with mock.patch.object(os, "name", "posix"), mock.patch.dict(
            os.environ, self._env(), clear=True
        ):
            out_miss = io.StringIO()
            with contextlib.redirect_stdout(out_miss):
                highway.cmd_highway([])
            self.assertIn("not present", out_miss.getvalue())

            _write_tree(self.cache_path, _SYNTH_DATA)
            out_ok = io.StringIO()
            with contextlib.redirect_stdout(out_ok):
                highway.cmd_highway(["status"])
            self.assertIn("present 2 files", out_ok.getvalue())

    def test_cmd_highway_fetch_prints_pass(self) -> None:
        out = io.StringIO()
        with (
            mock.patch.object(os, "name", "posix"),
            mock.patch.dict(os.environ, self._env(), clear=True),
            mock.patch("urllib.request.urlopen", side_effect=self._urlopen_for(_SYNTH_DATA)),
            mock.patch("time.sleep"),
            contextlib.redirect_stdout(out),
        ):
            highway.cmd_highway(["fetch"])
        self.assertIn("PASS 2 files", out.getvalue())

    def test_cmd_highway_bad_args_raises_system_exit(self) -> None:
        for argv in (["bogus"], ["status", "extra"]):
            with self.assertRaises(SystemExit) as cm:
                highway.cmd_highway(argv)
            self.assertIn("usage: gmk.py highway fetch|status", str(cm.exception))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
