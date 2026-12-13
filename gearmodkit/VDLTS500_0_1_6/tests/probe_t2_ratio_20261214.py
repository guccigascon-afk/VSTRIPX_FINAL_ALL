#!/usr/bin/env python3 -I
"""TS500 T2 ratio probe 14/12/2026. Diagnostic only (temp netlist, locked netlist untouched).
Run from the project dir:  python3 -I tests/probe_t2_ratio_20261214.py > tests/probe_t2_ratio_20261214.txt
Hardware refs: JPK t134 m597: TP7 = 4.9 V at 0.4 VAC in (SAT left, BIAS right, pots 10); XLR/TP7 = 1.88 (docs/TS500_HW_EVIDENCE_FORUM.md); official table t83 m377: 1 kHz 0.4 VAC SAT left = 9.2 V at XLR.
Schematic Rev 1.4 p3: T2 primaries parallel (TP7-0V), secondaries series, R43 1k; partslist 04: T2 'Ratio 1:2' (overall)."""
import os, re, sys, tempfile
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(D, 'tests', 'probe_sweep_20261214.py'), encoding='utf-8').read().split("db = lambda")[0]
ns = {'__file__': os.path.join(D, 'tests', 'probe_sweep_20261214.py')}
exec(src, ns)
run, at, cfg = ns['run'], ns['at'], ns['cfg']
net = open(os.path.join(D, 'netlist', 'TS500.net'), encoding='utf-8').read()
assert re.search(r'^T2 XFMR 1:2 ', net, re.M)
tmp = tempfile.NamedTemporaryFile('w', suffix='.net', delete=False, dir=D); tmp.write(re.sub(r'^T2 XFMR 1:2 ', 'T2 XFMR 1:1 ', net, flags=re.M)); tmp.close()
s = cfg('HI', 'HI', 'LO')
print('# gmk spice ac, 1 kHz, SAT left, BIAS right, pots 10, set', s)
try:
    for name, n in (('netlist T2 1:2 (as locked)', None), ('diag T2 1:1', os.path.basename(tmp.name))):
        tp7 = at(run(s, 'T2_DRIVE', n), 1000); xl = at(run(s, 'OUT_HOT,OUT_COLD', n), 1000)
        print(f'{name}: TP7 {tp7:.2f} dB ({0.4*10**(tp7/20):.2f} V for 0.4 V in; JPK 4.9) | XLR {xl:.2f} dB ({0.4*10**(xl/20):.2f} V; table 9.2) | XLR/TP7 {10**((xl-tp7)/20):.3f} (HW 1.88)')
finally:
    os.unlink(tmp.name)
# table cells (t83 m377, cell order verified from page HTML; SS017): model with T2 1:1 diag vs table, V at XLR
tmp = tempfile.NamedTemporaryFile('w', suffix='.net', delete=False, dir=D); tmp.write(re.sub(r'^T2 XFMR 1:2 ', 'T2 XFMR 1:1 ', net, flags=re.M)); tmp.close()
cells = [('1k SAT L', cfg('HI', 'HI', 'LO'), 1000, 0.4, 9.2), ('1k SAT C', cfg('HI', 'HI', 'MID'), 1000, 0.4, 7.4), ('1k SAT R', cfg('HI', 'HI', 'HI'), 1000, 0.4, 7.1)]
for spd, v in (('LO', 7.5), ('MID', 9.3), ('HI', 8.7)):
    cells.append((f'60 Hz {dict(LO="7.5",MID="15",HI="30")[spd]} ips SAT L BIAS C', cfg(spd, 'MID', 'LO'), 60, 0.25, v))
try:
    print('# cells: model(T2 1:2 locked) / model(T2 1:1 diag) / table, V at XLR and dB diff')
    for nm, s2, f, vin, tab in cells:
        a = 0
        for lab, n in (('1:2', None), ('1:1', os.path.basename(tmp.name))):
            g = at(run(s2, 'OUT_HOT,OUT_COLD', n), f); v = vin * 10**(g/20)
            print(f'  {nm:26s} T2 {lab}: {v:6.2f} V  table {tab:5.2f} V  diff {20*__import__("math").log10(v/tab):+5.2f} dB')
finally:
    os.unlink(tmp.name)
