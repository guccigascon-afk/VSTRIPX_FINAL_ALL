#!/usr/bin/env python3
"""Evidence says which run made it (AGENT_ERRORS #70, #131, #136).
#131  a script rewrote the `# dsp sha256` line of a CPU report and kept the old figures: `check --release` passed, and `freeze` allows 3x on a CPU figure.
#136  an evidence folder held reports of two DSP versions: only the cited ones were compared with the source.
#70   an audit-diff report held tables and no command, so the next session had to guess the switches.
Usage: test_evidence_origin.py [gmk.py]"""
import contextlib, io, os, re, shutil, subprocess, sys, tempfile, unittest
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py'); REF = os.path.join(KIT, '..', 'fixtures', 'handwritten_ref')
from unittest import mock
from gmk import ospick
from gmk.core import dsp_stamp_line, ngspice_bin
from gmk.gate.validators import _validate_cpu


def gmk(cwd, *a):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    assert 'Traceback' not in r.stdout + r.stderr, r.stderr[-800:]
    return r


class Origin(unittest.TestCase):
    def setUp(self): self.td = tempfile.mkdtemp(prefix='gmk_origin_'); self.addCleanup(shutil.rmtree, self.td, True)

    def put(self, rel, text):
        p = os.path.join(self.td, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f: f.write(text)
        return p

    # ---- #131: the CPU report of the tool
    def cpu_report(self):
        """evidence/cpu_product.txt as `os-pick --cpu-only` writes it (compiler and bench replaced, the writer is real)"""
        self.put('dsp/source/CompModel.h', '// GMK_DK_BRIDGE\n'); self.put('DECISIONS.md', '## Gate\n- dsp: dsp/source/CompModel.h\n- dsp_src: dsp/source/*\n')
        run = lambda cmd, **k: subprocess.CompletedProcess(cmd, 0, 'stereo product, 1 kHz at 0.50 FS: 18.00% @ 48k\n', '')
        cwd = os.getcwd(); os.chdir(self.td)
        try:
            with mock.patch.object(ospick, 'build_cpp', lambda *a, **k: (0, '', 'fake')), mock.patch.object(ospick.subprocess, 'run', run), contextlib.redirect_stdout(io.StringIO()): ospick._cpu_product('dsp')
            with open('evidence/cpu_product.txt', encoding='utf-8') as f: return f.read()
        finally: os.chdir(cwd)

    def test_cpu_report_as_written_is_accepted(self):
        b = self.cpu_report(); self.assertIn('# dsp sha256 ', b); self.assertEqual(_validate_cpu(b, 'c'), [])
        self.assertEqual(_validate_cpu(b.replace('\n', '\r\n'), 'c'), [])                                     # git on Windows changes the line ends

    def test_cpu_report_with_a_new_stamp_and_old_figures_is_refused(self):
        b = self.cpu_report(); forged = re.sub(r'(CompModel\.h=)[0-9a-f]{8}', r'\g<1>deadbeef', b); self.assertNotEqual(b, forged)
        self.assertIn('edited after', ' '.join(_validate_cpu(forged, 'c')))

    def test_cpu_report_with_an_edited_figure_is_refused(self):
        self.assertIn('edited after', ' '.join(_validate_cpu(self.cpu_report().replace('18.00%', '8.00%'), 'c')))

    def test_line_added_after_the_seal_is_refused(self):
        self.assertIn('edited after', ' '.join(_validate_cpu(self.cpu_report() + 'stereo product, 15 kHz: 9.00% @ 48k\n', 'c')))

    def test_cpu_report_without_its_seal_is_refused(self):
        b = '\n'.join(l for l in self.cpu_report().splitlines() if not l.startswith('# seal ')) + '\n'
        self.assertIn('os-pick --cpu-only', ' '.join(_validate_cpu(b, 'c')))

    def test_the_figures_alone_still_ask_for_the_seal(self):
        b = '\n'.join(l for l in self.cpu_report().replace('18.00%', '8.00%').splitlines() if not l.startswith('# seal ')); no_gmk = '\n'.join(l for l in b.splitlines() if not l.startswith('# gmk '))
        for t in (no_gmk, '\n'.join(l for l in b.splitlines() if not l.startswith('#')), no_gmk.replace('stereo product, ', '')):
            with self.subTest(t): self.assertIn('os-pick --cpu-only', ' '.join(_validate_cpu(t if 'os-pick' in t else '# cmd: ./b\n' + t, 'c')))

    def test_a_rerun_in_memory_needs_no_seal_but_the_file_does(self):
        # `freeze` runs the command of the report again and reads what the tool prints: the seal is put on the file, never on the screen
        fresh = 'stereo product, 1 kHz at 0.50 FS: 18.00% @ 48k\n'; self.assertEqual(_validate_cpu(fresh, 'c', on_disk=False), []); self.assertIn('no `# seal', ' '.join(_validate_cpu(fresh, 'c')))
        self.assertTrue(_validate_cpu(fresh.replace('18.00%', '180.00%'), 'c', on_disk=False))

    def test_bench_written_by_hand_needs_no_seal(self):
        self.assertEqual(_validate_cpu('# cmd: g++ -O2 b.cpp -o b && ./b\nCPU 120.0 ns/spl PASS\n', 'c'), [])

    # ---- #136: one DSP version in evidence/
    def release(self, name=None, stamp=None, cite=False):
        P = os.path.join(self.td, 'P'); shutil.rmtree(P, True); shutil.copytree(REF, P); st = dsp_stamp_line(P); self.assertTrue(st.startswith('# dsp sha256 '), st)
        if name: self.put('P/' + name, (re.sub(r'=[0-9a-f]{8}', '=deadbeef', st, count=1) if stamp == 'old' else st) + '\nnull -90 dB\n')
        if cite:
            with open(os.path.join(P, 'DECISIONS.md'), 'a', encoding='utf-8') as f: f.write(f'\n- see `{name}`\n')
        r = gmk(P, 'check', '--root', '.', '--release'); return [l for l in r.stdout.splitlines() if 'evidence folder' in l]

    def test_uncited_report_of_another_dsp_version_is_refused(self):
        l = self.release('evidence/notes_old.txt', 'old'); self.assertEqual(len(l), 1); self.assertIn('FAIL', l[0]); self.assertIn('notes_old.txt', l[0])

    def test_naming_the_old_report_in_the_ledger_does_not_excuse_it(self):
        l = self.release('evidence/ear_old.txt', 'old', cite=True); self.assertEqual(len(l), 1); self.assertIn('ear_old.txt', l[0])

    def test_a_cited_old_report_counts_wherever_it_lies(self):
        for n in ('reports/ear_old.txt', 'tests/ear_old.txt', 'evidence/ear_old.md', 'evidence/ear_old.csv'):
            with self.subTest(n): l = self.release(n, 'old', cite=True); self.assertEqual(len(l), 1); self.assertIn(os.path.basename(n), l[0])

    def test_reports_that_do_not_count(self):
        for n, s in ((None, None), ('evidence/notes.txt', 'same'), ('evidence/superseded/notes_old.txt', 'old'), ('evidence/negctrl_gain.txt', 'old')):
            with self.subTest(n): self.assertEqual(self.release(n, s), [])

    # ---- #70
    @unittest.skipUnless(ngspice_bin(), 'NOT RUN: ngspice not installed')
    def test_audit_diff_names_its_command(self):
        self.put('a b.net', '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\n')
        o = gmk(self.td, 'audit-diff', 'a b.net', '--board', 'MAIN', '--gnd', '0V', '--in', 'IN', '--out', 'OUT').stdout
        self.assertRegex(o, r"(?m)^# cmd: python3 -I \S*gmk\.py audit-diff 'a b\.net' --board MAIN --gnd 0V --in IN --out OUT$")


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
