#!/usr/bin/env python3
"""W15-T3: Resource hygiene tests for gmk/sources.py.

Verifies:
1. AST check: zero bare open(...) calls outside `with` statements in sources.py.
2. Mutation test: AST checker catches a synthetic unclosed open('x').read().
3. Runtime ResourceWarning -> error across sources.py functions using temp dirs.

Uses only stdlib unittest (no pytest).
"""
import ast
import gc
import hashlib
import os
import sys
import tempfile
import unittest
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), 'tools')
SOURCES_PY = os.path.join(TOOLS, 'gmk', 'sources.py')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import sources as S


def find_bare_open_calls(source_text, filename='<string>'):
    """Return list of (lineno, col_offset) for open(...) calls not in a `with` item."""
    tree = ast.parse(source_text, filename=filename)
    with_open_ids = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.With):
            for item in node.items:
                expr = item.context_expr
                if isinstance(expr, ast.Call):
                    func = expr.func
                    if isinstance(func, ast.Name) and func.id == 'open':
                        with_open_ids.add(id(expr))
                    elif isinstance(func, ast.Attribute) and func.attr == 'open':
                        with_open_ids.add(id(expr))
    bare = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and id(node) not in with_open_ids:
            func = node.func
            if isinstance(func, ast.Name) and func.id == 'open':
                bare.append((node.lineno, node.col_offset))
            elif isinstance(func, ast.Attribute) and func.attr == 'open':
                bare.append((node.lineno, node.col_offset))
    return sorted(bare)


class TestSourcesResourceHygiene(unittest.TestCase):
    def test_ast_no_bare_open_in_sources(self):
        with open(SOURCES_PY, encoding='utf8') as fh:
            src = fh.read()
        bare = find_bare_open_calls(src, filename=SOURCES_PY)
        self.assertEqual(
            bare,
            [],
            f'Found {len(bare)} bare open(...) call(s) outside `with` in sources.py: {bare}',
        )

    def test_ast_mutation_catches_unclosed_open(self):
        bad_code = "def f():\n    return open('x').read()\n"
        self.assertEqual(find_bare_open_calls(bad_code), [(2, 11)])
        good_code = "def f():\n    with open('x', encoding='utf8') as fh:\n        return fh.read()\n"
        self.assertEqual(find_bare_open_calls(good_code), [])

    def test_runtime_no_resource_warnings(self):
        with warnings.catch_warnings():
            warnings.simplefilter('error', ResourceWarning)
            with tempfile.TemporaryDirectory(prefix='gmk_w15_t3_') as td:
                src_dir = os.path.join(td, 'sources')
                ev_dir = os.path.join(src_dir, 'ev')
                net_dir = os.path.join(td, 'netlist')
                os.makedirs(ev_dir, exist_ok=True)
                os.makedirs(net_dir, exist_ok=True)

                dec_path = os.path.join(td, 'DECISIONS.md')
                with open(dec_path, 'w', encoding='utf8') as fh:
                    fh.write(
                        '# TestGear 0.1\n\n'
                        '## Gate\n'
                        '- ACCEPT_SRC S001: reviewed manually during unit test\n\n'
                        '## Gap\n'
                        '| Gap | Need |\n|---|---|\n| T1 | Carnhill VTB9045 |\n\n'
                        '## Bản đồ linh hồn\n'
                        '| Stage | Part |\n|---|---|\n| T1 | VTB9045 |\n'
                    )

                sync_path = os.path.join(td, 'sync_map.tsv')
                with open(sync_path, 'w', encoding='utf8') as fh:
                    fh.write('T1_XFMR\tMAIN\tVTB9045 input\tUNVERIFIED\n')

                net_path = os.path.join(net_dir, 'MAIN.net')
                with open(net_path, 'w', encoding='utf8') as fh:
                    fh.write('# T1 input transformer\nQ1 NPN BC547\n')

                ev_path = os.path.join(ev_dir, 'S001.txt')
                ev_body = '$ grep -rniE "VTB9045" .\nfound VTB9045\n'
                with open(ev_path, 'w', encoding='utf8') as fh:
                    fh.write(ev_body)
                ev_sha = hashlib.sha256(ev_body.encode('utf8')).hexdigest()

                log_path = os.path.join(src_dir, 'search_log.tsv')
                with open(log_path, 'w', encoding='utf8') as fh:
                    fh.write(
                        f'S001\trepo\tgrep:VTB9045\tOPENED\t2026-12-30\tsources/ev/S001.txt\t{ev_sha}\tFOUND\ttool=kit-grep\n'
                    )

                # Exercise reading and ledger/plan/append helpers under strict ResourceWarning.
                if hasattr(S, '_read_text'):
                    self.assertIn('VTB9045', S._read_text(ev_path))
                self.assertTrue(S._src_accept(td, 'S001'))
                self.assertIn('TestGear', S._ledger_text(td))
                gear, items = S._gap_items(td)
                self.assertTrue(gear)
                self.assertTrue(items)
                S._src_leads(td)
                parts, _ = S._src_parts(td, items, gear)
                self.assertIsInstance(parts, list)
                done = S._src_done(td)
                self.assertIn('grep:VTB9045', done)
                self.assertEqual(S._src_next_id(log_path), 'S002')
                n, bad = S._sources_audit(td)
                self.assertEqual(n, 1)
                self.assertIsInstance(bad, list)
                S._ledger_add(td, 'S001', 'grep:VTB9045', ev_sha)
                ents, lbad = S._ledger_read(td)
                self.assertEqual(lbad, [])
                self.assertEqual(len(ents), 2)
                rel = S._src_pending(td, 'https://example.invalid/p', 'hello world')
                self.assertTrue(rel.endswith('.txt'))
                ev2_rel = 'sources/ev/S002.txt'
                with open(os.path.join(td, ev2_rel), 'w', encoding='utf8') as fh:
                    fh.write('pending text\n')
                sid2 = S._src_append(td, 'web', 'https://example.invalid/p', ev2_rel, 'FOUND', 'tool=manual')
                self.assertEqual(sid2, 'S002')
                gc.collect()


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
