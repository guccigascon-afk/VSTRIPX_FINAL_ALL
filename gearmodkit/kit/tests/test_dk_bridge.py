"""Unit tests for gmk.dk.bridge (pure stdlib unittest, no numpy, no bare open())."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from gmk.dk import bridge


_BASE_PARAMS_H = """#pragma once
namespace vdl_comp {
inline constexpr int kParamCount = 3;
static_assert(kParamCount>0, "need params");
}
"""

_BASE_BLOCK_H = """#pragma once
namespace vdl_comp { struct Block {}; }
"""


def _write_dk_header(src_dir, ns_, pots, cfgs, pot0):
    pots_c = ", ".join(f'"{p}"' for p in pots)
    cfgs_c = ", ".join(f'"{c}"' for c in cfgs)
    pot0_c = ", ".join(str(x) for x in pot0)
    hdr = (
        f"namespace {ns_} {{\n"
        f"inline constexpr const char* potGroups[] = {{{pots_c}}};\n"
        f"inline constexpr const char* configNames[] = {{{cfgs_c}}};\n"
        f"inline const Config cfg0 = {{{{}}, {len(pots)}, {{{pot0_c}}}}};\n"
        f"}}\n"
    )
    (src_dir / f"{ns_}_dk.h").write_text(hdr, encoding="utf-8")


def _make_dsp_dir(root):
    dsp_dir = root / "dsp"
    src_dir = dsp_dir / "source"
    src_dir.mkdir(parents=True, exist_ok=True)
    (src_dir / "Params.h").write_text(_BASE_PARAMS_H, encoding="utf-8")
    (src_dir / "Block.h").write_text(_BASE_BLOCK_H, encoding="utf-8")
    (src_dir / "Transport.h").write_text("#pragma once\n", encoding="utf-8")
    return dsp_dir, src_dir


class TestInnerStepsLatency2x(unittest.TestCase):
    def test_zero_inner_steps_and_once_mode(self):
        self.assertEqual(bridge.inner_steps_latency_2x(1, 0), 0)
        self.assertEqual(bridge.inner_steps_latency_2x(2, 0), 14)
        self.assertEqual(bridge.inner_steps_latency_2x(4, 0), 20)
        self.assertEqual(bridge.inner_steps_latency_2x(8, 0), 20)
        self.assertEqual(bridge.inner_steps_latency_2x(1, 2, once=True), 16)
        self.assertEqual(bridge.inner_steps_latency_2x(8, 2, once=True), 16)

    def test_valid_inner_steps_and_sub_gt_4_raises(self):
        """Kills bridge.py:88-89 (if sub > 4: raise ValueError(...))."""
        self.assertEqual(bridge.inner_steps_latency_2x(1, 2), 8)
        self.assertEqual(bridge.inner_steps_latency_2x(2, 2), 18)
        self.assertEqual(bridge.inner_steps_latency_2x(4, 2), 22)
        with self.assertRaises(ValueError) as ctx:
            bridge.inner_steps_latency_2x(8, 2)
        self.assertIn("odd", str(ctx.exception))
        self.assertIn("sub=8", str(ctx.exception))
        with self.assertRaises(ValueError):
            bridge.inner_steps_latency_2x(5, 1)


class TestBridgeControls(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.dsp_dir, self.src_dir = _make_dsp_dir(self.root)

    def tearDown(self):
        self._td.cleanup()

    def test_bridge_controls_basic_and_backup_once(self):
        _write_dk_header(self.src_dir, "demo", ["P_TONE"], ["default"], [0.25])
        buf = io.StringIO()
        with redirect_stdout(buf):
            groups, nm = bridge.bridge_controls(str(self.src_dir), "demo")
        self.assertEqual(groups, ["P_TONE"])
        self.assertEqual(nm, {})

        params_txt = (self.src_dir / "Params.h").read_text(encoding="utf-8")
        block_txt = (self.src_dir / "Block.h").read_text(encoding="utf-8")
        self.assertIn("inline constexpr int kParamCount=4;", params_txt)
        self.assertIn('"Drive dB","Output dB","Mix","P_TONE"', params_txt)
        self.assertIn("kDefault[]={0,0,1,0.25f}", params_txt)
        self.assertIn("t.model.pot[0]=p[3];t.model.usePots=true;", block_txt)
        self.assertNotIn("t.model.config=", block_txt)

        bak_dir = self.src_dir / ".gmk_bak"
        bak_files = sorted(p.name for p in bak_dir.iterdir())
        self.assertEqual(len(bak_files), 2)

        # Re-running bridge_controls sees 'GMK dk bridge' banner and does not add duplicate backups
        with redirect_stdout(io.StringIO()):
            bridge.bridge_controls(str(self.src_dir), "demo")
        self.assertEqual(sorted(p.name for p in bak_dir.iterdir()), bak_files)

    def test_bridge_controls_trim_labels_multiconfig_and_names(self):
        _write_dk_header(self.src_dir, "comp", ["P_DRIVE", "P_OUT"], ["clean", "dirty"], [0.4, 0.7])
        with redirect_stdout(io.StringIO()):
            groups, nm = bridge.bridge_controls(
                str(self.src_dir), "comp", names="P_DRIVE=Input,P_OUT=MakeUp"
            )
        self.assertEqual(groups, ["P_DRIVE", "P_OUT"])
        self.assertEqual(nm, {"P_DRIVE": "Input", "P_OUT": "MakeUp"})

        params_txt = (self.src_dir / "Params.h").read_text(encoding="utf-8")
        block_txt = (self.src_dir / "Block.h").read_text(encoding="utf-8")
        self.assertIn("inline constexpr int kParamCount=6;", params_txt)
        self.assertIn('"Input Trim dB","Output Trim dB","Mix","Input","MakeUp","Mode"', params_txt)
        self.assertIn("kMax[]={12,12,1,1,1,1}", params_txt)
        self.assertIn("kConfigCount=2;", params_txt)
        self.assertIn('kConfigNames[]={"clean","dirty"}', params_txt)
        self.assertIn("t.model.config=int(p[5]+0.5f);", block_txt)

    def test_bridge_controls_invalid_names_exit(self):
        _write_dk_header(self.src_dir, "demo", ["P1"], ["default"], [0.5])
        with self.assertRaises(SystemExit) as ctx1:
            bridge.bridge_controls(str(self.src_dir), "demo", names="BAD_NO_EQ")
        self.assertIn("POT=label", str(ctx1.exception))

        with self.assertRaises(SystemExit) as ctx2:
            bridge.bridge_controls(str(self.src_dir), "demo", names="NO_SUCH=Vol")
        self.assertIn("no pot NO_SUCH", str(ctx2.exception))


class TestDkBridge(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.dsp_dir, self.src_dir = _make_dsp_dir(self.root)

    def tearDown(self):
        self._td.cleanup()

    def _base_opt(self, **overrides):
        opt = {"--outdir": str(self.dsp_dir), "--name": "unit"}
        opt.update(overrides)
        return opt

    def test_dk_bridge_validation_errors(self):
        # Missing --outdir
        with self.assertRaises(SystemExit) as c0:
            bridge.dk_bridge("net.cir", {})
        self.assertIn("--outdir", str(c0.exception))

        # Missing required headers in source/
        empty_dsp = self.root / "empty_dsp"
        (empty_dsp / "source").mkdir(parents=True)
        with self.assertRaises(SystemExit) as c1:
            bridge.dk_bridge("net.cir", {"--outdir": str(empty_dsp)})
        self.assertIn("Params.h", str(c1.exception))

        cases = [
            ({"--os": "3"}, "--os must be"),
            ({"--os": "4", "--os-max": "2"}, "--os-max"),
            ({"--temp": "hot"}, "--temp must be a number"),
            ({"--temp": "-300"}, "-273.15"),
            ({"--temp": "nan"}, "-273.15"),
            ({"--inner-steps": "abc"}, "integer 0..8"),
            ({"--inner-steps": "9"}, "0..8"),
            ({"--inner-steps": "2", "--table": "1"}, "cannot be combined with --table"),
            ({"--stereo-link": "N1", "--stereo-link-det": "rms"}, "peak or none"),
            ({"--os": "6", "--inner-steps": "2"}, "6x cannot be combined"),
            ({"--os": "6", "--stereo-link": "N1"}, "6x cannot be combined"),
            ({"--os-config": "c0=4", "--inner-steps": "2"}, "--os-config cannot be combined"),
            ({"--os-config": "c0=4", "--table": "1"}, "--os-config cannot be combined"),
            ({"--os-config": "c0=4", "--cut": "N1"}, "--os-config cannot be combined"),
            ({"--os-config": "c0=4", "--stereo-link": "N1"}, "--os-config cannot be combined"),
        ]
        for extra, expected_msg in cases:
            with self.assertRaises(SystemExit, msg=f"failed for {extra}") as ctx:
                bridge.dk_bridge("net.cir", self._base_opt(**extra))
            self.assertIn(expected_msg, str(ctx.exception))

        # Non-positive --vfs-in / --vfs-out (checked after emit/controls)
        with mock.patch.object(bridge, "dk_emit"), \
             mock.patch.object(bridge, "bridge_controls", return_value=([], {})), \
             self.assertRaises(SystemExit) as c_vfs:
            bridge.dk_bridge("net.cir", self._base_opt(**{"--vfs-in": "0"}))
        self.assertIn("--vfs-in/--vfs-out must be > 0", str(c_vfs.exception))

    def test_dk_bridge_default_emit_and_knob_report(self):
        buf = io.StringIO()
        with mock.patch.object(bridge, "dk_emit") as m_emit, \
             mock.patch.object(bridge, "bridge_controls", return_value=(["P1"], {"P1": "Gain"})) as m_ctl, \
             mock.patch.object(bridge, "knob_lines", return_value=["  P1 (Gain): 0 -> 0.5 -> 1"]) as m_knobs, \
             redirect_stdout(buf):
            bridge.dk_bridge("net.cir", self._base_opt())

        m_emit.assert_called_once()
        m_ctl.assert_called_once()
        m_knobs.assert_called_once()
        out = buf.getvalue()
        self.assertIn("P1 (Gain): 0 -> 0.5 -> 1", out)
        self.assertIn("no --os given = 8x", out)

        comp = (self.src_dir / "CompModel.h").read_text(encoding="utf-8")
        self.assertIn("#define GMK_DK_BRIDGE 1\n", comp)
        self.assertNotIn("GMK_DK_BRIDGE_SC", comp)
        self.assertIn("gmkdk::Model", comp)
        self.assertIn("kOs = 8, kOsMax = 8, kInnerSteps = 0", comp)

    def test_dk_bridge_inner_steps_and_stereo_link_modes(self):
        # InnerSteps + stereo-link peak + knob-report off
        with mock.patch.object(bridge, "dk_emit"), \
             mock.patch.object(bridge, "bridge_controls", return_value=(["P1"], {})), \
             mock.patch.object(bridge, "knob_lines") as m_knobs, \
             redirect_stdout(io.StringIO()):
            bridge.dk_bridge(
                "net.cir",
                self._base_opt(**{
                    "--os": "4",
                    "--inner-steps": "2",
                    "--stereo-link": "N_CTRL",
                    "--stereo-link-det": "peak",
                    "--knob-report": "off",
                }),
            )
        m_knobs.assert_not_called()
        comp_peak = (self.src_dir / "CompModel.h").read_text(encoding="utf-8")
        self.assertIn("#define GMK_DK_BRIDGE_SC 1", comp_peak)
        self.assertIn("gmkdk::InnerSteps", comp_peak)
        self.assertIn("ch[size_t(k)].steps = kInnerSteps;", comp_peak)
        self.assertIn("struct SidechainDetector", comp_peak)
        self.assertIn("m0.model.setEc(ec);", comp_peak)

        # stereo-link with det=none sets Ec to 0.0 without SidechainDetector
        with mock.patch.object(bridge, "dk_emit"), \
             mock.patch.object(bridge, "bridge_controls", return_value=([], {})), \
             redirect_stdout(io.StringIO()):
            bridge.dk_bridge(
                "net.cir",
                self._base_opt(**{
                    "--os": "4",
                    "--stereo-link": "N_CTRL",
                    "--stereo-link-det": "none",
                }),
            )
        comp_none = (self.src_dir / "CompModel.h").read_text(encoding="utf-8")
        self.assertIn("#define GMK_DK_BRIDGE_SC 1", comp_none)
        self.assertNotIn("struct SidechainDetector", comp_none)
        self.assertIn("m0.setEc(0.0);", comp_none)

    def test_dk_bridge_cut_os6_and_os_config_hooks(self):
        # --cut dispatches to dk_partition instead of dk_emit
        with mock.patch("gmk.dk.partition.dk_partition") as m_part, \
             mock.patch.object(bridge, "dk_emit") as m_emit, \
             mock.patch.object(bridge, "bridge_controls", return_value=([], {})), \
             redirect_stdout(io.StringIO()):
            bridge.dk_bridge("net.cir", self._base_opt(**{"--os": "4", "--cut": "N_MID"}))
        m_part.assert_called_once()
        m_emit.assert_not_called()

        # --os 6 invokes add_third; --os-config invokes parse_os_config + per_config
        with mock.patch.object(bridge, "dk_emit"), \
             mock.patch.object(bridge, "bridge_controls", return_value=([], {})), \
             mock.patch.object(bridge, "add_third", side_effect=lambda t: t + "//ADD_THIRD\n") as m_third, \
             redirect_stdout(io.StringIO()):
            bridge.dk_bridge("net.cir", self._base_opt(**{"--os": "6"}))
        m_third.assert_called_once()
        self.assertIn("//ADD_THIRD", (self.src_dir / "CompModel.h").read_text(encoding="utf-8"))

        with mock.patch.object(bridge, "dk_emit"), \
             mock.patch.object(bridge, "bridge_controls", return_value=([], {})), \
             mock.patch.object(bridge, "parse_os_config", return_value=[4, 8]) as m_parse, \
             mock.patch.object(bridge, "per_config", side_effect=lambda t, *_: t + "//PER_CFG\n") as m_per, \
             redirect_stdout(io.StringIO()):
            bridge.dk_bridge(
                "net.cir",
                self._base_opt(**{"--os": "4", "--config": "a=P1:0;b=P1:1", "--os-config": "a=4,b=8"}),
            )
        m_parse.assert_called_once()
        m_per.assert_called_once()
        self.assertIn("//PER_CFG", (self.src_dir / "CompModel.h").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
