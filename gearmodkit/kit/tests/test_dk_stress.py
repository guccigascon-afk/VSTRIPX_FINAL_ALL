"""Contract, C++17 strict compile, runtime S1-S6, sanitizer, and mutation-kill tests for dk_stress."""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = Path(__file__).resolve().parent
KIT_DIR = TESTS_DIR.parent
EXTRA_DIR = KIT_DIR / "tools" / "extra"
GMK_PY = KIT_DIR / "tools" / "gmk.py"
HARNESS_CPP = EXTRA_DIR / "dk_stress_harness.cpp"
STRESS_PY = EXTRA_DIR / "dk_stress.py"

FORBIDDEN_TOKENS = (
    "/working_" + "dir/",
    "/t" + "mp/",
    "/h" + "ome/",
    "fi" + "le://",
    "py" + "test",
)

CE_BJT_NET = """# minimal biased BJT common-emitter stage (2N3904)
.section MAIN 1
RIN R 1M 1=IN 2=0V
C1 C 10u 1=IN 2=B
R1 R 47k 1=VCC 2=B
R2 R 10k 1=B 2=0V
Q1 NPN 2N3904 C=COL B=B E=E
RC R 4k7 1=VCC 2=COL
RE R 1k 1=E 2=0V
C2 C 10u 1=COL 2=OUT
RL R 100k 1=OUT 2=0V
"""

MINIMAL_MODELS_LIB = """* minimal self-contained BJT model library for dk_stress unit test
* gmk: UNVERIFIED src=test_2n3904 range="unit test only"
.MODEL 2N3904 NPN (IS=7.3305e-15 BF=209.6 VAF=100 IKF=5.1191e-01 NF=1.0109 RB=9.703 RE=0.002344 CJC=4E-12 CJE=8E-12 TR=250E-9 TF=350E-12)
"""

MINIMAL_SYNC_MAP = "VCC\t-\ttest rail\tUNVERIFIED\t15\n"


def _find_bare_opens(path: Path) -> list[tuple[int, str]]:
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


def _find_posix_compiler() -> str | None:
    for name in ("g++", "clang++"):
        exe = shutil.which(name)
        if exe:
            return exe
    return None


def _asan_runtime_available(tmp_dir: Path) -> bool:
    exe = _find_posix_compiler()
    if not exe:
        return False
    probe = tmp_dir / "asan_probe.cpp"
    probe_bin = tmp_dir / "asan_probe"
    probe.write_text("int main() { return 0; }\n", encoding="utf-8")
    comp = subprocess.run(
        [
            exe, "-std=c++17", "-fsanitize=address,undefined",
            "-fno-omit-frame-pointer", str(probe), "-o", str(probe_bin),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    return comp.returncode == 0


def _parse_json_last(text: str) -> dict:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return json.loads(lines[-1])


class TestDkStress(unittest.TestCase):
    _tmpdir: tempfile.TemporaryDirectory[str] | None = None
    _work: Path = Path()
    _ce_header: Path = Path()
    _baseline_proc: subprocess.CompletedProcess[str] | None = None
    _mut_results: dict[str, subprocess.CompletedProcess[str]] = {}
    _asan_ok: bool | None = None

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory(prefix="gmk_test_dk_stress_")
        cls._work = Path(cls._tmpdir.name)
        cls._baseline_proc = None
        cls._mut_results = {}
        cls._asan_ok = None
        net_p = cls._work / "ce_bjt.net"
        lib_p = cls._work / "models.lib"
        map_p = cls._work / "sync_map.tsv"
        outdir = cls._work / "emit"
        outdir.mkdir(parents=True, exist_ok=True)
        net_p.write_text(CE_BJT_NET, encoding="utf-8")
        lib_p.write_text(MINIMAL_MODELS_LIB, encoding="utf-8")
        map_p.write_text(MINIMAL_SYNC_MAP, encoding="utf-8")
        emit = subprocess.run(
            [
                sys.executable, "-I", str(GMK_PY), "dk", "emit",
                str(net_p),
                "--models", str(lib_p),
                "--map", str(map_p),
                "--gnd", "0V,GND",
                "--in", "IN",
                "--out", "OUT",
                "--name", "ce",
                "--config", "MAIN=",
                "--outdir", str(outdir),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if emit.returncode != 0:
            raise RuntimeError(
                f"ce_bjt dk emit failed (rc={emit.returncode}):\n"
                f"STDOUT:\n{emit.stdout}\nSTDERR:\n{emit.stderr}"
            )
        cls._ce_header = outdir / "ce_dk.h"
        if not cls._ce_header.is_file():
            raise RuntimeError(f"Expected emitted header missing: {cls._ce_header}")

    @classmethod
    def tearDownClass(cls) -> None:
        if cls._tmpdir is not None:
            cls._tmpdir.cleanup()

    @classmethod
    def _run_stress_cmd(cls, args: list[str], timeout: int = 240) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", str(STRESS_PY), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )

    @classmethod
    def _get_baseline(cls) -> subprocess.CompletedProcess[str]:
        if cls._baseline_proc is None:
            if cls._asan_ok is None:
                cls._asan_ok = _asan_runtime_available(cls._work)
            args = ["--header", str(cls._ce_header), "--ns", "ce", "--name", "ce_bjt", "--json"]
            if cls._asan_ok:
                args.append("--sanitizers")
            cls._baseline_proc = cls._run_stress_cmd(args)
        return cls._baseline_proc

    @classmethod
    def _get_mutant_result(cls, key: str) -> subprocess.CompletedProcess[str]:
        if cls._mut_results:
            return cls._mut_results[key]
        orig = HARNESS_CPP.read_text(encoding="utf-8")
        specs = {
            "s1_reset": (
                "    // S1a: overload -> resetStatesToDC -> replay probe\n"
                "    (void)runBuf(m, sat, r.non_finite);\n"
                "    m.resetStatesToDC();\n"
                "    const auto ref2 = runBuf(m, probe, r.non_finite);",
                "    // S1a: overload -> resetStatesToDC -> replay probe\n"
                "    (void)runBuf(m, sat, r.non_finite);\n"
                "    /* mutant: skipped S1a resetStatesToDC */\n"
                "    const auto ref2 = runBuf(m, probe, r.non_finite);",
                0,
            ),
            "rt_heap": (
                "    mL.resetStatesToDC();\n"
                "    mR.resetStatesToDC();",
                "    {\n"
                "        double* leakp = new double(1.0);\n"
                "        volatile std::uintptr_t sinkp = reinterpret_cast<std::uintptr_t>(leakp);\n"
                "        (void)sinkp;\n"
                "        delete leakp;\n"
                "    }\n"
                "    mL.resetStatesToDC();\n"
                "    mR.resetStatesToDC();",
                2,
            ),
            "s3_block": (
                "            for (std::size_t i = off; i < end; ++i) {\n"
                "                const double y = mBlk.process(sig[i]);\n"
                "                if (!std::isfinite(y)) ++r.non_finite;\n"
                "                yBlk[i] = y;\n"
                "            }",
                "            for (std::size_t i = off; i < end; ++i) {\n"
                "                const double y = mBlk.process(sig[i]) + (i == off && off > 0 ? 1e-4 : 0.0);\n"
                "                if (!std::isfinite(y)) ++r.non_finite;\n"
                "                yBlk[i] = y;\n"
                "            }",
                0,
            ),
        }

        def run_one(item: tuple[str, tuple[str, str, int]]) -> tuple[str, subprocess.CompletedProcess[str]]:
            mkey, (old_s, new_s, opt_lvl) = item
            cnt = orig.count(old_s)
            if cnt != 1:
                raise AssertionError(f"Expected 1 match for mutant {mkey}, got {cnt}")
            mut_dir = cls._work / f"mut_{mkey}"
            mut_dir.mkdir(parents=True, exist_ok=True)
            mut_cpp = mut_dir / "dk_stress_harness.cpp"
            mut_cpp.write_text(orig.replace(old_s, new_s, 1), encoding="utf-8")
            proc = cls._run_stress_cmd([
                "--header", str(cls._ce_header),
                "--ns", "ce",
                "--name", "ce_bjt",
                "--harness", str(mut_cpp),
                "--opt", str(opt_lvl),
                "--skip-bench",
                "--json",
            ])
            return mkey, proc

        with ThreadPoolExecutor(max_workers=3) as pool:
            for mkey, proc in pool.map(run_one, specs.items()):
                cls._mut_results[mkey] = proc
        return cls._mut_results[key]

    def _run_stress(self, args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
        return self._run_stress_cmd(args, timeout=timeout)

    def test_static_hygiene_and_portability(self) -> None:
        self.assertTrue(HARNESS_CPP.is_file(), f"Missing {HARNESS_CPP}")
        self.assertTrue(STRESS_PY.is_file(), f"Missing {STRESS_PY}")

        # C++ harness hygiene
        cpp_raw = HARNESS_CPP.read_bytes()
        self.assertLessEqual(len(cpp_raw), 40_000, f"dk_stress_harness.cpp too large: {len(cpp_raw)} B")
        cpp_non_ascii = sum(1 for b in cpp_raw if b >= 128)
        self.assertEqual(cpp_non_ascii, 0, f"dk_stress_harness.cpp has {cpp_non_ascii} non-ASCII byte(s)")
        cpp_text = cpp_raw.decode("ascii")

        self.assertNotIn("clock_gettime", cpp_text, "POSIX clock_gettime must be replaced with std::chrono")
        self.assertNotIn("timespec", cpp_text, "POSIX timespec must be replaced with std::chrono")
        self.assertIsNone(re.search(r"\bM_PI\b", cpp_text), "Must not rely on non-standard M_PI")
        self.assertIn("std::chrono::steady_clock", cpp_text)
        self.assertIn("GMK_STRESS_NOINLINE", cpp_text)
        self.assertIn("__SANITIZE_ADDRESS__", cpp_text)
        self.assertIn("__SANITIZE_THREAD__", cpp_text)
        self.assertIn("address_sanitizer", cpp_text)
        self.assertIn("thread_sanitizer", cpp_text)

        # Every __attribute__ must only appear inside the guarded GMK_STRESS_NOINLINE macro
        attr_lines = [ln.strip() for ln in cpp_text.splitlines() if "__attribute__" in ln]
        self.assertEqual(len(attr_lines), 1, f"Expected 1 guarded __attribute__ line, got: {attr_lines}")
        self.assertIn("#define GMK_STRESS_NOINLINE __attribute__((noinline))", attr_lines[0])

        # No bare std::min( or std::max( (MSVC <windows.h> macro safety)
        self.assertIsNone(
            re.search(r"\bstd::(?:min|max)\s*(?:<[^>]*>)?\s*\(", cpp_text),
            "Bare std::min/std::max found; wrap as (std::min)(...) / (std::max)(...)",
        )
        for tok in FORBIDDEN_TOKENS:
            self.assertNotIn(tok, cpp_text, f"dk_stress_harness.cpp contains forbidden token: {tok!r}")

        # Python wrapper hygiene
        py_raw = STRESS_PY.read_bytes()
        self.assertLessEqual(len(py_raw), 40_000, f"dk_stress.py too large: {len(py_raw)} B")
        py_non_ascii = sum(1 for b in py_raw if b >= 128)
        self.assertEqual(py_non_ascii, 0, f"dk_stress.py has {py_non_ascii} non-ASCII byte(s)")
        py_text = py_raw.decode("ascii")
        for tok in FORBIDDEN_TOKENS:
            self.assertNotIn(tok, py_text, f"dk_stress.py contains forbidden token: {tok!r}")
        self.assertEqual(_find_bare_opens(STRESS_PY), [], "Bare open() found in dk_stress.py")

        tree = ast.parse(py_text, filename=str(STRESS_PY))
        stdlib = sys.stdlib_module_names
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    self.assertIn(root_mod, stdlib, f"Non-stdlib import in dk_stress.py: {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".")[0]
                self.assertIn(root_mod, stdlib, f"Non-stdlib import in dk_stress.py: {node.module}")

    def test_dk_stress_release_json_on_emitted_ce_bjt(self) -> None:
        self.assertTrue(STRESS_PY.is_file(), f"Missing {STRESS_PY}")
        self.assertTrue(HARNESS_CPP.is_file(), f"Missing {HARNESS_CPP}")
        r = self._get_baseline()
        self.assertEqual(
            r.returncode, 0,
            f"dk_stress release failed (rc={r.returncode}):\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}",
        )
        data = _parse_json_last(r.stdout)
        self.assertTrue(data.get("pass"), f"Expected pass=true: {data}")
        self.assertEqual(data.get("model"), "ce_bjt")
        rel = data["lanes"]["release"]
        self.assertTrue(rel.get("compile_ok"), f"release compile_ok missing/false: {rel}")
        self.assertTrue(rel.get("pass"), f"release pass missing/false: {rel}")
        for key in ("s1", "s2", "s3", "s4", "s5", "s6"):
            self.assertIn(key, rel, f"Missing {key} in release lane JSON")
        self.assertTrue(rel["s1"]["pass"])
        self.assertLessEqual(rel["s1"]["s1a_db"], -130.0)
        self.assertLessEqual(rel["s1"]["s1b_db"], -130.0)
        self.assertTrue(rel["s2"]["pass"])
        self.assertEqual(rel["s2"]["non_finite"], 0)
        self.assertEqual(rel["s2"]["fails"], 0)
        self.assertTrue(rel["s3"]["pass"])
        self.assertLessEqual(rel["s3"]["block_worst_null_db"], -140.0)
        self.assertTrue(rel["s4"]["pass"])
        self.assertEqual(rel["s4"]["non_finite"], 0)
        self.assertTrue(rel["s5"]["pass"])
        self.assertTrue(rel["s5"]["alloc_guard"])
        self.assertEqual(rel["s5"]["allocs"], 0)
        self.assertEqual(rel["s5"]["frees"], 0)
        self.assertTrue(math.isfinite(float(rel["s6"]["flatness_ratio"])))

    def test_dk_stress_asan_ubsan_lane(self) -> None:
        self.assertTrue(STRESS_PY.is_file(), f"Missing {STRESS_PY}")
        r = self._get_baseline()
        if not self._asan_ok:
            self.skipTest("ASan/UBSan runtime not available on this host")
        self.assertEqual(
            r.returncode, 0,
            f"dk_stress sanitizers failed (rc={r.returncode}):\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}",
        )
        data = _parse_json_last(r.stdout)
        self.assertTrue(data.get("pass"), f"Expected pass=true: {data}")
        asan = data["lanes"]["asan_ubsan"]
        self.assertTrue(asan.get("compile_ok"), f"asan_ubsan compile_ok false: {asan}")
        self.assertTrue(asan.get("pass"), f"asan_ubsan pass false: {asan}")
        tsan = data["lanes"].get("tsan")
        if tsan is not None and not tsan.get("skipped", False):
            self.assertTrue(tsan.get("pass"), f"tsan pass false: {tsan}")

    def test_dk_stress_fail_closed_invalid_inputs(self) -> None:
        self.assertTrue(STRESS_PY.is_file(), f"Missing {STRESS_PY}")
        cases = [
            [],
            ["--header", str(self._ce_header)],
            ["--header", str(self._work / "nonexistent_dk.h"), "--ns", "ce", "--json"],
            [
                "--header", str(self._ce_header), "--ns", "ce",
                "--harness", str(self._work / "nonexistent_harness.cpp"), "--json",
            ],
        ]
        for args in cases:
            with self.subTest(args=args):
                r = self._run_stress(args)
                self.assertNotEqual(r.returncode, 0, f"Expected failure for args={args}")
                self.assertNotIn("Traceback", r.stdout + r.stderr, f"Uncaught traceback for {args}")

    def _assert_mutant_killed(self, key: str, check_fn) -> None:
        self.assertTrue(HARNESS_CPP.is_file(), f"Missing {HARNESS_CPP}")
        self.assertTrue(STRESS_PY.is_file(), f"Missing {STRESS_PY}")
        r = self._get_mutant_result(key)
        self.assertNotEqual(
            r.returncode, 0,
            f"Mutant {key} survived!\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}",
        )
        data = _parse_json_last(r.stdout)
        rel = data["lanes"]["release"]
        self.assertTrue(
            rel.get("compile_ok"),
            f"False compile kill on mutant {key}:\n{rel}\nSTDERR:\n{r.stderr}",
        )
        check_fn(rel)

    def test_mutation_kill_skip_s1_reset(self) -> None:
        self._assert_mutant_killed(
            "s1_reset",
            lambda rel: self.assertFalse(rel["s1"]["pass"], f"Expected S1 fail, got {rel['s1']}"),
        )

    def test_mutation_kill_rt_heap_alloc(self) -> None:
        def check(rel: dict) -> None:
            self.assertFalse(rel["s5"]["pass"], f"Expected S5 fail, got {rel['s5']}")
            self.assertGreater(rel["s5"]["allocs"], 0, f"Expected allocs > 0, got {rel['s5']}")

        self._assert_mutant_killed("rt_heap", check)

    def test_mutation_kill_block_boundary_bug(self) -> None:
        self._assert_mutant_killed(
            "s3_block",
            lambda rel: self.assertFalse(rel["s3"]["pass"], f"Expected S3 fail, got {rel['s3']}"),
        )


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
