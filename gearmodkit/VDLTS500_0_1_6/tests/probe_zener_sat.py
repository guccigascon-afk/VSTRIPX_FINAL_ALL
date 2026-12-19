#!/usr/bin/env python3 -I
"""TS500 SAT ratios in ngspice (no core saturation in the deck) for the Z2V4 card: previous card vs spice/models.lib.
Run from the project dir:  python3 -I tests/probe_zener_sat.py > tests/zener_sat_20261214.txt
Conditions: forum t134 (0.4 VAC 1 kHz, 30 ips, BIAS right, pots max), level at TP6. Hardware: 5 units, see tests/bench_jpk.cpp."""
import subprocess, os, tempfile, re, hashlib
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = '.MODEL Z2V4 D (IS=1e-14 N=1 RS=10 BV=2.2 IBV=20m NBV=8.6)'
new = open(os.path.join(D, 'spice/models.lib'), encoding='utf-8').read()
old = tempfile.NamedTemporaryFile('w', suffix='.lib', delete=False, encoding='utf-8')
old.write(re.sub(r'(?m)^\.MODEL Z2V4 D .*$', OLD, new)); old.close()
def run(lib, sat):
    s = f'SW2a=HI,SW2b=HI,SW1a={sat},SW1b={sat},SW3a=HI,SW3b=HI,SW4a=HI,SW4b=HI,U6=0000,U7=0000,U8=0000,P1=1,P2=1'
    r = subprocess.run(['python3', '-I', '../kit/tools/gmk.py', 'spice', 'thd', 'netlist/TS500.net', '--models', lib, '--map', 'sync_map.tsv', '--gnd', '0V,GND',
        '--board', 'MAIN', '--in', 'IN_HOT,IN_COLD', '--out', 'OUTPUT_AMP_IN', '--set', s, '--f', '1000', '--levels', '-5.74', '--ppc', '1024', '--per', '60'],
        cwd=D, capture_output=True, text=True)
    l = [x for x in r.stdout.splitlines() if x.startswith('-5.74')]
    if not l: raise SystemExit(r.stdout + r.stderr)
    return [float(v) for v in l[0].split(',')]
print('# netlist sha256', hashlib.sha256(open(os.path.join(D, 'netlist/TS500.net'), 'rb').read()).hexdigest()[:8], '| models.lib', hashlib.sha256(new.encode()).hexdigest()[:8])
for name, lib in (('previous card (1N5221B, BV 2.2)', old.name), ('current card (BZX55C2V4)', 'spice/models.lib')):
    o = {m: run(lib, m) for m in ('LO', 'MID', 'HI')}
    print(f'{name:34s} TP6 dBu Lo/Mid/Hi {o["LO"][1]:.3f}/{o["MID"][1]:.3f}/{o["HI"][1]:.3f} | Mid/Lo {o["MID"][1]-o["LO"][1]:+.2f} dB (hw -1.94) | Hi/Lo {o["HI"][1]-o["LO"][1]:+.2f} dB (hw -2.50, units -2.18..-2.80)')
os.unlink(old.name)
