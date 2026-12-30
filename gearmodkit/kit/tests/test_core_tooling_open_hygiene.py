"""Core tooling (gmk/selftest.py, gmk/dk/{bridge,cli,regen,xfmr_spec}.py): every file opened is closed, and a step that did not run or did not work is never reported as done.

Each behaviour case below printed PASS / rc 0 before the fix. Stdlib unittest; the dk cases run the real CLI."""
import ast
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

KIT = Path(__file__).resolve().parents[1]
TOOLS = KIT / 'tools'
GMK = TOOLS / 'gmk.py'
sys.path.insert(0, str(TOOLS))
from gmk import selftest as st  # noqa: E402

FILES = [TOOLS / 'gmk' / 'selftest.py'] + [TOOLS / 'gmk' / 'dk' / f'{n}.py' for n in ('bridge', 'cli', 'regen', 'xfmr_spec')]
NO_LOAD = '.section T 1\nR1 R 1k 1=IN 2=OUT\nC1 C 10n 1=OUT 2=0V\nR2 R 10k 1=OUT 2=0V\n'


def open_calls(path):
    """-> [(line, call, closed by a with)] of every open() / io.open() in the code (not in the C++ and netlist strings)."""
    tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    held = {id(i.context_expr) for n in ast.walk(tree) if isinstance(n, (ast.With, ast.AsyncWith)) for i in n.items}
    return [(n.lineno, n, id(n) in held) for n in ast.walk(tree) if isinstance(n, ast.Call) and ast.unparse(n.func) in ('open', 'io.open')]


class OpenHygiene(unittest.TestCase):
    def test_every_open_is_closed(self):
        for p in FILES:
            with self.subTest(p.name):
                bare = [line for line, _, closed in open_calls(p) if not closed]
                self.assertEqual(bare, [], f'{p.name}: {len(bare)} open() without with, lines {bare}')

    def test_every_text_open_names_its_encoding(self):
        for p in FILES:
            for line, call, _ in open_calls(p):
                mode = call.args[1] if len(call.args) > 1 else None
                if isinstance(mode, ast.Constant) and 'b' in mode.value: continue
                enc = [ast.unparse(k.value) for k in call.keywords if k.arg == 'encoding']
                self.assertTrue(enc and 'utf' in enc[0], f'{p.name}:{line}: text open() without a UTF-8 encoding: {ast.unparse(call)}')


    def test_selftest_file_helpers_keep_mode_encoding_and_newline(self):
        for call, want in ((lambda: st._wr('p', 'x'), ('w', 'utf-8', None)), (lambda: st._wr('p', 'x', 'a'), ('a', 'utf-8', None)), (lambda: st._wr('p', 'x', nl=''), ('w', 'utf-8', '')),
                           (lambda: st._wr('p', b'x', 'wb'), ('wb', None, None)), (lambda: st._rd('p'), ('r', 'utf-8', None)), (lambda: st._rd('p', 'rb'), ('rb', None, None))):
            with mock.patch('builtins.open', mock.mock_open(read_data='x')) as op: call()
            (_, mode), kw = op.call_args; self.assertEqual((mode, kw.get('encoding'), kw.get('newline')), want)      # nl='' : the C++ runtimes are written back without newline translation


class SelftestNeverHidesASkip(unittest.TestCase):
    def run_(self, fn, *a):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try: r = fn(*a)
            except SystemExit as e: r = e.code
        return r, buf.getvalue()

    def test_only_with_no_suite_name_is_refused(self):
        for only in (',', '', ' '):
            with self.subTest(only=only):
                rc, o = self.run_(st.cmd_selftest, ['--only', only])
                self.assertEqual(rc, 2, f'selftest ran no suite and ended with rc {rc}: {o.strip()!r}'); self.assertIn('FAIL', o); self.assertNotIn('PASS', o)

    def test_check_demo_that_crashes_is_a_fail(self):
        if not (KIT.parent / 'fixtures' / 'demo').is_dir(): self.skipTest('fixtures/ not in this package')
        with tempfile.TemporaryDirectory() as td:
            crash = Path(td) / 'gmk.py'; crash.write_text('raise RuntimeError("check crashed")\n', encoding='utf-8')
            with mock.patch.object(st, 'GMK', str(crash)): (bad, _), o = self.run_(st._selftest_fixtures)
        line = next(l for l in o.splitlines() if l.startswith('check demo'))
        self.assertTrue(line.startswith('check demo FAIL'), line); self.assertIn('check crashed', line); self.assertEqual(bad, 1, o)

    def test_v041_without_the_demo_fixture_is_not_run(self):
        with tempfile.TemporaryDirectory() as td: r, o = self.run_(st.selftest_v041, td)
        self.assertEqual(r, (0, 1), f'the `check` cases were skipped, result {r}: {o[-200:]}'); self.assertIn('NOT RUN', o)

    def without(self, name):
        """Context: the folder or file `name` of the package is not there."""
        ex, isd = os.path.exists, os.path.isdir; gone = lambda p: str(p).replace('\\', '/').endswith(name)
        return mock.patch.multiple(os.path, exists=lambda p: not gone(p) and ex(p), isdir=lambda p: not gone(p) and isd(p))

    def test_l8_without_the_ts500_netlist_is_not_run(self):
        with self.without('ts500_r2/TS500.net'): r, o = self.run_(st.selftest_l8)
        self.assertEqual(r, (0, 1), f'the gen_consts case was skipped, result {r}: {o[-200:]}'); self.assertIn('NOT RUN', o)
        with self.without('ts500_r2/TS500.net'): rc, o = self.run_(st.cmd_selftest, ['l8'])
        self.assertEqual(rc, 1, o); self.assertIn('NOT RUN: 1', o.splitlines()[-1])

    def test_v120_without_the_comp_base_is_not_run(self):
        done = types.SimpleNamespace(returncode=0, stdout='', stderr='')      # only the bookkeeping of the skip is under test, not the 20 tools it calls
        with self.without('VDL_COMP_DSP_Base_1_0_4'), mock.patch.object(st.subprocess, 'run', return_value=done), mock.patch.object(st.shutil, 'which', return_value='x'):
            (_, not_run), o = self.run_(st.selftest_v120)
        self.assertEqual(not_run, 1, 'the two dk bridge cases were skipped without a word'); self.assertRegex(o, r'dk bridge.*NOT RUN')


class DkNeverHidesAFailure(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_a3_'); self.addCleanup(shutil.rmtree, self.td, True)

    def put(self, name, text):
        p = Path(self.td) / name; p.write_text(text, encoding='utf-8'); return str(p)

    def dk(self, *a):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', str(GMK), 'dk', *a, '--gnd', '0V', '--in', 'IN', '--out', 'OUT'], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=self.td, timeout=300)
        return r.returncode, r.stdout + r.stderr

    def fit(self, rs, target, f):
        net = self.put('t.net', f'.section MAIN 1\nRS R {rs} 1=IN 2=PT\nT1 XFMR 1:1 P_TOP=PT P_BOTTOM=0V S_TOP=OUT S_BOTTOM=0V\nRL R 10k 1=OUT 2=0V\n')
        mp = self.put('m.tsv', 'T1_LM\t-\tt\tt\t5\nT1_DCR_P\t-\tt\tt\t0.001\nT1_DCR_S\t-\tt\tt\t50\nT1_K\t-\tt\tt\t0.9999\n')
        return self.dk('fit', net, '--map', mp, '--f', f, '--ppc', '128', '--param', 'T1_SAT', '--target', self.put('tg.csv', target))

    def test_fit_that_cannot_reach_the_target_fails(self):
        for head in ('thd_pct', 'thd_max_pct'):                               # a stiff source holds the primary voltage: no core value gives 5 %
            with self.subTest(head):
                rc, o = self.fit('0.001', f'in_dbu,{head}\n-20,5\n', '1000')
                self.assertEqual(rc, 1, f'dk fit reported a value that does not give the target: {o[-300:]}'); self.assertIn('FAIL dk fit', o); self.assertNotIn('Traceback', o)

    def test_fit_uses_a_target_row_with_a_plus_sign(self):
        rc, o = self.fit('600', '# src\nin_dbu,thd_pct\n+4,1\n0,0.5\n', '50')
        self.assertEqual(rc, 0, o[-500:]); self.assertIn('fit row 4 -> 1.0 %', o, 'the +4 dBu row was dropped and the next row fitted in its place')
        self.assertEqual(len(re.findall(r'(?m)^[04],[\d.]+$', o)), 2, o)

    def test_bridge_names_item_without_equals_fails(self):
        base = KIT.parent / 'VDL_COMP_DSP_Base_1_0_4'
        if not base.is_dir(): self.skipTest('VDL_COMP_DSP_Base_1_0_4 not in this package')
        net = self.put('p.net', '.section T 1\nR1 R 1k 1=IN 2=A\nP1 POT 10k HI=A W=OUT LO=0V\nR2 R 100k 1=OUT 2=0V\n'); dsp = os.path.join(self.td, 'dsp'); shutil.copytree(base, dsp)
        go = lambda names: self.dk('bridge', net, '--set', 'P1=0.5', '--outdir', dsp, '--knob-report', 'off', '--names', names)
        rc, o = go('P1:Volume'); self.assertNotEqual(rc, 0, f'the name was ignored and the bridge reported as done: {o[-300:]}'); self.assertIn("'P1:Volume'", o)
        rc, o = go('P1=Volume,'); self.assertEqual(rc, 0, o[-500:]); self.assertIn('"Volume"', (Path(dsp) / 'source' / 'Params.h').read_text(encoding='utf-8'))

    def test_verify_cpp_fails_on_nan_at_an_extra_tone(self):
        net = self.put('r.net', NO_LOAD); out = os.path.join(self.td, 'o'); cmd = ('verify-cpp', net, '--outdir', out, '--name', 'g', '--bench-sec', '0.02')
        rc, o = self.dk(*cmd)
        if 'NOT RUN' in o: self.skipTest('no C++ compiler')
        self.assertEqual(rc, 0, o[-800:])
        rt = Path(out) / 'gmk_dk_runtime.h'; src = rt.read_text(encoding='utf-8')      # a shipped runtime whose reset leaves a NaN: only the 1 kHz run, before any reset, is clean
        a, b = 'void resetToDC() noexcept {', 'double process(double u) noexcept {'
        self.assertIn(a, src); head, tail = src[:src.index(a)], src[src.index(a):]; self.assertIn(b, tail)      # the first of each = gmkdk::Model
        tail = tail.replace(a, 'bool nanTest = false;\n    ' + a + ' nanTest = true;', 1).replace(b, b + ' if (nanTest) return std::nan("");', 1)
        rt.write_text(head + tail, encoding='utf-8'); rc, o = self.dk(*cmd)
        row = next((l for l in o.splitlines() if l.startswith('MAIN')), o[-800:])
        self.assertIn('nan', row); self.assertEqual(rc, 1, f'the product gives NaN and passed: {row}'); self.assertRegex(row, r'null\s+nan dB \(FAIL')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
