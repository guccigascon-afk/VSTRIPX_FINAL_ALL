"""Fast (<1s) AST contract guard for kit/tests/**/test_*.py and rd/**/test_*.py.

Prevents CI-only `selftest --fast` failures by rejecting:
1. Any `import pytest` / `from pytest import ...` (CI runs stdlib-only Python).
2. Any bare `unittest.main()` that does not pass `argv=` or strip `sys.argv` via `sys.argv.pop`.
"""
import ast
import os
import re
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
RD_DIR = os.path.join(os.path.dirname(os.path.dirname(TESTS_DIR)), 'rd')


def _scan_test_files(tests_dir=TESTS_DIR):
    pytest_hits = []
    bare_unittest_hits = []
    for root, dirs, files in os.walk(tests_dir):
        dirs[:] = sorted(d for d in dirs if d != '__pycache__')
        for name in sorted(files):
            if not (name.startswith('test_') and name.endswith('.py')):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, tests_dir).replace(os.sep, '/')
            with open(path, 'r', encoding='utf-8') as fh:
                src = fh.read()
            tree = ast.parse(src, filename=rel)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import) and any(
                    a.name == 'pytest' or a.name.startswith('pytest.') for a in node.names
                ):
                    pytest_hits.append(f'{rel}:{node.lineno}')
                elif isinstance(node, ast.ImportFrom) and node.module and (
                    node.module == 'pytest' or node.module.startswith('pytest.')
                ):
                    pytest_hits.append(f'{rel}:{node.lineno}')
                elif (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == 'main'
                ):
                    if isinstance(node.func.value, ast.Name) and node.func.value.id == 'unittest':
                        has_argv = any(kw.arg == 'argv' for kw in node.keywords)
                        has_pop = 'sys.argv.pop' in src
                        if not has_argv and not has_pop:
                            bare_unittest_hits.append(f'{rel}:{node.lineno}')
    return pytest_hits, bare_unittest_hits


class TestSelftestContract(unittest.TestCase):
    def test_no_pytest_imports_in_kit_tests(self):
        pytest_hits, _ = _scan_test_files()
        self.assertEqual(
            pytest_hits, [],
            f'Found forbidden pytest import(s) in kit/tests (CI is stdlib-only): {pytest_hits}',
        )

    def test_no_bare_unittest_main_in_kit_tests(self):
        _, bare_hits = _scan_test_files()
        self.assertEqual(
            bare_hits, [],
            f'Found bare unittest.main() without argv=[sys.argv[0]] (breaks selftest.py gmk_path arg): {bare_hits}',
        )

    def test_no_pytest_imports_in_rd_tests(self):
        if not os.path.isdir(RD_DIR):
            self.skipTest('gearmodkit/rd directory not present (slim package)')
        pytest_hits, _ = _scan_test_files(RD_DIR)
        self.assertEqual(
            pytest_hits, [],
            f'Found forbidden pytest import(s) in rd/ (CI is stdlib-only): {pytest_hits}',
        )

    def test_no_bare_unittest_main_in_rd_tests(self):
        if not os.path.isdir(RD_DIR):
            self.skipTest('gearmodkit/rd directory not present (slim package)')
        _, bare_hits = _scan_test_files(RD_DIR)
        self.assertEqual(
            bare_hits, [],
            f'Found bare unittest.main() in rd/ without argv=[sys.argv[0]]: {bare_hits}',
        )

    def test_scanner_catches_import_pytest(self):
        with tempfile.TemporaryDirectory() as td:
            sub = os.path.join(td, 'nested')
            os.makedirs(sub)
            sample = os.path.join(sub, 'test_bad_pytest.py')
            with open(sample, 'w', encoding='utf-8') as fh:
                fh.write('import pytest\nfrom pytest import mark\n')
            pytest_hits, bare_hits = _scan_test_files(td)
            self.assertEqual(pytest_hits, ['nested/test_bad_pytest.py:1', 'nested/test_bad_pytest.py:2'])
            self.assertEqual(bare_hits, [])

    def test_scanner_catches_bare_unittest_main(self):
        with tempfile.TemporaryDirectory() as td:
            bad = os.path.join(td, 'test_bad_main.py')
            good = os.path.join(td, 'test_good_main.py')
            with open(bad, 'w', encoding='utf-8') as fh:
                fh.write('import unittest\n\nif __name__ == "__main__":\n    unittest.main()\n')
            with open(good, 'w', encoding='utf-8') as fh:
                fh.write('import sys, unittest\n\nif __name__ == "__main__":\n    unittest.main(argv=[sys.argv[0]])\n')
            pytest_hits, bare_hits = _scan_test_files(td)
            self.assertEqual(pytest_hits, [])
            self.assertEqual(bare_hits, ['test_bad_main.py:4'])


class TestHeavyJobOfCi(unittest.TestCase):
    """A pull request runs `selftest --fast`: a heavy test it must still pass is named in the job heavy-tests of ci.yml."""
    ON_PR = {'test_dk_rt_safety.py', 'test_dk_partition_table_pots.py', 'test_release_attacks.py', 'test_dk_stress.py', 'test_bridge_os6.py', 'test_dk_sensitivity.py'}

    def test_heavy_tests_that_a_pull_request_runs(self):
        sys.path.insert(0, os.path.join(os.path.dirname(TESTS_DIR), 'tools'))
        from gmk.selftest import HEAVY_TESTS
        self.assertEqual(sorted(self.ON_PR - HEAVY_TESTS), [], 'run twice: in the job heavy-tests and in selftest --fast')
        self.assertEqual(len(HEAVY_TESTS - self.ON_PR), 25, 'a heavy test outside ON_PR runs on no pull request: add it to ON_PR and to ci.yml, or change this number on purpose')
        ci = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(TESTS_DIR))), '.github', 'workflows', 'ci.yml')
        if not os.path.isfile(ci): self.skipTest('no ci.yml beside this kit (slim package)')
        with open(ci, encoding='utf-8') as fh: jobs = re.split(r'(?m)^  (?=[\w-]+:$)', fh.read().split('\njobs:\n', 1)[1])
        job = [j for j in jobs if j.startswith('heavy-tests:\n')]
        self.assertEqual(len(job), 1, 'ci.yml has no job heavy-tests')
        self.assertEqual(set(re.findall(r'\btest_\w+(?:\.py)?\b', re.sub(r'(?m)#.*$', '', job[0]))), {t[:-3] for t in self.ON_PR})
        self.assertIn("    if: github.event_name != 'workflow_dispatch' && !(github.event_name == 'push' && github.ref == 'refs/heads/main') && (", job[0], 'the job must run on pull requests')
        self.assertNotIn('continue-on-error', job[0]); self.assertRegex(job[0], r'\|\n +xargs -P 4 -I\{\} bash -c .*exit 1; fi\'\s*$', 'a failing test must fail the step')
        self.assertEqual([t for t in self.ON_PR if not os.path.isfile(os.path.join(TESTS_DIR, t))], [])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
