#!/usr/bin/env python3
"""PENTODE grid current GG/XI/CG (same law and same precedence over ISG as TRIODE) and the WARN for a false grid bias.

(a) Python engine: the pentode Jacobian equals finite differences with GG on; GG wins over ISG; matched_card keeps GG/XI/CG.
(b) `dk thd` = `spice thd` with the grid driven positive: gain within 0.1 dB, every harmonic above -90 dBc within 1 dB; same DC with a starved screen.
(c) C++ against the Python oracle <= -120 dB: mono (verify-cpp), stereo, pentode beside a triode, two pentodes folded into one.
(d) ISG = 1e-6 on a 1M grid leak = about 1 V per uA of false bias: dk op/thd/verify-cpp/bridge/partition print one WARN (rc unchanged); GG does not.
(e) a card without GG emits the numbers it emitted before GG existed, and a header with the old 8-number pentode list gives the same samples.

GG/XI/CG on the pentode cards here are fixture numbers (12AX7 values of models/audio_std.lib), not a measurement of any pentode."""
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(KIT, 'tools', 'gmk.py')
BASE = os.path.join(os.path.dirname(KIT), 'VDL_COMP_DSP_Base_1_0_4')

CORE = 'MU=41.06 EX=1.07 KG1=647.3 KG2=2469 KP=216.3 KVB=12.15'
TCORE = 'MU=100 EX=1.5 KG1=1315.924 KP=679.774 KVB=25690.8'
GRID = 'GG=6.177e-4 XI=1.314 CG=9.901'
FS = 192000.0


def lib(**cards):
    """NAME='PENTODE params' -> model library text"""
    return ''.join(f'* gmk: UNVERIFIED src=fixture\n.MODEL {n} {c.split()[0]} ({c.split(None, 1)[1]})\n' for n, c in cards.items())


def stage(card, rk='2k2'):
    return ('.section MAIN 1\nC1 C 22n 1=IN 2=G0\nRG R 1M 1=G0 2=0V\nRGS R 68k 1=G0 2=G\n' + f'V1 PENTODE {card} P=P G2=B2 G=G K=K\n'
            f'RP R 220k 1=VCC 2=P\nR2 R 1M 1=VCC 2=B2\nC2 C 100n 1=B2 2=0V\nRK R {rk} 1=K 2=0V\nCK C 22u 1=K 2=0V\nC3 C 22n 1=P 2=OUT\nRL R 1M 1=OUT 2=0V\n')


# two parallel pentodes (folded into one by the emitter) driving a triode, all with GG
TWO_TRI = (stage('PENG').replace('RL R 1M', 'RL R 470k').replace('K=K\n', 'K=K\nV2 PENTODE PENG P=P G2=B2 G=G K=K\n', 1)
           + 'V3 TRIODE TRIG P=P3 G=OUT K=K3\nRP3 R 100k 1=VCC 2=P3\nRK3 R 1k5 1=K3 2=0V\nC4 C 22n 1=P3 2=OUT2\nRL2 R 1M 1=OUT2 2=0V\n')
# 0.1 uF into a 1M leak, cathode at several volts: the reverse grid current has the whole leak to itself
LEAK_P = ('.section MAIN 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nV1 PENTODE {} P=P G2=B2 G=G K=K\nRP R 100k 1=VCC 2=P\nR2 R 470k 1=VCC 2=B2\nC2 C 100n 1=B2 2=0V\n'
          'RK R 10k 1=K 2=0V\nCK C 22u 1=K 2=0V\nC3 C 100n 1=P 2=OUT\nRL R 1M 1=OUT 2=0V\n')
LEAK_T = ('.section MAIN 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nV1 TRIODE {} P=P G=G K=K\nRP R 100k 1=VCC 2=P\n'
          'RK R 10k 1=K 2=0V\nCK C 22u 1=K 2=0V\nC3 C 100n 1=P 2=OUT\nRL R 1M 1=OUT 2=0V\n')
# two grids on one leak (a stopper each) and a follower wired straight to their plate
SHARED = ('.section MAIN 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nRA R 1k 1=G 2=GA\nRB R 1k 1=G 2=GB\nV1 TRIODE T P=P G=GA K=K\nV2 TRIODE T P=P G=GB K=K\nRP R 1k 1=VCC 2=P\n'
          'RK R 10k 1=K 2=0V\nV3 TRIODE T P=VCC G=P K=OUT\nRL R 100k 1=OUT 2=0V\n')
# four triodes, each 1M from its grid into one common 900k: no pair has half of its leak in common, all four push into the 900k
FOUR = '.section MAIN 1\nC1 C 100n 1=IN 2=X\nRX R 900k 1=X 2=0V\n' + ''.join(
    f'RG{n} R 1M 1=X 2=G{n}\nV{n} TRIODE {{0}} P=P{n} G=G{n} K=K{n}\nRP{n} R 100k 1=VCC 2=P{n}\nRK{n} R 10k 1=K{n} 2=0V\n' for n in (1, 2, 3, 4)) + 'C3 C 100n 1=P1 2=OUT\nRL R 1M 1=OUT 2=0V\n'
# DC feedback from the plate to the grid, and a follower on that plate: V1 moves the plate, the follower's own grid current hardly does
FEEDBACK = ('.section MAIN 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nRF R 1M 1=P 2=G\nV1 TRIODE {0} P=P G=G K=K\nRK R 100k 1=K 2=0V\nRP R 100k 1=VCC 2=P\n'
            'V3 TRIODE {1} P=VCC G=P K=OUT\nRL R 100k 1=OUT 2=0V\n')
# two grids that share only the bottom resistor of very different (or equal) leaks
UNEQUAL = ('.section MAIN 1\nC1 C 100n 1=IN 2=X\nRX R {rx} 1=X 2=0V\nR1 R {r1} 1=X 2=G1\nR2 R {r2} 1=X 2=G2\nV1 TRIODE {0} P=P1 G=G1 K=K1\nRP1 R 100k 1=VCC 2=P1\nRK1 R 10k 1=K1 2=0V\n'
           'V2 TRIODE {1} P=P2 G=G2 K=K2\nRP2 R 100k 1=VCC 2=P2\nRK2 R 10k 1=K2 2=0V\nC3 C 100n 1=P1 2=OUT\nRL R 1M 1=OUT 2=0V\n')
MAP = 'VCC\t-\tfixture rail\thãng\t250\n'

# argv[1]: st = processStereo of the GG stage, else = one mono render of that header
DRIVER = r'''#include <cstdio>
#include <cmath>
#include <string>
#include <vector>
#include "g_dk.h"
#include "pen_dk.h"
#include "pen_old_dk.h"
#include "peni_dk.h"
#include "peni_old_dk.h"
static double sine(int i, double a, double f) { return a * std::sin(6.283185307179586 * f * i / 192000.0); }
int main(int, char** argv) {
    const std::string w = argv[1]; const int n = 4800; std::vector<double> yl(4800), yr;
    const gmkdk::Config& c = w == "st" ? *g::configs[0] : w == "pen" ? *pen::configs[0] : w == "pen_old" ? *pen_old::configs[0] : w == "peni" ? *peni::configs[0] : *peni_old::configs[0];
    gmkdk::Model L, R; L.prepare(c, 192000.0, nullptr); R.prepare(c, 192000.0, nullptr);
    if (w == "st") { yr.resize(size_t(n)); for (int i = 0; i < n; ++i) L.processStereo(R, sine(i, 8.0, 1000.0), sine(i, 5.0, 700.0), yl[size_t(i)], yr[size_t(i)]); }
    else for (int i = 0; i < n; ++i) yl[size_t(i)] = L.process(sine(i, 8.0, 1000.0));
    std::fwrite(yl.data(), 8, yl.size(), stdout); std::fwrite(yr.data(), 8, yr.size(), stdout);
    return L.fails || R.fails || !L.dcok || !R.dcok;
}
'''

bad = 0


def say(ok, t, extra=''):
    global bad
    print(f"{'PASS' if ok else 'FAIL'} {t}" + ('' if ok or not extra else '\n' + str(extra)[-900:]), flush=True); bad += not ok


def gmk(*a, cwd=None):
    return subprocess.run([sys.executable, '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=cwd, timeout=300)


def null_db(a, b):
    import numpy as np
    return 20 * math.log10(max(float(np.sqrt(np.mean((a - b) ** 2))), 1e-30) / float(np.std(b)))


def engine_tests(td):
    import numpy as np, dk_engine as dk
    p = dict(dk.PENTODE_DEF); p.update(dk.parse_models(os.path.join(td, 'm.lib'))['PENG'][1])
    say(all(k in dk.PENTODE_DEF for k in ('GG', 'XI', 'CG')) and all(dk.PENTODE_DEF.get(k) == dk.TRIODE_DEF[k] for k in ('GG', 'XI', 'CG')), 'PENTODE has GG/XI/CG with the TRIODE defaults')
    worst = 0.0; same = True
    for isg in (0.0, 1e-6):
        dev = dk.Devices([dict(kind='PENTODE', k=0, p=dict(p, ISG=isg))])
        for vg in (-3.0, -1.3, -0.5, 0.0, 0.3, 2.0, 5.0):
            v = np.array([120.0, 90.0, vg]); i, J = dev.eval(v); fd = np.zeros((3, 3))
            for q in range(3):
                a, b = v.copy(), v.copy(); a[q] += 1e-5; b[q] -= 1e-5
                fd[:, q] = (dev.eval(a)[0] - dev.eval(b)[0]) / 2e-5
            scale = np.maximum(np.abs(J).max(axis=1), 1e-9)
            worst = max(worst, float(np.max(np.abs(J - fd) / scale[:, None])))
            ig = dk.grid_current(vg, 6.177e-4, 1.314, 9.901)[0]
            same &= abs(i[2] - ig) <= 1e-11 + 1e-12 * ig
    say(worst < 1e-5, f'(a) pentode Jacobian = finite differences with GG on, Vg1k -3..+5 V: worst {worst:.1e} of the row')
    say(same, '(a) pentode grid current = the triode grid law, also when the card has ISG (GG wins)')
    lim = dk.Devices([dict(kind='PENTODE', k=0, p=dict(p, ISG=1e-6))]).limit(np.array([100.0, 80.0, 3.0]), np.array([100.0, 80.0, 0.0]))
    say(lim[2] == 3.0, f'(a) the ISG junction limiter is off when GG is on (step to +3 V kept: {lim[2]:.3f})')
    card, dropped = dk.matched_card('PENG', 'pentode', dk.parse_models(os.path.join(td, 'm.lib'))['PENG'][1])
    say(not dropped and 'GG=0.0006177' in card, f'dk match keeps GG/XI/CG: {card} dropped {dropped}')


def spice_tests(td):
    if not shutil.which('ngspice'): print('NOT RUN (b): no ngspice'); return
    a = ('p.net', '--models', 'm.lib', '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--levels', '10,20', '--per', '40', '--ppc', '256')
    rows = {}
    for eng in ('dk', 'spice'):
        r = gmk(eng, 'thd', *a, cwd=td); rows[eng] = [[float(x) for x in l.split(',')[:9]] for l in r.stdout.splitlines() if re.match(r'-?\d', l)]
        if eng == 'dk': say('ignored params (axis b): PENG: -' in r.stdout and 'WARN tube' not in r.stdout, 'dk thd: nothing ignored on the GG card, no tube WARN', r.stdout[:900] + r.stderr)
    d, s = rows['dk'], rows['spice']
    dg = max((abs(x[2] - y[2]) for x, y in zip(d, s)), default=99.0)
    dh = max((abs(m - n) for x, y in zip(d, s) for m, n in zip(x[3:], y[3:]) if max(m, n) > -90), default=99.0)
    say(len(d) == len(s) == 2 and dg < 0.1 and dh < 1.0, f'(b) dk = ngspice at +10/+20 dBu, grid driven positive: gain {dg:.4f} dB, harmonics {dh:.3f} dB', f'{d}\n{s}')
    r = gmk('dk', 'thd', 'p.net', '--models', 'bare.lib', '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--levels', '20', '--per', '40', '--ppc', '64', cwd=td)
    c = [[float(x) for x in l.split(',')[:9]] for l in r.stdout.splitlines() if re.match(r'-?\d', l)]
    off = c[0][2] - d[1][2] if len(c) == 1 and len(d) == 2 else 0.0
    say(abs(off) > 3 and 'WARN tube grid driven positive' in r.stdout, f'(b) negative control: the same card without GG is {off:+.2f} dB off at +20 dBu and prints the WARN', r.stdout)
    v = {}
    for eng in ('dk', 'spice'):
        r = gmk(eng, 'op', 'starve.net', '--models', 'm.lib', '--map', 'starve.tsv', '--print', 'P,G,B2', cwd=td)
        v[eng] = [float(x) for x in re.findall(r'^v\(\w+\) = (\S+)', r.stdout, re.M)]
    say(len(v['dk']) == len(v['spice']) == 3 and max(abs(x - y) for x, y in zip(v['dk'], v['spice'])) < 1e-3 and v['dk'][0] < 249, f'(b) DC with 20 V on the screen and +5 V on the grid (plate law past exp(50)): dk {v["dk"]} ngspice {v["spice"]}')


def cpp_tests(td):
    if not shutil.which('g++'): print('NOT RUN (c)(e): no g++'); return
    import numpy as np, dk_engine as dk
    from gmk.dk.setup import dk_setup
    vc = lambda net, out, name, outn='OUT': gmk('dk', 'verify-cpp', net, '--dur', '0.01', '--models', 'm.lib', '--map', 'map.tsv', '--in', 'IN', '--out', outn, '--level', '18', '--bench-sec', '0.02',
                                                '--null-freqs', '5000', '--name', name, '--outdir', out, cwd=td)
    null = lambda r: float((re.search(r'null\s+(-?[\d.]+) dB', r.stdout) or [0, '99'])[1])
    r = vc('p.net', 'o1', 'g'); say(r.returncode == 0 and null(r) <= -120, f'(c) verify-cpp mono, pentode with GG at +18 dBu: null {null(r):.1f} dB', r.stdout + r.stderr)
    say(r.returncode == 0 and 'WARN tube' not in r.stdout, '(d) dk verify-cpp with GG prints no tube WARN')
    r = vc('two.net', 'o2', 'g', 'OUT2'); say(r.returncode == 0 and null(r) <= -120 and 'V1+V2 -> V1' in r.stdout, f'(c) verify-cpp two parallel pentodes (folded into one) + triode, all with GG: null {null(r):.1f} dB', r.stdout + r.stderr)

    # (e) the emitted numbers of a card without GG, and the old, shorter parameter list, all in one driver
    for card, mlib, want in (('PEN', 'bare.lib', '41.06,1.07,647.3,2469.0,216.3,12.15,0.0,1.5'), ('PENI', 'm.lib', '41.06,1.07,647.3,2469.0,216.3,12.15,2e-09,1.8')):
        open(os.path.join(td, 'e.net'), 'w').write(stage(card)); ns = card.lower()
        r = gmk('dk', 'emit', 'e.net', '--models', mlib, '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=', '--name', ns, '--outdir', 'o1', cwd=td)
        h = open(os.path.join(td, 'o1', f'{ns}_dk.h'), encoding='utf-8').read() if r.returncode == 0 else ''
        new = f'{{9,0,{{{want}' + ',0.0' * 9 + '},{},{}}'
        say(new in h, f'(e) card {card} without GG emits the device numbers of before', (re.findall(r'\{9,0,\{[^}]*\}', h) or [r.stdout + r.stderr])[0])
        open(os.path.join(td, 'o1', f'{ns}_old_dk.h'), 'w', encoding='utf-8').write(h.replace(new, f'{{9,0,{{{want}}},{{}},{{}}}}').replace(f'namespace {ns} {{', f'namespace {ns}_old {{'))
    open(os.path.join(td, 'd.cpp'), 'w').write(DRIVER); exe = os.path.join(td, 'd')
    c = subprocess.run(['g++', '-O2', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-I', os.path.join(td, 'o1'), os.path.join(td, 'd.cpp'), '-o', exe], capture_output=True, text=True)
    say(c.returncode == 0, '(c)(e) driver compiles with -Wall -Wextra -Werror, old-length header included', c.stderr)
    if c.returncode: return
    out = {}
    for w in ('st', 'pen', 'pen_old', 'peni', 'peni_old'):
        q = subprocess.run([exe, w], capture_output=True, timeout=120); out[w] = q.stdout if q.returncode == 0 else b''
    for ns in ('pen', 'peni'):
        say(len(out[ns]) == 4800 * 8 and out[ns] == out[ns + '_old'], f'(e) header with the old 8-number pentode list ({ns.upper()}): same samples bit for bit')
    # reference samples written by the kit before GG existed (PENI, 8 V 1 kHz at 192 kHz)
    got = np.frombuffer(out['peni'], '<f8')[[100, 1000, 2500, 4799]] if out['peni'] else np.zeros(4)
    say(bool(np.all(np.abs(got - REF) <= 1e-9 * np.abs(REF))), f'(e) card without GG: C++ samples as before the change {got.tolist()}')
    y = np.frombuffer(out['st'], '<f8')
    opt = {'--set': '', '--gnd': '0V', '--map': os.path.join(td, 'map.tsv'), '--board': None, '--close': '', '--models': os.path.join(td, 'm.lib'), '--in': 'IN', '--out': 'OUT', '--load': '', '--f': '1000', '--ppc': '192'}
    n = np.arange(4800); py = []
    for amp, f in ((8.0, 1000.0), (5.0, 700.0)):
        S = dk_setup(os.path.join(td, 'p.net'), opt); S['model'].set_fs(FS); py.append(S['model'].run(amp * np.sin(2 * math.pi * f * n / FS)))
    nl = [null_db(y[k * 4800:(k + 1) * 4800], py[k]) for k in (0, 1)] if len(y) == 9600 else [99.0, 99.0]
    say(max(nl) <= -120, f'(c) processStereo with GG: null L {nl[0]:.1f} dB, R {nl[1]:.1f} dB')


REF = [173.90308901280648, -43.501315591457086, 141.97558931855826, 116.83464257392421]

# Devices.eval (i, then the Jacobian row by row) of the engine before GG existed (c4ccaea), cards CORE and TCORE: (kind, ISG=2e-9 NG=1.8 on the card, v, i, J)
EVAL_REF = [
    ('PENTODE', False, (120.0, 90.0, -1.3),
     [0.0021205895347556772, 0.00035836430931873367, -1.3000000000000001e-12],
     [1.2049147171891857e-06, 5.6484812973462004e-05, 0.002165078841402311, 0.0, 1.0470475432610044e-05, 0.0004299176802029684, 0.0, 0.0, 1e-12]),
    ('PENTODE', False, (250.0, 140.0, 0.4),
     [0.009843313656922342, 0.0016944365042906322, 4e-13],
     [1.2540988578613876e-06, 6.73576259743366e-05, 0.0027556942724994583, 0.0, 1.1590593938366087e-05, 0.0004759097460493116, 0.0, 0.0, 1e-12]),
    ('PENTODE', False, (-3.0, 60.0, -0.02),
     [-3e-12, 0.0005988781493254397, -2e-14],
     [1e-12, 0.0, 0.0, 0.0, 1.0828195481439645e-05, 0.00044460566540791187, 0.0, 0.0, 1e-12]),
    ('PENTODE', True, (120.0, 90.0, -1.3),
     [0.0021205895347556772, 0.00035836430931873367, -2.0012999999985062e-09],
     [1.2049147171891857e-06, 5.6484812973462004e-05, 0.002165078841402311, 0.0, 1.0470475432610044e-05, 0.0004299176802029684, 0.0, 0.0, 1.0000000320853157e-12]),
    ('PENTODE', True, (250.0, 140.0, 0.4),
     [0.009843313656922342, 0.0016944365042906322, 1.0770950213100885e-05],
     [1.2540988578613876e-06, 6.73576259743366e-05, 0.0027556942724994583, 0.0, 1.1590593938366087e-05, 0.0004759097460493116, 0.0, 0.0, 0.0002313934408758438]),
    ('PENTODE', True, (-3.0, 60.0, -0.02),
     [-3e-12, 0.0005988781493254397, -6.984582906212385e-10],
     [1e-12, 0.0, 0.0, 0.0, 1.0828195481439645e-05, 0.00044460566540791187, 0.0, 0.0, 2.7957395079236462e-08]),
    ('V', False, (150.0, -1.3),
     [0.0007511397498855992, -1.3000000000000001e-12],
     [1.2201740676356296e-05, 0.0011591354568906754, 0.0, 1e-12]),
    ('V', False, (90.0, 0.4),
     [0.0017435742495767674, 4e-13],
     [2.7815033578623965e-05, 0.0011681636759077016, 0.0, 1e-12]),
    ('V', False, (-3.0, -0.02),
     [-3e-12, -2e-14],
     [1e-12, 0.0, 0.0, 1e-12]),
    ('V', True, (150.0, -1.3),
     [0.0007511397498855992, -2.0012999999985062e-09],
     [1.2201740676356296e-05, 0.0011591354568906754, 0.0, 1.0000000320853157e-12]),
    ('V', True, (90.0, 0.4),
     [0.0017435742495767674, 1.0770950213100885e-05],
     [2.7815033578623965e-05, 0.0011681636759077016, 0.0, 0.0002313934408758438]),
    ('V', True, (-3.0, -0.02),
     [-3e-12, -6.984582906212385e-10],
     [1e-12, 0.0, 0.0, 2.7957395079236462e-08]),
]


def exact_test(td):
    """bit-identical on Linux (CI and the machine that wrote the table); another math library may round exp/log/pow differently in the last place"""
    import numpy as np, dk_engine as dk
    tol = 0.0 if sys.platform.startswith('linux') else 1e-13; off = []
    for kind, isg, v, i, J in EVAL_REF:
        base, core = (dk.PENTODE_DEF, CORE) if kind == 'PENTODE' else (dk.TRIODE_DEF, TCORE)
        p = {**base, **{k: float(x) for k, x in (q.split('=') for q in core.split())}, **(dict(ISG=2e-9, NG=1.8) if isg else {})}
        a, b = dk.Devices([dict(kind=kind, k=0, p=p)]).eval(np.array(v))
        off += [(kind, isg, v, float(x), y) for x, y in zip([*a, *b.ravel()], i + J, strict=True) if abs(x - y) > tol * abs(y)]
    say(not off, f'(e) Devices.eval of bare and ISG cards, pentode and triode, {len(EVAL_REF)} points: every current and derivative ' + ('bit for bit' if tol == 0.0 else f'within {tol:g}') + ' as before GG', off[:3])


def deck_test(td):
    open(os.path.join(td, 'e.net'), 'w').write(stage('PENI'))
    r = gmk('spice', 'deck', 'e.net', '--models', 'm.lib', '--map', 'map.tsv', cwd=td)
    got = [l.strip() for l in r.stdout.splitlines() if re.match(r'\s*(BV1_|DV1_|\.MODEL V1_)', l)]
    want = ['BV1_P P K I={ (V(P,K) > 0 && V(B2,K) > 1e-6) ? (1/647.3)*pwr(max((V(B2,K)/216.3)*ln(1+exp(min(216.3*(1/41.06+V(G,K)/V(B2,K)),50))),0),1.07)*atan(V(P,K)/12.15) : 0 }',
            'BV1_G2 B2 K I={ (V(B2,K) > 0) ? pwr(max(V(B2,K)/41.06+V(G,K),0),1.07)/2469 : 0 }', '.MODEL V1_GMOD D (IS=2e-09 N=1.8)', 'DV1_G G K V1_GMOD']
    say(got == want, '(e) ngspice deck of a card without GG: same lines as before', got)


def warn_tests(td):
    warns = lambda r: [l for l in (r.stdout + r.stderr).splitlines() if 'WARN tube grid bias' in l]
    vg = lambda r: float((re.search(r'^v\(g\) = (\S+)', r.stdout, re.M) or [0, 'nan'])[1])
    c = ('--map', 'map.tsv', '--models', 'w.lib')
    for typ, net in (('PENTODE', LEAK_P), ('TRIODE', LEAK_T)):
        k = typ[0]; res = {}
        for card in ('U1', 'N100', 'N5', 'GG', 'BOTH', 'NONE'):
            open(os.path.join(td, f'{k}_{card}.net'), 'w').write(net.format(f'{k}{card}')); res[card] = gmk('dk', 'op', f'{k}_{card}.net', *c, '--print', 'G,K', cwd=td)
        w = warns(res['U1']); v = vg(res['U1']); m = re.search(r'V1 .*?([+-][\d.]+) V', w[0]) if w else None
        say(len(w) == 1 and 0.9 < v < 1.05 and m and abs(float(m[1]) - v) < 0.01 and f'{k}U1' in w[0] and 'ISG=1e-06' in w[0] and 'GG/XI/CG' in w[0] and 'smaller ISG' in w[0] and res['U1'].returncode == 0,
            f'(d) {typ} ISG=1e-6 on 1M: v(g) {v:+.3f} V, one WARN with tube, error and card parameter, rc 0', w or res['U1'].stdout + res['U1'].stderr)
        w = warns(res['N100']); v = vg(res['N100']); say(len(w) == 1 and 0.09 < v < 0.105, f'(d) {typ} ISG=1e-7: v(g) {v:+.4f} V, still about 1 V per uA, WARN', w)
        say(not warns(res['N5']) and 0.004 < vg(res['N5']) < 0.006, f'(d) {typ} ISG=5e-9: {vg(res["N5"]) * 1e3:.1f} mV, under the 10 mV limit, no WARN')
        for card in ('GG', 'BOTH', 'NONE'):
            say(not warns(res[card]) and abs(vg(res[card])) < 0.010 and res[card].returncode == 0, f'(d) {typ} card {card}: v(g) {vg(res[card]) * 1e3:+.4f} mV, no WARN', res[card].stdout + res[card].stderr)
    open(os.path.join(td, 'sh.net'), 'w').write(SHARED)
    w = warns(gmk('dk', 'op', 'sh.net', *c, cwd=td)); m = re.findall(r'(V\d) .*?([+-][\d.]+) V', w[0]) if w else []
    say(len(w) == 1 and [x[0] for x in m] == ['V1', 'V2'] and all(1.8 < float(x[1]) < 2.05 for x in m),
        '(d) two grids on one 1M leak: each named with the 2 V they make together; the tube wired to their plate is not blamed', w)
    four = {}
    for card in ('TU1', 'TN5', 'TNONE'):
        open(os.path.join(td, 'four.net'), 'w').write(FOUR.format(card)); r = gmk('dk', 'op', 'four.net', *c, '--print', 'G1,G4', cwd=td); w = warns(r)
        four[card] = ([float(x) for x in re.findall(r'^v\(g\d\) = (\S+)', r.stdout, re.M)], re.findall(r'(V\d) .*?([+-][\d.]+) V', w[0]) if w else [])
    for card, lo, hi in (('TU1', 4.5, 4.7), ('TN5', 0.022, 0.024)):
        true = [a - b for a, b in zip(four[card][0], four['TNONE'][0])]; m = four[card][1]
        say(len(true) == 2 and all(lo < x < hi for x in true) and [x[0] for x in m] == ['V1', 'V2', 'V3', 'V4'] and all(abs(float(x[1]) - true[0]) < 0.002 for x in m),
            f'(d) four grids, 1M each into a common 900k, card {card}: false bias {true[0] if true else 0:+.3f} V, the WARN names all four with it', m)
    say(not four['TNONE'][1], '(d) the same four tubes without ISG: no WARN', four)
    # card T here has a lower KP than TCORE, so the feedback stage idles in its linear range
    open(os.path.join(td, 'x.lib'), 'w').write(lib(**{n: f'TRIODE MU=100 EX=1.4 KG1=1060 KP=600 KVB=300{x}' for n, x in (('X6', ' ISG=1e-6 NG=1.5'), ('X9', ' ISG=1e-9 NG=1.5'), ('X0', ''))}))
    for t, net, a, b, off, nodes, want in (            # off: V1, V2/V3 with the grid current of the named tubes taken out
            ('plate-to-grid feedback: the follower on the plate moves it 7 mV itself and is not blamed for the rest', FEEDBACK, 'X6', 'X6', ('X0', 'X6'), 'G,P', {'V1': 'g'}),
            ('leaks of 21k and 10M with 20k in common: both named with their full shift', UNEQUAL.replace('{rx}', '20k').replace('{r1}', '1k').replace('{r2}', '10M'), 'X6', 'X6', ('X0', 'X0'), 'G1,G2', {'V1': 'g1', 'V2': 'g2'}),
            ('a 1 nA tube moved by a 1 uA neighbour through a common 40k: named too', UNEQUAL.replace('{rx}', '40k').replace('{r1}', '1M').replace('{r2}', '1M'), 'X9', 'X6', ('X0', 'X0'), 'G1,G2', {'V1': 'g1', 'V2': 'g2'})):
        v = []
        for ca, cb in ((a, b), off):
            open(os.path.join(td, 'x.net'), 'w').write(net.replace('{0}', ca).replace('{1}', cb)); r = gmk('dk', 'op', 'x.net', '--map', 'map.tsv', '--models', 'x.lib', '--print', nodes, cwd=td)
            v.append({k: float(x) for k, x in re.findall(r'^v\((\w+)\) = (\S+)', r.stdout, re.M)}); w = warns(r) if ca != 'X0' else w
        true = {t_: v[0].get(n, 9.0) - v[1].get(n, 0.0) for t_, n in want.items()}; m = {k: float(x) for k, x in re.findall(r'(V\d) .*?([+-][\d.]+) V', w[0])} if w else {}
        say(m.keys() == true.keys() and all(abs(m[k] - true[k]) < 0.002 for k in true), f'(d) {t}: ' + ', '.join(f'{k} {x:+.3f} V' for k, x in true.items()), m)
    io = ('--in', 'IN', '--out', 'OUT')
    r = gmk('dk', 'thd', 'P_U1.net', *c, *io, '--per', '20', '--ppc', '64', cwd=td); g = gmk('dk', 'thd', 'P_GG.net', *c, *io, '--per', '20', '--ppc', '64', cwd=td)
    say(len(warns(r)) == 1 and warns(r)[0].startswith('# ') and r.returncode == g.returncode == 0 and not warns(g), '(d) dk thd: one WARN comment line, rc 0; none with GG', r.stdout + r.stderr)
    r = gmk('dk', 'thd', 'P_U1.net', *c, *io, '--per', '20', '--ppc', '64', '--linearize', 'V1', cwd=td)
    say(len(warns(r)) == 1, '(d) dk thd --linearize V1: the false bias is baked into the linear model, still one WARN', r.stdout + r.stderr)
    if shutil.which('g++'):
        r = gmk('dk', 'verify-cpp', 'P_U1.net', *c, *io, '--dur', '0.005', '--bench-sec', '0.02', '--null-freqs', '5000', '--config', 'A=;B=', cwd=td)
        say(len(warns(r)) == 1 and r.returncode == 0, '(d) dk verify-cpp, two configs: one WARN line, rc 0', r.stdout + r.stderr)
        hdr = os.path.join(td, 'again', 'again_dk.h'); two = []
        for _ in (1, 2):
            r = gmk('dk', 'verify-cpp', 'P_U1.net', *c, *io, '--dur', '0.005', '--bench-sec', '0.02', '--null-freqs', '5000', '--name', 'again', '--outdir', 'again', cwd=td)
            two.append((len(warns(r)), r.returncode, os.stat(hdr).st_mtime_ns if os.path.isfile(hdr) else None))
        say(two[0][2] is not None and two[0] == two[1] and two[1][:2] == (1, 0), '(d) dk verify-cpp run again on the header it left in --outdir (not emitted a second time): still one WARN line, rc 0', f'{two}\n{r.stdout + r.stderr}')
    two = LEAK_P.format('PU1').replace('RL R 1M', 'RL R 100k') + 'RC1 R 10k 1=OUT 2=X\nRX R 100k 1=X 2=0V\nCX C 1n 1=X 2=0V\n'
    open(os.path.join(td, 'part.net'), 'w').write(two)
    r = gmk('dk', 'partition', 'part.net', *c, '--in', 'IN', '--out', 'X', '--cut', 'OUT', '--config', 'A=;B=', '--cut-check', 'warn', '--outdir', 'part', cwd=td)
    say(len(warns(r)) == 1 and r.returncode == 0, '(d) dk partition: one WARN line, rc 0', r.stdout + r.stderr)
    for tag, ex in (('bridge', ()), ('bridge --cut', ('--cut', 'OUT', '--cut-check', 'warn'))):
        dsp = os.path.join(td, 'dsp_' + str(len(ex))); shutil.copytree(BASE, dsp)
        r = gmk('dk', 'bridge', 'part.net', *c, '--in', 'IN', '--out', 'X', '--config', 'A=;B=', '--outdir', dsp, '--name', 'g', *ex, cwd=td)
        say(len(warns(r)) == 1 and r.returncode == 0, f'(d) dk {tag}: one WARN line, rc 0', r.stdout + r.stderr)


def main():
    with tempfile.TemporaryDirectory(prefix='gmk_tgc_') as td:
        files = {'m.lib': lib(PENG=f'PENTODE {CORE} {GRID}', PENI=f'PENTODE {CORE} ISG=2e-9 NG=1.8', TRIG=f'TRIODE {TCORE} {GRID}'),
                 'bare.lib': lib(PENG=f'PENTODE {CORE}', PEN=f'PENTODE {CORE}'), 'map.tsv': MAP, 'p.net': stage('PENG'), 'two.net': TWO_TRI,
                 'starve.net': '.section MAIN 1\nRIN R 1 1=VG 2=G\nV1 PENTODE PENG P=P G2=B2 G=G K=0V\nRP R 100 1=VCC 2=P\nR2 R 1 1=VS 2=B2\n',
                 'starve.tsv': MAP + 'VG\t-\tt\tt\t5\nVS\t-\tt\tt\t20\n',
                 'w.lib': lib(T=f'TRIODE {TCORE} ISG=1e-6 NG=1.5', **{f'{k}{n}': f'{t} {c}{x}' for k, t, c in (('P', 'PENTODE', CORE), ('T', 'TRIODE', TCORE))
                              for n, x in (('U1', ' ISG=1e-6 NG=1.5'), ('N100', ' ISG=1e-7 NG=1.5'), ('N5', ' ISG=5e-9 NG=1.5'), ('GG', ' ' + GRID), ('BOTH', ' ISG=1e-6 NG=1.5 ' + GRID), ('NONE', ''))})}
        for f, t in files.items(): open(os.path.join(td, f), 'w', encoding='utf-8').write(t)
        for fn in (engine_tests, exact_test, deck_test, spice_tests, cpp_tests, warn_tests):
            try: fn(td)
            except Exception as e: say(False, f'{fn.__name__} stopped: {type(e).__name__}: {e}')
    print('=>', 'FAIL' if bad else 'PASS', f'test_tube_grid_current ({bad} failure(s))')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
