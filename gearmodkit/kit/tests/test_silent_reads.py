#!/usr/bin/env python3
"""Values and logs that passed without being there: `dk op --print` of a node dk does not solve, a transformer without a winding, a pluginval log with a run that never ended.
Usage: test_silent_reads.py <gmk.py>."""
import os, re, subprocess, sys, tempfile, unittest
GMK = os.path.abspath(sys.argv.pop(1)) if len(sys.argv) > 1 and sys.argv[1].endswith('.py') else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py')
sys.path.insert(0, os.path.dirname(GMK))
import dk_engine
from gmk.gate.validators import _validate_pluginval

NET = '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\nR3 R 1k 1=VCC 2=0V\n'
OPEN = NET + 'S1 SWITCH SPST 1=OUT 2=TAP\n'


class Nodes(unittest.TestCase):
    def run_op(self, net, *a, mode='op'):
        with tempfile.TemporaryDirectory() as td:
            for f, t in (('a.net', net), ('m.tsv', 'VCC\t-\ttest rail\tUNVERIFIED\t15\n')):
                with open(os.path.join(td, f), 'w', encoding='utf-8') as fh: fh.write(t)
            r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'dk', mode, 'a.net', *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=100, cwd=td)
        return r.returncode, r.stdout + r.stderr, dict(re.findall(r'(?m)^v\((\S+)\) = (\S+)$', r.stdout))

    def test_unknown_node_is_refused_by_name(self):
        for ask, name in (('NOPE', 'NOPE'), ('NOPE,NOPE2', 'NOPE2'), ('OUT,NOPE', 'NOPE')):
            rc, o, v = self.run_op(NET, '--print', ask)
            self.assertNotEqual(rc, 0, o); self.assertNotIn('Traceback', o); self.assertEqual(v, {}, 'no number beside a refusal')
            self.assertRegex(o, rf'FAIL dk op: .*\b{name}\b')

    def test_known_nodes_ground_and_case_keep_their_line(self):
        rc, o, v = self.run_op(NET, '--print', 'OUT, Vcc,0V', '--map', 'm.tsv')
        self.assertEqual((rc, sorted(v)), (0, ['0v', 'out', 'vcc']), o); self.assertEqual(float(v['0v']), 0.0); self.assertAlmostEqual(float(v['vcc']), 15.0, 6, o)

    def test_node_on_an_open_part_gets_a_note_and_no_number(self):
        rc, o, v = self.run_op(OPEN, '--print', 'OUT,TAP')
        self.assertEqual((rc, sorted(v)), (0, ['out']), o); self.assertRegex(o, r'(?m)^# no voltage.*: TAP$')

    def test_op_amp_on_the_first_node_name_is_solved(self):
        for n in ('AO', 'ZO'):                           # without --in the first name was taken as the source, and the op-amp that drives it was dropped
            rc, o, v = self.run_op(f'.section MAIN 1\nU1 OPA2134 OPA2134 1={n} 2=M 3=PP 4=V- 5=0V 6=O2 7=O2 8=V+\nR1 R 1k 1=M 2=0V\nR2 R 1k 1={n} 2=M\nR3 R 1k 1=VCC 2=PP\nR4 R 1k 1=PP 2=0V\n', '--print', f'{n},M', '--map', 'm.tsv')
            self.assertEqual(rc, 0, o); self.assertAlmostEqual(float(v[n.lower()]), 15.0, 2, o); self.assertAlmostEqual(float(v['m']), 7.5, 2, o)

    def test_reading_a_node_does_not_add_it(self):
        m = dk_engine.build([('R', 'R1', 'A', 'B', 1e3), ('R', 'R2', 'B', 'G', 1e3)], ('A', None), ('B', None), ('G',), 1e5, 1e6, 1e-12, 1e-3)
        n = dict(m['nodes'])
        with self.assertRaises(SystemExit) as c: m['ix']('GHOST')
        self.assertIn('GHOST', str(c.exception)); self.assertEqual(m['nodes'], n); self.assertEqual((m['ix']('G'), m['ix'](None), m['ix']('A')), (-1, -1, n['A']))

    def test_transformer_without_a_winding_is_refused(self):
        for mode, a in (('op', ()), ('fr', ('--in', 'IN', '--out', 'OUT'))):
            rc, o, _ = self.run_op(NET + 'T1 XFMR 1:1 A=IN B=OUT\n', *a, mode=mode)
            self.assertNotEqual(rc, 0, o); self.assertNotIn('Traceback', o); self.assertIn('FAIL T1: cannot read transformer', o)


class Pluginval(unittest.TestCase):
    STAMP = '# vst3 A.vst3 sha256 0123456789abcdef\n# vst3 B.vst3 sha256 0123456789abcdee\n'

    @staticmethod
    def go(n, end='SUCCESS\n', s=10): return f'Started validating: /x/{n}.vst3\nRandom seed: 0x1\nValidation started\nStrictness level: {s}\nStarting tests in: pluginval / Editor...\n{end}'

    def check(self, body): return ' | '.join(_validate_pluginval(body, 'pv.txt'))

    def test_controls_pass(self):
        self.assertEqual(self.check(self.STAMP + self.go('A') + self.go('B')), '')
        self.assertEqual(self.check(self.STAMP + self.go('A') + 'Finished validating: /x/A.vst3\nALL TESTS PASSED\n' + self.go('B')), '')

    def test_a_cut_run_is_not_covered_by_the_next_one(self):
        e = self.check(self.STAMP + self.go('A', '') + self.go('B')); self.assertIn('no SUCCESS after `Started validating: A.vst3`', e); self.assertNotIn('validating: B.vst3', e)
        self.assertIn('no SUCCESS after `Started validating: B.vst3`', self.check(self.STAMP + self.go('A') + self.go('B', '')))
        self.assertIn('A.vst3', self.check(self.STAMP + self.go('A', 'FAILURE\n') + self.go('B')))
        self.assertIn('A.vst3', self.check(self.STAMP + self.go('A', '') + self.go('A') + self.go('B')), 'the same plugin, cut, then run again')
        self.assertIn('A.vst3', self.check(self.STAMP + self.go('B') + self.go('A', '') + 'Started validating: /x/C.component\nStrictness level: 10\nSUCCESS\n'), 'the next run is not a .vst3')

    def test_a_log_without_a_run_is_refused(self):
        e = self.check(self.STAMP + 'Strictness level: 10\nSUCCESS\n'); self.assertIn('no `Started validating:` line', e); self.assertIn('--output-dir', e)

    def test_every_run_is_at_strictness_10(self):
        for body in (self.go('A', s=5) + self.go('B'), self.go('A') + self.go('B', s=5)):
            self.assertIn('strictness', self.check(self.STAMP + body))


if __name__ == '__main__':
    unittest.main(verbosity=2)
