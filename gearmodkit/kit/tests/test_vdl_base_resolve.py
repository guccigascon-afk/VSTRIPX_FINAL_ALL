#!/usr/bin/env python3
"""TDD test for resolve_vdl_base() and VDL_BASE_CANDIDATES in gmk.core and runtime tools."""
import os
import re
import sys
import tempfile
import unittest

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py')
)
TOOLS = os.path.dirname(GMK)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


def make_base(td, name, *drop):
    base = os.path.join(td, name)
    for d in ('source', 'tests'):
        if d not in drop:
            os.makedirs(os.path.join(base, d))
    for f in ('callback_rt.cpp', 'rt_guard.h', 'knob_check.h'):
        if 'tests' not in drop and f not in drop:
            with open(os.path.join(base, 'tests', f), 'w'):
                pass
    os.makedirs(base, exist_ok=True)
    return base


class TestVdlBaseResolve(unittest.TestCase):
    def test_candidates_order(self):
        from gmk.core import VDL_BASE_CANDIDATES
        self.assertEqual(VDL_BASE_CANDIDATES, ('VDL_DSP_Base_2_0_0', 'VDL_COMP_DSP_Base_1_0_4'))

    def test_prefers_v2_when_both_exist(self):
        from gmk.core import resolve_vdl_base
        with tempfile.TemporaryDirectory() as td:
            v2 = make_base(td, 'VDL_DSP_Base_2_0_0')
            make_base(td, 'VDL_COMP_DSP_Base_1_0_4')
            self.assertEqual(resolve_vdl_base(td), v2)

    def test_falls_back_to_v1_when_only_v1_exists(self):
        from gmk.core import resolve_vdl_base
        with tempfile.TemporaryDirectory() as td:
            v1 = make_base(td, 'VDL_COMP_DSP_Base_1_0_4')
            self.assertEqual(resolve_vdl_base(td), v1)

    def test_incomplete_v2_does_not_shadow_v1(self):
        from gmk.core import resolve_vdl_base
        for drop in (('source', 'tests'), ('source',), ('tests',), ('callback_rt.cpp',), ('rt_guard.h',), ('knob_check.h',)):
            with self.subTest(drop), tempfile.TemporaryDirectory() as td:
                make_base(td, 'VDL_DSP_Base_2_0_0', *drop)
                v1 = make_base(td, 'VDL_COMP_DSP_Base_1_0_4')
                self.assertEqual(resolve_vdl_base(td), v1)

    def test_returns_primary_candidate_when_none_exists(self):
        from gmk.core import VDL_BASE_CANDIDATES, resolve_vdl_base
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(resolve_vdl_base(td), os.path.join(td, VDL_BASE_CANDIDATES[0]))

    def test_default_root_resolves_beside_kit(self):
        from gmk.core import KIT, resolve_vdl_base
        got = resolve_vdl_base()
        repo_root = os.path.dirname(KIT)
        self.assertEqual(os.path.dirname(got), repo_root)
        self.assertIn(os.path.basename(got), ('VDL_DSP_Base_2_0_0', 'VDL_COMP_DSP_Base_1_0_4'))

    def test_runtime_tools_no_hardcoded_v1_join(self):
        rel_files = (
            os.path.join('gmk', 'core.py'),
            os.path.join('gmk', 'gate', 'commands.py'),
            os.path.join('gmk', 'gate', 'wrapper_gate.py'),
            os.path.join('gmk', 'ospick.py'),
            os.path.join('extra', 'bridge_suite.py'),
        )
        pat = re.compile(r"os\.path\.join\([^)]*'VDL_COMP_DSP_Base_1_0_4'")
        for rel in rel_files:
            path = os.path.join(TOOLS, rel)
            with open(path, encoding='utf-8') as fh:
                src = fh.read()
            self.assertIsNone(pat.search(src), f'hardcoded VDL_COMP_DSP_Base_1_0_4 join left in {rel}')
            self.assertIn('resolve_vdl_base', src, f'resolve_vdl_base not used in {rel}')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
