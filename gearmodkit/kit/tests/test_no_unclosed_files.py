"""Regression tests ensuring no bare open()/io.open() file handles remain unclosed."""

import ast
import gc
from pathlib import Path
import sys
import tempfile
import unittest
import warnings

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

TARGET_FILES = (
    TOOLS_DIR / "gmk" / "spice.py",
    TOOLS_DIR / "dk_engine.py",
    TOOLS_DIR / "gmk" / "audit.py",
    TOOLS_DIR / "fit_curve.py",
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

    def test_runtime_read_helpers_emit_no_resource_warning(self) -> None:
        import dk_engine
        from gmk import audit, spice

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

                self.assertIsNone(
                    audit.dk_circuit_mismatch(str(root), {"--rs": "100", "--load": "10k"})
                )
                self.assertEqual(audit.bridge_vfs(str(root)), (2.0, 0.5))
                self.assertEqual(audit.product_controls(str(root)), (["gain"], ["default"]))

                gc.collect()

            rw = [w for w in caught if issubclass(w.category, ResourceWarning)]
            self.assertEqual(
                rw,
                [],
                f"Unexpected ResourceWarning(s): {[str(w.message) for w in rw]}",
            )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
