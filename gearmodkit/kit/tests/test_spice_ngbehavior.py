#!/usr/bin/env python3
"""TDD tests for gmk.spice ngbehavior compatibility-mode guards."""
import os
import sys
import unittest
from unittest import mock

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(KIT, 'tools')
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from gmk import spice  # noqa: E402


class TestSpiceNgbehavior(unittest.TestCase):
    def test_allowed_ngbehavior_default_empty(self):
        self.assertEqual(spice.ALLOWED_NGBEHAVIOR, frozenset())
        self.assertIsInstance(spice.ALLOWED_NGBEHAVIOR, frozenset)

    def test_parse_ngbehavior_variants(self):
        self.assertEqual(spice.parse_ngbehavior('Circuit: * clean\nDoing analysis\n'), frozenset())
        self.assertEqual(
            spice.parse_ngbehavior('Note: Compatibility modes selected: none\n'),
            frozenset(),
        )
        self.assertEqual(
            spice.parse_ngbehavior('Note: Compatibility modes selected: ps ltpsa\n'),
            frozenset({'ps', 'ltpsa'}),
        )
        self.assertEqual(
            spice.parse_ngbehavior('compatibility mode: hs\n'),
            frozenset({'hs'}),
        )
        self.assertEqual(
            spice.parse_ngbehavior('set ngbehavior = "ltpsa, ps"\n'),
            frozenset({'ltpsa', 'ps'}),
        )
        # Comment line should not trigger
        self.assertEqual(
            spice.parse_ngbehavior('* Compatibility modes selected: ps\n'),
            frozenset(),
        )

    def test_guard_ngbehavior_refuses_disallowed(self):
        self.assertEqual(spice.guard_ngbehavior('Clean run\n'), frozenset())
        with self.assertRaises(SystemExit) as cm:
            spice.guard_ngbehavior('Compatibility modes selected: ps ltpsa\n')
        msg = str(cm.exception.code)
        self.assertIn('FAIL', msg)
        self.assertIn('ps', msg)
        self.assertIn('ltpsa', msg)

    def test_guard_ngbehavior_allows_explicit_allowlist(self):
        got = spice.guard_ngbehavior(
            'Compatibility modes selected: ps\n',
            allowed=frozenset({'ps'}),
        )
        self.assertEqual(got, frozenset({'ps'}))

    def test_check_deck_ngbehavior(self):
        clean_deck = '* test\nR1 1 0 1k\n* set ngbehavior=ps\n.op\n.end\n'
        self.assertEqual(spice.check_deck_ngbehavior(clean_deck), frozenset())

        bad_decks = [
            '* t\n.control\nset ngbehavior=ps\n.endc\n.end\n',
            '* t\n.control\nset ngbehavior = ltpsa hs\n.endc\n.end\n',
            '* t\n.options ngbehavior=all\n.end\n',
        ]
        for deck in bad_decks:
            with self.assertRaises(SystemExit) as cm:
                spice.check_deck_ngbehavior(deck)
            self.assertIn('ngbehavior', str(cm.exception.code).lower())

        # Explicitly allowing a mode succeeds
        self.assertEqual(
            spice.check_deck_ngbehavior(bad_decks[0], allowed=frozenset({'ps'})),
            frozenset({'ps'}),
        )

    def test_run_ngspice_blocks_bad_deck_before_exec(self):
        bad_deck = '* t\n.control\nset ngbehavior=ltpsa\n.endc\n.end\n'
        with mock.patch.object(spice, 'ngspice_bin', return_value='/usr/bin/ngspice'), \
                mock.patch.object(spice, 'run_cmd') as m_run:
            with self.assertRaises(SystemExit) as cm:
                spice.run_ngspice(bad_deck)
            m_run.assert_not_called()
        self.assertIn('ltpsa', str(cm.exception.code))

    def test_run_ngspice_blocks_bad_log_output(self):
        clean_deck = '* t\nR1 1 0 1k\n.op\n.end\n'
        fake = mock.Mock(stdout='Compatibility modes selected: ps\n', stderr='', returncode=0)
        with mock.patch.object(spice, 'ngspice_bin', return_value='/usr/bin/ngspice'), \
                mock.patch.object(spice, 'run_cmd', return_value=fake):
            with self.assertRaises(SystemExit) as cm:
                spice.run_ngspice(clean_deck)
        self.assertIn('ps', str(cm.exception.code))


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
