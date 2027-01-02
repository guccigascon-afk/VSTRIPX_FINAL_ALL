"""Stdlib unit tests for gmk.gate.s1_gate."""

from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

KIT_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = KIT_DIR / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk.core import sha
from gmk.gate import s1_gate

NET_A = "R1 IN N1 10k\nC1 N1 0 100n\n"
NET_B = "R1 IN MID 10k\nC1 MID 0 100n\n"
READ2_HDR = "* second reading by s1_check.py read2\n"
READ2_INC_HDR = "* second reading by s1_check.py read2 (x: INCOMPLETE, 2)\n"


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _gate_text(*rows: tuple[str, str, str]) -> str:
    lines = ["## Netlist (nguồn duy nhất)", "| name | file | sha |", "|---|---|---|"]
    for name, rel, h in rows:
        lines.append(f"| {name} | `{rel}` | `{h}` |")
    return "\n".join(lines) + "\n"


def _lvs_report(
    p1: str,
    s1: str,
    p2: str,
    s2: str,
    result: str = "Result: Circuits match uniquely.",
    trailer: str = "=> PASS lvs",
) -> str:
    parts = [
        f"# netlist {p1} sha256 {s1}",
        f"# netlist {p2} sha256 {s2}",
    ]
    if result:
        parts.append(result)
    if trailer:
        parts.append(trailer)
    return "\n".join(parts) + "\n"


def _res(rc: int = 0, stdout: str = "", stderr: str = "") -> SimpleNamespace:
    return SimpleNamespace(returncode=rc, stdout=stdout, stderr=stderr)


class TestHowAndTool(unittest.TestCase):
    def test_how_variants(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = {"lib": ["m.lib"], "map": ["mp.tsv"], "emit": ["--in", "a", "--out", "b"]}
            self.assertIn("bom_args: sources/BOM.csv", s1_gate._how("bom-diff", td, cfg, "n.net"))
            self.assertIn("netgen: NONE", s1_gate._how("netgen", td, cfg, "n.net"))
            op = s1_gate._how("op-compare", td, cfg, "n.net")
            self.assertIn("--models m.lib --map mp.tsv", op)
            ad = s1_gate._how("audit-diff", td, cfg, "n.net")
            self.assertIn("--in a --out b", ad)

            _write(root / "evidence" / "run.txt", "# cmd: x n.net --in sig_i --out sig_o\n")
            ad2 = s1_gate._how("audit-diff", td, {}, "sub/n.net")
            self.assertIn("--in sig_i --out sig_o", ad2)

            ad3 = s1_gate._how("audit-diff", td, {}, "other.net")
            self.assertIn("--in <IN> --out <OUT>", ad3)

    def test_tool_formats_fail_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with mock.patch("gmk.gate.s1_gate.run_cmd") as rc_mock:
                rc_mock.return_value = _res(1, "ok\nFAIL bad R1\nFAIL bad C1\n")
                rc, lines, why = s1_gate._tool(td, "s1_check.py", "bom-diff")
                self.assertEqual(rc, 1)
                self.assertEqual(len(lines), 3)
                self.assertEqual(why, "bad R1 | bad C1")
                args, kw = rc_mock.call_args
                self.assertEqual(args[0][0], sys.executable)
                self.assertEqual(kw["cwd"], td)
                self.assertEqual(kw["default_timeout"], 120.0)

                rc_mock.return_value = _res(2, "", "boom line\n")
                rc, _, why = s1_gate._tool(td, "s1_check.py", "bom-diff")
                self.assertEqual(rc, 2)
                self.assertEqual(why, "rc 2: boom line")


class TestOneReading(unittest.TestCase):
    def test_valid_pair_and_single(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            a = _write(root / "a.net", NET_A)
            b = _write(root / "b.net", READ2_HDR + NET_B)
            self.assertEqual(s1_gate.one_reading(str(a)), "")
            self.assertEqual(s1_gate.one_reading(str(a), str(b)), "")

    def test_rejects_incomplete_read2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            a = _write(root / "a.net", NET_A)
            inc = _write(root / "read2.net", READ2_INC_HDR + NET_B)
            msg = s1_gate.one_reading(str(a), str(inc))
            self.assertIn("INCOMPLETE", msg)
            self.assertIn("read2 --eye", msg)
            self.assertIn("INCOMPLETE", s1_gate.one_reading(str(inc)))

    def test_rejects_two_read2_outputs_and_copy(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            r1 = _write(root / "r1.net", READ2_HDR + NET_A)
            r2 = _write(root / "r2.net", READ2_HDR + NET_B)
            self.assertIn("both files are the output of read2", s1_gate.one_reading(str(r1), str(r2)))

            c1 = _write(root / "c1.net", NET_A)
            c2 = _write(root / "c2.net", NET_A)
            self.assertIn("a copy, no second reading", s1_gate.one_reading(str(c1), str(c2)))

    def test_missing_file_raises(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileNotFoundError):
                s1_gate.one_reading(str(Path(td) / "missing.net"))


class TestNetgen(unittest.TestCase):
    def test_absent_and_ignored_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root / "evidence" / "netgen.json", "{}")
            _write(root / "superseded" / "netgen.txt", "ignored")
            self.assertEqual(s1_gate._netgen(td, _gate_text()), ("", ""))

    def test_bad_headers_self_compare_and_stale(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            n1 = _write(root / "a.net", NET_A)
            s1 = sha(str(n1), 8)
            n2 = _write(root / "read2.net", NET_B)
            s2 = sha(str(n2), 8)
            rep = root / "evidence" / "netgen.txt"

            _write(rep, "Result: Circuits match uniquely.\n=> PASS lvs\n")
            st, msg = s1_gate._netgen(td, _gate_text(("main", "a.net", s1)))
            self.assertEqual(st, "FAIL")
            self.assertIn("does not name its two netlists", msg)

            _write(rep, _lvs_report("a.net", s1, "a.net", s1))
            st, msg = s1_gate._netgen(td, _gate_text(("main", "a.net", s1)))
            self.assertEqual(st, "FAIL")
            self.assertIn("with itself", msg)

            _write(rep, _lvs_report("a.net", s1, "read2.net", s2))
            st, msg = s1_gate._netgen(td, _gate_text(("main", "a.net", "deadbeef")))
            self.assertEqual(st, "FAIL")
            self.assertIn("STALE", msg)

            _write(rep, _lvs_report("a.net", s1, "read2.net", "00000000"))
            st, msg = s1_gate._netgen(td, _gate_text(("main", "a.net", s1)))
            self.assertEqual(st, "FAIL")
            self.assertIn("is not the file that was compared", msg)

    def test_missing_trailer_bad_result_copy_and_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            n1 = _write(root / "a.net", NET_A)
            s1 = sha(str(n1), 8)
            n2 = _write(root / "read2.net", NET_B)
            s2 = sha(str(n2), 8)
            n2_copy = _write(root / "copy.net", "* copy\n" + NET_A)
            s2_copy = sha(str(n2_copy), 8)
            gate = _gate_text(("main", "a.net", s1))
            rep = root / "evidence" / "netgen.txt"

            _write(rep, _lvs_report("a.net", s1, "read2.net", s2, trailer=""))
            st, msg = s1_gate._netgen(td, gate)
            self.assertEqual(st, "FAIL")
            self.assertIn("do not match", msg)

            _write(rep, _lvs_report("a.net", s1, "read2.net", s2, result="Result: Netlists do not match."))
            st, msg = s1_gate._netgen(td, gate)
            self.assertEqual(st, "FAIL")
            self.assertIn("do not match", msg)

            _write(rep, _lvs_report("a.net", s1, "copy.net", s2_copy))
            st, msg = s1_gate._netgen(td, gate)
            self.assertEqual(st, "FAIL")
            self.assertIn("no second reading", msg)

            _write(rep, _lvs_report("a.net", s1, "read2.net", s2))
            st, msg = s1_gate._netgen(td, gate)
            self.assertEqual(st, "PASS")
            self.assertIn("evidence/netgen.txt: a.net = read2.net", msg)


class TestAuditDiff(unittest.TestCase):
    def test_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gate = _gate_text(("main", "a.net", "12345678"))
            self.assertEqual(s1_gate._audit_diff(td, gate), ("", ""))

            rep = _write(root / "evidence" / "audit_diff.txt", "incomplete\n")
            st, msg = s1_gate._audit_diff(td, gate)
            self.assertEqual(st, "FAIL")
            self.assertIn("no whole audit-diff run", msg)

            _write(rep, "# netlist a.net sha256 87654321\nLAYER 1A\n=> PASS audit-diff\n")
            st, msg = s1_gate._audit_diff(td, gate)
            self.assertEqual(st, "FAIL")
            self.assertIn("STALE", msg)

            _write(rep, "LAYER 1A\n=> MODEL GAP audit-diff\n")
            st, msg = s1_gate._audit_diff(td, gate)
            self.assertEqual(st, "FAIL")
            self.assertIn("names no netlist", msg)
            self.assertIn("MODEL GAP", msg)

            _write(rep, "# netlist a.net sha256 12345678\nLAYER 1A\n=> FAIL audit-diff\n")
            st, msg = s1_gate._audit_diff(td, gate)
            self.assertEqual(st, "FAIL")
            self.assertIn("=> FAIL", msg)

            _write(rep, "# netlist a.net sha256 12345678\nLAYER 1A\n=> PASS audit-diff\n")
            st, msg = s1_gate._audit_diff(td, gate)
            self.assertEqual(st, "PASS")
            self.assertIn("=> PASS", msg)


class TestS1Evidence(unittest.TestCase):
    def test_bom_none_is_always_fail_never_none(self) -> None:
        """Mutant kill for s1_gate.py:65 — bom_args: NONE must return FAIL, never NONE."""
        with tempfile.TemporaryDirectory() as td:
            gate = _gate_text()
            for bom_args in (["NONE"], ["NONE", "not", "available"], ["none", "skip"]):
                with self.subTest(bom_args=bom_args):
                    res = s1_gate.s1_evidence(td, {"bom_args": bom_args}, gate, "a.net", ("bom-diff",))
                    self.assertEqual(len(res), 1)
                    name, status, msg = res[0]
                    self.assertEqual(name, "bom-diff")
                    self.assertEqual(status, "FAIL")
                    self.assertNotEqual(status, "NONE")
                    self.assertIn("bom_args: NONE", msg)

    def test_op_and_netgen_none_require_reason(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            gate = _gate_text()
            cfg = {"op_args": ["NONE"], "netgen": ["NONE", "single", "drawing"]}
            res = dict((n, (s, m)) for n, s, m in s1_gate.s1_evidence(td, cfg, gate, "a.net", ("op-compare", "netgen")))
            self.assertEqual(res["op-compare"][0], "FAIL")
            self.assertIn("without a reason", res["op-compare"][1])
            self.assertEqual(res["netgen"], ("NONE", "NONE single drawing"))

    def test_bom_diff_pass_fail_and_prior_locked_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            orig = _write(root / "orig.net", NET_A)
            s_orig = sha(str(orig), 8)
            mod = _write(root / "mod.net", NET_B)
            s_mod = sha(str(mod), 8)
            gate = _gate_text(("orig", "orig.net", s_orig), ("mod", "mod.net", s_mod))
            cfg = {"bom_args": ["sources/BOM.csv"]}

            with mock.patch("gmk.gate.s1_gate.run_cmd") as rc_mock:
                rc_mock.return_value = _res(0, "PASS\n")
                out = s1_gate.s1_evidence(td, cfg, gate, "mod.net", ("bom-diff",))
                self.assertEqual(out[0][1], "PASS")

                rc_mock.return_value = _res(1, "FAIL R1 mismatch\n")
                out = s1_gate.s1_evidence(td, {"bom_args": ["sources/BOM.csv"]}, _gate_text(("mod", "mod.net", s_mod)), "mod.net", ("bom-diff",))
                self.assertEqual(out[0][1], "FAIL")
                self.assertIn("R1 mismatch", out[0][2])

                rc_mock.side_effect = [_res(1, "FAIL R1 mismatch\n"), _res(0, "PASS\n")]
                out = s1_gate.s1_evidence(td, cfg, gate, "mod.net", ("bom-diff",))
                self.assertEqual(out[0][1], "PASS")
                self.assertIn("the drawing before the changes", out[0][2])

    def test_op_compare_extra_flags(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            gate = _gate_text()
            cfg = {"op_args": ["tp.tsv"], "board": ["B1"], "lib": ["m.lib"], "map": ["a.tsv", "b.tsv"]}
            with mock.patch("gmk.gate.s1_gate.run_cmd", return_value=_res(0, "OK\n")) as rc_mock:
                out = s1_gate.s1_evidence(td, cfg, gate, "a.net", ("op-compare",))
                self.assertEqual(out[0][1], "PASS")
                cmd = rc_mock.call_args.args[0]
                self.assertIn("--board", cmd)
                self.assertIn("B1", cmd)
                self.assertIn("--models", cmd)
                self.assertIn("m.lib", cmd)
                self.assertIn("--map", cmd)
                self.assertIn("a.tsv,b.tsv", cmd)

            cfg2 = {
                "op_args": ["tp.tsv", "--board", "B2", "--models", "x.lib", "--map", "y.tsv"],
                "board": ["B1"],
                "lib": ["m.lib"],
                "map": ["a.tsv"],
            }
            with mock.patch("gmk.gate.s1_gate.run_cmd", return_value=_res(1, "FAIL node\n")) as rc_mock:
                out = s1_gate.s1_evidence(td, cfg2, gate, "a.net", ("op-compare",))
                self.assertEqual(out[0][1], "FAIL")
                cmd = rc_mock.call_args.args[0]
                self.assertEqual(cmd.count("--board"), 1)
                self.assertEqual(cmd.count("--models"), 1)
                self.assertEqual(cmd.count("--map"), 1)

    def test_audit_mutate_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root / "a.net", ".subckt top in out\nR1 in out 10k\n.ends\n")
            gate = _gate_text()

            with mock.patch("gmk.gate.s1_gate.run_cmd") as rc_mock:
                rc_mock.return_value = _res(1, "FAIL need at least one R\n")
                out = s1_gate.s1_evidence(td, {}, gate, "a.net", ("audit-mutate",))
                self.assertEqual(out[0], ("audit-mutate", "NONE", "no resistor to change"))

                rc_mock.side_effect = [
                    _res(0, "Mutation score: 100%\n"),
                    _res(1, "Mutation score: 50%\nR9  ESCAPE!\n"),
                ]
                out = s1_gate.s1_evidence(td, {"board": ["B1", "B2"]}, gate, "a.net", ("audit-mutate",))
                self.assertEqual(out[0][1], "FAIL")
                self.assertIn("B1: Mutation score: 100%", out[0][2])
                self.assertIn("B2: Mutation score: 50%: not caught: R9", out[0][2])

                rc_mock.side_effect = None
                rc_mock.return_value = _res(0, "Mutation score: 100%\n")
                out = s1_gate.s1_evidence(td, {"board": ["B1"]}, gate, "a.net", ("audit-mutate",))
                self.assertEqual(out[0], ("audit-mutate", "PASS", "Mutation score: 100%"))

    def test_default_which_aggregation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root / "a.net", NET_A)
            with mock.patch("gmk.gate.s1_gate.run_cmd", return_value=_res(0, "Mutation score: 100%\n")):
                out = s1_gate.s1_evidence(td, {}, _gate_text(), "a.net")
            self.assertEqual([x[0] for x in out], ["bom-diff", "netgen", "op-compare", "audit-mutate", "audit-diff"])
            by_name = {n: s for n, s, _ in out}
            self.assertEqual(by_name["bom-diff"], "MISSING")
            self.assertEqual(by_name["netgen"], "MISSING")
            self.assertEqual(by_name["op-compare"], "MISSING")
            self.assertEqual(by_name["audit-mutate"], "PASS")
            self.assertEqual(by_name["audit-diff"], "MISSING")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
