#!/usr/bin/env python3
"""The hostile host is part of the release: tools/extra/daw_torture.py runs it against the finished product, wrapper_check.py writes its line, `check --release` asks for it.
Controls: a healthy product is clean; one fault put into the product at a time (stale state after stop/play, a mode that wakes up with old knobs, NaN let through, block size heard) is named.
Usage: test_daw_torture.py [gmk.py]"""
import os, shutil, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(KIT); sys.path[:0] = [os.path.join(KIT, 'tools'), os.path.join(KIT, 'tools', 'extra')]; GMK = os.path.join(KIT, 'tools', 'gmk.py')
import daw_torture
from gmk.gate.wrapper_gate import _validate_wrapper
# a coupling capacitor behind a bias knob, two modes: the circuit that gave a pulse of 6.3 full scales on a mode switch
NET = ('.section MAIN 1\nC1 C 1u 1=IN 2=B\nRV1 POT 100k HI=VP W=W LO=0V\nR1 R 100k 1=W 2=B\nR9 R 47k 1=B 2=0V\nQ1 NPN QX C=C B=B E=E\nR2 R 4.7k 1=VP 2=C\nR3 R 1k 1=E 2=0V\nC2 C 10u 1=C 2=OUT\n'
       'R4 R 100k 1=OUT 2=0V\nR5 R 10k 1=OUT 2=S\nSW1 SWITCH - C=S HI=0V LO=-\n')
CLEAN = 'cut 0\nfinite 1\ntop 2.5\nfails 0\nprepare 0\nreset 0\nrest 1e-5\nclick 1e-9\nknobs 1e-7\nfails_end 0\nmodes 2\nend 1\n'


class Judge(unittest.TestCase):
    def test_clean(self): self.assertEqual(daw_torture.judge(CLEAN), [])

    def test_each_reading_has_a_limit(self):
        for good, bad, say in (('cut 0', 'cut 1e-7', 'block'), ('finite 1', 'finite 0', 'NaN'), ('top 2.5', 'top 17', 'full scales'), ('fails 0', 'fails 3', 'solver'), ('prepare 0', 'prepare 0.01', 'prepare'), ('reset 0', 'reset 0.01', 'reset'),
                               ('rest 1e-5', 'rest 0.02', 'rest'), ('click 1e-9', 'click 0.68', 'mode'), ('knobs 1e-7', 'knobs 0.02', 'knobs'), ('fails_end 0', 'fails_end 1', 'solver'), ('prepare 0', 'prepare nan', 'prepare'), ('end 1\n', '', 'did not finish')):
            with self.subTest(bad): e = daw_torture.judge(CLEAN.replace(good, bad, 1)); self.assertEqual(len(e), 1, e); self.assertIn(say, e[0])

    def test_release_asks_for_the_line(self):
        said = lambda t: ' '.join(e for e in _validate_wrapper(t + '\n=> PASS\n', 'w') if 'TORTURE' in e or 'torture' in e); head = f'# daw_torture sha256 {daw_torture.sha()}\n'; line = 'DAW TORTURE: 4 session(s) of 24 step(s), 2 mode(s): clean'
        self.assertEqual(said(head + line), '')
        for t in ('', head, line, head.replace(daw_torture.sha(), '0' * 8) + line, head + line.replace('4 session', '0 session'), head + line.replace('4 session', '1 session'), head + line.replace('24 step', '1 step')):
            with self.subTest(t): self.assertTrue(said(t))


@unittest.skipUnless(shutil.which('g++') or shutil.which('clang++') or os.name == 'nt', 'NOT RUN: no C++ compiler')
class Product(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.mkdtemp(prefix='gmk_tort_'); cls.addClassCleanup(shutil.rmtree, cls.td, True); shutil.copytree(os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4'), os.path.join(cls.td, 'dsp'))
        for fn, t in (('n.net', NET), ('m.lib', '* gmk: UNVERIFIED src=t range="t"\n.MODEL QX NPN (IS=1e-14 BF=200 VAF=100)\n'), ('m.tsv', 'VP\t-\trail\tt\t15\n')):
            with open(os.path.join(cls.td, fn), 'w', encoding='utf-8') as f: f.write(t)
        r = subprocess.run([sys.executable, '-I', GMK, 'dk', 'bridge', 'n.net', '--models', 'm.lib', '--map', 'm.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--outdir', 'dsp', '--name', 'fz', '--os', '2', '--config', 'A=RV1=0.5,SW1=HI;B=RV1=0.5,SW1=LO', '--names', 'RV1=Bias'],
                           cwd=cls.td, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode: raise RuntimeError((r.stdout + r.stderr)[-900:])

    def torture(self, name, *edits):
        """-> the report on a copy of the product, each edit (file, old, new) made once"""
        d = os.path.join(self.td, 'p_' + name); shutil.copytree(os.path.join(self.td, 'dsp'), d)
        for rel, old, new in edits:
            p = os.path.join(d, 'source', rel)
            with open(p, encoding='utf-8') as f: s = f.read()
            self.assertEqual(s.count(old), 1, (rel, old, s.count(old)))
            with open(p, 'w', encoding='utf-8') as f: f.write(s.replace(old, new))
        return daw_torture.torture(d, 1 if edits else 2)

    def test_healthy_product(self):
        ok, text = self.torture('ok'); self.assertTrue(ok, text); self.assertRegex(text, r'(?m)^DAW TORTURE: 2 session\(s\) of 24 step\(s\), 2 mode\(s\): clean$')

    def test_mode_that_wakes_up_with_old_knobs(self):
        ok, text = self.torture('mode', ('CompModel.h', 'm.setPotsRt(pots_.data());\n        if (m.dcStale) m.recomputeDC();', 'm.setPotsRt(pots_.data());')); self.assertFalse(ok, text); self.assertIn('mode', text)

    def test_mode_switched_back_during_the_fade(self):
        old = 'for (auto& ch : dk_) enterConfig(ch[size_t(cfg_)]);\n                fade_ = 0.0;'
        ok, text = self.torture('back', ('CompModel.h', old, 'for (auto& ch : dk_) { ch[size_t(cfg_)].setPotsRt(pots_.data()); ch[size_t(cfg_)].resetStatesToDC(); }\n                fade_ = 0.0;')); self.assertFalse(ok, text); self.assertIn('mode', text)

    def test_mode_that_plays_old_knobs(self):
        ok, text = self.torture('old', ('CompModel.h', 'if (fz::nPotGroups) m.setPotsRt(pots_.data());', '')); self.assertFalse(ok, text); self.assertIn('knobs', text)

    def test_state_kept_over_stop_and_play(self):
        ok, text = self.torture('stop', ('DspCore.h', 'rate=sr;capacity=maxBlock;block.prepare(sr,maxBlock);', 'rate=sr;capacity=maxBlock;if(!once){once=true;block.prepare(sr,maxBlock);}'), ('DspCore.h', 'int capacity=8193;', 'int capacity=8193;bool once=false;'))
        self.assertFalse(ok, text); self.assertIn('prepare', text)

    def test_block_size_heard(self):
        ok, text = self.torture('cut', ('DspCore.h', 'block.process(ch,nch,n,p,bypass,sc,scChannels);', 'block.process(ch,nch,n,p,bypass,sc,scChannels);ch[0][0]*=0.999f;')); self.assertFalse(ok, text); self.assertIn('block', text)

    def test_nan_let_through(self):
        ok, text = self.torture('nan', ('DspCore.h', 'block.process(ch,nch,n,p,bypass,sc,scChannels);', 'const float x0=ch[0][0];block.process(ch,nch,n,p,bypass,sc,scChannels);ch[0][0]+=0*x0;')); self.assertFalse(ok, text); self.assertIn('NaN', text)

    def test_product_that_does_not_compile(self):
        ok, text = self.torture('bad', ('DspCore.h', 'int capacity=8193;', 'int capacity=;')); self.assertFalse(ok, text); self.assertIn('FAIL', text)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
