#!/usr/bin/env python3
"""`gmk.py tools [word ... | S0..S5 | USE|OPTION|UNTRIED|NO]` and the catalogue kit/tools.tsv. Usage: test_tools_lookup.py <gmk.py>.
(1) catalogue: 11 filled columns, known state and stage, no duplicate name or URL; (2) word lookup ignores case and Vietnamese accents, best state first; (3) stage filter keeps that stage and `all`;
(4) two words must both match; (5) state filter; (6) nothing found -> rc 1 and what to do next; (7) no argument -> counts, rc 0; (8) AGENTS.md and every stage file name the command."""
import glob, os, re, subprocess, sys
G = os.path.abspath(sys.argv[1]); K = os.path.dirname(os.path.dirname(G)); fails = []
def chk(n, ok, why=''):
    if not ok: fails.append(n + (f' [{" ".join(str(why).split())[-160:]}]' if why else ''))
def run(*a):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', G, 'tools', *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60); return r.returncode, r.stdout + r.stderr
ST = ['USE', 'OPTION', 'UNTRIED', 'NO']; heads = lambda o: re.findall(r'^(USE|OPTION|UNTRIED|NO)\s+(S[0-5]|all)\s', o, re.M)
with open(os.path.join(K, 'tools.tsv'), encoding='utf-8') as f:
    rows = [l.split('\t') for l in f.read().splitlines() if l and l[0] != '#'][1:]
chk('1 rows complete', len(rows) > 200 and all(len(r) == 11 and all(x.strip() for x in r) and r[8] in ST and re.fullmatch(r'S[0-5]|all', r[2]) for r in rows), [r[0] for r in rows if len(r) != 11])
for i, n in ((0, 'name'), (3, 'url')):
    v = [r[i].lower() for r in rows if r[i] != 'unknown']; chk(f'1 no duplicate {n}', len(v) == len(set(v)), {x for x in v if v.count(x) > 1})
rc, o = run('BIEN AP'); h = [s for s, _ in heads(o)]
chk('2 accents and case ignored, best state first', rc == 0 and 'JLM Audio' in o and h == sorted(h, key=ST.index), o)
rc, o = run('s4'); h = heads(o); chk('3 stage filter', rc == 0 and 'pluginval' in o and 'Playwright + Chromium' in o and {g for _, g in h} == {'S4', 'all'} and [s for s, _ in h] == sorted((s for s, _ in h), key=ST.index), o)
rc, o = run('netlist', 'LVS'); chk('4 every word must match', rc == 0 and 'netgen-lvs' in o and 'SKiDL' not in o, o)
rc, o = run('USE', 'S1'); chk('5 state filter', rc == 0 and 'WebPlotDigitizer' in o and {s for s, _ in heads(o)} == {'USE'}, o)
rc, o = run('zzqx'); chk('6 nothing found', rc == 1 and 'TOOLS.md' in o and 'tools.tsv' in o, o)
rc, o = run(); chk('7 no argument prints counts', rc == 0 and str(len(rows)) in o and 'USE' in o, o)
for f in [K + '/AGENTS.md'] + sorted(glob.glob(K + '/stages/S*.md')):
    with open(f, encoding='utf-8') as fh:
        chk('8 ' + os.path.basename(f), 'gmk.py tools' in fh.read())
print('FAIL: ' + '; '.join(fails) if fails else 'PASS test_tools_lookup'); sys.exit(1 if fails else 0)
