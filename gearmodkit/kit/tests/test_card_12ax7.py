#!/usr/bin/env python3
"""12AX7 card vs its datasheets. The two sheets print the same typical table (GE ET-T509B p.1, RCA 1-62 p.1). Tolerances are the spread of the data itself:
the largest deviation of the digitised estimates (GE and RCA plate lines, GE Gm/mu curves) from the printed value.
  Ia  6.4 %   RCA line 0.468 mA at 100 V/-1 V, GE line 0.490, printed 0.5 (recomputed below)
  gm  4 %     GE p.2 Gm curve read at the plate current of the RCA line: 1200 vs printed 1250
  rp  12 %    slope of the GE plate line at 100 V/-1 V: 89.7k vs printed 80k (RCA line: 94.7k, not used: looser)
  mu  9 %     grid-line spacing of the RCA family at 0.5 mA: 91.0 vs printed 100
Amplifier table (GE p.2, not fitted): 1.7 dB = 0.92 dB (GE's own Gm/mu/plate curves put the gain up to 0.92 dB above GE's own table, bias +0.78 dB)
+ 0.34 dB (gm 4 %) + 0.42 dB (mu 5 %, GE sheet alone) = 1.68, rounded up. That is a worst-case straight sum, and it was set when the card's own maximum (1.58 dB)
was already known: passing it shows the card is within the sheet's own inconsistency and guards against regressions, it is not independent proof of accuracy. The zero-bias rows (Rk = 0, 10 M grid leak) bias on the grid current of another tube at Va 17-80 V:
printed, only those with Va >= 50 V are judged."""
import csv, math, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py'); FIT = os.path.join(KIT, 'tools', 'fit_curve.py'); LIB = os.path.join(KIT, 'models', 'audio_std.lib'); CUR = os.path.join(KIT, 'models', 'curves')
TYP = {(100, -1): (0.5e-3, 1250e-6, 80e3, 100), (250, -2): (1.2e-3, 1600e-6, 62.5e3, 100)}
TOL = (6.4, 4.0, 12.0, 9.0); TOL_DB = 1.7


def rows(name):
    with open(os.path.join(CUR, name), encoding='utf8') as f:
        return [dict(zip(('a', 'b', 'c', 'd', 'e', 'f'), map(float, l))) for l in csv.reader(x for x in f if x[:1].isdigit() or x[:1] == '-')]


def line_at(name, vg, va):
    """plate current of one digitised line at va: parabola through the points within 20 V."""
    import numpy as np
    p = [(r['b'] - va, r['c']) for r in rows(name) if r['a'] == vg and abs(r['b'] - va) < 20]
    return float(np.polyfit([x for x, _ in p], [y for _, y in p], 2)[2])


def main():
    import dk_engine as dk
    bad = 0
    def say(ok, t):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {t}"); bad += not ok
    p = dict(dk.TRIODE_DEF); p.update(dk.parse_models(LIB)['12AX7'][1])
    def ia(vg, va):
        a = p['KP'] * (1 / p['MU'] + vg / math.sqrt(p['KVB'] + va * va)); s = a if a > 50 else math.log1p(math.exp(a))
        return 2 * (va / p['KP'] * s) ** p['EX'] / p['KG1']
    spread = max(abs(line_at(f, vg, va) / TYP[va, vg][0] - 1) * 100 for f in ('12AX7_ia_va.csv', '12AX7_ia_va_rca.csv') for va, vg in TYP)
    say(5.5 < spread < 7.0, f'data spread of Ia at the typical points, two makers\' lines vs printed: {spread:.1f} % (tolerance {TOL[0]} %)')
    for (va, vg), want in TYP.items():
        h = 1e-3; gm = (ia(vg + h, va) - ia(vg - h, va)) / 2 / h; gp = (ia(vg, va + h) - ia(vg, va - h)) / 2 / h
        for n, x, w, t, u in zip(('Ia mA', 'gm uS', 'rp k', 'mu'), (ia(vg, va), gm, 1 / gp, gm / gp), want, TOL, (1e3, 1e6, 1e-3, 1)):
            say(abs(x / w - 1) * 100 <= t, f'{va} V {vg} V {n}: {x * u:.4g} vs {w * u:g} ({(x / w - 1) * 100:+.1f} %, tolerance {t:g} %)')
    # the card is what the fitter gives from the committed curves
    r = subprocess.run([sys.executable, '-I', FIT, 'triode', os.path.join(CUR, '12AX7_ia_va.csv'), '--name', '12AX7', '--src', 'ds_ge_12ax7', '--gm', os.path.join(CUR, '12AX7_gm_mu.csv'),
                        '--fit-va', '50,250', '--fit-ia', '1e-4,2e-3'], capture_output=True, text=True, encoding='utf-8')
    f = {k: float(v) for k, v in re.findall(r'(MU|EX|KG1|KP|KVB)=([-\d.e+]+)', r.stdout)}
    say(r.returncode == 0 and len(f) == 5 and all(abs(f[k] / p[k] - 1) < 2e-3 for k in f) and 'at bound' not in r.stdout, f'card = fit of the committed curves, no parameter at a bound: {f} {r.stderr[-200:]}')
    with tempfile.TemporaryDirectory() as td:
        def gain(i_r):
            i, r = i_r; j = lambda n: os.path.join(td, f'{i}{n}')
            rk = f'RK R {r["e"]:g} 1=K 2=0V\nCK C 10m 1=K 2=0V\n' if r['e'] else ''
            with open(j('.net'), 'w') as f:
                f.write(f'.section MAIN 1\nCI C 10u 1=IN 2=G\nRG R {r["d"]:g} 1=G 2=0V\nV1 TRIODE 12AX7 P=P G=G K={"K" if r["e"] else "0V"}\nRP R {r["b"]:g} 1=BPLUS 2=P\n{rk}'
                        f'CO C 10u 1=P 2=OUT\nRS R {r["c"]:g} 1=OUT 2=0V\n')
            with open(j('.tsv'), 'w') as f:
                f.write(f'BPLUS\t-\tt\tt\t{r["a"]:g}\n')
            b = [sys.executable, '-I', GMK, 'spice']; o = [j('.net'), '--models', LIB, '--map', j('.tsv')]
            q = subprocess.run([*b, 'ac', *o, '--in', 'IN', '--out', 'OUT'], capture_output=True, text=True, encoding='utf-8')
            m = min((tuple(map(float, l.split(',')[:2])) for l in q.stdout.splitlines() if l[:1].isdigit() and l.count(',') == 2), key=lambda x: abs(math.log(x[0] / 1000)), default=None)
            v = subprocess.run([*b, 'op', *o, '--print', 'P'], capture_output=True, text=True, encoding='utf-8')
            w = re.search(r'^v\(p\) = (\S+)', v.stdout, re.M)
            return r, m[1] - 20 * math.log10(r['f']) if m else None, float(w.group(1)) if w else None, q.stdout[-300:] + q.stderr[-300:] + v.stdout[-300:]
        with ThreadPoolExecutor(4) as ex: res = list(ex.map(gain, enumerate(rows('12AX7_rc_amp.csv'))))
    say(len(res) == 30 and all(e is not None and v is not None for _, e, v, _ in res), 'ngspice gain and plate voltage read for all 30 table rows' + ('' if res[0][1] is not None else ' ' + res[0][3]))
    if bad == 0 or all(e is not None and v is not None for _, e, v, _ in res):
        for r, e, v, _ in res: print(f'     Ebb {r["a"]:g} Rp {r["b"] / 1e3:g}k Rs {r["c"] / 1e3:g}k Rk {r["e"]:g}: {e:+.2f} dB vs GE gain {r["f"]:g}, Va {v:.0f} V')
        k = [e for r, e, _, _ in res if r['e']]; z = [e for r, e, v, _ in res if not r['e'] and v >= 50]; zl = [e for r, e, v, _ in res if not r['e'] and v < 50]
        say(len(k) == 18 and max(map(abs, k)) <= TOL_DB, f'GE amplifier table, 18 cathode-bias rows: max {max(map(abs, k)):.2f} dB, rms {math.sqrt(sum(e * e for e in k) / len(k)):.2f} dB (tolerance {TOL_DB} dB)')
        say(len(z) >= 4 and max(map(abs, z)) <= TOL_DB, f'GE amplifier table, zero-bias rows with Va >= 50 V ({len(z)}): max {max(map(abs, z), default=99):.2f} dB (tolerance {TOL_DB} dB)')
        if zl: print(f'INFO zero-bias rows with Va < 50 V ({len(zl)}), outside the fitted region, not judged: {min(zl):+.2f}..{max(zl):+.2f} dB')
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
