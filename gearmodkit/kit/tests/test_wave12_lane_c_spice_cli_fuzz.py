#!/usr/bin/env python3
"""TDD tests for Wave 12 Lane C (1B): SPICE/DK C3-a/C3-b, CLI C6-a, Fuzz F2-*.

Pure stdlib unittest ONLY (0 pytest, 0 bare open() without with-statement).
"""
import contextlib
import io
import math
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
TOOLS_DIR = KIT_DIR / "tools"
MODELS_DIR = KIT_DIR / "models"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import check_sync
import dk_engine as dk
from gmk import ac
from gmk import model_swap as ms
from gmk import specs

NGSPICE = (
    shutil.which("ngspice")
    or shutil.which("ngspice_con")
    or ("/usr/bin/ngspice" if os.path.isfile("/usr/bin/ngspice") else None)
)


class _Arr(list):
    def _op(self, other, fn):
        if isinstance(other, (list, tuple)):
            return _Arr(fn(a, b) for a, b in zip(self, other))
        return _Arr(fn(a, other) for a in self)

    __mul__ = lambda self, o: self._op(o, lambda a, b: a * b)
    __rmul__ = lambda self, o: self._op(o, lambda a, b: b * a)
    __truediv__ = lambda self, o: self._op(o, lambda a, b: a / b)
    __sub__ = lambda self, o: self._op(o, lambda a, b: a - b)
    __pow__ = lambda self, p: _Arr(a ** p for a in self)

    def __getitem__(self, item):
        res = super().__getitem__(item)
        return _Arr(res) if isinstance(item, slice) else res


def _fake_np():
    return types.SimpleNamespace(
        asarray=lambda seq, dtype=None: _Arr(float(x) for x in seq),
        sqrt=math.sqrt,
        mean=lambda seq: (sum(seq) / len(seq)) if seq else 0.0,
    )


def _fake_dk(cards):
    return types.SimpleNamespace(parse_models=lambda _path: cards)


@unittest.skipUnless(NGSPICE, "ngspice binary not found on PATH")
class TestC3aMP573ClassADcBias(unittest.TestCase):
    def test_class_a_dc_bias_l_m_branch_current(self) -> None:
        lib_path = MODELS_DIR / "mp573_t2_sat_vbbe.lib"
        deck = """* C3-a Class-A DC bias check
.include mp573_t2_sat_vbbe.lib
X1 drv out vbbe MP573_T2_SAT_VBBE VP=24.0 I_DC=0.06383 LM=1.32 LS=0.0288539
+ R_DCRP=16.0 R_DCRS=42.0 N_RATIO=1.7 R_LOAD=24000.0 R_SUP=15.0 C_BULK=220u NL_EN=1.0 ASYM_SIGN=1.0
I_DRV drv 0 DC 0.06383
.control
set noaskquit
op
print i(l.x1.l_m)
quit 0
.endc
.end
"""
        with tempfile.TemporaryDirectory(prefix="gmk_c3a_") as td:
            td_path = Path(td)
            (td_path / "mp573_t2_sat_vbbe.lib").write_text(
                lib_path.read_text(encoding="utf-8"), encoding="utf-8"
            )
            (td_path / "op.cir").write_text(deck, encoding="utf-8")
            proc = subprocess.run(
                [NGSPICE, "-b", "op.cir"],
                cwd=td,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        val = None
        for line in (proc.stdout + "\n" + proc.stderr).splitlines():
            if ("l.x1.l_m#branch" in line or "i(l.x1.l_m)" in line) and "=" in line:
                val = float(line.split("=", 1)[1].strip().split()[0])
                break
        self.assertIsNotNone(val, msg=f"Could not parse l.x1.l_m#branch from:\n{proc.stdout}")
        self.assertAlmostEqual(
            val,
            -0.06383,
            delta=1e-4,
            msg=f"Class-A DC bias drift: l.x1.l_m#branch={val} A (expected -0.06383 A +/- 1e-4 A)",
        )


class TestC3bDkEngineParseModels(unittest.TestCase):
    def test_spice_num_rejects_non_finite(self) -> None:
        self.assertIsNone(dk._spice_num("1e309"))
        self.assertIsNone(dk._spice_num("-1e309"))
        self.assertIsNone(dk._spice_num("1e300g"))
        self.assertIsNone(dk._spice_num("nan"))
        self.assertIsNone(dk._spice_num("inf"))

    def test_parse_models_strips_utf8_bom(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "bom.lib")
            with open(p, "w", encoding="utf-8-sig") as f:
                f.write(".MODEL D1 D (IS=1e-14 N=1.0 RS=0.5)\n")
            cards = dk.parse_models(p)
        self.assertIn("D1", cards)
        self.assertEqual(cards["D1"][0], "d")

    def test_parse_models_rejects_bad_is_rs_n_bf(self) -> None:
        bad_cases = [
            ("IS=0", ".MODEL D1 D (IS=0 N=1 RS=1)"),
            ("IS=-1e-14", ".MODEL D1 D (IS=-1e-14 N=1 RS=1)"),
            ("IS=1e309", ".MODEL D1 D (IS=1e309 N=1 RS=1)"),
            ("RS=0", ".MODEL D1 D (IS=1e-14 N=1 RS=0)"),
            ("RS=-2", ".MODEL D1 D (IS=1e-14 N=1 RS=-2)"),
            ("N=0", ".MODEL D1 D (IS=1e-14 N=0 RS=1)"),
            ("N=-1", ".MODEL D1 D (IS=1e-14 N=-1 RS=1)"),
            ("BF=0", ".MODEL Q1 NPN (IS=1e-16 BF=0)"),
            ("BF=-50", ".MODEL Q1 NPN (IS=1e-16 BF=-50)"),
            ("BF=1e309", ".MODEL Q1 NPN (IS=1e-16 BF=1e309)"),
        ]
        for label, line in bad_cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as td:
                    p = os.path.join(td, "bad.lib")
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(line + "\n")
                    with self.assertRaises(SystemExit) as cm:
                        dk.parse_models(p)
                    self.assertNotEqual(cm.exception.code, 0)


class TestC6aSpecsAndModelSwapCli(unittest.TestCase):
    def test_specs_num_rejects_non_finite(self) -> None:
        for bad in ("nan", "inf", "-inf", "NaN", "INF", "-INF"):
            with self.subTest(val=bad):
                with self.assertRaises(ValueError):
                    specs.num(bad)

    def test_model_swap_rejects_bad_cli_params(self) -> None:
        bad_flags = [
            ("rs_neg", ["--rs", "-10"]),
            ("rs_nan", ["--rs", "nan"]),
            ("rs_inf", ["--rs", "inf"]),
            ("f_neg", ["--f", "-1000"]),
            ("f_nan", ["--f", "nan"]),
            ("f_inf", ["--f", "inf"]),
            ("levels_nan", ["--levels", "nan"]),
            ("levels_inf", ["--levels", "inf"]),
            ("ana_neg", ["--ana", "-5"]),
            ("ana_zero", ["--ana", "0"]),
            ("ana_nan", ["--ana", "nan"]),
            ("per_neg", ["--per", "-5"]),
            ("per_zero", ["--per", "0"]),
            ("per_inf", ["--per", "inf"]),
            ("ppc_neg", ["--ppc", "-64"]),
            ("ppc_zero", ["--ppc", "0"]),
            ("ppc_nan", ["--ppc", "nan"]),
        ]
        for label, extra in bad_flags:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as td:
                    net = os.path.join(td, "c.net")
                    lib = os.path.join(td, "m.lib")
                    with open(net, "w", encoding="utf-8") as f:
                        f.write("Q1 C,B,E 2N3904\n")
                    with open(lib, "w", encoding="utf-8") as f:
                        f.write(".model BC547 NPN\n")
                    args = [
                        net, "--models", lib, "--ref", "Q1", "--alt", "BC547",
                        "--in", "IN", "--out", "OUT",
                    ] + extra
                    sw = {0.0: {"in_dbu": 0.0, "out_dbu": 0.0, "gain_db": 0.0, "thd_pct": 0.01, "h2": -80.0}}
                    wav = {0.0: _Arr([1.0, -1.0, 1.0, -1.0])}
                    buf = io.StringIO()
                    with mock.patch.dict(sys.modules, {"dk_engine": _fake_dk({"BC547": {}}), "numpy": _fake_np()}), \
                         mock.patch.object(ms, "_run_dk_case", return_value=(sw, wav, True, {}, 8000)), \
                         contextlib.redirect_stdout(buf), \
                         contextlib.redirect_stderr(buf):
                        with self.assertRaises(SystemExit) as cm:
                            ms.cmd_model_swap(args)
                    self.assertNotEqual(cm.exception.code, 0, msg=f"{label} unexpectedly succeeded")


class TestF2AcInfAndXfmrZeroAndCloseZero(unittest.TestCase):
    def test_f2_ac_inf_si_and_solve(self) -> None:
        self.assertIsNone(check_sync.si("1e309"))
        self.assertIsNone(check_sync.si("-1e309"))
        self.assertIsNone(check_sync.si("1e300M"))
        with self.assertRaises(SystemExit) as cm:
            ac.solve(
                [("R", "R1", "IN", "OUT", float("inf"))],
                ("IN", None), ("OUT", None), [1000.0], {"0V"},
            )
        self.assertIn("FAIL", str(cm.exception))

    def test_f2_xfmr_zero_ratios(self) -> None:
        for ratio in ("0:1", "0:0", "1:0", "0.0:2.0", "2.0:0.0"):
            with self.subTest(ratio=ratio):
                self.assertIsNone(check_sync.si(ratio))

    def test_f2_close_zero_and_non_finite_solve(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = os.path.join(td, "t.net")
            with open(net, "w", encoding="utf-8") as f:
                f.write("R1 R 1k 1=IN 2=OUT\n")
            with self.assertRaises(SystemExit) as cm:
                ac.elaborate(net, None, {}, ["R1:1-2=0"], {"0V"})
            self.assertIn("FAIL", str(cm.exception))

        for typ, val in (
            ("R", 0.0), ("R", -10.0), ("R", float("nan")), ("R", float("inf")),
            ("C", 0.0), ("C", -1e-6), ("C", float("inf")),
            ("L", 0.0), ("L", -1e-3), ("L", float("nan")),
        ):
            with self.subTest(typ=typ, val=val):
                with self.assertRaises(SystemExit) as cm:
                    ac.solve(
                        [(typ, "E1", "IN", "OUT", val)],
                        ("IN", None), ("OUT", None), [1000.0], {"0V"},
                    )
                self.assertIn("FAIL", str(cm.exception))


class TestF2Utf16(unittest.TestCase):
    def test_check_sync_netlist_rejects_utf16_bom_and_nul(self) -> None:
        for label, payload in (
            ("utf16le", "R1 R 10k 1=A 2=B\n".encode("utf-16-le")),
            ("utf16be", "R1 R 10k 1=A 2=B\n".encode("utf-16-be")),
            ("utf16_bom_le", "R1 R 10k 1=A 2=B\n".encode("utf-16")),
            ("utf16_bom_be", b"\xfe\xff" + "R1 R 10k 1=A 2=B\n".encode("utf-16-be")),
        ):
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as td:
                    p = os.path.join(td, "u16.net")
                    with open(p, "wb") as f:
                        f.write(payload)
                    with self.assertRaises(SystemExit) as cm:
                        check_sync.netlist(p)
                    msg = str(cm.exception)
                    self.assertIn("FAIL", msg)
                    self.assertIn("UTF-16", msg)

    def test_check_sync_main_rejects_utf16_header(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = os.path.join(td, "ok.net")
            hdr = os.path.join(td, "u16.h")
            with open(net, "w", encoding="utf-8") as f:
                f.write("R1 R 10k 1=A 2=B\n")
            with open(hdr, "wb") as f:
                f.write("constexpr double R1 = 10000.0;\n".encode("utf-16"))
            with mock.patch.object(sys, "argv", ["check_sync.py", net, hdr]):
                with self.assertRaises(SystemExit) as cm:
                    check_sync.main()
            msg = str(cm.exception)
            self.assertIn("FAIL", msg)
            self.assertIn("UTF-16", msg)

    def test_dk_engine_rejects_utf16_models(self) -> None:
        for label, payload in (
            ("utf16_bom_le", ".MODEL D1 D (IS=1e-14 N=1 RS=1)\n".encode("utf-16")),
            ("utf16_bom_be", b"\xfe\xff" + ".MODEL D1 D (IS=1e-14 N=1 RS=1)\n".encode("utf-16-be")),
            ("utf16_le_nul", ".MODEL D1 D (IS=1e-14 N=1 RS=1)\n".encode("utf-16-le")),
        ):
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as td:
                    p = os.path.join(td, "u16.lib")
                    with open(p, "wb") as f:
                        f.write(payload)
                    with self.assertRaises(SystemExit) as cm:
                        dk.parse_models(p)
                    msg = str(cm.exception)
                    self.assertIn("FAIL", msg)
                    self.assertIn("UTF-16", msg)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
