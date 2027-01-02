#!/usr/bin/env python3
"""Stdlib unit tests for gmk.dk.sensitivity (no numpy, scipy, or ngspice)."""
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk.dk import sensitivity as sen  # noqa: E402


def _make_result(**overrides):
    base = {
        "net": "amp.net",
        "net_sha": "deadbeef",
        "models": "lib.mod",
        "levels": [-20, 0, 10],
        "f": 1000.0,
        "limit_db": -60.0,
        "seconds": 0.03,
        "checked_seconds": 1.5,
        "already": [],
        "already_db": None,
        "nv": 9,
        "bucket": sen.BUCKETS[2],
        "core": [],
        "core_ports": 0,
        "parts": [
            {"ref": "D1", "ports": 1, "db": [-80.0, -72.5, -65.0], "worst_db": -65.0},
            {"ref": "Q1", "ports": 2, "db": [-40.0, -30.0, -20.0], "worst_db": -20.0},
        ],
        "linearize": ["D1"],
        "joint_db": -64.2,
        "nv_after": 8,
        "bucket_after": sen.BUCKETS[1],
    }
    base.update(overrides)
    return base


class TestConstants(unittest.TestCase):
    def test_edges_and_buckets_aligned(self):
        self.assertEqual(sen.EDGES, (0, 8, 16, 20, 32))
        self.assertEqual(len(sen.BUCKETS), len(sen.EDGES) + 1)
        self.assertEqual(sen.FLOOR_DB, -300.0)
        self.assertEqual(sen.PORT_DRIFT, 0.01)
        self.assertIn("--linearize", sen.DEFAULTS)
        self.assertIn("--limit", sen.DEFAULTS)


class TestBucket(unittest.TestCase):
    def test_exact_boundaries(self):
        # Kills mutant sensitivity.py:29 (`nv > e` -> `nv >= e`)
        cases = [
            (0, 0),
            (1, 1),
            (7, 1),
            (8, 1),
            (9, 2),
            (15, 2),
            (16, 2),
            (17, 3),
            (20, 3),
            (21, 4),
            (32, 4),
            (33, 5),
            (100, 5),
        ]
        for nv, expected_k in cases:
            with self.subTest(nv=nv):
                k, text = sen.bucket(nv)
                self.assertEqual(k, expected_k)
                self.assertEqual(text, sen.BUCKETS[expected_k])

    def test_invalid_inputs_raise_value_error(self):
        for bad in (-1, -100, 0.0, 8.0, 8.5, "8", "0", None, [], {}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    sen.bucket(bad)


class TestRecord(unittest.TestCase):
    def _stub(self, n_calls=None):
        calls = []

        def newton(*args, **kwargs):
            calls.append(("newton", args, kwargs))
            return (args[0], "ok-n")

        def source_step(*args, **kwargs):
            calls.append(("source_step", args, kwargs))
            return (args[0], "ok-s")

        stub = types.SimpleNamespace(
            stats={"samples": 0},
            newton=newton,
            source_step=source_step,
        )
        return stub, calls

    def test_sequential_recording_and_return_passthrough(self):
        M, calls = self._stub()
        V = sen._record(M)
        self.assertEqual(V, [])

        M.stats["samples"] = 0
        r0 = M.newton([0.1, 0.2], tol=1e-9)
        self.assertEqual(r0, ([0.1, 0.2], "ok-n"))

        M.stats["samples"] = 1
        r1 = M.source_step([0.3, 0.4], steps=4)
        self.assertEqual(r1, ([0.3, 0.4], "ok-s"))

        self.assertEqual(V, [[0.1, 0.2], [0.3, 0.4]])
        self.assertEqual(calls[0], ("newton", ([0.1, 0.2],), {"tol": 1e-9}))
        self.assertEqual(calls[1], ("source_step", ([0.3, 0.4],), {"steps": 4}))

    def test_retry_rollback_same_sample_index(self):
        # Kills mutant sensitivity.py:51 (drop `del V[M.stats['samples']:]`)
        M, _ = self._stub()
        V = sen._record(M)

        M.stats["samples"] = 0
        M.newton([1.0])
        M.stats["samples"] = 1
        M.newton([2.0])  # rejected attempt at sample 1
        M.newton([2.5])  # retry at same M.stats['samples'] == 1

        self.assertEqual(len(V), 2)
        self.assertEqual(V, [[1.0], [2.5]])

    def test_retry_rollback_across_source_step_and_multi_tail(self):
        M, _ = self._stub()
        V = sen._record(M)

        for i in range(4):
            M.stats["samples"] = i
            M.newton([float(i)])
        self.assertEqual(len(V), 4)

        # Roll back from 4 entries to sample 1 via source_step
        M.stats["samples"] = 1
        M.source_step([9.9])
        self.assertEqual(len(V), 2)
        self.assertEqual(V, [[0.0], [9.9]])


class TestReport(unittest.TestCase):
    def test_normal_populated_bucket_transition(self):
        lines = sen.report(_make_result())
        text = "\n".join(lines)
        self.assertIn("# dk sensitivity amp.net sha256 deadbeef | 1000 Hz", text)
        self.assertIn("limit -60", text)
        self.assertIn("full circuit: 9 ports (9..16 ports, stride 16)", text)
        self.assertIn("D1", text)
        self.assertIn("-72.5", text)
        self.assertIn("=> try --linearize D1: together -64.2 dB, 9 -> 8 ports", text)
        self.assertIn("9..16 ports, stride 16 -> 1..8 ports, stride 8", text)
        self.assertIn("os-pick --linearize", text)

    def test_same_stride_class(self):
        r = _make_result(
            nv=8,
            bucket=sen.BUCKETS[1],
            nv_after=6,
            bucket_after=sen.BUCKETS[1],
        )
        text = "\n".join(sen.report(r))
        self.assertIn("same stride class (1..8 ports, stride 8)", text)

    def test_empty_linearize_without_already(self):
        r = _make_result(linearize=[], joint_db=None, nv_after=9, bucket_after=sen.BUCKETS[2])
        lines = sen.report(r)
        self.assertEqual(lines[-1], "=> every part is needed at this limit")

    def test_empty_linearize_with_already_not_solved(self):
        r = _make_result(
            already=["Q2"],
            already_db=None,
            linearize=[],
            joint_db=None,
            nv_after=9,
            bucket_after=sen.BUCKETS[2],
        )
        lines = sen.report(r)
        text = "\n".join(lines)
        self.assertIn("Q2 alone (from --linearize, in every line below): NOT SOLVED", text)
        self.assertEqual(lines[-1], "=> nothing more fits under this limit")

    def test_already_with_numeric_db_and_core_and_unsolved_part(self):
        r = _make_result(
            already=["Q2"],
            already_db=-72.34,
            core=["T1", "T2"],
            core_ports=4,
            parts=[
                {"ref": "LONG_PART_NAME", "ports": 1, "db": None, "worst_db": None},
                {"ref": "D1", "ports": 1, "db": [-80.0, -70.0, -65.0], "worst_db": -65.0},
            ],
        )
        text = "\n".join(sen.report(r))
        self.assertIn("4 in transformer cores (T1, T2), which stay", text)
        self.assertIn("Q2 alone (from --linearize, in every line below): -72.3 dB", text)
        self.assertIn("LONG_PART_NAME", text)
        self.assertIn("NOT SOLVED without its curve: keep it", text)


class TestMain(unittest.TestCase):
    def test_help_flags(self):
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    sen.main([flag])
                self.assertIn("gmk.py dk sensitivity", buf.getvalue())

    def test_missing_required_flags_exit(self):
        cases = [
            [],
            ["amp.net"],
            ["amp.net", "--in", "IN", "--out", "OUT"],
            ["amp.net", "--models", "lib.mod", "--out", "OUT"],
            ["amp.net", "--models", "lib.mod", "--in", "IN"],
            ["--unknown", "--models", "lib.mod", "--in", "IN", "--out", "OUT"],
            ["a.net", "b.net", "--models", "lib.mod", "--in", "IN", "--out", "OUT"],
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as ctx:
                        sen.main(argv)
                self.assertEqual(ctx.exception.code, 2)

    def test_missing_files_exit(self):
        with tempfile.TemporaryDirectory() as td:
            net = pathlib.Path(td) / "a.net"
            mod = pathlib.Path(td) / "m.mod"
            net.write_text(".end\n", encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                with self.assertRaises(SystemExit) as ctx:
                    sen.main([str(net), "--models", str(mod), "--in", "IN", "--out", "OUT"])
            self.assertEqual(ctx.exception.code, 2)
            self.assertIn("no such file", err.getvalue())

            mod.write_text("* empty\n", encoding="utf-8")
            missing_net = pathlib.Path(td) / "missing.net"
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                with self.assertRaises(SystemExit) as ctx:
                    sen.main([str(missing_net), "--models", str(mod), "--in", "IN", "--out", "OUT"])
            self.assertEqual(ctx.exception.code, 2)
            self.assertIn("no such file", err.getvalue())

    def test_json_output_schema(self):
        fake = _make_result()
        with tempfile.TemporaryDirectory() as td:
            net = pathlib.Path(td) / "a.net"
            mod = pathlib.Path(td) / "m.mod"
            net.write_text(".end\n", encoding="utf-8")
            mod.write_text("* empty\n", encoding="utf-8")
            buf = io.StringIO()
            with mock.patch.object(sen, "measure", return_value=fake) as m_meas:
                with contextlib.redirect_stdout(buf):
                    sen.main([str(net), "--models", str(mod), "--in", "IN", "--out", "OUT", "--json"])
            m_meas.assert_called_once()
            data = json.loads(buf.getvalue())
            self.assertEqual(data["schema_version"], 1)
            self.assertEqual(data["tool"], "gmk")
            self.assertEqual(data["command"], "dk-sensitivity")
            self.assertTrue(data["pass"])
            self.assertEqual(data["status"], "MEASURED")
            self.assertEqual(data["exit_code"], 0)
            for key, val in fake.items():
                self.assertEqual(data[key], val)

    def test_text_output_matches_report(self):
        fake = _make_result()
        with tempfile.TemporaryDirectory() as td:
            net = pathlib.Path(td) / "a.net"
            mod = pathlib.Path(td) / "m.mod"
            net.write_text(".end\n", encoding="utf-8")
            mod.write_text("* empty\n", encoding="utf-8")
            buf = io.StringIO()
            with mock.patch.object(sen, "measure", return_value=fake):
                with contextlib.redirect_stdout(buf):
                    sen.main([str(net), "--models", str(mod), "--in", "IN", "--out", "OUT"])
            self.assertEqual(buf.getvalue(), "\n".join(sen.report(fake)) + "\n")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
