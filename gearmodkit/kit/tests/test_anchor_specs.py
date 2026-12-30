#!/usr/bin/env python3
"""The numbers the maker prints become target rows (MP566 trial 25/12: the manual prints "15 Hz - 30 kHz, +/-1 dB", targets.tsv had no FR row, and a model 2.6 dB off went on). usage: test_anchor_specs.py <gmk.py>; rc 0 = all pass."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); bad = 0; T = tempfile.mkdtemp(prefix='gmk_specs_'); P = os.path.join(T, 'p'); os.makedirs(P + '/sources')
def chk(w, ok, got=''):
    global bad; bad += not ok; print(f'  {"PASS" if ok else "FAIL"}  {w}' + ('' if ok else f'\n        got: {str(got)[-1500:]}'))
def run(*a): r = subprocess.run([sys.executable, '-X', 'utf8', '-I', G, *a, *(['--new-version', 'this test rewrites its manuals'] if a[:2] == ('sources', 'add') else []), '--root', P], capture_output=True, text=True, encoding='utf-8', cwd=T); return r.returncode, r.stdout + r.stderr
def W(p, s):
    with open(os.path.join(P, p), 'w', encoding='utf-8') as f: return f.write(s)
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
chk('anchor specs prints ready rows', rc == 0 and {('out_dbu', 'f=15', '-60', '0', '1'), ('out_dbu', 'f=30000', '-60', '0', '1'), ('out_dbu', 'f=1000', '-68', '0', 'res=1'), ('thd_max_pct', 'f=1000', '-30', '0.04', '-'), ('thd_max_pct', 'f=30', '20', '1', '-'), ('thd_max_pct', 'f=1000', '26', '1', '-')} <= R, d)
chk('every row names the source and quotes the line', rows and all(r[7] == 'man' and r[8] == 'service_manual' and r[2] == 'holdout' for r in rows), rows)
W('targets.tsv', d); o = s0(); chk('the printed rows put into targets.tsv: nothing left to ask', 'anchor specs' not in o, o)
keep = [l for l in d.splitlines() if 'f=30000' not in l]; W('targets.tsv', '\n'.join(keep) + '\n'); o = s0(); chk('NEG one end of the response removed: named again', '30000 Hz' in o and 'Maximum gain' not in o, o)
W('targets.tsv', '\n'.join(keep) + '\n# skip man fr 30000: the drawing itself rolls off, C8 47p across R22\n'); o = s0(); chk('a written reason settles it', 'anchor specs' not in o, o)
W('targets.tsv', '\n'.join(keep) + '\n# skip man fr 30000:\n'); chk('NEG a skip without a reason does not', '30000 Hz' in s0(), s0())
W('sources/man2.txt', MAN.replace('Deviation=+/-1dB                                  15 Hz - 30 kHz', '20Hz to 20kHz (+0/-0.5dB)').replace('XQ700 user', 'XQ700 mk2')); run('sources', 'add', 'man', 'sources/man2.txt', '--page', '1'); W('targets.tsv', '')
rc, d = run('anchor', 'specs'); chk('"20Hz to 20kHz (+0/-0.5dB)": the wider side is the tolerance', re.search(r'\tout_dbu\tholdout\tf=20;ref_f=1000\t-60\t0\t0\.5\t', d) and '\tf=20000;' in d, d)
# a second machine: the table of a product page as a web connector saves it (MP573, soundskulptor.com, read 25/12), first in sources/ev only
os.makedirs(P + '/sources/ev', exist_ok=True); W('sources/ev/S001.txt', '# XQ700\n| Measure | Conditions | Value |\n| Maximum output level before clip | f=1kHz | +27dBu |\n| Maximum gain |  | +70dB (+76dB in 300 Ohms) |\n| EIN | Zin=0 Bandwidth=0-30kHz | -126.5dBu |\n| Frequency response | Gain=+40dB  Zin=150 Deviation < 1dB | 10Hz-50kHz |\n| THD | f=1kHz Gain=+40dB | < 0.008% |\n| DI gain range |  | -22dB to +48dB |\n')
W('sources/man2.txt', 'XQ700 mk2, no numbers here\n'); run('sources', 'add', 'man', 'sources/man2.txt', '--page', '1'); W('targets.tsv', ''); o = s0()
chk('numbers on a saved page that is no source yet: S0 gives the command that makes it one', 'sources add' in o and 'sources/ev/S001.txt' in o, o)
run('sources', 'add', 'web573', 'sources/ev/S001.txt', '--page', '1'); rc, d = run('anchor', 'specs'); R = {(r[1], r[3].split(';')[0], r[4], r[5], r[6]) for r in (l.split('\t') for l in d.splitlines()) if len(r) == 10}
chk('a table with | is read: response, first gain, end of a gain range, THD', {('out_dbu', 'f=10', '-60', '0', '1'), ('out_dbu', 'f=50000', '-60', '0', '1'), ('out_dbu', 'f=1000', '-70', '0', 'res=1'), ('out_dbu', 'f=1000', '-48', '0', 'res=1'), ('thd_max_pct', 'f=1000', '-', '0.008', '-')} <= R and '126' not in d, d)
with open(P + '/sources/ev/S001.txt', encoding='utf-8') as f: s001 = f.read()
W('sources/again.txt', s001.replace('| THD', '| Noise')); run('sources', 'add', 'again', 'sources/again.txt', '--page', '1'); chk('the same numbers in a second source are asked for once', run('anchor', 'specs')[1].count('f=50000') == 1, run('anchor', 'specs')[1])
# lines of other makers (UA/UREI 1176LN, Rupert Neve Designs 511 and 5211, AMS Neve 1073, API 512c / T12 / TCS, Teletronix LA-2A, read 25/12) and lines that must give nothing. Every case is compared as an exact set of (metric, f, in_dbu, target, tol): a wrong number fails as well as a missing one.
NO = 'thd_max_pct'; CASES = [
 ('range then tolerance; gain with its own tolerance', 'Frequency Response           20 Hz to 20 kHz ± 1 dB\nGain                         45 dB, ± 1 dB', {('out_dbu', '20', '-60', '0', '1'), ('out_dbu', '20000', '-60', '0', '1'), ('out_dbu', '1000', '-45', '0', '1')}),
 ('20,000 is twenty thousand', 'FREQUENCY RESPONSE: ±1 dB, 20-20,000 Hz.', {('out_dbu', '20', '-60', '0', '1'), ('out_dbu', '20000', '-60', '0', '1')}),
 ('0,005 % and 0,5 dB are decimals', 'THD: 0,005 %\nFrequency response: 20 Hz - 20 kHz ±0,5 dB', {(NO, '1000', '-', '0.005', '-'), ('out_dbu', '20', '-60', '0', '0.5'), ('out_dbu', '20000', '-60', '0', '0.5')}),
 ('cps and kc', 'Frequency response: ±1 dB, 30 to 15,000 cps\nBandwidth: ±2 dB 20 cps to 18 kc', {('out_dbu', '30', '-60', '0', '1'), ('out_dbu', '15000', '-60', '0', '1'), ('out_dbu', '20', '-60', '0', '2'), ('out_dbu', '18000', '-60', '0', '2')}),
 ('.3 without a zero and without dB', '| **Frequency Response:** | +0, -.3, 30 to 20 kHz |', {('out_dbu', '30', '-60', '0', '0.3'), ('out_dbu', '20000', '-60', '0', '0.3')}),
 ('(+0dB / -1dB)', '| **Frequency Response:** | 20Hz – 30kHz (+0dB / -1dB) |', {('out_dbu', '20', '-60', '0', '1'), ('out_dbu', '30000', '-60', '0', '1')}),
 ('a level at a frequency is that level, not 0 dB', 'Frequency Response:   +/-0.5dB 20Hz to 20kHz, -3dB at 40kHz Eq Out.', {('out_dbu', '20', '-60', '0', '0.5'), ('out_dbu', '20000', '-60', '0', '0.5'), ('out_dbu', '40000', '-60', '-3', '-')}),
 ('-3 dB ends', 'Frequency Response: 10Hz – 35kHz (−3dB)', {('out_dbu', '10', '-60', '-3', '-'), ('out_dbu', '35000', '-60', '-3', '-')}),
 ('two ranges, each its own tolerance', 'Frequency response: ±0.5 dB 20 Hz to 20 kHz, ±3 dB 5 Hz to 80 kHz', {('out_dbu', '20', '-60', '0', '0.5'), ('out_dbu', '20000', '-60', '0', '0.5'), ('out_dbu', '5', '-60', '0', '3'), ('out_dbu', '80000', '-60', '0', '3')}),
 ('response under a heading, wrapped', 'FREQUENCY RESPONSE\nMain output, no load\n        Main Output\t\t\t+/- 0.1dBu from 10Hz to \t\t\n\t\t\t     31.5kHz\n\t\t\t     -2.6dB @ 120kHz\n', {('out_dbu', '10', '-60', '0', '0.1'), ('out_dbu', '31500', '-60', '0', '0.1'), ('out_dbu', '120000', '-60', '-2.6', '-')}),
 ('.05 % is not 5 %; the level is at the output', 'Distortion:    Less than .05% @ +4dBu out, Less than .1% @ +28dBu out', {(NO, '1000', '4 out', '0.05', '-'), (NO, '1000', '28 out', '0.1', '-')}),
 ('THD over a band: both ends; the meter bandwidth is no test frequency', 'Distortion:           (80kHz bandwidth) Not more than 0.07% from 50Hz to 10kHz at +20dBu output', {(NO, '50', '20 out', '0.07', '-'), (NO, '10000', '20 out', '0.07', '-')}),
 ('THD at a printed input level', 'TOTAL HARMONIC DISTORTION AND NOISE\n @ 1kHz, +20dBu output level, no load.             Better than 0.0025%\n @ 20Hz, +20dBu output level, no load.             0.025% Typical (2nd and\n                                             3rd harmonic)\n\nTOTAL HARMONIC DISTORTION AND NOISE WITH SILK ENGAGED\n TEXTURE @ min\n @ 100Hz, +20dBu input level, no load              0.015%, mostly 3rd\n                                             harmonic (typical)\n\n TEXTURE @ max\n @ 100Hz, +20dBu input level, no load              2%, mostly 2nd harmonic\n', {(NO, '1000', '20 out', '0.0025', '-'), (NO, '20', '20 out', '0.025', '-'), (NO, '100', '20', '0.015', '-'), (NO, '100', '20', '2', '-')}),
 ('headings above the values (web page)', '#### Frequency Response\n\n+0/-1 dB 30 Hz to 15kHz\n\n#### Gain\n\n40 dB ±1dB\n\n#### Input Level\n\n+16 dB maximum\n\n#### Output Level\n\n+10 dB nominal, +16 dB maximum\n\n#### Distortion\n\nLess than 0.5% THD (0.25% typical) at ±10 dBm\n\n#### Noise\n\n70 dB below +10 dBm output level\n', {('out_dbu', '30', '-60', '0', '1'), ('out_dbu', '15000', '-60', '0', '1'), ('out_dbu', '1000', '-40', '0', '1'), (NO, '1000', '16', '1', '-'), (NO, '1000', '16 out', '1', '-'), (NO, '1000', '-', '0.5', '-')}),
 ('bold headings (web page)', '**MAXIMUM INPUT LEVEL**@ 1 kHz:+26 dBu\n\n**MAXIMUM OUTPUT LEVEL**  \n1 kHz: +26.5 dBu  \n20 Hz to 30kHz +25 dBu\n', {(NO, '1000', '26', '1', '-'), (NO, '1000', '26.5 out', '1', '-'), (NO, '20', '25 out', '1', '-'), (NO, '30000', '25 out', '1', '-')}),
 ('the channels of one line and of the next line', 'Gain Range:    MIC: 14dB min. 68dB max.\nINST: 14dB min. 50dB max.\n\nMaximum Input Levels:  MIC: +8dBu\nINST: +36dBu\n', {('out_dbu', '1000', '-68', '0', 'res=1'), ('out_dbu', '1000', '-50', '0', 'res=1'), (NO, '1000', '8', '1', '-'), (NO, '1000', '36', '1', '-')}),
 ('a second setting on the next line', '**TOTAL HARMONIC DISTORTION AND NOISE (WITH SILK ENGAGED)**TEXTURE @ min, 100 Hz, +20 dBu O/P level, no load: 0.03%, mostly 3rd harmonic  \nTEXTURE @ max, 100 Hz, +20 dBu O/P level, no load: 1.5%, mostly 2nd harmonic', {(NO, '100', '20 out', '0.03', '-'), (NO, '100', '20 out', '1.5', '-')}),
 ('the maximum gain among the lines under one label', 'GAIN: Microphone preamp level control \n 34dB nominal gain \n 68dB maximum gain \n 14dB minimum gain with -20dB pad engaged', {('out_dbu', '1000', '-68', '0', 'res=1')}),
 ('two levels behind commas; clipping level', '| **Maximum Input Levels:** | MIC, +8 dBu, Unbal HI-Z Input, +36 dBu |\n| **Clipping Level:** | +30 dBu |', {(NO, '1000', '8', '1', '-'), (NO, '1000', '36', '1', '-'), (NO, '1000', '30 out', '1', '-')}),
 ('gain ranges: the top, not the step, not the minus of a dash', 'Gain: 10-60 dB\nDI gain range: +40 dB to -10dB in 5dB steps', {('out_dbu', '1000', '-60', '0', 'res=1'), ('out_dbu', '1000', '-40', '0', 'res=1')}),
 ('gain and maximum output inside the lines Input and Output', 'Microphone Input:     Input Impedance 300W or 1200W, gain +80db to +20dB in\n                      5dB steps.\n\nOutput:               Maximum output is >+26dBu into 600W. Output impedance is\n                      75W @1kHz.\n', {('out_dbu', '1000', '-80', '0', 'res=1'), (NO, '1000', '26 out', '1', '-')}),
 ('dBV is 2.2 dB above dBu; plain dB with its reference', 'Maximum input level: +10 dBV\nPeak input level: +20 dB (Ref. 0.775 volts rms)', {(NO, '1000', '12.2', '1', '-'), (NO, '1000', '20', '1', '-')}),
 ('a gain at a printed frequency', 'Open loop gain    @20Hz    118dB', {('out_dbu', '20', '-118', '0', 'res=1')}),
 ('the dB in the label; two frequencies for one level', 'Bandwidth (-3 dB): 5 Hz to 100 kHz\nFrequency response: ±0.5 dB, 20 Hz to 20 kHz; -1 dB at 8 Hz and 60 kHz', {('out_dbu', '5', '-60', '-3', '-'), ('out_dbu', '100000', '-60', '-3', '-'), ('out_dbu', '20', '-60', '0', '0.5'), ('out_dbu', '20000', '-60', '0', '0.5'), ('out_dbu', '8', '-60', '-1', '-'), ('out_dbu', '60000', '-60', '-1', '-')}),
 ('gain tolerance in brackets; a lamp is no maximum', 'Maximum Gain: 45 dB (±1 dB)\nMaximum output level: +26 dBu into 10k ohm. Clip LED at +23 dBu', {('out_dbu', '1000', '-45', '0', '1'), (NO, '1000', '26 out', '1', '-')}),
 ('"label= value" with the bullets of a DTP font; the maker prints the THD of his levels', ' \u0178 Maximum input level: +18dBu or 4.8V RMS @ 0.01% THD\n \u0178 Maximum Output with 100 kOhm load= +30dBu @.009%THD+N, BW 22Hz-22Khz, 1Khz sine\n \u0178 Frequency Response= -0.15dB @ 10Hz, -0.1dB @ 20KHz\n \u0178 Total Harmonic Distortion (2kHz sine @ +4dBu, BW 22Hz-22kHz) = 0.004 % THD+N\n \u0178 Maximum Gain= 13 dB', {(NO, '1000', '18', '0.01', '-'), (NO, '1000', '30 out', '0.009', '-'), ('out_dbu', '10', '-60', '-0.15', '-'), ('out_dbu', '20000', '-60', '-0.1', '-'), (NO, '2000', '-', '0.004', '-'), ('out_dbu', '1000', '-13', '0', 'res=1')}),
 ('one space between label and value, a second column on the page', 'Maximum Input Level +21dBu\nMaximum Output Level +22dBu into 10k Ohms Load                     Conforming to IEC 127-2\nFrequency response 20 Hz - 20 kHz ±1 dB', {(NO, '1000', '21', '1', '-'), (NO, '1000', '22 out', '1', '-'), ('out_dbu', '20', '-60', '0', '1'), ('out_dbu', '20000', '-60', '0', '1')}),
 ('a bullet is a line of its own; of two prints of one frequency the one with a tolerance', '* Frequency response 1 dB, 30 to 15,000 cps\n* Output level of 10 dBm and 40 dB gain\n* Low noise – less than 70 dB below ±10 dBm output\n\n#### Frequency Response\n\n+0/-1 dB 30 Hz to 15kHz', {('out_dbu', '30', '-60', '0', '1'), ('out_dbu', '15000', '-60', '0', '1')}),
 ('dot leaders', 'Maximum gain ............ 66 dB', {('out_dbu', '1000', '-66', '0', 'res=1')}),
 ('NEG noise, gain reduction, IMD, filters, meters', 'Unity Gain\t\t\t\tBetter than -103dBV\nLine Out (+30 dB Gain): -98 dBV, -96 dBu\nNoise at maximum gain: -60 dB\nMaximum gain reduction: 20 dB\nIntermodulation distortion (SMPTE): 0.05 %\nHigh pass filter frequency range: 20 Hz to 250 Hz\nLow cut frequency range    @-3dB    110 Hz - 10 kHz\nOutput Peak Indication: +27dBu\nNominal output level: +4 dBu\nOutput Headroom (Referenced to +4dBu): 26dB\nNOISE\nWith Gain @ +66dB\t\tBetter than -60dB\nSignal to noise ratio: 81 dB, 30 Hz to 18 kHz', set()),
 ('NEG dates, serial and part numbers, addresses, pages, prices, prose', 'Revised: 2/01/16\nSerial No: 1176-2045\nGain cell part number: 910-0864-B\nOutput level pot: 65-00046\nMaximum output, page 22\nFrequency Response ........ 12\nDistortion pedal    20% off\nPrice of the gain upgrade: $ 45, 30 days\n8301 Patuxent Range Road, 20794\nControlled Distortion\nRunning most sources at 10% of the range through a 1 kHz tone\nDistortion\nThe 2% figure is what you hear when the level is +20 dBu at 1 kHz.\nOutput level of 10 dBm and 40 dB gain', set())]
def table(txt): W('sources/man2.txt', 'XQ700 data\n\n' + txt + '\n'); run('sources', 'add', 'man', 'sources/man2.txt', '--page', '1'); W('targets.tsv', ''); return run('anchor', 'specs')[1]
W('sources/ev/S001.txt', 'nothing\n'); W('sources/again.txt', 'nothing\n')
for i, f in (('web573', 'ev/S001.txt'), ('again', 'again.txt')): run('sources', 'add', i, 'sources/' + f, '--page', '1')
for w, txt, want in CASES:
    d = table(txt); got = {(r[1], r[3].split(';')[0][2:], r[4] + (' out' if ';at=out' in r[3] else ''), r[5], r[6]) for r in (l.split('\t') for l in d.splitlines()) if len(r) == 10}
    chk(w, got == want, f'missing {sorted(want - got)} wrong {sorted(got - want)}\n{d}')
    W('targets.tsv', d); chk(w + ': its own rows settle it', 'anchor specs' not in s0(), s0())
d = table('MAXIMUM INPUT LEVEL: +20 dB maximum (Ref. 0.775 volts rms).\n\nDISTORTION WITH SILK\n @ 100Hz, +20dBu input level   0.015%, mostly 3rd\n              harmonic (typical)\n\n12\n\n TEXTURE @ max\n @ 100Hz, +20dBu input level   2%, mostly 2nd'); q = [l.split('\t')[9] for l in d.splitlines() if l.count('\t') == 9]
chk('the note quotes the line as printed, with its own conditions only', len(q) == 3 and '(Ref. 0.775 volts rms).' in q[0] and 'harmonic (typical)' in q[1] and q[2] == 'DISTORTION WITH SILK: TEXTURE @ max @ 100Hz, +20dBu input level 2%, mostly 2nd', q)
chk('one row for the maximum, none for the lamp', table('Maximum output level: +26 dBu into 10k ohm. Clip LED at +23 dBu').count('\tthd_max_pct\t') == 1, '')
# 1 % THD at a maximum level: the kit's convention unless the maker prints the distortion
note = lambda d: [(r[5], r[9]) for r in (l.split('\t') for l in d.splitlines()) if len(r) == 10]
d = note(table('Maximum output level: +24 dBm into 600 ohm')); chk('maximum output without a THD: 1 % carries ĐOÁN in the note column', len(d) == 1 and d[0][0] == '1' and 'ĐOÁN' in d[0][1], d)
d = s0(); chk('S0 says it too', 'ĐOÁN' in d and '24 dBm' in d, d)
for t in ('Maximum output level: +18.3 dBu (at 0.5% THD+N)', 'Maximum output level at 0.5 % THD: +18.3 dBu', 'Distortion     > 0.2% T.H.D. from 50 Hz – 15 kHz\n               Output of +18.3 dBm with no greater than 0.5% T.H.D.'):
    d = [x for x in note(table(t)) if '18.3' in x[1]]; chk("the maker's own THD is the target, no ĐOÁN: " + t.splitlines()[-1].strip(), [x[0] for x in d] == ['0.5'] and 'ĐOÁN' not in d[0][1], d)
d = note(table('Input level: +16 dB maximum (1 % THD)')); chk('a level in dB without its reference: read as dBu, ĐOÁN', len(d) == 1 and 'ĐOÁN' in d[0][1] and 'dBu' in d[0][1], d)
W('sources/man2.txt', 'YY1 data\nGain: 40 dB\n'); run('sources', 'add', 'man', 'sources/man2.txt', '--page', '1'); d = run('anchor', 'specs')[1]; chk('a file that does not name the gear is said to be unread', re.search(r'(?m)^# not read: .*\bman\b', d), d)
# two documents of one machine (UA 1176LN manuals of 2002 and 2009): `> 0.5 %` is a misprint, the level stands in the wrapped cell
def two(a, b): W('sources/man2.txt', 'XQ700 data\n\n' + a + '\n'); W('sources/again.txt', 'XQ700 data\n\n' + b + '\n'); [run('sources', 'add', i, f'sources/{f}.txt', '--page', '1') for i, f in (('man', 'man2'), ('again', 'again'))]; W('targets.tsv', ''); return run('anchor', 'specs')[1]
def rows_of(d): return {(r[0], r[1], r[3], r[4], r[5], r[6], r[7]) for r in (l.split('\t') for l in d.splitlines()) if len(r) == 10}
LT = 'Distortion:       Less than 0.5% T.H.D. from 50 Hz to 15 kHz\n                  with limiting, at 1.1 seconds release setting.\n                  Output of +22 dBm with no greater than 0.5%\n                  T.H.D.'; GT = LT.replace('Less than', '>')
d = two(LT, GT); r = rows_of(d); chk('the level of the wrapped cell belongs to the same percentage of that cell', {x[2:5] for x in r} == {('f=50;at=out', '22', '0.5'), ('f=15000;at=out', '22', '0.5'), ('f=1000;at=out', '22', '0.5')}, d)
for d in (d, two(GT, LT)): chk('`>` against `less than`: the readable one is drafted, the conflict names both sources', 'CONFLICT' in d and all(x in d for x in ('"man"', '"again"')) and '> 0.5%' in d and 'Less than 0.5%' in d and len(rows_of(d)) == 3, d)
chk('NEG the row does not come from the misprint', all(x[6] == 'again' for x in rows_of(d) if 'f=1000;' not in x[2]), d)
d = two(GT, 'nothing'); chk('one document alone with `>`: drafted as a ceiling, marked ĐOÁN', 'printed as `>`' in d and 'ĐOÁN' in d and 'CONFLICT' not in d, d)
d = table('Distortion: 0.2% from 50 Hz to 15 kHz\n            Output of +18 dBm with no greater than 0.5% T.H.D.'); chk('NEG another percentage does not lend its level', ('f=50', '-', '0.2') in {x[2:5] for x in rows_of(d)}, d)
d = two('Gain: 45 dB', 'Gain: 40 dB'); chk('two values: both shown with their sources, neither is a row yet', 'CONFLICT' in d and '45 dB' in d and '40 dB' in d and not [l for l in d.splitlines() if re.match(r'M\d', l)] and d.count('# CHOOSE M') == 2, d)
o = s0(); chk('S0 names the conflict', 'CONFLICT' in o and '45 dB' in o and '40 dB' in o, o)
W('targets.tsv', d); chk('NEG the lines as printed settle nothing', 'CONFLICT' in s0(), s0())
W('targets.tsv', d.replace('# CHOOSE M1\t', 'M1\t')); o = s0(); chk('one of them chosen settles both', 'CONFLICT' not in o and 'anchor specs' not in o, o)
d = two('Frequency response: 20 Hz - 20 kHz +/-1 dB', 'Frequency response: 20 Hz - 20 kHz +/-0.5 dB'); chk('two tolerances for one response are a conflict too', d.count('CONFLICT') >= 2 and not [l for l in d.splitlines() if re.match(r'M\d', l)], d)
d = two('Maximum gain: 70 dB\nMinimum gain: 0 dB\nTHD: 0.01 % at 1 kHz', 'Maximum gain: 70 dB\nTHD: 0.01 % at 1 kHz\nFrequency response: 20 Hz - 20 kHz +/-1 dB'); chk('NEG the same numbers, or a number only one of them prints: no conflict', 'CONFLICT' not in d and len(rows_of(d)) == 5, d)
d = two('!   Frequency Response:       +/- 1 dB. 20Hz to 20 kHz\n\n!   Gain:                     45 dB, +/- 1dB', 'Gain: 45 dB, +/- 1dB'); chk('a `!` is the bullet of the 2002 manual', {x[2:5] for x in rows_of(d)} == {('f=20;ref_f=1000', '-60', '0'), ('f=20000;ref_f=1000', '-60', '0'), ('f=1000', '-45', '0')}, d)
d = two('Gain: 45 dB', 'The unit sounds good.'); chk('a document of the machine without a number is named', re.search(r'(?m)^# not read: .*again \(names XQ700, no number found\)', d), d)
two('nothing', 'nothing')
# a scan (UREI 1176LN SN 7652+: 29 pages without a text layer): named with its pages and the next command, never a quiet 0; the text of OCR is only shown, a person compares it with the page
def pdf(n): return '%%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Count %d/Kids[%s]>>endobj\n' % (n, ' '.join(f'{3 + k} 0 R' for k in range(n))) + ''.join(f'{3 + k} 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\n' for k in range(n)) + 'trailer<</Root 1 0 R>>\n'
W('sources/scan.pdf', pdf(3)); run('sources', 'add', 'scan', 'sources/scan.pdf', '--page', '1-3'); W('targets.tsv', ''); rc, d = run('anchor', 'specs')
chk('a scan: rc 1, its name, its pages, the next command, no `0 number(s)` that looks like a result', rc == 1 and all(x in d for x in ('scan', '3 page(s)', 'anchor specs --ocr')) and 'NOT A RESULT' in d, d)
o = s0(); chk('S0 names the scan too', '3 page(s)' in o and '--ocr' in o, o)
W('sources/scan2.pdf', pdf(3)); run('sources', 'add', 'scan2', 'sources/scan2.pdf', '--page', '1'); W('targets.tsv', '# skip scan scan 3: read by eye, the numbers are in the rows\n'); o = s0(); chk('NEG the reason for one scan does not settle another of as many pages', 'scan2' in o and '--ocr' in o, o); W('sources/n.txt', 'nothing\n'); run('sources', 'add', 'scan2', 'sources/n.txt', '--page', '1')
W('targets.tsv', '# skip scan scan 3: the pages are the drawing and the parts list, read by eye\n'); chk('a written reason settles it', '--ocr' not in s0() and run('anchor', 'specs')[0] == 0, s0())
B = os.path.join(T, 'bin'); os.makedirs(B); W('targets.tsv', '')
for n, sh in (('pdftoppm', 'for x; do o=$x; done; echo a > $o-1.png; echo b > $o-2.png'), ('tesseract', 'case $1 in *-1.png) echo "XQ700 LIMITER";; *) printf "Frequency Response: 20 Hz to 20 kHz +/- 1 dB\\nGain: 45 dB\\n";; esac')):
    with open(os.path.join(B, n), 'w') as f: f.write(f'#!/bin/sh\n{sh}\n')
    os.chmod(os.path.join(B, n), 0o755)
old = os.environ['PATH']; os.environ['PATH'] = B + os.pathsep + old; rc, d = run('anchor', 'specs', '--ocr'); os.environ['PATH'] = old
chk('--ocr reads the scan; its rows wait behind `# OCR ` for a look at the page', rc == 0 and d.count('# OCR M') == 3 and not re.search(r'(?m)^M\d', d) and '\tscan\t' in d and os.path.isfile(P + '/sources/scan.pdf.txt'), d)
o = s0(); chk('S0 asks for the numbers until the rows are taken', '45 dB' in o and '--ocr' not in o, o)
W('targets.tsv', d.replace('# OCR M', 'M')); chk('taken: settled', 'anchor specs' not in s0(), s0())
W('sources/ds2.pdf', pdf(2)); W('sources/ds2.pdf.txt', 'ZZ9 transistor\nVCEO 60 V\n'); run('sources', 'add', 'ds2', 'sources/ds2.pdf', '--page', '1'); d = run('anchor', 'specs')[1]; chk('NEG the scan of a part, once read, gives no row and no complaint', '60' not in d and 'ds2 (does not name XQ700' in d and '--ocr' not in s0(), d)
os.remove(P + '/sources/scan.pdf.txt'); W('targets.tsv', '# skip scan scan 3: read by eye, nothing in it\n')
W('sources/ds2.pdf.txt', 'Specifications\nGain: 45 dB\n'); d = run('anchor', 'specs')[1]; chk('a scan whose pages hold numbers but not the name of the machine: said, with what to do', re.search(r'ds2 .*does not name XQ700, yet holds 1 number\(s\).*ds2\.pdf\.txt', d) and 'NOT A RESULT' in d and 'yet holds 1' in s0(), d)
W('sources/ds2.pdf.txt', 'The XQ-7OO\nGain: 45 dB\n'); d = run('anchor', 'specs')[1]; chk('the name as OCR reads it (O for 0) and with a hyphen', '# OCR M1\t' in d and '-45' in d, d); W('sources/ds2.pdf.txt', 'x\n')
W('sources/dr.pdf', pdf(1)); run('sources', 'add', 'dr', 'sources/dr.pdf', '--page', '1', '--drawing'); chk('NEG a drawing without text is listed, S0 does not ask', 'dr (1 page(s) without text' in run('anchor', 'specs')[1] and '--ocr' not in s0(), run('anchor', 'specs')[1])
# one term of a sum is no gain (designer's post on the MP573); the prose of a forum post or a review is not drafted, whoever wrote it
SUM = 'Total max gain: 6dB (input TX) + 35dB (stage 1) + 25dB (stage 2) + 4dB (output TX) = 70dB'
d = two(SUM, 'nothing'); chk('a sum in a document of the maker: the value after `=`', {x[2:5] for x in rows_of(d)} == {('f=1000', '-70', '0')}, d)
d = two('Gain: 40 dB + 20 dB', 'nothing'); chk('NEG a sum without its result gives no row', not rows_of(d), d)
d = two('Gain: 40 dB (45 dB max)\nDI gain range: -10 dB to +48 dB', 'nothing'); chk('NEG brackets and ranges are no sums', {x[3] for x in rows_of(d)} == {'-40', '-48'}, d)
two('nothing', 'nothing'); run('sources', 'add', 'scan', 'sources/n.txt', '--page', '1')
W('sources/post.txt', 'XQ700 is there!\n' + SUM + '\nFrequency response: 20 Hz - 20 kHz +/-1 dB\n')
for note, forum in (('designer, https://groupdiy.com/threads/xq700-is-there.40529', 1), ('Sound On Sound Apr 2012 review', 1), ('https://www.maker.com/xq700.html', 0)):
    run('sources', 'add', 'post', 'sources/post.txt', '--page', '1', '--note', note); d = run('anchor', 'specs')[1]
    chk(('a forum post or a review: no row, the numbers are named: ' if forum else 'NEG the page of the maker is still read: ') + note, (not rows_of(d) and re.search(r'post \(a forum post or a review.*3 number\(s\).*gain 70', d) and 'anchor specs' not in s0()) if forum else len(rows_of(d)) == 3, d)
W('sources/post.txt', 'XQ700 is there!\nReply #3\nPosts: 15\nGain: 40 dB\n'); run('sources', 'add', 'post', 'sources/post.txt', '--page', '1'); d = run('anchor', 'specs')[1]; chk('a forum page is known by its own marks when the note says nothing', not rows_of(d), d)
W('sources/post.txt', 'nothing\n'); run('sources', 'add', 'post', 'sources/post.txt', '--page', '1')
# bench tables a maker prints for builders (TS500: soundskulptor.com forum topics 83 and 134; the hand-written rows of the room are the reference). The same table as a web connector gives it: with `|`, or one cell a line
J = 'JPK\nAdministrator\nHero Member\nPosts: 1503\nTesting your XQ700\n'; N = J.replace('JPK\nAdministrator', 'Christoph\nNewbie').replace('1503', '7'); HB = ('Conditions', 'Switch position', 'Output voltage (VAC)')
SP = [("SPEED on 7.5'", 0), ("SPEED on 15'", 1), ("SPEED on 30'", 2)]; LF = ['TAPE SAT on left', 'BIAS on center', 'Both pots on 10']
BT = [('sine 1kHz, 0.4VAC', ['(on input XLR between pins 2&3)', 'BIAS on right', 'TS500 ON', 'Both pots on 10'], [('TAPE SAT on left', '9.2'), ('TAPE\nSAT on center', '7.4'), ('TAPE\nSAT on right', '7.1')])] + [
      (f'sine {f} – 0.25VAC', LF[:1] + [b] + LF[2:], [(SP[k][0], v) for k, v in enumerate(vs[:3])] + [(x, v) for x, v in zip(ex, vs[3:])]) for f, b, vs, ex in (
      ('40 Hz', LF[1], ('9.4', '8.5', '7.5'), ()), ('60 Hz', LF[1], ('7.5', '9.3', '8.7'), ()), ('80 Hz', LF[1], ('5.4', '7.9', '9.3', '6.1'), ('BIAS on right',)), ('10kHz', 'BIAS on left', ('2.5', '4.1', '5.1', '5.1'), ("SPEED on 7.5' and\nBIAS on right",)))]
def bench(pipe, hb=HB, bt=BT):
    o = ''
    for sig, com, rows in bt:
        c = ['Input signal = ' + sig] + com; o += '\n|  |  |  |\n| --- | --- | --- |\n| ' + ' | '.join(f'**{h}**' for h in hb) + ' |\n' if pipe else '\n'.join(hb) + '\n'
        for k in range(max(len(c), len(rows))):
            a = c[k] if k < len(c) else ''; b, v = rows[k] if k < len(rows) else ('', ''); v = v and v + 'V'
            o += f'| {a} | {b} | {v} |\n'.replace('TAPE\nSAT', 'TAPE SAT').replace('and\nBIAS', 'and BIAS') if pipe else ''.join(x + '\n' for x in (a, b, v) if x)
    return o + '\n«\nLast Edit: May 17, 2021\n»\nLogged\n'
db = lambda v: 20 * __import__('math').log10(float(v) / 0.7745966692)
WANT = {(f'f={f}', f'{db(vi):.3f}', f'{db(vo):.2f}') for f, vi, vos in ((1000, .4, '9.2 7.4 7.1'), (40, .25, '9.4 8.5 7.5'), (60, .25, '7.5 9.3 8.7'), (80, .25, '5.4 7.9 9.3 6.1'), (10000, .25, '2.5 4.1 5.1')) for vo in vos.split()}
TPS = "Here are the values taken from a working unit:  \nInput=1kHz-0.4VAC, Both pot at 10, SPEED on 30', SAT on -, BIAS on right,  \nTP1 = 1.4 VAC  \nTP2 = 6.0 VAC  \nTP3.4.5 = 2.7 VAC  \nTP6 = 2.5 VAC  \nTP7 = 4.9 VAC  \nThese value may change 10% from unit to unit because of the input potentiometer precision.\n"
def forum(txt, url='https://www.maker.com/forum/index.php?topic=83.0'): W('sources/post.txt', 'XQ700\n' + txt); run('sources', 'add', 'post', 'sources/post.txt', '--page', '1', '--note', url); W('targets.tsv', ''); return run('anchor', 'specs')[1]
B3 = lambda d: {x[2:5] for x in rows_of(d)}; QT = lambda d: [l.split('\t')[9] for l in d.splitlines() if l.count('\t') == 9]; two('nothing', 'nothing')
for pipe in (1, 0):
    d = forum(J + bench(pipe)); w = 'with |' if pipe else 'one cell a line'; q = QT(d)
    chk(f'the bench table {w}: 17 readings, f, input and output in dBu', B3(d) == WANT and len(q) == 17, f'missing {sorted(WANT - B3(d))} wrong {sorted(B3(d) - WANT)} {len(q)}\n{d}')
    chk(f'the conditions of its row and of its table are quoted ({w})', len(q) == 17 and q[1].startswith('7.4 VAC') and 'TAPE SAT on center' in q[1] and 'SAT on left' not in q[1] and all(x in q[1] for x in ('BIAS on right', 'Both pots on 10', '0.4 VAC')) and "SPEED on 7.5' and BIAS on right" in q[16] and 'BIAS on left' in q[16], q)
    chk(f'grade forum, the rows settle S0 ({w})', d.count('\tforum\t') == 17 and (W('targets.tsv', d), 'anchor specs' not in s0())[1], s0())
d = forum(J + TPS); chk('test points: the node is the output, a list of points is one row each', B3(d) == {(f'f=1000;out=TP{k}', '-5.740', f'{db(v):.2f}') for k, v in ((1, 1.4), (2, 6.0), (3, 2.7), (4, 2.7), (5, 2.7), (6, 2.5), (7, 4.9))} and 'SPEED on 30' in QT(d)[0], d)
d = forum(N + TPS + N + bench(1)); chk('NEG the same readings in the post of a reader: no row, but said', not rows_of(d) and re.search(r'post \(.*24 bench reading\(s\)', d), d)
d = forum(J + 'Quote from: Christoph\n\n' + TPS); chk('NEG a reader quoted by the maker', not rows_of(d), d)
d = forum(J + 'Quote from: Christoph\n\n> ' + TPS.replace('\n', '\n> ') + '\nThat is a lot. ' + TPS); chk('the answer below a marked quote counts, the quote does not', len(rows_of(d)) == 7, d)
d = forum(bench(1), 'https://groupdiy.com/threads/x.1'); chk('NEG a forum page that does not show who wrote: no row', not rows_of(d) and 'bench reading' in d, d)
def mk(txt): return two(txt, 'nothing')
forum('nothing', 'x'); chk('the table in a guide of the maker: service_manual', mk(bench(1)).count('\tservice_manual\t') == 17, '')
d = mk('DC Voltage Measurements\n        Test Point     Measurement\n           HV           330 VDC\n            A           320 VDC\n            F           1.3 VDC\n          TP4           -15 VDC'); chk('DC test points of a guide: tp_v', {(x[1], *x[2:5]) for x in rows_of(d)} == {('tp_v', 'node=HV', '-', '330'), ('tp_v', 'node=A', '-', '320'), ('tp_v', 'node=F', '-', '1.3'), ('tp_v', 'node=TP4', '-', '-15')}, d)
W('targets.tsv', d); chk('its rows settle S0', 'anchor specs' not in s0(), s0())
for w, t in (('two value columns: which unit is the good one?', '| Conditions | Switch position | Output voltage (VAC) | Output voltage (VAC) |\n| input signal = sine 1kHz, 1VAC | OFF | 0.861 | 0.959 |'),
 ('units named good and bad, no unit of measure', '100Hz Input, 0.25VAC\n| TP | bad unit | good unit |\n| 1 | 0,52V | 0,52V |\n| 3 | 1,18V | 0,97V |'),
 ('volts without AC or DC', 'Input=1kHz-0.4VAC\nTP3 = 10,38V\nTP4 = 10,39 V\nPin 1: 1.4V (+0.25V compared to the working unit)'),
 ('no input level', 'TP1 = 1.4 VAC\n' + bench(1, bt=[('sine', LF, BT[0][2])])), ('no frequency', 'Input = 0.4VAC\nTP1 = 1.4 VAC'), ('no input frequency for the table', bench(0, bt=[('0.4VAC', LF, BT[0][2])])),
 ('a table with a second frequency but one level', bench(1, bt=[('sine 1kHz, 0.4VAC', ['the same at 40 Hz'], BT[0][2])])),
 ('points called 1, 2, 3 (measured between two pins) and pins of a transistor', 'Signal: Sine 1kHz @ 0dBu\n| Test Points | Description | Expected Value |\n| 1 | Edge card inputs | 0.200 VAC |\n| 11 | Edge card outputs | 4.00 VAC |\n| Q3 Base | 0.026 VAC |\n| 7 | IC 103B output | +1.1 VDC |'),
 ('one point, another value per revision', '| Test Point | Revision A |\n| TP15 | 3.60 VDC |\n\n| Test Point | Revision D |\n| TP15 | 1.63 VDC |'),
 ('a range, a pair, two states', '| Test Point | All |\n| TP18 | 0 VDC to -2.50 VDC |\n| TP5 | +1.45/+0.85 VDC |\n| TP1-TP2 | 3.0 VDC |\n| TP9 | +2.8 VDC (LED off)  0 VDC (LED on) |'),
 ('the text of a drawing: the voltage beside a point belongs to another one (Mod Kits MOD102: TP1 is a grid, 177 V is TP4)', '     TP1                              100K               TP4                177 VDC\n   TP2          261 VDC\nTP5 258 VDC'),
 ('a faulty unit', 'My broken unit: Input=1kHz-0.4VAC\nTP1 = 1.4 VAC\nTP2 = 3 VDC'), ('the input of an earlier paragraph', 'Input=1kHz-0.4VAC\n\n## Meter\nTP1 = 1.4 VAC'),
 ('prose, parts and ratings', 'Set the generator to 1 kHz, 0.4 VAC and read the output voltage (VAC) on the XLR.\nAdjust P2 for 3.0 V between TP4 and TP2\nMains: 230 VAC\nFuse 125 mA / 115 VAC\nC12 100 uF 25 VDC')):
    d = mk(t); chk('NEG ' + w, not rows_of(d), d)
d = mk("ConditionsSwitch position              Output voltage (VAC)\nInput signal = sine 80 Hz - 0.25VAC  SPEED on 7.5'5.4V\nPosition 19.3V\nBoth pots on 10BIAS on right6.1V"); chk('NEG cells run together (`Position 1` + `9.3V`): no row, counted, with what to do', not rows_of(d) and re.search(r'man \(3 bench reading\(s\) left out.*with `\|` between cells', d), d)
d = mk('V2 (pin 7)   V2 plate   258 VDC\nheater 6.3 VAC'); chk('voltages that no rule reads are counted', re.search(r'man \(names XQ700, no number found; 2 voltage\(s\)', d), d)
two('nothing', 'nothing')
# made-up sentences of makers (audit H4, 26/12): the right answer was written before the run. A number that is not plainly the target gives no row; its line is quoted and counted as `not drafted`. (text, rows, lines not drafted)
SAY = [('THD: 0.1% at 10 dB below maximum output of +24 dBu', set(), 1), ('THD: 0.1% at 3 dB below +24 dBu output', set(), 1), ('THD: 0.05%, 6 dB above +4 dBu output', set(), 1), ('Maximum output level: 1 dB below clip +25 dBu', set(), 1), ('Maximum output level: 20 dB above +4 dBu', set(), 1),
 ('Maximum input level: +4 to +24 dBu', set(), 1), ('Maximum input level: +4 dBu to +24 dBu', set(), 1), ('Maximum output level: -10 dBu / +4 dBu switchable', set(), 1), ('Input level: +4 dBu (max +24 dBu)', set(), 1), ('Maximum output level: +20 dBu (17.8 dBV)', {('1000', '20 out', '1', '-')}, 0),
 ('Maximum output level: +18 dBu balanced, +12 dBu unbalanced', {('1000', '18 out', '1', '-'), ('1000', '12 out', '1', '-')}, 0), ('Maximum output level: 24 Vp-p', set(), 1), ('Maximum output level: 10 V RMS', set(), 1), ('Maximum output level: +10 dBm into 150 ohms', set(), 1), ('Maximum output level: +22 dBm (600 ohm)', {('1000', '22 out', '1', '-')}, 0),
 ('Output: Maximum output is +26 dBu, noise -90 dBu out', {('1000', '26 out', '1', '-')}, 1), ('Input: maximum input is +4 dBu to +20 dBu', set(), 1),
 ('Gain matching: 0.2 dB', set(), 1), ('Gain accuracy: 0.5 dB', set(), 1), ('Gain error: 0.1 dB', set(), 1), ('Channel gain difference: 1 dB', set(), 1), ('Gain tracking: 0.5 dB', set(), 1), ('Gain balance L/R: 0.3 dB', set(), 1), ('EQ gain: 12 dB', set(), 1), ('Gain: \u00b115 dB', set(), 1), ('Gain step: 5 dB', set(), 1),
 ('Gain: -20 dB pad, +60 dB', {('1000', '-60', '0', 'res=1')}, 0), ('Gain: 26 dB unbalanced, 20 dB balanced', set(), 1), ('Gain: variable from 20 dB', set(), 1), ('Gain: less than 60 dB', set(), 1), ('Gain: up to 60 dB', {('1000', '-60', '0', 'res=1')}, 0), ('Gain at 10 kHz: 30 dB', {('10000', '-30', '0', 'res=1')}, 0), ('Gain: 60/40 dB', set(), 1), ('Maximum gain: 40 dB at 100 Hz, 60 dB at 1 kHz', set(), 1), ('Unbalanced gain: 26 dB', {('1000', '-26', '0', 'res=1')}, 0), ('Gain: 6 dB below unity', set(), 1),
 ('Frequency response: 3 dB down at 15 Hz', {('15', '-60', '-3', '-')}, 0), ('Frequency response: 3 dB down at 15 Hz and 40 kHz', {('15', '-60', '-3', '-'), ('40000', '-60', '-3', '-')}, 0), ('Frequency response: down 3 dB at 15 Hz', {('15', '-60', '-3', '-')}, 0), ('Frequency response: 20 Hz - 20 kHz, less than 1 dB down', {('20', '-60', '0', '1'), ('20000', '-60', '0', '1')}, 0),
 ('Frequency response: 20 Hz - 20 kHz better than 0.5 dB', {('20', '-60', '0', '0.5'), ('20000', '-60', '0', '0.5')}, 0), ('Frequency response: 20 - 20.000 Hz \u00b11 dB', {('20', '-60', '0', '1'), ('20000', '-60', '0', '1')}, 0), ('Frequency response: 20-20k \u00b11 dB', set(), 1), ('Frequency response: +1 dB, -3 dB, 20 Hz to 20 kHz', {('20', '-60', '0', '3'), ('20000', '-60', '0', '3')}, 0), ('Frequency response: +2 dB up at 50 Hz', {('50', '-60', '2', '-')}, 0), ('Bandwidth: 0.5 MHz', set(), 1),
 ('THD: 0.001% to 0.1% variable', set(), 1), ('Distortion: 2nd harmonic 0.3%, 3rd harmonic 0.1%', set(), 1), ('THD: -80 dB', set(), 1), ('Distortion (60 Hz + 7 kHz, 4:1): 0.1%', set(), 1), ('THD: 0.1% at -10 dBu to +20 dBu output', set(), 1), ('Bandwidth (3 dB): 15 Hz - 40 kHz', set(), 1), ('Frequency response: -0.5 dB @ 20 Hz and 20 kHz ref 1 kHz', {('20', '-60', '-0.5', '-'), ('20000', '-60', '-0.5', '-')}, 0), ('Frequency response: 1 dB, 20 Hz to 20 kHz', {('20', '-60', '0', '1'), ('20000', '-60', '0', '1')}, 0), ('Frequency response: \u00b10.5 dB at 10 dB below max output, 20 Hz - 20 kHz', set(), 1),
 ('Maximum output level: 16 dB headroom over +4 dBu', set(), 1), ('Maximum output level: -2 dB rel. +24 dBu', set(), 1), ('Gain: 20 dB \u00b1 0.1 dB between channels', set(), 1), ('Gain: adjustable over 30 dB', set(), 1), ('Gain: 40 dB \u00b1 1 dB', {('1000', '-40', '0', '1')}, 0), ('Output: 50 ohm, max output 10 dB above +4 dBu', set(), 1),
 ('Frequency response: rolls off 6 dB per octave below 30 Hz', set(), 1), ('Frequency response: 20 Hz -0.8 dB, 20 kHz -1.2 dB', set(), 1), ('Gain: 40 dB; -20 dB with pad', {('1000', '-40', '0', 'res=1')}, 0), ('Gain: 40 dB, pad -20 dB', {('1000', '-40', '0', 'res=1')}, 0), ('Gain: output trim +/-10 dB, gain 50 dB', set(), 1), ('Gain: 40 dB \u00b1 15 dB', set(), 1),
 ('THD: 0.1% at -10 dBu out, 1% at +20 dBu in', {('1000', '-10 out', '0.1', '-'), ('1000', '20', '1', '-')}, 0)]
def drafted(d): return {(r[3].split(';')[0].split('=')[1] if r[1] != 'tp_v' else r[3], r[4] + (' out' if ';at=out' in r[3] else ''), r[5], r[6]) for r in (l.split('\t') for l in d.splitlines()) if len(r) == 10}
def left(d): m = re.search(r'(\d+) printed line\(s\) not drafted: "', d); return int(m.group(1)) if m else 0
for t, want, n in SAY:
    d = table(t); chk(f'{t!r}: {len(want)} row(s), {n} line(s) not drafted', drafted(d) == want and left(d) == n and (not n or t[:20] in d), f'want {sorted(want)} {n} got {sorted(drafted(d))} {left(d)}\n{d}')
# bench text: a condition ends at any new generator, signal or frequency line; (text after `Input signal 1 kHz, 0.4 VAC / TP1 = 1.4 VAC`, rows beside TP1, readings left out)
A = '-5.740'; TP2 = lambda f, i, v: {(f'f={f};out=TP2', i, v)}; B1 = 'Input signal 1 kHz, 0.4 VAC\nTP1 = 1.4 VAC\n'
for t, want, n in [(x + '\nTP2 = 3.0 VAC', set(), 1) for x in ('Now set the generator to 10 kHz', 'With no signal', 'Generator off', 'Remove the input signal', 'Short the input', 'Raise the level by 10 dB', 'Increase the drive to 1 VAC', 'Repeat at 100 Hz', 'Sweep 20 Hz to 20 kHz at 0.4 VAC input', 'Oscillator at 400 cps', 'Input 1 kHz, 1 VAC p-p', 'Input 1 kHz, 1 Vpp', 'Input 1 kHz square wave, 0.4 VAC', 'Input signal 1 kHz, 10 dB below 0 dBu',
      'Input signal 1 kHz, 0.4 VAC on each leg', 'Adjust the generator, 1 kHz, for 4 VAC at the output', 'Input 1 kHz, 0.1 to 0.4 VAC', 'Input 20-20,000 Hz, 0.4 VAC', 'Input 1 kHz, 1,234 mVAC', 'Quiescent, no input', 'Input 1 kHz, 0 dBu, input shorted', 'All voltages below are peak-to-peak', 'Unplug the cable', '600 mV now', 'Turn it up until it clips', 'Input 1 kHz, 0.4 VAC (peak)', 'Input 1 kHz, 0.4 VAC average', 'Input 1 kHz, 0.4 VAC between pin 2 and ground')] + [
      ('Input 10 kHz, 1 VAC\nTP2 = 3.0 VAC', TP2(10000, '2.218', '11.76'), 0), ('SPEED on 7.5, BIAS off\nTP2 = 3.0 VAC', TP2(1000, A, '11.76'), 0), ('TP2 = 3.0 VAC at 10 kHz', set(), 1), ('TP2 (at 10 kHz) = 3.0 VAC', set(), 1), ('TP2 (no signal) = 0.01 VAC', set(), 1), ('TP2 = 3.0 VAC p-p', set(), 1), ('TP2 (p-p) = 3.0 VAC', set(), 1), ('TP2 = 3.0 Vpp', set(), 1), ('TP2 (scope, peak) = 3.0 VAC', set(), 1), ('TP2 = 1,234 mVAC', set(), 1), ('TP2 = 2.5 to 3.0 VAC', set(), 1), ('TP2-4 = 3.0 VAC', set(), 1), ('Right channel: TP2 = 3.0 VAC', set(), 1), ('TP2 = 3000 mVAC', TP2(1000, A, '11.76'), 0)]:
    d = table(B1 + t); got = {x[2:5] for x in rows_of(d)} - {('f=1000;out=TP1', A, '5.14')}; m = re.search(r'(\d+) bench reading', d); k = int(m.group(1)) if m else 0
    chk(f'bench, then {t!r}: {len(want)} row(s), {n} left out', got == want and k == n and 'out=TP1' in d, f'want {want} {n} got {got} {k}\n{d}')
d = table(B1 + 'SPEED on 7.5, BIAS off\nTP2 = 3.0 VAC'); chk('a switch line between two readings is quoted with the second only', [('SPEED on 7.5' in q) for q in QT(d)] == [False, True], QT(d))
d = table('Frequency response: 20 Hz - 20 kHz'); chk('a response without a tolerance says so', len(rows_of(d)) == 2 and all('no tolerance printed' in q for q in QT(d)), d)
d = table('Input = 1 kHz, 1 VAC p-p\nTP1 = 1.4 VAC'); chk('peak-to-peak is not RMS', not rows_of(d) and '1 bench reading' in d, d)
for w, t in (('another level in a row', '| Conditions | Output voltage (VAC) |\n| input 1 kHz, 0.4 VAC | 9.2V |\n| level 1 VAC | 4.6V |'), ('no signal in a row', '| Conditions | Output voltage (VAC) |\n| input 1 kHz, 0.4 VAC | 9.2V |\n| no signal | 0.01V |'), ('peak to peak in the heading', '| Conditions | Output voltage peak to peak (VAC) |\n| input 1 kHz, 0.4 VAC | 9.2V |')): d = table(t); chk('NEG a table with ' + w, not rows_of(d), d)
d = table('Test Point     Measurement\nTP4 (mute on)     -15 VDC'); chk('the state of a DC reading is quoted', 'mute on' in ''.join(QT(d)) and len(rows_of(d)) == 1, d)
# two documents with two gains each (audit E2E conf2): paired by channel
d = two('Gain: MIC: 68 dB\nLINE: 48 dB', 'Gain: LINE: 40 dB\nMIC: 60 dB'); q = [l for l in d.splitlines() if '# CONFLICT' in l]; chk('two gains against two gains: a conflict per channel', len(q) == 4 and all(l.count('MIC') in (0, 2) and l.count('LINE') in (0, 2) for l in q) and not re.search(r'(?m)^M\d', d), d)
d = two('Gain: MIC: 68 dB\nLINE: 48 dB', 'Gain: 60 dB'); chk('two gains against another one', 'CONFLICT' in d and not re.search(r'(?m)^M\d', d), d)
d = two('Gain: MIC: 68 dB\nLINE: 48 dB', 'Gain: MIC: 68 dB'); chk('NEG a number that one of them leaves out is no conflict', 'CONFLICT' not in d and len(rows_of(d)) == 2, d); two('nothing', 'nothing')
# the switch and pot positions are asked for when there is a netlist that names them: S1, not S0
S1 = lambda: run('stage', 'check', 'S1')[1]; d = mk('Gain: 45 dB'); chk('S0 does not ask for `;set=`', ';set=' not in d and ';set=' not in s0(), d); W('targets.tsv', d)
os.makedirs(P + '/netlist', exist_ok=True); SN = '.section MAIN 1\nP1 POT 10kA 1=IN 2=OUT 3=0V\nSW1 SWITCH - C=OUT HI=A LO=0V\nR1 R 1k 1=A 2=0V\n'; W('netlist/S.net', SN)
with open(P + '/DECISIONS.md', encoding='utf-8') as f: led = f.read()
run('lock', 'netlist/S.net')
o = S1(); chk('S1 asks, by row and by part', re.search(r'M1\b.*;set=.*P1.*SW1', o), o); d = run('anchor', 'specs')[1]; chk('so does anchor specs once there is a netlist', ';set=' in table('Gain: 40 dB') and 'P1' in d + table('Gain: 40 dB'), d)
W('targets.tsv', '\t'.join(['M1', 'out_dbu', 'holdout', 'f=1000;set=P1=1,SW1=HI', '-45', '0', '1', 'man', 'service_manual', 'x']) + '\n'); chk('NEG a row with its positions is not asked again', ';set=' not in S1(), S1())
W('targets.tsv', '\t'.join(['M1', 'tp_v', 'holdout', 'node=A', '-', '0', '1', 'man', 'service_manual', 'x']) + '\n'); chk('NEG a DC point is not asked', ';set=' not in S1(), S1())
W('DECISIONS.md', led); W('targets.tsv', '\t'.join(['M1', 'out_dbu', 'holdout', 'f=1000', '-45', '0', '1', 'man', 'service_manual', 'x']) + '\n'); W('netlist/S.net', SN.split('P1')[0] + 'R1 R 1k 1=IN 2=OUT\n'); run('lock', 'netlist/S.net'); chk('NEG a netlist without switches or pots is not asked', ';set=' not in S1(), S1()); W('DECISIONS.md', led); os.remove(P + '/netlist/S.net')
# the name of the machine: with a hyphen or a space (LA-2A for LA2A), never inside another word or number
with open(P + '/DECISIONS.md', encoding='utf-8') as f: NM = f.read()
def named(gear, txt): W('DECISIONS.md', NM.replace('XQ700', gear)); W('sources/man2.txt', txt + '\nGain: 40 dB\n'); run('sources', 'add', 'man', 'sources/man2.txt', '--page', '1'); W('targets.tsv', ''); return '\t-40\t' in run('anchor', 'specs')[1]
for gear, txt, want in (('LA2A', 'Model LA-2A', 1), ('LA2A', 'The LA 2A leveler', 1), ('LA-2A', 'LA2A manual', 1), ('LA2A', 'LA\u20112A', 1), ('1176LN', 'Model 1176-LN.', 1), ('TS500', 'TS500_manual', 1), ('LA2A', 'XLA2A board', 0), ('LA2A', 'LA-2A5 board', 0), ('LA2A', 'LA-2 A4 paper', 0), ('511', 'part 65511-2', 0), ('511', 'R5 11 ohm', 0), ('511', '2.511 V', 0), ('511', '511.5 mm', 0), ('A2', 'a 2 dB step', 0), ('A2', 'Model A-2', 1), ('511', 'Model 511, mk2', 1)):
    chk(f'{"" if want else "NEG "}{gear} in `{txt}`', named(gear, txt) == bool(want), gear)
W('DECISIONS.md', NM); two('nothing', 'nothing')
# the drafted rows are rows that `anchor` runs, on a circuit with a transistor, and S0 asks for nothing more
table('XQ700\nFrequency response: 20 Hz - 20 kHz +/-1 dB\nMaximum output level: -20 dBu (1 % THD)'); os.makedirs(P + '/netlist', exist_ok=True); W('targets.tsv', run('anchor', 'specs')[1])
W('netlist/Q.net', '.section MAIN 1\nC1 C 10u 1=IN 2=B\nR1 R 100k 1=VCC 2=B\nR2 R 100k 1=B 2=0V\nQ1 NPN 2N3904 C=VCC B=B E=OUT\nR3 R 1k 1=OUT 2=0V\n'); W('sync_map.tsv', 'VCC\t-\ttyped\tVERIFIED\t15\n')
rc, d = run('anchor', os.path.join(P, 'netlist', 'Q.net'), '--targets', 'targets.tsv', '--models', os.path.join(os.path.dirname(os.path.dirname(G)), 'models', 'audio_std.lib'), '--map', os.path.join(P, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT')
chk('the drafted rows run as they are on a circuit with a transistor', rc == 0 and d.count('PASS M') == 3, d)
print(f'=> {"FAIL" if bad else "PASS"} ({bad} failed)'); sys.exit(1 if bad else 0)
