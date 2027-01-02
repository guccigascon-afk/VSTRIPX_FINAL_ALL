#!/usr/bin/env python3
"""12AT7 / ECC81 card vs two makers' sheets (row 7, G7). Philips ECC81, January 1969, p.2: four printed points (Va, Vg, Ia, S, mu, Ri). RCA 12AT7, 1 March 1954, p.2: two cathode-bias points
(plate supply 100 V / 270 ohm and 250 V / 200 ohm: Ia, gm, rp), never fitted. The sheets print no tolerance, so the limits are the spread of the makers' own data, recomputed below where the data is here:
  Ia  10 %   the two Philips graphs (p.3 and p.4) at 100 V/-1 V: 2.83 and 3.11 mA (printed 3.0)
  gm  7 %    at 100 V, about -1 V: RCA 4000 umho, Philips 3.75 mA/V
  Ri  10 %   same point: RCA 15 k, Philips 16.5 k
  mu  9 %    Philips graphs at 250 V/-2 V (slope of p.3 times Ri of p.4) 65, printed 60
The previous card (one point, 250 V/-2 V) read 1.92 mA at 100 V/-1 V, -36 %: it is the negative control."""
import csv, math, os, re, statistics, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(KIT, 'tools'))
FIT = os.path.join(KIT, 'tools', 'fit_curve.py'); LIB = os.path.join(KIT, 'models', 'audio_std.lib'); CUR = os.path.join(KIT, 'models', 'curves')
PHILIPS = {(100, -1): (3.0e-3, 3.75e-3, 62, 16.5e3), (170, -1): (8.5e-3, 5.9e-3, 66, 11e3), (200, -1): (11.5e-3, 6.7e-3, 70, 10.5e3), (250, -2): (10e-3, 5.5e-3, 60, 11e3)}
RCA = {(100, 270): (3.7e-3, 4.0e-3, 60, 15e3), (250, 200): (10e-3, 5.5e-3, 60, 10.9e3)}
TOL = (10.0, 7.0, 9.0, 10.0); OLD = dict(MU=60, EX=1.5, KG1=718.886, KP=211.35, KVB=300)


def koren(p):
    def ia(vg, va):
        a = p['KP'] * (1 / p['MU'] + vg / math.sqrt(p['KVB'] + va * va)); s = a if a > 50 else math.log1p(math.exp(a))
        return 2 * (va / p['KP'] * s) ** p['EX'] / p['KG1']
    return ia


def four(ia, vg, va, h=1e-3):
    gm = (ia(vg + h, va) - ia(vg - h, va)) / 2 / h; gp = (ia(vg, va + h) - ia(vg, va - h)) / 2 / h
    return ia(vg, va), gm, gm / gp, 1 / gp


def errors(p):
    """[(point, name, % off, inside)] at the six printed points"""
    ia = koren(p); out = []
    for (va, x), want in [*PHILIPS.items(), *RCA.items()]:
        vg, v, tag = x, va, f'Philips {va} V {x} V'
        if x > 0:                                                         # RCA: supply and cathode resistor -> bias
            lo, hi = 0.0, 0.05
            for _ in range(60):
                m = (lo + hi) / 2; lo, hi = (m, hi) if ia(-m * x, va - m * x) > m else (lo, m)
            vg, v, tag = -lo * x, va - lo * x, f'RCA {va} V, Rk {x}'
        out += [(tag, n, (g / w - 1) * 100, abs(g / w - 1) * 100 <= t) for n, g, w, t in zip(('Ia', 'gm', 'mu', 'Ri'), four(ia, vg, v), want, TOL)]
    return out


def rows(name):
    with open(os.path.join(CUR, name), encoding='utf-8') as _f:
        return [tuple(map(float, l)) for l in csv.reader(x for x in _f if x[:1].isdigit() or x[:1] == '-')]


def main():
    import dk_engine as dk
    bad = 0
    def say(ok, t):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {t}"); bad += not ok
    cards = dk.parse_models(LIB); p = dict(dk.TRIODE_DEF); p.update(cards['12AT7'][1])
    for tag, n, e, ok in errors(p): say(ok, f'{tag} {n}: {e:+.1f} % (limit {TOL[("Ia", "gm", "mu", "Ri").index(n)]:g} %)')
    say(cards['ECC81'][1] == cards['12AT7'][1], 'ECC81 = 12AT7')
    say(sum(not ok for *_, ok in errors(OLD)) >= 6, 'control: the previous card is outside the same limits')
    if not os.path.isfile(os.path.join(CUR, '12AT7_ia_va.csv')): say(False, 'models/curves/12AT7_ia_va.csv (evidence of the fit) is missing'); sys.exit(1)
    a = {(r[0], r[1]): r[2] for r in rows('12AT7_ia_va.csv')}; b = {(r[0], r[1]): r[2] for r in rows('12AT7_ia_vg.csv')}
    s = abs(a[-1.0, 100.0] / b[-1.0, 100.0] - 1) * 100; say(8 < s < 11, f'spread of the two Philips graphs at 100 V/-1 V: {s:.1f} % (limit of Ia: {TOL[0]:g} %)')
    ia = koren(p); e = [abs(ia(vg, va) / i - 1) * 100 for (vg, va), i in b.items() if i >= 1e-3]
    say(statistics.median(e) < 5, f'transfer curves of p.3 (not fitted), Ia >= 1 mA, {len(e)} points: median {statistics.median(e):.1f} %, max {max(e):.1f} %')
    r = subprocess.run([sys.executable, '-I', FIT, 'triode', os.path.join(CUR, '12AT7_ia_va.csv'), '--name', '12AT7', '--src', 'ds_philips_ecc81', '--fit-va', '50,300', '--fit-ia', '5e-4,15e-3'],
                       capture_output=True, text=True, encoding='utf-8')
    f = {k: float(v) for k, v in re.findall(r'\b(MU|EX|KG1|KP|KVB)=([-\d.e+]+)', r.stdout)}
    say(r.returncode == 0 and len(f) == 5 and all(abs(f[k] / p[k] - 1) < 5e-3 for k in f) and 'at bound' not in r.stdout, f'card = fit of the committed curve: {f} {r.stderr[-200:]}')
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
