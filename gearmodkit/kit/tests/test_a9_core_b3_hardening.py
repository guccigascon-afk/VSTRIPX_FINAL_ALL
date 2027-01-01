"""TDD hardening tests for A9-CORE-B3: tablegen.py, digitize.py, wrapper_gate.py."""
import io
import math
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

TOOLS_DIR = str(Path(__file__).resolve().parents[1] / "tools")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import digitize, tablegen  # noqa: E402
from gmk.gate import wrapper_gate  # noqa: E402


def _valid_basis():
    return {
        "k": 1,
        "r": 1,
        "p0": np.array([1.0]),
        "i0": np.array([0.0]),
        "B": np.array([[1.0]]),
        "W": np.array([[1.0]]),
        "G": np.array([[0.5]]),
        "R": np.array([[0.1]]),
        "RT": np.array([[0.2]]),
        "lo": np.array([-1.0]),
        "hi": np.array([1.0]),
    }


def _write_basis_files(td, nv=1, ns=1, n_samples=16, fill_nan=False, zero_dp=False, zero_dd=False):
    k_path = Path(td) / "k"
    m_path = Path(td) / "mats"
    K = np.eye(nv, dtype=np.float64) * 0.1
    v0 = np.zeros(nv, dtype=np.float64)
    i0 = np.zeros(nv, dtype=np.float64)
    J0 = np.eye(nv, dtype=np.float64) * 0.2
    header = np.array([float(nv), float(ns)], dtype=np.float64)

    rows = []
    for idx in range(n_samples):
        val = 0.0 if zero_dp else float(idx + 1) * 0.01
        v = np.full(nv, val, dtype=np.float64)
        cur = np.full(nv, val * 0.2, dtype=np.float64)
        j_mat = J0.copy() if zero_dd else (J0 + (idx % 3) * 0.05 * np.eye(nv))
        rows.append(np.concatenate([v, cur, j_mat.ravel()]))
    X = np.concatenate(rows) if rows else np.array([], dtype=np.float64)
    k_arr = np.concatenate([header, K.ravel(), v0, i0, J0.ravel(), X])
    if fill_nan:
        k_arr[-1] = np.nan
    k_path.write_bytes(k_arr.tobytes())

    SU = np.zeros((ns, ns), dtype=np.float64)
    SN = np.zeros((ns, nv), dtype=np.float64)
    DU = np.zeros(ns, dtype=np.float64)
    DN = np.ones(nv, dtype=np.float64) * 0.5
    PU = np.zeros((nv, ns), dtype=np.float64)
    w_arr = np.concatenate([SU.ravel(), SN.ravel(), DU, DN, PU.ravel()])
    m_path.write_bytes(w_arr.tobytes())
    return str(k_path), str(m_path)


class TestTablegenHardening(unittest.TestCase):
    def test_a9_c1_literal_rejects_non_finite_fs(self):
        b = _valid_basis()
        for bad_fs in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaisesRegex(ValueError, "non-finite"):
                tablegen.literal(bad_fs, 16, b)

    def test_a9_c1_literal_rejects_non_finite_array_entry(self):
        for key in ("p0", "i0", "B", "W", "G", "R", "RT", "lo", "hi"):
            for bad_val in (float("nan"), float("inf"), float("-inf")):
                b = _valid_basis()
                b[key] = np.array([bad_val], dtype=np.float64)
                with self.assertRaisesRegex(ValueError, "non-finite"):
                    tablegen.literal(48000.0, 16, b)

    def test_a9_c1_literal_accepts_finite(self):
        lit = tablegen.literal(48000.0, 16, _valid_basis())
        self.assertTrue(lit.startswith("{48000.0,16,1,1,"))

    def test_a9_c2_basis_rejects_truncated_header(self):
        with tempfile.TemporaryDirectory() as td:
            k_path = Path(td) / "k"
            m_path = Path(td) / "mats"
            k_path.write_bytes(np.array([1.0], dtype=np.float64).tobytes())
            m_path.write_bytes(np.array([], dtype=np.float64).tobytes())
            with self.assertRaises(ValueError):
                tablegen._basis(str(k_path), str(m_path), 48000.0, 1, 1)

    def test_a9_c2_basis_rejects_non_finite_dump(self):
        with tempfile.TemporaryDirectory() as td:
            kf, mf = _write_basis_files(td, fill_nan=True)
            with self.assertRaises(ValueError):
                tablegen._basis(kf, mf, 48000.0, 1, 1)

    def test_a9_c2_basis_rejects_invalid_nv_or_ns(self):
        with tempfile.TemporaryDirectory() as td:
            kf, mf = _write_basis_files(td, nv=0, ns=1)
            with self.assertRaises(ValueError):
                tablegen._basis(kf, mf, 48000.0, 1, 1)
            k_path = Path(td) / "k_neg_ns"
            k_path.write_bytes(np.array([1.0, -1.0], dtype=np.float64).tobytes())
            with self.assertRaises(ValueError):
                tablegen._basis(str(k_path), mf, 48000.0, 1, 1)

    def test_a9_c2_basis_rejects_empty_x(self):
        with tempfile.TemporaryDirectory() as td:
            kf, mf = _write_basis_files(td, n_samples=0)
            with self.assertRaises(ValueError):
                tablegen._basis(kf, mf, 48000.0, 1, 1)

    def test_a9_c2_basis_rejects_zero_dp_singular_value(self):
        with tempfile.TemporaryDirectory() as td:
            kf, mf = _write_basis_files(td, zero_dp=True)
            with self.assertRaises(ValueError):
                tablegen._basis(kf, mf, 48000.0, 1, 1)

    def test_a9_c2_basis_rejects_zero_sensitivity_eigenvalue(self):
        with tempfile.TemporaryDirectory() as td:
            kf, mf = _write_basis_files(td, zero_dd=True)
            with self.assertRaises(ValueError):
                tablegen._basis(kf, mf, 48000.0, 1, 1)

    def test_a9_c3_cc_wraps_oserror_as_runtime_error(self):
        with mock.patch("gmk.cache.enabled", return_value=False):
            with mock.patch.object(subprocess, "run", side_effect=OSError("no exec")):
                with self.assertRaises(RuntimeError):
                    tablegen._cc("g++", "/tmp/a.cpp", "/tmp/a.out", "/tmp")

    def test_a9_c3_make_handles_dump_oserror_and_nan_nmr(self):
        logs = []
        with tempfile.TemporaryDirectory() as td:
            hdr_dir = Path(td) / "hdr"
            hdr_dir.mkdir()
            with mock.patch.object(tablegen, "compiler", return_value="g++"):
                with mock.patch.object(tablegen, "_cc"):
                    with mock.patch.object(tablegen, "train_signals", return_value=[np.zeros(4)]):
                        with mock.patch.object(subprocess, "run", side_effect=OSError("boom")):
                            res = tablegen.make(
                                lambda _: str(hdr_dir), "ns", 0, [48000.0], 1, 1, 8, 1.0, log=logs.append
                            )
            self.assertEqual(res, {})
            self.assertTrue(any("WARN" in line for line in logs))

        logs_nmr = []
        with tempfile.TemporaryDirectory() as td:
            hdr_dir = Path(td) / "hdr"
            hdr_dir.mkdir()

            def fake_run(cmd, **_kwargs):
                exe_name = os.path.basename(cmd[0])
                if exe_name == "dump":
                    Path(cmd[2]).write_bytes(np.zeros(32, dtype=np.float64).tobytes())
                    Path(cmd[3]).write_bytes(np.zeros(8, dtype=np.float64).tobytes())
                elif exe_name == "run":
                    for idx in range(2, len(cmd), 2):
                        inp = np.fromfile(cmd[idx], dtype=np.float64)
                        Path(cmd[idx + 1]).write_bytes(np.concatenate([inp, inp]).tobytes())
                return subprocess.CompletedProcess(cmd, 0, "", "")

            with mock.patch.object(tablegen, "compiler", return_value="g++"):
                with mock.patch.object(tablegen, "_cc"):
                    with mock.patch.object(tablegen, "train_signals", return_value=[np.zeros(4)]):
                        with mock.patch.object(tablegen, "val_signals", return_value={"s": np.zeros(8)}):
                            with mock.patch.object(
                                tablegen,
                                "_basis",
                                return_value={**_valid_basis(), "axes_db": [0]},
                            ):
                                with mock.patch.object(tablegen, "frames_nmr", return_value=(float("nan"), 0.0)):
                                    with mock.patch.object(subprocess, "run", side_effect=fake_run):
                                        res = tablegen.make(
                                            lambda _: str(hdr_dir),
                                            "ns",
                                            0,
                                            [48000.0],
                                            1,
                                            1,
                                            8,
                                            1.0,
                                            log=logs_nmr.append,
                                        )
            self.assertEqual(res, {})
            self.assertTrue(any("FAIL" in line for line in logs_nmr))


class TestDigitizeHardening(unittest.TestCase):
    def test_a9_c4_missing_flag_value_exits_2(self):
        for flag in ("--wpd-dir", "--src", "--page"):
            err = io.StringIO()
            with redirect_stderr(err):
                with self.assertRaises(SystemExit) as ctx:
                    digitize.cmd_digitize(["run", flag])
            self.assertEqual(ctx.exception.code, 2)
            self.assertIn(f"FAIL digitize: {flag} requires a value", err.getvalue())

    def test_a9_c5_subprocess_oserror_exits_1(self):
        err = io.StringIO()
        with mock.patch("shutil.which", return_value="/usr/bin/node"):
            with mock.patch.object(digitize, "find_wpd_cli", return_value="/tmp/wpd/scripts/digitize/cli.js"):
                with mock.patch.object(subprocess, "run", side_effect=OSError("bad exec")):
                    with redirect_stderr(err):
                        with self.assertRaises(SystemExit) as ctx:
                            digitize.cmd_digitize(["vectors", "a.pdf"])
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("FAIL digitize: failed to launch node", err.getvalue())

    def test_a9_c6_run_parses_out_equals_form(self):
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "out_eq"
            out_dir.mkdir()
            overlay = out_dir / "overlay.png"
            overlay.write_bytes(b"png")
            out_buf = io.StringIO()
            with mock.patch("shutil.which", return_value="/usr/bin/node"):
                with mock.patch.object(digitize, "find_wpd_cli", return_value="/tmp/wpd/scripts/digitize/cli.js"):
                    with mock.patch.object(
                        subprocess,
                        "run",
                        return_value=subprocess.CompletedProcess(["node"], 0),
                    ):
                        with redirect_stdout(out_buf):
                            rc = digitize.cmd_digitize(["run", f"--out={out_dir}", "--require-overlay"])
            self.assertEqual(rc, 0)
            self.assertIn(str(overlay), out_buf.getvalue())


class TestWrapperGateHardening(unittest.TestCase):
    def test_a9_c7_validate_wrapper_handles_missing_kit_files(self):
        body = (
            "PLUGIN = ENGINE to the last bit: 1 settings of 1 control(s), stereo and mono, latency 0\n"
            "KNOBS do what their names say: bypass, 1 settings away from the defaults\n"
            "DAW TORTURE: 4 session(s) of 24 step(s), 1 mode(s): clean\n"
            "# daw_torture sha256 deadbeef\n"
            "# callback_rt (rc 0)\n"
            "# callback_rt sha256 cafebabe\n"
            "=> PASS\n"
        )
        with mock.patch.object(wrapper_gate, "torture_sha", side_effect=FileNotFoundError("no daw_torture.cpp")):
            with mock.patch.object(wrapper_gate, "harness_sha", side_effect=FileNotFoundError("no callback_rt.cpp")):
                errs = wrapper_gate._validate_wrapper(body, "evidence/wrapper.txt")
        self.assertTrue(any("daw_torture" in e for e in errs))
        self.assertTrue(any("callback_rt" in e for e in errs))

    def test_a9_c8_wrapper_gate_rejects_empty_stamp_when_cur_dsp_empty(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ev = root / "evidence"
            ev.mkdir()
            (root / "CompModel.h").write_text("// GMK_DK_BRIDGE\n", encoding="utf-8")
            (ev / "wrapper.txt").write_text(
                "PLUGIN = ENGINE to the last bit: 1 settings of 1 control(s), stereo and mono, latency 0\n"
                "KNOBS do what their names say: bypass, 1 settings away from the defaults\n"
                "DAW TORTURE: 4 session(s) of 24 step(s), 1 mode(s): clean\n"
                "# daw_torture sha256 00000000\n"
                "# callback_rt (rc 0)\n"
                "# callback_rt sha256 11111111\n"
                "# vst3 foo.vst3 sha256 0123456789abcdef\n"
                "=> PASS\n",
                encoding="utf-8",
            )
            with mock.patch.object(wrapper_gate, "HARNESS", [str(root / "CompModel.h")]):
                with mock.patch.object(wrapper_gate, "torture_sha", return_value="00000000"):
                    with mock.patch.object(wrapper_gate, "harness_sha", return_value="11111111"):
                        with mock.patch.object(wrapper_gate, "hph_files", return_value=([], [])):
                            with mock.patch.object(wrapper_gate, "parse_dsp_stamp", return_value={}):
                                n, bad = wrapper_gate._wrapper_gate(str(root), cur_dsp={})
            self.assertEqual(n, 1)
            self.assertTrue(any("STALE" in line for line in bad))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
