"""Stdlib unit tests for A6.1, A6.2, and A6.3 fail-closed silent-pass gates."""

import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from scipy.io import wavfile

KIT_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = KIT_DIR / "tools"
GMK_PY = TOOLS_DIR / "gmk.py"
FIT_CURVE_PY = TOOLS_DIR / "fit_curve.py"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import fit_curve
from gmk.core import sha
from gmk.gate import s1_gate


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _gate_text(*rows: tuple[str, str, str], extra: str = "") -> str:
    lines = ["## Netlist (nguồn duy nhất)", "| name | file | sha |", "|---|---|---|"]
    for name, rel, h in rows:
        lines.append(f"| {name} | `{rel}` | `{h}` |")
    if extra:
        lines.append("")
        lines.append(extra)
    return "\n".join(lines) + "\n"


def _write_wav(path: Path, fs: int, samples: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(str(path), fs, np.asarray(samples, dtype=np.float32))
    return path


class TestA61FitCurveVerifySpiceGate(unittest.TestCase):
    """A6.1: fit_curve.py --verify-spice must enforce DEFAULT_MAX_ERR fail-closed."""

    def test_verify_spice_cli_fails_closed_when_error_exceeds_default_10pct(self) -> None:
        if not shutil.which("ngspice"):
            self.skipTest("ngspice not installed")
        with tempfile.TemporaryDirectory(prefix="a61_fail_") as td:
            csv_p = Path(td) / "bad_diode.csv"
            # Non-monotonic / physically impossible I(V) curve so any Shockley diode fit has >> 10% error.
            _write(
                csv_p,
                "# method: table\n"
                "v_v,i_a\n"
                "0.30,5.0e-2\n"
                "0.40,1.0e-5\n"
                "0.50,8.0e-2\n"
                "0.60,2.0e-5\n"
                "0.70,1.0e-1\n"
                "0.80,3.0e-5\n",
            )
            r = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(FIT_CURVE_PY),
                    "diode",
                    str(csv_p),
                    "--name",
                    "DBAD",
                    "--src",
                    "A61",
                    "--verify-spice",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            out = r.stdout + "\n" + r.stderr
            self.assertEqual(r.returncode, 1, f"Expected rc=1 on >10% error, got {r.returncode}:\n{out}")
            self.assertIn("FAIL curve-check", out)

    def test_verify_spice_cli_passes_clean_diode_curve(self) -> None:
        if not shutil.which("ngspice"):
            self.skipTest("ngspice not installed")
        with tempfile.TemporaryDirectory(prefix="a61_pass_") as td:
            csv_p = Path(td) / "good_diode.csv"
            # Generate exact Shockley points (IS=2.5e-9, N=1.75, RS=0.6 at 27C, Vt=0.0258649)
            vt = 0.025864918
            is_ = 2.5e-9
            n_ = 1.75
            rs = 0.6
            rows = ["# method: table", "v_v,i_a"]
            for i_val in (1e-4, 5e-4, 2e-3, 1e-2, 5e-2, 1e-1):
                v_val = n_ * vt * math.log(i_val / is_ + 1.0) + i_val * rs
                rows.append(f"{v_val:.6f},{i_val:.6e}")
            _write(csv_p, "\n".join(rows) + "\n")
            r = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(FIT_CURVE_PY),
                    "diode",
                    str(csv_p),
                    "--name",
                    "DGOOD",
                    "--src",
                    "A61",
                    "--verify-spice",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            out = r.stdout + "\n" + r.stderr
            self.assertEqual(r.returncode, 0, f"Expected rc=0 on clean diode, got {r.returncode}:\n{out}")

    def test_verify_spice_passes_default_max_err_and_max_cap_to_verifier(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a61_args_") as td:
            csv_p = _write(
                Path(td) / "d.csv",
                "# method: table\n"
                "v_v,i_a\n"
                "0.50,1e-4\n"
                "0.55,4e-4\n"
                "0.60,1.5e-3\n"
                "0.65,6e-3\n"
                "0.70,2e-2\n",
            )
            with mock.patch.object(fit_curve, "verify_with_ngspice", return_value=True) as vmock, \
                 mock.patch.object(
                     sys,
                     "argv",
                     ["fit_curve.py", "diode", str(csv_p), "--name", "D1", "--src", "S1", "--verify-spice"],
                 ):
                fit_curve.main()
            vmock.assert_called_once()
            args = vmock.call_args.args
            self.assertEqual(args[6], fit_curve.DEFAULT_MAX_ERR)
            self.assertEqual(args[7], fit_curve.DEFAULT_MAX_ERR)


class TestA62S1GateAuditDiffFailClosed(unittest.TestCase):
    """A6.2: s1_gate._audit_diff must fail closed on => FAIL audit-diff and unwritten MODEL GAP."""

    def test_fail_audit_diff_without_netlist_header_returns_fail(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a62_nohdr_") as td:
            root = Path(td)
            gate = _gate_text(("main", "a.net", "12345678"))
            _write(root / "evidence" / "audit_diff.txt", "LAYER 1A\n=> FAIL audit-diff\n")
            st, msg = s1_gate._audit_diff(td, gate)
            self.assertEqual(st, "FAIL", f"Expected FAIL, got {(st, msg)}")
            self.assertIn("FAIL", msg)

    def test_fail_audit_diff_with_netlist_header_returns_fail(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a62_hdr_") as td:
            root = Path(td)
            gate = _gate_text(("main", "a.net", "12345678"))
            _write(root / "evidence" / "audit_diff.txt", "# netlist a.net sha256 12345678\nLAYER 1A\n=> FAIL audit-diff\n")
            st, msg = s1_gate._audit_diff(td, gate)
            self.assertEqual(st, "FAIL", f"Expected FAIL, got {(st, msg)}")
            self.assertIn("FAIL", msg)

    def test_fail_audit_diff_with_valid_accept_returns_pass(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a62_acc_") as td:
            root = Path(td)
            rep = _write(root / "evidence" / "audit_diff.txt", "# netlist a.net sha256 12345678\nLAYER 1A\n=> FAIL audit-diff\n")
            fsha = sha(str(rep), 8)
            gate = _gate_text(
                ("main", "a.net", "12345678"),
                extra=f"## Block\n### 2027-01-01\n- ACCEPT audit_diff.txt sha256={fsha}: reviewed and accepted known ngspice diff\n",
            )
            st, msg = s1_gate._audit_diff(td, gate)
            self.assertEqual(st, "PASS", f"Expected PASS with valid ACCEPT, got {(st, msg)}")
            self.assertIn("ACCEPT", msg)

    def test_model_gap_requires_decisions_gap_entry(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a62_gap_") as td:
            root = Path(td)
            _write(root / "evidence" / "audit_diff.txt", "# netlist a.net sha256 12345678\nLAYER 1A\n=> MODEL GAP audit-diff (2.4 dB)\n")
            gate_missing = _gate_text(("main", "a.net", "12345678"))
            st, msg = s1_gate._audit_diff(td, gate_missing)
            self.assertEqual(st, "FAIL", f"Unwritten MODEL GAP must FAIL, got {(st, msg)}")

            gate_written = _gate_text(
                ("main", "a.net", "12345678"),
                extra="## Gap\n- MODEL GAP: 2.4 dB transformer core loss difference\n",
            )
            st2, msg2 = s1_gate._audit_diff(td, gate_written)
            self.assertEqual(st2, "PASS", f"Documented MODEL GAP must PASS, got {(st2, msg2)}")

    def test_pass_audit_diff_returns_pass(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a62_pass_") as td:
            root = Path(td)
            gate = _gate_text(("main", "a.net", "12345678"))
            _write(root / "evidence" / "audit_diff.txt", "# netlist a.net sha256 12345678\nLAYER 1A\n=> PASS audit-diff\n")
            st, msg = s1_gate._audit_diff(td, gate)
            self.assertEqual(st, "PASS", f"Expected PASS, got {(st, msg)}")
            self.assertIn("=> PASS", msg)


class TestA63EarLowCoherenceFailClosed(unittest.TestCase):
    """A6.3: gmk.py ear must fail closed when ok.sum() < 20 and --null is not set."""

    def test_uncorrelated_white_noise_wavs_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a63_fail_") as td:
            fs = 48000
            n = fs * 2
            rng_a = np.random.default_rng(101)
            rng_b = np.random.default_rng(202)
            a_wav = _write_wav(Path(td) / "a.wav", fs, rng_a.standard_normal(n) * 0.1)
            b_wav = _write_wav(Path(td) / "b.wav", fs, rng_b.standard_normal(n) * 0.1)

            r = subprocess.run(
                [sys.executable, "-I", str(GMK_PY), "ear", str(a_wav), str(b_wav), "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            self.assertNotEqual(r.returncode, 0, f"Expected non-zero rc, got 0:\n{r.stdout}\n{r.stderr}")
            lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
            payload = json.loads(lines[-1])
            self.assertFalse(payload["pass"], f"Expected pass=False, got {payload}")
            self.assertEqual(payload["status"], "FAIL")
            self.assertEqual(payload["worst"], "SỬA")

    def test_matched_wideband_wavs_still_pass(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a63_pass_") as td:
            fs = 48000
            n = fs * 2
            rng = np.random.default_rng(303)
            sig = rng.standard_normal(n) * 0.1
            a_wav = _write_wav(Path(td) / "a.wav", fs, sig)
            b_wav = _write_wav(Path(td) / "b.wav", fs, sig)

            r = subprocess.run(
                [sys.executable, "-I", str(GMK_PY), "ear", str(a_wav), str(b_wav), "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            self.assertEqual(r.returncode, 0, f"Expected rc=0, got {r.returncode}:\n{r.stdout}\n{r.stderr}")
            lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
            payload = json.loads(lines[-1])
            self.assertTrue(payload["pass"], f"Expected pass=True, got {payload}")
            self.assertEqual(payload["status"], "PASS")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
