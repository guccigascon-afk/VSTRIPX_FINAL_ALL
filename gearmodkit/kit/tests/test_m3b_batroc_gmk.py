#!/usr/bin/env python3
"""TDD unit tests for Wave 5 Workstream A: BATROC-GMK 5-Hop in AGENTS.md + sources.py + TOOLS.md."""
import hashlib
import os
import re
import shutil
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(TESTS_DIR)
TOOLS_DIR = os.path.join(KIT_DIR, 'tools')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from gmk import sources as gmk_sources


class TestBatrocAgentsDoc(unittest.TestCase):
    def test_agents_has_batroc_5hop_between_line_14_and_16_no_vendor_tools(self):
        agents_path = os.path.join(KIT_DIR, 'AGENTS.md')
        with open(agents_path, encoding='utf-8') as fh:
            text = fh.read()
        self.assertIn('BATROC-GMK', text)
        self.assertIn('TOOLS.md', text)
        self.assertIn('gmk.py tools', text)
        self.assertIsNone(
            re.search(r'pdf-reading|mcp__|WebFetch', text),
            'AGENTS.md must not contain vendor-only tool strings',
        )
        idx_tool6 = text.index('6. **Tool có sẵn trước:**')
        idx_batroc = text.index('BATROC-GMK')
        idx_anti = text.index('## Kỷ luật bằng chứng')
        self.assertLess(idx_tool6, idx_batroc)
        self.assertLess(idx_batroc, idx_anti)

    def test_tools_md_has_s5_soul_gap_falsify_only(self):
        tools_path = os.path.join(KIT_DIR, 'TOOLS.md')
        with open(tools_path, encoding='utf-8') as fh:
            text = fh.read()
        for token in ('SignalTrain', 'Aalto Tape', 'TONE3000', 'NeuralAmpModelerCore'):
            self.assertIn(token, text)
        self.assertIsNone(
            re.search(r'pdf-reading|mcp__|WebFetch', text),
            'TOOLS.md must not contain vendor-only tool strings',
        )


class TestBatrocGates(unittest.TestCase):
    def test_batroc_gates_callable_and_detects_all_4_gates(self):
        self.assertTrue(hasattr(gmk_sources, '_batroc_gates'))
        # 1. GATE_NO_FLAT_SURRENDER: all OPENED rows NOT_FOUND across <3 classes
        rows_surrender = [
            dict(ln=1, sid='S001', cls='web', q='https://example.com/a', act='OPENED', res='NOT_FOUND', note='tool=kit-fetch', body='nothing here'),
        ]
        hits = gmk_sources._batroc_gates(rows_surrender, strict=True)
        self.assertTrue(any('GATE_NO_FLAT_SURRENDER' in h for h in hits), hits)

        # 2. GATE_DEALER_BLURB_SKEPTICISM: FOUND only from dealer/retailer URL without primary source
        rows_dealer = [
            dict(ln=1, sid='S001', cls='web', q='https://www.sweetwater.com/store/detail/1176', act='OPENED', res='FOUND', note='tool=kit-fetch', body='Warm vintage sound, buy now!'),
        ]
        hits = gmk_sources._batroc_gates(rows_dealer, strict=True)
        self.assertTrue(any('GATE_DEALER_BLURB_SKEPTICISM' in h for h in hits), hits)

        # 3. GATE_LINEAGE_INDEPENDENCE: 2+ FOUND rows from same host / single lineage
        rows_lineage = [
            dict(ln=1, sid='S001', cls='bench', q='https://samehost.org/p1', act='OPENED', res='FOUND', note='tool=kit-fetch', body='THD 0.1% at 1kHz'),
            dict(ln=2, sid='S002', cls='web', q='https://samehost.org/p2', act='OPENED', res='FOUND', note='tool=kit-fetch', body='THD 0.1% at 1kHz'),
        ]
        hits = gmk_sources._batroc_gates(rows_lineage, strict=True)
        self.assertTrue(any('GATE_LINEAGE_INDEPENDENCE' in h for h in hits), hits)

        # 4. GATE_CONNECTOR_FALLBACK: BLOCKED row with no fallback OPENED/browser/archive
        rows_blocked = [
            dict(ln=1, sid='S001', cls='designer-forum', q='https://groupdiy.com/t/1', act='BLOCKED', res='-', note='tool=kit-fetch', body='status=BLOCKED 403'),
        ]
        hits = gmk_sources._batroc_gates(rows_blocked, strict=True)
        self.assertTrue(any('GATE_CONNECTOR_FALLBACK' in h for h in hits), hits)

    def test_sources_audit_collects_rows_without_nameerror(self):
        td = tempfile.mkdtemp(prefix='gmk_batroc_')
        try:
            os.makedirs(os.path.join(td, 'sources', 'ev'), exist_ok=True)
            ev = os.path.join(td, 'sources', 'ev', 'S001.txt')
            content = '$ grep -rniE "test" docs\ndocs/a.md:1:test\n'
            with open(ev, 'w', encoding='utf-8') as fh:
                fh.write(content)
            h = hashlib.sha256(content.encode('utf-8')).hexdigest()
            log = os.path.join(td, 'sources', 'search_log.tsv')
            with open(log, 'w', encoding='utf-8') as fh:
                fh.write(
                    f'S001\trepo\tgrep:test\tOPENED\t2026-12-27\tsources/ev/S001.txt\t{h}\tFOUND\ttool=kit-grep\n'
                )
            n, bad = gmk_sources._sources_audit(td)
            self.assertEqual(n, 1)
            self.assertIsInstance(bad, list)
        finally:
            shutil.rmtree(td, ignore_errors=True)


    def test_sources_audit_batroc_strict_flag_and_default_warn(self):
        import subprocess
        td = tempfile.mkdtemp(prefix='gmk_batroc_strict_')
        try:
            os.makedirs(os.path.join(td, 'sources', 'ev'), exist_ok=True)
            body = '# source: https://samehost.org/p1\n# body_sha=' + hashlib.sha256(b'THD 0.1% at 1kHz').hexdigest() + '\n# ---\nTHD 0.1% at 1kHz\n'
            ev1 = os.path.join(td, 'sources', 'ev', 'S001.txt')
            ev2 = os.path.join(td, 'sources', 'ev', 'S002.txt')
            with open(ev1, 'w', encoding='utf-8') as fh: fh.write(body)
            with open(ev2, 'w', encoding='utf-8') as fh: fh.write(body.replace('p1', 'p2'))
            with open(ev1, 'rb') as fh: h1 = hashlib.sha256(fh.read()).hexdigest()
            with open(ev2, 'rb') as fh: h2 = hashlib.sha256(fh.read()).hexdigest()
            with open(os.path.join(td, 'sources', 'search_log.tsv'), 'w', encoding='utf-8') as fh:
                fh.write(
                    f'S001\tbench\thttps://samehost.org/p1\tOPENED\t2026-12-27\tsources/ev/S001.txt\t{h1}\tFOUND\ttool=kit-fetch\n'
                    f'S002\tweb\thttps://samehost.org/p2\tOPENED\t2026-12-27\tsources/ev/S002.txt\t{h2}\tFOUND\ttool=kit-fetch\n'
                )
            _, bad_default = gmk_sources._sources_audit(td)
            self.assertFalse(any('GATE_LINEAGE_INDEPENDENCE' in b for b in bad_default), bad_default)
            _, bad_strict = gmk_sources._sources_audit(td, batroc_strict=True)
            self.assertTrue(any('GATE_LINEAGE_INDEPENDENCE' in b for b in bad_strict), bad_strict)
            gmk_py = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'tools', 'gmk.py'))
            r_def = subprocess.run([sys.executable, '-X', 'utf8', '-I', gmk_py, 'sources', 'audit', '--root', td],
                                   capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertIn('WARN GATE_LINEAGE_INDEPENDENCE', r_def.stdout)
            r_str = subprocess.run([sys.executable, '-X', 'utf8', '-I', gmk_py, 'sources', 'audit', '--batroc-strict', '--root', td],
                                   capture_output=True, text=True, encoding='utf-8', errors='replace')
            self.assertEqual(r_str.returncode, 1)
            self.assertIn('FAIL GATE_LINEAGE_INDEPENDENCE', r_str.stdout)
        finally:
            shutil.rmtree(td, ignore_errors=True)

if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
