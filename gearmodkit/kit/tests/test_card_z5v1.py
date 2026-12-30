#!/usr/bin/env python3
"""Z5V1, the 5.1 V 500 mW zener card of kit/models/audio_std.lib, against the makers' sheets, every number measured in ngspice. Usage: test_card_z5v1.py <gmk.py>.
Curve = Motorola "500 mW DO-35 Glass Data Sheet" (pdf page = printed page - 6-96): Figure 11 "Zener Voltage versus Zener Current" p.5, 5.1 V line; Figure 10 "Typical Forward Characteristics" p.4, middle of the
25 C minimum and maximum lines; Figure 6a "Typical Capacitance 2.4-100 Volts" p.3 at VZ = 5.1 V: 168 pF at 0 V, 110 pF at 1 V, 73 pF at 50 % of VZ. Limits = NXP BZX79 (2002 Feb 27) pdf p.3-5, C5V1:
VZ 4.8 to 5.4 V at 5 mA; rdif max 480 ohm at 1 mA, 60 ohm at 5 mA; IR max 2 uA at 2 V; VF max 0.9 V at 10 mA; Cd max 300 pF at 0 V.
1. The card has its tag, its source is in the kit ledger with a page, its curve is in models/curves. 2. ngspice is inside every limit. 3. The curve-check errors written in the tag are the ones measured now, and
a card over 10 % is not VERIFIED. 4. Junction capacitance at the three biases. 5. dk reads the card: two of them back to back clip as in ngspice.
6. Why CJO must stay: the zener card of an earlier project (same curve, no CJO) stops .tran back to back; the same card with this CJO runs. Control: Z2V4 is outside the 5.1 V limits."""
import math, os, re, shutil, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); T = os.path.dirname(G); KIT = os.path.dirname(T); LIB = os.path.join(KIT, 'models', 'audio_std.lib'); CUR = os.path.join(KIT, 'models', 'curves', 'Z5V1_iz_vz.csv')
sys.path.insert(0, T); import dk_engine as dk; from gmk.core import csv_method, load_manifest; from gmk.spice import lib_tags
fails = []; t = tempfile.mkdtemp(); ng = shutil.which('ngspice_con') or shutil.which('ngspice')
def chk(n, ok, why=''):
    print(('  ok   ' if ok else '  FAIL ') + n + ('' if ok else f' :: {str(why)[-500:]}'))
    if not ok: fails.append(n)
def done(): print('FAIL: ' + '; '.join(fails) if fails else 'PASS test_card_z5v1'); sys.exit(1 if fails else 0)
cards = dk.parse_models(LIB); tag = lib_tags(LIB).get('Z5V1', {})
chk('1 card Z5V1 in audio_std.lib', 'Z5V1' in cards, sorted(cards)[:5])
if fails: done()
src = load_manifest(os.path.join(T, 'sources', 'manifest.tsv'), T)[0].get(tag.get('src'))
chk('1 tag, source with a page in the ledger, vector curve', bool(src) and src['kind'] == 'file' and src['page'] not in ('', '-') and csv_method(CUR) == 'vector', (tag, src))
card = lambda name: name + ' D (' + ' '.join(f'{k}={v:.10g}' for k, v in cards[name][1].items() if isinstance(v, float)) + ')'
Z = '.model ' + card('Z5V1'); chk('1 card has CJO, VJ, M', all(cards['Z5V1'][1].get(k, 0) > 0 for k in ('CJO', 'VJ', 'M')), cards['Z5V1'])
if not ng: print('NOT RUN: ngspice not installed'); done()
def spice(model, body, ctrl, opt='temp=27 tnom=27 reltol=1e-6 abstol=1e-15'):
    with open(t + '/a.cir', 'w') as f:
        f.write(f'* t\n{model}\n{body}\n.options {opt}\n.control\n{ctrl}\nquit 0\n.endc\n.end\n')
    r = subprocess.run([ng, '-b', 'a.cir'], cwd=t, capture_output=True, text=True, errors='replace', timeout=120); return r.stdout + r.stderr
num = lambda o: [float(x) for x in re.findall(r'^[\w.()#@-]+ = ([-+\d.eE]+)\s*$', o, re.M)]
def dc(model, name):
    """VZ at 5 mA, rdif at 1 and 5 mA (+-0.5 %), IR at 2 V, VF at 10 mA"""
    ctl = ''.join(f'alter I1 dc={i:g}\nop\nprint v(k)\n' for i in (5e-3, .995e-3, 1.005e-3, 4.975e-3, 5.025e-3, -10e-3)) + 'alter V2 dc=2\nop\nprint i(V2)\n'
    v = num(spice(model, f'I1 0 k 1m\nD1 0 k {name}\nV2 k2 0 0\nD2 0 k2 {name}', ctl)); return v[0], (v[2] - v[1]) / 1e-5, (v[4] - v[3]) / 5e-5, -v[6], -v[5]
LIM = ((4.8, 5.4), (0, 480), (0, 60), (0, 2e-6), (0, .9)); inside = lambda m: [a <= x <= b for x, (a, b) in zip(m, LIM)]
m = dc(Z, 'Z5V1'); chk(f'2 VZ {m[0]:.3f} V, rdif {m[1]:.0f} / {m[2]:.1f} ohm, IR {m[3]:.2g} A, VF {m[4]:.3f} V inside the BZX79-C5V1 limits', all(inside(m)), m)
o = dc('.model ' + card('Z2V4'), 'Z2V4'); chk('2 control: Z2V4 is outside them', not all(inside(o)), o)
r = subprocess.run([sys.executable, '-X', 'utf8', '-I', os.path.join(T, 'fit_curve.py'), 'verify', LIB, 'Z5V1', CUR, '--kind', 'zener', '--max-err', 'none', '--out', '-'], capture_output=True, text=True, encoding='utf-8', timeout=120)
e = re.search(r'max_rel_err = ([\d.]+)% \| median_rel_err = ([\d.]+)%', r.stdout); w = re.search(r'curve-check max=([\d.]+)%,median=([\d.]+)%', tag.get('line') or '')
chk('3 curve-check errors in the tag = measured now', bool(e and w) and all(abs(float(a) - float(b)) < .5 for a, b in zip(e.groups(), w.groups())), (e and e.groups(), w and w.groups(), r.stderr))
chk('3 over 10 % -> UNVERIFIED and says `> max 10%`', bool(e) and (float(e[1]) <= 10 or ('UNVERIFIED' in tag['line'] and '> max 10%' in tag['line'])), tag)
c = [abs(x) / (2 * math.pi * 1e6) * 1e12 for x in num(spice(Z, 'V1 a 0 0 ac 1\nD1 a 0 Z5V1', ''.join(f'alter V1 dc={-v}\nac lin 1 1e6 1e6\nprint imag(i(V1))\n' for v in (0, 1, 2.55))))]
chk(f'4 C at 0, 1, 2.55 V reverse = {[round(x, 1) for x in c]} pF, Figure 6a 168.1, 109.9, 73.3 (3 %), below 300 pF', len(c) == 3 and all(abs(a / b - 1) < .03 for a, b in zip(c, (168.1, 109.9, 73.3))) and c[0] < 300, c)
with open(t + '/z.net', 'w') as f:
    f.write('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nD3 ZENER Z5V1 A=OUT K=ZK\nD4 ZENER Z5V1 A=0V K=ZK\nR2 R 100k 1=OUT 2=0V\n')
with open(t + '/m.tsv', 'w') as f:
    f.write('V+\t-\trail\ttest\t15\n')
def thd(tool):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', G, tool, 'thd', 'z.net', '--models', LIB, '--map', 'm.tsv', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--levels', '12,18'], cwd=t, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    return {float(q[0]): (float(q[2]), float(q[4])) for q in (l.split(',') for l in r.stdout.splitlines()) if re.fullmatch(r'-?[\d.]+', q[0])}, r.stdout + r.stderr
(a, oa), (b, ob) = thd('dk'), thd('spice')
chk(f'5 back to back, 12 and 18 dBu: dk {a} = ngspice {b} (0.05 dB, H3 0.2 dB)', len(a) == 2 and a.keys() == b.keys() and a[18.0][0] < -2 and all(abs(a[k][0] - b[k][0]) < .05 and abs(a[k][1] - b[k][1]) < .2 for k in a), oa[-300:] + ob[-300:])
OLD = 'IS=8.180065e-13 N=1.3183259 RS=3.8881328e-05 BV=5.1064 IBV=0.003834079 NBV=8.7182662'; cj = ' '.join(f'{k}={cards["Z5V1"][1].get(k, 0):g}' for k in ('CJO', 'VJ', 'M'))
def tran(model): return spice(model.replace('Z5V1 D', 'M D'), 'V1 in 0 SIN(0 1 1000)\nR1 in o 1k\nD3 o k M\nD4 0 k M\nR2 o 0 100k\n.tran 0.9765625u 5m 0 0.9765625u', 'run\nprint length(time)', 'gmin=1e-12 rshunt=1e12 reltol=1e-4 abstol=1e-12 vntol=1e-7')      # the options of `gmk.py spice`
stops = [bool(re.search('timestep too small', tran(x), re.I)) for x in (f'.model M D ({OLD})', f'.model M D ({OLD} {cj})', Z)]
if stops[0]: chk('6 .tran back to back: the old card without CJO stops, with CJO and as Z5V1 it runs', stops == [True, False, False], stops)
else: chk('6 .tran back to back runs (this ngspice also runs the old card without CJO)', not any(stops), stops)
done()
