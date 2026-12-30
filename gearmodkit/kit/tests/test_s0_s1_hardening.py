#!/usr/bin/env python3
"""TDD regression tests for S0-S1 and CI hardening fixes:
  1. highway.py: bounded retry (3 attempts) + explicit User-Agent on HTTP fetch; ci.yml Highway cache.
  2. check_sync.si(): case-insensitive MEG suffix (1MEG, 2.2meg, 10MEGohm);
     spice.py: fail closed (rc != 0, no 'None') on unreadable R/C/L values.
  3. sources.py: short --quote (<20 chars) on a >=4000-char page fails loudly (rc != 0, Capture NOT logged)
     instead of silently logging NOT_FOUND.
  4. specs.py: hyphen/space/underscore normalization when matching gear name in source text.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(os.path.dirname(KIT))
TOOLS = os.path.join(KIT, 'tools')
GMK = os.path.join(TOOLS, 'gmk.py')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import check_sync
from gmk import highway, specs


class _FakeResp:
    def __init__(self, data):
        self._data = data

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestHighwayFetchResilience(unittest.TestCase):
    def test_retries_twice_on_urlerror_and_sends_user_agent(self):
        payload = b'// pinned highway test header\n'
        sha = hashlib.sha256(payload).hexdigest()
        seen_ua = []
        calls = {'n': 0}

        def fake_urlopen(req, timeout=60):
            calls['n'] += 1
            if isinstance(req, urllib.request.Request):
                seen_ua.append(req.get_header('User-agent'))
            else:
                seen_ua.append(None)
            if calls['n'] < 3:
                raise urllib.error.URLError('transient network error')
            return _FakeResp(payload)

        td = tempfile.mkdtemp(prefix='gmk_hwy_')
        try:
            env = {
                'XDG_CACHE_HOME': td,
                'LOCALAPPDATA': td,
            }
            with mock.patch.dict(os.environ, env, clear=False):
                os.environ.pop('GMK_HIGHWAY_DIR', None)
                with mock.patch.object(highway, 'FILES', {'hwy/highway.h': sha}):
                    with mock.patch('urllib.request.urlopen', side_effect=fake_urlopen):
                        with mock.patch('time.sleep', return_value=None):
                            d = highway.fetch()
            self.assertEqual(calls['n'], 3, f'expected 3 attempts, got {calls["n"]}')
            self.assertTrue(all(seen_ua), f'expected explicit User-Agent header on all requests, got {seen_ua}')
            self.assertTrue(os.path.isfile(os.path.join(d, 'hwy', 'highway.h')))
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_ci_yml_caches_highway_dir(self):
        ci_path = os.path.join(REPO, '.github', 'workflows', 'ci.yml')
        with open(ci_path, encoding='utf-8') as f:
            txt = f.read()
        self.assertIn('highway', txt.lower())
        self.assertRegex(txt, r'actions/cache@v4[\s\S]{0,200}gmk/highway')


class TestSpiceMegAndFailClosed(unittest.TestCase):
    def test_si_parses_meg_case_insensitive(self):
        self.assertEqual(check_sync.si('1MEG'), 1e6)
        self.assertEqual(check_sync.si('2.2meg'), 2.2e6)
        self.assertEqual(check_sync.si('10MEGohm'), 1e7)

    def test_spice_deck_fails_closed_on_bogus_passive_values(self):
        for ref, typ in [('R_BAD', 'R'), ('C_BAD', 'C'), ('L_BAD', 'L')]:
            with self.subTest(ref=ref, typ=typ):
                td = tempfile.mkdtemp(prefix='gmk_sp_')
                try:
                    net = os.path.join(td, 'bad.net')
                    with open(net, 'w', encoding='utf-8') as f:
                        f.write(f'{ref} {typ} BOGUS 1=A 2=0V\n')
                    r = subprocess.run(
                        [sys.executable, '-I', GMK, 'spice', 'deck', net, '--gnd', '0V'],
                        capture_output=True, text=True,
                    )
                    out = r.stdout + r.stderr
                    self.assertNotEqual(r.returncode, 0, f'{ref} should fail, got rc=0:\n{out}')
                    self.assertNotIn(' None', out, f'{ref} emitted None:\n{out}')
                finally:
                    shutil.rmtree(td, ignore_errors=True)


class TestSourcesShortQuote(unittest.TestCase):
    def test_short_quote_on_large_page_fails_loudly(self):
        filler = ' '.join(f'word{i}' for i in range(900))
        page = f'<html><body><p>Component note: VTL5C3 optocoupler tested.</p><p>{filler}</p></body></html>'
        self.assertGreater(len(page), 4000)

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Type', 'text/html')
                self.end_headers()
                self.wfile.write(page.encode('utf-8'))

        srv = HTTPServer(('127.0.0.1', 0), H)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        td = tempfile.mkdtemp(prefix='gmk_src_')
        try:
            proj = os.path.join(td, 'proj')
            os.makedirs(os.path.join(proj, 'sources'))
            with open(os.path.join(proj, 'DECISIONS.md'), 'w', encoding='utf-8') as f:
                f.write('# Testgear 0.1\n')
            env = dict(os.environ, GMK_WAYBACK=f'http://127.0.0.1:{port}/wb/', NO_PROXY='127.0.0.1', no_proxy='127.0.0.1')
            for k in ('HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy'):
                env.pop(k, None)
            r = subprocess.run(
                [sys.executable, '-X', 'utf8', '-I', GMK, 'sources', 'fetch', 'datasheet',
                 f'http://127.0.0.1:{port}/page?kw=NONEXISTENTKW', '--quote', 'VTL5C3', '--root', proj],
                capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, timeout=30,
            )
            out = r.stdout + r.stderr
            self.assertNotEqual(r.returncode, 0, f'expected rc != 0 for len(--quote)<20, got rc=0:\n{out}')
            self.assertIn('Capture NOT logged', out, f'expected Capture NOT logged:\n{out}')
            self.assertNotIn('NOT_FOUND', out, f'should not emit NOT_FOUND:\n{out}')
            log_path = os.path.join(proj, 'sources', 'search_log.tsv')
            if os.path.isfile(log_path):
                with open(log_path, encoding='utf-8') as f:
                    rows = [l for l in f.read().splitlines() if l.strip() and not l.startswith('#')]
                self.assertEqual(rows, [], f'expected no logged rows, got: {rows}')
        finally:
            srv.shutdown()
            shutil.rmtree(td, ignore_errors=True)


class TestSpecsGearNameNorm(unittest.TestCase):
    def test_gear_name_matches_with_hyphen_or_space(self):
        td = tempfile.mkdtemp(prefix='gmk_spec_')
        try:
            os.makedirs(os.path.join(td, 'sources'))
            with open(os.path.join(td, 'DECISIONS.md'), 'w', encoding='utf-8') as f:
                f.write('# LA2A\n\n## Gate\n\n- sources: sources/manifest.tsv\n- targets: targets.tsv\n')
            s1_path = os.path.join(td, 'sources', 'S001.txt')
            content = 'Model LA-2A\nFrequency response: 20Hz - 20kHz +/- 0.5dB\n'
            with open(s1_path, 'w', encoding='utf-8') as f:
                f.write(content)
            r = subprocess.run(
                [sys.executable, '-X', 'utf8', '-I', GMK, 'sources', 'add', 'S001', 'sources/S001.txt', '--page', '1', '--root', td],
                capture_output=True, text=True,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            unread = []
            specs.printed_specs(td, unread)
            self.assertFalse(
                any('does not name LA2A' in u for u in unread),
                f'S001 was wrongly skipped for hyphenated gear name: {unread}',
            )
        finally:
            shutil.rmtree(td, ignore_errors=True)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
