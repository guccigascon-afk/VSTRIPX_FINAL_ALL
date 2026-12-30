#!/usr/bin/env python3
"""`dk verify-cpp` in a Project whose Gate names the header of its `dk bridge` product tests that header without being told (exam row 27: three tries), as it ships, and does not touch it.
Usage: test_verify_cpp_gate_header.py <gmk.py>"""
import hashlib, os, re, shlex, shutil, subprocess, sys, tempfile, unittest
GMK = os.path.abspath(sys.argv[1]); KIT = os.path.dirname(os.path.dirname(GMK)); ROOT = os.path.dirname(KIT); sys.path.insert(0, os.path.dirname(GMK))
from gmk.core import dsp_stamp_line, gate_cfg
from gmk.gate import _generated_dk_headers, _validate_verify_cpp, release_verdict_bad
NET = '.section MAIN 1\nP1 POT 10k HI=IN W=W LO=0V\nR1 R 4k7 1=W 2=OUT\nSW1 SWITCH - C=OUT HI=DN LO=-\nD1 D 1N4148 A=DN K=0V\nD2 D 1N4148 A=0V K=DN\nD3 D 1N4148 A=OUT K=0V\nRL R 100k 1=OUT 2=0V\n'
CFG = 'CLEAN=SW1=LO;CLIP=SW1=HI,P1=0.7'; H = 'dsp/source/x_dk.h'
needs = unittest.skipUnless(any(map(shutil.which, ('g++', 'clang++', 'cl'))) and shutil.which('ngspice'), 'NOT RUN: a C++ compiler and ngspice are needed')

@needs
class GateHeader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(prefix='gmk_vcg_'); cls.addClassCleanup(t.cleanup); cls.d = t.name
        cls.NL = ['x.net', '--models', os.path.join(KIT, 'models', 'audio_std.lib'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT']
        cls.put('x.net', NET); cls.gate()
        shutil.copytree(os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4'), os.path.join(cls.d, 'dsp'))
        r = cls.gmk('dk', 'bridge', *cls.NL, '--rs', '150', '--linearize', 'D3', '--config', CFG, '--set', 'P1=1', '--outdir', 'dsp', '--name', 'x', '--os', '4'); assert r.returncode == 0, r.stdout + r.stderr
        cls.sha = cls.hdr()
    @classmethod
    def put(cls, p, tx):
        f = os.path.join(cls.d, p)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, 'w', encoding='utf-8') as fh:
            fh.write(tx)
        return f
    @classmethod
    def gate(cls, *hdrs):
        cls.text = '# X\n\n## Gate\n- net: x.net\n- dsp_src: dsp/source/*\n' + ''.join(f'- dsp: {h}@MAIN\n' for h in hdrs or (H,)); cls.put('DECISIONS.md', cls.text)
    @classmethod
    def hdr(cls):
        with open(os.path.join(cls.d, H), 'rb') as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    @classmethod
    def gmk(cls, *a): return subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], cwd=cls.d, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600)
    def vc(self, *a): return self.gmk('dk', 'verify-cpp', *self.NL, '--oracle-spice', '--level', '-40', '--dur', '0.02', '--bench-sec', '0.02', *a)
    def refused(self, body):
        """What `check --release` says about this file."""
        f = self.put('evidence/verify_cpp.txt', body); return _validate_verify_cpp(body, 'verify_cpp.txt', shipped_dk_headers=_generated_dk_headers(self.d, gate_cfg(self.text)), root=self.d) + release_verdict_bad(f, '')

    def test_1_first_try_is_release_evidence(self):
        self.gate(); r = self.vc(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertEqual(self.refused(r.stdout), []); self.assertEqual(self.hdr(), self.sha, 'the shipped header was written')
        self.assertRegex(r.stdout, r'(?m)^# header from the Gate: --outdir dsp/source --name x'); self.assertRegex(r.stdout, r'(?m)^# took \d+ s$'); self.assertRegex(r.stdout, r'(?m)^CLEAN +: null .*\n(.*\n)*CLIP +: null ')
        cmd = shlex.split(re.search(r'(?m)^# cmd: (.*)$', r.stdout).group(1))       # what freeze runs again
        for w in (['--outdir', 'dsp/source'], ['--name', 'x'], ['--rs', '150'], ['--linearize', 'D3']): self.assertEqual(cmd[cmd.index(w[0]):][:2], w)
        r2 = self.gmk(*cmd[3:]); self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr); self.assertEqual(self.refused(r2.stdout), []); self.assertNotIn('header from the Gate', r2.stdout)

    def test_2_a_wrong_product_is_still_caught(self):
        self.gate(); f = os.path.join(self.d, H)
        with open(f, encoding='utf-8') as fh:
            keep = fh.read()
        m = re.search(r'\{0,0,([\d.e+-]+)\}', keep)
        def _restore():
            with open(f, 'w', encoding='utf-8') as fh:
                fh.write(keep)
        self.addCleanup(_restore)
        with open(f, 'w', encoding='utf-8') as fh:
            fh.write(keep.replace(m.group(0), '{0,0,%r}' % (float(m.group(1)) * 1.05), 1))
        r = self.vc(); self.assertNotEqual(r.returncode, 0, r.stdout)
        r = self.vc('--rs', '0'); self.assertNotEqual(r.returncode, 0); self.assertIn('rs: header=150 vs cmd=0', r.stdout, 'an option given by hand is compared, not replaced')

    def test_2b_other_positions_than_the_header(self):
        """--set / --config other than the shipped header: used to compile it all and say `null 9.46 dB (FAIL)`; now it names the position and the option, before the compiler"""
        self.gate(); own = 'CLEAN=SW1=LO,P1=1;CLIP=SW1=HI,P1=0.7'
        for a, want, cure in ((('--config', CFG, '--set', 'P1=0.3'), 'CLEAN: P1 header=1 vs cmd=0.3', 'leave out --config and --set'), (('--config', 'CLIP=SW1=HI,P1=0.7'), 'header has 2 config(s) (CLEAN, CLIP), cmd 1 (CLIP)', 'leave out --config'), (('--config', own.replace('HI', 'LO')), 'CLIP: SW1 header=HI vs cmd=LO', 'leave out --config'),
                              (('--config', ';'.join(own.split(';')[::-1])), 'SW1', 'leave out --config'), (('--rs', '150', '--linearize', 'D3', '--outdir', 'dsp/source', '--name', 'x'), 'cmd 1 (MAIN)', f'give it --config "{own}"'),
                              (('--rs', '150', '--linearize', 'D3', '--outdir', 'dsp/source', '--name', 'x', '--set', 'P1=1'), 'cmd 1 (MAIN)', f'give it --config "{own}" and leave out --set')):
            r = self.vc(*a); self.assertEqual(r.returncode, 1, r.stdout); self.assertIn(want, r.stdout); self.assertIn(cure, r.stdout); self.assertNotIn('null ', r.stdout); self.assertNotIn('compile', r.stdout); self.assertEqual(r.stderr, ''); self.assertEqual(self.hdr(), self.sha)
        r = self.vc('--rs', '150', '--linearize', 'D3', '--outdir', 'dsp/source', '--name', 'x', '--config', own); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)      # what the last two lines tell

    def test_2c_the_same_positions_written_another_way(self):
        from gmk.dk.cli import _cfg_mismatch
        f = self.put('m.net', NET + 'P2A POT 10k HI=IN W=W2 LO=0V\nP2B POT 10k HI=IN W=W3 LO=0V\n')
        for h, c in (('SW1=LO,P1=1', 'P1=1.0,SW1=LO'), ('SW1=LO', 'SW1=LO,P1=0.5'), ('SW1=HI,P2=0.3', 'SW1=HI,P2A=0.3,P2B=.3'), ('SW1=HI,P1=1', 'SW?=HI,P1=1'), ('', 'P1=0.5'), ('', 'SW1=MID')): self.assertEqual(_cfg_mismatch(f, None, ['A=' + h], ['MAIN=' + c]), '', (h, c)); self.assertEqual(_cfg_mismatch(f, None, ['A=' + c], ['A=' + h]), '')
        for h, c in (('SW1=LO', 'SW1=HI'), ('', 'P1=1'), ('P2=0.3', 'P2A=0.3'), ('SW1=HI', '')): self.assertTrue(_cfg_mismatch(f, None, ['A=' + h], ['A=' + c]), (h, c))

    def test_3_no_bridge_header_or_two_of_them(self):
        shutil.copy(os.path.join(self.d, H), os.path.join(self.d, 'dsp/source/y_dk.h')); self.addCleanup(os.remove, os.path.join(self.d, 'dsp/source/y_dk.h'))
        self.addCleanup(self.gate)
        for hd in (('dsp/source/none_dk.h',), (H, 'dsp/source/y_dk.h')):
            self.gate(*hd); r = self.vc('--rs', '150', '--linearize', 'D3', '--config', CFG, '--set', 'P1=1'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('(temp)', r.stdout); self.assertNotIn('from the Gate', r.stdout)

    def test_3b_a_product_of_an_older_netlist(self):
        self.gate(); self.put('x.net', NET.replace('4k7', '4k8')); self.addCleanup(self.put, 'x.net', NET)
        r = self.vc('--rs', '150', '--linearize', 'D3', '--config', CFG, '--set', 'P1=1'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn('(temp)', r.stdout); self.assertRegex(r.stdout, r'(?m)^# header from the Gate not used: dsp/source/x_dk.h .*dk bridge')

    def test_4_the_gate_prints_the_command(self):
        self.gate(); r = self.vc('--rs', '150', '--linearize', 'D3', '--config', CFG, '--set', 'P1=1', '--outdir', 'other', '--name', 'z'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for body in (r.stdout, re.sub(r'other/z_dk.h', '/tmp/gmk_vcpp_x/gear_dk.h (temp)', r.stdout.replace(' --outdir other --name z', ''))):
            said = self.refused(body); self.assertTrue(said); self.assertNotIn('<dir>', ' '.join(said))
            m = [re.search(r'In the Project run: python3 -I \S*gmk\.py (dk verify-cpp .*--outdir dsp/source --name x) \(', s) for s in said]; m = [x for x in m if x]; self.assertEqual(len(m), 1, said)
            r2 = self.gmk(*shlex.split(m[0].group(1))); self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr); self.assertEqual(self.refused(r2.stdout), [], 'the printed command must be enough')

class Next(unittest.TestCase):
    def test_stage_next_asks_for_the_shipped_header(self):
        from gmk.stage import _next_dsp
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + '/dsp/source'); n = '# netlist netlist/x.net sha256 abcd1234\n'
            def w(p, t):
                with open(os.path.join(d, p), 'w', encoding='utf-8') as fh:
                    fh.write(t)
            w('audit_diff.txt', n + '=> PASS audit-diff\n'); w('os_pick.txt', n + '=> os-pick: use --os 2\n'); w(H, '// GENERATED by gmk 1 dk emit | netlist x.net sha256 abcd1234\n')
            for tag, want in ((' (temp)', 'verify-cpp'), ('', 'cpu-only')):
                w('verify_cpp.txt', f'{n}# verify-cpp header: x_dk.h{tag} sha256 12345678\noracle ngspice: gain\n'); self.assertIn(want, _next_dsp(d, [{'file': 'netlist/x.net', 'sha': 'abcd1234'}]))

if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
