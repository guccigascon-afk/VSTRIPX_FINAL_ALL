#!/usr/bin/env python3 -I
"""TS500 T2 ratio: does 1:2 (locked, effective 1:4) vs 1:1 change harmonics, not only level? Diagnostic, temp netlist, locked netlist untouched.
Run from project dir: python3 -I tests/probe_t2_thd_20261214.py > tests/probe_t2_thd_20261214.txt
Same stimulus voltage at IN (levels in dBu at input), 1 kHz, SAT left, BIAS right, pots 10; compares H2..H7 at XLR for both T2 ratios."""
import os, re, subprocess, tempfile, sys
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(D, '..', 'kit', 'tools', 'gmk.py')
src = open(os.path.join(D, 'tests', 'probe_sweep_20261214.py'), encoding='utf-8').read().split("db = lambda")[0]
ns = {'__file__': os.path.join(D, 'tests', 'probe_sweep_20261214.py')}; exec(src, ns); cfg = ns['cfg']
R3 = ns['NET']   # r3 fixture (T2 1:2 per winding)
net = open(os.path.join(D, R3), encoding='utf-8').read()
tmp = tempfile.NamedTemporaryFile('w', suffix='.net', delete=False, dir=D); tmp.write(re.sub(r'^T2 XFMR 1:2 ', 'T2 XFMR 1:1 ', net, flags=re.M)); tmp.close()
s = cfg('HI', 'HI', 'LO')
try:
    for lab, n in (('T2 1:2 (locked)', R3), ('T2 1:1 (diag)', os.path.basename(tmp.name))):
        for node in ('OUT_HOT,OUT_COLD', 'T2_DRIVE'):
            cmd = ['python3', '-I', KIT, 'spice', 'thd', n, '--models', 'spice/models.lib', '--map', 'sync_map.tsv', '--gnd', '0V,GND', '--in', 'IN_HOT,IN_COLD',
                   '--out', node, '--board', 'MAIN', '--set', s, '--f', '1000', '--levels', '-10,0,10']
            r = subprocess.run(cmd, cwd=D, capture_output=True, text=True)
            print(f'## {lab} out={node}\n' + (r.stdout + r.stderr).strip())
finally:
    os.unlink(tmp.name)
