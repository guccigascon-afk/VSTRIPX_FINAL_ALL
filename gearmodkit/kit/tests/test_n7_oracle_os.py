#!/usr/bin/env python3
"""TDD test for N7: audit.ORACLE_OS must match ospick.ORACLE_OS (16)."""
import ast
import os
import sys
import unittest

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py')
)
TOOLS = os.path.dirname(GMK)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


def _ospick_oracle_os():
    path = os.path.join(TOOLS, 'gmk', 'ospick.py')
    with open(path, encoding='utf-8') as fh:
        tree = ast.parse(fh.read(), filename=path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == 'ORACLE_OS':
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, int):
                        return node.value.value
    raise AssertionError('ORACLE_OS not found in ospick.py')


class TestN7OracleOS(unittest.TestCase):
    def test_audit_oracle_os_is_16(self):
        from gmk import audit
        self.assertEqual(audit.ORACLE_OS, 16)

    def test_audit_matches_ospick_oracle_os(self):
        from gmk import audit
        self.assertEqual(audit.ORACLE_OS, _ospick_oracle_os())


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
