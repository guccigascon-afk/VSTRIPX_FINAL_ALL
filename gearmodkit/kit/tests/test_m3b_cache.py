#!/usr/bin/env python3
"""TDD unit tests for Wave 5 Workstream C: gmk/cache.py (4 refuted traps) + spice.py normalization."""
import concurrent.futures
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(TESTS_DIR)
TOOLS_DIR = os.path.join(KIT_DIR, 'tools')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import cache as gmk_cache
from gmk import core as gmk_core
from gmk import spice as gmk_spice


def _proc_pool_worker(args):
    """Module-level pickleable worker for cross-process cache race stress."""
    cache_root_path, tools_dir, ns, key, idx = args
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    os.environ['GMK_CACHE_DIR'] = cache_root_path
    os.environ.pop('GMK_NO_CACHE', None)
    from gmk import cache as worker_cache

    payload = f'race-payload-{idx:02d}'.encode('utf-8')
    res = worker_cache.put_dir(ns, key, {'data.bin': payload})
    if res is None:
        raise RuntimeError(f'worker {idx}: put_dir returned None for {ns}/{key}')
    got = worker_cache.get_dir(ns, key, required=('data.bin',))
    if got != res:
        raise RuntimeError(f'worker {idx}: get_dir returned {got!r}, expected {res!r}')
    with open(os.path.join(got, 'data.bin'), 'rb') as fh:
        observed = fh.read()
    if not observed.startswith(b'race-payload-') or len(observed) != len(payload):
        raise RuntimeError(f'worker {idx}: corrupt payload {observed!r}')
    return got, observed


def _load_mutated_cache_module(mod_name, src_text, td):
    mod_path = os.path.join(td, f'{mod_name}.py')
    with open(mod_path, 'w', encoding='utf-8') as fh:
        fh.write(src_text)
    spec = importlib.util.spec_from_file_location(mod_name, mod_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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
        with open(m1, 'w', encoding='utf-8') as fh:
            fh.write(lib_txt)
        with open(m2, 'w', encoding='utf-8') as fh:
            fh.write(lib_txt)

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
        with open(os.path.join(d1, 'helper.h'), 'w', encoding='utf-8') as fh:
            fh.write(hdr)
        with open(os.path.join(d2, 'helper.h'), 'w', encoding='utf-8') as fh:
            fh.write(hdr)
        s1 = os.path.join(d1, 'a.cpp')
        s2 = os.path.join(d2, 'b.cpp')
        with open(s1, 'w', encoding='utf-8') as fh:
            fh.write(src)
        with open(s2, 'w', encoding='utf-8') as fh:
            fh.write(src)

        k1 = gmk_cache.cpp_build_key('g++', ['-O2'], (), s1, (d1,))
        k2 = gmk_cache.cpp_build_key('g++', ['-O2'], (), s2, (d2,))
        self.assertEqual(k1, k2)

        # Changing header content must invalidate key
        with open(os.path.join(d2, 'helper.h'), 'w', encoding='utf-8') as fh:
            fh.write('inline int add1(int x) { return x + 2; }\n')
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

    def test_angle_bracket_include_in_include_dirs_invalidates_key(self):
        inc_dir = os.path.join(self.td, 'third_party')
        hwy_dir = os.path.join(inc_dir, 'hwy')
        os.makedirs(hwy_dir)
        hdr_p = os.path.join(hwy_dir, 'fake_hwy.h')
        with open(hdr_p, 'w', encoding='utf-8') as fh:
            fh.write('#define FAKE_HWY_VER 1\n')
        src_p = os.path.join(self.td, 'main.cpp')
        with open(src_p, 'w', encoding='utf-8') as fh:
            fh.write('#include <hwy/fake_hwy.h>\n#include <cstdio>\nint main(){return 0;}\n')
        old_key = gmk_cache.cpp_build_key('g++', ['-O0'], (), src_p, (inc_dir,))
        with open(hdr_p, 'w', encoding='utf-8') as fh:
            fh.write('#define FAKE_HWY_VER 2\n')
        new_key = gmk_cache.cpp_build_key('g++', ['-O0'], (), src_p, (inc_dir,))
        self.assertNotEqual(old_key, new_key)

    def test_corrupt_final_dir_self_heals_on_put_dir(self):
        import json
        # (a) Incomplete final_dir with no _READY marker
        ns_dir = os.path.join(gmk_cache.cache_root(), 'unit')
        dir_a = os.path.join(ns_dir, 'corrupt_no_ready')
        os.makedirs(dir_a)
        with open(os.path.join(dir_a, 'out.txt'), 'wb') as fh:
            fh.write(b'partial')
        self.assertIsNone(gmk_cache.get_dir('unit', 'corrupt_no_ready'))
        res_a = gmk_cache.put_dir('unit', 'corrupt_no_ready', {'out.txt': b'good-payload-a'})
        self.assertEqual(res_a, dir_a)
        self.assertEqual(gmk_cache.get_dir('unit', 'corrupt_no_ready'), dir_a)
        with open(os.path.join(dir_a, 'out.txt'), 'rb') as fh:
            self.assertEqual(fh.read(), b'good-payload-a')

        # (b) Truncated file whose SHA-256 does not match _READY
        dir_b = os.path.join(ns_dir, 'corrupt_bad_sha')
        os.makedirs(dir_b)
        with open(os.path.join(dir_b, 'out.txt'), 'wb') as fh:
            fh.write(b'bad')
        with open(os.path.join(dir_b, '_READY'), 'w', encoding='utf-8') as fh:
            json.dump({'v': 1, 'files': {'out.txt': {'size': 14, 'sha256': '0' * 64}}}, fh)
        self.assertIsNone(gmk_cache.get_dir('unit', 'corrupt_bad_sha'))
        res_b = gmk_cache.put_dir('unit', 'corrupt_bad_sha', {'out.txt': b'good-payload-b'})
        self.assertEqual(res_b, dir_b)
        self.assertEqual(gmk_cache.get_dir('unit', 'corrupt_bad_sha'), dir_b)
        with open(os.path.join(dir_b, 'out.txt'), 'rb') as fh:
            self.assertEqual(fh.read(), b'good-payload-b')

    def test_process_pool_8_worker_race_stress(self):
        import json
        root = gmk_cache.cache_root()
        # (a) 24 tasks across 8 workers hammering the SAME fresh key
        fresh_key = 'race_fresh_key'
        args_a = [(root, TOOLS_DIR, 'stress', fresh_key, i) for i in range(24)]
        with concurrent.futures.ProcessPoolExecutor(max_workers=8) as ex:
            results_a = list(ex.map(_proc_pool_worker, args_a))
        self.assertEqual(len(results_a), 24)
        final_a = gmk_cache.get_dir('stress', fresh_key, required=('data.bin',))
        self.assertIsNotNone(final_a)
        with open(os.path.join(final_a, 'data.bin'), 'rb') as fh:
            final_bytes_a = fh.read()
        self.assertTrue(final_bytes_a.startswith(b'race-payload-'))
        for got_dir, observed in results_a:
            self.assertEqual(got_dir, final_a)
            self.assertTrue(observed.startswith(b'race-payload-'))

        # (b) 24 tasks across 8 workers hammering a pre-corrupted key concurrently
        corrupt_key = 'race_corrupt_key'
        corrupt_dir = os.path.join(root, 'stress', corrupt_key)
        os.makedirs(corrupt_dir)
        with open(os.path.join(corrupt_dir, 'data.bin'), 'wb') as fh:
            fh.write(b'trunc')
        with open(os.path.join(corrupt_dir, '_READY'), 'w', encoding='utf-8') as fh:
            json.dump({'v': 1, 'files': {'data.bin': {'size': 15, 'sha256': 'f' * 64}}}, fh)
        args_b = [(root, TOOLS_DIR, 'stress', corrupt_key, i) for i in range(24)]
        with concurrent.futures.ProcessPoolExecutor(max_workers=8) as ex:
            results_b = list(ex.map(_proc_pool_worker, args_b))
        self.assertEqual(len(results_b), 24)
        final_b = gmk_cache.get_dir('stress', corrupt_key, required=('data.bin',))
        self.assertIsNotNone(final_b)
        with open(os.path.join(final_b, 'data.bin'), 'rb') as fh:
            final_bytes_b = fh.read()
        self.assertTrue(final_bytes_b.startswith(b'race-payload-'))
        for got_dir, observed in results_b:
            self.assertEqual(got_dir, final_b)
            self.assertTrue(observed.startswith(b'race-payload-'))

    def test_one_byte_gmk_dk_runtime_invalidation_end_to_end(self):
        real_hdr = os.path.join(KIT_DIR, 'templates', 'gmk_dk_runtime.h')
        if not os.path.isfile(real_hdr):
            self.skipTest('gmk_dk_runtime.h not found')
        work = os.path.join(self.td, 'dk_e2e')
        os.makedirs(work)
        hdr_copy = os.path.join(work, 'gmk_dk_runtime.h')
        shutil.copy2(real_hdr, hdr_copy)
        src = os.path.join(work, 'smoke.cpp')
        with open(src, 'w', encoding='utf-8') as fh:
            fh.write(
                '#define GMK_DEV_MASK 1u\n'
                '#define GMK_DK_NV_ONLY 1\n'
                '#include "gmk_dk_runtime.h"\n'
                'int main(){ return 0; }\n'
            )
        out1 = os.path.join(work, 'b1')
        out2 = os.path.join(work, 'b2')
        out3 = os.path.join(work, 'b3')
        out4 = os.path.join(work, 'b4')

        rc1, log1, _ = gmk_core.build_cpp(src, out1, include=(work,), opt='-O0')
        if rc1 is None:
            self.skipTest(log1)
        self.assertEqual(rc1, 0, log1)

        with mock.patch.object(gmk_core, 'run_cmd', side_effect=AssertionError('must hit cache')):
            rc2, log2, _ = gmk_core.build_cpp(src, out2, include=(work,), opt='-O0')
        self.assertEqual(rc2, 0, log2)

        old_key = gmk_cache.cpp_build_key('cc', ['-std=c++17', '-O0'], (), src, (work,))
        with open(hdr_copy, 'rb') as fh:
            orig_bytes = fh.read()
        idx = orig_bytes.index(b'Part A')
        mut_bytes = orig_bytes[:idx] + b'p' + orig_bytes[idx + 1:]
        self.assertEqual(len(orig_bytes), len(mut_bytes))
        self.assertEqual(sum(a != b for a, b in zip(orig_bytes, mut_bytes)), 1)
        with open(hdr_copy, 'wb') as fh:
            fh.write(mut_bytes)
        new_key = gmk_cache.cpp_build_key('cc', ['-std=c++17', '-O0'], (), src, (work,))
        self.assertNotEqual(old_key, new_key)

        with mock.patch.object(gmk_core, 'run_cmd', wraps=gmk_core.run_cmd) as spy:
            rc3, log3, _ = gmk_core.build_cpp(src, out3, include=(work,), opt='-O0')
        self.assertEqual(rc3, 0, log3)
        self.assertEqual(spy.call_count, 1)

        with mock.patch.object(gmk_core, 'run_cmd', side_effect=AssertionError('must hit cache after mutation')):
            rc4, log4, _ = gmk_core.build_cpp(src, out4, include=(work,), opt='-O0')
        self.assertEqual(rc4, 0, log4)

    def test_gmk_no_cache_bit_exact_parity(self):
        # 1. real ngspice parity (skip cleanly if missing)
        if gmk_spice.ngspice_bin() is not None:
            deck = (
                '* gmk cache parity divider\n'
                'V1 in 0 DC 10\n'
                'R1 in out 10k\n'
                'R2 out 0 10k\n'
                '.op\n'
                '.control\n'
                'run\n'
                'print v(out)\n'
                'quit\n'
                '.endc\n'
                '.end\n'
            )
            os.environ.pop('GMK_NO_CACHE', None)
            out_cold = gmk_spice.run_ngspice(deck)
            with mock.patch.object(gmk_spice, 'run_cmd', side_effect=AssertionError('must hit cache')):
                out_warm = gmk_spice.run_ngspice(deck)
            os.environ['GMK_NO_CACHE'] = '1'
            try:
                with mock.patch.object(gmk_spice, 'run_cmd', wraps=gmk_spice.run_cmd) as spy_sp:
                    out_nc = gmk_spice.run_ngspice(deck)
                self.assertEqual(spy_sp.call_count, 1)
            finally:
                os.environ.pop('GMK_NO_CACHE', None)
            self.assertEqual(out_cold, out_warm)
            self.assertEqual(out_cold, out_nc)

        # 2. real build_cpp parity
        work = os.path.join(self.td, 'cpp_parity')
        os.makedirs(work)
        src = os.path.join(work, 'p.cpp')
        with open(src, 'w', encoding='utf-8') as fh:
            fh.write('#include <cstdio>\nint main(){ std::printf("GMK_CACHE_PARITY_OK\\n"); return 0; }\n')
        b_cold = os.path.join(work, 'cold')
        b_warm = os.path.join(work, 'warm')
        b_nc = os.path.join(work, 'nc')

        rc1, log1, _ = gmk_core.build_cpp(src, b_cold, opt='-O0')
        if rc1 is None:
            self.skipTest(log1)
        self.assertEqual(rc1, 0, log1)
        with mock.patch.object(gmk_core, 'run_cmd', side_effect=AssertionError('must hit cache')):
            rc2, log2, _ = gmk_core.build_cpp(src, b_warm, opt='-O0')
        self.assertEqual(rc2, 0, log2)
        os.environ['GMK_NO_CACHE'] = '1'
        try:
            with mock.patch.object(gmk_core, 'run_cmd', wraps=gmk_core.run_cmd) as spy_cc:
                rc3, log3, _ = gmk_core.build_cpp(src, b_nc, opt='-O0')
            self.assertEqual(spy_cc.call_count, 1)
        finally:
            os.environ.pop('GMK_NO_CACHE', None)
        self.assertEqual(rc3, 0, log3)

        outs = []
        for bp in (b_cold, b_warm, b_nc):
            exe = bp + ('.exe' if os.name == 'nt' and not bp.lower().endswith('.exe') else '')
            cp = subprocess.run([exe], capture_output=True, check=True)
            outs.append(cp.stdout)
        self.assertEqual(outs, [b'GMK_CACHE_PARITY_OK\n'] * 3)

    def test_gate3_cache_mutations_killed(self):
        cache_py = os.path.join(TOOLS_DIR, 'gmk', 'cache.py')
        with open(cache_py, 'r', encoding='utf-8') as fh:
            orig_src = fh.read()

        with tempfile.TemporaryDirectory(prefix='gmk_cache_mut_') as mtd:
            # M1: disable SHA-256 verification in _ready_ok
            m1_target = "if _sha256_file(fp) != rec.get('sha256'):"
            self.assertIn(m1_target, orig_src)
            m1 = _load_mutated_cache_module('cache_m1', orig_src.replace(m1_target, 'if False:', 1), mtd)
            d1 = gmk_cache.put_dir('mut', 'm1_key', {'a.bin': b'12345678'})
            with open(os.path.join(d1, 'a.bin'), 'wb') as fh:
                fh.write(b'87654321')  # same length, wrong SHA-256
            self.assertIsNone(gmk_cache.get_dir('mut', 'm1_key'))
            self.assertIsNotNone(m1.get_dir('mut', 'm1_key'))  # KILLED

            # M2: disable .include path normalization in normalize_spice_deck
            m2_target = 'm_inc = _INCLUDE_SPICE_RE.match(line)'
            self.assertIn(m2_target, orig_src)
            m2 = _load_mutated_cache_module('cache_m2', orig_src.replace(m2_target, 'm_inc = None', 1), mtd)
            da = os.path.join(mtd, 'da'); db = os.path.join(mtd, 'db')
            os.makedirs(da); os.makedirs(db)
            fa = os.path.join(da, 'm.lib'); fb = os.path.join(db, 'm.lib')
            with open(fa, 'w', encoding='utf-8') as fh:
                fh.write('.model D1 D (IS=1e-14)\n')
            with open(fb, 'w', encoding='utf-8') as fh:
                fh.write('.model D1 D (IS=1e-14)\n')
            deck_a = f'.include "{fa}"\nR1 1 0 10k\n.end\n'
            deck_b = f'.include "{fb}"\nR1 1 0 10k\n.end\n'
            self.assertEqual(gmk_cache.spice_cache_key(deck_a), gmk_cache.spice_cache_key(deck_b))
            self.assertNotEqual(m2.spice_cache_key(deck_a), m2.spice_cache_key(deck_b))  # KILLED

            # M3: disable header hashing loop in cpp_build_key
            m3_target = 'for name, digest in sorted(hdrs):'
            self.assertIn(m3_target, orig_src)
            m3 = _load_mutated_cache_module('cache_m3', orig_src.replace(m3_target, 'for name, digest in ():', 1), mtd)
            hc = os.path.join(mtd, 'inc_m3')
            os.makedirs(hc)
            hp = os.path.join(hc, 'h.h')
            sp = os.path.join(hc, 's.cpp')
            with open(hp, 'w', encoding='utf-8') as fh:
                fh.write('int x = 1;\n')
            with open(sp, 'w', encoding='utf-8') as fh:
                fh.write('#include "h.h"\nint main(){return 0;}\n')
            k_live_1 = gmk_cache.cpp_build_key('g++', ['-O0'], (), sp, (hc,))
            k_mut_1 = m3.cpp_build_key('g++', ['-O0'], (), sp, (hc,))
            with open(hp, 'w', encoding='utf-8') as fh:
                fh.write('int x = 2;\n')
            k_live_2 = gmk_cache.cpp_build_key('g++', ['-O0'], (), sp, (hc,))
            k_mut_2 = m3.cpp_build_key('g++', ['-O0'], (), sp, (hc,))
            self.assertNotEqual(k_live_1, k_live_2)
            self.assertEqual(k_mut_1, k_mut_2)  # KILLED

    def test_unwritable_or_file_cache_dir_degrades_gracefully(self):
        # (a) GMK_CACHE_DIR points to an existing regular file
        cache_file = os.path.join(self.td, 'not_a_dir')
        with open(cache_file, 'wb') as fh:
            fh.write(b'x')
        os.environ['GMK_CACHE_DIR'] = cache_file
        self.assertIsNone(gmk_cache.get_dir('unit', 'k_file'))
        self.assertIsNone(gmk_cache.put_dir('unit', 'k_file', {'out.txt': b'hello'}))

        # (b) GMK_CACHE_DIR under a 0o555 read-only directory (skip as root)
        if hasattr(os, 'geteuid') and os.geteuid() == 0:
            return
        ro_parent = os.path.join(self.td, 'ro_parent')
        os.makedirs(ro_parent)
        os.chmod(ro_parent, 0o555)
        try:
            os.environ['GMK_CACHE_DIR'] = os.path.join(ro_parent, 'sub_cache')
            self.assertIsNone(gmk_cache.get_dir('unit', 'k_ro'))
            self.assertIsNone(gmk_cache.put_dir('unit', 'k_ro', {'out.txt': b'hello'}))
        finally:
            os.chmod(ro_parent, 0o755)

    def test_windows_key_lock_does_not_grow_lock_file(self):
        import types
        calls = []

        def fake_locking(fd, mode, nbytes):
            calls.append((mode, nbytes))

        fake_msvcrt = types.SimpleNamespace(LK_LOCK=1, LK_UNLCK=2, locking=fake_locking)
        ns_dir = os.path.join(self.td, 'win_ns')
        os.makedirs(ns_dir)
        with mock.patch.dict(sys.modules, {'msvcrt': fake_msvcrt}), \
             mock.patch.object(gmk_cache.os, 'name', 'nt'):
            for _ in range(5):
                with gmk_cache._key_lock(ns_dir, 'win_key'):
                    pass
        lock_files = [fn for fn in os.listdir(ns_dir) if fn.startswith('.lock_')]
        self.assertEqual(len(lock_files), 1)
        lock_size = os.path.getsize(os.path.join(ns_dir, lock_files[0]))
        self.assertEqual(lock_size, 1, f'expected 1-byte lock file, got {lock_size} bytes')
        self.assertEqual(len(calls), 10)  # 5 lock + 5 unlock

    def test_symlink_cycle_terminates_via_realpath_without_duplicates(self):
        cyc = os.path.join(self.td, 'cyc')
        os.makedirs(cyc)
        loop = os.path.join(cyc, 'loop')
        try:
            os.symlink('.', loop)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f'symlink unsupported: {exc}')
        a_h = os.path.join(cyc, 'a.h')
        with open(a_h, 'w', encoding='utf-8') as fh:
            fh.write('#include "loop/a.h"\nint a = 1;\n')
        src = os.path.join(cyc, 's.cpp')
        with open(src, 'w', encoding='utf-8') as fh:
            fh.write('#include "a.h"\nint main(){return a;}\n')
        items = gmk_cache._collect_local_headers(a_h, (cyc,))
        self.assertEqual(len(items), 1, f'expected 1 header entry, got {len(items)}')
        key = gmk_cache.cpp_build_key('g++', ['-O0'], (), src, (cyc,))
        self.assertEqual(len(key), 64)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
