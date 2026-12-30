"""Regression tests ensuring no bare open()/io.open() file handles remain unclosed."""

import ast
import gc
from pathlib import Path
import sys
import tempfile
import unittest
import warnings

KIT_DIR = Path(__file__).resolve().parents[1]
RD_DIR = KIT_DIR.parent / "rd"
TOOLS_DIR = KIT_DIR / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

TARGET_FILES = (
    TOOLS_DIR / "gmk" / "spice.py",
    TOOLS_DIR / "dk_engine.py",
    TOOLS_DIR / "gmk" / "audit.py",
    TOOLS_DIR / "fit_curve.py",
    TOOLS_DIR / "gmk" / "core.py",
    TOOLS_DIR / "gmk" / "gate" / "approvals.py",
    TOOLS_DIR / "gmk" / "ac.py",
    TOOLS_DIR / "gmk" / "admin.py",
    TOOLS_DIR / "gmk" / "inputs.py",
    TOOLS_DIR / "gmk" / "study.py",
    TOOLS_DIR / "gmk" / "tablegen.py",
    TOOLS_DIR / "gmk" / "ear.py",
    TOOLS_DIR / "gmk" / "gate" / "commands.py",
    TOOLS_DIR / "gmk" / "anchor.py",
)


def _find_bare_opens(path: Path) -> list[tuple[int, str]]:
    """Return (lineno, call_name) for open()/io.open() calls not managed by a with statement."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    managed_calls: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                if isinstance(item.context_expr, ast.Call):
                    managed_calls.add(id(item.context_expr))

    bare: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name) and node.func.id == "open":
            name = "open"
        elif (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "open"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "io"
        ):
            name = "io.open"
        else:
            continue
        if id(node) not in managed_calls:
            bare.append((node.lineno, name))
    return sorted(bare)


# Shrink-only ratchet baseline captured on 9caa6d9029dad1987f7bf50da6958bbd31738948.
# Files NOT listed here must have strictly 0 bare open()/io.open() calls.
# Files listed here may only stay at or decrease below their recorded cap.
_LEGACY_BARE_OPEN_CAPS: dict[str, int] = {
    "gearmodkit/kit/tests/s1_ready.py": 1,
    "gearmodkit/kit/tests/spec/test_trust_attacks.py": 25,
    "gearmodkit/kit/tests/test_anchor.py": 46,
    "gearmodkit/kit/tests/test_anchor_signal_path.py": 12,
    "gearmodkit/kit/tests/test_anchor_specs.py": 5,
    "gearmodkit/kit/tests/test_angle_bracket_evidence.py": 3,
    "gearmodkit/kit/tests/test_audit4b_config.py": 3,
    "gearmodkit/kit/tests/test_audit4b_pot_probe.py": 2,
    "gearmodkit/kit/tests/test_audit_band.py": 1,
    "gearmodkit/kit/tests/test_audit_fixes.py": 25,
    "gearmodkit/kit/tests/test_audit_indeterminate.py": 2,
    "gearmodkit/kit/tests/test_audit_pot.py": 1,
    "gearmodkit/kit/tests/test_bjt_be_breakdown.py": 7,
    "gearmodkit/kit/tests/test_bjt_be_warn.py": 3,
    "gearmodkit/kit/tests/test_blind_audit_holes.py": 1,
    "gearmodkit/kit/tests/test_bom_parse.py": 7,
    "gearmodkit/kit/tests/test_bridge_gate.py": 10,
    "gearmodkit/kit/tests/test_bridge_pot_default.py": 2,
    "gearmodkit/kit/tests/test_bridge_rates.py": 5,
    "gearmodkit/kit/tests/test_card_12at7.py": 1,
    "gearmodkit/kit/tests/test_card_12ax7.py": 3,
    "gearmodkit/kit/tests/test_card_opamp_slew.py": 3,
    "gearmodkit/kit/tests/test_card_opamps.py": 5,
    "gearmodkit/kit/tests/test_card_vtl5c3.py": 4,
    "gearmodkit/kit/tests/test_card_z5v1.py": 3,
    "gearmodkit/kit/tests/test_chain_stage_ydc.py": 1,
    "gearmodkit/kit/tests/test_cli_bad_input.py": 4,
    "gearmodkit/kit/tests/test_coverage_matrix.py": 7,
    "gearmodkit/kit/tests/test_curve_check_root.py": 5,
    "gearmodkit/kit/tests/test_cut_loading_check.py": 1,
    "gearmodkit/kit/tests/test_d1_verify_cpp_shipped.py": 32,
    "gearmodkit/kit/tests/test_d2_manifest_copies.py": 1,
    "gearmodkit/kit/tests/test_d5_audit4b_product_path.py": 14,
    "gearmodkit/kit/tests/test_direct_coupled.py": 3,
    "gearmodkit/kit/tests/test_dk_newton_zener.py": 3,
    "gearmodkit/kit/tests/test_dk_op_nodes.py": 2,
    "gearmodkit/kit/tests/test_dk_parallel_symmetry.py": 18,
    "gearmodkit/kit/tests/test_dk_partition_table_pots.py": 2,
    "gearmodkit/kit/tests/test_dk_regen.py": 5,
    "gearmodkit/kit/tests/test_dk_rt_safety.py": 6,
    "gearmodkit/kit/tests/test_dk_table.py": 5,
    "gearmodkit/kit/tests/test_doctor_env.py": 5,
    "gearmodkit/kit/tests/test_dsp_stamp.py": 41,
    "gearmodkit/kit/tests/test_exam_rows.py": 3,
    "gearmodkit/kit/tests/test_f1_friction.py": 4,
    "gearmodkit/kit/tests/test_fence_parity.py": 2,
    "gearmodkit/kit/tests/test_fit_curve_v2.py": 3,
    "gearmodkit/kit/tests/test_fit_xfmr_fr.py": 5,
    "gearmodkit/kit/tests/test_fit_xfmr_spec.py": 1,
    "gearmodkit/kit/tests/test_freeze.py": 33,
    "gearmodkit/kit/tests/test_freeze_accept_rc.py": 1,
    "gearmodkit/kit/tests/test_friction_gates.py": 3,
    "gearmodkit/kit/tests/test_gate_integrity.py": 11,
    "gearmodkit/kit/tests/test_gmk_run.py": 1,
    "gearmodkit/kit/tests/test_help_flags.py": 1,
    "gearmodkit/kit/tests/test_hph_validator.py": 15,
    "gearmodkit/kit/tests/test_inner_steps.py": 4,
    "gearmodkit/kit/tests/test_kit_hardening_task2.py": 5,
    "gearmodkit/kit/tests/test_linear_card_pole.py": 4,
    "gearmodkit/kit/tests/test_lu_reuse.py": 4,
    "gearmodkit/kit/tests/test_m2_audit4b_env.py": 9,
    "gearmodkit/kit/tests/test_m2_block_table.py": 3,
    "gearmodkit/kit/tests/test_m2_curve_pentode.py": 10,
    "gearmodkit/kit/tests/test_m2_ospick_partition.py": 9,
    "gearmodkit/kit/tests/test_m3a_dk_bridge.py": 16,
    "gearmodkit/kit/tests/test_m3a_models_fit.py": 2,
    "gearmodkit/kit/tests/test_m3b_arsenal_digitize.py": 2,
    "gearmodkit/kit/tests/test_m3b_batroc_gmk.py": 4,
    "gearmodkit/kit/tests/test_n3_cli_help.py": 2,
    "gearmodkit/kit/tests/test_n5_gate_hardening.py": 3,
    "gearmodkit/kit/tests/test_n7_oracle_os.py": 1,
    "gearmodkit/kit/tests/test_newton_stuck_part.py": 3,
    "gearmodkit/kit/tests/test_opamp_card_pole.py": 3,
    "gearmodkit/kit/tests/test_opamp_recovery.py": 2,
    "gearmodkit/kit/tests/test_opamp_slew.py": 6,
    "gearmodkit/kit/tests/test_opamp_step_limit.py": 1,
    "gearmodkit/kit/tests/test_ospick_config.py": 2,
    "gearmodkit/kit/tests/test_ospick_rules.py": 2,
    "gearmodkit/kit/tests/test_partition_hung_branch.py": 6,
    "gearmodkit/kit/tests/test_partition_loaded_cut.py": 1,
    "gearmodkit/kit/tests/test_pdf_curve.py": 4,
    "gearmodkit/kit/tests/test_phase2_hil_partition.py": 8,
    "gearmodkit/kit/tests/test_pr_b_fixes.py": 5,
    "gearmodkit/kit/tests/test_probe_isolation.py": 1,
    "gearmodkit/kit/tests/test_prune_signal_dead.py": 3,
    "gearmodkit/kit/tests/test_read2.py": 18,
    "gearmodkit/kit/tests/test_refusals.py": 6,
    "gearmodkit/kit/tests/test_reg_adj.py": 3,
    "gearmodkit/kit/tests/test_release_attacks.py": 73,
    "gearmodkit/kit/tests/test_release_verdict.py": 1,
    "gearmodkit/kit/tests/test_rt_mode_converges.py": 2,
    "gearmodkit/kit/tests/test_s0_s1_hardening.py": 1,
    "gearmodkit/kit/tests/test_s1_check.py": 17,
    "gearmodkit/kit/tests/test_s1_evidence.py": 2,
    "gearmodkit/kit/tests/test_schematic_gate.py": 6,
    "gearmodkit/kit/tests/test_slim_portable.py": 7,
    "gearmodkit/kit/tests/test_sources_browser.py": 8,
    "gearmodkit/kit/tests/test_sources_connector.py": 9,
    "gearmodkit/kit/tests/test_sources_fetch.py": 20,
    "gearmodkit/kit/tests/test_sources_ledger.py": 3,
    "gearmodkit/kit/tests/test_sources_plan.py": 13,
    "gearmodkit/kit/tests/test_stage_hooks.py": 19,
    "gearmodkit/kit/tests/test_study_telemetry.py": 4,
    "gearmodkit/kit/tests/test_table_live_pots.py": 6,
    "gearmodkit/kit/tests/test_table_vin_per_stage.py": 4,
    "gearmodkit/kit/tests/test_tools_lookup.py": 2,
    "gearmodkit/kit/tests/test_tube_eval_il.py": 1,
    "gearmodkit/kit/tests/test_tube_grid.py": 8,
    "gearmodkit/kit/tests/test_tube_grid_current.py": 11,
    "gearmodkit/kit/tests/test_v0153.py": 23,
    "gearmodkit/kit/tests/test_vdl_base_resolve.py": 1,
    "gearmodkit/kit/tests/test_verify_cpp_gate_header.py": 6,
    "gearmodkit/kit/tests/test_verify_cpp_multifreq.py": 3,
    "gearmodkit/kit/tests/test_verify_cpp_partitioned.py": 8,
    "gearmodkit/kit/tests/test_w8_v4_fixes.py": 4,
    "gearmodkit/kit/tests/test_win_encoding.py": 1,
    "gearmodkit/kit/tests/test_win_utf16_evidence.py": 2,
    "gearmodkit/kit/tests/test_zener_forward_leak.py": 2,
    "gearmodkit/kit/tests/test_zener_knee.py": 4,
    "gearmodkit/kit/tools/audit_netlist.py": 1,
    "gearmodkit/kit/tools/check_sync.py": 7,
    "gearmodkit/kit/tools/extra/audit_mutate.py": 23,
    "gearmodkit/kit/tools/extra/bridge_suite.py": 1,
    "gearmodkit/kit/tools/extra/hph_check.py": 1,
    "gearmodkit/kit/tools/extra/s1_check.py": 7,
    "gearmodkit/kit/tools/gmk/dk/bridge.py": 4,
    "gearmodkit/kit/tools/gmk/dk/cli.py": 9,
    "gearmodkit/kit/tools/gmk/dk/emit.py": 2,
    "gearmodkit/kit/tools/gmk/dk/partition.py": 8,
    "gearmodkit/kit/tools/gmk/dk/regen.py": 5,
    "gearmodkit/kit/tools/gmk/dk/xfmr_spec.py": 3,
    "gearmodkit/kit/tools/gmk/selftest.py": 225,
    "gearmodkit/kit/tools/gmk/sources.py": 44,
}


def _check_bare_open_ratchet(
    root_dir: Path, caps: dict[str, int], key_prefix: str
) -> list[str]:
    """Scan all .py files under root_dir and return ratchet violations."""
    violations: list[str] = []
    for path in sorted(root_dir.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        hits = _find_bare_opens(path)
        if not hits:
            continue
        key = f"{key_prefix}{path.relative_to(root_dir).as_posix()}"
        cap = caps.get(key, 0)
        if len(hits) > cap:
            if key in caps:
                violations.append(
                    f"{key}: {len(hits)} bare open() call(s) exceeds legacy cap {cap}: {hits}"
                )
            else:
                violations.append(
                    f"{key}: {len(hits)} bare open() call(s) (not in legacy caps, cap 0): {hits}"
                )
    return violations


class TestNoUnclosedFiles(unittest.TestCase):
    def test_no_bare_open_calls_in_spice(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "spice.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/spice.py: {hits}")

    def test_no_bare_open_calls_in_dk_engine(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "dk_engine.py")
        self.assertEqual(hits, [], f"Bare open() calls in dk_engine.py: {hits}")

    def test_no_bare_open_calls_in_audit(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "audit.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/audit.py: {hits}")

    def test_no_bare_open_calls_in_fit_curve(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "fit_curve.py")
        self.assertEqual(hits, [], f"Bare open() calls in fit_curve.py: {hits}")

    def test_no_bare_open_calls_in_core(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "core.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/core.py: {hits}")

    def test_no_bare_open_calls_in_gate_approvals(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "gate" / "approvals.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/gate/approvals.py: {hits}")

    def test_no_bare_open_calls_in_ac(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "ac.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/ac.py: {hits}")

    def test_no_bare_open_calls_in_admin(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "admin.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/admin.py: {hits}")

    def test_no_bare_open_calls_in_inputs(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "inputs.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/inputs.py: {hits}")

    def test_no_bare_open_calls_in_study(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "study.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/study.py: {hits}")

    def test_no_bare_open_calls_in_tablegen(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "tablegen.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/tablegen.py: {hits}")

    def test_no_bare_open_calls_in_ear(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "ear.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/ear.py: {hits}")

    def test_no_bare_open_calls_in_gate_commands(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "gate" / "commands.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/gate/commands.py: {hits}")

    def test_no_bare_open_calls_in_anchor(self) -> None:
        hits = _find_bare_opens(TOOLS_DIR / "gmk" / "anchor.py")
        self.assertEqual(hits, [], f"Bare open() calls in gmk/anchor.py: {hits}")

    def test_runtime_read_helpers_emit_no_resource_warning(self) -> None:
        import dk_engine
        from gmk import anchor, audit, core, ear, inputs, spice, study
        from gmk.gate import commands as gate_commands

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            sync_map = root / "sync_map.tsv"
            sync_map.write_text("# header\nVCC\t-\tdatasheet\tVERIFIED\t15\n", encoding="utf-8")

            lib = root / "models.lib"
            lib.write_text(
                "* gmk: VERIFIED src=test\n"
                ".model D1 D (IS=1e-14 N=1)\n"
                ".subckt OPA1 INP INN OUT\n"
                "R1 INP INN 1e6\n"
                ".ends\n",
                encoding="utf-8",
            )

            curve_csv = root / "curve.csv"
            curve_csv.write_text(
                "# src=ds1 page=3 method=table\n"
                "va_v,ia_ma\n100,1.0\n",
                encoding="utf-8",
            )

            fr_csv = root / "fr.csv"
            fr_csv.write_text("f_hz,db,deg\n1000,0.0,0.0\n2000,-0.5,-1.0\n", encoding="utf-8")

            sweep_csv = root / "sweep.csv"
            sweep_csv.write_text("in_dbu,gain_db,thd_pct\n0.0,0.0,0.01\n", encoding="utf-8")

            case_md = root / "CASE_STUDY.md"
            case_md.write_text("# Case Study\n## Scope\nTest\n", encoding="utf-8")

            trace_dir = root / "evidence"
            trace_dir.mkdir()
            (trace_dir / "telemetry.jsonl").write_text('{"event":"ok"}\n', encoding="utf-8")

            dsp_src = root / "source"
            dsp_src.mkdir()
            (dsp_src / "CompModel.h").write_text(
                "constexpr double kVfsIn = 2.0, kVfsOut = 0.5;\n",
                encoding="utf-8",
            )
            (dsp_src / "Params.h").write_text(
                '// GMK dk bridge\n'
                'static const char* kId[]={"gain"};\n'
                'static const char* kConfigNames[]={"default"};\n',
                encoding="utf-8",
            )
            (dsp_src / "stage_dk.h").write_text(
                "// gmk dk circuit | rs 100 | load 10k\n",
                encoding="utf-8",
            )

            targets_tsv = root / "targets.tsv"
            targets_tsv.write_text(
                "# id\tmetric\trole\tcond\tin_dbu\ttarget\ttol\tsrc_id\tgrade\tnote\n"
                "T1\tfr_db\tholdout\tf=1000\t-\t0.0\t0.5\tS1\tap_bench\ttest\n",
                encoding="utf-8",
            )

            (root / "CMakeLists.txt").write_text(
                "juce_add_plugin(TestPlugin)\n",
                encoding="utf-8",
            )
            (trace_dir / "pluginval.txt").write_text(
                "strictness level: 10\nSUCCESS\n",
                encoding="utf-8",
            )

            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", ResourceWarning)

                fx, st = spice.fixtures([str(sync_map)])
                self.assertEqual(fx.get("VCC"), 15.0)
                self.assertEqual(st.get("VCC"), "VERIFIED")

                mods, subs = spice.subckts(str(lib))
                self.assertIn("D1", mods)
                self.assertIn("OPA1", subs)

                tags = spice.lib_tags(str(lib))
                self.assertIn("D1", tags)

                cards = dk_engine.parse_models(str(lib))
                self.assertIn("D1", cards)

                self.assertIn("D1", core.lib_cards(str(lib)))
                self.assertEqual(core.csv_method(str(curve_csv)), "table")

                inputs.check_map(str(sync_map))

                f, db, ph = ear.read_fr(str(fr_csv))
                self.assertEqual(f, [1000.0, 2000.0])
                sw = ear.read_sweep(str(sweep_csv))
                self.assertIn(0.0, sw)

                cs = study.inspect_case_study(str(root))
                self.assertTrue(cs["exists"])
                ev = study.read_telemetry(str(root))
                self.assertEqual(len(ev), 1)

                self.assertIsNone(
                    audit.dk_circuit_mismatch(str(root), {"--rs": "100", "--load": "10k"})
                )
                self.assertEqual(audit.bridge_vfs(str(root)), (2.0, 0.5))
                self.assertEqual(audit.product_controls(str(root)), (["gain"], ["default"]))

                t_rows, t_errs = anchor.parse_targets(str(targets_tsv), str(root))
                self.assertEqual(t_errs, [])
                self.assertEqual(len(t_rows), 1)

                pv_errs = gate_commands._plugin_pluginval_errs(str(root))
                self.assertIsInstance(pv_errs, list)

                gc.collect()

            rw = [w for w in caught if issubclass(w.category, ResourceWarning)]
            self.assertEqual(
                rw,
                [],
                f"Unexpected ResourceWarning(s): {[str(w.message) for w in rw]}",
            )


    def test_bare_open_ratchet_in_kit(self) -> None:
        violations = _check_bare_open_ratchet(
            KIT_DIR, _LEGACY_BARE_OPEN_CAPS, "gearmodkit/kit/"
        )
        self.assertEqual(
            violations,
            [],
            "Bare open()/io.open() ratchet violation(s) in gearmodkit/kit/:\n"
            + "\n".join(violations),
        )

    def test_no_bare_open_in_rd(self) -> None:
        if not RD_DIR.is_dir():
            self.skipTest("gearmodkit/rd directory not present (slim package)")
        violations = _check_bare_open_ratchet(RD_DIR, {}, "gearmodkit/rd/")
        self.assertEqual(
            violations,
            [],
            "Bare open()/io.open() violation(s) in gearmodkit/rd/:\n"
            + "\n".join(violations),
        )

    def test_ratchet_catches_new_bare_open_in_clean_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "new_mod.py").write_text(
                "def f(p):\n    return open(p).read()\n",
                encoding="utf-8",
            )
            violations = _check_bare_open_ratchet(root, {}, "gearmodkit/kit/")
            self.assertEqual(len(violations), 1)
            self.assertIn("new_mod.py", violations[0])
            self.assertIn("cap 0", violations[0])

    def test_ratchet_catches_exceeding_legacy_cap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "legacy.py").write_text(
                "a = open('1')\nb = open('2')\n",
                encoding="utf-8",
            )
            # count <= cap passes
            self.assertEqual(
                _check_bare_open_ratchet(
                    root, {"gearmodkit/kit/legacy.py": 2}, "gearmodkit/kit/"
                ),
                [],
            )
            # count > cap fails
            violations = _check_bare_open_ratchet(
                root, {"gearmodkit/kit/legacy.py": 1}, "gearmodkit/kit/"
            )
            self.assertEqual(len(violations), 1)
            self.assertIn("exceeds legacy cap 1", violations[0])

    def test_ratchet_catches_bare_io_open(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "io_mod.py").write_text(
                "import io\ndef f(p):\n    return io.open(p).read()\n",
                encoding="utf-8",
            )
            violations = _check_bare_open_ratchet(root, {}, "gearmodkit/rd/")
            self.assertEqual(len(violations), 1)
            self.assertIn("io.open", violations[0])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
