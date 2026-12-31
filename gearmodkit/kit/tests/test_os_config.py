#!/usr/bin/env python3
"""Unit tests for gmk.dk.os_config (parse_os_config, per_config, add_third, THIRD).

Offline-safe, deterministic, stdlib-only (no g++ or subprocesses required).
Usage: test_os_config.py [gmk.py]
"""
import math
import os
import re
import sys
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT, "tools"))

from gmk.dk import os_config as oc


def _plain_header(ns="fz", os_label="8x"):
    """Minimal synthetic CompModel.h matching every anchor in per_config and add_third."""
    return (
        f"// this adapter solves the circuit at {os_label} a 44.1/48 kHz host (--os)\n"
        "struct CompModel {\n"
        "    static constexpr int latencyOf(int s) noexcept { return s == 1 ? 0 : (s == 2 ? 14 : 20); }\n"
        "    static constexpr int subAtFor(double osRate, int targetOs) noexcept { int s = 1; return s; }\n"
        "    static constexpr bool onceAtFor(double osRate, int targetOs) noexcept { return osRate > 1.1 * 96000.0; }\n"
        "    static constexpr int kLatencyOs = (kSubMax == 1) ? 16 : latencyOfInner(kSubMax, kInnerSteps);\n"
        "    static constexpr int kLatencyAt = (sub == 1) ? 16 : latencyOfInner(sub, kInnerSteps);\n"
        "    static constexpr int pickOs(int os) noexcept { return (os >= 8 && kOsMax >= 8) ? 8 : (os >= 4 ? 4 : 2); }\n"
        "    struct Stage {\n"
        "        HalfBand up1{vdl::kBE}, down1{vdl::kBE}, down2{vdl::kBE};\n"
        "        void reset() noexcept {\n"
        "            up1.reset();\n"
        "            down1.reset(); down2.reset();\n"
        "        }\n"
        "    };\n"
        "    int osMode_ = kOs, sub = kSub, phase = 0;\n"
        "    std::array<Stage, 2> st_;\n"
        "    void prepare(double osRate) {\n"
        "        sub = subAtFor(osRate, osMode_); once = sub == 1 && onceAtFor(osRate, osMode_); phase = 0;\n"
        "        rate = once ? 0.5 * osRate : osRate;                       // frames solved per second\n"
        f"        for (int k = 0; k < 3; ++k) dk_[0][k].prepare(*{ns}::configs[k], rate * sub, 0.25 * rate * sub, 0.25 * rate * sub);\n"
        "    }\n"
        "    void reset() {\n"
        "        for (auto& s : st_) s.reset();\n"
        "        for (auto& s : st_) s.reset();\n"
        "    }\n"
        "    void enterA() {\n"
        "            for (auto& ch : dk_) enterConfig(ch[size_t(cfg_)]);\n"
        "            fade_ = 0.0;\n"
        "    }\n"
        "    void enterB() {\n"
        "                for (auto& ch : dk_) enterConfig(ch[size_t(cfg_)]);\n"
        "                fade_ = 0.0;\n"
        "    }\n"
        "    void processFrame(const float* input, const float* sc, float* output, int channels) noexcept {\n"
        "            if (sub == 4) { float a, b; s.up1.process(x, a, b); }\n"
        "            if (sub == 4) {\n"
        "                y = s.down1.process(d[0], d[1]);\n"
        "            }\n"
        "        if (fading) {\n"
        "            fade_ = std::min(1.0, fade_ + fadeStep_);\n"
        "        }\n"
        "    }\n"
        "    void applyPots() noexcept {}\n"
        "};\n"
    )


class TestParseOsConfig(unittest.TestCase):
    def test_partial_overrides_and_defaults(self):
        got = oc.parse_os_config("B=2,C=4", "A=SW1=HI;B=SW1=LO;C=SW1=MID", 8)
        self.assertEqual(got, [8, 2, 4])

    def test_whitespace_and_empty_semicolon_segments(self):
        got = oc.parse_os_config("  B = 2 , C = 6  ", "; A = SW1=HI ; B = SW1=LO ; C = SW1=MID ; ", 8)
        self.assertEqual(got, [8, 2, 6])

    def test_allowed_config_name_punctuation(self):
        cfgs = "pos.1_a+b-2=SW1=HI;MAIN=SW1=LO"
        self.assertEqual(oc.parse_os_config("pos.1_a+b-2=4", cfgs, 8), [4, 8])

    def test_all_allowed_factors_and_min_os(self):
        cfgs = "A=SW=0;B=SW=1;C=SW=2;D=SW=3"
        self.assertEqual(oc.parse_os_config("A=2,B=4,C=6,D=8", cfgs, 8), [2, 4, 6, 8])
        self.assertEqual(oc.parse_os_config("A=2", "A=SW=0", 2), [2])
        self.assertEqual(oc.parse_os_config("B=4", "A=SW=0;B=SW=1", 6), [6, 4])

    def test_rejects_invalid_config_name_chars(self):
        for bad_name in ("bad name", "a/b", "a:b", "a$b", "a,b"):
            with self.subTest(bad_name=bad_name):
                with self.assertRaises(SystemExit) as ctx:
                    oc.parse_os_config("B=2", f"{bad_name}=SW=0;B=SW=1", 8)
                msg = str(ctx.exception)
                self.assertIn("FAIL dk bridge --os-config: config name", msg)
                self.assertIn(repr(bad_name), msg)

    def test_rejects_unknown_config_or_missing_equals_in_cfgs(self):
        with self.assertRaises(SystemExit) as ctx:
            oc.parse_os_config("X=2", "A=SW=0;B=SW=1", 8)
        self.assertIn("'X' is no config of the product (A, B)", str(ctx.exception))

        with self.assertRaises(SystemExit) as ctx:
            oc.parse_os_config("A=2", "A;B", 8)
        self.assertIn("is no config of the product", str(ctx.exception))

        with self.assertRaises(SystemExit) as ctx:
            oc.parse_os_config("A=2", "", 8)
        self.assertIn("it has none", str(ctx.exception))

    def test_rejects_empty_text_or_missing_equals_in_entry(self):
        for text, expected in (
            ("", "is no config of the product"),
            ("B,A=2", "must be 2, 4, 6 or 8"),
            ("B", "must be 2, 4, 6 or 8"),
            ("B=2,", "is no config of the product"),
        ):
            with self.subTest(text=text):
                with self.assertRaises(SystemExit) as ctx:
                    oc.parse_os_config(text, "A=SW=0;B=SW=1", 8)
                self.assertIn(expected, str(ctx.exception))

    def test_rejects_duplicate_config_key(self):
        for text in ("B=2,B=4", "B=2, B=2"):
            with self.subTest(text=text):
                with self.assertRaises(SystemExit) as ctx:
                    oc.parse_os_config(text, "A=SW=0;B=SW=1", 8)
                self.assertIn("B is given twice", str(ctx.exception))

    def test_rejects_invalid_factor_values(self):
        for bad_v in ("0", "1", "3", "5", "7", "16", "-2", "two", "", "2.0"):
            with self.subTest(bad_v=bad_v):
                with self.assertRaises(SystemExit) as ctx:
                    oc.parse_os_config(f"B={bad_v}", "A=SW=0;B=SW=1", 8)
                self.assertIn("must be 2, 4, 6 or 8", str(ctx.exception))

    def test_rejects_factor_above_os_f_including_zero_os(self):
        with self.assertRaises(SystemExit) as ctx:
            oc.parse_os_config("B=8", "A=SW=0;B=SW=1", 4)
        self.assertIn("above --os 4", str(ctx.exception))

        with self.assertRaises(SystemExit) as ctx:
            oc.parse_os_config("B=2", "A=SW=0;B=SW=1", 0)
        self.assertIn("above --os 0", str(ctx.exception))

    def test_rejects_when_no_config_remains_at_os_f(self):
        with self.assertRaises(SystemExit) as ctx:
            oc.parse_os_config("A=2,B=4,C=2", "A=SW=0;B=SW=1;C=SW=2", 8)
        msg = str(ctx.exception)
        self.assertIn("no config is left at --os 8", msg)
        self.assertIn("use --os 4", msg)
        self.assertIn("--os-max 8 for the same latency", msg)


class TestPerConfig(unittest.TestCase):
    def test_transforms_all_anchors_and_preserves_namespace(self):
        src = _plain_header(ns="my_ns", os_label="8x")
        out = oc.per_config(src, "my_ns", [8, 2, 4], ["ALL", "RATIO4", "RATIO8"])

        self.assertIn("static constexpr std::array<int, 3> kOsCfg{{8, 2, 4}};      // ALL, RATIO4, RATIO8", out)
        self.assertIn("std::array<int, 3> subCfg_{};", out)
        self.assertIn("std::array<bool, 3> onceCfg_{};", out)
        self.assertIn("std::array<double, 3> solveRate_{};", out)
        self.assertIn("int osOf(int k) const noexcept", out)
        self.assertIn("std::array<std::array<Stage, 2>, 2> lanes_; int lane_ = 0, warm_ = 0;", out)
        self.assertNotIn("std::array<Stage, 2> st_;", out)
        self.assertIn("for (int k = 0; k < 3; ++k) {", out)
        self.assertIn(".prepare(*my_ns::configs[k], solveRate_[size_t(k)],", out)
        self.assertEqual(out.count("0.25 * solveRate_[size_t(k)]"), 2)
        self.assertNotIn("0.25 * rate * sub", out)
        self.assertEqual(out.count("for (auto& l : lanes_) for (auto& s : l) s.reset();"), 2)
        self.assertNotIn("for (auto& s : st_) s.reset();", out)
        self.assertEqual(out.count("nextLane();"), 2)
        self.assertIn("void nextLane() noexcept { lane_ ^= 1; warm_ = 2 * kLatencyOs;", out)
        self.assertIn("if (warm_ > 0) --warm_; else fade_ = std::min(1.0, fade_ + fadeStep_);", out)
        self.assertIn("bool lane(int l, int k, const float* input, int n, double* y) noexcept", out)
        self.assertIn("this adapter solves each config at its own factor (kOsCfg, --os / --os-config) of a 44.1/48 kHz host", out)
        self.assertNotIn("at 8x a 44.1/48 kHz host", out)
        self.assertNotIn("if (sub == 4)", out)

    def test_single_config_and_alternate_os_comment(self):
        out = oc.per_config(_plain_header(os_label="16x"), "fz", [6], ["ONLY"])
        self.assertIn("static constexpr std::array<int, 1> kOsCfg{{6}};      // ONLY", out)
        self.assertIn("for (int k = 0; k < 1; ++k) {", out)
        self.assertNotIn("16x a 44.1/48 kHz host", out)

    def test_missing_or_duplicate_anchor_raises_assertion_error(self):
        src = _plain_header()
        with self.assertRaises(AssertionError):
            oc.per_config(src.replace("std::array<Stage, 2> st_;\n", ""), "fz", [8, 2, 4], ["A", "B", "C"])

        dup = src.replace(
            "    std::array<Stage, 2> st_;\n",
            "    std::array<Stage, 2> st_;\n    std::array<Stage, 2> st_;\n",
        )
        with self.assertRaises(AssertionError):
            oc.per_config(dup, "fz", [8, 2, 4], ["A", "B", "C"])

        with self.assertRaises(AssertionError):
            oc.per_config(src.replace("8x a 44.1/48", "unknown"), "fz", [8, 2, 4], ["A", "B", "C"])

    def test_missing_process_frame_boundary_raises_value_error(self):
        broken = _plain_header().replace("        if (fading) {\n", "        if (false) {\n")
        with self.assertRaises(ValueError):
            oc.per_config(broken, "fz", [8, 2, 4], ["A", "B", "C"])


class TestThirdBandAndAddThird(unittest.TestCase):
    def test_third_filter_constants_and_unity_dc_gain(self):
        self.assertIn("struct ThirdBand {", oc.THIRD)
        self.assertIn("kN = 31, kIn = 11;", oc.THIRD)
        m = re.search(r"kHalf\[16\]\s*=\s*\{([^}]+)\}", oc.THIRD)
        self.assertIsNotNone(m)
        taps = [float(x.strip().rstrip("f")) for x in m.group(1).split(",")]
        self.assertEqual(len(taps), 16)
        self.assertTrue(all(math.isfinite(t) for t in taps))
        # Symmetric 31-tap FIR: kHalf[0..14] appear twice, center tap kHalf[15] appears once.
        dc_gain = 2.0 * sum(taps[:15]) + taps[15]
        self.assertAlmostEqual(dc_gain, 1.0, places=5)
        for token in ("void reset()", "void up(", "float down(", "void push("):
            self.assertIn(token, oc.THIRD)

    def test_add_third_plain_header_branch(self):
        out = oc.add_third(_plain_header())
        self.assertLess(out.index("struct ThirdBand {"), out.index("struct CompModel {\n"))
        self.assertIn("return s == 1 ? 0 : (s == 2 ? 14 : (s == 3 ? 10 : 20)); }", out)
        self.assertIn("if (targetOs == 6) return osRate > 2.2 * 96000.0 ? 1 : 3; int s = ", out)
        self.assertIn("if (targetOs == 6) return osRate > 1.1 * 96000.0 && osRate <= 2.2 * 96000.0;", out)
        self.assertIn("kSubMax == 1) ? 16 : kSubMax == 3 ? 20 : latencyOfInner(", out)
        self.assertIn("(os >= 8 && kOsMax >= 8) ? 8 : (os >= 6 && kOsMax >= 6) ? 6 : (", out)
        self.assertIn("ThirdBand third;", out)
        self.assertIn("down1.reset(); down2.reset(); third.reset();", out)
        # Plain branch specifics
        self.assertIn("once = (sub == 1 || sub == 3) && onceAtFor(", out)
        self.assertIn("if (sub == 3) s.third.up(x, u[c]);", out)
        self.assertIn("if (sub == 3) y = s.third.down(v[c]);", out)
        self.assertIn("? 16 : latencyOfInner(sub, kInnerSteps) * (once ? 2 : 1);", out)
        self.assertNotIn("subCfg_[i]", out)

    def test_add_third_composed_with_per_config_branch(self):
        mixed = oc.per_config(_plain_header(), "fz", [8, 6, 2], ["A", "B", "C"])
        out = oc.add_third(mixed)
        self.assertLess(out.index("struct ThirdBand {"), out.index("struct CompModel {\n"))
        self.assertIn("ThirdBand third;", out)
        self.assertIn("down1.reset(); down2.reset(); third.reset();", out)
        # Per-config branch specifics
        self.assertIn("(subCfg_[i] == 1 || subCfg_[i] == 3) && onceAtFor(", out)
        self.assertIn("if (s1 == 3) s.third.up(x, u[c]);", out)
        self.assertIn("if (s1 == 3) o = s.third.down(d);\n            if (s1 == 2 || s1 == 4) for (", out)
        self.assertIn("(kLatencyOs - latencyOf(s1) * (on ? 2 : 1))", out)
        self.assertNotIn("if (s1 >= 2) for (", out)
        self.assertNotIn("if (sub == 3) s.third.up", out)

    def test_add_third_not_idempotent_and_rejects_missing_anchor(self):
        once = oc.add_third(_plain_header())
        with self.assertRaises(AssertionError):
            oc.add_third(once)

        with self.assertRaises(AssertionError):
            oc.add_third(_plain_header().replace("down1.reset(); down2.reset();\n", ""))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
