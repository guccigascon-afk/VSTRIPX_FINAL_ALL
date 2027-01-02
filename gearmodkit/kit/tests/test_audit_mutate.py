"""Unit tests for kit/tools/extra/audit_mutate.py (K7 slice).

Covers CLI usage guards, base netlist fail-closed checks, baseline failure
cleanup, all 20 mutation operators and their generated artifacts, --board
filtering/forwarding, scoring rules (rc, Traceback, case-insensitive target),
and a live end-to-end smoke test on a minimal valid netlist.
"""
import contextlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

KIT_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = KIT_DIR / "tools"
EXTRA_DIR = TOOLS_DIR / "extra"
AUDIT_MUTATE_PY = EXTRA_DIR / "audit_mutate.py"

for _p in (str(TOOLS_DIR), str(EXTRA_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_mutate  # noqa: E402
import gmk.core  # noqa: E402

VALID_NET = (
    ".section MAIN 1\n"
    "R1 R 10k 1=IN 2=OUT\n"
    "R2 R 10k 1=OUT 2=0V\n"
    "R3 R 10k 1=IN 2=0V\n"
)

BOARD_NET = (
    ".section AMP 1\n"
    "R1 R 10k 1=IN 2=OUT\n"
    "R2 R 10k 1=OUT 2=0V\n"
    "R3 R 10k 1=IN 2=0V\n"
    ".section PSU 1\n"
    "C1 C 100u 1=VCC 2=0V\n"
    "C2 C 100u 1=VCC 2=0V\n"
)


def _fake_run_cmd_factory(
    *,
    baseline_fail=None,
    override_for_file=None,
    captured=None,
    snapshot_files=None,
):
    """Build a fake gmk.core.run_cmd returning controlled rc/stdout/stderr."""
    override_for_file = override_for_file or {}

    def _run_cmd(cmd, default_timeout=60.0, **kwargs):
        args = list(cmd)
        if captured is not None:
            captured.append(args)
        # Identify target file/label from command arguments
        joined = " ".join(args)
        key = None
        for token in args:
            base = os.path.basename(token)
            if re.match(r"^(base|m\d\d|h\d\d)\.(csv|h|net)$", base):
                key = base
                break
        if snapshot_files is not None:
            for token in args:
                if os.path.isfile(token) and "gmk_mut_" in token:
                    snapshot_files[os.path.basename(token)] = Path(token).read_text(
                        encoding="utf-8"
                    )
        # Baseline calls
        if "check_sync.py" in joined and "base.h" in joined:
            if baseline_fail == "check_sync":
                return types.SimpleNamespace(returncode=1, stdout="FAIL baseline cs", stderr="")
            return types.SimpleNamespace(returncode=0, stdout="PASS", stderr="")
        if "s1_check.py" in joined and "bom-diff" in joined and "base.csv" in joined:
            if baseline_fail == "bom-diff":
                return types.SimpleNamespace(returncode=1, stdout="FAIL baseline bom", stderr="")
            return types.SimpleNamespace(returncode=0, stdout="PASS", stderr="")

        # Mutation target defaults (all 20 caught cleanly)
        defaults = {
            "m01.net": (1, "FAIL duplicate ref R1"),
            "m02.net": (1, "FAIL floating node MUT_ORPHAN"),
            "m03.net": (1, "FAIL bad value on RMUT_B"),
            "m04.net": (1, "FAIL missing pins on RMUT_P"),
            "m05.net": (1, "FAIL bad pin syntax on RMUT_S"),
            "h06.h": (1, "FAIL mismatch R1"),
            "h07.h": (1, "FAIL SHADOW literal"),
            "h08.h": (1, "FAIL #define R1"),
            "h09.h": (1, "FAIL gmk marker without reason"),
            "h10.h": (1, "FAIL STALE header"),
            "m11.csv": (1, "FAIL value mismatch R1"),
            "m12.csv": (1, "FAIL invalid qty"),
            "m13.csv": (1, "FAIL missing in BOM"),
            "m14.csv": (1, "FAIL not drawn RMUT_M"),
            "m15.csv": (1, "FAIL R1: dnp in BOM"),
            "m16.net": (1, "FAIL op-compare TP1"),
            "m20.net": (1, "FAIL unknown model MISSING_MOD"),
        }
        if "--set" in args:
            key = "M17"
            defaults[key] = (1, "FAIL unknown ref NO_SUCH_REF")
        elif "--close" in args:
            key = "M18"
            defaults[key] = (1, "FAIL bad --close pin on R1")
        elif "--f" in args and "0:1000:5" in args:
            key = "M19"
            defaults[key] = (1, "FAIL require f0 > 0")

        if key in override_for_file:
            rc, out = override_for_file[key]
        else:
            rc, out = defaults.get(key, (0, ""))
        return types.SimpleNamespace(returncode=rc, stdout=out, stderr="")

    return _run_cmd


class TestAuditMutateCliAndGuards(unittest.TestCase):
    def test_cli_no_args_and_unknown_subcommand_exit_with_doc(self):
        for extra in ([], ["unknown-cmd"]):
            with self.subTest(extra=extra):
                r = subprocess.run(
                    [sys.executable, "-I", str(AUDIT_MUTATE_PY), *extra],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=30,
                )
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("audit-mutate", r.stdout + r.stderr)

    def test_cmd_wrong_arity_exits_with_usage(self):
        for argv in ([], ["a.net", "b.net"]):
            with self.subTest(argv=argv):
                with self.assertRaises(SystemExit) as cm:
                    audit_mutate.cmd_audit_mutate(argv)
                self.assertIn("audit-mutate", str(cm.exception))

    def test_structural_error_in_base_netlist_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            bad_net = Path(td) / "bad.net"
            bad_net.write_text(".section T 1\nR1 R 1k\n", encoding="utf-8")
            with self.assertRaises(SystemExit) as cm:
                audit_mutate.cmd_audit_mutate([str(bad_net)])
            self.assertIn("FAIL base netlist has structural errors", str(cm.exception))

    def test_netlist_without_resistor_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            cap_net = Path(td) / "cap.net"
            cap_net.write_text(
                ".section T 1\nC1 C 10u 1=IN 2=0V\nC2 C 10u 1=IN 2=0V\n",
                encoding="utf-8",
            )
            with self.assertRaises(SystemExit) as cm:
                audit_mutate.cmd_audit_mutate([str(cap_net)])
            self.assertIn("FAIL need at least one R", str(cm.exception))

    def test_board_filter_without_resistor_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "board.net"
            net.write_text(BOARD_NET, encoding="utf-8")
            with self.assertRaises(SystemExit) as cm:
                audit_mutate.cmd_audit_mutate([str(net), "--board", "PSU"])
            self.assertIn("FAIL need at least one R", str(cm.exception))

    def test_baseline_failure_exits_and_cleans_tempdir(self):
        for target in ("check_sync", "bom-diff"):
            with self.subTest(target=target):
                with tempfile.TemporaryDirectory() as td:
                    net = Path(td) / "ok.net"
                    net.write_text(VALID_NET, encoding="utf-8")
                    captured = []
                    fake = _fake_run_cmd_factory(baseline_fail=target, captured=captured)
                    with mock.patch.object(gmk.core, "run_cmd", side_effect=fake):
                        with self.assertRaises(SystemExit) as cm:
                            audit_mutate.cmd_audit_mutate([str(net)])
                    msg = str(cm.exception)
                    self.assertIn(f"FAIL audit-mutate baseline ({target}) failed:", msg)
                    # Temp dir created by mkdtemp must be removed
                    mut_dirs = {
                        os.path.dirname(tok)
                        for cmd in captured
                        for tok in cmd
                        if "gmk_mut_" in tok
                    }
                    self.assertEqual(len(mut_dirs), 1)
                    self.assertFalse(os.path.exists(next(iter(mut_dirs))))


class TestAuditMutateOperatorsAndScoring(unittest.TestCase):
    def test_all_20_mutations_caught_artifacts_and_cleanup(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "ok.net"
            net.write_text(VALID_NET, encoding="utf-8")
            captured = []
            snaps = {}
            buf = io.StringIO()
            fake = _fake_run_cmd_factory(captured=captured, snapshot_files=snaps)
            with mock.patch.object(gmk.core, "run_cmd", side_effect=fake):
                with contextlib.redirect_stdout(buf):
                    audit_mutate.cmd_audit_mutate([str(net)])

            out = buf.getvalue()
            self.assertIn("Mutation score: 20/20", out)
            self.assertEqual(out.count("CAUGHT"), 20)
            self.assertNotIn("ESCAPE!", out)
            for idx in range(1, 21):
                self.assertIn(f"M{idx:02d} ", out)

            # 2 baseline + 20 mutation invocations, all using isolated -I mode
            self.assertEqual(len(captured), 22)
            for cmd in captured:
                self.assertEqual(cmd[1], "-I")

            # Temp dir cleaned up after successful run
            mut_dirs = {
                os.path.dirname(tok)
                for cmd in captured
                for tok in cmd
                if "gmk_mut_" in tok
            }
            self.assertEqual(len(mut_dirs), 1)
            self.assertFalse(os.path.exists(next(iter(mut_dirs))))

            # Spot-check generated mutation payloads
            self.assertIn("board,status,refs,value_as_printed,qty", snaps["base.csv"])
            self.assertIn("constexpr double R1 = 10000;", snaps["base.h"])
            self.assertIn("R1 R 1k 1=A_MUT 2=B_MUT", snaps["m01.net"])
            self.assertIn("MUT_ORPHAN", snaps["m02.net"])
            self.assertIn("RMUT_B R BADVAL", snaps["m03.net"])
            self.assertIn("RMUT_P R 1k", snaps["m04.net"])
            self.assertIn("RMUT_S R 1k BADPIN", snaps["m05.net"])
            self.assertIn("constexpr double R1 = 11000;", snaps["h06.h"])
            self.assertIn("kShadow", snaps["h07.h"])
            self.assertIn("#define R1", snaps["h08.h"])
            self.assertIn("// gmk:off", snaps["h09.h"])
            self.assertIn("0" * 64, snaps["h10.h"])
            self.assertIn(",R1,999M,1", snaps["m11.csv"])
            self.assertIn(",1.5", snaps["m12.csv"])
            self.assertEqual(
                len(snaps["m13.csv"].strip().splitlines()),
                len(snaps["base.csv"].strip().splitlines()) - 1,
            )
            self.assertIn("RMUT_M", snaps["m14.csv"])
            self.assertIn(",dnp,R1,", snaps["m15.csv"])
            self.assertIn("TP1", snaps["m16.net"])
            self.assertIn("MISSING_MOD", snaps["m20.net"])

    def test_scoring_escape_cases_fail_closed(self):
        cases = [
            ("rc_zero", {"m01.net": (0, "R1")}, "M01 dup ref"),
            ("traceback", {"m02.net": (1, "Traceback (most recent call last): MUT_ORPHAN")}, "M02 floating net"),
            ("wrong_target", {"h10.h": (1, "FAIL unrelated message")}, "M10 STALE header"),
        ]
        for name, override, label in cases:
            with self.subTest(case=name):
                with tempfile.TemporaryDirectory() as td:
                    net = Path(td) / "ok.net"
                    net.write_text(VALID_NET, encoding="utf-8")
                    buf = io.StringIO()
                    fake = _fake_run_cmd_factory(override_for_file=override)
                    with mock.patch.object(gmk.core, "run_cmd", side_effect=fake):
                        with contextlib.redirect_stdout(buf):
                            with self.assertRaises(SystemExit) as cm:
                                audit_mutate.cmd_audit_mutate([str(net)])
                    self.assertEqual(cm.exception.code, 1)
                    out = buf.getvalue()
                    self.assertIn("Mutation score: 19/20", out)
                    self.assertIn("ESCAPE!", out)
                    self.assertIn(label, out)

    def test_target_matching_is_case_insensitive(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "ok.net"
            net.write_text(VALID_NET, encoding="utf-8")
            buf = io.StringIO()
            fake = _fake_run_cmd_factory(
                override_for_file={
                    "m02.net": (1, "fail floating node mut_orphan"),
                    "h10.h": (1, "stale header detected"),
                }
            )
            with mock.patch.object(gmk.core, "run_cmd", side_effect=fake):
                with contextlib.redirect_stdout(buf):
                    audit_mutate.cmd_audit_mutate([str(net)])
            self.assertIn("Mutation score: 20/20", buf.getvalue())

    def test_board_option_filters_bom_and_forwards_flag(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "board.net"
            net.write_text(BOARD_NET, encoding="utf-8")
            captured = []
            snaps = {}
            buf = io.StringIO()
            fake = _fake_run_cmd_factory(captured=captured, snapshot_files=snaps)
            with mock.patch.object(gmk.core, "run_cmd", side_effect=fake):
                with contextlib.redirect_stdout(buf):
                    audit_mutate.cmd_audit_mutate([str(net), "--board", "AMP"])

            self.assertIn("Mutation score: 20/20", buf.getvalue())
            self.assertIn("AMP,fitted,R1,", snaps["base.csv"])
            self.assertNotIn("C1", snaps["base.csv"])
            self.assertIn("board AMP", snaps["h10.h"])
            board_cmds = [c for c in captured if "--board" in c]
            # baseline cs, baseline bom-diff, M06..M10 (5), M11..M15 (5), M17, M18
            self.assertEqual(len(board_cmds), 14)

    def test_live_end_to_end_audit_mutate_smoke(self):
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "valid.net"
            net.write_text(VALID_NET, encoding="utf-8")
            r = subprocess.run(
                [sys.executable, "-I", str(AUDIT_MUTATE_PY), "audit-mutate", str(net)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=td,
                timeout=120,
            )
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, f"live audit-mutate failed:\n{out}")
            self.assertIn("Mutation score: 20/20", out)
            self.assertNotIn("ESCAPE!", out)
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
