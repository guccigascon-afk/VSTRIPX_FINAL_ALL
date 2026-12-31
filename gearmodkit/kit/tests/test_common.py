"""Unit tests for gmk.dk.common (stdlib unittest; mocks numpy/dk_engine)."""
import math, os, sys, types, unittest
from unittest.mock import patch

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")
if TOOLS not in sys.path: sys.path.insert(0, TOOLS)

from gmk.dk import common  # noqa: E402


class _FakeVec:
    def __init__(self, data):
        self._data = list(data)
        self.shape = (len(self._data),)
    def __getitem__(self, i): return self._data[i]
    def __rmul__(self, k): return _FakeVec([k * x for x in self._data])


class _FakeMat:
    def __init__(self, rows):
        self._rows = [list(r) for r in rows]
        self.shape = (len(self._rows), len(self._rows[0]) if self._rows else 0)
    def copy(self): return _FakeMat(self._rows)
    def __getitem__(self, k): return self._rows[k[0]][k[1]]
    def __setitem__(self, k, v): self._rows[k[0]][k[1]] = v


def _fake_np():
    np = types.ModuleType("numpy")
    def nonzero(a):
        if isinstance(a, _FakeVec):
            return ([i for i, v in enumerate(a._data) if v != 0],)
        rs, cs = [], []
        for i, row in enumerate(a._rows):
            for j, v in enumerate(row):
                if v != 0:
                    rs.append(i); cs.append(j)
        return (rs, cs)
    np.nonzero = nonzero
    np.arange = lambda n: _FakeVec(range(n))
    np.sin = lambda v: _FakeVec([math.sin(x) for x in v._data])
    return np


def _fake_dk():
    dk = types.ModuleType("dk_engine")
    dk.VT_27 = 0.025864
    dk.vt_at = lambda tc: 0.025864 * ((tc + 273.15) / 300.15)
    dk.element_nodes = lambda e: e[2:4]
    dk.diode_is_at = lambda is0, n, tc, eg, xti, tnom: (is0 * 2.0, n * 1.1)
    dk.bjt_at = lambda p, tc: {**p, "IS": p["IS"] * 1.5}
    return dk


def _bjt_card(vbbe=0.0):
    return {"IS": 1e-14, "BF": 200.0, "BR": 2.0, "NF": 1.0, "NR": 1.0, "VAF": 100.0, "VAR": 20.0,
            "IKF": 0.1, "IKR": 0.05, "ISE": 1e-13, "NE": 1.5, "ISC": 1e-13, "NC": 2.0, "NKF": 0.5,
            "RB": 10.0, "RC": 2.0, "RE": 1.0, "VBBE": vbbe, "NBBE": 1.2, "IBBE": 1e-3}


def _make_setup(devs, el=(), gshift=None):
    idx = {"n1": 0, "n2": 1, "0": -1}
    m = {"M": 2, "G": _FakeMat([[1.0, 0.0], [0.0, 2.0]]), "U": _FakeMat([[1.0], [0.0]]),
         "Q": _FakeMat([[0.0], [0.0]]), "bu": _FakeVec([0.5, 0.0]),
         "bdc": _FakeVec([0.0, 0.25]), "d": _FakeVec([0.0, 0.0]), "ix": lambda n: idx.get(n, -1)}
    if gshift is not None:
        m["gshift"] = gshift
    model = types.SimpleNamespace(Nv=_FakeMat([[1.0, 0.0]]), Ni=_FakeMat([[0.0, 1.0]]), temp_c=27.0)
    return {"m": m, "model": model, "el": list(el), "devs": list(devs)}


class TestCommonHelpers(unittest.TestCase):
    def test_constants_and_s_ok(self):
        self.assertEqual(common.DK_TAU, 100.0)
        self.assertEqual(common.GRID_BIAS_LIM, 0.010)
        with patch.dict(sys.modules, {"dk_engine": _fake_dk()}):
            el = [("R", "R1", "n1", "n2", 1000.0)]
            self.assertTrue(common.S_ok("n1", el))
            self.assertFalse(common.S_ok("nx", el))

    def test_per_auto_and_thd_pct(self):
        self.assertEqual(common.per_auto(50, 7), 7)
        self.assertEqual(common.per_auto(200, "auto"), 30)
        self.assertEqual(common.per_auto(10, "auto"), 30)
        self.assertEqual(common.per_auto(100, "auto"), 150)
        self.assertEqual(common.thd_pct([]), 0.0)
        self.assertAlmostEqual(common.thd_pct([-20.0, -20.0]), 100.0 * math.sqrt(0.02), places=9)

    def test_device_param_packers(self):
        mos = {"KP": 1.0, "VTO": 2.0, "LAMBDA": 0.01}
        self.assertEqual(common.mosfet_params(mos), [1.0, 2.0, 0.01, 0.0, 1.0])
        mos_b = {**mos, "IS_BD": 1e-12, "N_BD": 1.1, "GAMMA": 0.4, "PHI": 0.7}
        self.assertEqual(common.mosfet_params(mos_b), [1.0, 2.0, 0.01, 1e-12, 1.1, 0.4, 0.7])
        pen = {"MU": 100, "EX": 1.4, "KG1": 1e3, "KG2": 4e3, "KP": 600, "KVB": 300,
               "ISG": 1e-9, "NG": 1.5, "GG": 0.0, "XI": 0.2, "CG": 0.1}
        self.assertEqual(len(common.pentode_params(pen)), 8)
        self.assertEqual(len(common.pentode_params({**pen, "GG": 1e-4})), 11)
        self.assertEqual(common.core_params({"LS": 1.0, "LM": 2.0}), (2, [1.0, 2.0, 0.0, 0.0, 0.0]))
        ck, cv = common.core_params({k: float(i) for i, k in enumerate(
            ("BS", "BR", "HC", "AREA", "LPATH", "LGAP", "TURNS", "KMIN", "LM"))})
        self.assertEqual((ck, len(cv)), (12, 9))

    def test_temperature_valid_and_invalid(self):
        self.assertEqual(common.temperature({}), 27.0)
        self.assertEqual(common.temperature({"--temp": None}), 27.0)
        self.assertEqual(common.temperature({"--temp": ""}), 27.0)
        self.assertEqual(common.temperature({"--temp": "0"}), 0.0)
        self.assertAlmostEqual(common.temperature({"--temp": "-273.14"}), -273.14)
        for bad in ("-273.15", "-300", "nan", "inf", "-inf", "abc"):
            with self.assertRaises(SystemExit) as cm:
                common.temperature({"--temp": bad})
            self.assertIn("FAIL --temp", str(cm.exception))

    def test_diode_and_bjt_params(self):
        dk = _fake_dk()
        with patch.dict(sys.modules, {"dk_engine": dk}):
            d = common.diode_params({"IS": 1e-14, "N": 1.0, "RS": 0.5, "BV": 5.1, "NBV": 2.0}, temp_c=50.0)
            ratio = dk.vt_at(50.0) / dk.VT_27
            self.assertEqual(d[:5], [2e-14, 1.1, 0.5, 5.1, 1e-3])
            self.assertAlmostEqual(d[5], 2.0 * ratio, places=9)
            self.assertEqual(common.diode_params({"IS": 1e-14, "N": 1.0, "RS": 0.0, "NBV": None})[5], 0.0)
            b0 = common.bjt_params(_bjt_card(0.0), temp_c=50.0)
            self.assertEqual(len(b0), 17)
            self.assertAlmostEqual(b0[0], 1.5e-14)
            self.assertAlmostEqual(b0[3], 1.0 * ratio, places=9)
            b1 = common.bjt_params(_bjt_card(6.0), temp_c=50.0)
            self.assertEqual(len(b1), 20)
            self.assertEqual(b1[17], 6.0)
            self.assertAlmostEqual(b1[18], 1.2 * ratio, places=9)

    def test_grid_bias_errors_and_warn(self):
        rows = [
            ({"ref": "V1", "n": {"G": "g1"}, "p": {"ISG": 1e-9}, "card": "C1"}, [0.5], [0.4]),
            ({"ref": "V2", "n": {"G": "g2"}, "p": {"ISG": 1e-9}}, [0.5], [0.495]),
            ({"ref": "V3", "n": {"G": "0"}, "p": {"ISG": 1e-9}}, [0.0], [1.0]),
            ({"ref": "V4", "n": {"G": "g4"}, "p": {"ISG": 1e-9}}, [0.0], None),
        ]
        model = types.SimpleNamespace(grid_bias=lambda: rows)
        ix = lambda n: {"g1": 0, "g2": 0, "g4": 0}.get(n, -1)
        errs = common.grid_bias_errors(model, ix)
        self.assertEqual([e[0] for e in errs], ["V1", "V4"])
        seen = {}
        w1 = common.grid_bias_warn({"grid_bias": errs}, seen)
        self.assertIn("V1", w1)
        self.assertIn("not known", w1)
        self.assertEqual(common.grid_bias_warn({"grid_bias": errs}, seen), "")
        self.assertIn("V1", common.grid_bias_warn({"grid_bias": [("V1", "g1", 0.2, 1e-9, "C1")]}, seen))

    def test_full_scale_warn(self):
        calls = []
        class _M:
            def set_fs(self, fs): calls.append(("fs", fs))
            def run(self, x): calls.append(("run", len(x._data)))
            def drive_warn(self, seen): return ["Q1 rev"]
        def setup_ok(st):
            calls.append(("setup", st))
            return {"devs": [{"kind": "Q", "ref": "Q1", "p": {"VBBE": 0.0}}], "model": _M()}
        with patch.dict(sys.modules, {"numpy": _fake_np()}):
            out = common.full_scale_warn(setup_ok, "VR1=0.2,VR2a=0.3", ["VR1", "VR2"], {}, set())
            self.assertEqual(out[0], "Q1 rev")
            self.assertTrue(any(x.startswith("NOTE --vfs-in not given") for x in out))
            self.assertIn(("setup", "VR1=1,VR2=1"), calls)
            calls.clear()
            self.assertEqual(common.full_scale_warn(setup_ok, "VR1=1", ["VR1"], {"--vfs-in": "2.0"}, set()), ["Q1 rev"])
            self.assertEqual([c for c in calls if c[0] == "setup"], [("setup", "VR1=1")])
            calls.clear()
            setup_none = lambda st: {"devs": [{"kind": "Q", "ref": "Q1", "p": {"VBBE": 5.0}}], "model": _M()}
            self.assertEqual(common.full_scale_warn(setup_none, "VR1=1", ["VR1"], {}, set()), [])
            self.assertEqual(calls, [])

    def test_pot_skew_and_merge_cfgs_set(self):
        data = ({(None, "R1"): ("POT", "10kA@0.5", {}), ("B", "R2a"): ("RHEOSTAT", "10kC", {}),
                 (None, "R3"): ("POT", "10kB", {})},)
        with patch.object(common.audit_netlist, "read", return_value=data):
            self.assertAlmostEqual(common._pot_skew("net", None, "R1"), math.log(0.5) / math.log(0.15))
            self.assertAlmostEqual(common._pot_skew("net", "B", "R2"), math.log(0.5) / math.log(0.85))
            self.assertEqual(common._pot_skew("net", None, "R3"), 1.0)
            self.assertEqual(common._pot_skew("net", None, "MISSING"), 1.0)
        self.assertEqual(common._merge_cfgs_set("", "A=1"), "MAIN=A=1")
        self.assertEqual(common._merge_cfgs_set("C1=A=1", ""), "C1=A=1")
        self.assertEqual(common._merge_cfgs_set("C1=A=1", "NOEQ"), "C1=A=1")
        self.assertEqual(common._merge_cfgs_set("C1=A=1;;C2", "A=9,B=2"), "C1=A=1,B=2;C2=A=9,B=2")

    def test_pots_live_boundary_mutant_kill(self):
        common.pots_live("OK32", [(0, 1, 10e3, 0, 0)] * 32)
        with self.assertRaises(SystemExit) as cm:
            common.pots_live("TOO33", [(0, 1, 10e3, 0, 0)] * 33)
        self.assertIn("33 pot elements", str(cm.exception))
        self.assertIn("TOO33", str(cm.exception))

    def test_config_cpp_literal_devices_and_pots(self):
        devs = [
            {"kind": "Q", "k": 0, "p": _bjt_card(0.0), "wpos": [0], "wratio": [1.0]},
            {"kind": "D", "k": 1, "p": {"IS": 1e-14, "N": 1.0, "RS": 0.1}},
            {"kind": "J", "k": 2, "p": {k: 1.0 for k in ("VTO", "BETA", "LAMBDA", "IS", "N", "RD", "RS")}},
            {"kind": "M", "k": 3, "p": {"KP": 1.0, "VTO": 1.0, "LAMBDA": 0.0}},
            {"kind": "V", "k": 4, "p": {k: 1.0 for k in ("MU", "EX", "KG1", "KP", "KVB", "ISG", "NG", "GG", "XI", "CG")}},
            {"kind": "OPAMP", "k": 5, "p": {"A0": 1e5, "VSL": 12.0, "VMID": 0.0, "VHALF": 12.0}},
            {"kind": "OPAMP_O", "k": 6, "p": {"VMID": 0.0, "VHALF": 12.0}},
            {"kind": "OPTO", "k": 7, "p": {k: 1.0 for k in ("IS_LED", "N_LED", "R_LED", "I_REF", "R_DARK", "R_ON", "GAMMA", "TAU_A", "TAU_R")}},
            {"kind": "VCA", "k": 8, "p": {"EC_MV": 6.0, "R_IN": 20e3, "I_MAX": 1e-3}},
            {"kind": "OTA", "k": 9, "p": {"VT_OTA": 0.026, "IS_ABC": 1e-12, "N_ABC": 1.0}},
            {"kind": "PENTODE", "k": 10, "p": {"MU": 50, "EX": 1.3, "KG1": 1e3, "KG2": 2e3, "KP": 400, "KVB": 200, "ISG": 1e-9, "NG": 1.5, "GG": 0.0}},
            {"kind": "CORE", "k": 11, "p": {"LS": 0.1, "LM": 10.0}},
        ]
        el = [("C", "C1", "n1", "n2", 1e-6), ("R", "R9", "n1", "n2", 100.0),
              ("R", "R1a.HI", "n1", "n2", 1000.0), ("R", "R1a.LO", "n1", "0", 1000.0),
              ("R", "R1a.LO", "0", "0", 1000.0)]
        rows = {"R1a": ("POT", "2k@0.5", {})}
        with patch.dict(sys.modules, {"numpy": _fake_np(), "dk_engine": _fake_dk()}):
            expr, mask, m_dim, u_dim, nv_dim = common._config_cpp_literal(
                "MAIN", _make_setup(devs, el=el, gshift=1e-6), rows, {"R1a"}, ["R1"], [0.5], dc_out_sub=0.25)
            expr2, mask2, *_ = common._config_cpp_literal(
                "DRY", _make_setup([], el=[]), {}, set(), ["R1"], [0.5])
        self.assertEqual((m_dim, u_dim, nv_dim), (2, 1, 1))
        self.assertEqual(mask, sum(1 << i for i in range(12)))
        self.assertIn('"MAIN", 2, 1, 1', expr)
        self.assertIn("{0,1,2000.0,1,0}", expr)
        self.assertIn("{0,-1,2000.0,0,0}", expr)
        self.assertIn("{0.5}", expr)
        self.assertIn("0.25, 1e-06}", expr)
        self.assertEqual(mask2, 0)
        self.assertIn("}, 0,\n  {}, {}, 0.0}", expr2)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
