#!/usr/bin/env python3
"""BJT base-emitter reverse breakdown (card keys VBBE, NBBE, IBBE; names of the VBIC model). Usage: test_bjt_be_breakdown.py [gmk.py]

A coupling capacitor in front of a transistor charges on the base current of an overload and then holds the transistor off. In a real transistor the base-emitter
junction breaks down at several volts and limits that charge; without it the stage is silent far too long (V-STRIP X: 0.6 s after +24 dBFS).
ngspice's Gummel-Poon model has no such parameter (it prints "unrecognized parameter ... ignored"), so the reference is a hand-written deck: the same transistor plus
a diode B-E with BV=VBBE, N=NBBE, IBV=IBBE. Both are IBBE*exp(-(V+VBBE)/(NBBE*Vt)).
1. One junction (that diode alone) and one BJT, DC sweep: Python engine = C++ runtime = ngspice.
2. Common-emitter stage, NPN and PNP, burst: level against time after the burst, C++ = ngspice, 0 failed solves; without the keys it stays silent (control).
3. gmk's own deck (`spice thd`) carries the breakdown: same gain and h2 as `dk thd` when it conducts.
4. Off by default: a card without the keys and one with VBBE=0 give the same emitted numbers as before, 17 per transistor."""
import math, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE)
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(KIT, 'tools', 'gmk.py')
sys.path.insert(0, os.path.join(KIT, 'tools'))
import numpy as np  # noqa: E402
import dk_engine as dk  # noqa: E402
from gmk.core import build_cpp, ngspice_bin  # noqa: E402
fails = []


def chk(n, ok):
    print(('PASS ' if ok else 'FAIL ') + n)
    if not ok: fails.append(n)


BASE = 'IS=1.641e-14 BF=509 BR=9.832 NF=0.9969 NR=0.9953 VAF=66.64 VAR=25 IKF=0.0863 IKR=0.1524 ISE=1.151e-16 NE=1.208 ISC=1.068e-14 NC=1.357'
RES = ' RB=360 RC=0.5461 RE=0.6403'
BD = ' VBBE=6 NBBE=1.5 IBBE=1e-5'
DREF = 'D (IS=1e-30 N=1.5 BV=6 IBV=1e-5 RS={rs})'       # RS: in breakdown RB and RE carry only the junction current
td = tempfile.mkdtemp(prefix='gmk_bebv_')
P = lambda n: os.path.join(td, n)


def run(*a):
    r = subprocess.run([sys.executable, '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=td, timeout=300)
    return r.returncode, r.stdout + r.stderr


def ng(text, name):
    with open(P(name), 'w') as f:
        f.write(text)
    r = subprocess.run([ngspice_bin(), '-b', name], capture_output=True, text=True, errors='replace', cwd=td, timeout=300)
    f = P(name[:-4] + '.txt')
    if not os.path.exists(f): sys.exit('FAIL ngspice: ' + (r.stdout + r.stderr)[-600:])
    return np.loadtxt(f)


NET = {}
for pol, typ, rail in (('N', 'NPN', 'VCC'), ('P', 'PNP', 'VCC')):
    NET[pol] = (f'.section MAIN 1\nC1 C 1u 1=IN 2=A\nR0 R 2k2 1=A 2=B\nR1 R 200k 1=VCC 2=B\nR2 R 33k 1=B 2=0V\nR3 R 6k8 1=VCC 2=C\nR4 R 1k 1=E 2=0V\n'
                f'C2 C 47u 1=E 2=0V\nR5 R 1k 1=C 2=OUT\nR6 R 100k 1=OUT 2=0V\nQ1 {typ} QT B=B C=C E=E\n')
MAPV = {'N': 24, 'P': -24}
for pol in 'NP':
    with open(P(pol + '.net'), 'w') as f:
        f.write(NET[pol])
    with open(P(pol + '.tsv'), 'w') as f:
        f.write(f'VCC\t-\tfixture rail\thãng\t{MAPV[pol]}\n')
    kind = {'N': 'npn', 'P': 'pnp'}[pol]
    for tag, extra in (('bd', RES + BD), ('off', RES), ('zero', RES + ' VBBE=0')):
        with open(P(f'{pol}{tag}.lib'), 'w') as f:
            f.write(f'* gmk: UNVERIFIED src=KIT1\n.MODEL QT {kind} ({BASE}{extra})\n')
    with open(P(pol + 'dc.lib'), 'w') as f:
        f.write(f'* gmk: UNVERIFIED src=KIT1\n.MODEL QT {kind} ({BASE}{BD})\n')

# ---- C++ side: device sweep (vbe vbc -> Ic Ib) and burst render
SRC = r'''#include <cstdio>
#include <cmath>
#include <cstring>
#include <cstdlib>
#include <vector>
#include <algorithm>
#include <memory>
#include <complex>
#include <functional>
#include <string>
#include <atomic>
#include <utility>
#define private public
#include "HDR"
int main(int, char** v) {
    const double fs = 384000.0; gmkdk::Model m; m.prepare(*NS_::configs[0], fs, nullptr); if (!m.dcok) return 9;
    if (!std::strcmp(v[1], "dc")) {
        double b, c; while (std::scanf("%lf %lf", &b, &c) == 2) { double x[2] = {b, c}, i[2], J[4]; m.eval(x, i, J); std::printf("%.17g %.17g %.17g %.17g %.17g %.17g\n", i[0], i[1], J[0], J[1], J[2], J[3]); }
        return 0; }
    const double hot = std::atof(v[2]);
    for (int n = 0; n < int(0.5 * fs); ++n) { const double t = n / fs, a = t >= 0.02 && t < 0.06 ? hot : 0.005;
        const double y = m.process(a * std::sin(6.283185307179586 * 1000 * t)); if (n % 8 == 0) std::printf("%.8f %.9g\n", t, y); }
    std::fprintf(stderr, "%ld", long(m.fails)); return 0; }
'''


def build(pol, tag):
    d = P(f'{pol}{tag}'); os.makedirs(d, exist_ok=True)
    rc, o = run('dk', 'emit', f'{pol}.net', '--models', f'{pol}{tag}.lib', '--map', f'{pol}.tsv', '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT', '--outdir', d, '--name', 'bj', '--config', 'MAIN=')
    if rc: sys.exit('FAIL dk emit: ' + o[-800:])
    with open(os.path.join(d, 'm.cpp'), 'w') as f:
        f.write(SRC.replace('HDR', 'bj_dk.h').replace('NS_', 'bj'))
    exe = os.path.join(d, 'm' + ('.exe' if os.name == 'nt' else ''))
    rc, o, _ = build_cpp(os.path.join(d, 'm.cpp'), exe, include=[d], warn=True)
    if rc: sys.exit('FAIL compile: ' + str(o)[-800:])
    with open(os.path.join(d, 'bj_dk.h'), encoding='utf-8') as f:
        return exe, f.read()


# ---- 1. DC
SW = [round(-8 + 0.05 * i, 10) for i in range(176)]                     # -8 .. +0.75 V
ref_j = ng(f'* junction\n.options gmin=1e-15\n.model DZ {DREF.format(rs=0)}\nVB b 0 0\nD1 b 0 DZ\n.control\nset wr_singlescale\nset numdgt=12\ndc VB -8 0.751 0.05\nwrdata j.txt i(VB)\nquit 0\n.endc\n.end\n', 'j.cir')
ref_q = ng(f'* bjt\n.options gmin=1e-15 reltol=1e-6\n.model QT npn ({BASE})\n.model DZ {DREF.format(rs=0)}\nVB b 0 0\nVC c 0 5\nQ1 c b 0 QT\nD1 b 0 DZ\n.control\nset wr_singlescale\nset numdgt=12\n'
           'dc VB -8 0.751 0.05\nwrdata q.txt i(VB) i(VC)\nquit 0\n.endc\n.end\n', 'q.cir')


def dev(path, gmin=0.0):
    p = dict(dk.BJT_DEF); p.update({k: v for k, v in dk.parse_models(P(path))['QT'][1].items() if k in dk.BJT_KEYS})
    return dk.Devices([dict(kind='Q', k=0, p=p)], gmin=gmin)


on = dev('Ndc.lib')
p0 = dict(on.d[0]['p']); p0['VBBE'] = 0.0; offd = dk.Devices([dict(kind='Q', k=0, p=p0)], gmin=0.0)
ij = np.array([on.eval(np.array([v, 0.0]))[0][1] - offd.eval(np.array([v, 0.0]))[0][1] for v in SW])
iq = np.array([on.eval(np.array([v, v - 5.0]))[0] for v in SW])
rel = lambda a, b, floor: float(np.max(np.abs(a - b) / (np.abs(b) + floor)))
e = rel(ij, -ref_j[:, 1], 1e-9); chk(f'junction DC -8..+0.75 V: engine vs ngspice, worst relative error {e:.1e} <= 1e-3', e <= 1e-3)
e = max(rel(iq[:, 1], -ref_q[:, 1], 1e-9), rel(iq[:, 0], -ref_q[:, 2], 1e-9)); chk(f'BJT DC (VCE 5 V) Ib and Ic: engine vs ngspice, worst relative error {e:.1e} <= 1e-3', e <= 1e-3)
exe, hdr_dc = build('N', 'dc')
r = subprocess.run([exe, 'dc'], input='\n'.join(f'{v} {v - 5.0}' for v in SW), capture_output=True, text=True)
cpp = np.array([[float(x) for x in l.split()] for l in r.stdout.splitlines()])
onc = dev('Ndc.lib', 1e-12)                                             # GMIN of the runtime
py = [onc.eval(np.array([v, v - 5.0])) for v in SW]
e = max(rel(cpp[:, 1], np.array([i[1] for i, _ in py]), 1e-9), rel(cpp[:, 0], np.array([i[0] for i, _ in py]), 1e-9)); chk(f'BJT DC: C++ vs engine {e:.1e} <= 1e-6', e <= 1e-6)
h = 1e-6
fd = np.array([(onc.eval(np.array([v + h, v - 5.0]))[0][1] - onc.eval(np.array([v - h, v - 5.0]))[0][1]) / (2 * h) for v in SW])
e = rel(cpp[:, 4], fd, 1e-6); chk(f'dIb/dVbe: C++ vs finite difference {e:.1e} <= 2e-3', e <= 2e-3)

# ---- 2. burst
HOT = 12.0; T_END = 0.06
WIN = (15, 30, 50, 80, 120, 200, 300, 400)


def levels(d):
    out = []
    for a in WIN:
        m = (d[:, 0] >= T_END + a / 1e3) & (d[:, 0] < T_END + (a + 10) / 1e3); out.append(20 * math.log10(d[m, 1].std() + 1e-9))
    return out


exe_ = {}
for pol in 'NP':
    s = 1 if pol == 'N' else -1; kind = {'N': 'npn', 'P': 'pnp'}[pol]; dn = 'B E' if pol == 'N' else 'E B'
    def deck(bd):
        return (f'* burst\n.model QT {kind} ({BASE}{RES})\n.model DZ {DREF.format(rs=360.6403)}\nVCC VCC 0 {MAPV[pol]}\nC1 IN A 1u\nR0 A B 2.2k\nR1 VCC B 200k\nR2 B 0 33k\nR3 VCC C 6.8k\nR4 E 0 1k\nC2 E 0 47u\n'
                f'R5 C OUT 1k\nR6 OUT 0 100k\nQ1 C B E QT\n' + (f'D1 {dn} DZ\n' if bd else '') +
                f'BIN IN 0 V=((time>=0.02)&&(time<0.06)?{HOT}:0.005)*sin(6.283185307179586*1000*time)\n.options method=trap reltol=1e-5 abstol=1e-12 vntol=1e-7\n'
                f'.control\ntran 5u 0.5 0 5u\nlinearize\nset wr_singlescale\nset numdgt=8\nwrdata b{pol}{int(bd)}.txt v(OUT)\nquit 0\n.endc\n.end\n')
    for bd, tag in ((1, 'bd'), (0, 'off')):
        ref = levels(ng(deck(bd), f'b{pol}{bd}.cir')); exe_[pol + tag] = build(pol, tag)
        r = subprocess.run([exe_[pol + tag][0], 'burst', str(HOT)], capture_output=True, text=True)
        got = levels(np.array([[float(x) for x in l.split()] for l in r.stdout.splitlines()]))
        print('     ', kind, 'VBBE=6' if bd else 'none  ', 'ms after burst', WIN, '\n        ngspice dBV', ' '.join(f'{x:7.2f}' for x in ref), '\n        C++     dBV', ' '.join(f'{x:7.2f}' for x in got))
        d_ = max(abs(max(a, -80) - max(b, -80)) for a, b in zip(ref, got))
        chk(f'{kind} {"with" if bd else "without"} breakdown: level after the burst C++ vs ngspice, worst {d_:.2f} dB <= 1 dB', d_ <= 1.0)
        chk(f'{kind} {tag}: 0 failed solves (got {r.stderr})', r.stderr.strip() == '0')
        if bd: on_ = got
        else: chk(f'{kind}: the breakdown matters in this fixture (level at {WIN[1]} ms {on_[1]:.1f} with, {got[1]:.1f} dBV without)', on_[1] > got[1] + 20)

# ---- 3. gmk's own ngspice deck
def thd(pol, tag, t, *extra):
    rc, o = run(t, 'thd', f'{pol}.net', '--map', f'{pol}.tsv', '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT', '--models', f'{pol}{tag}.lib', '--levels', '24', '--per', '60', '--ana', '4', *extra)
    l = [x for x in o.splitlines() if re.match(r'^24(\.0*)?,', x)]
    if rc or not l: print(o[-500:])
    return [float(x) for x in l[0].split(',')[1:]] if rc == 0 and l else [0.0, 0.0, 0.0]


a, z = thd('N', 'bd', 'dk'), thd('N', 'off', 'spice')
for pol in 'NP':
    b = thd(pol, 'bd', 'spice')
    chk(f'{pol}: `spice thd` deck has the breakdown at +24 dBu: gain, h2 dk (npn) {a[1:3]} ngspice {b[1:3]}, ngspice without {z[1:3]}',
        a[1] != 0 and abs(a[1] - b[1]) < 0.1 and abs(a[2] - b[2]) < 0.5 and abs(b[1] - z[1]) > 0.5)

# ---- 4. default off
nums = lambda h_: [len(x.split(',')) for x in re.findall(r'\{1,\d+,\{([^}]*)\}', h_)]
_, h_off = exe_['Noff']; _, h_zero = build('N', 'zero')
body = lambda h_: h_.split('#pragma once')[1]
chk('no VBBE = VBBE=0: same emitted numbers', body(h_off) == body(h_zero))
chk(f'17 numbers per transistor without VBBE, 20 with it ({nums(h_off)} / {nums(exe_["Nbd"][1])})', nums(h_off) == [17] and nums(exe_['Nbd'][1]) == [20])
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
