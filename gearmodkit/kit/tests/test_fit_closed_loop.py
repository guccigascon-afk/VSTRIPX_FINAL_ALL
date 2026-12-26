#!/usr/bin/env python3
"""fit_curve.py closed loop. Usage: test_fit_closed_loop.py [gmk.py]. Known card -> ngspice -> 1.5 % noise, 5 seeds -> fit_curve.py -> ngspice -> worst error of the curve
against the noise-free truth <= 3 %. Judged by the curve, never by one parameter (IS, BV and IBV of a zener trade against each other). The 2.4 V zener is soft: it needs NBV."""
import os, re, subprocess, sys, tempfile
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIT = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else os.path.join(KIT, 'tools'), 'fit_curve.py')
sys.path.insert(0, os.path.dirname(FIT))
import numpy as np  # noqa: E402
from gmk.core import ngspice_bin  # noqa: E402
if not ngspice_bin(): print('NOT RUN: ngspice not installed'); sys.exit(0)
td = tempfile.mkdtemp(prefix='gmk_fitcl_'); fails = 0; v = np.linspace
grid = lambda a, b: [(x, y) for y in b for x in a]
TRUTH = [('diode', 'D', 'N', 'IS=2.5e-9 N=1.75 RS=0.6', [(x,) for x in v(.35, .9, 24)]),
         ('zener', 'D', 'N', 'IS=1e-11 N=1.4 RS=2 BV=5.1 IBV=5e-3', [(x,) for x in v(-5.3, -5.0, 24)]),
         ('zener', 'D', 'N', 'IS=1e-14 N=1 RS=10 BV=2.2 IBV=20m NBV=8.6', [(x,) for x in (*v(-2.4, -.8, 20), *v(.55, .8, 8))]),
         ('bjt', 'NPN', 'N', 'IS=2e-14 BF=180 IKF=.08 NF=1 RB=20 RE=.3 ISE=5e-14 NE=1.6 VAF=70', grid(v(.5, .75, 10), (1, 5, 20))),
         ('bjt', 'PNP', 'P', 'IS=2e-14 BF=180 IKF=.08 NF=1 RB=20 RE=.3 ISE=5e-14 NE=1.6 VAF=70', grid(v(-.75, -.5, 10), (-1, -5, -20))),
         ('jfet', 'NJF', 'N', 'VTO=-2.3 BETA=1.1e-3 LAMBDA=.012', grid(v(-1.8, 0, 8), (5, 10, 20)))]


def sim(kind, typ, card, X):
    dev, src = {'bjt': ('Q1 c b 0 M', 'i(vc) i(vb)'), 'jfet': ('J1 c b 0 M', 'i(vc)')}.get(kind, ('D1 c 0 M', 'i(vc)'))
    s = ['* truth', f'.model M {typ} ({card})', dev, 'VC c 0 0', *(['VB b 0 0'] if kind in ('bjt', 'jfet') else []), '.options tnom=27 temp=27 reltol=1e-6 abstol=1e-15', '.control', 'set numdgt=9']
    for x in X: s += [f'alter VC={x[-1]:.9g}', *([f'alter VB={x[0]:.9g}'] if len(x) > 1 else []), 'op', f'print {src}']
    f = os.path.join(td, 't.cir'); open(f, 'w').write('\n'.join(s + ['.endc', '.end', '']))
    o = subprocess.run([ngspice_bin(), '-b', f], capture_output=True, text=True, timeout=60).stdout
    return -np.array([float(z) for z in re.findall(r'^i\(v[cb]\) = (\S+)', o, re.M)]).reshape(len(X), -1)


for kind, typ, pol, card, X in TRUTH:
    Y = sim(kind, typ, card, X); worst = 0.0; last = ''
    for seed in range(5):
        f = os.path.join(td, 'd.csv'); np.savetxt(f, np.c_[np.array(X), Y * (1 + .015 * np.random.default_rng(seed).standard_normal(Y.shape))], delimiter=',', fmt='%.9g')
        r = subprocess.run([sys.executable, '-I', FIT, kind, f, '--name', 'M', '--src', 'synthetic', '--pol', pol], capture_output=True, text=True, timeout=120)
        m = re.search(r'^\.MODEL M (\w+) \((.*)\)', r.stdout, re.M)
        if not m or m[1] != typ: worst = float('inf'); last = r.stdout + r.stderr; break
        e = 100 * float(np.max(np.abs(sim(kind, typ, m[2], X) / Y - 1)))
        if e > worst: worst, last = e, m[2]
    ok = worst <= 3.0; fails += not ok
    print(f'{"PASS" if ok else "FAIL"} {kind} {typ} ({card}): worst curve error {worst:.2f} % <= 3 % over 5 seeds' + ('' if ok else f'\n     {last}'))
print('FAIL' if fails else 'PASS'); sys.exit(1 if fails else 0)
