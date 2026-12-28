#!/usr/bin/env python3
"""MU524 H3: is the null one mechanism or two? No free parameter, nothing is fitted. Usage: h3_two_terms.py <newgreenmu_R0.wav_ch1_REPORT.txt> [...]
(the reports live in the donor zip VDLMU524_Hardware_1_2_1_Source.zip of the gears repo; they are not copied here).
Tube term T(level): |H3| read at 5 kHz, phase 0 (the phase the 1 kHz column shows at the top). Iron term B(f): the complex H3 read at the LOWEST level of that frequency, kept constant in dBc.
Prediction at 30, 100, 1000 Hz = T + B, against the measured column. Slopes of H3 below the null say what B can not be."""
import cmath, math, re, sys


def read(fn):
    out = {}
    for l in open(fn, encoding='utf-8'):
        p = [x.strip() for x in l.split('|')]
        if len(p) < 10 or not re.fullmatch(r'[\d.]+', p[0]) or not p[1].isdigit(): continue
        m = re.fullmatch(r'(-?[\d.]+)(\??)@(-?[\d.]*)', (p[6].split(',') + ['', ''])[1])
        if m: out.setdefault(float(p[0]), []).append((float(p[2]), float(p[3]), float(p[5]), float(m[1]), float(m[3]) if m[3] not in ('', '-') else None))
    return out


def slope(pts):
    mx = sum(p[0] for p in pts) / len(pts); my = sum(p[1] for p in pts) / len(pts); return sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x, _ in pts)


for fn in sys.argv[1:]:
    d = read(fn); tube = {x[0]: 10 ** (x[3] / 20) for x in d[5000.0]}; print('==', fn.split('/')[-1])
    for f in (30.0, 100.0, 1000.0):
        rows = [x for x in d[f] if x[4] is not None]; low = min(rows); B = cmath.rect(10 ** (low[3] / 20), math.radians(low[4])); err = []
        for x in rows:
            if x[0] in tube: err.append((x[0], x[3], 20 * math.log10(abs(tube[x[0]] + B)), x[2]))
        nm = min(d[f], key=lambda x: x[3] if x[0] < -3 else 0); np_ = min(((lv, 20 * math.log10(abs(t + B))) for lv, t in tube.items()), key=lambda x: x[1])
        quiet = [(x[0], x[3]) for x in d[f] if x[0] <= -20]; out = [(x[1], x[3]) for x in d[f] if x[0] <= -20]; e = [abs(a - b) for _, a, b, _ in err]
        print(f'{f:6.0f} Hz: B = {low[3]:.1f} dBc @ {low[4]:.0f} deg read at {low[0]:.1f} dBFS (GR {low[2]:.1f} dB) | null: measured {nm[3]:.1f} dBc at {nm[0]:.1f} dBFS, predicted {np_[1]:.1f} at {np_[0]:.1f} | '
              f'|error| median {sorted(e)[len(e) // 2]:.1f} dB, max {max(e):.1f} | below -20 dBFS H3 moves {slope(quiet):+.2f} dB/dB of input, {slope(out):+.2f} dB/dB of output')
