"""Fast (<1s) AST contract guard for kit/tests/test_*.py.

Prevents CI-only `selftest --fast` failures by rejecting:
1. Any `import pytest` / `from pytest import ...` (CI runs stdlib-only Python).
2. Any bare `unittest.main()` that does not pass `argv=` or strip `sys.argv` via `sys.argv.pop`.
"""
import ast
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))


def _scan_test_files(tests_dir=TESTS_DIR):
    pytest_hits = []
    bare_unittest_hits = []
    for name in sorted(os.listdir(tests_dir)):
        if not (name.startswith('test_') and name.endswith('.py')):
            continue
        path = os.path.join(tests_dir, name)
        with open(path, 'r', encoding='utf-8') as fh:
            src = fh.read()
        tree = ast.parse(src, filename=name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(a.name == 'pytest' or a.name.startswith('pytest.') for a in node.names):
                pytest_hits.append(f'{name}:{node.lineno}')
            elif isinstance(node, ast.ImportFrom) and node.module and (node.module == 'pytest' or node.module.startswith('pytest.')):
                pytest_hits.append(f'{name}:{node.lineno}')
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'main':
                if isinstance(node.func.value, ast.Name) and node.func.value.id == 'unittest':
                    has_argv = any(kw.arg == 'argv' for kw in node.keywords)
                    has_pop = 'sys.argv.pop' in src
                    if not has_argv and not has_pop:
                        bare_unittest_hits.append(f'{name}:{node.lineno}')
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


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
