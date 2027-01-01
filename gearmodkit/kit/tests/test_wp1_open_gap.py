"""TDD failing-first tests for WP1 open gap & source ledger (gmk/selftest.py:selftest_wp1)."""
import ast
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

KIT_DIR = Path(__file__).resolve().parents[1]
GMK_PY = KIT_DIR / "tools" / "gmk.py"
SELFTEST_PY = KIT_DIR / "tools" / "gmk" / "selftest.py"


def _run_gmk(*args):
    r = subprocess.run(
        [sys.executable, "-I", str(GMK_PY), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _init_wp1_project(root: Path):
    (root / "sources").mkdir(parents=True, exist_ok=True)
    (root / "sources" / "ds.pdf").write_bytes(b"%PDF-1.4 dummy")
    rc, out = _run_gmk("sources", "init", "--root", str(root))
    assert rc == 0, out
    rc, out = _run_gmk(
        "sources", "add", "ds_1n4148", "sources/ds.pdf",
        "--page", "p.2", "--note", "test", "--root", str(root),
    )
    assert rc == 0, out
    rc, out = _run_gmk(
        "sources", "add", "web_ref", "https://example.com/1n4148",
        "--page", "-", "--root", str(root),
    )
    assert rc == 0, out
    (root / "m.lib").write_text(
        "* gmk: VERIFIED src=ds_1n4148\n.MODEL DX D (IS=1e-14 N=1)\n",
        encoding="utf-8",
    )
    (root / "n.net").write_text(
        ".section T 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\nR3 R 10k 1=IN 2=0V\n",
        encoding="utf-8",
    )
    (root / "DECISIONS.md").write_text(
        "## Gate\n- board: T\n- lib: m.lib\n- sources: sources/manifest.tsv\n\n"
        "## Netlist (nguồn duy nhất)\n\n"
        "## Gap\n"
        "| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |\n"
        "|---|---|---|---|---|\n"
        "| G1 | ear | datasheet | PROXY | OPEN |\n",
        encoding="utf-8",
    )
    rc, out = _run_gmk("lock", "n.net", "--root", str(root))
    assert rc == 0, out


class TestWp1OpenGap(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="gmk_test_wp1_")
        self.root = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_open_gap_without_semicolon_theater_passes(self):
        _init_wp1_project(self.root)
        rc, out = _run_gmk("check", "--root", str(self.root))
        self.assertEqual(rc, 0, out)
        self.assertIn("sources/manifest.tsv: PASS", out)
        self.assertNotIn("FAIL", out)

    def test_tampered_source_sha_fails_with_open_gap(self):
        _init_wp1_project(self.root)
        (self.root / "sources" / "ds.pdf").write_bytes(b"%PDF-1.4 tampered")
        rc, out = _run_gmk("check", "--root", str(self.root))
        self.assertNotEqual(rc, 0, out)
        self.assertIn("sha256 mismatch", out)

    def test_url_verified_and_missing_src_fail(self):
        _init_wp1_project(self.root)
        (self.root / "m.lib").write_text(
            "* gmk: VERIFIED src=web_ref\n.MODEL DX D (IS=1e-14 N=1)\n",
            encoding="utf-8",
        )
        rc, out = _run_gmk("check", "--root", str(self.root))
        self.assertNotEqual(rc, 0, out)
        self.assertIn("VERIFIED requires kind=file", out)

        (self.root / "m.lib").write_text(
            "* gmk: VERIFIED src=nope\n.MODEL DX D (IS=1e-14 N=1)\n",
            encoding="utf-8",
        )
        rc2, out2 = _run_gmk("check", "--root", str(self.root))
        self.assertNotEqual(rc2, 0, out2)
        self.assertIn("src=nope not in manifest", out2)

    def test_selftest_wp1_has_no_hardcoded_true_and_passes(self):
        tree = ast.parse(SELFTEST_PY.read_text(encoding="utf-8"))
        wp1_fn = next(
            (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "selftest_wp1"),
            None,
        )
        self.assertIsNotNone(wp1_fn, "selftest_wp1 not found in selftest.py")
        hardcoded = []
        for node in ast.walk(wp1_fn):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "ok"
                and len(node.args) >= 2
                and isinstance(node.args[1], ast.Constant)
                and node.args[1].value is True
            ):
                hardcoded.append(node.lineno)
        self.assertEqual(
            hardcoded,
            [],
            f"selftest_wp1 contains hardcoded ok(..., True) no-op at line(s): {hardcoded}",
        )

        rc, out = _run_gmk("selftest", "--only", "wp1")
        self.assertEqual(rc, 0, out)
        self.assertIn("WP1 open gap without semicolon theater -> PASS: PASS", out)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
