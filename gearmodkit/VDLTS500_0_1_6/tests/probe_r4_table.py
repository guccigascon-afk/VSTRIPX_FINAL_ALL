#!/usr/bin/env python3 -I
"""TS500 r4 (T2 1:1 per winding) vs forum numbers, gmk spice ac on the LOCKED netlist. Diagnostic, not a gate.
Run from the project dir:  python3 -I tests/probe_r4_table.py > tests/probe_r4_table.txt
Cases and helpers are those of probe_sweep_20261214.py (t83 m377 table, t134 m597 trace)."""
import os, hashlib
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(D, 'tests', 'probe_sweep_20261214.py')
head, tail = open(P, encoding='utf-8').read().split("print('# gmk spice ac, netlist'")
ns = {'__file__': P}; exec(head, ns); exec(tail[tail.index('SP = {'):tail.index('tmp = tempfile')], ns)
ns['NET'] = 'netlist/TS500.net'; run, at, cfg, db, SP = (ns[k] for k in ('run', 'at', 'cfg', 'db', 'SP'))
print('# netlist sha256', hashlib.sha256(open(os.path.join(D, ns['NET']), 'rb').read()).hexdigest()[:8])
s = cfg('HI', 'HI', 'LO'); tp7 = at(run(s, 'T2_DRIVE'), 1000); xl = at(run(s), 1000)
print(f't134 0.4 VAC: TP7 {0.4*10**(tp7/20):.2f} V (unit 4.9) | XLR/TP7 {10**((xl-tp7)/20):.3f} (unit 9.2/4.9 = 1.878)')
print('# t83 m377 table, XLR, SAT left, pots 10')
d = []
for sp, b, f, v, vin in ns['T']:
    g = at(run(cfg(SP[sp], b, 'LO')), f); d.append(g - db(v, vin))
    print(f'  {sp:>3} ips BIAS {b:3s} {f:>5} Hz  unit {v:4.1f} V  model {vin*10**(g/20):5.2f} V  diff {d[-1]:+5.2f} dB')
print(f'diff range: 40/60/80 Hz {min(d[:10]):+.2f}..{max(d[:10]):+.2f} | 10 kHz (DMM caveat) {min(d[10:14]):+.2f}..{max(d[10:14]):+.2f} | 1 kHz {d[14]:+.2f}')
