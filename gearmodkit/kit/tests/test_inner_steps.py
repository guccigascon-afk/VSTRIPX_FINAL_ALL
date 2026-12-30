#!/usr/bin/env python3
"""Usage: test_inner_steps.py <gmk.py>. gmkdk::InnerSteps (templates/dk_rt/04b_inner_steps.h): hard clipping without audible aliasing at 2x-4x.
OFF (steps 0, the default) = Model bit for bit, mono and stereo. ON: worst NMR <= 0 dB where the plain solve is above it, a 1e-9 input change stays under -120 dB
where the plain solve turns chaotic (transistor stage at 2x), 20 kHz within 0.1 dB, the latency it reports, both channels of a pair = two mono, a NaN is survived,
silence = the DC output. The plain solve is the negative control in every row: if it passes, the row proves nothing and FAILS. Reference: plain solve at 64x.
Known limit, not hidden: the two-clipper chain is tested at 3 V; at 12 V it stays above 0 dB with 3 steps, and so does the plain solve at 32x (evidence/n7_clip_20261225/irk/chain.log)."""
import os, subprocess, sys, tempfile
import numpy as np
from scipy.signal import resample_poly
G = os.path.abspath(sys.argv[1]); sys.path.insert(0, os.path.dirname(G)); KIT = os.path.dirname(os.path.dirname(G)); fails = []
from gmk.ospick import MUSIC, nmr, wave
def chk(n, ok):
    print(('PASS ' if ok else 'FAIL ') + n, flush=True)
    if not ok: fails.append(n)
def done(): print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
t = tempfile.mkdtemp(prefix='gmk_inner_'); H = '* gmk: UNVERIFIED src=synthetic range="t"\n'
with open(t + '/s.lib', 'w') as f:
    f.write(H + '.MODEL QS npn (IS=1.6e-14 BF=400 BR=8 NF=1 NR=1 VAF=70 RB=300 RC=0.5 RE=0.6 VBBE=8 NBBE=1 IBBE=1e-05)\n' + H +
        '.MODEL QP npn (IS=1.2e-11 BF=200 NF=1 VAF=100 RB=0.06 RE=0.05 VBBE=6 NBBE=1 IBBE=1e-05)\n' + H + '.MODEL FASTAMP OPAMP (A0=1e5 GBW=10e6 VHR=2.0 SR=13e6)\n' + H +
        '.MODEL VTL5C3 OPTO (IS_LED=1e-12 N_LED=2.0 R_LED=100 I_REF=0.01 R_DARK=1e6 R_ON=200 GAMMA=1.0 TAU_A=0.005 TAU_R=0.050)\n')
with open(t + '/m.tsv', 'w') as f:
    f.write(''.join(f'{k}\t-\tfixture\tset\t{v}\n' for k, v in (('VPM', 24), ('T2_LM', .65), ('T2_K', .9996), ('T2_DCR_P', 16), ('T2_DCR_S', 43), ('T2_SAT', .03), ('V+', 15), ('V-', -15))))
NET = {'opclip': 'R1 R 1k 1=IN 2=N1\nU1 FASTAMP FASTAMP 2=N1 3=0V 4=V- 6=A 7=V+\nR2 R 4k7 1=N1 2=A\nR3 R 1k 1=A 2=OUT\nC3 C 1n 1=OUT 2=0V\nRL R 10k 1=OUT 2=0V\n',
       'opto': 'R_S R 1k 1=IN 2=LED\nR_B R 10k 1=IN 2=OUT\nU1 OPTO VTL5C3 CP=LED CN=0V A=OUT B=0V\nC1 C 10n 1=OUT 2=0V\nR_L R 100k 1=OUT 2=0V\n',
       'chaos': 'C24 C 10u 1=IN 2=N1\nR40 R 2k2 1=N1 2=B4\nRB1 R 47k 1=B4 2=P2W\nC25 C 220p 1=B4 2=C4\nC26 C 4n7 1=B4 2=FB\nR42 R 68k 1=VPM 2=C4\nQ4 NPN QS C=C4 B=B4 E=FB\nR43 R 1k2 1=FB 2=0V\n'
                'C27 C 100u 1=COL 2=N27\nR44 R 3k9 1=N27 2=FB\nQ5 NPN QS C=COL B=C4 E=E5\nR45 R 15k 1=E5 2=0V\nQ6 NPN QP C=COL B=E5 E=E6\nR47 R 47 1=E6 2=0V\nC29 C 330u 1=VPM 2=E6\nRP1 R 4k4 1=E6 2=P2W\n'
                'RP2 R 2k1 1=P2W 2=0V\nT2 XFMR 1:1.7 P1_TOP=COL P1_BOTTOM=VPM S1_TOP=OUT S1_BOTTOM=0V\nC9 C 10n 1=OUT 2=Z\nR25 R 1k5 1=Z 2=0V\nR26 R 820 1=OUT 2=0V\n'}
for n, b in NET.items():
    with open(f'{t}/{n}.net', 'w') as f:
        f.write('.section MAIN 1\n' + b)
    r = subprocess.run([sys.executable, '-I', G, 'dk', 'emit', f'{n}.net', '--map', 'm.tsv', '--models', 's.lib', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--config', 'MAIN=', '--name', n, '--outdir', '.'], capture_output=True, text=True, cwd=t)
    if r.returncode: chk(f'dk emit {n}: {(r.stdout + r.stderr)[-300:]}', False); done()
with open(t + '/r.cpp', 'w') as f:
    f.write(r'''
#include "opclip_dk.h"
#include "chaos_dk.h"
#include "opto_dk.h"
#include <cstdio>
#include <cstdlib>
#include <string>
#include <type_traits>
static_assert(!std::is_copy_constructible<gmkdk::InnerSteps>::value &&
              !std::is_copy_assignable<gmkdk::InnerSteps>::value &&
              !std::is_move_constructible<gmkdk::InnerSteps>::value &&
              !std::is_move_assignable<gmkdk::InnerSteps>::value,
              "InnerSteps holds raw Model* pointers in leaf; must be non-copyable and non-movable");
using V = std::vector<double>;                                                       // r <circuit> <rate> <steps | -1 = Model> <mono|stereo> in out ; stereo: R gets the input at half level
template <class T> int go(T& a, T& b, bool st, const V& x, V& y) {
    if (st) for (size_t i = 0; i < x.size(); ++i) a.processStereo(b, x[i], .5 * x[i], y[2 * i], y[2 * i + 1]); else for (size_t i = 0; i < x.size(); ++i) y[i] = a.process(x[i]);
    return 0; }
int main(int, char** v) {
    const std::string n = v[1]; gmkdk::Config two = *opclip::configs[0]; two.stages = {*opclip::configs[0], *opclip::configs[0]};       // chain = the clipper twice, as dk partition writes it
    const gmkdk::Config& c = n == "chain" ? two : n == "opclip" ? *opclip::configs[0] : n == "opto" ? *opto::configs[0] : *chaos::configs[0];
    const double fs = std::atof(v[2]); const int steps = std::atoi(v[3]); const bool st = v[4][0] == 's';
    std::FILE* f = std::fopen(v[5], "rb"); std::fseek(f, 0, SEEK_END); const size_t N = size_t(std::ftell(f)) / 8; std::rewind(f); V x(N), y(st ? 2 * N : N); if (std::fread(x.data(), 8, N, f) != N) return 2; std::fclose(f);
    long bad; int lat = 0; double dc;
    if (steps < 0) { gmkdk::Model a, b; a.prepare(c, fs, nullptr); b.prepare(c, fs, nullptr); go(a, b, st, x, y); bad = a.fails; gmkdk::Model z; z.prepare(c, fs, nullptr); dc = z.process(0.0); }
    else { gmkdk::InnerSteps a, b; if (steps > 0) a.steps = b.steps = steps; a.prepare(c, fs, nullptr); b.prepare(c, fs, nullptr); go(a, b, st, x, y); bad = a.model.fails; lat = a.latency();
           a.resetStatesToDC(); dc = 0; for (int i = 0; i < 50; ++i) dc = a.process(0.0); }
    f = std::fopen(v[6], "wb"); std::fwrite(y.data(), 8, y.size(), f); std::fclose(f); std::printf("%ld %d %.12g\n", bad, lat, dc); }
    ''')
r = subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', '-DGMK_TK_OFF', '-I' + KIT + '/templates', '-I' + t, t + '/r.cpp', '-o', t + '/r'], capture_output=True, text=True)
chk('gmkdk::InnerSteps compiles with -Wall -Wextra -Werror' + ('' if r.returncode == 0 else ': ' + next((l for l in r.stderr.splitlines() if 'error' in l), '')[-200:]), r.returncode == 0)
if r.returncode: done()
def run(c, fs, steps, x, mode='mono'):
    np.asarray(x, float).tofile(t + '/i'); q = subprocess.run([t + '/r', c, repr(float(fs)), str(steps), mode, t + '/i', t + '/o'], capture_output=True, text=True); assert q.returncode == 0, q.stderr
    a = q.stdout.split(); y = np.fromfile(t + '/o'); return (y.reshape(-1, 2) if mode == 'stereo' else y), int(a[0]), int(a[1]), float(a[2])
FS = 48000; N = 28800; W = slice(4800, 26400)
for c, k, A in (('opclip', 4, 12.), ('chaos', 4, 8.), ('chain', 4, 12.)):
    x = A * wave(MUSIC[4], FS * k, N)[:6000]
    for m in ('mono', 'stereo'): chk(f'{c}: steps 0 (default) = Model, bit for bit, {m}', run(c, FS * k, 0, x, m)[0].tobytes() == run(c, FS * k, -1, x, m)[0].tobytes())
# aliasing (chain: two stages): the plain solve must be red, three inner steps green
for c, k, inner, A, s in (('opclip', 4, 3, 12., 4), ('opclip', 4, 3, 12., 2), ('opclip', 2, 5, 12., 4), ('chaos', 4, 3, 8., 4), ('chain', 4, 3, 3., 4)):
    ref = resample_poly(run(c, FS * 64, -1, A * wave(MUSIC[s], FS * 64, N))[0], 1, 64); L = 0; v = {}
    for st in (-1, inner):
        y, bad, L, _ = run(c, FS * k, st, A * wave(MUSIC[s], FS * k, N)); y = np.concatenate([y[L:], np.zeros(L)]); v[st] = nmr(ref[W], resample_poly(y, 1, k)[W] - ref[W], FS, music=True)[0]
    chk(f'{c} {k}x "{MUSIC[s][:15]}": NMR {v[inner]:+.1f} dB <= 0 with {inner} inner steps, plain {v[-1]:+.1f} (must be > 0), failed solves {bad}', v[inner] <= 0 < v[-1] and bad == 0)
# chaos: 15 kHz at full level, input changed by 1e-9
x = 8. * np.sin(2 * np.pi * 15000 * np.arange(96000) / 96000); d = {}
for st in (-1, 5):
    a, b = (run('chaos', 96000, st, z)[0][48000:] for z in (x, x * (1 + 1e-9))); d[st] = 10 * np.log10(np.sum((a - b) ** 2) / np.sum(a ** 2) + 1e-40)
chk(f'chaos 2x: null of a 1e-9 input change {d[5]:.0f} dB <= -120 with 5 inner steps, plain {d[-1]:.0f} (must be > -120)', d[5] <= -120 < d[-1])
# small-signal 20 kHz: level and phase after the reported latency, against 64x
def tone(y, fs): n = len(y) // 2; i = np.arange(n, 2 * n); return 2 * np.mean(y[n:] * np.exp(-2j * np.pi * 20000 * i / fs))
def sine(fs): return .01 * np.sin(2 * np.pi * 20000 * np.arange(fs // 10) / fs)
r0 = tone(run('opclip', FS * 64, -1, sine(FS * 64))[0], FS * 64)
for k, st in ((4, 3), (4, 1), (2, 5)):
    y, _, L, _ = run('opclip', FS * k, st, sine(FS * k)); h = tone(y, FS * k) * np.exp(2j * np.pi * 20000 * L / (FS * k)) / r0
    chk(f'20 kHz at {k}x, {st} inner steps: {20 * np.log10(abs(h)):+.4f} dB, {np.degrees(np.angle(h)):+.3f} deg after {L} samples (limits 0.1 dB, 1 deg)', abs(20 * np.log10(abs(h))) <= .1 and abs(np.degrees(np.angle(h))) <= 1)
x = 8. * wave(MUSIC[4], FS * 4, N)[:6000]; y2 = run('chaos', FS * 4, 3, x, 'stereo')[0]; e = max(abs(y2[:, 0] - run('chaos', FS * 4, 3, x)[0]).max(), abs(y2[:, 1] - run('chaos', FS * 4, 3, .5 * x)[0]).max())
chk(f'stereo pair = two mono: largest difference {e:.1e} V <= 1e-7', e <= 1e-7)
for c in ('opclip', 'chaos'):
    dc = [run(c, FS * 4, st, np.zeros(8))[3] for st in (-1, 3)]; chk(f'{c}: silence after a reset = the DC output {dc[1]:.9g}, plain {dc[0]:.9g}', abs(dc[1] - dc[0]) < 1e-6)
    good = 8. * np.sin(2 * np.pi * 1000 * np.arange(192000) / 192000); z = good.copy(); z[9000] = np.nan; a, bad = run(c, FS * 4, 3, z)[:2]; b = run(c, FS * 4, 3, good)[0]
    chk(f'{c}: one NaN: output finite, {bad} failed solves > 0, back within {abs(a[-9600:] - b[-9600:]).max():.1e} V <= 1e-3 after 1 s', np.isfinite(a).all() and bad > 0 and abs(a[-9600:] - b[-9600:]).max() <= 1e-3)
# a device with its own clock (opto cell, 5 ms / 50 ms) keeps its time constants
x = np.concatenate([np.full(9600, 8.), np.full(19200, .5)]); y, _, L, _ = run('opto', FS * 4, 3, x); p = run('opto', FS * 4, -1, x)[0]; y = y[L:]; p = p[:len(y)]; e = abs(y - p)[600:9000].max(), abs(y - p)[10200:].max()
chk(f'opto attack and release: {e[0]:.2e} / {e[1]:.2e} V off the plain solve, <= 0.5 % of its {np.ptp(p[600:]):.3g} V range', max(e) <= .005 * np.ptp(p[600:]))
done()
