#!/usr/bin/env python3
"""VTL5C3 card vs the PerkinElmer/Excelitas sheet (p.45 table, p.46 graphs), run through the ngspice deck of `gmk.py spice deck`.
R(I): graph line 2 (25 C, 24 h at 40 mA: the condition of the sheet's response-time graph) from 0.5 to 40 mA. Tolerance = the largest difference between line 2 and
line 1 (same temperature, 24 h dark), recomputed below: what light history alone does to one part. Below 0.5 mA the sheet's note 1 says units may be far off: printed only.
Printed: OFF >= 10M, R(0.5 mA)/R(5 mA) = 20 typ, Rdark/R(20 mA) = 75 dB typ, LED <= 2.0 V at 20 mA, turn-off to 100k <= 35 ms.
The printed ON resistances (30k, "5 ohm", "1.5 ohm") are not used: the units contradict the sheet's own graph."""
import csv, math, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py'); LIB = os.path.join(KIT, 'models', 'audio_std.lib'); CUR = os.path.join(KIT, 'models', 'curves')
SHA = '4ec8f3432c2d'


def rows(name):
    with open(os.path.join(CUR, name), encoding='utf8') as f:
        return [list(map(float, l)) for l in csv.reader(x for x in f if x[:1].isdigit())]


def main():
    import numpy as np
    import dk_engine as dk
    from scipy.optimize import least_squares
    from gmk.core import load_manifest
    from gmk.spice import lib_tags
    bad = 0
    def say(ok, t):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {t}"); bad += not ok
    p = dict(dk.OPTO_DEF); p.update(dk.parse_models(LIB)['VTL5C3'][1])
    man = load_manifest(os.path.join(KIT, 'tools', 'sources', 'manifest.tsv'), os.path.join(KIT, 'tools'))[0]; tag = lib_tags(LIB)['VTL5C3']; ent = man.get(tag['src'], {})
    say(ent.get('sha', '').startswith(SHA) and tag['status'] == 'UNVERIFIED', f'card cites the PerkinElmer/Excelitas PDF ({SHA}) and is UNVERIFIED (graph data): src={tag["src"]} {tag["status"]}')
    say('PerkinElmer VTL5C3' not in man['ds_pe_vtl5c3']['note'], 'the COOLAUDIO sheet is no longer recorded as PerkinElmer')
    ri = np.array(rows('VTL5C3_r_if.csv')); line = {k: ri[ri[:, 0] == k][:, 1:] for k in (1, 2)}
    at = lambda k, i: float(np.exp(np.interp(np.log(i), np.log(line[k][:, 0]), np.log(line[k][:, 1]))))
    cur = [0.5, 1, 2, 3, 5, 7, 10, 15, 20, 30, 38]; hist = max(abs(at(1, i) / at(2, i) - 1) for i in cur[:-1]) * 100      # line 1 leaves the graph (1k) at 34 mA
    rt = np.array(rows('VTL5C3_response.csv'))          # phase (0 off, 1 on), led_ma, t_ms, r_ohm
    t100 = {i: float(np.interp(math.log(1e5), np.log(a[:, 3]), a[:, 2])) for i in (10, 40) for a in [rt[(rt[:, 0] == 0) & (rt[:, 1] == i)]]}
    # card = least squares on the committed curves
    a = line[2][(line[2][:, 0] >= 0.5) & (line[2][:, 1] > 1015)]
    def r_of(i_ma, r_on, r_min, g): x = (i_ma / 1e3 / p['I_REF']) ** g; return 1 / (1 / p['R_DARK'] + x / (r_on + r_min * x))
    q = least_squares(lambda v: np.log(r_of(a[:, 0], 10 ** v[0], 10 ** v[1], v[2]) / a[:, 1]), [3.3, 2.5, 1.4]).x; q = (10 ** q[0], 10 ** q[1], q[2])
    say(all(abs(c / f - 1) < 0.01 for c, f in zip((p['R_ON'], p['R_MIN'], p['GAMMA']), q)), f'R_ON/R_MIN/GAMMA = fit of line 2: {q[0]:.1f} {q[1]:.1f} {q[2]:.4f}')
    if not shutil.which('ngspice'): print('NOT RUN: ngspice not installed'); sys.exit(1 if bad else 0)
    with tempfile.TemporaryDirectory() as td:
        j = lambda f: os.path.join(td, f)
        with open(j('o.net'), 'w') as f:
            f.write('.section T 1\nR1 R 100 1=VP 2=LED\nU1 OPTO VTL5C3 CP=LED CN=0V A=OUT B=0V\nR2 R 10k 1=VB 2=OUT\n')
        with open(j('o.tsv'), 'w') as f:
            f.write('VP\t-\tt\tt\t5\nVB\t-\tt\tt\t1\n')
        d = subprocess.run([sys.executable, '-I', GMK, 'spice', 'deck', j('o.net'), '--models', LIB, '--map', j('o.tsv')], capture_output=True, text=True, encoding='utf-8').stdout
        core = '\n'.join(l for l in d.splitlines() if re.match(r'(RR2|RU1|VU1|DU1|CU1|BU1|V_VB|\.MODEL U1)', l))
        def ng(src, ctl):
            with open(j('t.cir'), 'w') as f:
                f.write(f'* opto\n{core}\n{src}\n.control\n{ctl}\nwrdata w.data v(OUT) v(LED)\n.endc\n.end\n')
            if os.path.exists(j('w.data')): os.remove(j('w.data'))
            r = subprocess.run(['ngspice', '-b', j('t.cir')], capture_output=True, text=True, timeout=120, cwd=td)
            if not os.path.exists(j('w.data')): raise SystemExit('FAIL ngspice: ' + (r.stdout + r.stderr)[-600:])
            w = np.loadtxt(j('w.data'), ndmin=2); return w[:, 0], 1e4 * w[:, 1] / (1 - w[:, 1]), w[:, 3]
        def static(i): x, r, v = ng(f'I1 0 LED {i * 1e-3:g}', 'op'); return r[-1], v[-1]
        R = {i: static(i) for i in [0.2, *cur]}
        e = {i: (R[i][0] / at(2, i) - 1) * 100 for i in R}
        print('     R(I) vs line 2: ' + ', '.join(f'{i:g} mA {R[i][0]:.0f} ({e[i]:+.0f} %)' for i in R))
        say(max(abs(e[i]) for i in cur) <= hist, f'R(I) 0.5-38 mA vs line 2: max {max(abs(e[i]) for i in cur):.1f} %, median {np.median([abs(e[i]) for i in cur]):.1f} % (tolerance {hist:.1f} % = line 1 vs line 2)')
        k = R[0.5][0] / R[5][0]; dr = 20 * math.log10(static(0)[0] / R[20][0])
        say(16 <= k <= 24.1, f'R(0.5 mA)/R(5 mA) = {k:.1f} (20 typ; the four lines give 17.8-24.1)')
        say(static(0)[0] >= 0.99e7 and abs(dr - 75) < 3, f'dark {static(0)[0]:.3g} ohm (>= 10M), dynamic range {dr:.1f} dB (75 typ)')
        led = rows('VTL5C3_led_vf_if.csv'); vf = {i: float(np.interp(i, [x[1] for x in led], [x[0] for x in led])) for i in (2, 5, 10, 20, 40)}
        dv = max(abs(static(i)[1] - vf[i]) for i in vf) * 1e3; v20 = static(20)[1]
        say(v20 <= 2.0 and abs(v20 - 1.65) < 0.1 and dv < 30, f'LED {v20:.3f} V at 20 mA (max 2.0, typ 1.65, graph {vf[20]:.3f}); 2-40 mA within {dv:.0f} mV of the graph')
        for i in (40, 10):
            t, r, _ = ng(f'I1 0 LED PULSE({i * 1e-3:g} 0 1m 1u 1u 1 2)', 'tran 20u 121m 0 20u'); m = t > 1e-3; tt, rr = (t[m] - 1e-3) * 1e3, r[m]
            t1 = float(np.interp(1e5, rr, tt)); t2 = float(np.interp(1e6, rr, tt))
            say(t1 <= 35 and abs(t1 / t100[i] - 1) < 0.10, f'turn-off {i} mA -> 100k: {t1:.1f} ms (max 35, graph {t100[i]:.1f}, tolerance 10 %); INFO -> 1M: {t2:.0f} ms (graph about 100: one time constant cannot follow the slow tail)')
            t, r, _ = ng(f'I1 0 LED PULSE(0 {i * 1e-3:g} 1m 1u 1u 1 2)', 'tran 10u 61m 0 10u'); m = t > 1e-3
            on = rt[(rt[:, 0] == 1) & (rt[:, 1] == i)]; g63 = float(np.interp(-math.log(on[-1, 3] / 0.63), -np.log(on[:, 3]), on[:, 2]))
            print(f'INFO turn-on {i} mA to 63 % of the final conductance: {float(np.interp(0.63 / r[-1], 1 / r[m], (t[m] - 1e-3) * 1e3)):.2f} ms (table 2.5 typ, graph {g63:.1f}); TAU_A not refitted')
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
