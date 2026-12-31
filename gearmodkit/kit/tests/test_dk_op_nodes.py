#!/usr/bin/env python3
"""G14 + K3: `dk op` node listing contract and fail-closed guards for empty XL windings and empty active node graphs.
Usage: test_dk_op_nodes.py [gmk.py]."""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

GMK = (
    os.path.abspath(sys.argv[1])
    if len(sys.argv) > 1
    else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py')
)
TOOLS_DIR = os.path.dirname(GMK)
BS = os.path.join(os.path.dirname(os.path.dirname(TOOLS_DIR)), 'fixtures', 'bridge_suite')

if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

_CSV_RE = re.compile(r'[^#,=]+,-?[\d.]+(e[+-]\d+)?')


def _csv_rows(text):
    return [line.split(',') for line in text.splitlines() if _CSV_RE.fullmatch(line)]


class TestDkOpNodes(unittest.TestCase):
    def test_dk_op_lists_all_nets_and_matches_print(self):
        with tempfile.TemporaryDirectory() as td:
            def op(net, *args):
                r = subprocess.run(
                    [sys.executable, '-X', 'utf8', '-I', GMK, 'dk', 'op', net, *args],
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    timeout=100,
                    cwd=td,
                )
                return r.returncode, r.stdout

            for fname in ('ce_bjt.net', 'triode_12ax7.net'):
                net = os.path.join(BS, fname)
                args = [
                    '--models', os.path.join(BS, 'models.lib'),
                    '--map', os.path.join(BS, 'sync_map.tsv'),
                    '--gnd', '0V,GND',
                ]
                with open(net, encoding='utf-8') as fh:
                    nets = {
                        m
                        for line in fh
                        if line[:1] not in '#.\n'
                        for m in re.findall(r'\b\w+=(\S+)', line)
                    } - {'0V', 'GND', '-'}
                rc, out = op(net, *args)
                rows = _csv_rows(out)
                names = [r[0] for r in rows]
                self.assertEqual(rc, 0, f'{fname}: rc={rc} out={out[-300:]}')
                self.assertEqual(names, sorted(names), f'{fname}: not sorted: {names}')
                self.assertEqual(set(names), nets, f'{fname}: nets mismatch {set(names)} vs {nets}')

                ask = sorted(nets)[:2]
                rc, pout = op(net, *args, '--print', ','.join(ask))
                pv = dict(re.findall(r'(?m)^v\((\S+)\) = (\S+)$', pout))
                self.assertEqual(rc, 0, f'{fname}: --print rc={rc} out={pout[-300:]}')
                self.assertEqual(sorted(pv), sorted(a.lower() for a in ask))
                self.assertEqual(_csv_rows(pout), [])

                vals = {n: float(v) for n, v in rows}
                for a in ask:
                    self.assertIn(a, vals)
                    self.assertLessEqual(
                        abs(vals[a] - float(pv[a.lower()])),
                        1e-6 * max(1.0, abs(vals[a])),
                    )

            bad_net = Path(td) / 'bad.net'
            bad_net.write_text(
                '.section MAIN 1\nQ1 NPN NOSUCH C=C B=B E=0V\nR1 R 1k 1=VCC 2=C\nR2 R 100k 1=VCC 2=B\n',
                encoding='utf-8',
            )
            rc, out = op(str(bad_net), '--models', os.path.join(BS, 'models.lib'))
            self.assertNotEqual(rc, 0)
            self.assertEqual(_csv_rows(out), [])

    def test_empty_xl_winding_fails_closed(self):
        from gmk.dk import setup as dk_setup_mod

        with tempfile.TemporaryDirectory() as td:
            net_path = Path(td) / 'xfmr.net'
            net_path.write_text(
                '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\n',
                encoding='utf-8',
            )
            opt = {
                '--set': '',
                '--gnd': '0V',
                '--map': '',
                '--board': None,
                '--close': '',
                '--models': '',
                '--opamp': '',
                '--load': '',
                '--in': 'IN',
                '--out': 'OUT',
                '--core': 'on',
                '--temp': '27',
            }
            fake_el = [
                ('R', 'R1', 'IN', 'OUT', 1000.0),
                ('R', 'R2', 'OUT', '0V', 1000.0),
                ('XL', 'T1', [], 0.99),
            ]
            with mock.patch.object(dk_setup_mod, 'elaborate', return_value=(fake_el, [], [])):
                with self.assertRaises(SystemExit) as ctx:
                    dk_setup_mod.dk_setup(str(net_path), opt)
            msg = str(ctx.exception)
            self.assertIn('T1', msg)
            self.assertIn('winding', msg.lower())

    def test_isolated_nodes_empty_active_graph_fails_closed(self):
        import dk_engine

        # All elements lie on an isolated island and src/out are ground -> zero active non-ground nodes.
        el = [('R', 'R_ISOL', 'ISOL_A', 'ISOL_B', 1000.0)]
        with self.assertRaises(SystemExit) as ctx:
            dk_engine.build(el, ('0V', None), ('0V', None), {'0V'}, 1e5, 1e7, 1e-12, 1e-3)
        msg = str(ctx.exception)
        self.assertIn('active', msg.lower())
        self.assertIn('R_ISOL', msg)

    def test_isolated_island_alongside_active_circuit_still_prunes_cleanly(self):
        import dk_engine

        el = [
            ('R', 'R1', 'IN', 'OUT', 1000.0),
            ('R', 'R2', 'OUT', '0V', 1000.0),
            ('R', 'R_ISOL', 'ISOL_A', 'ISOL_B', 1000.0),
        ]
        m = dk_engine.build(el, ('IN', None), ('OUT', None), {'0V'}, 1e5, 1e7, 1e-12, 1e-3)
        self.assertIn('R_ISOL', m['islands'])
        self.assertIn('IN', m['nodes'])
        self.assertIn('OUT', m['nodes'])
        self.assertNotIn('ISOL_A', m['nodes'])
        self.assertNotIn('ISOL_B', m['nodes'])
        with self.assertRaises(SystemExit) as ctx:
            m['ix']('ISOL_A')
        self.assertIn('ISOL_A', str(ctx.exception))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
