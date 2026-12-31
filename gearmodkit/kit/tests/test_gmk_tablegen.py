"""Deterministic offline unit tests for gmk.tablegen (no compiler required)."""
import os
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

import numpy as np

KIT_TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools"))
if KIT_TOOLS not in sys.path:
    sys.path.insert(0, KIT_TOOLS)

from gmk import tablegen as tg


def _fake_scipy_signal():
    mod = types.ModuleType("scipy.signal")
    mod.butter = lambda order, wn, btype="lp", fs=None, output="sos": np.array([[1.0, 0.0, 0.0, 1.0, 0.0, 0.0]])
    mod.sosfilt = lambda sos, x: np.asarray(x, dtype=float)
    return mod


def _write_basis_files(td, nv=2, ns=2, n_samples=14, rank_one=False):
    rng = np.random.default_rng(7)
    K, J0 = 0.2 * np.eye(nv), 0.1 * np.eye(nv)
    z0 = np.zeros(nv)
    hdr = np.concatenate(([float(nv), float(ns)], K.ravel(), z0, z0, J0.ravel()))
    rows = []
    for _ in range(n_samples):
        if rank_one:
            s = rng.normal()
            v, i = np.array([s, 0.0])[:nv], np.array([0.05 * s, 0.0])[:nv]
        else:
            v = rng.normal(scale=0.5, size=nv)
            i = 0.1 * v + rng.normal(scale=0.02, size=nv)
        rows.append(np.concatenate((v, i, (J0 + rng.normal(scale=0.03, size=(nv, nv))).ravel())))
    kf, mf = os.path.join(td, "k.bin"), os.path.join(td, "mats.bin")
    np.concatenate([hdr, *rows]).astype(np.float64).tofile(kf)
    SU, SN = 0.5 * np.eye(ns), rng.normal(scale=0.1, size=(ns, nv))
    DU, DN = np.full(ns, 0.2), rng.normal(scale=0.1, size=nv)
    PU = rng.normal(scale=0.1, size=(nv, ns))
    np.concatenate([SU.ravel(), SN.ravel(), DU.ravel(), DN.ravel(), PU.ravel()]).astype(np.float64).tofile(mf)
    return kf, mf


def _fake_basis(k=2, r=1):
    return {
        "k": k, "r": r, "p0": np.zeros(2), "i0": np.zeros(2),
        "B": np.eye(2, k), "W": np.eye(k, 2), "G": np.eye(2),
        "R": np.zeros((2, r)), "RT": np.zeros((r, 2)),
        "lo": np.array([-1.0] * k), "hi": np.array([1.0] * k),
        "axes_db": [0, -10],
    }


def _dump_ok(cmd):
    np.zeros(32, dtype=np.float64).tofile(cmd[2])
    np.zeros(32, dtype=np.float64).tofile(cmd[3])


def _run_make(rates, run_side_effect, nmr_ret=(-12.0, -9.0), basis_side_effect=None, sig_map=None):
    logs = []
    sig_map = {"sine": np.zeros(64, dtype=np.float64)} if sig_map is None else sig_map
    with tempfile.TemporaryDirectory() as hdr_dir:
        bpatch = (
            mock.patch.object(tg, "_basis", side_effect=basis_side_effect)
            if basis_side_effect is not None
            else mock.patch.object(tg, "_basis", return_value=_fake_basis())
        )
        with (
            mock.patch.object(tg, "compiler", return_value="/usr/bin/g++"),
            mock.patch.object(tg, "_cc"),
            mock.patch.object(tg, "train_signals", return_value=[np.zeros(16)]),
            mock.patch.object(tg, "val_signals", return_value=sig_map),
            mock.patch.object(tg, "GATE_DBFS", (0.0,)),
            mock.patch.object(tg, "frames_nmr", return_value=nmr_ret),
            mock.patch.object(tg.subprocess, "run", side_effect=run_side_effect),
            bpatch,
        ):
            res = tg.make(lambda _t: hdr_dir, "testns", 0, rates, 2, 1, 16, 1.0, log=logs.append)
    return res, logs


class TestTablegenHelpers(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(tg.TBL_NMR_DB, -6.0)
        self.assertEqual(tg.TBL_FRAME_DB, -3.0)

    def test_solve_rates_os6_edge_case(self):
        self.assertEqual(tg.solve_rates(6), [264600.0, 288000.0, 352800.0, 384000.0])

    def test_solve_rates_power_of_two(self):
        self.assertEqual(tg.solve_rates(2), [88200.0, 96000.0, 176400.0, 192000.0])
        for os_f in (4, 8):
            r = tg.solve_rates(os_f)
            self.assertEqual(r, sorted(set(r)))
            self.assertTrue(all(x > 0 for x in r))

    def test_compiler_resolution_and_none(self):
        with mock.patch.dict(os.environ, {"CXX": "mycxx"}, clear=False):
            with mock.patch.object(tg.shutil, "which", side_effect=lambda x: "/opt/mycxx" if x == "mycxx" else None):
                self.assertEqual(tg.compiler(), "/opt/mycxx")
        with mock.patch.dict(os.environ, {"CXX": ""}, clear=False):
            with mock.patch.object(tg.shutil, "which", side_effect=lambda x: "/usr/bin/g++" if x == "g++" else None):
                self.assertEqual(tg.compiler(), "/usr/bin/g++")
            with mock.patch.object(tg.shutil, "which", return_value=None):
                self.assertIsNone(tg.compiler())

    def test_cc_timeout_and_failure_paths(self):
        with tempfile.TemporaryDirectory() as td:
            src, exe = os.path.join(td, "a.cpp"), os.path.join(td, "a")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write("int main(){return 0;}")
            with mock.patch("gmk.cache.enabled", return_value=False):
                with mock.patch.object(tg.subprocess, "run", side_effect=subprocess.TimeoutExpired("g++", 120)):
                    with self.assertRaisesRegex(RuntimeError, "compile timed out"):
                        tg._cc("g++", src, exe, td)
                bad = subprocess.CompletedProcess(["g++"], 1, stdout="", stderr="syntax error")
                with mock.patch.object(tg.subprocess, "run", return_value=bad):
                    with self.assertRaisesRegex(RuntimeError, "compile failed: syntax error"):
                        tg._cc("g++", src, exe, td)
                ok = subprocess.CompletedProcess(["g++"], 0, stdout="", stderr="")
                with mock.patch.object(tg.subprocess, "run", return_value=ok):
                    tg._cc("g++", src, exe, td)

    def test_train_signals_count_length_and_scaling(self):
        from gmk.ospick import MUSIC, SINES
        s2 = tg.train_signals(48000.0, 2.0)
        self.assertEqual(len(s2), (len(MUSIC) + len(SINES) + 3) * len(tg.TRAIN_DBFS))
        n_exp = int(32000 * 48000.0 / 96000)
        for s in s2:
            self.assertEqual(len(s), n_exp)
            self.assertTrue(np.all(np.isfinite(s)))
        np.testing.assert_allclose(s2[-1], 2.0 * tg.train_signals(48000.0, 1.0)[-1], rtol=1e-12)

    def test_val_signals_structure_and_finiteness(self):
        from gmk.ospick import MUSIC
        fake_ss = _fake_scipy_signal()
        fake_sp = types.ModuleType("scipy")
        fake_sp.signal = fake_ss
        try:
            import scipy.signal as _real  # noqa: F401
            ctx = mock.patch.dict(sys.modules, {}, clear=False)
        except ImportError:
            ctx = mock.patch.dict(sys.modules, {"scipy": fake_sp, "scipy.signal": fake_ss})
        with ctx:
            sigs = tg.val_signals(48000.0)
        self.assertEqual(len(sigs), 14 + len(MUSIC))
        for nm, arr in sigs.items():
            self.assertEqual(len(arr), 48000, msg=nm)
            self.assertTrue(np.all(np.isfinite(arr)), msg=nm)
        for req in ("sine 30", "sine 80+7k", "bass+snare", "square 110", "white", "chord", "asym pulse"):
            self.assertIn(req, sigs)

    def test_basis_and_literal(self):
        with tempfile.TemporaryDirectory() as td:
            kf, mf = _write_basis_files(td)
            b = tg._basis(kf, mf, 96000.0, 2, 1)
            self.assertEqual((b["k"], b["r"]), (2, 1))
            self.assertEqual(b["p0"].shape, (2,))
            self.assertEqual(b["B"].shape, (2, 2))
            self.assertEqual(b["W"].shape, (2, 2))
            self.assertEqual(b["RT"].shape, (1, 2))
            self.assertTrue(np.all(b["lo"] < b["hi"]) and np.all(np.isfinite(b["R"])))
            lit = tg.literal(96000.0, 32, b)
            self.assertTrue(lit.startswith("{96000.0,32,2,1,{") and lit.endswith("}"))
            kf1, mf1 = _write_basis_files(td, rank_one=True)
            b1 = tg._basis(kf1, mf1, 96000.0, 4, 4)
            self.assertLessEqual(b1["k"], 1)
            self.assertLessEqual(b1["r"], 2)

    def test_frames_nmr_clean_noisy_and_silent(self):
        fs = 48000.0
        t = np.arange(int(fs)) / fs
        y0 = 0.5 * np.sin(2 * np.pi * 1000 * t)
        w0, f0 = tg.frames_nmr(y0, y0, fs)
        self.assertLess(w0, -60.0)
        self.assertLess(f0, -60.0)
        w1, f1 = tg.frames_nmr(y0, y0 + 0.25 * np.sin(2 * np.pi * 2300 * t), fs)
        self.assertGreater(w1, -10.0)
        self.assertGreater(f1, -10.0)
        self.assertEqual(tg.frames_nmr(np.zeros_like(y0), np.zeros_like(y0), fs)[1], -999.0)


class TestTablegenMake(unittest.TestCase):
    def _dump_and_run(self, write_probe_fn):
        calls = []

        def fake_run(cmd, **_kw):
            calls.append(cmd)
            if len(calls) == 1:
                _dump_ok(cmd)
            else:
                write_probe_fn(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        return fake_run

    def test_make_no_compiler_returns_empty(self):
        logs = []
        with mock.patch.object(tg, "compiler", return_value=None):
            res = tg.make(lambda _t: "/tmp", "ns", 0, [96000.0], 2, 1, 16, 1.0, log=logs.append)
        self.assertEqual(res, {})
        self.assertTrue(any("no C++ compiler found" in m for m in logs))

    def test_make_dump_timeout_returns_empty(self):
        res, logs = _run_make([96000.0], subprocess.TimeoutExpired("dump", 180))
        self.assertEqual(res, {})
        self.assertTrue(any("dump probe timed out" in m for m in logs))

    def test_make_dump_nonzero_rc_returns_empty(self):
        bad = subprocess.CompletedProcess(["dump"], 2, stdout="", stderr="segfault")
        res, logs = _run_make([96000.0], [bad])
        self.assertEqual(res, {})
        self.assertTrue(any("dump probe failed (rc 2)" in m and "segfault" in m for m in logs))

    def test_make_dump_truncated_output_returns_empty(self):
        def short_dump(cmd, **_kw):
            np.zeros(1, dtype=np.float64).tofile(cmd[2])
            np.zeros(4, dtype=np.float64).tofile(cmd[3])
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        res, logs = _run_make([96000.0], short_dump)
        self.assertEqual(res, {})
        self.assertTrue(any("truncated dump output" in m for m in logs))

    def test_make_basis_error_returns_empty(self):
        def ok_dump(cmd, **_kw):
            _dump_ok(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        res, logs = _run_make([96000.0], ok_dump, basis_side_effect=np.linalg.LinAlgError("singular"))
        self.assertEqual(res, {})
        self.assertTrue(any("basis failed" in m for m in logs))

    def test_make_table_probe_timeout_returns_empty(self):
        def run_to(cmd, **_kw):
            if os.path.basename(cmd[0]) == "dump":
                _dump_ok(cmd)
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            raise subprocess.TimeoutExpired(cmd, 180)

        res, logs = _run_make([96000.0], run_to)
        self.assertEqual(res, {})
        self.assertTrue(any("table probe timed out" in m for m in logs))

    def test_make_table_probe_nonzero_rc_returns_empty(self):
        def run_rc3(cmd, **_kw):
            if os.path.basename(cmd[0]) == "dump":
                _dump_ok(cmd)
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            return subprocess.CompletedProcess(cmd, 3, stdout="", stderr="")

        res, logs = _run_make([96000.0], run_rc3)
        self.assertEqual(res, {})
        self.assertTrue(any("table not active in the runtime (rc 3)" in m for m in logs))

    def test_make_truncated_and_missing_probe_bytes_mutant_kill(self):
        exp = 2 * 64 * 8
        # Truncated by 8B kills `got_bytes != exp_bytes` mutation at tablegen.py:201
        res, logs = _run_make([96000.0], self._dump_and_run(lambda c: np.zeros(2 * 64 - 1).tofile(c[3])))
        self.assertEqual(res, {})
        self.assertTrue(any(f"got {exp - 8}B, expected {exp}B" in m for m in logs), msg=logs)
        # Missing output file (-1B)
        res_m, logs_m = _run_make([96000.0], self._dump_and_run(lambda _c: None))
        self.assertEqual(res_m, {})
        self.assertTrue(any(f"got -1B, expected {exp}B" in m for m in logs_m), msg=logs_m)

    def test_make_quality_gate_mutant_kills_and_nan(self):
        ok_w = lambda c: np.zeros(2 * 64, dtype=np.float64).tofile(c[3])

        def nan_w(c):
            a = np.zeros(2 * 64, dtype=np.float64)
            a[5] = np.nan
            a.tofile(c[3])

        for nmr_ret, fn, needle in (
            ((-5.9, -10.0), ok_w, "FAIL"),
            ((-10.0, -2.9), ok_w, "FAIL"),
            ((-30.0, -30.0), nan_w, "NaN on"),
        ):
            res, logs = _run_make([96000.0], self._dump_and_run(fn), nmr_ret=nmr_ret)
            self.assertEqual(res, {})
            self.assertTrue(any(needle in m for m in logs), msg=logs)

    def test_make_quality_gate_pass_and_exact_boundary(self):
        ok_w = lambda c: np.zeros(2 * 64, dtype=np.float64).tofile(c[3])
        for nmr_ret in ((-12.0, -9.0), (-6.0, -3.0)):
            res, logs = _run_make([96000.0], self._dump_and_run(ok_w), nmr_ret=nmr_ret)
            self.assertIn(96000.0, res)
            self.assertTrue(res[96000.0].startswith("{96000.0,16,2,1,{"))
            self.assertTrue(any("-> PASS" in m for m in logs))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
