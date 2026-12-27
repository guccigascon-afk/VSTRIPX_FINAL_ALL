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


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
