#!/usr/bin/env python3 -I
"""TS500 probe 14/12/2026: official/forum numbers vs netlist via `gmk spice ac` (not an anchor, not a gate; diagnostic with fixed numbers).
Run from the project dir:  python3 -I tests/probe_sweep_20261214.py > tests/probe_sweep_20261214.txt
State -> DG412 masks (derived from netlist/TS500.net, mask digit order = tool order: pin pairs (2,3)(6,7)(10,11)(14,15)):
  SW4 (speed) HI/MID/LO -> (HB1,HB2) = (0,0)/(1,0)/(1,1)  U7=U8: digits 1,2 = HB1, digits 3,4 = HB2
  SW3 (BIAS)  HI/MID/LO -> (HBE,LP)  = (0,0)/(1,0)/(1,1)  U6: [HBE, LP2=LP&HB2, LP1=LP&HB1, HBE]
  Which physical switch side is which is NOT in the netlist; it is read from the official table (below): speed HI/MID/LO = 30/15/7.5 ips, BIAS HI = right, SAT LO = left.
"""
import subprocess, math, os, sys, tempfile, re
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(D, '..', 'kit', 'tools', 'gmk.py')
NET = '../fixtures/ts500_r3/TS500.net'   # r3 (T2 1:2 per winding, superseded by r4); this probe documents the state before the fix
def run(sets, out='OUT_HOT,OUT_COLD', net=None):
    cmd = ['python3', '-I', KIT, 'spice', 'ac', net or NET, '--models', 'spice/models.lib', '--map', 'sync_map.tsv', '--gnd', '0V,GND',
           '--in', 'IN_HOT,IN_COLD', '--out', out, '--board', 'MAIN', '--set', sets, '--f', '1000']
    r = subprocess.run(cmd, cwd=D, capture_output=True, text=True); rows = []; on = False
    for l in r.stdout.splitlines():
        if l.startswith('f_hz'): on = True; continue
        if on and ',' in l: a = l.split(','); rows.append((float(a[0]), float(a[1])))
    if not rows: raise SystemExit(r.stdout + r.stderr)
    return rows
def at(rows, f):
    for (f0, d0), (f1, d1) in zip(rows, rows[1:]):
        if f0 <= f <= f1: t = (math.log(f) - math.log(f0)) / (math.log(f1) - math.log(f0)); return d0 + t * (d1 - d0)
    raise ValueError(f)
SPD = {'HI': (0, 0), 'MID': (1, 0), 'LO': (1, 1)}; BIAS = {'HI': (0, 0), 'MID': (1, 0), 'LO': (1, 1)}
def cfg(spd, bias, sat, p1=1, p2=1):
    hb1, hb2 = SPD[spd]; hbe, lp = BIAS[bias]; b = lambda x: '1' if x else '0'
    u67 = b(hb1) * 2 + b(hb2) * 2; u6 = b(hbe) + b(lp and hb2) + b(lp and hb1) + b(hbe)
    return f'SW2a=HI,SW2b=HI,SW1a={sat},SW1b={sat},SW3a={bias},SW3b={bias},SW4a={spd},SW4b={spd},U6={u6},U7={u67},U8={u67},P1={p1},P2={p2}'
db = lambda v, vin: 20 * math.log10(v / vin)
print('# gmk spice ac, netlist', NET, 'sha256 278d31f2 (project TS500 r3); ngspice small-signal, DMM = no load beyond R43 1k in the netlist')
print('# A) JPK t134 m597 trace (0.4 VAC, 1 kHz, SAT left, BIAS right, pots 10; speed irrelevant at BIAS right): model vs unit, by SAT switch position')
hwA = [('DRIVE_OUT', 1.4, 'TP1'), ('HEAD_DRV_U4A', 6.0, 'TP2'), ('PLAYBACK_OUT', 2.7, 'TP3'), ('OUTPUT_AMP_IN', 2.5, 'TP6'), ('T2_DRIVE', 4.9, 'TP7')]
for sat in ('LO', 'MID'):
    s = cfg('HI', 'HI', sat); print(f'## SAT={sat}  --set {s}'); m = {}
    for node, v, nm in hwA:
        g = at(run(s, node), 1000); m[nm] = g; print(f'  {nm:4s} model {g:7.2f} dB  unit {db(v, .4):7.2f} dB  diff {g - db(v, .4):+6.2f}')
    print(f'  TP2/TP1 model {m["TP2"] - m["TP1"]:.2f} unit {db(6.0, 1.4):.2f} | TP3/TP1 model {m["TP3"] - m["TP1"]:.2f} unit {db(2.7, 1.4):.2f} | TP7/TP6 model {m["TP7"] - m["TP6"]:.2f} unit {db(4.9, 2.5):.2f}')
print('# B) Sound Skulptor official test table (forum t83 m377, cell order read from the page HTML 14/12/2026), output XLR (OUT_HOT,OUT_COLD), SAT left, pots 10')
SP = {'7.5': 'LO', '15': 'MID', '30': 'HI'}
T = [('7.5', 'MID', 40, 9.4, .25), ('15', 'MID', 40, 8.5, .25), ('30', 'MID', 40, 7.5, .25), ('7.5', 'MID', 60, 7.5, .25), ('15', 'MID', 60, 9.3, .25), ('30', 'MID', 60, 8.7, .25),
     ('7.5', 'MID', 80, 5.4, .25), ('15', 'MID', 80, 7.9, .25), ('30', 'MID', 80, 9.3, .25), ('30', 'HI', 80, 6.1, .25),
     ('7.5', 'LO', 10000, 2.5, .25), ('15', 'LO', 10000, 4.1, .25), ('30', 'LO', 10000, 5.1, .25), ('7.5', 'HI', 10000, 5.1, .25), ('30', 'HI', 1000, 9.2, .4)]
tmp = tempfile.mkdtemp(prefix='ts500_par_'); par = os.path.join(tmp, 'TS500_T2par.net')
src = open(os.path.join(D, NET), encoding='utf-8').read()
new = re.sub(r'^(T2 XFMR 1:2 .*?)S1_TOP=OUT_HOT S1_BOTTOM=T2_SERIES S2_TOP=T2_SERIES S2_BOTTOM=OUT_COLD', r'\1S1_TOP=OUT_HOT S1_BOTTOM=OUT_COLD S2_TOP=OUT_HOT S2_BOTTOM=OUT_COLD', src, flags=re.M)
assert new != src; open(par, 'w', encoding='utf-8').write(new)
for net, label in ((None, 'AS LOCKED (T2 S1+S2 in series)'), (par, 'DIAGNOSTIC copy: T2 S1 || S2 (parallel), nothing else changed; NOT locked')):
    print('##', label); d = []
    for sp, b, f, v, vin in T:
        g = at(run(cfg(SP[sp], b, 'LO'), net=net), f); d.append(g - db(v, vin))
        print(f'  {sp:>3} ips BIAS {b:3s} {f:>5} Hz  unit {v:4.1f} V/{vin} = {db(v, vin):6.2f} dB  model {g:6.2f}  diff {g - db(v, vin):+5.2f}')
    print(f'  diff range: LF/80 Hz rows {min(d[:10]):+.2f}..{max(d[:10]):+.2f} | 10 kHz rows {min(d[10:14]):+.2f}..{max(d[10:14]):+.2f} | 1 kHz {d[14]:+.2f}')
print('# C) JPK t246 m1247 trace (0.25 VAC, all switches left except bypass right, pots max; 1 kHz assumed, +-15 %): model with speed left=7.5, BIAS left, SAT left')
hwC = [('DRIVE_OUT', .9, 'TP1'), ('HEAD_DRV_U4A', 3.8, 'TP2'), ('PLAYBACK_OUT', 1.5, 'TP3'), ('EQ_OUT', 1.5, 'TP4'), ('C', 1.5, 'TP5'), ('OUTPUT_AMP_IN', 1.3, 'TP6'), ('T2_DRIVE', 4.8, 'TP7')]
s = cfg('LO', 'LO', 'LO'); print('##', s)
for node, v, nm in hwC:
    g = at(run(s, node), 1000); print(f'  {nm:4s} model {g:7.2f} dB  unit {db(v, .25):7.2f} dB  diff {g - db(v, .25):+6.2f}')
print('  note: t246 TP7 4.8 V is 11.3 dB above its own TP6 1.3 V; netlist (R40/R39) and t134 (4.9/2.5) give +6 dB. 4.8 is probably the 0.4 V-trace number copied (t134 TP7 = 4.9); UNVERIFIED')
