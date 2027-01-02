"""Unit tests for gmk.ear (stdlib-only core + conditional numpy/scipy coverage)."""

import contextlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TESTS_DIR.parent / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import ear  # noqa: E402

_HAS_NUMPY = importlib.util.find_spec("numpy") is not None
_HAS_SCIPY = importlib.util.find_spec("scipy") is not None


class _EarTestCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self):
        ear.CH = 0
        self._td.cleanup()

    def _write(self, name, content, encoding="utf-8"):
        p = self.tmp / name
        p.write_text(content, encoding=encoding)
        return str(p)


class TestVerdictAndHelpers(_EarTestCase):
    def test_verdict_strict_inequality_mutant_kill(self):
        # Mandatory mutant kill on ear.py:14-17 strict < / >
        self.assertEqual(ear.verdict(0.1, 0.1, 0.5), "GHI (xem os-pick)")
        self.assertEqual(ear.verdict(0.5, 0.1, 0.5), "GHI (xem os-pick)")
        self.assertEqual(ear.verdict(0.099, 0.1, 0.5), "BỎ QUA")
        self.assertEqual(ear.verdict(0.501, 0.1, 0.5), "SỬA")
        for x in (0.0, 4.999, 5.0, 5.001, 180.0, 1e9):
            self.assertNotEqual(ear.verdict(x, 5.0, None), "SỬA", f"hi=None with x={x}")
        for x in (float("nan"), float("inf"), float("-inf")):
            self.assertEqual(ear.verdict(x, 0.1, 0.5), "SỬA", f"non-finite with x={x}")
            self.assertEqual(ear.verdict(x, 5.0, None), "SỬA", f"hi=None non-finite with x={x}")
        self.assertEqual(ear.verdict(4.999, 5.0, None), "BỎ QUA")
        self.assertEqual(ear.verdict(5.0, 5.0, None), "GHI (xem os-pick)")
        self.assertEqual(ear.verdict(5.001, 5.0, None), "GHI (xem os-pick)")

    def test_ear_constants_and_worst(self):
        self.assertEqual(ear.EAR[0], ("Gain/FR rộng băng (1 oct)", 0.1, 0.5))
        self.assertEqual(ear.EAR[3], ("Pha (20 Hz-20 kHz)", 5.0, None))
        self.assertEqual(ear.SPUR_FLOOR, -80.0)
        self.assertEqual(ear.worst([]), "BỎ QUA")
        self.assertEqual(ear.worst(["BỎ QUA", "BỎ QUA"]), "BỎ QUA")
        self.assertEqual(ear.worst(["BỎ QUA", "GHI (xem os-pick)"]), "GHI (xem os-pick)")
        self.assertEqual(ear.worst(["GHI (xem os-pick)", "SỬA"]), "SỬA")

    def test_loudest_weighting_and_none_handling(self):
        self.assertIsNone(ear.loudest([], []))
        self.assertIsNone(ear.loudest([None, None], [-10.0, -10.0]))
        self.assertIsNone(ear.loudest([-60.1, -67.1], [-70.0, -70.0]))
        # H2 exactly at floor -60.0 -> score 0.0 -> audible
        self.assertEqual(ear.loudest([-60.0], [-70.0]), (2, -60.0, -70.0))
        # Shorter n^2/4 weighting: H4 at -70 beats H2 at -60
        ha = [-60.0, -80.0, -70.0]
        hb = [-80.0, -80.0, -80.0]
        self.assertEqual(ear.loudest(ha, hb), (4, -70.0, -80.0))


class TestReadFrdAndReadFr(_EarTestCase):
    def test_read_frd_valid_and_comments(self):
        p = self._write(
            "resp.frd",
            "* comment\n# hash\n! bang\n; semi\n\nFreq Mag Phase\n"
            "20.0 0.5 -10.0\n1000, -0.25; 5.5\n20000 -1.0\n",
        )
        f, d, ph = ear.read_frd(p)
        self.assertEqual(f, [20.0, 1000.0, 20000.0])
        self.assertEqual(d, [0.5, -0.25, -1.0])
        self.assertEqual(ph, [-10.0, 5.5, None])

    def test_read_frd_error_cases(self):
        with self.assertRaises(SystemExit):
            ear.read_frd(str(self.tmp / "missing.frd"))
        bad_cases = {
            "nonnum.frd": "100 abc\n200 1.0\n",
            "onecol.frd": "100\n200 1.0\n",
            "nan.frd": "100 nan\n200 1.0\n",
            "inf.frd": "100 inf\n200 1.0\n",
            "freq0.frd": "0 0.0\n200 1.0\n",
            "freqneg.frd": "-10 0.0\n200 1.0\n",
            "empty.frd": "* only comments\n\n",
            "onerow.frd": "1000 0.0 0.0\n",
        }
        for name, text in bad_cases.items():
            p = self._write(name, text)
            with self.subTest(case=name), self.assertRaises(SystemExit):
                ear.read_frd(p)

    def test_read_fr_csv_valid_and_delegation(self):
        p_csv = self._write(
            "fr.csv",
            "# header comment\n\nf_hz,db,deg\n100,0.0,1.0\n1000;-0.5;2.0\n5000,-1.2\n",
        )
        f, d, ph = ear.read_fr(p_csv)
        self.assertEqual(f, [100.0, 1000.0, 5000.0])
        self.assertEqual(d, [0.0, -0.5, -1.2])
        self.assertEqual(ph, [1.0, 2.0, None])

        p_zma = self._write("imp.ZMA", "100 8.0 10.0\n1000 12.0 -5.0\n")
        self.assertEqual(ear.read_fr(p_zma)[1], [8.0, 12.0])

    def test_read_fr_error_cases(self):
        with self.assertRaises(SystemExit):
            ear.read_fr(str(self.tmp / "missing.csv"))
        p_bin = self.tmp / "bad_utf8.csv"
        p_bin.write_bytes(b"\xff\xfe\x00")
        with self.assertRaises(SystemExit):
            ear.read_fr(str(p_bin))
        bad_cases = {
            "nonnum.csv": "100,oops\n200,0.0\n",
            "onecol.csv": "100\n200,0.0\n",
            "nan.csv": "100,nan\n200,0.0\n",
            "inf.csv": "100,0.0,inf\n200,0.0,0.0\n",
            "freq0.csv": "0,0.0\n200,0.0\n",
            "freqneg.csv": "-50,0.0\n200,0.0\n",
            "empty.csv": "# only comment\nf_hz,db\n",
            "onerow.csv": "1000,0.0,0.0\n",
        }
        for name, text in bad_cases.items():
            p = self._write(name, text)
            with self.subTest(case=name), self.assertRaises(SystemExit):
                ear.read_fr(p)


class TestSweep(_EarTestCase):
    def test_read_sweep_parses_and_rounds(self):
        p = self._write(
            "sw.csv",
            "# sweep\n\nin_dbu,gain_db,h2,h3,thd_pct\n"
            "0.004, 1.2, -50.0, -, 0.3\n"
            "6.006, 1.0, , -45.0, 0.5\n",
        )
        rows = ear.read_sweep(p)
        self.assertEqual(sorted(rows), [0.0, 6.01])
        self.assertNotIn("h3", rows[0.0])
        self.assertEqual(rows[0.0]["h2"], -50.0)
        self.assertNotIn("h2", rows[6.01])

    def test_compare_sweep_shorter_weighting_and_missing_level(self):
        # H2 floor=-60.0, H3 floor=-67.0, H4 floor=-72.0, H7 floor=-81.7
        a = {
            0.0: {"gain_db": 0.0, "h2": -50.0, "h3": -60.0, "h4": -75.0, "h7": -70.0},
            10.0: {"gain_db": 0.0},
        }
        b = {
            0.0: {"gain_db": 0.1, "h2": -50.5, "h3": -63.0, "h4": -90.0, "h7": -80.0},
        }
        out = {"rows": []}
        ear.compare_sweep(a, b, out)
        txt = "\n".join(out["rows"])
        self.assertIn("gain +0.000 / +0.100 dB  GHI (xem os-pick)", txt)
        self.assertIn("H2    -50.0 /   -50.5 dBc  (bỏ qua < -60.0)  BỎ QUA", txt)
        self.assertIn("H3    -60.0 /   -63.0 dBc  (bỏ qua < -67.0)  GHI (xem os-pick)", txt)
        self.assertIn("H4    -75.0 /   -90.0 dBc  (bỏ qua < -72.0)  BỎ QUA", txt)
        self.assertIn("H7    -70.0 /   -80.0 dBc  (bỏ qua < -81.8)  SỬA", txt)
        self.assertIn("+10.0 dBu  không có trong B  GHI", txt)

    def test_compare_sweep_even_odd_polarity_flip(self):
        # Flip: A even-dominant (-40 vs -55), B odd-dominant (-55 vs -40)
        a = {0.0: {"h2": -40.0, "h3": -55.0}}
        b = {0.0: {"h2": -55.0, "h3": -40.0}}
        out = {"rows": []}
        ear.compare_sweep(a, b, out)
        self.assertTrue(any("chẵn/lẻ trội đổi chiều  SỬA" in r for r in out["rows"]))

        # Same polarity: no flip line
        out2 = {"rows": []}
        ear.compare_sweep(a, {0.0: {"h2": -42.0, "h3": -55.0}}, out2)
        self.assertFalse(any("đổi chiều" in r for r in out2["rows"]))

        # Below 1e-6 (-60 dB): no flip line
        out3 = {"rows": []}
        ear.compare_sweep({0.0: {"h2": -62.0, "h3": -70.0}}, {0.0: {"h2": -70.0, "h3": -62.0}}, out3)
        self.assertFalse(any("đổi chiều" in r for r in out3["rows"]))

    def test_compare_sweep_thd_max_pct_and_thd_pct(self):
        a = {
            0.0: {"thd_max_pct": 1.0, "thd_pct": 0.5},
            6.0: {"thd_max_pct": 0.1},
            12.0: {"thd_pct": 0.5},
            18.0: {"thd_pct": 0.5},
        }
        b = {
            0.0: {"h2": -40.0},  # 1.0% <= 1.0% max; vs 0.5% -> +6.02 dB -> SỬA
            6.0: {"thd_pct": 0.2},  # > 0.1% -> SỬA (vượt spec)
            12.0: {"thd_pct": 0.52},  # +0.34 dB -> BỎ QUA
            18.0: {"thd_pct": 0.7},  # +2.92 dB -> GHI (xem os-pick)
        }
        out = {"rows": []}
        ear.compare_sweep(a, b, out)
        txt = "\n".join(out["rows"])
        self.assertIn("vs spec ≤ 1%  BỎ QUA (trong spec", txt)
        self.assertIn("0.5% / 1.0000% (+6.0 dB, quy tắc bậc hài)  SỬA", txt)
        self.assertIn("vs spec ≤ 0.1%  SỬA (vượt spec)", txt)
        self.assertIn("0.5% / 0.5200% (+0.3 dB, quy tắc bậc hài)  BỎ QUA", txt)
        self.assertIn("0.5% / 0.7000% (+2.9 dB, quy tắc bậc hài)  GHI (xem os-pick)", txt)

        # Missing tb in B -> skips THD rows cleanly
        out_empty = {"rows": []}
        ear.compare_sweep({0.0: {"thd_max_pct": 1.0}}, {0.0: {}}, out_empty)
        self.assertEqual(out_empty["rows"], [])


class TestCmdEarStdlib(_EarTestCase):
    def test_cmd_ear_bad_args_and_sweep_json(self):
        with self.assertRaises(SystemExit):
            ear.cmd_ear(["only_one.csv"])
        with self.assertRaises(SystemExit):
            ear.cmd_ear(["a.csv", "b.csv", "--ch", "-1"])

        pa = self._write("a.csv", "in_dbu,gain_db,thd_max_pct\n0,0.0,1.0\n")
        pb = self._write("b.csv", "in_dbu,gain_db,thd_pct\n0,0.05,0.5\n")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            w = ear.cmd_ear([pa, pb, "--json", "--ch", "2"])
        self.assertEqual(ear.CH, 2)
        self.assertEqual(w, "BỎ QUA")
        payload = json.loads(buf.getvalue().strip().splitlines()[-1])
        self.assertEqual(payload["tool"], "gmk")
        self.assertEqual(payload["command"], "ear")
        self.assertTrue(payload["pass"])
        self.assertEqual(payload["verdict"], "IGNORE")

        # FIX verdict with --json
        pb_fix = self._write("b_fix.csv", "in_dbu,gain_db,thd_pct\n0,1.0,2.0\n")
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            w2 = ear.cmd_ear([pa, pb_fix, "--json"])
        self.assertEqual(w2, "SỬA")
        p2 = json.loads(buf2.getvalue().strip().splitlines()[-1])
        self.assertFalse(p2["pass"])
        self.assertEqual(p2["verdict"], "FIX")

    def test_cmd_ear_fr_dispatch_mocked(self):
        pa = self._write("fa.csv", "100,0.0,0.0\n1000,0.0,0.0\n")
        pb = self._write("fb.csv", "100,0.0,0.0\n1000,0.0,0.0\n")
        buf = io.StringIO()
        with mock.patch.object(ear, "compare_fr", side_effect=lambda *args: args[-1]["rows"].append("ok")):
            with contextlib.redirect_stdout(buf):
                w = ear.cmd_ear([pa, pb])
        self.assertEqual(w, "BỎ QUA")
        self.assertIn("ok", buf.getvalue())


@unittest.skipUnless(_HAS_NUMPY and _HAS_SCIPY, "numpy/scipy required")
class TestNumpyScipyPaths(_EarTestCase):
    def _write_wav(self, name, sr, data):
        from scipy.io import wavfile
        p = self.tmp / name
        wavfile.write(str(p), sr, data)
        return str(p)

    def test_fr_dev_and_compare_fr(self):
        fa = [20.0, 200.0, 2000.0, 20000.0]
        out = {"rows": [], "sum": False}
        ear.compare_fr(fa, [0.0] * 4, [0.0] * 4, fa, [0.0] * 4, [0.0] * 4, out)
        self.assertTrue(all("BỎ QUA" in r for r in out["rows"]))

        out_sum = {"rows": [], "sum": True}
        ear.compare_fr(fa, [0.0] * 4, [0.0] * 4, fa, [0.8] * 4, [10.0] * 4, out_sum)
        txt = "\n".join(out_sum["rows"])
        self.assertIn("SỬA", txt)
        self.assertIn("SỬA (--sum)", txt)

        out_nosum = {"rows": [], "sum": False}
        ear.compare_fr(fa, [0.0] * 4, [0.0] * 4, fa, [0.0] * 4, [10.0] * 4, out_nosum)
        self.assertTrue(any("GHI (sửa nếu nhánh này cộng Blend)" in r for r in out_nosum["rows"]))

    def test_wav_align_shift_and_lin_split(self):
        import numpy as np
        sr = 48000
        t = np.arange(8192) / sr
        xa = 0.5 * np.sin(2 * np.pi * 1000.0 * t)
        xb = 0.25 * np.sin(2 * np.pi * 1000.0 * (t - 5.0 / sr))
        lag, gain = ear.align(xa, xb)
        self.assertAlmostEqual(lag, 5.0, delta=0.1)
        self.assertAlmostEqual(gain, 0.5, delta=0.01)

        ya, yb = ear.shift(xa, xb, lag, gain)
        self.assertEqual(len(ya), len(yb))
        g_db, ph_deg, depth, f0 = ear.lin_split(ya, yb, sr, gain)
        self.assertAlmostEqual(f0, 1000.0, delta=2.0)
        self.assertAlmostEqual(g_db, 20 * math.log10(0.5), delta=0.2)
        self.assertAlmostEqual(ph_deg, 0.0, delta=1.0)
        self.assertLess(depth, -40.0)

        # wav() stereo channel selection & errors
        stereo = np.stack([xa, -xa], axis=1).astype(np.float32)
        pw = self._write_wav("st.wav", sr, stereo)
        ear.CH = 1
        with contextlib.redirect_stdout(io.StringIO()):
            r_out, x_out = ear.wav(pw)
        self.assertEqual(r_out, sr)
        self.assertAlmostEqual(float(x_out[10]), float(-xa[10]), places=5)
        ear.CH = 5
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            ear.wav(pw)
        ear.CH = 0
        with self.assertRaises(SystemExit):
            ear.wav(str(self.tmp / "nope.wav"))
        with self.assertRaises(SystemExit):
            ear.wav(self._write_wav("short.wav", sr, np.array([0.1], dtype=np.float32)))
        with self.assertRaises(SystemExit):
            ear.wav(self._write_wav("nan.wav", sr, np.array([0.0, np.nan], dtype=np.float32)))

    def test_harmonics_spur_and_wav_to_fr(self):
        import numpy as np
        sr = 48000
        t = np.arange(sr // 2) / sr
        x = 0.5 * np.sin(2 * np.pi * 1000.0 * t) + 0.05 * np.sin(2 * np.pi * 2000.0 * t)
        f0, hd, _ = ear.harmonics(x, sr)
        self.assertAlmostEqual(f0, 1000.0, delta=1.0)
        self.assertAlmostEqual(hd[0], -20.0, delta=0.5)

        s_db, _ = ear.spur(x, sr, f0, band=20000.0)
        self.assertLess(s_db, -60.0)
        u_db, _ = ear.spur_ultrasonic(x, sr, f0, band=20000.0)
        self.assertLess(u_db, -60.0)
        self.assertIsNone(ear.spur_ultrasonic(x, sr, f0, band=24000.0))

        rng = np.random.default_rng(0)
        noise = rng.normal(0.0, 0.2, 32768)
        f, mag, ph = ear.wav_to_fr(noise, 0.5 * noise, sr, nperseg=2048)
        self.assertGreater(len(f), 50)
        self.assertAlmostEqual(float(np.median(mag)), 20 * math.log10(0.5), delta=0.1)
        self.assertAlmostEqual(float(np.median(ph)), 0.0, delta=1.0)

    def test_cmd_ear_wav_thd_and_guards(self):
        import numpy as np
        sr = 48000
        t = np.arange(16384) / sr
        tone = (0.5 * np.sin(2 * np.pi * 1000.0 * t)).astype(np.float32)
        pa = self._write_wav("a.wav", sr, tone)
        pb = self._write_wav("b.wav", sr, tone)
        p44 = self._write_wav("c.wav", 44100, tone)
        p0 = self._write_wav("zero.wav", sr, np.zeros(1024, dtype=np.float32))

        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            ear.cmd_ear([pa, p44])
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            ear.cmd_ear([pa, p0])

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            w = ear.cmd_ear([pa, pb, "--thd", "--json"])
        self.assertEqual(w, "BỎ QUA")
        self.assertIn("Spur không hài (alias)", buf.getvalue())

        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            w2 = ear.cmd_ear([pa, pb, "--align", "--no-fr", "--null", "-60"])
        self.assertEqual(w2, "BỎ QUA")
        self.assertIn("PASS", buf2.getvalue())


class TestWaveA9Regressions(_EarTestCase):
    def test_a9_1_cli_strict_exits_1_and_default_exits_0_on_fix_verdict(self):
        import subprocess
        gmk_py = TOOLS_DIR / "gmk.py"
        pa = self._write("a.csv", "in_dbu,gain_db,thd_max_pct\n0,0.0,1.0\n")
        pb_fix = self._write("b_fix.csv", "in_dbu,gain_db,thd_pct\n0,1.0,2.0\n")
        r_def = subprocess.run(
            [sys.executable, "-I", str(gmk_py), "ear", pa, pb_fix, "--json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(r_def.returncode, 0, f"Expected default rc=0 on valid measured SỬA, got {r_def.returncode}:\n{r_def.stdout}\n{r_def.stderr}")
        self.assertIn("=> SỬA", r_def.stdout)
        payload_def = json.loads([ln for ln in r_def.stdout.splitlines() if ln.strip()][-1])
        self.assertFalse(payload_def["pass"])
        self.assertEqual(payload_def["status"], "FAIL")

        r_strict = subprocess.run(
            [sys.executable, "-I", str(gmk_py), "ear", pa, pb_fix, "--json", "--strict"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(r_strict.returncode, 1, f"Expected --strict rc=1 on SỬA, got {r_strict.returncode}:\n{r_strict.stdout}\n{r_strict.stderr}")
        self.assertIn("=> SỬA", r_strict.stdout)
        payload_strict = json.loads([ln for ln in r_strict.stdout.splitlines() if ln.strip()][-1])
        self.assertFalse(payload_strict["pass"])
        self.assertEqual(payload_strict["status"], "FAIL")

    def test_a9_2_cli_nan_inf_fails_closed_without_strict(self):
        import subprocess
        gmk_py = TOOLS_DIR / "gmk.py"
        pa = self._write("ok.csv", "in_dbu,gain_db,h2\n0,0.0,-50.0\n")
        for bad_val in ("nan", "inf", "-inf"):
            pb = self._write(f"bad_{bad_val}.csv", f"in_dbu,gain_db,h2\n0,{bad_val},-50.0\n")
            r = subprocess.run(
                [sys.executable, "-I", str(gmk_py), "ear", pa, pb],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
            )
            with self.subTest(val=bad_val):
                self.assertIn(r.returncode, (1, 2), f"Expected non-zero rc on {bad_val} without --strict, got {r.returncode}:\n{r.stdout}\n{r.stderr}")

    def test_a9_unmeasured_fr_exits_1_without_strict(self):
        import subprocess, struct, wave
        gmk_py = TOOLS_DIR / "gmk.py"
        sr = 48000
        pa = os.path.join(self.tmp, "tone_a.wav")
        pb = os.path.join(self.tmp, "tone_b.wav")
        for p, freq in ((pa, 1000), (pb, 3000)):
            samples = [int(0.5 * 32767 * math.sin(2 * math.pi * freq * (i / sr))) for i in range(sr)]
            raw = struct.pack(f"<{len(samples)}h", *samples)
            with wave.open(p, "wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(raw)
        r = subprocess.run(
            [sys.executable, "-I", str(gmk_py), "ear", pa, pb, "--align"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(r.returncode, 1, f"Expected rc=1 on unmeasured FR without --strict, got {r.returncode}:\n{r.stdout}\n{r.stderr}")

    def test_a9_2_sweep_csv_nan_inf_fail_closed(self):
        for bad_val in ("nan", "inf", "-inf"):
            p = self._write(f"sw_{bad_val}.csv", f"in_dbu,gain_db,h2\n0,{bad_val},-50.0\n")
            with self.subTest(val=bad_val), self.assertRaises(SystemExit):
                ear.read_sweep(p)

        # Direct compare_sweep with NaN/Inf in dict
        out = {"rows": []}
        ear.compare_sweep({0.0: {"gain_db": float("nan"), "h2": float("nan"), "thd_pct": float("nan"), "thd_max_pct": float("nan")}},
                          {0.0: {"gain_db": 0.0, "h2": -50.0, "thd_pct": 0.5}}, out)
        self.assertTrue(all("SỬA" in r for r in out["rows"]), f"Expected SỬA on non-finite rows: {out['rows']}")

    def test_a9_4_empty_header_only_sweep_csv_fail_closed(self):
        import subprocess
        gmk_py = TOOLS_DIR / "gmk.py"
        pa = self._write("empty_a.csv", "in_dbu,gain_db,h2\n")
        pb = self._write("empty_b.csv", "in_dbu,gain_db,h2\n")
        out = {"rows": []}
        ear.compare_sweep(ear.read_sweep(pa), ear.read_sweep(pb), out)
        self.assertTrue(any("SỬA" in r for r in out["rows"]), f"Expected SỬA on empty sweep: {out['rows']}")

        r = subprocess.run(
            [sys.executable, "-I", str(gmk_py), "ear", pa, pb, "--json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(r.returncode, 1, f"Expected rc=1 on empty sweep CSV, got {r.returncode}:\n{r.stdout}")
        payload = json.loads([ln for ln in r.stdout.splitlines() if ln.strip()][-1])
        self.assertFalse(payload["pass"])
        self.assertEqual(payload["status"], "FAIL")

    def test_a9_5_thd_pct_zero_no_zerodivision(self):
        out = {"rows": []}
        ear.compare_sweep({0.0: {"thd_pct": 0.0}}, {0.0: {"thd_pct": 0.5}}, out)
        self.assertTrue(any("SỬA" in r for r in out["rows"]), f"Expected SỬA for thd_pct=0 vs 0.5: {out['rows']}")

        out_ok = {"rows": []}
        ear.compare_sweep({0.0: {"thd_pct": 0.0}}, {0.0: {"thd_pct": 0.0}}, out_ok)
        self.assertTrue(any("BỎ QUA" in r for r in out_ok["rows"]))

    @unittest.skipUnless(_HAS_NUMPY and _HAS_SCIPY, "numpy/scipy required")
    def test_a9_5_shift_zero_gain_and_uint8_silence_and_nyquist_harmonics(self):
        import numpy as np
        from scipy.io import wavfile
        x = np.ones(1024, dtype=float)
        with self.assertRaises(SystemExit):
            ear.shift(x, x, 0.0, 0.0)
        with self.assertRaises(SystemExit):
            ear.shift(x, x, 0.0, float("nan"))

        # uint8(128) is silence (0.0), not 128.0
        p_u8 = self.tmp / "u8_silence.wav"
        wavfile.write(str(p_u8), 48000, np.full(1024, 128, dtype=np.uint8))
        _, u8 = ear.wav(str(p_u8))
        self.assertEqual(float(np.max(np.abs(u8))), 0.0)

        # Nyquist alternating tone peak at last FFT bin must not IndexError
        sr = 48000
        sig_nyq = np.array([1.0, -1.0] * 512, dtype=float)
        f0, hd, ph = ear.harmonics(sig_nyq, sr)
        self.assertTrue(math.isfinite(f0))
        self.assertAlmostEqual(f0, sr / 2.0, delta=10.0)

    @unittest.skipUnless(_HAS_NUMPY and _HAS_SCIPY, "numpy/scipy required")
    def test_medium_fr_dev_nonoverlap_descending_and_partial_none_phase(self):
        # Non-overlapping FR grids must fail closed instead of descending geomspace
        with self.assertRaises(SystemExit):
            ear.fr_dev([100.0, 500.0], [0.0, 0.0], [1000.0, 5000.0], [0.0, 0.0])

        # Descending input grid sorted cleanly without error
        fa = [20000.0, 2000.0, 200.0, 20.0]
        g, _, broad, nar = ear.fr_dev(fa, [0.0] * 4, fa, [0.0] * 4)
        self.assertTrue(g[0] < g[-1])

        # Partial None phase must not raise TypeError
        out = {"rows": [], "sum": False}
        ear.compare_fr([20.0, 200.0, 2000.0, 20000.0], [0.0] * 4, [0.0, 1.0, None, 2.0],
                       [20.0, 200.0, 2000.0, 20000.0], [0.0] * 4, [0.0, 1.0, 1.5, 2.0], out)
        self.assertTrue(len(out["rows"]) == 3)
        self.assertTrue(all("BỎ QUA" in r for r in out["rows"]))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
