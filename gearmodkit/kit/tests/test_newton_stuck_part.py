#!/usr/bin/env python3
"""When Newton does not solve a sample, the tool names the part. Usage: test_newton_stuck_part.py <gmk.py>. Until 0.16.31 `dk thd` printed `not converged N`, os-pick a count and a sample number,
audit-diff the last rows of the table; and os-pick printed `2x ... PASS` minutes before it found that the full circuit does not solve at that rate.
The failure is forced (few iterations allowed), so this test does not depend on which circuits the solver manages today."""
import contextlib, io, os, re, subprocess, sys, tempfile, shutil, unittest
from unittest import mock
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); TOOLS = os.path.join(KIT, 'tools'); sys.path.insert(0, TOOLS)
import numpy as np
import dk_engine as dk
from gmk import ospick
from gmk.core import ngspice_bin
from gmk.dk.setup import dk_setup
HARD = '''.section MAIN 1
R1 R 10k 1=IN 2=N1
R2 R 22k 1=N1 2=A
U1 FASTAMP FASTAMP 2=N1 3=0V 4=V- 6=A 7=V+
R3 R 1k 1=A 2=OUT
R5 R 10k 1=OUT 2=0V
'''
LIB = '* gmk: UNVERIFIED src=t range="t"\n.MODEL FASTAMP OPAMP (A0=3548 GBW=120e6 VHR=2.5 SR=900e6)\n* gmk: UNVERIFIED src=t range="t"\n.MODEL DX D (IS=1e-14 N=1)\n'
# a run of gmk.py in which Newton gets 3 iterations and no rescue: the clipped samples are not solved
FORCED = ('import sys; sys.path.insert(0, {t!r}); import dk_engine as dk; N = dk.NLModel.newton\n'
          'def few(self, p, v0, maxit=100, tol=1e-10, damped=False):\n    if not self.fs: return N(self, p, v0, maxit, tol, damped)\n    v, it, ok = N(self, p, v0, 1000, tol, False); return v, min(it, 3), ok and it <= 3\n'
          'dk.NLModel.newton = few; dk.NLModel.source_step = lambda self, p, v0, vb: (v0, 3, False)\nsys.argv = {a!r}\n'
          'from gmk.dk.cli import cmd_dk; cmd_dk(sys.argv[1:])\n')


class Stuck(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix='gmk_stuck_'); self.addCleanup(shutil.rmtree, self.td, True)
        self.net = self.put('h.net', HARD); self.lib = self.put('l.lib', LIB); self.map = self.put('m.tsv', 'V+\t-\trails\tt\t16\nV-\t-\trails\tt\t-16\n')
        self.args = [self.net, '--models', self.lib, '--map', self.map, '--gnd', '0V', '--in', 'IN', '--out', 'OUT']

    def put(self, name, text):
        p = os.path.join(self.td, name)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        return p

    def py(self, *a):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', *a], capture_output=True, text=True, encoding='utf-8', cwd=self.td, timeout=100); return r.returncode, r.stdout, r.stderr

    def model(self, net, **kw):
        return dk_setup(net, {'--board': None, '--set': '', '--close': '', '--gnd': '0V', '--map': self.map, '--models': self.lib, '--load': '', '--in': 'IN', '--out': 'OUT',
                              '--f': '1000', '--ppc': '96', '--rs': '0', '--core': 'on', '--at': '', '--linearize': '', '--print': '', **kw})['model']

    def test_dk_thd_names_the_part(self):
        a = ['gmk.py', 'thd', *self.args, '--f', '5000', '--ppc', '19', '--per', '40', '--levels', '30']
        rc, o, e = self.py('-c', FORCED.format(t=TOOLS, a=a)); self.assertEqual(rc, 1, o[-600:] + e[-1500:])
        self.assertRegex(e, r'FAIL dk thd: \d+ of \d+ samples not solved\. Stuck part: U1A \(op-amp; O=A P=0V M=N1\) at the last solved point: v\(\+\)-v\(-\) \S+, output stage input \S+, swing -13\.5 \.\. \+13\.5 V')
        self.assertRegex(e, r'Usual cause: .*loop gain within one sample is high \(\d+x at 95 kHz\).*do not lower the A0 or GBW.*\[first at \S+ ms\]')

    def test_solved_run_says_nothing(self):
        """negative control: the same command without the forced limit solves, rc 0, no word about a stuck part."""
        rc, o, e = self.py(os.path.join(TOOLS, 'gmk.py'), 'dk', 'thd', *self.args, '--f', '5000', '--ppc', '19', '--per', '40', '--levels', '30')
        self.assertEqual(rc, 0, o[-600:] + e[-600:]); self.assertNotIn('Stuck part', o + e)

    def test_each_part_is_named_for_itself(self):
        """a diode-only circuit names its diode, a transistor its transistor: not always the op-amp."""
        lib = self.put('q.lib', LIB + '* gmk: UNVERIFIED src=t range="t"\n.MODEL QX NPN (IS=1e-14 BF=200 NF=1)\n')
        for text, want in (('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nD9 DIODE DX A=OUT K=0V\n', r'^D9 \(diode; A=OUT K=0V\) at the last solved point: Vak \S+ V'),
                           ('.section MAIN 1\nR1 R 1k 1=IN 2=B\nQ7 NPN QX C=OUT B=B E=0V\nR2 R 1k 1=V+ 2=OUT\n', r'^Q7 \(transistor; C=OUT B=B E=0V\) at the last solved point: Vbe \S+, Vbc \S+ V')):
            m = self.model(self.put('x.net', text), **{'--models': lib}); m.dc()
            with mock.patch.object(m, 'newton', lambda p, v0, **k: (v0, 100, False)): self.assertRegex(m.name_stuck(m.P[1] + 40 * m.P[0], m.v_dc), want)      # a sample Python does not solve
            said = m.name_stuck(m.P[1] + 40 * m.P[0], m.v_dc)                                    # C7: the same sample with the real Newton, which solves it: the circuit has no stuck part, the C++ core is what failed
            self.assertRegex(said, r'^none: Python solves this sample, the C\+\+ core does not'); self.assertNotRegex(said, r'D9|Q7|Usual cause')

    @unittest.skipUnless(ngspice_bin(), 'NOT RUN: ngspice not installed')
    def test_audit_diff_shows_it(self):
        """audit-diff runs dk thd as a subprocess: the line reaches the user (here through a kit copy whose Newton gets 3 iterations)."""
        k = os.path.join(self.td, 'kit'); shutil.copytree(TOOLS, os.path.join(k, 'tools'), ignore=shutil.ignore_patterns('__pycache__')); shutil.copy(os.path.join(KIT, 'VERSION'), k)
        with open(os.path.join(k, 'tools', 'dk_engine.py'), 'a', encoding='utf-8') as f: f.write('\n' + FORCED.format(t=TOOLS, a=[]).split('import dk_engine as dk; ')[1].split('sys.argv')[0].replace('dk.', ''))
        rc, o, e = self.py(os.path.join(k, 'tools', 'gmk.py'), 'audit-diff', *self.args, '--f', '5000', '--ppc', '19', '--per', '20', '--ana', '10', '--levels', '30')
        self.assertEqual(rc, 1); self.assertRegex(o, r'\[dk thd\] FAIL dk thd: .*Stuck part: U1A \(op-amp')

    def forced_core(self):
        """build_cpp of os-pick with a C++ core that gets 2 iterations and no rescue."""
        from gmk.core import build_cpp
        def build(src, exe, inc, **kw):
            h = os.path.join(inc[0], 'gmk_dk_runtime.h')
            with open(h, encoding='utf-8') as f:
                s = f.read()
            for x, y in (('newton(pin.data(), 100,', 'newton(pin.data(), 2,'), ('newton(pin.data(), 200,', 'newton(pin.data(), 2,'), ('for (int n : {4, 32})', 'for (int n : {1})'), ('newton(vpp.data(), 60,', 'newton(vpp.data(), 2,')):
                self.assertEqual(s.count(x), 1, x); s = s.replace(x, y)
            with open(h, 'w', encoding='utf-8') as f:
                f.write(s)
            return build_cpp(src, exe, inc, **kw)
        return mock.patch.object(ospick, 'build_cpp', build)

    def test_ospick_oracle_names_the_part(self):
        if not (shutil.which('g++') or shutil.which('clang++') or shutil.which('cl')): self.skipTest('NOT RUN: no C++ compiler')
        opt = {'--board': None, '--set': '', '--gnd': '0V', '--map': self.map, '--models': self.lib, '--load': '', '--in': 'IN', '--out': 'OUT', '--rs': '0', '--core': 'on', '--close': '', '--fit': '', '--linearize': '', '--f': '1000', '--ppc': 'auto'}
        x = 60 * np.sin(2 * np.pi * 5000 * np.arange(400) / 96000)
        run = lambda k: ospick.oracle_runs(os.path.join(TOOLS, 'gmk.py'), self.net, opt, 96000.0, [k * x], levels=['34 dBu'])
        self.assertEqual(len(run(0.02)), 1)                   # negative control: the real core, below clipping
        with self.forced_core(), self.assertRaises(SystemExit) as c: run(1)
        self.assertRegex(str(c.exception), r'did not solve every sample at 96 kHz.*: none: Python solves this sample, the C\+\+ core does not'); self.assertNotRegex(str(c.exception), r'U1A|fix the circuit model')      # C7
        N = dk.NLModel.newton
        few = lambda s, p, v0, maxit=100, tol=1e-10, damped=False: N(s, p, v0, maxit, tol, damped) if not s.fs else (v0, 3, False)      # Python does not solve it either: now the part is the answer
        with self.forced_core(), mock.patch.object(dk.NLModel, 'newton', few), self.assertRaises(SystemExit) as c: run(1)
        self.assertRegex(str(c.exception), r'did not solve every sample at 96 kHz \(rc 0, \d+ failed; sig_idx=0 level=34 dBu sample_idx=\d+ failed_count=\d+\).*Stuck part: U1A \(op-amp; O=A P=0V M=N1\)')
        self.assertNotIn('stuck_at', str(c.exception))

    def test_ospick_prints_no_pass_before_the_full_circuit_solves(self):
        """the product measures fine, then the full circuit fails at the product's rate: the row must not say PASS."""
        n = int(48000 * 1.5)
        class Probe:
            def __init__(self, *_): self.lib = mock.Mock(probeLatency=lambda h: 0)
            def create(self, fs): return 0
            def process(self, h, x): return np.repeat(x, 2, axis=1)
            def free(self, h): pass
            def close(self): pass
        spec = mock.Mock(loader=mock.Mock(exec_module=lambda m: setattr(m, 'Probe', Probe)))
        def oracle(gmk, net, opt, fs8, xs, strict=True, levels=None): return [np.asarray(x) for x in xs]
        for lost in (True, False):
            def auto(*a, **k):
                if lost: raise SystemExit('FAIL os-pick: the Oracle did not solve every sample')
                return [], ['auto-linearize: nothing']
            buf = io.StringIO()
            with mock.patch.object(ospick, 'oracle_runs', oracle), mock.patch.object(ospick, 'auto_linearize', auto), mock.patch.object(ospick, 'build_cpp', return_value=(1, '', '')), \
                 mock.patch.object(ospick.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')), mock.patch.object(ospick.shutil, 'copytree'), mock.patch('importlib.util.spec_from_file_location', return_value=spec), \
                 mock.patch('importlib.util.module_from_spec', return_value=mock.Mock()), contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                if lost:
                    with self.assertRaises(SystemExit): ospick._os_pick([*self.args, '--base', self.td, '--levels', '0', '--os-list', '2'])
                else: ospick._os_pick([*self.args, '--base', self.td, '--levels', '0', '--os-list', '2'])
            o = buf.getvalue()
            if lost: self.assertNotIn('PASS', o); self.assertIn('NOT SOLVED: the full circuit at 2x', o)
            else: self.assertRegex(o, r'2x: .*\| PASS\n'); self.assertIn('=> os-pick: use --os 2', o)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1], warnings='ignore')
