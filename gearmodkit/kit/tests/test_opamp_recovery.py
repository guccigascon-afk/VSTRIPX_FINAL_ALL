#!/usr/bin/env python3
"""Usage: test_opamp_recovery.py <gmk.py>. An overdriven op-amp must leave the rail as soon as the input allows (a real one recovers in ~1 us).
Gain-of-11 stage driven ~12 dB past the rails at 1 kHz: a memoryless clipper delays the fundamental by 0 deg, so `dk thd` and `spice thd` must keep
h3 within 3 dB of an ideal clipper (about -10..-12 dBc) and h2 < -40 dBc (symmetric rails). Before 15/12 the pole node wound up to kilovolts and the output
stayed stuck for hundreds of us (TS500 Lo +12 dBu: h2 -3 dBc), in the Oracle and in the behavioural ngspice deck alike."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    print(('PASS ' if ok else 'FAIL ') + n)
    if not ok: fails.append(n)
t = tempfile.mkdtemp()
with open(t + '/g.net', 'w') as f:
    f.write('# x11 stage\n.section MAIN 1\nU1 OPA2134 OPA2134 1=OUT 2=FB 3=IN 4=V- 5=0V 6=0V 7=NC 8=V+\nR1 R 100k 1=OUT 2=FB\nR2 R 10k 1=FB 2=0V\nR3 R 100k 1=OUT 2=0V\n')
with open(t + '/map.tsv', 'w') as f:
    f.write('V+\t-\trails\tsố đo hãng\t15\nV-\t-\trails\tsố đo hãng\t-15\n')
def run(*a):
    r = subprocess.run([sys.executable, '-I', G, *a], capture_output=True, text=True, cwd=t, timeout=300); return r.returncode, r.stdout + r.stderr
def rows(o): return {float(l.split(',')[0]): [float(x) for x in l.split(',')[1:]] for l in o.splitlines() if re.match(r'^-?\d', l)}   # [out_dbu, gain, h2..h7]
base = ['g.net', '--map', 'map.tsv', '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT', '--levels', '14']
for name, extra in (('dk', []), ('spice', ['--ppc', '512', '--per', '12', '--ana', '2'])):
    rc, o = run(name, 'thd', *base, *extra); a = rows(o)
    ok = rc == 0 and 14.0 in a
    chk(f'{name} thd runs', ok)
    if ok:
        r = a[14.0]
        chk(f'{name}: h2 {r[2]:.1f} dBc < -40 (no stuck half cycle)', r[2] < -40)
        chk(f'{name}: h3 {r[3]:.1f} dBc in -15..-9 (clipper, not slewing back from a wound-up state)', -15 < r[3] < -9)
        chk(f'{name}: out {r[0]:.2f} dBu in 22..26 (rail-limited fundamental)', 22 < r[0] < 26)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
