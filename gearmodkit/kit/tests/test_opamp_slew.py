#!/usr/bin/env python3
"""L33 test (rebuilt 07/12 after the original was lost, #102). Usage: test_opamp_slew.py <gmk.py>. DK op-amp = stage 1 (current-limited gm stage, slew SR) -> pole -> stage 2 (rail clamp
v_o = VMID + VHALF tanh). Unity follower OPA2134 on +-15 V rails, `dk thd` vs `spice thd` (same one-pole + tanh model in the deck): +10 dBu @ 1 kHz passes clean (|gain| < 0.01 dB, h3 < -100 dBc
in both), 22 dBu (near the rail) h3 within 1 dB, 26 dBu hard clip: output level within 0.5 dB and h3 within 1.5 dB of ngspice. FAIL if stage 1 over-limits (unity +10 dBu not clean) or the clamp is
missing / placed before the pole (clip level and h3 differ from ngspice); PASS on the current dk.py."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
t = tempfile.mkdtemp()
with open(t + '/f.net', 'w') as f:
    f.write('# follower\n.section MAIN 1\nU1 OPA2134 OPA2134 1=OUT 2=OUT 3=IN 4=V- 5=0V 6=0V 7=NC 8=V+\nR1 R 100k 1=OUT 2=0V\n')
with open(t + '/map.tsv', 'w') as f:
    f.write('V+\t-\trails\tsố đo hãng\t15\nV-\t-\trails\tsố đo hãng\t-15\n')
def run(*a):
    r = subprocess.run([sys.executable, '-I', G, *a], capture_output=True, text=True, cwd=t, timeout=180); return r.returncode, r.stdout + r.stderr
def rows(o): return {float(l.split(',')[0]): [float(x) for x in l.split(',')[1:]] for l in o.splitlines() if re.match(r'^-?\d', l)}   # [out_dbu, gain, h2..h7]
base = ['f.net', '--map', 'map.tsv', '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT', '--levels', '10,22,26']
rc1, dk = run('dk', 'thd', *base); rc2, sp = run('spice', 'thd', *base, '--ppc', '512', '--per', '8', '--ana', '2')
a, b = rows(dk), rows(sp)
chk('dk thd and spice thd run', rc1 == 0 and rc2 == 0 and set(a) == set(b) == {10.0, 22.0, 26.0})
if set(a) == set(b) == {10.0, 22.0, 26.0}:
    chk('+10 dBu: dk gain %.3f dB, h3 %.1f dBc (clean, |gain| < 0.01, h3 < -100)' % (a[10][1], a[10][3]), abs(a[10][1]) < 0.01 and a[10][3] < -100 and b[10][3] < -100)
    chk('22 dBu: h3 dk %.2f vs spice %.2f within 1 dB' % (a[22][3], b[22][3]), abs(a[22][3] - b[22][3]) < 1.0)
    chk('26 dBu hard clip: out dk %.2f vs spice %.2f within 0.5 dB' % (a[26][0], b[26][0]), abs(a[26][0] - b[26][0]) < 0.5)
    chk('26 dBu hard clip: h3 dk %.2f vs spice %.2f within 1.5 dB' % (a[26][3], b[26][3]), abs(a[26][3] - b[26][3]) < 1.5)
# 1.6a: extensible op-amp registry via .lib (no edits to core.py OPAMP1/OPAMP2)
with open(t + '/lt1206.lib', 'w') as f:
    f.write('* gmk: UNVERIFIED src=test range="test"\n.MODEL LT1206 OPAMP (A0=1e5 GBW=60e6 VHR=2.0 SR=900e6)\n')
with open(t + '/lt1206.net', 'w') as f:
    f.write('# LT1206 follower\n.section MAIN 1\nU1 LT1206 LT1206 2=OUT 3=IN 4=V- 6=OUT 7=V+\nR1 R 100k 1=OUT 2=0V\n')
rc_ac, o_ac = run('ac', 'lt1206.net', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,V+,V-', '--models', 'lt1206.lib')
chk('1.6a ac --models recognises LT1206 (rc=%d)' % rc_ac, rc_ac == 0 and '1 kHz' in o_ac and 'OPAMP1/OPAMP2' not in o_ac)
rc_ac_cli, o_ac_cli = run('ac', 'lt1206.net', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,V+,V-', '--opamp', 'LT1206:1')
chk('1.6a ac --opamp LT1206:1 recognises LT1206 (rc=%d)' % rc_ac_cli, rc_ac_cli == 0 and '1 kHz' in o_ac_cli)
rc_dk_lt, o_dk_lt = run('dk', 'op', 'lt1206.net', '--models', 'lt1206.lib', '--map', 'map.tsv', '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT')
chk('1.6a dk op --models recognises LT1206 (rc=%d)' % rc_dk_lt, rc_dk_lt == 0 and 'devices 2' in o_dk_lt and 'op converged' in o_dk_lt and 'generic' not in o_dk_lt)
rc_sp_lt, o_sp_lt = run('spice', 'deck', 'lt1206.net', '--models', 'lt1206.lib', '--map', 'map.tsv', '--gnd', '0V,GND')
chk('1.6a spice deck --models recognises LT1206 (rc=%d)' % rc_sp_lt, rc_sp_lt == 0 and ('XU1' in o_sp_lt or 'EU1' in o_sp_lt or 'BU1' in o_sp_lt))
# C3: --opamp flag supported on dk op, dk fr, and spice deck
rc_dk_op_cli, o_dk_op_cli = run('dk', 'op', 'lt1206.net', '--map', 'map.tsv', '--gnd', '0V,GND', '--opamp', 'LT1206:1')
chk('C3 dk op --opamp LT1206:1 recognises LT1206 (rc=%d)' % rc_dk_op_cli, rc_dk_op_cli == 0 and 'op converged' in o_dk_op_cli and 'generic' not in o_dk_op_cli)
rc_dk_fr_cli, o_dk_fr_cli = run('dk', 'fr', 'lt1206.net', '--in', 'IN', '--out', 'OUT', '--gnd', '0V,V+,V-', '--opamp', 'LT1206:1')
chk('C3 dk fr --opamp LT1206:1 recognises LT1206 (rc=%d)' % rc_dk_fr_cli, rc_dk_fr_cli == 0 and 'PASS' in o_dk_fr_cli)
rc_sp_cli, o_sp_cli = run('spice', 'deck', 'lt1206.net', '--map', 'map.tsv', '--gnd', '0V,GND', '--opamp', 'LT1206:1')
chk('C3 spice deck --opamp LT1206:1 recognises LT1206 (rc=%d)' % rc_sp_cli, rc_sp_cli == 0 and ('XU1' in o_sp_cli or 'EU1' in o_sp_cli or 'BU1' in o_sp_cli))
# C2, H1, H2: core.py op-amp registry (multi-line continuation, exclusive single/dual sets, built-in override)
sys.path.insert(0, os.path.dirname(G))
import gmk.core as gcore
ml_lib = t + '/ml_opamp.lib'
with open(ml_lib, 'w') as f:
    f.write(
        '* gmk: UNVERIFIED src=test\n'
        '.MODEL MLDUAL OPAMP (A0=1e5 GBW=10e6\n'
        '+ DUAL=1)\n'
        '.MODEL MLHALF OPAMP (A0=1e5\n'
        '+ HALVES=2)\n'
        '.MODEL MLQUAD OPAMP (A0=1e5\n'
        '+ QUAD=1)\n'
        '.MODEL MLQ4 OPAMP (A0=1e5\n'
        '+ HALVES=4)\n'
    )
gcore.register_opamps_from_lib(ml_lib)
chk('C2 multi-line + DUAL=1 registers MLDUAL in OPAMP2', 'MLDUAL' in gcore.OPAMP2 and 'MLDUAL' not in gcore.OPAMP1)
chk('C2 multi-line + HALVES=2 registers MLHALF in OPAMP2', 'MLHALF' in gcore.OPAMP2 and 'MLHALF' not in gcore.OPAMP1)
chk('C2 multi-line + QUAD=1 registers MLQUAD in OPAMP4', 'MLQUAD' in gcore.OPAMP4 and 'MLQUAD' not in gcore.OPAMP1 | gcore.OPAMP2)
chk('C2 multi-line + HALVES=4 registers MLQ4 in OPAMP4', 'MLQ4' in gcore.OPAMP4 and 'MLQ4' not in gcore.OPAMP1 | gcore.OPAMP2)
gcore.register_opamps_from_spec('SPECQ:4')
chk('C2 spec NAME:4 registers SPECQ in OPAMP4', 'SPECQ' in gcore.OPAMP4 and 'SPECQ' not in gcore.OPAMP1 | gcore.OPAMP2)
# H1: re-registering single->dual and dual->single must NOT leave key in both sets
gcore.register_opamp('TESTFLIP', dual=False)
gcore.register_opamp('TESTFLIP', dual=True)
chk('H1 re-register single->dual discards from OPAMP1', 'TESTFLIP' in gcore.OPAMP2 and 'TESTFLIP' not in gcore.OPAMP1)
gcore.register_opamp('TESTFLIP', dual=False)
chk('H1 re-register dual->single discards from OPAMP2', 'TESTFLIP' in gcore.OPAMP1 and 'TESTFLIP' not in gcore.OPAMP2)
# H2: overriding built-in NE5534 via register_opamp and via lib DUAL=1
_ne_orig_1, _ne_orig_2 = ('NE5534' in gcore.OPAMP1), ('NE5534' in gcore.OPAMP2)
try:
    gcore.register_opamp('NE5534', dual=True)
    chk('H2 register_opamp overrides built-in NE5534 to dual', 'NE5534' in gcore.OPAMP2 and 'NE5534' not in gcore.OPAMP1)
    gcore.register_opamp('NE5534', dual=False)
    ov_lib = t + '/ov_ne5534.lib'
    with open(ov_lib, 'w') as f:
        f.write('.MODEL NE5534 OPAMP (A0=1e5\n+ DUAL=1)\n')
    gcore.register_opamps_from_lib(ov_lib)
    chk('H2 lib DUAL=1 overrides built-in NE5534 to dual', 'NE5534' in gcore.OPAMP2 and 'NE5534' not in gcore.OPAMP1)
finally:
    gcore.OPAMP1.discard('NE5534'); gcore.OPAMP2.discard('NE5534'); gcore.OPAMP4.discard('NE5534')
    if _ne_orig_1: gcore.OPAMP1.add('NE5534')
    if _ne_orig_2: gcore.OPAMP2.add('NE5534')
    gcore.OPAMP1.discard('TESTFLIP'); gcore.OPAMP2.discard('TESTFLIP'); gcore.OPAMP4.discard('TESTFLIP')
    gcore.OPAMP1.discard('MLDUAL'); gcore.OPAMP2.discard('MLDUAL'); gcore.OPAMP4.discard('MLDUAL')
    gcore.OPAMP1.discard('MLHALF'); gcore.OPAMP2.discard('MLHALF'); gcore.OPAMP4.discard('MLHALF')
    gcore.OPAMP4.discard('MLQUAD'); gcore.OPAMP4.discard('MLQ4'); gcore.OPAMP4.discard('SPECQ')
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)

