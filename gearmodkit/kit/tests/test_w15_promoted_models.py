#!/usr/bin/env python3
"""W15-T2: Integrity, live ngspice, and mutation-kill tests for audio_promoted_rd.lib.

Stdlib unittest only (0 pytest). Runs ngspice strictly inside tempfile.TemporaryDirectory().
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
MODELS_DIR = KIT_DIR / "models"
PROMOTED_LIB = MODELS_DIR / "audio_promoted_rd.lib"
STD_LIB = MODELS_DIR / "audio_std.lib"
NGSPICE = "/usr/bin/ngspice"

REQUIRED_MODELS = ("12BH7A", "6AQ5A", "2N3707", "2N3707_LOW", "6BC8", "ECC189")
MAX_PROMOTED_BYTES = 40_000


def _extract_symbols(text: str) -> dict[str, tuple[str, int]]:
    """Return {UPPER_NAME: (kind, 0-based line index)} for .MODEL/.SUBCKT definitions."""
    syms: dict[str, tuple[str, int]] = {}
    pat = re.compile(r"^\s*\.(model|subckt)\s+([A-Za-z0-9_]+)\b", re.IGNORECASE)
    for idx, line in enumerate(text.splitlines()):
        m = pat.match(line)
        if m:
            kind = m.group(1).upper()
            name = m.group(2).upper()
            syms[name] = (kind, idx)
    return syms


def _run_ngspice(netlist: str) -> str:
    with tempfile.TemporaryDirectory() as td:
        cir = Path(td) / "bench.cir"
        cir.write_text(netlist, encoding="utf-8")
        proc = subprocess.run(
            [NGSPICE, "-b", str(cir)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"ngspice failed (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
            )
        return proc.stdout + "\n" + proc.stderr


def _parse_kv(output: str, key: str) -> float:
    m = re.search(rf"^\s*{re.escape(key)}\s*=\s*([+-]?[0-9.eE+-]+)", output, re.M)
    if not m:
        raise ValueError(f"Could not parse '{key}' from ngspice output:\n{output[:1000]}")
    return float(m.group(1))


def _measure_triode(lib_text: str, subckt: str, vp: float, vg: float) -> dict[str, float]:
    dv = 0.05
    with tempfile.TemporaryDirectory() as td:
        lib_file = Path(td) / "m.lib"
        lib_file.write_text(lib_text, encoding="utf-8")
        cir = f"""* Triode DC + small-signal check for {subckt}
.include {lib_file}
VP  p 0 DC {vp}
VG  g 0 DC {vg}
X1  p g 0 {subckt}
.control
op
let c0 = -i(VP)
echo "ip0 = $&c0"
alter VG {vg + dv}
op
let cg_p = -i(VP)
echo "ip_gp = $&cg_p"
alter VG {vg - dv}
op
let cg_m = -i(VP)
echo "ip_gm = $&cg_m"
alter VG {vg}
alter VP {vp + dv}
op
let cp_p = -i(VP)
echo "ip_pp = $&cp_p"
alter VP {vp - dv}
op
let cp_m = -i(VP)
echo "ip_pm = $&cp_m"
quit 0
.endc
.end
"""
        out = _run_ngspice(cir)
    ip0 = _parse_kv(out, "ip0")
    ip_gp = _parse_kv(out, "ip_gp")
    ip_gm = _parse_kv(out, "ip_gm")
    ip_pp = _parse_kv(out, "ip_pp")
    ip_pm = _parse_kv(out, "ip_pm")
    gm = (ip_gp - ip_gm) / (2.0 * dv)
    gp = (ip_pp - ip_pm) / (2.0 * dv)
    rp = 1.0 / max(gp, 1e-12)
    return {
        "ip_ma": ip0 * 1e3,
        "gm_umho": gm * 1e6,
        "rp_ohm": rp,
        "mu": gm * rp,
    }


def _measure_pentode(
    lib_text: str, subckt: str, vp: float, vg2: float, vg1: float
) -> dict[str, float]:
    dv = 0.05
    with tempfile.TemporaryDirectory() as td:
        lib_file = Path(td) / "m.lib"
        lib_file.write_text(lib_text, encoding="utf-8")
        cir = f"""* Pentode DC + small-signal check for {subckt}
.include {lib_file}
VP   p  0 DC {vp}
VG2  g2 0 DC {vg2}
VG1  g1 0 DC {vg1}
X1   p g2 g1 0 {subckt}
.control
op
let c0 = -i(VP)
let s0 = -i(VG2)
echo "ip0 = $&c0"
echo "ig20 = $&s0"
alter VG1 {vg1 + dv}
op
let cg_p = -i(VP)
echo "ip_gp = $&cg_p"
alter VG1 {vg1 - dv}
op
let cg_m = -i(VP)
echo "ip_gm = $&cg_m"
alter VG1 {vg1}
alter VP {vp + dv}
op
let cp_p = -i(VP)
echo "ip_pp = $&cp_p"
alter VP {vp - dv}
op
let cp_m = -i(VP)
echo "ip_pm = $&cp_m"
quit 0
.endc
.end
"""
        out = _run_ngspice(cir)
    ip0 = _parse_kv(out, "ip0")
    ig20 = _parse_kv(out, "ig20")
    ip_gp = _parse_kv(out, "ip_gp")
    ip_gm = _parse_kv(out, "ip_gm")
    ip_pp = _parse_kv(out, "ip_pp")
    ip_pm = _parse_kv(out, "ip_pm")
    gm = (ip_gp - ip_gm) / (2.0 * dv)
    gp = (ip_pp - ip_pm) / (2.0 * dv)
    rp = 1.0 / max(gp, 1e-12)
    return {
        "ip_ma": ip0 * 1e3,
        "ig2_ma": ig20 * 1e3,
        "gm_umho": gm * 1e6,
        "rp_ohm": rp,
    }


def _measure_bjt_hfe(lib_text: str, model: str, ic_target: float, vce: float = 5.0) -> dict[str, float]:
    """Drive base current to find hFE at approximate IC target (binary search in Python)."""
    with tempfile.TemporaryDirectory() as td:
        lib_file = Path(td) / "m.lib"
        lib_file.write_text(lib_text, encoding="utf-8")

        def eval_ib(ib: float) -> tuple[float, float]:
            cir = f"""* BJT hFE check for {model}
.include {lib_file}
VC c 0 DC {vce}
IB 0 b DC {ib:.12e}
Q1 c b 0 {model}
.control
op
let ic = -i(VC)
let vbe = v(b)
echo "ic = $&ic"
echo "vbe = $&vbe"
quit 0
.endc
.end
"""
            out = _run_ngspice(cir)
            return _parse_kv(out, "ic"), _parse_kv(out, "vbe")

        lo, hi = 1e-9, 1e-2
        ic, vbe = 0.0, 0.0
        ib = 1e-6
        for _ in range(28):
            ib = (lo * hi) ** 0.5
            ic, vbe = eval_ib(ib)
            if ic < ic_target:
                lo = ib
            else:
                hi = ib
            if abs(ic - ic_target) / ic_target < 1e-3:
                break
        return {"ic_a": ic, "ib_a": ib, "hfe": ic / ib, "vbe_v": vbe}


def _measure_bjt_vcesat(lib_text: str, model: str, ic: float = 10e-3, ib: float = 0.5e-3) -> float:
    with tempfile.TemporaryDirectory() as td:
        lib_file = Path(td) / "m.lib"
        lib_file.write_text(lib_text, encoding="utf-8")
        cir = f"""* BJT VCE(sat) check for {model}
.include {lib_file}
IC 0 c DC {ic:.12e}
IB 0 b DC {ib:.12e}
Q1 c b 0 {model}
.control
op
let vcs = v(c)
echo "vcesat = $&vcs"
quit 0
.endc
.end
"""
        out = _run_ngspice(cir)
        return _parse_kv(out, "vcesat")


class TestPromotedModelsStatic(unittest.TestCase):
    def test_file_exists_and_size_limit(self) -> None:
        self.assertTrue(PROMOTED_LIB.is_file(), f"Missing {PROMOTED_LIB}")
        size = PROMOTED_LIB.stat().st_size
        self.assertGreater(size, 500)
        self.assertLess(size, MAX_PROMOTED_BYTES)

    def test_zero_name_collisions_with_audio_std(self) -> None:
        promoted = set(_extract_symbols(PROMOTED_LIB.read_text(encoding="utf-8")))
        std = set(_extract_symbols(STD_LIB.read_text(encoding="utf-8")))
        collisions = sorted(promoted & std)
        self.assertEqual(collisions, [], f"Name collisions with audio_std.lib: {collisions}")

    def test_required_models_and_provenance_comments(self) -> None:
        text = PROMOTED_LIB.read_text(encoding="utf-8")
        lines = text.splitlines()
        syms = _extract_symbols(text)
        gmk_pat = re.compile(r"^\*\s*gmk:\s*(VERIFIED|BOUND|UNVERIFIED)\s+src=\S+", re.IGNORECASE)
        for name in REQUIRED_MODELS:
            self.assertIn(name, syms, f"Missing required model/subckt {name}")
            _, line_idx = syms[name]
            window = "\n".join(lines[max(0, line_idx - 12):line_idx])
            has_prov = any(gmk_pat.match(ln) for ln in window.splitlines())
            self.assertTrue(
                has_prov,
                f"Model {name} at line {line_idx + 1} lacks '* gmk: ... src=...' header",
            )


class TestPromotedModelsNgspice(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lib_text = PROMOTED_LIB.read_text(encoding="utf-8")

    def _assert_12bh7a(self, lib_text: str) -> None:
        m = _measure_triode(lib_text, "12BH7A", 250.0, -10.5)
        self.assertAlmostEqual(m["ip_ma"], 11.5, delta=1.15)
        self.assertAlmostEqual(m["gm_umho"], 3100.0, delta=310.0)
        self.assertAlmostEqual(m["rp_ohm"], 5300.0, delta=530.0)
        self.assertAlmostEqual(m["mu"], 16.5, delta=1.65)
        mc = _measure_triode(lib_text, "12BH7A", 250.0, -23.0)
        self.assertGreater(mc["ip_ma"], 0.0)
        self.assertLess(mc["ip_ma"], 0.2)

    def _assert_6aq5a(self, lib_text: str) -> None:
        m = _measure_pentode(lib_text, "6AQ5A", 250.0, 250.0, -12.5)
        self.assertAlmostEqual(m["ip_ma"], 45.0, delta=4.5)
        self.assertAlmostEqual(m["ig2_ma"], 4.5, delta=0.45)
        self.assertAlmostEqual(m["gm_umho"], 4100.0, delta=410.0)
        self.assertAlmostEqual(m["rp_ohm"], 52000.0, delta=7800.0)

    def _assert_6aq5a_triode(self, lib_text: str) -> None:
        m = _measure_triode(lib_text, "6AQ5A_TRIODE", 250.0, -12.5)
        self.assertAlmostEqual(m["ip_ma"], 49.5, delta=2.5)
        self.assertAlmostEqual(m["gm_umho"], 4800.0, delta=240.0)
        self.assertAlmostEqual(m["rp_ohm"], 1970.0, delta=100.0)
        self.assertAlmostEqual(m["mu"], 9.5, delta=0.5)

    def _assert_2n3707_pair(self, lib_text: str) -> None:
        hi_0p1 = _measure_bjt_hfe(lib_text, "2N3707", 0.1e-3, 5.0)
        hi_1p0 = _measure_bjt_hfe(lib_text, "2N3707", 1.0e-3, 5.0)
        lo_0p1 = _measure_bjt_hfe(lib_text, "2N3707_LOW", 0.1e-3, 5.0)
        lo_1p0 = _measure_bjt_hfe(lib_text, "2N3707_LOW", 1.0e-3, 5.0)
        self.assertGreaterEqual(hi_0p1["hfe"], 100.0)
        self.assertLessEqual(hi_0p1["hfe"], 400.0)
        self.assertGreaterEqual(lo_0p1["hfe"], 100.0)
        self.assertLess(lo_0p1["hfe"], 250.0)
        self.assertLess(lo_1p0["hfe"], 250.0)
        self.assertGreater(hi_1p0["hfe"], lo_1p0["hfe"] + 100.0)
        self.assertGreaterEqual(hi_1p0["vbe_v"], 0.5)
        self.assertLessEqual(hi_1p0["vbe_v"], 1.0)
        vcesat_hi = _measure_bjt_vcesat(lib_text, "2N3707")
        vcesat_lo = _measure_bjt_vcesat(lib_text, "2N3707_LOW")
        self.assertLessEqual(vcesat_hi, 1.0)
        self.assertLessEqual(vcesat_lo, 1.0)

    # Points read from the printed graphs of the makers (mA): Sylvania 6BC8 Sep 1955 fig. C55002, Philips PCC189 1960 fig. 7R06468.
    # Philips ECC189 sheet, Jan 1969: "For further data and curves of this type please refer to type PCC189".
    SHEET_IA = {
        "6BC8": ((0.0, 50.0, 6.25), (0.0, 100.0, 16.9), (-1.0, 100.0, 8.75), (-2.0, 150.0, 11.3), (-3.0, 150.0, 5.96),
                 (-4.0, 200.0, 9.1), (-5.0, 200.0, 5.4), (-6.0, 200.0, 2.97), (-8.0, 250.0, 3.3), (-10.0, 250.0, 1.84)),
        "ECC189": ((-0.5, 30.0, 4.45), (-1.0, 30.0, 1.47), (-1.0, 40.0, 3.05), (-1.5, 50.0, 2.6), (-2.0, 50.0, 1.5),
                   (-2.0, 80.0, 6.0), (-3.0, 60.0, 1.1), (-3.0, 100.0, 5.4), (-4.0, 100.0, 2.85), (-6.0, 120.0, 2.45), (-10.0, 120.0, 0.63)),
    }

    def _assert_sheet_ia(self, lib_text: str, subckt: str, tol: float = 0.15, sheet: str = "") -> None:
        for vg, va, ma in self.SHEET_IA[sheet or subckt]:
            got = _measure_triode(lib_text, subckt, va, vg)["ip_ma"]
            self.assertAlmostEqual(got / ma, 1.0, delta=tol, msg=f"{subckt} Va={va} Vg={vg}: {got:.3f} mA, sheet {ma} mA")

    def _assert_varimu(self, lib_text: str, subckt: str, vp: float) -> None:
        gm = [_measure_triode(lib_text, subckt, vp, vg)["gm_umho"] for vg in (-0.5, -1.0, -2.0, -5.0)]
        for a, b in zip(gm, gm[1:]):
            self.assertGreater(a, b)            # gm falls all the way as the grid goes more negative
        self.assertGreater(gm[0] / max(gm[-1], 1e-6), 50.0)

    def test_12bh7a_dc_and_cutoff(self) -> None:
        self._assert_12bh7a(self.lib_text)

    def test_6aq5a_pentode_and_triode(self) -> None:
        self._assert_6aq5a(self.lib_text)
        self._assert_6aq5a_triode(self.lib_text)

    def test_2n3707_and_low_bin_spread(self) -> None:
        self._assert_2n3707_pair(self.lib_text)

    def test_6bc8_follows_its_sheet(self) -> None:
        self._assert_sheet_ia(self.lib_text, "6BC8")
        self._assert_varimu(self.lib_text, "6BC8", 30.0)
        m = _measure_triode(self.lib_text, "6BC8", 147.85, -2.15)      # 150 V, 220 ohm cathode resistor: 10 mA, 6.2 mS, mu 35
        self.assertAlmostEqual(m["ip_ma"], 10.0, delta=1.0)
        self.assertAlmostEqual(m["gm_umho"], 6200.0, delta=620.0)
        self.assertAlmostEqual(m["mu"], 35.0, delta=3.5)

    def test_ecc189_follows_its_sheet(self) -> None:
        self._assert_sheet_ia(self.lib_text, "ECC189")
        self._assert_varimu(self.lib_text, "ECC189", 30.0)
        m = _measure_triode(self.lib_text, "ECC189", 90.0, -1.4)       # 15 mA, 12.5 mA/V, 2.5 k
        self.assertAlmostEqual(m["ip_ma"], 15.0, delta=1.5)
        self.assertAlmostEqual(m["gm_umho"], 12500.0, delta=1250.0)
        self.assertAlmostEqual(m["rp_ohm"], 2500.0, delta=375.0)
        self.assertAlmostEqual(_measure_triode(self.lib_text, "ECC189", 90.0, -5.0)["gm_umho"], 625.0, delta=95.0)
        self.assertAlmostEqual(_measure_triode(self.lib_text, "ECC189", 90.0, -9.0)["gm_umho"], 125.0, delta=25.0)

    def test_ecc189_card_is_the_mu524_card(self) -> None:
        """one tube, two files: VDLMU524_TRIODE (vdlmu524_varimu.lib) keeps the numbers of ECC189"""
        def numbers(text: str, name: str) -> dict[str, str]:
            head = re.search(r"\.SUBCKT\s+" + name + r"\b.*?\n((?:\+.*\n)+)", text, re.I).group(0)
            return dict(re.findall(r"\b([A-Z][A-Z0-9_]*)=([0-9.eE+-]+)", head.upper()))
        other = (MODELS_DIR / "vdlmu524_varimu.lib").read_text(encoding="utf-8")
        ecc = numbers(self.lib_text, "ECC189")
        self.assertEqual(len(ecc), 16)
        self.assertEqual(ecc, numbers(other, "VDLMU524_TRIODE"))
        stage = numbers(other, "VDLMU524_PP_STAGE")
        self.assertEqual({k: v for k, v in ecc.items() if k != "SCALE"}, {k: stage.get(k) for k in ecc if k != "SCALE"})

    # --- Mutation-kill tests (prove assertions are non-tautological) ---
    def test_mutation_kill_12bh7a_mu(self) -> None:
        mutated, n = re.subn(
            r"(SUBCKT\s+12BH7A[^\n]*MU=)18\.1157",
            r"\g<1>9.0000",
            self.lib_text,
        )
        self.assertEqual(n, 1)
        with self.assertRaises(AssertionError):
            self._assert_12bh7a(mutated)

    def test_mutation_kill_6aq5a_kg1(self) -> None:
        mutated, n = re.subn(
            r"(SUBCKT\s+6AQ5A\s+P\s+G2\s+G1\s+K[^\n]*KG1=)2190\.601",
            r"\g<1>4381.202",
            self.lib_text,
        )
        self.assertEqual(n, 1)
        with self.assertRaises(AssertionError):
            self._assert_6aq5a(mutated)

    def test_mutation_kill_2n3707_low_bf(self) -> None:
        mutated, n = re.subn(
            r"(\.MODEL\s+2N3707_LOW\s+NPN\([\s\S]*?BF=)200\.0",
            r"\g<1>400.0",
            self.lib_text,
        )
        self.assertEqual(n, 1)
        with self.assertRaises(AssertionError):
            self._assert_2n3707_pair(mutated)

    def test_mutation_kill_swapped_vari_mu_cards(self) -> None:
        for name, other in (("6BC8", "ECC189"), ("ECC189", "6BC8")):    # each tube against the sheet of the other
            with self.assertRaises(AssertionError):
                self._assert_sheet_ia(self.lib_text, name, sheet=other)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
