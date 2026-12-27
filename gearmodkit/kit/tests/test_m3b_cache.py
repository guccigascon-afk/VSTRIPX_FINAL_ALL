#!/usr/bin/env python3
"""TDD unit tests for Wave 5 Workstream C: gmk/cache.py (4 refuted traps) + spice.py normalization."""
import concurrent.futures
import os
import shutil
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(TESTS_DIR)
TOOLS_DIR = os.path.join(KIT_DIR, 'tools')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import cache as gmk_cache
from gmk import core as gmk_core


class TestGmkCache(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_cache_test_')
        self._old_dir = os.environ.get('GMK_CACHE_DIR')
        self._old_no = os.environ.get('GMK_NO_CACHE')
        os.environ['GMK_CACHE_DIR'] = os.path.join(self.td, 'cache_root')
        os.environ.pop('GMK_NO_CACHE', None)

    def tearDown(self):
        if self._old_dir is None:
            os.environ.pop('GMK_CACHE_DIR', None)
        else:
            os.environ['GMK_CACHE_DIR'] = self._old_dir
        if self._old_no is None:
            os.environ.pop('GMK_NO_CACHE', None)
        else:
            os.environ['GMK_NO_CACHE'] = self._old_no
        shutil.rmtree(self.td, ignore_errors=True)

    def test_trap_ab_normalize_spice_deck_ignores_abs_include_path_and_net_basename(self):
        d1 = os.path.join(self.td, 'dir_one')
        d2 = os.path.join(self.td, 'dir_two')
        os.makedirs(d1); os.makedirs(d2)
        m1 = os.path.join(d1, 'm.lib')
        m2 = os.path.join(d2, 'other_name.lib')
        lib_txt = '.model D1 D (IS=1e-14)\n'
        open(m1, 'w', encoding='utf-8').write(lib_txt)
        open(m2, 'w', encoding='utf-8').write(lib_txt)

        deck1 = (
            '* gmk 0.16.31 spice | netlist circuit_a.net sha256 12345678 | board -\n'
            f'.include "{m1}"\n'
            'R1 1 0 10k\n.end\n'
        )
        deck2 = (
            '* gmk 0.16.31 spice | netlist circuit_b.net sha256 12345678 | board -\n'
            f'.include "{m2}"\n'
            'R1 1 0 10k\n.end\n'
        )
        n1 = gmk_cache.normalize_spice_deck(deck1)
        n2 = gmk_cache.normalize_spice_deck(deck2)
        self.assertEqual(n1, n2)
        self.assertNotIn(m1, n1)

    def test_trap_c_concurrent_create_once_dir_no_crash(self):
        def worker(i):
            return gmk_cache.put_dir('unit', 'same_key_1234', {'out.txt': f'payload-{i}'.encode('utf-8')})

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(worker, range(16)))
        self.assertTrue(all(os.path.isdir(p) for p in results))
        got = gmk_cache.get_dir('unit', 'same_key_1234')
        self.assertIsNotNone(got)
        self.assertTrue(os.path.isfile(os.path.join(got, 'out.txt')))

    def test_trap_d_cpp_content_hash_ignores_temp_file_paths(self):
        d1 = os.path.join(self.td, 'tmp_a')
        d2 = os.path.join(self.td, 'tmp_b')
        os.makedirs(d1); os.makedirs(d2)
        hdr = 'inline int add1(int x) { return x + 1; }\n'
        src = '#include "helper.h"\nint main() { return add1(0) - 1; }\n'
        open(os.path.join(d1, 'helper.h'), 'w', encoding='utf-8').write(hdr)
        open(os.path.join(d2, 'helper.h'), 'w', encoding='utf-8').write(hdr)
        s1 = os.path.join(d1, 'a.cpp')
        s2 = os.path.join(d2, 'b.cpp')
        open(s1, 'w', encoding='utf-8').write(src)
        open(s2, 'w', encoding='utf-8').write(src)

        k1 = gmk_cache.cpp_build_key('g++', ['-O2'], (), s1, (d1,))
        k2 = gmk_cache.cpp_build_key('g++', ['-O2'], (), s2, (d2,))
        self.assertEqual(k1, k2)

        # Changing header content must invalidate key
        open(os.path.join(d2, 'helper.h'), 'w', encoding='utf-8').write('inline int add1(int x) { return x + 2; }\n')
        k3 = gmk_cache.cpp_build_key('g++', ['-O2'], (), s2, (d2,))
        self.assertNotEqual(k1, k3)

    def test_no_cache_env_disables_cache(self):
        os.environ['GMK_NO_CACHE'] = '1'
        self.assertFalse(gmk_cache.enabled())
        self.assertIsNone(gmk_cache.get_dir('unit', 'any_key'))


    def test_spice_cache_hit_runs_review_job(self):
        from unittest import mock
        from gmk import spice as gmk_spice
        deck = '* test\nR1 1 0 10k\n.op\n.end\n'
        fake_ng = os.path.join(self.td, 'ngspice')
        with open(fake_ng, 'wb') as fh:
            fh.write(b'#!/bin/sh\necho fake\n')
        ng_id = gmk_cache.tool_id(fake_ng)
        key = gmk_cache.spice_cache_key(deck, ngspice_id=ng_id)
        bad_log = 'Circuit: * test\nWarning: singular matrix: check nodes\n'
        gmk_cache.put_dir('ngspice', key, {'stdout.txt': bad_log.encode('utf-8'), 'extra.txt': b'abc'})
        wd = os.path.join(self.td, 'wd_hit')
        os.makedirs(wd, exist_ok=True)
        with mock.patch.object(gmk_spice, 'ngspice_bin', return_value=fake_ng), \
             mock.patch.object(gmk_spice, 'run_cmd') as m_run:
            with self.assertRaises(SystemExit) as ctx:
                gmk_spice.run_ngspice(deck, workdir=wd)
            self.assertIn('review_job', str(ctx.exception))
            m_run.assert_not_called()
            self.assertEqual(os.listdir(wd), [])

    def test_tool_id_distinguishes_different_binaries_same_basename(self):
        b1_dir = os.path.join(self.td, 'v1')
        b2_dir = os.path.join(self.td, 'v2')
        os.makedirs(b1_dir); os.makedirs(b2_dir)
        b1 = os.path.join(b1_dir, 'ngspice')
        b2 = os.path.join(b2_dir, 'ngspice')
        with open(b1, 'wb') as fh: fh.write(b'binary-v1')
        with open(b2, 'wb') as fh: fh.write(b'binary-v2')
        id1 = gmk_cache.tool_id(b1)
        id2 = gmk_cache.tool_id(b2)
        self.assertNotEqual(id1, id2)
        deck = '* test\nR1 1 0 10k\n.end\n'
        self.assertNotEqual(
            gmk_cache.spice_cache_key(deck, ngspice_id=id1),
            gmk_cache.spice_cache_key(deck, ngspice_id=id2),
        )

    def test_normalize_spice_deck_single_quoted_unquoted_and_lib(self):
        d1 = os.path.join(self.td, 'inc1')
        d2 = os.path.join(self.td, 'inc2')
        os.makedirs(d1); os.makedirs(d2)
        body = '.model D1 D (IS=1e-14)\n'
        f1 = os.path.join(d1, 'a.lib'); f2 = os.path.join(d2, 'b.lib')
        with open(f1, 'w', encoding='utf-8') as fh: fh.write(body)
        with open(f2, 'w', encoding='utf-8') as fh: fh.write(body)
        for fmt in ('.include "{p}"', ".include '{p}'", '.include {p}', '.inc {p}', '.lib "{p}" TT', ".lib '{p}' TT", '.lib {p} TT'):
            n1 = gmk_cache.normalize_spice_deck(fmt.format(p=f1) + '\n.end\n')
            n2 = gmk_cache.normalize_spice_deck(fmt.format(p=f2) + '\n.end\n')
            self.assertEqual(n1, n2, fmt)
            self.assertNotIn(f1, n1, fmt)
            self.assertIn('sha256:', n1, fmt)

    def test_get_dir_invalidates_missing_or_truncated_cached_file(self):
        d = gmk_cache.put_dir('unit', 'integ_key', {'out.txt': b'hello world'})
        self.assertIsNotNone(d)
        self.assertEqual(gmk_cache.get_dir('unit', 'integ_key'), d)
        with open(os.path.join(d, 'out.txt'), 'wb') as fh:
            fh.write(b'')
        self.assertIsNone(gmk_cache.get_dir('unit', 'integ_key'))
        os.remove(os.path.join(d, 'out.txt'))
        self.assertIsNone(gmk_cache.get_dir('unit', 'integ_key'))

    def test_cpp_headers_use_relative_path_not_basename(self):
        root = os.path.join(self.td, 'proj')
        os.makedirs(os.path.join(root, 'sub_a'))
        os.makedirs(os.path.join(root, 'sub_b'))
        with open(os.path.join(root, 'sub_a', 'defs.h'), 'w', encoding='utf-8') as fh:
            fh.write('inline int fa() { return 1; }\n')
        with open(os.path.join(root, 'sub_b', 'defs.h'), 'w', encoding='utf-8') as fh:
            fh.write('inline int fb() { return 2; }\n')
        src = os.path.join(root, 'main.cpp')
        with open(src, 'w', encoding='utf-8') as fh:
            fh.write('#include "sub_a/defs.h"\n#include "sub_b/defs.h"\nint main(){return fa()+fb();}\n')
        k1 = gmk_cache.cpp_build_key('g++', ['-O2'], (), src, (root,))
        with open(os.path.join(root, 'sub_a', 'defs.h'), 'w', encoding='utf-8') as fh:
            fh.write('inline int fb() { return 2; }\n')
        with open(os.path.join(root, 'sub_b', 'defs.h'), 'w', encoding='utf-8') as fh:
            fh.write('inline int fa() { return 1; }\n')
        k2 = gmk_cache.cpp_build_key('g++', ['-O2'], (), src, (root,))
        self.assertNotEqual(k1, k2)

    def test_relative_include_with_base_dir_is_cwd_independent(self):
        wd = os.path.join(self.td, 'workdir')
        cwd_a = os.path.join(self.td, 'cwd_a')
        cwd_b = os.path.join(self.td, 'cwd_b')
        os.makedirs(os.path.join(wd, 'models'))
        os.makedirs(cwd_a)
        os.makedirs(cwd_b)
        with open(os.path.join(wd, 'models', 'd.lib'), 'w', encoding='utf-8') as fh:
            fh.write('.model D1 D (IS=1e-14)\n')
        deck = '.include "models/d.lib"\nR1 1 0 10k\n.end\n'
        old_cwd = os.getcwd()
        try:
            os.chdir(cwd_a)
            k1 = gmk_cache.spice_cache_key(deck, ngspice_id='ng1', base_dir=wd)
            n1 = gmk_cache.normalize_spice_deck(deck, base_dir=wd)
            os.chdir(cwd_b)
            k2 = gmk_cache.spice_cache_key(deck, ngspice_id='ng1', base_dir=wd)
            n2 = gmk_cache.normalize_spice_deck(deck, base_dir=wd)
        finally:
            os.chdir(old_cwd)
        self.assertEqual(k1, k2)
        self.assertEqual(n1, n2)
        self.assertIn('sha256:', n1)
        # Also verify content change invalidates key
        with open(os.path.join(wd, 'models', 'd.lib'), 'w', encoding='utf-8') as fh:
            fh.write('.model D1 D (IS=2e-14)\n')
        k3 = gmk_cache.spice_cache_key(deck, ngspice_id='ng1', base_dir=wd)
        self.assertNotEqual(k1, k3)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
