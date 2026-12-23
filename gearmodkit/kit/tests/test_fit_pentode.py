#!/usr/bin/env python3
"""fit_curve.py pentode: MU EX KG1 KP KVB from the Ia rows, then KG2 from the Ig2 rows, of the kit's own PENTODE equation.

(1) known parameters come back within 1 % from rows computed by dk_engine; rows with Vg3 != 0 are skipped and counted; ngspice agrees with the card.
(2) the EF86 datasheet curves (fixtures/ef86_curve): median Ia error <= 4 %, and the error printed on the card is the error of the engine.
(3) --source and --vg2 keep only what they name; no Ig2 rows = one clear line, rc 1, no card.
(4) two sources that disagree by more than 10 % on the same points = one WARN with the ratio; sources that agree, or meet on fewer than 10 points, print none.
(5) points read off a graph without a digitizer are refused, as in every other mode."""
import os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(KIT, 'tools'))
import numpy as np
import dk_engine as dk

FIT = os.path.join(KIT, 'tools', 'fit_curve.py')
EF86 = os.path.join(os.path.dirname(KIT), 'fixtures', 'ef86_curve', 'EF86_curves.csv')
KEYS = ('MU', 'EX', 'KG1', 'KG2', 'KP', 'KVB')
A = dict(MU=36.0, EX=1.25, KG1=950.0, KG2=3300.0, KP=240.0, KVB=8.0)
B = dict(MU=20.0, EX=1.40, KG1=1500.0, KG2=5000.0, KP=90.0, KVB=20.0)
HEAD = '# src=syn page=1 method=plot tool=synthetic\nquantity,vg2_v,vg1_v,vg3_v,va_v,current_ma,source_curve\n'
bad = 0


def say(ok, t, extra=''):
    global bad
    print(f"{'PASS' if ok else 'FAIL'} {t}" + ('' if ok or not extra else '\n' + str(extra)[-900:]), flush=True); bad += not ok


def cur(p, vg1, vg2, va):
    """engine currents (Ia, Ig2) in mA"""
    i, _ = dk.Devices([dict(kind='PENTODE', k=0, p={**dk.PENTODE_DEF, **p})], gmin=0.0).eval(np.array([va, vg2, vg1], float))
    return float(i[0]) * 1e3, float(i[1]) * 1e3


def rows(p, src, vg2s=(100.0, 140.0, 180.0), gain=1.0, ig2=True, vas=(10, 25, 50, 100, 150, 250, 350), dva=0.0):
    out = []
    for vg2 in vg2s:
        for f in (0.0, 0.2, 0.4, 0.6, 0.8):
            vg1 = round(-f * vg2 / p['MU'], 3)
            out += [f'Ia,{vg2},{vg1},0,{va + dva},{cur(p, vg1, vg2, va + dva)[0] * gain!r},{src}' for va in vas]
            if ig2: out.append(f'Ig2,{vg2},{vg1},0,250,{cur(p, vg1, vg2, 250.0)[1] * gain!r},{src}')
    return out


def fit(td, data, *a, name='TX'):
    p = data
    if not isinstance(data, str):
        p = os.path.join(td, 'd.csv'); open(p, 'w', encoding='utf-8').write(HEAD + '\n'.join(data) + '\n')
    r = subprocess.run([sys.executable, '-I', FIT, 'pentode', p, '--name', name, '--src', 'syn', *a], cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    lib = os.path.join(td, 'c.lib'); open(lib, 'w', encoding='utf-8').write('\n'.join(l for l in r.stdout.splitlines() if l.startswith(('.MODEL', '* gmk:'))) + '\n')
    c = dk.parse_models(lib).get(name)
    return r, (c[1] if c and c[0].lower() == 'pentode' else {})


def off(got, want):
    return max((abs(got.get(k, 0.0) / want[k] - 1) for k in KEYS), default=9.0) * 100


def main():
    with tempfile.TemporaryDirectory(prefix='gmk_fitp_') as td:
        r, p = fit(td, rows(A, 'S1') + ['Ia,140,-1,-10,250,0.001,S1', 'Ia,140,0,-20,250,0.002,S1', 'Ig2,140,0,-20,250,9.9,S1'], '--verify-spice')
        say(r.returncode == 0 and off(p, A) < 1, f'(1) known parameters recovered, worst {off(p, A):.4f} % off (limit 1 %)', r.stdout + r.stderr)
        tag = next((l for l in r.stdout.splitlines() if l.startswith('* gmk:')), '')
        say(tag.startswith('* gmk: UNVERIFIED src=syn range="') and all(t in tag for t in ('Va=10..350 V', 'Vg2=100..180 V', 'Vg1=-4..0 V', '105 Ia', '15 Ig2', 'median', 'max')), '(1) card line: UNVERIFIED, source, real ranges, point counts, median and max error', tag or r.stdout + r.stderr)
        say(re.search(r'skipped 3 rows? with Vg3', r.stdout + r.stderr) is not None, '(1) 3 rows with Vg3 != 0 skipped and counted', r.stdout + r.stderr)
        if shutil.which('ngspice'):
            m = re.search(r'max_rel_err = ([\d.]+)%', r.stdout)
            say(m is not None and float(m[1]) < 1, f'(1) --verify-spice: ngspice reads the card back within {m[1] if m else "?"} %', r.stdout + r.stderr)
        else: print('NOT RUN (1) --verify-spice: no ngspice')

        r, p = fit(td, EF86, name='EF86')
        D = [l.split(',') for l in open(EF86, encoding='utf-8') if l.startswith(('Ia,', 'Ig2,'))]
        e = {q: [abs(cur(p, float(d[2]), float(d[1]), float(d[4]))[q == 'Ig2'] / float(d[5]) - 1) * 100 for d in D if d[0] == q] if p else [999.0] for q in ('Ia', 'Ig2')}
        say(r.returncode == 0 and np.median(e['Ia']) <= 4, f"(2) EF86 datasheet curves: Ia median {np.median(e['Ia']):.2f} % (limit 4 %), max {max(e['Ia']):.2f} %; Ig2 median {np.median(e['Ig2']):.2f} %, max {max(e['Ig2']):.2f} %", r.stdout + r.stderr)
        n = [float(x) for x in re.findall(r'(?:median|max) ([\d.]+) %', r.stdout)]
        say(len(n) == 4 and max(abs(x - y) for x, y in zip(n, (np.median(e['Ia']), max(e['Ia']), np.median(e['Ig2']), max(e['Ig2'])))) < 0.02, '(2) the four errors on the card are the errors of the engine', f'{n} {r.stdout}')

        two = rows(A, 'maker one p.3') + rows(B, 'maker two p.8')
        r, p = fit(td, two, '--source', 'two'); say(r.returncode == 0 and off(p, B) < 1 and '105 Ia' in r.stdout and 'WARN' not in r.stdout + r.stderr, '(3) --source two: only the second source is fitted', r.stdout + r.stderr)
        r, p = fit(td, two, '--source', 'three'); say(r.returncode == 1 and not p and 'maker one p.3' in r.stderr and len(r.stderr.strip().splitlines()) == 1, '(3) --source that matches nothing: one line with the sources in the file, rc 1', r.stdout + r.stderr)
        r, p = fit(td, rows(A, 'S1', (100.0, 140.0)) + rows(B, 'S1', (200.0, 250.0)), '--vg2', '90:150'); say(r.returncode == 0 and off(p, A) < 1 and '70 Ia' in r.stdout and '10 Ig2' in r.stdout and 'Vg2=100..140 V' in r.stdout, '(3) --vg2 90:150 keeps those rows only', r.stdout + r.stderr)
        r, p = fit(td, rows(A, 'S1'), '--vg2', '150'); say(r.returncode == 2 and not p and '--vg2' in r.stderr and 'MIN:MAX' in r.stderr, '(3) --vg2 without MIN:MAX: usage error', r.stdout + r.stderr)
        r, p = fit(td, rows(A, 'S1', ig2=False)); say(r.returncode == 1 and '.MODEL' not in r.stdout and len(r.stderr.strip().splitlines()) == 1 and 'no Ig2 rows' in r.stderr and 'KG2' in r.stderr, '(3) no Ig2 rows: one clear line, rc 1, no card', r.stdout + r.stderr)

        warns = lambda r: [l for l in (r.stdout + r.stderr).splitlines() if 'WARN' in l]
        r, p = fit(td, rows(A, 'S1') + rows(A, 'S2', gain=1.4, dva=2.0)); w = warns(r)
        m = re.search(r'ratio ([\d.]+)', w[0]) if w else None
        say(r.returncode == 0 and len(w) == 1 and 'S1' in w[0] and 'S2' in w[0] and m is not None and 0.69 < float(m[1]) < 0.73, '(4) two sources 1.4x apart: one WARN with both names and the ratio 0.71', w or r.stdout + r.stderr)
        r, p = fit(td, rows(A, 'S1') + rows(A, 'S2', gain=1.4) + rows(A, 'S3', gain=1.4)); say(len(warns(r)) == 2, '(4) three sources, one off: one WARN per pair that disagrees (2)', r.stdout + r.stderr)
        r, p = fit(td, rows(A, 'S1') + rows(A, 'S2', gain=1.05)); say(r.returncode == 0 and not warns(r), '(4) 5 % apart: no WARN', r.stdout + r.stderr)
        r, p = fit(td, rows(A, 'S1') + rows(A, 'S2', (140.0,), 1.4, vas=(250,), ig2=False)); say(r.returncode == 0 and not warns(r), '(4) 5 common points only: no WARN', r.stdout + r.stderr)

        q = os.path.join(td, 'notool.csv'); open(q, 'w').write(HEAD.replace(' tool=synthetic', '') + '\n'.join(rows(A, 'S1')) + '\n')
        r, p = fit(td, q); say(r.returncode == 1 and not p and 'tool=' in r.stderr, '(5) method=plot without tool= is refused', r.stdout + r.stderr)
    print('=>', 'FAIL' if bad else 'PASS', f'test_fit_pentode ({bad} failure(s))')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
