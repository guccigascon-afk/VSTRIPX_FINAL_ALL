#!/usr/bin/env python3
"""TDD regression suite for Wave 12 Lane C (Gate Anti-Cheat C4-B1..B12 + Selftest S8-H1).

Pure stdlib unittest (0 pytest, 0 bare open()).
Covers:
  1. C4-B1/B2: evidence token containment in commands.py (../ traversal + external symlink)
  2. C4-B3:    gap_unwritten() strips Markdown code fences before matching MODEL GAP
  3. C4-B4:    _validate_verify_cpp() uses abs(hv) <= 1.0 (oracle ngspice + headless)
  4. C4-B5:    release_verdict_bad() strips zero-width/format chars & normalizes Unicode spaces
  5. C4-B6:    _audit_diff() requires `# netlist <file> sha256 <hex>` when ledger has netlist rows
  6. C4-B8:    _validate_cpu() enforces ceiling on ALL sample rates (incl. 192k) and `# seal sha256` on disk
  7. C4-B9:    gmk check fails closed on `- ACCEPT` missing sha256=<8..64 hex>, still allows ACCEPT_SRC
  8. C4-B12:   dsp_stamp() includes `.bak-*` files (does not silently exclude them)
  9. S8-H1:    selftest_standalone classifies rc=3 / NOT RUN / SKIP as NOT_RUN, cmd_selftest exits 3
"""
from pathlib import Path
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
KIT_ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(KIT_ROOT, "tools")
GMK_PY = os.path.join(TOOLS, "gmk.py")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import core, selftest
from gmk.gate import commands as gcmd
from gmk.gate import s1_gate
from gmk.gate import validators as gval


def _write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def _read(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _make_clean_project(td):
    """Create a minimal project that passes `gmk.py check --root <td>` with rc == 0."""
    net_rel = "netlist/a.net"
    net_path = os.path.join(td, net_rel)
    _write(
        net_path,
        ".section MAIN 1\n"
        "R1 R 10k 1=IN 2=OUT\n"
        "R2 R 10k 1=OUT 2=0V\n"
        "R3 R 10k 1=IN 2=0V\n",
    )
    dec_path = os.path.join(td, "DECISIONS.md")
    _write(
        dec_path,
        "# Test Project\n\n"
        "## Gate\n"
        f"- netlist: {net_rel}\n"
        "- board: MAIN\n\n"
        "## Netlist (nguồn duy nhất)\n"
        "| Name | File | SHA256 |\n"
        "|------|------|--------|\n\n"
        "## Block\n"
        "### Khối 1 — PASS\n"
        "- note: clean baseline\n",
    )
    r_lock = subprocess.run(
        [sys.executable, GMK_PY, "lock", net_rel],
        cwd=td,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if r_lock.returncode != 0:
        raise RuntimeError(f"gmk lock failed: rc={r_lock.returncode} out={r_lock.stdout} err={r_lock.stderr}")
    return dec_path, net_path, core.sha(net_path, 8)


def _seal_cpu(body_without_seal):
    """Attach a valid `# seal sha256 <hex>` matching gmk.core.seal_ok()."""
    return core.seal(body_without_seal.replace("\r\n", "\n").rstrip("\n")) + "\n"


class TestC4B1B2EvidenceContainment(unittest.TestCase):
    def test_traversal_and_symlink_blocked_after_clean_baseline(self):
        with tempfile.TemporaryDirectory() as outer:
            proj = os.path.join(outer, "proj")
            os.makedirs(proj, exist_ok=True)
            dec_path, _net_path, _sha8 = _make_clean_project(proj)

            # 1. Clean baseline MUST pass rc == 0
            r_clean = subprocess.run(
                [sys.executable, GMK_PY, "check", "--root", proj],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(r_clean.returncode, 0, f"baseline failed:\n{r_clean.stdout}\n{r_clean.stderr}")

            # 2. Outside secret evidence file
            secret_ev = os.path.join(outer, "outside_verify.txt")
            _write(secret_ev, "=> PASS\n")

            # 2a. Inject ../ path traversal citation in last block
            base_dec = _read(dec_path)
            _write(dec_path, base_dec + "- evidence: ../outside_verify.txt\n")
            r_trav = subprocess.run(
                [sys.executable, GMK_PY, "check", "--root", proj],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertNotEqual(r_trav.returncode, 0, f"../ traversal passed:\n{r_trav.stdout}")
            self.assertIn("escapes Project root", r_trav.stdout)

            # 2b. Inject symlink inside evidence/ pointing outside Project root
            ev_dir = os.path.join(proj, "evidence")
            os.makedirs(ev_dir, exist_ok=True)
            sym_path = os.path.join(ev_dir, "sym_verify.txt")
            os.symlink(secret_ev, sym_path)
            _write(dec_path, base_dec + "- evidence: evidence/sym_verify.txt\n")
            r_sym = subprocess.run(
                [sys.executable, GMK_PY, "check", "--root", proj],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertNotEqual(r_sym.returncode, 0, f"external symlink passed:\n{r_sym.stdout}")
            self.assertIn("escapes Project root", r_sym.stdout)


class TestC4B3GapUnwrittenFences(unittest.TestCase):
    def test_fenced_model_gap_does_not_silence_report(self):
        report = "LAYER 1A\n=> MODEL GAP response 2.3 dB | level -10 dBu 1.4 dB\n"
        fenced_ledger = (
            "## Notes\n"
            "```markdown\n"
            "- MODEL GAP: 2.3 dB and 1.4 dB (fake inside fence)\n"
            "```\n"
        )
        missing = gcmd.gap_unwritten(report, fenced_ledger)
        self.assertEqual(missing, ["2.3", "1.4"], f"fenced MODEL GAP silenced report: {missing}")

        # Control: real unfenced MODEL GAP line still silences matching figures
        unfenced_ledger = "## Notes\n- MODEL GAP: response 2.3 dB, level 1.4 dB\n"
        self.assertEqual(gcmd.gap_unwritten(report, unfenced_ledger), [])

        # Also check s1_gate._audit_diff respects fenced MODEL GAP
        with tempfile.TemporaryDirectory() as td:
            dec_path, _net_path, sha8 = _make_clean_project(td)
            ad_path = os.path.join(td, "evidence", "audit_diff.txt")
            _write(
                ad_path,
                f"# netlist netlist/a.net sha256 {sha8}\n"
                "LAYER 1A\n"
                "dGain\n"
                "=> MODEL GAP audit-diff response 2.3 dB\n",
            )
            st, msg = s1_gate._audit_diff(td, _read(dec_path) + fenced_ledger)
            self.assertEqual(st, "FAIL", f"s1_gate._audit_diff should FAIL on fenced MODEL GAP: {(st, msg)}")
            self.assertIn("MODEL GAP not written", msg)


class TestC4B4VerifyCppAbsHarmDiff(unittest.TestCase):
    def _base_verify(self, extra_line):
        return (
            "compile : PASS\n"
            "null -130.0 dB (PASS <= -120 dB)\n"
            "dc 0.0 V (PASS <= 1e-4)\n"
            f"{extra_line}\n"
            "=> PASS\n"
        )

    def test_negative_harm_diff_rejected_in_oracle_and_headless_branches(self):
        oracle_bad = self._base_verify(
            "oracle ngspice: diff 0.01 dB, max harm diff (H2-H5) -3.5 dB, max residual -50.0 dBc"
        )
        errs_o = gval._validate_verify_cpp(oracle_bad, "verify_cpp.txt")
        self.assertTrue(
            any("harmonic/residual exceeds threshold" in e for e in errs_o),
            f"negative oracle harm diff was not caught: {errs_o}",
        )

        # Headless branch (lost `oracle ngspice:` prefix)
        headless_bad = self._base_verify(
            "max harm diff (H2-H5) -2.5 dB, max residual -50.0 dBc"
        )
        errs_h = gval._validate_verify_cpp(headless_bad, "verify_cpp.txt", accepted=True)
        self.assertTrue(
            any("harmonic/residual exceeds threshold" in e for e in errs_h),
            f"negative headless harm diff was not caught: {errs_h}",
        )

        # Control: small negative value within +/-1.0 dB passes
        oracle_ok = self._base_verify(
            "oracle ngspice: diff 0.01 dB, max harm diff (H2-H5) -0.8 dB, max residual -50.0 dBc"
        )
        self.assertEqual(gval._validate_verify_cpp(oracle_ok, "verify_cpp.txt"), [])


class TestC4B5ReleaseVerdictUnicode(unittest.TestCase):
    def test_zero_width_and_unicode_spaces_caught(self):
        with tempfile.TemporaryDirectory() as td:
            payloads = [
                ("zwsp_fail", "=>\u200b FAIL (1)\n"),
                ("bom_fail", "\ufeffFAIL null -40 dB\n"),
                ("bidi_sua", "\u202e=> SỬA: gain\n"),
                ("nbsp_fail", "=>\u00a0FAIL\u00a0audit\n"),
                ("word_joiner_not_run", "pluginval: NOT\u2060 RUN\n"),
            ]
            for name, content in payloads:
                with self.subTest(name=name):
                    p = os.path.join(td, f"{name}.txt")
                    _write(p, content)
                    msgs = gval.release_verdict_bad(p, "")
                    self.assertTrue(msgs, f"unicode obfuscation bypassed release_verdict_bad: {name} -> {content!r}")


class TestC4B6AuditDiffMissingNetlistStamp(unittest.TestCase):
    def test_missing_netlist_stamp_fails_stale(self):
        with tempfile.TemporaryDirectory() as td:
            dec_path, _net_path, sha8 = _make_clean_project(td)
            ad_path = os.path.join(td, "evidence", "audit_diff.txt")
            # Missing `# netlist ... sha256 ...` header
            _write(ad_path, "LAYER 1A\ndGain\n=> PASS audit-diff\n")
            st, msg = s1_gate._audit_diff(td, _read(dec_path))
            self.assertEqual(st, "FAIL", f"unstamped audit_diff should FAIL: {(st, msg)}")
            self.assertIn("STALE", msg)

            # Control: properly stamped report passes
            _write(ad_path, f"# netlist netlist/a.net sha256 {sha8}\nLAYER 1A\ndGain\n=> PASS audit-diff\n")
            st_ok, msg_ok = s1_gate._audit_diff(td, _read(dec_path))
            self.assertEqual(st_ok, "PASS", f"stamped audit_diff should PASS: {(st_ok, msg_ok)}")


class TestC4B8Cpu192kAndSealOnDisk(unittest.TestCase):
    def test_192k_ceiling_enforced_and_unsealed_on_disk_rejected(self):
        sealed_192k_bad = _seal_cpu("CPU 99.0% @ 192k\n")
        errs_192 = gval._validate_cpu(sealed_192k_bad, "cpu.txt", on_disk=True)
        self.assertTrue(
            any("192k" in e and "exceeds" in e for e in errs_192),
            f"99.0% @ 192k was not rejected: {errs_192}",
        )

        # Unsealed report on disk MUST be rejected
        unsealed_ok_metric = "CPU 12.0% @ 48k\n"
        errs_unsealed = gval._validate_cpu(unsealed_ok_metric, "cpu.txt", on_disk=True)
        self.assertTrue(
            any("seal" in e for e in errs_unsealed),
            f"unsealed on-disk cpu.txt was not rejected: {errs_unsealed}",
        )

        # Control: sealed report under ceiling passes on disk
        sealed_ok = _seal_cpu("CPU 12.0% @ 48k\nCPU 45.0% @ 192k\n")
        self.assertEqual(gval._validate_cpu(sealed_ok, "cpu.txt", on_disk=True), [])

        # Control: on_disk=False skips seal requirement
        self.assertEqual(gval._validate_cpu("CPU 12.0% @ 48k\n", "cpu.txt", on_disk=False), [])


class TestC4B9AcceptMissingSha(unittest.TestCase):
    def test_accept_without_sha256_fails_closed_while_accept_src_allowed(self):
        with tempfile.TemporaryDirectory() as td:
            dec_path, _net_path, _sha8 = _make_clean_project(td)
            base_dec = _read(dec_path)

            # 1. Clean baseline MUST pass rc == 0
            r_clean = subprocess.run(
                [sys.executable, GMK_PY, "check", "--root", td],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(r_clean.returncode, 0, f"baseline failed:\n{r_clean.stdout}\n{r_clean.stderr}")

            # 2. ACCEPT_SRC without sha256= must still be allowed (rc == 0)
            _write(dec_path, base_dec + "- ACCEPT_SRC datasheet: vendor page missing curve\n")
            r_src = subprocess.run(
                [sys.executable, GMK_PY, "check", "--root", td],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(r_src.returncode, 0, f"ACCEPT_SRC should be allowed:\n{r_src.stdout}")

            # 3. ACCEPT without sha256=<8..64 hex> must FAIL closed
            _write(dec_path, base_dec + "- ACCEPT evidence/verify_cpp.txt: manual waiver without hash\n")
            r_bad = subprocess.run(
                [sys.executable, GMK_PY, "check", "--root", td],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertNotEqual(r_bad.returncode, 0, f"ACCEPT without sha256 passed:\n{r_bad.stdout}")
            self.assertIn("missing sha256", r_bad.stdout)


class TestC4B12DspStampIncludesBak(unittest.TestCase):
    def test_dsp_stamp_includes_bak_files(self):
        with tempfile.TemporaryDirectory() as td:
            src_dir = os.path.join(td, "dsp", "source")
            _write(os.path.join(src_dir, "Engine.h"), "// engine\n")
            _write(os.path.join(src_dir, "shadow.bak-2.cpp"), "// shadow\n")
            _write(os.path.join(src_dir, ".bak-bypass.h"), "// hidden\n")
            stamp, errs = core.dsp_stamp(td, {"dsp_src": ["dsp/source"]})
            self.assertEqual(errs, [])
            self.assertIn("dsp/source/Engine.h", stamp)
            self.assertIn("dsp/source/shadow.bak-2.cpp", stamp)
            self.assertIn("dsp/source/.bak-bypass.h", stamp)


class TestS8H1SelftestNotRun(unittest.TestCase):
    def test_run_one_standalone_classifies_rc3_and_skip_as_not_run(self):
        with tempfile.TemporaryDirectory() as td:
            t_rc3 = os.path.join(td, "t_rc3.py")
            t_notrun = os.path.join(td, "t_notrun.py")
            t_skip = os.path.join(td, "t_skip.py")
            t_pass = os.path.join(td, "t_pass.py")
            _write(t_rc3, "import sys\nprint('NOT RUN: missing tool')\nsys.exit(3)\n")
            _write(t_notrun, "import sys\nprint('NOT RUN: ngspice not installed')\nsys.exit(0)\n")
            _write(t_skip, "import sys\nprint('  SKIP  real VST3 build')\nsys.exit(0)\n")
            _write(t_pass, "import sys\nprint('PASS')\nsys.exit(0)\n")

            _, s_rc3, _ = selftest._run_one_standalone_test(("t_rc3.py", t_rc3, GMK_PY, td))
            _, s_nr, _ = selftest._run_one_standalone_test(("t_notrun.py", t_notrun, GMK_PY, td))
            _, s_sk, _ = selftest._run_one_standalone_test(("t_skip.py", t_skip, GMK_PY, td))
            _, s_ok, _ = selftest._run_one_standalone_test(("t_pass.py", t_pass, GMK_PY, td))

            self.assertEqual(s_rc3, "NOT_RUN")
            self.assertEqual(s_nr, "NOT_RUN")
            self.assertEqual(s_sk, "NOT_RUN")
            self.assertIs(s_ok, True)

    def test_selftest_standalone_returns_tuple_and_cmd_exits_3(self):
        with mock.patch.object(selftest, "_run_one_standalone_test") as m_run:
            m_run.return_value = ("t_fake.py", "NOT_RUN", "NOT RUN: no tool")
            res = selftest.selftest_standalone(serial=True)
            self.assertIsInstance(res, tuple, f"expected (bad, not_run) tuple, got {res!r}")
            bad, not_run = res
            self.assertEqual(bad, 0)
            self.assertGreaterEqual(not_run, 1)

        with mock.patch.object(selftest, "selftest_standalone", return_value=(0, 2)):
            with self.assertRaises(SystemExit) as ctx:
                selftest.cmd_selftest(["--only", "standalone"])
            self.assertEqual(ctx.exception.code, 3, f"expected rc=3 when bad==0 and not_run>0, got {ctx.exception.code}")

        with mock.patch.object(selftest, "selftest_standalone", return_value=(1, 2)):
            with self.assertRaises(SystemExit) as ctx:
                selftest.cmd_selftest(["--only", "standalone"])
            self.assertEqual(ctx.exception.code, 1, f"expected rc=1 when bad>0, got {ctx.exception.code}")

    def test_skip_tests_exit_3_when_missing_tools(self):
        # test_win_spice_tmpspace.py should exit 3 when ngspice is missing
        fake_env = dict(os.environ, PATH="")
        r_spice = subprocess.run(
            [sys.executable, os.path.join(HERE, "test_win_spice_tmpspace.py"), GMK_PY],
            env=fake_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(r_spice.returncode, 3, f"expected rc=3 from test_win_spice_tmpspace.py, got {r_spice.returncode}: {r_spice.stdout}")



class TestTier3SiblingBypasses(unittest.TestCase):
    """Regression tests for Tier-3 Refuting Verifier sibling findings."""

    def test_accept_external_symlink_rejected(self):
        with tempfile.TemporaryDirectory(prefix="gmk_rv_acc_sym_") as td:
            outer = Path(td) / "outer_secret.txt"
            with open(outer, "w", encoding="utf-8") as fh:
                fh.write("=> PASS\n")
            proj = Path(td) / "proj"
            proj.mkdir()
            net = proj / "netlist" / "a.net"
            net.parent.mkdir(parents=True, exist_ok=True)
            with open(net, "w", encoding="utf-8") as fh:
                fh.write(".section MAIN 1\nR1 R 1k 1=IN 2=OUT\n")
            nsha = core.sha(str(net), 8)
            sym = proj / "sym_secret.txt"
            os.symlink(str(outer), str(sym))
            osha = core.sha(str(outer), 8)
            dec = proj / "DECISIONS.md"
            with open(dec, "w", encoding="utf-8") as fh:
                fh.write(
                    f"# T\n\n## Gate\n- board: MAIN\n- netlist: netlist/a.net\n\n"
                    f"## Netlist\n| file | sha256 |\n|---|---|\n| netlist/a.net | {nsha} |\n\n"
                    f"## Block\n### Block 1 — PASS\n- ACCEPT sym_secret.txt sha256={osha}: external symlink bypass attempt\n"
                )
            r = subprocess.run(
                [sys.executable, "-X", "utf8", "-I", GMK_PY, "check", "--root", str(proj)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
            )
            out = r.stdout + r.stderr
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("sha256 mismatch or file missing", out)

    def test_s1_gate_audit_diff_strips_zero_width_in_fail(self):
        with tempfile.TemporaryDirectory(prefix="gmk_rv_s1_zw_") as td:
            proj = Path(td)
            ev = proj / "evidence" / "audit_diff.txt"
            ev.parent.mkdir(parents=True, exist_ok=True)
            for ch in ("\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u00ad", "\u034f"):
                with open(ev, "w", encoding="utf-8") as fh:
                    fh.write(f"# netlist a.net sha256 deadbeef\n=== LAYER 1A ===\n=> PASS audit-diff\n=> FA{ch}IL audit-diff\n")
                dec = "# T\n\n## Netlist\n| file | sha256 |\n|---|---|\n| a.net | deadbeef |\n"
                st, msg = s1_gate._audit_diff(str(proj), dec)
                self.assertEqual(st, "FAIL", f"Zero-width {ch!r} bypassed _audit_diff: {(st, msg)!r}")

    def test_validators_strips_soft_hyphen_and_cgj(self):
        with tempfile.TemporaryDirectory(prefix="gmk_rv_val_zw_") as td:
            for ch in ("\u00ad", "\u034f"):
                ev = Path(td) / "ev.txt"
                with open(ev, "w", encoding="utf-8") as fh:
                    fh.write(f"=> FA{ch}IL check\n")
                errs = gval.release_verdict_bad(str(ev), "# DEC\n")
                self.assertTrue(errs, f"Char {ch!r} bypassed release_verdict_bad")

    def test_selftest_catches_unittest_skipped_summary(self):
        with tempfile.TemporaryDirectory(prefix="gmk_rv_ut_skip_") as td:
            t_sk = Path(td) / "t_ut_skip.py"
            with open(t_sk, "w", encoding="utf-8") as fh:
                fh.write(
                    "import sys, unittest\n"
                    "class T(unittest.TestCase):\n"
                    "    @unittest.skip('no dep')\n"
                    "    def test_x(self): pass\n"
                    "if __name__ == '__main__': unittest.main(argv=[sys.argv[0]])\n"
                )
            _, st, _ = selftest._run_one_standalone_test(("t_ut_skip.py", str(t_sk), GMK_PY, td))
            self.assertEqual(st, "NOT_RUN")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
