"""Pure stdlib unit tests for gmk.audit (gearmodkit/kit/tools/gmk/audit.py)."""
import contextlib
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import types
import unittest

TESTS_DIR = Path(__file__).resolve().parent
TOOLS_DIR = TESTS_DIR.parent / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk import audit  # noqa: E402


class _AuditTempCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def _write(self, rel, content):
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return str(p)

    def _assert_sys_exit(self, fn, *args, code=None, **kwargs):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            with self.assertRaises(SystemExit) as cm:
                fn(*args, **kwargs)
        if code is not None:
            self.assertEqual(cm.exception.code, code)
        return cm.exception, buf.getvalue()


class TestBoQuaNote(unittest.TestCase):
    def test_without_loud_reports_bo_qua_not_pass(self):
        out = audit.bo_qua_note(-10)
        self.assertIn("THD -10 dBu: BỎ QUA", out)
        self.assertIn("KHÔNG phải PASS", out)

    def test_with_loud_reports_pass_and_formatted_levels(self):
        out = audit.bo_qua_note(4, (2, -45.24, -45.56))
        self.assertIn("THD 4 dBu: PASS", out)
        self.assertIn("H2 -45.2 / -45.6 dBc", out)


class TestStepNoise(unittest.TestCase):
    def test_mutant_kill_nan_in_dk1_returns_false_none(self):
        # Required mutant kill on audit.py:75 (math.isfinite guard)
        self.assertEqual(
            audit.step_noise([float("nan")], [-20.0], [-20.0], [-20.0], 0.2),
            (False, None),
        )

    def test_non_finite_values_in_any_input_rejected(self):
        bad_vals = (float("nan"), float("inf"), float("-inf"))
        for bad in bad_vals:
            for idx in range(4):
                args = [[-20.0], [-20.0], [-20.0], [-20.0]]
                args[idx] = [bad]
                with self.subTest(bad=bad, idx=idx):
                    self.assertEqual(audit.step_noise(*args, 0.2), (False, None))

    def test_unequal_lengths_rejected(self):
        self.assertEqual(audit.step_noise([-20.0, -30.0], [-20.0], [-20.0], [-20.0], 0.2), (False, None))
        self.assertEqual(audit.step_noise([-20.0], [-20.0], [-20.0], [-20.0, -30.0], 0.2), (False, None))

    def test_empty_and_below_90dbc_floor_pass_with_none(self):
        self.assertEqual(audit.step_noise([], [], [], [], 0.2), (True, None))
        # Both refined results at or below -90 dBc are ignored even with large delta
        self.assertEqual(audit.step_noise([-85.0], [-90.0], [-100.0], [-120.0], 0.2), (True, None))
        self.assertEqual(audit.step_noise([-85.0], [-95.0], [-85.0], [-90.0], 0.2), (True, None))

    def test_above_90dbc_within_tol_passes_with_none(self):
        self.assertEqual(audit.step_noise([-40.0], [-40.0], [-40.0], [-40.15], 0.2), (True, None))

    def test_step_movement_explains_diff_under_minus_60dbc(self):
        # Refined diff is smaller than total step movement, and move <= 1e-3 (-60 dBc)
        ok, left = audit.step_noise([-65.0], [-70.0], [-65.0], [-69.0], 0.2)
        self.assertTrue(ok)
        self.assertIsNotNone(left)
        expected_move = abs(10 ** (-65.0 / 20) - 10 ** (-70.0 / 20)) + abs(10 ** (-65.0 / 20) - 10 ** (-69.0 / 20))
        self.assertAlmostEqual(left, 20 * math.log10(expected_move), places=6)

    def test_true_harmonic_mismatch_fails(self):
        # Stationary harmonic mismatch does not move with time step
        self.assertEqual(audit.step_noise([-40.0], [-40.0], [-42.0], [-42.0], 0.2), (False, None))

    def test_movement_above_minus_60dbc_floor_fails(self):
        # move > 1e-3 linear (-60 dBc) must fail even if diff <= move
        self.assertEqual(audit.step_noise([-40.0], [-45.0], [-40.0], [-44.0], 0.2), (False, None))


class TestComparableAndGridAndErrTail(unittest.TestCase):
    def test_comparable_checks_length_min_n_and_finiteness(self):
        self.assertTrue(audit._comparable([1.0, 2.0], [3.0, 4.0]))
        self.assertFalse(audit._comparable([], []))
        self.assertFalse(audit._comparable([1.0, 2.0], [3.0, 4.0], n=2))
        self.assertTrue(audit._comparable([1.0, 2.0, 3.0], [4.0, 5.0, 6.0], n=2))
        self.assertFalse(audit._comparable([1.0], [1.0, 2.0]))
        self.assertFalse(audit._comparable([float("nan")], [1.0]))
        self.assertFalse(audit._comparable([1.0], [float("inf")]))

    def test_same_grid_checks_non_empty_and_relative_tolerance(self):
        self.assertFalse(audit._same_grid([], []))
        self.assertFalse(audit._same_grid([100.0], [100.0, 200.0]))
        self.assertTrue(audit._same_grid([100.0, 1000.9], [100.0, 1000.0]))
        self.assertFalse(audit._same_grid([100.0, 1002.0], [100.0, 1000.0]))

    def test_err_tail_prefers_stderr_then_stdout_and_truncates(self):
        r = types.SimpleNamespace(stderr="l1\n\nl2\nl3\nl4\n", stdout="out1\n")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            audit._err_tail(r, "dk op", n=2)
        self.assertEqual(buf.getvalue(), "  [dk op] l3\n  [dk op] l4\n")

        r_out = types.SimpleNamespace(stderr="   \n", stdout="a\nb\nc\n")
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            audit._err_tail(r_out, "spice", n=2)
        self.assertEqual(buf2.getvalue(), "  [spice] b\n  [spice] c\n")

        r_empty = types.SimpleNamespace(stderr="", stdout="  \n")
        buf3 = io.StringIO()
        with contextlib.redirect_stdout(buf3):
            audit._err_tail(r_empty, "empty")
        self.assertEqual(buf3.getvalue(), "")


class TestParamsJsonAndConfigHere(unittest.TestCase):
    def test_params_json_valid_forms(self):
        self.assertEqual(audit.params_json(""), "{}")
        self.assertEqual(audit.params_json(None), "{}")
        self.assertEqual(audit.params_json(' { "mode" : 2, "gain" : 1.5 } '), '{"mode":2,"gain":1.5}')
        self.assertEqual(json.loads(audit.params_json("mode=2, gain=-3.5")), {"mode": 2.0, "gain": -3.5})

    def test_params_json_rejects_non_dict_non_finite_and_bad_kv(self):
        bad_inputs = [
            "[1, 2]",
            '{"a": NaN}',
            '{"a": Infinity}',
            '{"a": -Infinity}',
            '{"a": 1e999}',
            '{"nested": [1, {"x": NaN}]}',
            "mode_only",
            "a=not_a_number",
            "a=nan",
            "a=inf",
            "a=1,bad",
        ]
        for bad in bad_inputs:
            with self.subTest(bad=bad):
                with self.assertRaises(SystemExit) as cm:
                    audit.params_json(bad)
                self.assertIn("FAIL audit-4b: --params", str(cm.exception))

    def test_config_here_mutant_kill_bool_rejected(self):
        # Required mutant kill on audit.py:415 (bool is a subclass of int)
        with self.assertRaises(SystemExit) as cm:
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                audit.config_here(["A", "B"], {"config": True})
        self.assertEqual(cm.exception.code, 2)
        self.assertIn("config=True", buf.getvalue())

    def test_config_here_valid_and_out_of_range(self):
        names = ["LOW", "MID", "HIGH"]
        self.assertEqual(audit.config_here(names, {}), "LOW")
        self.assertEqual(audit.config_here(names, {"config": 2}), "HIGH")
        for bad in (False, -1, 3, 1.5, "0"):
            buf = io.StringIO()
            with self.subTest(bad=bad), contextlib.redirect_stderr(buf):
                with self.assertRaises(SystemExit) as cm:
                    audit.config_here(names, {"config": bad})
                self.assertEqual(cm.exception.code, 2)


class TestKnobIdAndPotsNotSet(_AuditTempCase):
    def test_knob_id_dual_gang_and_punctuation(self):
        self.assertEqual(audit.knob_id("VR1A"), "pot_VR1")
        self.assertEqual(audit.knob_id("VR1B"), "pot_VR1")
        self.assertEqual(audit.knob_id("P12"), "pot_P12")
        self.assertEqual(audit.knob_id("R-1"), "pot_R_1")

    def test_pots_not_set_filters_board_fixed_and_rheostat_controls(self):
        net = self._write(
            "test.net",
            "\n".join([
                ".section main",
                "R1 R 10k A=IN B=OUT",
                "VR1 POT 100k 1=IN 2=W 3=GND",
                "VR2 POT 100k@0.5 1=IN 2=W 3=GND",
                "VR3 POT 10k 1=IN 2=W 3=GND",
                "RH1 RHEOSTAT 50k 1=IN 2=OUT",
                "RH2 RHEOSTAT 50k 1=IN 2=OUT",
                ".section other",
                "VR9 POT 10k 1=IN 2=W 3=GND",
            ]) + "\n",
        )
        miss = audit.pots_not_set(net, "main", "VR3=0.25", controls=("pot_RH1",))
        self.assertEqual(miss, ["RH1", "VR1"])
        self.assertEqual(audit.pots_not_set(net, "main", "VR1=0.5,VR3=0.25,RH1=1", controls=("pot_RH1",)), [])
        self.assertEqual(audit.pots_not_set(net, None, "VR1=0.5,VR3=0.25", controls=()), ["VR9"])


class TestHeaderAndDspDirInspectors(_AuditTempCase):
    def test_bridge_vfs_reads_values_or_defaults(self):
        self.assertEqual(audit.bridge_vfs(str(self.tmp)), (1.0, 1.0))
        self._write("source/CompModel.h", "static constexpr double kVfsIn = 2.5, kVfsOut = 1.2e1;\n")
        self.assertEqual(audit.bridge_vfs(str(self.tmp)), (2.5, 12.0))
        self._write("source/CompModel.h", "// no constants here\n")
        self.assertEqual(audit.bridge_vfs(str(self.tmp)), (1.0, 1.0))

    def test_product_controls_requires_bridge_marker(self):
        self.assertEqual(audit.product_controls(str(self.tmp)), ([], []))
        self._write(
            "source/Params.h",
            'const char* kId[]={"drive", "pot_VR1"};\nconst char* kConfigNames[]={"LOW", "HIGH"};\n',
        )
        self.assertEqual(audit.product_controls(str(self.tmp)), ([], []))
        self._write(
            "source/Params.h",
            '// GMK dk bridge\nconst char* kId[]={"drive", "pot_VR1"};\nconst char* kConfigNames[]={"LOW", "HIGH"};\n',
        )
        self.assertEqual(audit.product_controls(str(self.tmp)), (["drive", "pot_VR1"], ["LOW", "HIGH"]))

    def test_dk_circuit_mismatch_checks_rs_load_temp_and_glob_escape(self):
        dsp = self.tmp / "dsp[1]"
        hdr = dsp / "source" / "stage_dk.h"
        hdr.parent.mkdir(parents=True, exist_ok=True)
        hdr.write_text(
            "// gmk dk circuit | rs 150 | load OUT=10k | gnd GND\n"
            "// gmk dk args foo --temp 30 bar\n",
            encoding="utf-8",
        )
        self.assertIsNone(audit.dk_circuit_mismatch(str(dsp), {"--rs": "150", "--load": "OUT=10k", "--temp": "30"}))
        m_rs = audit.dk_circuit_mismatch(str(dsp), {"--rs": "600", "--load": "OUT=10k", "--temp": "30"})
        self.assertIn("--rs 150", m_rs)
        self.assertIn("Oracle --rs 600", m_rs)
        m_ld = audit.dk_circuit_mismatch(str(dsp), {"--rs": "150", "--load": "", "--temp": "30"})
        self.assertIn("--load OUT=10k", m_ld)
        m_tmp = audit.dk_circuit_mismatch(str(dsp), {"--rs": "150", "--load": "OUT=10k", "--temp": "27"})
        self.assertIn("--temp 30", m_tmp)
        self.assertIn("Oracle --temp 27", m_tmp)

    def test_dk_circuit_mismatch_ignores_headers_without_circuit_line(self):
        self._write("source/other_dk.h", "// plain header\n")
        self.assertIsNone(audit.dk_circuit_mismatch(str(self.tmp), {"--rs": "0", "--load": ""}))

    def test_other_switches_detects_mismatch_and_ignores_pots(self):
        net = self._write(
            "sw.net",
            "\n".join([
                ".section main",
                "SW1 SWITCH SPDT 1=A 2=B 3=C",
                "U1 DG411 - 1=A 2=B",
                "VR1 POT 10k 1=A 2=B 3=GND",
            ]) + "\n",
        )
        dsp = self.tmp / "prod[x]"
        hdr = dsp / "source" / "core_dk.h"
        hdr.parent.mkdir(parents=True, exist_ok=True)
        hdr.write_text("// HIGH: --set SW1=HI,U1=0001 | other\n", encoding="utf-8")

        self.assertIsNone(audit.other_switches(net, "main", str(dsp), "MISSING", {"SW1": "LO"}))
        self.assertIsNone(audit.other_switches(net, "main", str(dsp), "HIGH", {"SW1": "HI", "U1": "0001", "VR1": "0.9"}))
        msg = audit.other_switches(net, "main", str(dsp), "HIGH", {"SW1": "LO"})
        self.assertIn("config HIGH:", msg)
        self.assertIn("SW1 is LO here and HI in the product", msg)
        self.assertIn("U1 is 0000 here and 0001 in the product", msg)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
