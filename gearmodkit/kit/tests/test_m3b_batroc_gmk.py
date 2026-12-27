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
        text = open(agents_path, encoding='utf-8').read()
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
        text = open(tools_path, encoding='utf-8').read()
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
            open(ev, 'w', encoding='utf-8').write(content)
            h = hashlib.sha256(content.encode('utf-8')).hexdigest()
            log = os.path.join(td, 'sources', 'search_log.tsv')
            open(log, 'w', encoding='utf-8').write(
                f'S001\trepo\tgrep:test\tOPENED\t2026-12-27\tsources/ev/S001.txt\t{h}\tFOUND\ttool=kit-grep\n'
            )
            n, bad = gmk_sources._sources_audit(td)
            self.assertEqual(n, 1)
            self.assertIsInstance(bad, list)
        finally:
            shutil.rmtree(td, ignore_errors=True)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
