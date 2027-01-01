#!/usr/bin/env python3
"""CUT: `dk partition|bridge --cut` warns/FAILs BEFORE emitting when a cut node is not transparent.
The kit drives the stage after the cut with the OPEN-circuit output of the stage before it behind a series resistance Re(Z_out(1 kHz))
(partition.py rs_next). That is exact for a resistive source impedance (heavy reverse load included) and wrong when Z_out is reactive
(coupling cap / transformer leakage): error ~ (Z_out - Re Z_out)/(Z_out + Z_load). The new check evaluates this with a small-signal AC solve
(monolithic vs chained stages, config + two knob points, --test-freqs band) in ~1 s, instead of after a 15 min verify-cpp.
Cases: resistive source, heavy load -> ok (control); reactive source, heavy load -> FAIL + estimate matches the --oracle-monolithic null;
reactive + ~no load -> ok-ish; --cut-check warn emits rc 0; off = old output; output of the old path unchanged when under the limit;
plus A7.2 fail-closed unit tests for non-finite/NaN cut_loading_error responses and all-skipped pot evaluations.
Usage: python3 gearmodkit/kit/tests/test_cut_loading_check.py [path/to/gmk.py]"""
import contextlib
import io
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

_HERE = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_GMK = os.path.join(os.path.dirname(_HERE), "tools", "gmk.py")
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else _DEFAULT_GMK
KIT = os.path.dirname(os.path.dirname(GMK))
TOOLS = os.path.join(KIT, "tools")
MODELS = os.path.join(KIT, "models", "audio_std.lib")

if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk.dk import partition  # noqa: E402
import numpy as np  # noqa: E402

NET = """# cut loading: IN-RS-[CS]-N1 || RB ; N1-RC-N2-RL-OUT ; OUT-RO-0 + diode
RS  R 10k  1=IN 2=%(a)s
%(cs)sRB  R 10k  1=N1 2=0
RC  R 1k   1=N1 2=N2
RL  R %(rl)s   1=N2 2=OUT
RO  R 10k  1=OUT 2=0
D1  D 1N4148 A=OUT K=0
"""


def _write_net(td, name, reactive, rl):
    p = pathlib.Path(td) / (name + ".net")
    p.write_text(
        NET % dict(
            a="NA" if reactive else "N1",
            cs="CS  C 10n  1=NA 2=N1\n" if reactive else "",
            rl=rl,
        ),
        encoding="utf-8",
    )
    return str(p)


def _run_part(n, *extra, load="off"):
    return subprocess.run(
        [
            sys.executable, "-I", GMK, "dk", "partition", n,
            "--models", MODELS, "--in", "IN", "--out", "OUT", "--cut", "N1",
            "--gnd", "0", "--board", "", "--cut-load", load, *extra,
        ],
        capture_output=True, text=True, timeout=120,
    )


def _err_db(r):
    m = re.search(r"cut N1: loading error (-?\d+\.\d) dB (\w+)", r.stdout)
    return (float(m.group(1)), m.group(2)) if m else (None, None)


def _base_opt(outdir, cc_mode, load="off"):
    return {
        "--board": "",
        "--set": "",
        "--close": "",
        "--gnd": "0",
        "--map": "",
        "--models": MODELS,
        "--load": "",
        "--in": "IN",
        "--out": "OUT",
        "--f": "1000",
        "--levels": "0",
        "--per": "auto",
        "--ana": "10",
        "--ppc": "auto",
        "--csv": None,
        "--print": "",
        "--solve": "",
        "--rs": "0",
        "--core": "on",
        "--at": "",
        "--linearize": "",
        "--param": None,
        "--target": None,
        "--fit": "",
        "--config": "",
        "--outdir": outdir,
        "--name": "a72test",
        "--table": "",
        "--table-fs": "",
        "--table-vin": "",
        "--opamp": "",
        "--lo": "-30",
        "--hi": "0",
        "--pre": "0.05",
        "--atk": "0.2",
        "--rel": "0.5",
        "--fs": "48000",
        "--os": None,
        "--os-max": None,
        "--os-config": "",
        "--inner-steps": "0",
        "--temp": "27",
        "--stereo-link": "",
        "--stereo-link-det": "peak",
        "--level": "0",
        "--dur": "0.05",
        "--bench-sec": "0.5",
        "--oracle-wav": None,
        "--cut": "N1",
        "--cut-check": cc_mode,
        "--cut-load": load,
        "--linearize-stage1": "",
        "--null": "-60",
        "--test-pots": "",
        "--names": "",
        "--knob-report": "",
        "--vfs-in": None,
        "--vfs-out": "1",
        "--test-freqs": "50,1000,15000",
        "--null-freqs": "1000,5000,15000",
        "--decisions": None,
        "--no-sym-fold": False,
        "_raw_a": [],
    }


def _invoke_partition(net_path, outdir, cc_mode, mock_cut_fn):
    buf = io.StringIO()
    exit_exc = None
    with mock.patch.object(partition, "cut_loading_error", side_effect=mock_cut_fn):
        with contextlib.redirect_stdout(buf):
            try:
                partition.dk_partition(net_path, _base_opt(outdir, cc_mode))
            except SystemExit as exc:
                exit_exc = exc
    return buf.getvalue(), exit_exc


class TestCutLoadingCheckCLI(unittest.TestCase):
    def test_cli_cut_loading_matrix(self):
        with tempfile.TemporaryDirectory(prefix="gmk_cut_") as td:
            res_heavy = _write_net(td, "rh", False, "10k")
            res_light = _write_net(td, "rl", False, "1G")
            rea_heavy = _write_net(td, "eh", True, "10k")
            rea_light = _write_net(td, "el", True, "1G")

            # control 1: resistive source + heavy reverse load is exact (Thevenin) -> passes, error at numeric floor
            for n, lab in ((res_heavy, "resistive/heavy"), (res_light, "resistive/light")):
                r = _run_part(n)
                e, lv = _err_db(r)
                self.assertEqual(r.returncode, 0, f"{lab}: control must pass rc=0\n{r.stdout}{r.stderr}")
                self.assertTrue(e is not None and e <= -120 and lv == "ok", f"{lab}: got {e} {lv}")

            # reactive source + heavy load -> FAIL before any emit, message names node, limit, and way out
            r = _run_part(rea_heavy)
            e, lv = _err_db(r)
            self.assertNotEqual(r.returncode, 0, f"reactive/heavy must FAIL\n{r.stdout}{r.stderr}")
            self.assertTrue(lv == "FAIL" and e is not None and e > -60, f"got {e} {lv}")
            self.assertIn("not transparent", r.stdout + r.stderr)
            self.assertIn("--cut-check", r.stdout + r.stderr)

            # estimate agrees with the real oracle null at the same frequency
            r1 = _run_part(
                rea_heavy, "--cut-check", "warn", "--oracle-monolithic",
                "--test-freqs", "1000", "--level", "-20", "--test-pots", "0.5",
            )
            e1, _ = _err_db(r1)
            m = re.search(r"null\s+(-?\d+\.\d+) dB", r1.stdout)
            self.assertIsNotNone(m, f"oracle null parsed\n{r1.stdout}{r1.stderr}")
            self.assertIsNotNone(e1, f"cut error parsed\n{r1.stdout}{r1.stderr}")
            self.assertLess(abs(e1 - float(m.group(1))), 3.0, f"estimate {e1} vs oracle {m.group(1)}")
            self.assertIn("FAIL", r1.stdout)
            self.assertIn("oracle", r1.stdout)

            # reactive source with ~no reverse load: error small -> not blocked at 1 kHz band
            r = _run_part(rea_light, "--test-freqs", "1000")
            e, _ = _err_db(r)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(e is not None and e < -55, f"got {e}")

            # --cut-check warn emits (rc 0); off prints no cut lines; invalid rejected
            rw = _run_part(rea_heavy, "--cut-check", "warn")
            self.assertEqual(rw.returncode, 0, rw.stdout + rw.stderr)
            self.assertIn("FAIL", rw.stdout)

            ro = _run_part(rea_heavy, "--cut-check", "off")
            self.assertEqual(ro.returncode, 0, ro.stdout + ro.stderr)
            self.assertNotIn("loading error", ro.stdout)

            rb = _run_part(rea_heavy, "--cut-check", "maybe")
            self.assertNotEqual(rb.returncode, 0)
            self.assertIn("--cut-check must be", rb.stdout + rb.stderr)

            # unchanged: under the limit, oracle lines are identical with check on and off
            a = _run_part(res_heavy, "--oracle-monolithic", "--test-freqs", "1000", "--level", "-20")
            b = _run_part(res_heavy, "--cut-check", "off", "--oracle-monolithic", "--test-freqs", "1000", "--level", "-20")
            oa = [l for l in a.stdout.splitlines() if l.strip().startswith(("partition", "oracle"))]
            ob = [l for l in b.stdout.splitlines() if l.strip().startswith(("partition", "oracle"))]
            self.assertEqual(a.returncode, 0)
            self.assertTrue(oa)
            self.assertEqual(oa, ob)

            # loaded cut: reactive/heavy transparent
            rn = _run_part(
                rea_heavy, "--oracle-monolithic", "--test-freqs", "1000,15000",
                "--level", "-20", "--test-pots", "0.5", load="on",
            )
            en, lvn = _err_db(rn)
            nn = [float(x) for x in re.findall(r"null\s+(-?\d+\.\d+) dB", rn.stdout)]
            self.assertEqual(rn.returncode, 0, rn.stdout + rn.stderr)
            self.assertEqual(lvn, "ok", f"linear {en} {lvn}, oracle {nn}")
            self.assertTrue(nn and max(nn) <= -60, f"oracle {nn}")


class TestCutLoadingFailClosedA72(unittest.TestCase):
    def test_cut_loading_error_raises_on_nonfinite(self):
        cases = [
            ("nan_mono", complex(float("nan"), 0.0), 1.0 + 0j, 1.0 + 0j),
            ("nan_stage_out", 1.0 + 0j, complex(float("nan"), 0.0), 1.0 + 0j),
            ("nan_stage_in", 1.0 + 0j, 1.0 + 0j, complex(float("nan"), 0.0)),
            ("inf_mono", complex(float("inf"), 0.0), 1.0 + 0j, 1.0 + 0j),
        ]
        for label, h_mono, st_out, st_in in cases:
            with self.subTest(case=label):
                with (
                    mock.patch.object(partition, "_ac_node", side_effect=[st_in, h_mono, h_mono, 1.0 + 0j]),
                    mock.patch.object(partition, "_ac_out", return_value=st_out),
                ):
                    with self.assertRaises(ValueError) as ctx:
                        partition.cut_loading_error({}, [{}, {}], ["N1"], "OUT", [1000.0])
                    self.assertIn("non-finite", str(ctx.exception).lower())

    def test_cut_check_fail_rejects_nan_returns_before_emit(self):
        cases = [
            ("both_nan", lambda *_a, **_kw: ({"N1": float("nan")}, float("nan"))),
            ("e2e_nan", lambda *_a, **_kw: ({"N1": -120.0}, float("nan"))),
            ("per_cut_nan", lambda *_a, **_kw: ({"N1": float("nan")}, -120.0)),
        ]
        with tempfile.TemporaryDirectory(prefix="gmk_a72_nan_") as td:
            net_path = _write_net(td, "rh", False, "10k")
            for label, fn in cases:
                with self.subTest(case=label):
                    outdir = os.path.join(td, f"out_{label}")
                    out, exc = _invoke_partition(net_path, outdir, "fail", fn)
                    self.assertIsNotNone(exc, f"{label}: expected SystemExit, got output:\n{out}")
                    msg = f"{out}\n{exc}"
                    self.assertIn("FAIL", msg)
                    self.assertTrue("non-finite" in msg.lower() or "nan" in msg.lower(), msg)
                    self.assertFalse(
                        os.path.exists(os.path.join(outdir, "a72test_dk.h")),
                        f"{label}: header must NOT be written on non-finite cut-check",
                    )

    def test_cut_check_fail_rejects_all_skipped_pots_before_emit(self):
        def _always_singular(*_a, **_kw):
            raise np.linalg.LinAlgError("singular")

        with tempfile.TemporaryDirectory(prefix="gmk_a72_skip_") as td:
            net_path = _write_net(td, "rh", False, "10k")
            outdir = os.path.join(td, "out_skip")
            out, exc = _invoke_partition(net_path, outdir, "fail", _always_singular)
            self.assertIsNotNone(exc, f"expected SystemExit when all pots skipped, got:\n{out}")
            msg = f"{out}\n{exc}"
            self.assertIn("FAIL", msg)
            self.assertNotIn("-300.0 dB ok", msg)
            self.assertFalse(
                os.path.exists(os.path.join(outdir, "a72test_dk.h")),
                "header must NOT be written when all pots are skipped",
            )

    def test_cut_check_warn_reports_warn_on_nan_and_all_skipped(self):
        cases = [
            ("both_nan", lambda *_a, **_kw: ({"N1": float("nan")}, float("nan"))),
            ("e2e_nan", lambda *_a, **_kw: ({"N1": -120.0}, float("nan"))),
            ("per_cut_nan", lambda *_a, **_kw: ({"N1": float("nan")}, -120.0)),
            ("all_skipped", mock.Mock(side_effect=np.linalg.LinAlgError("singular"))),
        ]
        with tempfile.TemporaryDirectory(prefix="gmk_a72_warn_") as td:
            net_path = _write_net(td, "rh", False, "10k")
            for label, fn in cases:
                with self.subTest(case=label):
                    outdir = os.path.join(td, f"out_warn_{label}")
                    out, exc = _invoke_partition(net_path, outdir, "warn", fn)
                    self.assertIsNone(exc, f"{label}: warn mode must not SystemExit, got {exc}\n{out}")
                    self.assertIn("WARN", out, f"{label}: expected WARN in output:\n{out}")
                    self.assertNotRegex(out, r"\bok\b", f"{label}: must NOT print ok:\n{out}")

    def test_cut_check_partial_pot_nonfinite_valueerror_fails_closed(self):
        # M1: POT-bearing netlist gives cc_pots=[None, 0.25, 0.75]; call 2 raises ValueError('non-finite ...')
        # while calls 1 & 3 return finite values. Must still fail closed under --cut-check fail and warn without ok.
        pot_net = (
            "# cut loading with POT so cc_pots=[None, 0.25, 0.75]\n"
            "P1  POT 10k  HI=IN W=NA LO=0\n"
            "RS  R 10k    1=NA 2=N1\n"
            "RB  R 10k    1=N1 2=0\n"
            "RC  R 1k     1=N1 2=N2\n"
            "RL  R 10k    1=N2 2=OUT\n"
            "RO  R 10k    1=OUT 2=0\n"
            "D1  D 1N4148 A=OUT K=0\n"
        )
        with tempfile.TemporaryDirectory(prefix="gmk_a72b_m1_") as td:
            net_path = pathlib.Path(td) / "pot_rh.net"
            net_path.write_text(pot_net, encoding="utf-8")

            # fail mode: must raise SystemExit, mention FAIL & non-finite, and NOT emit header
            outdir_fail = os.path.join(td, "out_fail")
            side_effect_fail = [
                ({"N1": -140.0}, -140.0),
                ValueError("non-finite cut-loading response"),
                ({"N1": -140.0}, -140.0),
            ]
            out_fail, exc_fail = _invoke_partition(str(net_path), outdir_fail, "fail", side_effect_fail)
            self.assertIsNotNone(exc_fail, f"expected SystemExit for partial-pot non-finite ValueError:\n{out_fail}")
            msg_fail = f"{out_fail}\n{exc_fail}"
            self.assertIn("FAIL", msg_fail)
            self.assertIn("non-finite", msg_fail.lower())
            self.assertFalse(
                os.path.exists(os.path.join(outdir_fail, "a72test_dk.h")),
                "header must NOT be written when one pot raises non-finite ValueError",
            )

            # warn mode: must NOT exit non-zero, mention WARN & non-finite, and NOT print 'ok' for cut lines
            outdir_warn = os.path.join(td, "out_warn")
            side_effect_warn = [
                ({"N1": -140.0}, -140.0),
                ValueError("non-finite cut-loading response"),
                ({"N1": -140.0}, -140.0),
            ]
            out_warn, exc_warn = _invoke_partition(str(net_path), outdir_warn, "warn", side_effect_warn)
            self.assertIsNone(exc_warn, f"warn mode must not SystemExit, got {exc_warn}\n{out_warn}")
            self.assertIn("WARN", out_warn)
            self.assertIn("non-finite", out_warn.lower())
            cut_lines = [l for l in out_warn.splitlines() if l.strip().startswith("cut ")]
            self.assertTrue(cut_lines, f"expected cut lines in output:\n{out_warn}")
            for line in cut_lines:
                self.assertNotRegex(line, r"\bok\b", f"cut line must NOT print ok:\n{line}")

    def test_cut_check_partial_pot_other_valueerror_passes_control(self):
        # M2: control where call 2 raises a non-'non-finite' ValueError('DC failed') while calls 1 & 3 are finite.
        # Under --cut-check fail, this must skip pot=0.25 without setting nonfinite=True and pass cleanly.
        pot_net = (
            "# cut loading with POT so cc_pots=[None, 0.25, 0.75]\n"
            "P1  POT 10k  HI=IN W=NA LO=0\n"
            "RS  R 10k    1=NA 2=N1\n"
            "RB  R 10k    1=N1 2=0\n"
            "RC  R 1k     1=N1 2=N2\n"
            "RL  R 10k    1=N2 2=OUT\n"
            "RO  R 10k    1=OUT 2=0\n"
            "D1  D 1N4148 A=OUT K=0\n"
        )
        with tempfile.TemporaryDirectory(prefix="gmk_a72b_m2_") as td:
            net_path = pathlib.Path(td) / "pot_rh.net"
            net_path.write_text(pot_net, encoding="utf-8")
            outdir = os.path.join(td, "out_ctrl")
            side_effect = [
                ({"N1": -140.0}, -140.0),
                ValueError("DC failed"),
                ({"N1": -140.0}, -140.0),
            ]
            out, exc = _invoke_partition(str(net_path), outdir, "fail", side_effect)
            self.assertIsNone(exc, f"non-non-finite ValueError should be skipped cleanly, got {exc}\n{out}")
            self.assertNotIn("non-finite", out.lower())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
