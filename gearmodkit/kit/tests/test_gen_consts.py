"""Unit tests for gearmodkit/kit/tools/gen_consts.py (stdlib unittest only)."""

import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

KIT_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = KIT_DIR / "tools"
GEN_CONSTS_PY = TOOLS_DIR / "gen_consts.py"
CHECK_SYNC_PY = TOOLS_DIR / "check_sync.py"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import check_sync
import gen_consts

SAMPLE_NET = (
    "# Sample schematic netlist\n"
    ".section MAIN\n"
    "R1 R 4k22 1=IN 2=N1\n"
    "R2 R 620R 1=N1 2=0\n"
    "R3 R 1meg 1=N1 2=0\n"
    "C1 C 100n 1=N1 2=OUT\n"
    "C_DEC C 47u 1=VCC 2=0\n"
    "L1 L 2m2 1=N1 2=N2\n"
    "RV1 TRIMMER 10k@1k5 1=N1 2=0\n"
    "P1 POT 10kA 1=IN 2=N1 3=0\n"
    "P2 POT 100kLOG 1=OUT 2=0 3=0\n"
    "T1 XFMR 1:2 1=IN 2=0 3=N1 4=0\n"
    "T2 XFMR 2:1 1=N2 2=0 3=OUT 4=0\n"
    "Q1 BJT 2N3904 C=VCC B=N1 E=0\n"
    "U1 IC NE5532 INP=IN INN=N1 OUT=OUT\n"
    "R_EQ R R=10k 1=A 2=B\n"
)

CONST_LINE_RE = re.compile(
    r"^inline constexpr double ([A-Za-z_]\w*)\s*= ([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?);  // (.+)$"
)


def _run_tool(script: Path, *args: str, cwd: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=cwd,
        timeout=30,
    )


class TestGenConstsRender(unittest.TestCase):
    def _write_net(self, td: str, name: str, text: str, newline: str = "\n") -> Path:
        p = Path(td) / name
        with open(p, "w", encoding="utf-8", newline=newline) as fh:
            fh.write(text)
        return p

    def test_happy_path_component_types_and_header_format(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = self._write_net(td, "amp.net", SAMPLE_NET)
            out = gen_consts.render(str(net))
            lines = out.splitlines()

            self.assertTrue(out.endswith("\n"))
            self.assertNotIn("\r", out)

            m = re.fullmatch(
                check_sync.STAMP + r" by gen_consts\.py, do not edit", lines[0]
            )
            self.assertIsNotNone(m, f"Unexpected stamp line: {lines[0]!r}")
            fname, name, sha, board, ns = m.groups()
            self.assertEqual(fname, "amp.net")
            self.assertIsNone(name)
            self.assertEqual(sha, check_sync.sha_file(str(net)))
            self.assertEqual(board, "-")
            self.assertEqual(ns, "net")

            self.assertEqual(lines[1], "#pragma once")
            self.assertEqual(lines[2], "namespace net {")
            self.assertEqual(lines[-1], "}")
            self.assertEqual(out.count("{"), 1)
            self.assertEqual(out.count("}"), 1)

            parsed = {}
            eq_cols = set()
            for line in lines[3:-1]:
                cm = CONST_LINE_RE.fullmatch(line)
                self.assertIsNotNone(cm, f"Malformed constant line: {line!r}")
                ref, lit, raw_comment = cm.groups()
                self.assertNotIn(ref, parsed, f"Duplicate constant: {ref}")
                val = float(lit)
                self.assertTrue(math.isfinite(val))
                parsed[ref] = (val, raw_comment)
                eq_cols.add(line.index(" = "))

            self.assertEqual(len(eq_cols), 1, f"Unaligned '=' columns: {eq_cols}")

            expected = {
                "R1": (4220.0, "R 4k22"),
                "R2": (620.0, "R 620R"),
                "R3": (1_000_000.0, "R 1meg"),
                "C1": (100e-9, "C 100n"),
                "C_DEC": (47e-6, "C 47u"),
                "L1": (2.2e-3, "L 2m2"),
                "RV1": (1500.0, "TRIMMER 10k@1k5"),
                "P1": (10_000.0, "POT 10kA"),
                "P2": (100_000.0, "POT 100kLOG"),
                "T1": (2.0, "XFMR 1:2"),
                "T2": (0.5, "XFMR 2:1"),
            }
            self.assertEqual(set(parsed.keys()), set(expected.keys()))
            for ref, (want_val, want_raw) in expected.items():
                got_val, got_raw = parsed[ref]
                self.assertAlmostEqual(got_val, want_val, places=12, msg=ref)
                self.assertEqual(got_raw, want_raw, msg=ref)

            # Non-numeric parts and key=value rows must be excluded.
            for excluded in ("Q1", "U1", "R_EQ"):
                self.assertNotIn(excluded, parsed)

    def test_optional_board_name_ns_and_fname(self) -> None:
        text = (
            "R_GLOBAL R 10k 1=A 2=B\n"
            ".section PSU\n"
            "R1 R 100R 1=VCC 2=0\n"
            ".section AUDIO\n"
            "R1 R 47k 1=IN 2=0\n"
            "C1 C 10n 1=IN 2=OUT\n"
        )
        with tempfile.TemporaryDirectory() as td:
            net = self._write_net(td, "real.net", text)
            out = gen_consts.render(
                str(net), board="AUDIO", name="revB", ns="audio_net", fname="alias.net"
            )
            lines = out.splitlines()
            expected_sha = check_sync.sha_file(str(net))
            self.assertEqual(
                lines[0],
                f"// netlist alias.net revB sha256 {expected_sha} board AUDIO"
                " ns audio_net | GENERATED by gen_consts.py, do not edit",
            )
            self.assertEqual(lines[2], "namespace audio_net {")
            body = "\n".join(lines[3:-1])
            self.assertIn("R_GLOBAL", body)
            self.assertIn("47000.0", body)
            self.assertIn("C1", body)
            self.assertNotIn("100.0", body)

    def test_deterministic_and_crlf_invariant(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net_lf = self._write_net(td, "lf.net", SAMPLE_NET, newline="\n")
            net_crlf = self._write_net(td, "crlf.net", SAMPLE_NET, newline="\r\n")

            out1 = gen_consts.render(str(net_lf), fname="same.net")
            out2 = gen_consts.render(str(net_lf), fname="same.net")
            out_crlf = gen_consts.render(str(net_crlf), fname="same.net")

            self.assertEqual(out1, out2)
            self.assertEqual(out1, out_crlf)

    def test_utf8_comments_and_same_board_override(self) -> None:
        text = (
            "# tụ lọc nguồn — tiếng Việt\n"
            ".section MAIN\n"
            "R1 R 1k 1=A 2=B\n"
            "R1 R 2k2 1=A 2=B\n"
        )
        with tempfile.TemporaryDirectory() as td:
            net = self._write_net(td, "vn.net", text)
            out = gen_consts.render(str(net), board="MAIN")
            self.assertIn("inline constexpr double R1 = 2200.0;  // R 2k2", out)

    def test_single_ref_no_extra_padding(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = self._write_net(td, "one.net", "R1 R 1k 1=A 2=B\n")
            out = gen_consts.render(str(net))
            self.assertIn("\ninline constexpr double R1 = 1000.0;  // R 1k\n", out)


class TestGenConstsFailClosed(unittest.TestCase):
    def _write_net(self, td: str, name: str, text: str) -> Path:
        p = Path(td) / name
        p.write_text(text, encoding="utf-8")
        return p

    def test_empty_netlist_raises(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = self._write_net(td, "empty.net", "# comment only\n\n.include foo.lib\n")
            with self.assertRaises(ValueError) as ctx:
                gen_consts.render(str(net))
            self.assertIn("no component value found", str(ctx.exception))

    def test_empty_board_raises_with_board_name(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = self._write_net(td, "b.net", ".section A\nR1 R 1k 1=IN 2=0\n")
            with self.assertRaises(ValueError) as ctx:
                gen_consts.render(str(net), board="MISSING")
            self.assertIn("no component value found on board MISSING", str(ctx.exception))

    def test_unreadable_valued_parts_raise(self) -> None:
        text = (
            "R1 R BADVAL 1=A 2=B\n"
            "C1 C ? 1=A 2=0\n"
            "RV1 POT TBD 1=A 2=0\n"
        )
        with tempfile.TemporaryDirectory() as td:
            net = self._write_net(td, "bad.net", text)
            with self.assertRaises(ValueError) as ctx:
                gen_consts.render(str(net))
            msg = str(ctx.exception)
            self.assertIn("unreadable value in netlist: R1 R BADVAL", msg)
            self.assertIn("unreadable value in netlist: C1 C ?", msg)
            self.assertIn("unreadable value in netlist: RV1 POT TBD", msg)

    def test_duplicate_ref_across_boards_requires_board_flag(self) -> None:
        text = (
            ".section BOARD_A\n"
            "R1 R 1k 1=A 2=B\n"
            ".section BOARD_B\n"
            "R1 R 2k 1=A 2=B\n"
        )
        with tempfile.TemporaryDirectory() as td:
            net = self._write_net(td, "dup.net", text)
            with self.assertRaises(ValueError) as ctx:
                gen_consts.render(str(net))
            self.assertIn("ref on several boards, use --board: R1", str(ctx.exception))

            out_a = gen_consts.render(str(net), board="BOARD_A")
            self.assertIn("1000.0", out_a)
            out_b = gen_consts.render(str(net), board="BOARD_B")
            self.assertIn("2000.0", out_b)

    def test_non_cpp_identifier_ref_raises(self) -> None:
        text = "1R R 1k 1=A 2=B\nR-2 R 2k 1=A 2=B\nR.3 R 3k 1=A 2=B\n"
        with tempfile.TemporaryDirectory() as td:
            net = self._write_net(td, "ident.net", text)
            with self.assertRaises(ValueError) as ctx:
                gen_consts.render(str(net))
            msg = str(ctx.exception)
            self.assertIn("ref is not a C++ identifier: 1R", msg)
            self.assertIn("ref is not a C++ identifier: R-2", msg)
            self.assertIn("ref is not a C++ identifier: R.3", msg)


class TestGenConstsCliAndSync(unittest.TestCase):
    def test_cli_happy_path_and_check_sync_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "circuit.net"
            hdr = Path(td) / "circuit_consts.h"
            net.write_text(SAMPLE_NET, encoding="utf-8")

            r = _run_tool(
                GEN_CONSTS_PY,
                str(net),
                str(hdr),
                "--board",
                "MAIN",
                "--name",
                "v1",
                "--ns",
                "amp",
                cwd=td,
            )
            self.assertEqual(r.returncode, 0, f"stderr={r.stderr}\nstdout={r.stdout}")
            self.assertTrue(hdr.is_file())
            self.assertNotIn(b"\r", hdr.read_bytes())
            self.assertIn("11 constants ->", r.stdout)

            # check_sync.py must PASS on untouched generated header.
            sc = _run_tool(CHECK_SYNC_PY, str(net), str(hdr), cwd=td)
            self.assertEqual(sc.returncode, 0, f"check_sync failed: {sc.stdout}\n{sc.stderr}")
            self.assertIn("PASS", sc.stdout)

            # Tampering with generated header must trigger FAIL EDITED.
            edited = hdr.read_text(encoding="utf-8").replace("4220.0", "4221.0")
            hdr.write_text(edited, encoding="utf-8")
            sc_edit = _run_tool(CHECK_SYNC_PY, str(net), str(hdr), cwd=td)
            self.assertNotEqual(sc_edit.returncode, 0)
            self.assertIn("EDITED", sc_edit.stdout)

            # Regenerate, then mutate netlist to trigger FAIL STALE.
            r2 = _run_tool(GEN_CONSTS_PY, str(net), str(hdr), "--board", "MAIN", cwd=td)
            self.assertEqual(r2.returncode, 0)
            net.write_text(SAMPLE_NET.replace("4k22", "4k7"), encoding="utf-8")
            sc_stale = _run_tool(CHECK_SYNC_PY, str(net), str(hdr), cwd=td)
            self.assertNotEqual(sc_stale.returncode, 0)
            self.assertIn("STALE", sc_stale.stdout)

    def test_cli_flags_accepted_before_positionals(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "c.net"
            hdr = Path(td) / "c.h"
            net.write_text("R1 R 10k 1=A 2=B\n", encoding="utf-8")
            r = _run_tool(GEN_CONSTS_PY, "--ns", "custom", str(net), str(hdr), cwd=td)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("namespace custom {", hdr.read_text(encoding="utf-8"))

    def test_cli_bad_args_and_fail_closed_no_output_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "bad.net"
            hdr = Path(td) / "should_not_exist.h"
            net.write_text("R1 R NOPE 1=A 2=B\n", encoding="utf-8")

            r_usage = _run_tool(GEN_CONSTS_PY, str(net), cwd=td)
            self.assertNotEqual(r_usage.returncode, 0)
            self.assertIn("usage:", r_usage.stderr + r_usage.stdout)

            r_ws = _run_tool(GEN_CONSTS_PY, str(net), str(hdr), "--ns", "a b", cwd=td)
            self.assertNotEqual(r_ws.returncode, 0)
            self.assertFalse(hdr.exists())

            r_empty_opt = _run_tool(GEN_CONSTS_PY, str(net), str(hdr), "--ns", "", cwd=td)
            self.assertNotEqual(r_empty_opt.returncode, 0)
            self.assertFalse(hdr.exists())

            r_bad = _run_tool(GEN_CONSTS_PY, str(net), str(hdr), cwd=td)
            self.assertNotEqual(r_bad.returncode, 0)
            self.assertIn("FAIL", r_bad.stderr + r_bad.stdout)
            self.assertFalse(hdr.exists())


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
