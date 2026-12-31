"""Pure-stdlib unit tests for gmk.dk.cli."""
import copy, io, sys, tempfile, types, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, patch

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk.dk import cli


def _make_net(td, body="", name="net.txt"):
    p = Path(td) / name
    p.write_text(body, encoding="utf-8")
    return str(p)


def _op_opt(**kw):
    opt = {"--board": None, "--set": "", "--close": "", "--gnd": "GND,0V",
           "--map": "", "--models": "m.lib", "--solve": ""}
    opt.update(kw)
    return opt


def _fake_setup(volt_fn, nodes=("TP4", "C", "E")):
    def _setup(net, opt, prune_dead=False):
        sets = dict(kv.split("=", 1) for kv in opt["--set"].split(",") if "=" in kv)
        res = volt_fn(float(sets.get("P2", "0.5")))
        nm = {n: i for i, n in enumerate(nodes)}
        vec, ok = ([0.0] * len(nodes), False) if res is None else ([float(res.get(n, 0.0)) for n in nodes], True)
        m = MagicMock()
        m.dc.return_value = (vec, ok)
        return {"m": {"nodes": nm}, "ix": lambda n: nm[n], "model": m}
    return _setup


class TestNullFreqsAndFk(unittest.TestCase):
    def test_null_freqs_valid(self):
        self.assertEqual(cli._null_freqs(None), [1000.0, 5000.0, 15000.0])
        self.assertEqual(cli._null_freqs("500,2500,12000"), [500.0, 2500.0, 12000.0])
        self.assertEqual(cli._null_freqs("1000"), [1000.0])

    def test_null_freqs_invalid(self):
        for bad in ("", "0", "-100", "abc", "1000,", "1000,nan", "1000,inf"):
            with self.subTest(bad=bad), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
                cli._null_freqs(bad)
            self.assertEqual(cm.exception.code, 2)

    def test_fk(self):
        for val, exp in ((50, "50"), (999, "999"), (1000, "1k"), (1500, "1.5k"), (15000, "15k")):
            self.assertEqual(cli._fk(val), exp)


class TestOpSolve(unittest.TestCase):
    def test_rejects_bad_syntax(self):
        with tempfile.TemporaryDirectory() as td:
            net = _make_net(td)
            for bad in ("P2TP4=3.0", "P2:TP4", "P2:TP4=abc", "P2:A,B,C=1", ":TP4=1"):
                with self.subTest(bad=bad), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.op_solve(net, _op_opt(**{"--solve": bad}))

    def test_rejects_non_pot_locked_and_set_conflict(self):
        with tempfile.TemporaryDirectory() as td:
            net = _make_net(td)
            r_res = {(None, "R1"): ("R", "10k", {"A": "A", "B": "GND"})}
            with patch.object(cli.audit_netlist, "read", return_value=(r_res, None)):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.op_solve(net, _op_opt(**{"--solve": "R1:A=1.0"}))
            r_lock = {(None, "P2"): ("TRIMMER", "10k@4k", {"A": "A", "W": "TP4", "B": "GND"})}
            err = io.StringIO()
            with patch.object(cli.audit_netlist, "read", return_value=(r_lock, None)), \
                 redirect_stderr(err), self.assertRaises(SystemExit):
                cli.op_solve(net, _op_opt(**{"--solve": "P2:TP4=3.0"}))
            self.assertIn("locked in the netlist", err.getvalue())
            r_gang = {(None, "P2A"): ("POT", "10k", {"A": "A", "W": "TP4", "B": "GND"})}
            err = io.StringIO()
            with patch.object(cli.audit_netlist, "read", return_value=(r_gang, None)), \
                 redirect_stderr(err), self.assertRaises(SystemExit):
                cli.op_solve(net, _op_opt(**{"--solve": "P2:TP4=3.0", "--set": "P2A=0.2"}))
            self.assertIn("name the part once", err.getvalue())

    def test_solves_single_diff_and_warns_multi(self):
        rows = {(None, "P2"): ("TRIMMER", "10k", {"A": "A", "W": "TP4", "B": "GND"})}
        with tempfile.TemporaryDirectory() as td:
            net = _make_net(td)
            opt = _op_opt(**{"--solve": "P2:TP4=3.0", "--set": "P1=0.2"})
            out = io.StringIO()
            with patch.object(cli.audit_netlist, "read", return_value=(rows, None)), \
                 patch.object(cli, "dk_setup", side_effect=_fake_setup(lambda x: {"TP4": 10.0 * x})), \
                 redirect_stdout(out):
                cli.op_solve(net, opt)
            self.assertEqual(opt["--set"], "P1=0.2,P2=0.300000")
            self.assertIn("P2 10k@3000", out.getvalue())

            opt2 = _op_opt(**{"--solve": "P2:C,E=6"})
            out2 = io.StringIO()
            with patch.object(cli.audit_netlist, "read", return_value=(rows, None)), \
                 patch.object(cli, "dk_setup", side_effect=_fake_setup(lambda x: {"C": 2.0 + 8.0 * x, "E": 1.0})), \
                 redirect_stdout(out2):
                cli.op_solve(net, opt2)
            self.assertEqual(opt2["--set"], "P2=0.625000")
            self.assertIn("C - E = 6 V", out2.getvalue())

            out3 = io.StringIO()
            with patch.object(cli.audit_netlist, "read", return_value=(rows, None)), \
                 patch.object(cli, "dk_setup", side_effect=_fake_setup(lambda x: {"TP4": 4.0 * x * (1.0 - x)})), \
                 redirect_stdout(out3):
                cli.op_solve(net, _op_opt(**{"--solve": "P2:TP4=0.5"}))
            self.assertIn("WARN more than one position", out3.getvalue())

    def test_error_paths_unknown_node_no_op_unreachable_jump(self):
        rows = {(None, "P2"): ("POT", "10k", {"A": "A", "W": "TP4", "B": "GND"})}
        with tempfile.TemporaryDirectory() as td:
            net = _make_net(td)
            cases = (
                ("P2:NOPE=1.0", lambda x: {"TP4": x}, "no node that dk solves"),
                ("P2:TP4=1.0", lambda x: None, "no position has an operating point"),
                ("P2:TP4=5.0", lambda x: {"TP4": x}, "reaches 0 .. 1 V"),
                ("P2:TP4=1.0", lambda x: {"TP4": 0.0 if x < 0.5 else 2.0}, "jumps over"),
            )
            for solve_arg, vfn, needle in cases:
                err = io.StringIO()
                with self.subTest(solve_arg=solve_arg), \
                     patch.object(cli.audit_netlist, "read", return_value=(rows, None)), \
                     patch.object(cli, "dk_setup", side_effect=_fake_setup(vfn)), \
                     redirect_stderr(err), self.assertRaises(SystemExit):
                    cli.op_solve(net, _op_opt(**{"--solve": solve_arg}))
                self.assertIn(needle, err.getvalue())


class TestGateHeader(unittest.TestCase):
    def _setup_dsp(self, td, names=("dsp",)):
        hdrs = []
        for nm in names:
            d = Path(td) / nm
            d.mkdir()
            (d / "CompModel.h").write_text("// GMK_DK_BRIDGE\n", encoding="utf-8")
            hdrs.append(str(d / "gear_dk.h"))
        return hdrs

    def test_mutant_kill_sha_mismatch_warns_without_mutating_opt(self):
        """MUTANT KILL (cli.py:422): mismatched netlist SHA returns warning and leaves opt untouched."""
        with tempfile.TemporaryDirectory() as td:
            hdr = self._setup_dsp(td)[0]
            net = _make_net(td, "R1 R 1k A=IN B=OUT\n")
            opt = {"_raw_a": ["verify-cpp", net], "--rs": "0", "--load": "", "--gnd": "GND,0V"}
            snap = copy.deepcopy(opt)
            fields = {"inputs": [(net, "net", "0" * 64)], "args": ["--linearize", "Q1"],
                      "cfgs": ["FLAT=P1=0.5"], "circ": {"rs": "150", "load": "OUT,0V=10k", "gnd": "0V"}}
            with patch.object(cli, "find_ledger", return_value=("DECISIONS.md", None)), \
                 patch.object(cli, "gate_cfg", return_value={"dsp": [hdr]}), \
                 patch.object(cli, "is_generated_dk_header", return_value=True), \
                 patch.object(cli, "read_text", return_value="// GMK_DK_BRIDGE\n"), \
                 patch.object(cli, "header_fields", return_value=fields):
                msg = cli._gate_header(net, opt)
            self.assertIn("header from the Gate not used", msg)
            self.assertIn("another state of the netlist", msg)
            self.assertEqual(opt, snap)

    def test_skips_when_no_ledger_explicit_flags_or_multi_headers(self):
        opt = {"_raw_a": ["verify-cpp", "net.txt"]}
        with patch.object(cli, "find_ledger", return_value=(None, None)):
            self.assertEqual(cli._gate_header("net.txt", opt), "")
        with patch.object(cli, "find_ledger", return_value=("DEC.md", None)):
            self.assertEqual(cli._gate_header("net.txt", {"_raw_a": ["verify-cpp", "--outdir", "d"]}), "")
            self.assertEqual(cli._gate_header("net.txt", {"_raw_a": ["verify-cpp", "--name", "g"]}), "")
        with tempfile.TemporaryDirectory() as td:
            hdrs = self._setup_dsp(td, ("a", "b"))
            with patch.object(cli, "find_ledger", return_value=("DEC.md", None)), \
                 patch.object(cli, "gate_cfg", return_value={"dsp": hdrs}), \
                 patch.object(cli, "is_generated_dk_header", return_value=True), \
                 patch.object(cli, "read_text", return_value="// GMK_DK_BRIDGE\n"):
                self.assertEqual(cli._gate_header("net.txt", dict(opt)), "")

    def test_sha_match_populates_missing_opts(self):
        with tempfile.TemporaryDirectory() as td:
            hdr = self._setup_dsp(td)[0]
            net = _make_net(td, "R1 R 1k A=IN B=OUT\n")
            opt = {"_raw_a": ["verify-cpp", net, "--rs", "600"], "--rs": "600", "--load": "", "--gnd": "GND,0V"}
            fields = {"inputs": [(net, "net", cli.sha(net, 64))], "args": ["--linearize", "Q1"],
                      "cfgs": ["FLAT=P1=0.5", "HOT=P1=1"],
                      "circ": {"rs": "150", "load": "OUT,0V=10k", "gnd": "0V"}}
            with patch.object(cli, "find_ledger", return_value=("DEC.md", None)), \
                 patch.object(cli, "gate_cfg", return_value={"dsp": [hdr]}), \
                 patch.object(cli, "is_generated_dk_header", return_value=True), \
                 patch.object(cli, "read_text", return_value="// GMK_DK_BRIDGE\n"), \
                 patch.object(cli, "header_fields", return_value=fields):
                msg = cli._gate_header(net, opt)
            self.assertTrue(msg.startswith("# header from the Gate:"))
            self.assertEqual(opt["--outdir"], str(Path(hdr).parent))
            self.assertEqual(opt["--name"], "gear")
            self.assertEqual(opt["--rs"], "600")
            self.assertEqual(opt["--config"], "FLAT=P1=0.5;HOT=P1=1")
            self.assertEqual(opt["--linearize"], "Q1")
            self.assertEqual(opt["--load"], "OUT,0V=10k")
            self.assertEqual(opt["--gnd"], "0V")
            self.assertIn("--outdir", opt["_raw_a"])


class TestCfgMismatch(unittest.TestCase):
    def _rows(self):
        return {
            (None, "P1"): ("POT", "10k", {}), (None, "SW1"): ("SWITCH", "SPDT", {}),
            (None, "U1"): ("DG411", "DG411", {}), (None, "R1"): ("TRIMMER", "10k@5k", {}),
            ("B2", "P9"): ("POT", "10k", {}),
        }

    def test_normalization_and_mismatches(self):
        with patch.object(cli.audit_netlist, "read", return_value=(self._rows(), None)):
            self.assertEqual(cli._cfg_mismatch("n", None, ["A=SW1=mid,P1=0.50,U1=0000"], ["B=P1=0.5,SW1=MID"]), "")
            self.assertIn("header has 1 config(s)", cli._cfg_mismatch("n", None, ["A=P1=0.5"], ["A=P1=0.5", "B=P1=1"]))
            self.assertIn("P1 header=0.2 vs cmd=0.8", cli._cfg_mismatch("n", None, ["A=P1=0.2"], ["A=P1=0.8"]))
            self.assertIn("SW1 header=ON vs cmd=OFF", cli._cfg_mismatch("n", None, ["A=SW1=ON"], ["A=SW1=OFF"]))
            self.assertEqual(cli._cfg_mismatch("n", "B1", ["A=P9=0.1"], ["A=P9=0.9"]), "")
            self.assertIn("P9 header=0.1 vs cmd=0.9", cli._cfg_mismatch("n", "B2", ["A=P9=0.1"], ["A=P9=0.9"]))


class TestCliDispatchAndFlags(unittest.TestCase):
    def _stub(self):
        return patch.dict(sys.modules, {"numpy": types.ModuleType("numpy"), "dk_engine": types.ModuleType("dk_engine")})

    def test_dk_nl_help_regen_and_temp(self):
        with self._stub():
            with patch.object(cli, "dk_regen", return_value="ok") as m:
                self.assertEqual(cli.dk_nl(["regen", "x_dk.h"]), "ok")
                m.assert_called_once_with(["x_dk.h"])
            buf = io.StringIO()
            with redirect_stdout(buf), self.assertRaises(SystemExit) as cm:
                cli.dk_nl(["op", "--help"])
            self.assertEqual(cm.exception.code, 0)
            self.assertIn("dk verify-cpp", buf.getvalue())
            for bad_t in ("abc", "-300", "nan", "inf"):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.dk_nl(["op", "net.txt", "--temp", bad_t])

    def test_dk_nl_errors_and_dispatch(self):
        with self._stub():
            bad_cmds = (
                ["match", "only_one.lib"],
                ["thd", "net.txt", "--solve", "P1:A=1"],
                ["thd", "net.txt", "--levels", "bad"],
                ["verify-cpp", "net.txt", "--null-freqs", "0"],
                ["verify-cpp", "net.txt", "--os", "0"],
                ["emit", "net.txt", "--table", "t", "--table-vin", "S1=0.8"],
                ["thd", "net.txt"],
                ["fit", "net.txt", "--in", "A", "--out", "B", "--param", "T1_LM", "--target", "t.csv"],
                ["bogus", "net.txt", "--in", "A", "--out", "B"],
            )
            for cmd in bad_cmds:
                with self.subTest(cmd=cmd), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.dk_nl(cmd)
            err = io.StringIO()
            with patch.object(cli, "dk_emit") as m_em, redirect_stderr(err):
                cli.dk_nl(["emit", "net.txt", "--in", "A", "--out", "B", "--table-vin", "0.8"])
                m_em.assert_called_once()
            self.assertIn("no effect without --table", err.getvalue())
            with patch.object(cli, "dk_bridge") as m_br:
                cli.dk_nl(["bridge", "net.txt", "--stereo-link", "--in", "A", "--out", "B"])
                self.assertEqual(m_br.call_args[0][1]["--stereo-link"], "1")
            with patch.object(cli, "dk_partition") as m_pt:
                cli.dk_nl(["partition", "net.txt", "--oracle-monolithic", "--json"])
                self.assertTrue(m_pt.call_args[0][1]["--oracle-monolithic"])
                self.assertTrue(m_pt.call_args[0][1]["--json"])

    def test_cmd_dk_dispatch(self):
        with self._stub():
            with patch.object(cli, "dk_nl", return_value="nl") as m:
                self.assertEqual(cli.cmd_dk(["op", "net.txt"]), "nl")
                m.assert_called_once_with(["op", "net.txt"])
            fsens = types.ModuleType("gmk.dk.sensitivity")
            fsens.main = MagicMock(return_value="sens")
            with patch.dict(sys.modules, {"gmk.dk.sensitivity": fsens}):
                self.assertEqual(cli.cmd_dk(["sensitivity", "--help"]), "sens")
            for cmd in (["fr"], ["fr", "net.txt"]):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    cli.cmd_dk(cmd)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
