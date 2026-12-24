#!/usr/bin/env python3
"""The numbers the maker prints become target rows (MP566 trial 25/12: the manual prints "15 Hz - 30 kHz, +/-1 dB", targets.tsv had no FR row, and a model 2.6 dB off went on). usage: test_anchor_specs.py <gmk.py>; rc 0 = all pass."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); bad = 0; T = tempfile.mkdtemp(prefix='gmk_specs_'); P = os.path.join(T, 'p'); os.makedirs(P + '/sources')
def chk(w, ok, got=''):
    global bad; bad += not ok; print(f'  {"PASS" if ok else "FAIL"}  {w}' + ('' if ok else f'\n        got: {str(got)[-1500:]}'))
def run(*a): r = subprocess.run([sys.executable, '-X', 'utf8', '-I', G, *a, '--root', P], capture_output=True, text=True, encoding='utf-8', cwd=T); return r.returncode, r.stdout + r.stderr
W = lambda p, s: open(os.path.join(P, p), 'w', encoding='utf-8').write(s)
W('DECISIONS.md', '# XQ700 | Sổ\n\n## Gate\n\n- sources: sources/manifest.tsv\n- targets: targets.tsv\n')
MAN = '''XQ700 user manual
The IN pot sets the gain and at 20 dB the distortion is audible.
Input impedance of mic input           f=1kHz                                            1.5 kOhm
Maximum input level                                                                      > +20 dBu @ 30 Hz
Maximum output level before clipping   f=1kHz                                            +26 dBu
Minimum gain                                                                             -oo
Maximum gain                           HIGH                                              +68 dB
Frequency response                     Deviation=+/-1dB                                  15 Hz - 30 kHz
Total harmonic distortion (THD)        f = 1kHz, Gain = +40 dB, Out level = +10dBu       < 0.04%
EIN                                    Zin = 0, Bandwidth=0-30kHz                        -125 dBu
'''
W('sources/man.txt', MAN); W('sources/ds.txt', 'ZZ12 transformer data\nFrequency response: 30 Hz - 25 kHz +/-1.5 dB\n')
for i, f in (('man', 'man.txt'), ('ds', 'ds.txt')): run('sources', 'add', i, 'sources/' + f, '--page', '1')
s0 = lambda: run('stage', 'check', 'S0')[1]
o = s0(); chk('no targets: S0 names each printed number', all(x in o for x in ('Frequency response', '15 Hz', 'Maximum gain', '68', '0.04', '26 dBu', '20 dBu')) and 'anchor specs' in o, o)
chk('NEG prose, input impedance, EIN and the datasheet of a part are not asked for', not any(x in o for x in ('audible', '1.5 kOhm', '-125', '25 kHz')), o)
rc, d = run('anchor', 'specs'); rows = [l.split('\t') for l in d.splitlines() if l and not l.startswith('#')]
R = {(r[1], r[3].split(';')[0], r[4], r[5], r[6]) for r in rows if len(r) == 10}
chk('anchor specs prints ready rows', rc == 0 and {('fr_db', 'f=15', '-', '0', '1'), ('fr_db', 'f=30000', '-', '0', '1'), ('out_dbu', 'f=1000', '-68', '0', 'res=1'), ('thd_max_pct', 'f=1000', '-30', '0.04', '-'), ('thd_max_pct', 'f=30', '20', '1', '-')} <= R, d)
chk('every row names the source and quotes the line', rows and all(r[7] == 'man' and r[8] == 'service_manual' and r[2] == 'holdout' for r in rows), rows)
W('targets.tsv', d); o = s0(); chk('the printed rows put into targets.tsv: nothing left to ask', 'anchor specs' not in o, o)
keep = [l for l in d.splitlines() if 'f=30000' not in l]; W('targets.tsv', '\n'.join(keep) + '\n'); o = s0(); chk('NEG one end of the response removed: named again', '30000 Hz' in o and 'Maximum gain' not in o, o)
W('targets.tsv', '\n'.join(keep) + '\n# skip man fr 30000: the drawing itself rolls off, C8 47p across R22\n'); o = s0(); chk('a written reason settles it', 'anchor specs' not in o, o)
W('targets.tsv', '\n'.join(keep) + '\n# skip man fr 30000:\n'); chk('NEG a skip without a reason does not', '30000 Hz' in s0(), s0())
W('sources/man2.txt', MAN.replace('Deviation=+/-1dB                                  15 Hz - 30 kHz', '20Hz to 20kHz (+0/-0.5dB)').replace('XQ700 user', 'XQ700 mk2')); run('sources', 'add', 'man', 'sources/man2.txt', '--page', '1'); W('targets.tsv', '')
rc, d = run('anchor', 'specs'); chk('"20Hz to 20kHz (+0/-0.5dB)": the wider side is the tolerance', re.search(r'\tfr_db\tholdout\tf=20;ref_f=1000\t-\t0\t0\.5\t', d) and '\tf=20000;' in d, d)
# a second machine: the table of a product page as a web connector saves it (MP573, soundskulptor.com, read 25/12), first in sources/ev only
os.makedirs(P + '/sources/ev', exist_ok=True); W('sources/ev/S001.txt', '# XQ700\n| Measure | Conditions | Value |\n| Maximum output level before clip | f=1kHz | +27dBu |\n| Maximum gain |  | +70dB (+76dB in 300 Ohms) |\n| EIN | Zin=0 Bandwidth=0-30kHz | -126.5dBu |\n| Frequency response | Gain=+40dB  Zin=150 Deviation < 1dB | 10Hz-50kHz |\n| THD | f=1kHz Gain=+40dB | < 0.008% |\n| DI gain range |  | -22dB to +48dB |\n')
W('sources/man2.txt', 'XQ700 mk2, no numbers here\n'); run('sources', 'add', 'man', 'sources/man2.txt', '--page', '1'); W('targets.tsv', ''); o = s0()
chk('numbers on a saved page that is no source yet: S0 gives the command that makes it one', 'sources add' in o and 'sources/ev/S001.txt' in o, o)
run('sources', 'add', 'web573', 'sources/ev/S001.txt', '--page', '1'); rc, d = run('anchor', 'specs'); R = {(r[1], r[3].split(';')[0], r[4], r[5], r[6]) for r in (l.split('\t') for l in d.splitlines()) if len(r) == 10}
chk('a table with | is read: response, first gain, end of a gain range, THD', {('fr_db', 'f=10', '-', '0', '1'), ('fr_db', 'f=50000', '-', '0', '1'), ('out_dbu', 'f=1000', '-70', '0', 'res=1'), ('out_dbu', 'f=1000', '-48', '0', 'res=1'), ('thd_max_pct', 'f=1000', '-', '0.008', '-')} <= R and '126' not in d, d)
W('sources/again.txt', open(P + '/sources/ev/S001.txt', encoding='utf-8').read().replace('| THD', '| Noise')); run('sources', 'add', 'again', 'sources/again.txt', '--page', '1'); chk('the same numbers in a second source are asked for once', run('anchor', 'specs')[1].count('f=50000') == 1, run('anchor', 'specs')[1])
print(f'=> {"FAIL" if bad else "PASS"} ({bad} failed)'); sys.exit(1 if bad else 0)
