"""Pure-stdlib unit tests for gmk.dk.setup (chan_constants, mosfet, dk_setup)."""
import math
import os
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk.dk import setup  # noqa: E402


class _FakeArray:
    """Minimal 1D/2D array supporting indexing and arithmetic for dk_setup."""

    def __init__(self, shape, data=None):
        if isinstance(shape, int):
            self.shape = (shape,)
            self._data = list(data) if data is not None else [0.0] * shape
        else:
            r, c = shape
            self.shape = (r, c)
            self._data = [list(row) for row in data] if data is not None else [[0.0] * c for _ in range(r)]

    def _to_1d(self, val):
        return val._data if isinstance(val, _FakeArray) else list(val)

    def __sub__(self, other):
        return _FakeArray(self.shape[0], [a - b for a, b in zip(self._data, self._to_1d(other))])

    def __mul__(self, scalar):
        return _FakeArray(self.shape[0], [a * scalar for a in self._data])

    __rmul__ = __mul__

    def __getitem__(self, key):
        if isinstance(key, tuple):
            r, c = key
            return [row[c] for row in self._data[r]] if isinstance(r, slice) else self._data[r][c]
        return self._data[key]

    def __setitem__(self, key, val):
        if isinstance(key, tuple):
            r, c = key
            if isinstance(r, slice):
                for row, v in zip(self._data[r], self._to_1d(val)):
                    row[c] = v
            else:
                self._data[r][c] = val
        elif len(self.shape) == 2:
            self._data[key] = self._to_1d(val)
        else:
            self._data[key] = val


def _make_fake_numpy():
    mod = types.ModuleType("numpy")
    mod.zeros = _FakeArray
    return mod


def _make_fake_dk(cards=None):
    """Build a pure-stdlib stub for dk_engine matching setup.py call sites."""
    dk = types.ModuleType("dk_engine")
    dk.CHAN_KEYS = ("BS", "BR", "HC", "AREA", "LPATH", "LGAP", "TURNS", "KMIN")
    dk.CHAN_MEM = ("H_HIST", "B_HIST", "L_HIST")
    dk.chan_card = lambda p: {**{k: float(p[k]) for k in (*dk.CHAN_KEYS, "LM")}, "LS": float(p["BS"]) * float(p["AREA"]) * float(p["TURNS"]), **dict.fromkeys(dk.CHAN_MEM, 0.0)}
    dk.DIODE_KEYS = ("IS", "N", "RS", "BV", "IBV", "EG", "XTI", "TNOM")
    dk.DIODE_DEF = dict(IS=1e-14, N=1.0, RS=0.0, BV=0.0, IBV=1e-3, EG=1.11, XTI=3.0, TNOM=27.0)
    dk.MOSFET_KEYS = ("KP", "VTO", "LAMBDA", "IS_BD", "N_BD", "IS", "W", "L", "LD", "RD", "RS", "GAMMA", "PHI", "CGSO", "CGDO", "CGBO", "LEVEL")
    dk.MOSFET_DEF = dict(KP=2e-5, VTO=0.0, LAMBDA=0.0, IS=1e-14, N_BD=1.0, W=1e-4, L=1e-4, LD=0.0, RD=0.0, RS=0.0, GAMMA=0.0, PHI=0.6, CGSO=0.0, CGDO=0.0, CGBO=0.0, LEVEL=1)
    dk.BJT_KEYS, dk.BJT_DEF = ("IS", "BF", "RB", "RC", "RE"), dict(IS=1e-14, BF=100.0, RB=0.0, RC=0.0, RE=0.0)
    dk.JFET_KEYS, dk.JFET_DEF = ("BETA", "VTO", "LAMBDA", "RD", "RS"), dict(BETA=1e-3, VTO=-2.0, LAMBDA=0.0, RD=0.0, RS=0.0)
    dk.VCA_KEYS, dk.VCA_DEF = ("GAIN",), dict(GAIN=1.0)
    dk.OTA_KEYS, dk.OTA_DEF = ("GM",), dict(GM=1e-3)
    dk.OPTO_KEYS, dk.OPTO_DEF = ("R_LED",), dict(R_LED=0.0)
    dk.PENTODE_KEYS, dk.PENTODE_DEF = ("MU",), dict(MU=100.0)
    dk.TRIODE_KEYS, dk.TRIODE_DEF = ("MU",), dict(MU=100.0)
    dk.OPAMP_DEF = dict(A0=1e5, GBW=1e7, VHR=1.5, SR=1e7)
    dk.NO_TEMP_LAW = {"J": "JFET", "M": "MOSFET", "OPTO": "opto cell", "OTA": "OTA"}
    dk.n_ports = lambda dv: 1 if dv["kind"] in ("D", "CORE", "OPAMP", "OPAMP_O") else (3 if (dv["kind"] == "PENTODE" or (dv["kind"] == "M" and dv["p"].get("GAMMA", 0.0) > 0)) else 2)
    dk.parse_models = lambda _path: dict(cards or {})
    dk.element_nodes = lambda e: [x for x in e[2:4] if isinstance(x, str)]
    dk.prune_signal_dead = lambda el, devs, roots, gnd, vs: (el, devs, [])
    dk.dc_floating = lambda el, groups, gnd: []

    def _build(el, pin, po, gnd, a0, gbw, gmin, rw, vsrc=None, extra_nodes=None, nl_opamps=None, op_pole=None):
        names = []
        pool = [pin[0], po[0], po[1], *(extra_nodes or [])]
        pool += [x for e in el if e[0] in ("R", "C") for x in (e[2], e[3])]
        pool += [x for v in (vsrc or ()) for x in (v[1], v[2])]
        for x in pool:
            if x and x not in gnd and x not in names:
                names.append(x)
        nodes = {n: i for i, n in enumerate(names)}
        M = max(1, len(nodes))
        def unit(idx):
            arr = _FakeArray(M)
            if 0 <= idx < M:
                arr[idx] = 1.0
            return arr
        pos = {}
        for h in (nl_opamps or ()):
            pos['A:' + h] = 0
            pos['AX:' + h] = 0
        return {"M": M, "nodes": nodes, "ix": lambda n: nodes.get(n, -1), "unit": unit, "U": _FakeArray((M, 0)), "pos": pos, "G": _FakeArray((M, M)), "bdc": _FakeArray(M)}

    class _FakeNLModel:
        def __init__(self, m, Nv, Ni, devs, fs, temp_c):
            self.m, self.Nv, self.Ni, self.devs, self.fs, self.temp_c = m, Nv, Ni, devs, fs, temp_c

    dk.build, dk.NLModel = _build, _FakeNLModel
    return dk


def _base_opt(net_dir, models_path="", **overrides):
    opt = {
        "--board": None,
        "--set": "",
        "--gnd": "0V",
        "--map": "",
        "--close": "",
        "--models": models_path,
        "--opamp": "",
        "--load": "",
        "--in": "IN",
        "--out": "OUT",
        "--rs": "0",
        "--f": "1000",
        "--ppc": "auto",
        "--temp": "",
        "--stereo-link": "",
        "--linearize": "",
        "--core": "on",
    }
    opt.update(overrides)
    return opt


def _write_temp_file(td, name, content):
    path = os.path.join(td, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    return path


class TestChanConstants(unittest.TestCase):
    def setUp(self):
        self.dk = _make_fake_dk()
        self.fx_base = {
            "T1_BS": 1.2,
            "T1_BR": 0.4,
            "T1_HC": 25.0,
            "T1_AREA": 1e-4,
            "T1_LPATH": 0.05,
            "T1_TURNS": 400.0,
        }

    def test_returns_none_without_chan_keys(self):
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            self.assertIsNone(setup.chan_constants("T1", {"T1_SAT": 0.5}, 1.0))
            self.assertIsNone(setup.chan_constants("T1", {}, 1.0))

    def test_valid_defaults_and_explicit_optional_keys(self):
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            got = setup.chan_constants("T1", dict(self.fx_base), 0.8)
            self.assertEqual(got["LGAP"], 0.0)
            self.assertEqual(got["KMIN"], 20.0)
            self.assertEqual(got["LM"], 0.8)
            self.assertAlmostEqual(got["LS"], 1.2 * 1e-4 * 400.0, places=12)

            fx2 = {**self.fx_base, "T1_LGAP": 1e-4, "T1_KMIN": 5.0}
            got2 = setup.chan_constants("T1", fx2, 1.5)
            self.assertEqual(got2["LGAP"], 1e-4)
            self.assertEqual(got2["KMIN"], 5.0)
            self.assertEqual(got2["LM"], 1.5)

    def test_excludes_sat_and_hyst_with_chan(self):
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            for conflict in ("T1_SAT", "T1_HYST"):
                with self.subTest(conflict=conflict):
                    fx = {**self.fx_base, conflict: 0.2}
                    with self.assertRaises(SystemExit) as cm:
                        setup.chan_constants("T1", fx, 1.0)
                    msg = str(cm.exception)
                    self.assertIn("FAIL T1:", msg)
                    self.assertIn(conflict, msg)
                    self.assertIn("one core per transformer", msg)

    def test_missing_required_keys_rejected(self):
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            fx = {"T1_BS": 1.2, "T1_BR": 0.4}
            with self.assertRaises(SystemExit) as cm:
                setup.chan_constants("T1", fx, 1.0)
            self.assertIn("T1_HC", str(cm.exception))
            self.assertIn("T1_TURNS", str(cm.exception))

    def test_rejects_br_ge_bs_and_non_positive_br(self):
        # Kills mutant at setup.py:24: `0 < p['BR'] < p['BS']`
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            for bad_br in (0.0, -0.1, 1.2, 1.5, float("nan"), float("inf")):
                with self.subTest(br=bad_br):
                    fx = {**self.fx_base, "T1_BR": bad_br}
                    with self.assertRaises(SystemExit) as cm:
                        setup.chan_constants("T1", fx, 1.0)
                    self.assertIn("FAIL T1_BR=", str(cm.exception))
                    self.assertIn("between 0 and T1_BS", str(cm.exception))

    def test_rejects_negative_lgap_and_non_positive_params(self):
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            with self.assertRaises(SystemExit) as cm:
                setup.chan_constants("T1", {**self.fx_base, "T1_LGAP": -1e-6}, 1.0)
            self.assertIn("FAIL T1_LGAP=", str(cm.exception))

            for key in ("BS", "HC", "AREA", "LPATH", "TURNS", "KMIN"):
                with self.subTest(key=key):
                    with self.assertRaises(SystemExit) as cm:
                        setup.chan_constants("T1", {**self.fx_base, f"T1_{key}": 0.0}, 1.0)
                    self.assertIn(f"FAIL T1_{key}=", str(cm.exception))


class TestMosfet(unittest.TestCase):
    def setUp(self):
        self.dk = _make_fake_dk()

    def test_rejects_non_level_1(self):
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            with self.assertRaises(SystemExit) as cm:
                setup.mosfet("M1", "NM", "nmos", {"LEVEL": 3}, {"D": "D1", "G": "G1", "S": "S1"}, [])
            self.assertIn("LEVEL=3", str(cm.exception))

    def test_rejects_l_le_2_ld(self):
        # Kills mutant at setup.py:37: `if not leff > 0:`
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            for l_val in (2e-6, 1e-6):
                with self.subTest(L=l_val):
                    card = {"L": l_val, "LD": 1e-6}
                    with self.assertRaises(SystemExit) as cm:
                        setup.mosfet("M1", "NM", "nmos", card, {"D": "D1", "G": "G1", "S": "S1"}, [])
                    self.assertIn("is not longer than 2 LD", str(cm.exception))

    def test_rejects_tox_and_invalid_ranges(self):
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            with self.assertRaises(SystemExit) as cm:
                setup.mosfet("M1", "NM", "nmos", {"TOX": 1e-8}, {"D": "D1", "G": "G1", "S": "S1"}, [])
            self.assertIn("TOX without KP", str(cm.exception))

            with self.assertRaises(SystemExit) as cm:
                setup.mosfet(
                    "M1", "NM", "nmos",
                    {"TOX": 1e-8, "KP": 1e-4, "NSUB": 1e15},
                    {"D": "D1", "G": "G1", "S": "S1"}, [],
                )
            self.assertIn("without VTO GAMMA PHI", str(cm.exception))

            with self.assertRaises(SystemExit) as cm:
                setup.mosfet("M1", "NM", "nmos", {"VTO": float("nan")}, {"D": "D1", "G": "G1", "S": "S1"}, [])
            self.assertIn("VTO is not a number", str(cm.exception))

            with self.assertRaises(SystemExit) as cm:
                setup.mosfet(
                    "M1", "NM", "nmos",
                    {"KP": 2e3, "W": 1e-1, "L": 1e-4},
                    {"D": "D1", "G": "G1", "S": "S1"}, [],
                )
            self.assertIn("KP W/L", str(cm.exception))

    def test_bulk_on_source_keeps_body_diode_inside(self):
        el = []
        card = {
            "KP": 1e-4, "VTO": 1.2, "W": 2e-4, "L": 1e-4, "LD": 1e-5,
            "IS": 2e-13, "GAMMA": 0.5, "RD": 10.0, "RS": 0.0,
            "CGSO": 1e-9, "CGDO": 2e-9, "CGBO": 3e-9,
        }
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            out = setup.mosfet("M1", "NM", "nmos", card, {"D": "DN", "G": "GN", "S": "SN"}, el)
        self.assertEqual(len(out), 1)
        m = out[0]
        self.assertEqual(m["kind"], "M")
        self.assertEqual(m["pol"], 1)
        self.assertEqual(m["p"]["GAMMA"], 0.0)
        self.assertEqual(m["p"]["IS_BD"], 2e-13)
        self.assertAlmostEqual(m["p"]["KP"], 1e-4 * (2e-4 / 8e-5), places=12)
        self.assertNotIn("B", m["n"])
        self.assertEqual(m["n"]["D"], "M1:D")
        self.assertEqual(m["n"]["S"], "SN")
        self.assertEqual([e[1] for e in el if e[0] == "R"], ["M1.RD"])
        self.assertEqual([e[1] for e in el if e[0] == "C"], ["M1.CGSO", "M1.CGDO", "M1.CGBO"])

    def test_bulk_separate_from_source_reverses_body_diode_polarity(self):
        card = {"KP": 1e-4, "VTO": 1.5, "IS": 5e-14, "N_BD": 1.3, "GAMMA": 0.4}
        pins = {"D": "DN", "G": "GN", "S": "SN", "B": "BN"}
        with patch.dict(sys.modules, {"dk_engine": self.dk}):
            n_out = setup.mosfet("M1", "NM", "nmos", card, pins, [])
            p_out = setup.mosfet("M2", "PM", "pmos", card, pins, [])
            no_diode = setup.mosfet("M3", "NM0", "nmos", {**card, "IS": 0.0}, pins, [])
        self.assertEqual(len(n_out), 3)
        self.assertEqual(n_out[0]["p"]["IS_BD"], 0.0)
        self.assertEqual(n_out[0]["p"]["VTO"], 1.5)
        self.assertEqual(n_out[0]["p"]["GAMMA"], 0.4)
        self.assertEqual(n_out[0]["n"]["B"], "BN")
        self.assertEqual([d["n"] for d in n_out[1:]], [{"A": "BN", "K": "SN"}, {"A": "BN", "K": "DN"}])
        self.assertEqual(len(p_out), 3)
        self.assertEqual(p_out[0]["p"]["IS_BD"], 0.0)
        self.assertEqual(p_out[0]["p"]["VTO"], -1.5)
        self.assertEqual(p_out[0]["pol"], -1)
        self.assertEqual([d["n"] for d in p_out[1:]], [{"A": "SN", "K": "BN"}, {"A": "DN", "K": "BN"}])
        self.assertEqual(len(no_diode), 1)


class TestDkSetup(unittest.TestCase):
    def _run_setup(self, net_text, lib_text="", opt_overrides=None, cards=None):
        with tempfile.TemporaryDirectory() as td:
            net = _write_temp_file(td, "c.net", net_text)
            lib = _write_temp_file(td, "m.lib", lib_text) if lib_text else ""
            opt = _base_opt(td, lib, **(opt_overrides or {}))
            with patch.dict(sys.modules, {"dk_engine": _make_fake_dk(cards=cards), "numpy": _make_fake_numpy()}):
                return setup.dk_setup(net, opt)

    def test_happy_path_and_load_and_rs(self):
        net = "R1 R 1k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\n"
        S = self._run_setup(net, opt_overrides={"--load": "OUT=10k", "--rs": "600", "--f": "1000"})
        self.assertEqual(S["ppc"], 256)
        self.assertEqual(S["f"], 1000.0)
        self.assertIsNone(S["bEc"])
        self.assertEqual(S["po"], ["OUT", None])
        self.assertTrue(any(e[1] == "RLOAD" and e[2] == "OUT" and e[3] == "0V" and e[4] == 10000.0 for e in S["el"]))
        self.assertTrue(any(e[1] == "RSRC0" and e[2] == "SRC0" and e[3] == "IN" and e[4] == 600.0 for e in S["el"]))
        self.assertTrue(S["head"][0].startswith("# gmk "))

    def test_load_fail_closed_branches(self):
        net = "R1 R 1k 1=IN 2=OUT\n"
        for bad in ("=10k", "OUT=0", "OUT=-1k", "NOPE=10k", "OUT,BAD=10k"):
            with self.subTest(load=bad):
                with self.assertRaises(SystemExit) as cm:
                    self._run_setup(net, opt_overrides={"--load": bad})
                self.assertIn("FAIL --load", str(cm.exception))

    def test_temp_fail_closed_for_no_temp_law_device(self):
        net = "R1 R 1k 1=IN 2=OUT\nJ1 NJF JTEST D=OUT G=IN S=0V\n"
        lib = "* gmk: UNVERIFIED src=test\n.model JTEST NJF (BETA=1e-3 VTO=-2)\n"
        cards = {"JTEST": ("njf", {"BETA": 1e-3, "VTO": -2.0})}
        with self.assertRaises(SystemExit) as cm:
            self._run_setup(net, lib_text=lib, opt_overrides={"--temp": "50"}, cards=cards)
        self.assertIn("FAIL --temp 50", str(cm.exception))
        self.assertIn("J1 (JFET)", str(cm.exception))

        S = self._run_setup(net, lib_text=lib, opt_overrides={"--temp": "27"}, cards=cards)
        self.assertEqual(S["model"].temp_c, 27.0)

    def test_stereo_link_fail_closed_and_valid(self):
        net = "R1 R 1k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\n"
        for bad, expected in (
            ("MISSING", "control node 'MISSING' not found"),
            ("IN,MISSING", "reference node 'MISSING' not found"),
            ("0V", "resolve to ground only"),
        ):
            with self.subTest(stereo_link=bad):
                with self.assertRaises(SystemExit) as cm:
                    self._run_setup(net, opt_overrides={"--stereo-link": bad})
                self.assertIn("FAIL --stereo-link", str(cm.exception))
                self.assertIn(expected, str(cm.exception))

        S_off = self._run_setup(net, opt_overrides={"--stereo-link": "off"})
        self.assertIsNone(S_off["bEc"])
        S_diff = self._run_setup(net, opt_overrides={"--stereo-link": "IN,OUT"})
        self.assertEqual(S_diff["bEc"][S_diff["ix"]("IN")], 1.0)
        self.assertEqual(S_diff["bEc"][S_diff["ix"]("OUT")], -1.0)
        S_on = self._run_setup(net, opt_overrides={"--stereo-link": "on"})
        self.assertEqual(S_on["bEc"][S_on["ix"]("IN")], 1.0)

    def test_opamp_anyn_collision_fails_closed(self):
        # All non-ground, non-rail S_ok nodes are op-amp outputs (N1, N2).
        # With --in/--out omitted (dk op), anyn selects N1 (U1A output).
        net = (
            "U1 NE5532 NE5532 1=N1 2=N1 3=0V 4=V- 5=0V 6=N2 7=N2 8=V+\n"
            "R1 R 10k 1=N1 2=0V\n"
            "R2 R 10k 1=N2 2=0V\n"
        )
        mp_text = "V+\t-\ttest\tVERIFIED\t15\nV-\t-\ttest\tVERIFIED\t-15\n"
        with tempfile.TemporaryDirectory() as td:
            mp = _write_temp_file(td, "m.tsv", mp_text)
            with self.assertRaises(SystemExit) as cm:
                self._run_setup(net, opt_overrides={"--map": mp, "--in": "", "--out": ""})
        msg = str(cm.exception)
        self.assertIn("FAIL dk:", msg)
        self.assertIn("U1A", msg)

    def test_opamp_explicit_in_collision_fails_closed(self):
        net = (
            "U1 NE5534 NE5534 2=N1 3=IN 6=N1 7=V+ 4=V-\n"
            "R1 R 10k 1=IN 2=0V\n"
            "R2 R 10k 1=N1 2=0V\n"
        )
        mp_text = "V+\t-\ttest\tVERIFIED\t15\nV-\t-\ttest\tVERIFIED\t-15\n"
        with tempfile.TemporaryDirectory() as td:
            mp = _write_temp_file(td, "m.tsv", mp_text)
            with self.assertRaises(SystemExit) as cm:
                self._run_setup(net, opt_overrides={"--map": mp, "--in": "N1", "--out": "N1"})
        msg = str(cm.exception)
        self.assertIn("FAIL dk:", msg)
        self.assertIn("U1A", msg)

    def test_opamp_clean_in_node_succeeds(self):
        net = (
            "U1 NE5534 NE5534 2=OUT 3=IN 6=OUT 7=V+ 4=V-\n"
            "R1 R 10k 1=IN 2=0V\n"
            "R2 R 10k 1=OUT 2=0V\n"
        )
        mp_text = "V+\t-\ttest\tVERIFIED\t15\nV-\t-\ttest\tVERIFIED\t-15\n"
        with tempfile.TemporaryDirectory() as td:
            mp = _write_temp_file(td, "m.tsv", mp_text)
            S = self._run_setup(net, opt_overrides={"--map": mp, "--in": "IN", "--out": "OUT"})
        self.assertIn("U1A", [d["ref"] for d in S["devs"] if d["kind"] == "OPAMP"])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
