#!/usr/bin/env python3
"""F1 test (friction for staff who do not know C++). Usage: test_f1_friction.py <gmk.py>.
(a) `ac` and `spice ac` end their summary with a `=> ...` conclusion line placed BEFORE the `f_hz,db,deg` CSV (the `min .. max .. dB` line and the CSV stay as they were: tests parse them);
(b) `stage next` fills <IN>/<OUT> from the `--in A --out B` of a `# cmd:` line in the project's own evidence, and keeps the placeholders when no evidence names them;
(c) `os-pick` prints a progress line on STDERR before the long Oracle render (stdout is the evidence file: its first line stays `# cmd:`);
(d) `doctor` says what the hit counts are (pluginval mentions in the folder) instead of bare `name hit(s)`."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
sys.path.insert(0, os.path.dirname(G))
t = tempfile.mkdtemp(prefix='gmk_f1_')
def chk(n, ok, info=''):
    if not ok: fails.append(n + (' :: ' + str(info)[-300:] if info else ''))
def run(*a, cwd=t, timeout=300):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', G, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=cwd, timeout=timeout); return r.returncode, r.stdout, r.stderr
with open(t + '/rc.net', 'w') as f:
    f.write('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nC1 C 100n 1=OUT 2=0V\nRL R 100k 1=OUT 2=0V\n')
with open(t + '/map.tsv', 'w') as f:
    f.write('VCC\t-\trail\tUNVERIFIED\t15\n')
try:
    # (a)
    for tool in (('ac',), ('spice', 'ac')):
        rc, o, e = run(*tool, 'rc.net', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--map', 'map.tsv')
        L = o.splitlines(); arrows = [i for i, l in enumerate(L) if l.startswith('=> ')]; hdr = L.index('f_hz,db,deg') if 'f_hz,db,deg' in L else -1
        chk(f'a1 {" ".join(tool)} prints a `=> ` conclusion line', rc == 0 and len(arrows) == 1, o[:400])
        chk(f'a2 {" ".join(tool)} conclusion sits before the CSV header, CSV untouched', arrows and hdr > arrows[0] and re.fullmatch(r'[\d.e+]+,[-\d.]+,[-\d.]+', L[hdr + 1] or '') is not None, o[:400])
        chk(f'a3 {" ".join(tool)} keeps the `1 kHz .. dB` summary line', any(re.match(r'1 kHz [-+][\d.]+ dB', l) for l in L), o[:400])
    rc, o, e = run('ac', 'rc.net', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--map', 'map.tsv')
    chk('a4 ac conclusion states the 1 kHz gain', any(l.startswith('=> ') and re.search(r'1 kHz [-+][\d.]+ dB', l) for l in o.splitlines()), o[:400])
    # (b)
    from gmk.stage import _next_dsp
    SHA = 'a' * 64
    with tempfile.TemporaryDirectory() as td:
        with open(td + '/DECISIONS.md', 'w') as f:
            f.write('# X\n')
        s0 = _next_dsp(td, [{'file': 'netlist/x.net', 'sha': SHA}])
        chk('b1 no evidence names IN/OUT -> placeholders stay', '<IN>' in s0 and '<OUT>' in s0, s0)
        with open(td + '/audit_diff.txt', 'w') as f:
            f.write('# cmd: python3 -I ../k/gmk.py audit-diff netlist/x.net --models spice/models.lib --gnd GND,0V --in IN_P,IN_N --out OUT_P,OUT_N --set SW1=LO\n# netlist netlist/x.net sha256 ' + SHA + '\nmodel  FAIL\n')
        s1 = _next_dsp(td, [{'file': 'netlist/x.net', 'sha': SHA}])
        chk('b2 `# cmd: ... --in A --out B` in project evidence -> filled in', '--in IN_P,IN_N --out OUT_P,OUT_N' in s1 and '<IN>' not in s1 and '<OUT>' not in s1, s1)
    # (d)
    rc, o, e = run('doctor')
    l0 = (o.splitlines() or [''])[0]
    chk('d1 doctor first line still starts `doctor: wrote `', l0.startswith('doctor: wrote '), l0)
    chk('d2 doctor explains the hit counts (pluginval) in that line', 'pluginval' in l0, l0)
    # (c)  one-level run on the bridge-suite BJT stage
    FX = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(G))), 'fixtures', 'bridge_suite')
    if os.path.isdir(FX):
        rc, o, e = run('os-pick', os.path.join(FX, 'ce_bjt.net'), '--models', os.path.join(FX, 'models.lib'), '--map', os.path.join(FX, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
                       '--os-list', '2', '--levels', '-20', '--vfs-in', '1', '--vfs-out', '1', '--no-auto', timeout=900)
        chk('c0 os-pick control run rc 0 with its verdict line', rc == 0 and '=> os-pick: use --os 2' in o, o[-300:] + e[-300:])
        chk('c1 stdout (evidence) still opens with `# cmd:`', o.startswith('# cmd: '), o[:200])
        chk('c2 progress line(s) on stderr, naming the slow step', len(re.findall(r'^os-pick: ', e, re.M)) >= 2 and 'Oracle' in e, e[-400:])
        chk('c3 progress never leaks into stdout', not re.search(r'^os-pick: (Oracle|building)', o, re.M), o[:300])
    else:
        fails.append('c fixture dir missing: ' + FX)
except Exception as ex:
    fails.append('crash: %r' % (ex,))
print('FAIL: ' + ' | '.join(fails) if fails else 'PASS test_f1_friction'); sys.exit(1 if fails else 0)
