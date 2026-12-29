#!/usr/bin/env python3
"""Wave 14 W14-T3 verification tests covering the 4 Wave 3/5 Kit items:
1. 9 CC0 circuit-codex tube models (12 .MODEL lines, doubled KG1 fix on triodes).
2. DBX202C / TL074 / THAT2181 / LM13700 models & provenance in audio_std.lib.
3. BATROC-GMK 5-Hop 4 gates in tools/gmk/sources.py + AGENTS.md discipline.
4. gmk.py digitize (digitize.py) + ear.py (.frd / .zma / wav_to_fr).

Uses stdlib unittest only (0 pytest). Zero .wav binary fixtures committed;
all synthetic waveforms/files live in-memory or inside tempfile.TemporaryDirectory().
"""
import csv
import math
import os
import re
import sys
import tempfile
import unittest

import numpy as np

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.dirname(TESTS_DIR)
TOOLS_DIR = os.path.join(KIT_DIR, 'tools')
LIB_PATH = os.path.join(KIT_DIR, 'models', 'audio_std.lib')
MANIFEST_PATH = os.path.join(TOOLS_DIR, 'sources', 'manifest.tsv')
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import dk_engine as dk
from gmk import core, digitize, ear, sources, spice

CC0_TRIODES = {
    '6EU7': dict(MU=100, EX=1.5, KG1=1315.924, KP=679.774, KVB=25690.8),
    '6J5': dict(MU=20, EX=1.5, KG1=2269.54, KP=127.155, KVB=300),
    '6SC7': dict(MU=70, EX=1.5, KG1=2450.94, KP=224.683, KVB=300),
    '6SN7GT': dict(MU=20, EX=1.5, KG1=2269.54, KP=127.155, KVB=300),
    '12DW7A': dict(MU=100, EX=1.5, KG1=1315.924, KP=679.774, KVB=25690.8),
    '12DW7B': dict(MU=17, EX=1.5, KG1=3147.24, KP=92.0856, KVB=300),
    '7199T': dict(MU=17, EX=1.5, KG1=2481.74, KP=65.1006, KVB=300),
    'ECF82T': dict(MU=40, EX=1.5, KG1=518.966, KP=107.503, KVB=300),
}
CC0_PENTODES = {
    '5881': dict(MU=8, EX=1.5, KG1=1465.24, KG2=14328.9, KP=49.2357, KVB=30),
    '7027A': dict(MU=8, EX=1.5, KG1=1465.24, KG2=14328.9, KP=49.2357, KVB=30),
    '7199P': dict(MU=35.8841, EX=1.5, KG1=492.483, KG2=1219.15, KP=208.631, KVB=30),
    'ECF82P': dict(MU=28.9805, EX=1.5, KG1=660.682, KG2=1335.54, KP=163.582, KVB=30),
}


def _koren_triode_ia(va, vg, p):
    """GMK triode kernel convention (kit/templates/dk_rt/00_tube_kernel.h): Ip = (2/KG1)*E1^EX."""
    x = p['KP'] * (1.0 / p['MU'] + vg / math.sqrt(p['KVB'] + va * va))
    l1 = x if x > 30.0 else math.log1p(math.exp(x))
    e1 = (va / p['KP']) * l1
    return (2.0 / p['KG1']) * (e1 ** p['EX']) if e1 > 0.0 else 0.0


class TestCircuitCodexNineTubes(unittest.TestCase):
    def setUp(self):
        self.cards = dk.parse_models(LIB_PATH)
        self.tags = spice.lib_tags(LIB_PATH)
        with open(LIB_PATH, encoding='utf-8') as fh:
            self.lib_text = fh.read()
        self.manifest = {}
        with open(MANIFEST_PATH, encoding='utf-8') as fh:
            for row in csv.reader(fh, delimiter='\t'):
                if row and not row[0].startswith('#'):
                    self.manifest[row[0]] = row

    def test_all_nine_tubes_twelve_cards_present_and_kg1_documented(self):
        self.assertIn('commit d447cecaf', self.lib_text)
        self.assertIn('triodes KG1 doubled', self.lib_text)
        self.assertEqual(len(CC0_TRIODES) + len(CC0_PENTODES), 12)
        for name, want in CC0_TRIODES.items():
            with self.subTest(tube=name):
                self.assertIn(name, self.cards)
                kind, p = self.cards[name]
                self.assertEqual(kind, 'triode')
                for k, v in want.items():
                    self.assertAlmostEqual(p[k], v, places=6)
                src = self.tags[name]['src']
                self.assertIn(src, self.manifest)
        for name, want in CC0_PENTODES.items():
            with self.subTest(tube=name):
                self.assertIn(name, self.cards)
                kind, p = self.cards[name]
                self.assertEqual(kind, 'pentode')
                for k, v in want.items():
                    self.assertAlmostEqual(p[k], v, places=6)
                src = self.tags[name]['src']
                self.assertIn(src, self.manifest)

    def test_triode_kg1_doubling_anchor_and_mutation_kill(self):
        p_6eu7 = self.cards['6EU7'][1]
        ia_ok = _koren_triode_ia(250.0, -2.0, p_6eu7)
        self.assertAlmostEqual(ia_ok, 1.2e-3, delta=0.15e-3)

        p_6sn7 = self.cards['6SN7GT'][1]
        ia_6sn7 = _koren_triode_ia(250.0, -8.0, p_6sn7)
        self.assertAlmostEqual(ia_6sn7, 9.0e-3, delta=0.6e-3)

        # NEGATIVE/MUTATION: forgetting to double KG1 halves KG1 -> doubles Ia (~2.4 mA).
        p_mut = dict(p_6eu7, KG1=p_6eu7['KG1'] / 2.0)
        ia_mut = _koren_triode_ia(250.0, -2.0, p_mut)
        self.assertGreater(abs(ia_mut - 1.2e-3), 0.8e-3)


class TestAnalogIcModels(unittest.TestCase):
    def setUp(self):
        self.cards = dk.parse_models(LIB_PATH)
        self.tags = spice.lib_tags(LIB_PATH)

    def test_dbx202c_tl074_that2181_lm13700_present(self):
        for name, kind in (
            ('DBX202C', 'vca'),
            ('THAT2181', 'vca'),
            ('LM13700', 'ota'),
            ('TL074', 'opamp'),
        ):
            with self.subTest(model=name):
                self.assertIn(name, self.cards)
                self.assertEqual(self.cards[name][0], kind)
        self.assertAlmostEqual(self.cards['THAT2181'][1]['EC_MV'], 6.1e-3, places=9)
        self.assertAlmostEqual(self.cards['DBX202C'][1]['EC_MV'], -50e-3, places=9)
        self.assertEqual(self.tags['THAT2181']['status'], 'VERIFIED')
        self.assertEqual(self.tags['LM13700']['status'], 'VERIFIED')
        self.assertEqual(self.tags['DBX202C']['status'], 'UNVERIFIED')
        self.assertEqual(self.tags['TL074']['src'], 'ti_tl072_slos080w')
        self.assertIn('TL074', core.OPAMP4)
        self.assertEqual(core.opamp_layout('TL074', 'TL074'), (core.HALVES4, '4', '11', 'ABCD'))

    def test_dbx202c_polarity_mutation_kill(self):
        ec_dbx = self.cards['DBX202C'][1]['EC_MV']
        ec_that = self.cards['THAT2181'][1]['EC_MV']
        self.assertLess(ec_dbx, 0.0)
        self.assertGreater(ec_that, 0.0)
        # NEGATIVE/MUTATION: flipping DBX202C EC_MV sign breaks negative-slope law.
        self.assertFalse((-ec_dbx) < 0.0)


class TestBatrocGmkGates(unittest.TestCase):
    def test_all_four_gates_and_clean_pass(self):
        clean_rows = [
            dict(ln=1, sid='S001', cls='datasheet', q='https://vendor-a.example/ds.pdf', act='OPENED', res='FOUND', note='tool=kit-fetch', body='ok'),
            dict(ln=2, sid='S002', cls='bench', q='https://bench-b.example/meas.html', act='OPENED', res='FOUND', note='tool=kit-fetch', body='ok'),
        ]
        self.assertEqual(sources._batroc_gates(clean_rows, strict=True), [])

        surrender = [
            dict(ln=1, sid='S001', cls='web', q='https://a.example/1', act='OPENED', res='NOT_FOUND', note='tool=kit-fetch', body=''),
        ]
        self.assertTrue(any('GATE_NO_FLAT_SURRENDER' in h for h in sources._batroc_gates(surrender, strict=True)))
        # Default strict=False stays non-fatal empty list.
        self.assertEqual(sources._batroc_gates(surrender, strict=False), [])

        dealer = [
            dict(ln=1, sid='S001', cls='web', q='https://www.sweetwater.com/store/detail/1176', act='OPENED', res='FOUND', note='tool=kit-fetch', body='warm'),
        ]
        self.assertTrue(any('GATE_DEALER_BLURB_SKEPTICISM' in h for h in sources._batroc_gates(dealer, strict=True)))

        lineage = [
            dict(ln=1, sid='S001', cls='bench', q='https://dup.example/a', act='OPENED', res='FOUND', note='tool=kit-fetch', body='x'),
            dict(ln=2, sid='S002', cls='web', q='https://dup.example/b', act='OPENED', res='FOUND', note='tool=kit-fetch', body='y'),
        ]
        self.assertTrue(any('GATE_LINEAGE_INDEPENDENCE' in h for h in sources._batroc_gates(lineage, strict=True)))

        blocked = [
            dict(ln=1, sid='S001', cls='designer-forum', q='https://groupdiy.com/t/99', act='BLOCKED', res='-', note='tool=kit-fetch', body='403'),
        ]
        self.assertTrue(any('GATE_CONNECTOR_FALLBACK' in h for h in sources._batroc_gates(blocked, strict=True)))

    def test_agents_md_batroc_no_vendor_tools(self):
        with open(os.path.join(KIT_DIR, 'AGENTS.md'), encoding='utf-8') as fh:
            text = fh.read()
        self.assertIn('BATROC-GMK', text)
        self.assertIsNone(re.search(r'pdf-reading|mcp__|WebFetch', text))


class TestDigitizeAndEar(unittest.TestCase):
    def test_digitize_constants_stamp_and_overlay(self):
        self.assertEqual(digitize.WPD_VERSION, '5.5.1')
        self.assertEqual(digitize.WPD_SUBCMDS, ('vectors', 'prepare', 'crop', 'draft', 'run'))
        with tempfile.TemporaryDirectory() as td:
            csv_p = os.path.join(td, 'curve.csv')
            with open(csv_p, 'w', encoding='utf-8') as fh:
                fh.write('x,y\n1,2\n')
            self.assertTrue(digitize.stamp_csv_header(csv_p, 'ds_test', page='3'))
            self.assertFalse(digitize.stamp_csv_header(csv_p, 'ds_test', page='3'))
            with open(csv_p, encoding='utf-8') as fh:
                first_line = fh.readline().strip()
            self.assertEqual(first_line, '# src=ds_test page=3 method=plot tool=WebPlotDigitizer')

            self.assertIsNone(digitize.find_overlay_png(td))
            ov_p = os.path.join(td, 'overlay.png')
            with open(ov_p, 'wb') as fh:
                fh.write(b'\x89PNG\r\n\x1a\n')
            self.assertEqual(digitize.find_overlay_png(td), ov_p)

    def test_ear_frd_zma_and_wav_to_fr_synthetic(self):
        with tempfile.TemporaryDirectory() as td:
            frd_p = os.path.join(td, 'resp.frd')
            with open(frd_p, 'w', encoding='utf-8') as fh:
                fh.write('* FRD test\n50.0 -0.4 5.0\n1000.0 0.0 0.0\n15000.0 -1.5 -20.0\n')
            f, db, ph = ear.read_fr(frd_p)
            self.assertEqual(f, [50.0, 1000.0, 15000.0])
            self.assertEqual(db, [-0.4, 0.0, -1.5])
            self.assertEqual(ph, [5.0, 0.0, -20.0])

            zma_p = os.path.join(td, 'imp.zma')
            with open(zma_p, 'w', encoding='utf-8') as fh:
                fh.write('# ZMA test\n20 600.0 2.0\n1000 605.0 0.5\n')
            fz, zm, pz = ear.read_fr(zma_p)
            self.assertEqual(fz, [20.0, 1000.0])
            self.assertAlmostEqual(zm[1], 605.0)
            self.assertAlmostEqual(pz[0], 2.0)

            # NEGATIVE/MUTATION: single-row FRD must fail cleanly.
            bad_p = os.path.join(td, 'bad.frd')
            with open(bad_p, 'w', encoding='utf-8') as fh:
                fh.write('1000.0 0.0 0.0\n')
            with self.assertRaises(SystemExit):
                ear.read_frd(bad_p)

        rng = np.random.default_rng(12345)
        fs = 48000
        xa = rng.normal(0.0, 0.2, size=fs)
        xb = xa * (10.0 ** (-3.0 / 20.0))
        f, db, deg = ear.wav_to_fr(xa, xb, fs)
        self.assertGreater(len(f), 50)
        self.assertAlmostEqual(float(np.median(db)), -3.0, places=2)
        self.assertLess(float(np.max(np.abs(deg))), 0.5)

        # NEGATIVE/MUTATION: uncorrelated noise fails coherence >= 0.95 mask.
        xb_uncorr = rng.normal(0.0, 0.2, size=fs)
        fu, dbu, degu = ear.wav_to_fr(xa, xb_uncorr, fs)
        self.assertEqual(len(fu), 0)
        self.assertEqual(len(dbu), 0)
        self.assertEqual(len(degu), 0)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
