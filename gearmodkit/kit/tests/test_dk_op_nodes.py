#!/usr/bin/env python3
"""G14: `dk op` without --print lists the DC voltage of every net, one `node,volts` line each, sorted; the numbers are the ones --print gives, and the --print output keeps its format (`v(name) = ...`, only the asked nodes).
Usage: test_dk_op_nodes.py <gmk.py>."""
import os, re, subprocess, sys, tempfile
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py')
BS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(GMK))), 'fixtures', 'bridge_suite'); bad = 0


def say(ok, t, o=''):
    global bad
    bad += not ok; print(f'{"PASS" if ok else "FAIL"} {t}' + ('' if ok else ' | ' + ' '.join(str(o).split())[-300:]))


with tempfile.TemporaryDirectory() as td:
    def op(net, *a):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'dk', 'op', net, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=100, cwd=td); return r.returncode, r.stdout
    csv = lambda o: [l.split(',') for l in o.splitlines() if re.fullmatch(r'[^#,=]+,-?[\d.]+(e[+-]\d+)?', l)]
    for f, want in (('ce_bjt.net', None), ('triode_12ax7.net', None)):
        net = os.path.join(BS, f); arg = ['--models', os.path.join(BS, 'models.lib'), '--map', os.path.join(BS, 'sync_map.tsv'), '--gnd', '0V,GND']
        with open(net, encoding='utf-8') as fh:
            nets = {m for l in fh if l[:1] not in '#.\n' for m in re.findall(r'\b\w+=(\S+)', l)} - {'0V', 'GND', '-'}
        rc, o = op(net, *arg); rows = csv(o); names = [r[0] for r in rows]
        say(rc == 0 and names == sorted(names) and set(names) == nets, f'{f}: one line per net, sorted: {" ".join(names)}', f'rc {rc} nets {sorted(nets)} {o}')
        ask = sorted(nets)[:2]; rc, p = op(net, *arg, '--print', ','.join(ask))
        pv = dict(re.findall(r'(?m)^v\((\S+)\) = (\S+)$', p))
        say(rc == 0 and sorted(pv) == sorted(a.lower() for a in ask) and not csv(p), f'{f}: --print {",".join(ask)} prints those two as before, no list', p)
        d = {n: float(v) for n, v in rows}
        say(all(a in d and abs(d[a] - float(pv.get(a.lower(), 'nan'))) <= 1e-6 * max(1, abs(d[a])) for a in ask), f'{f}: same volts both ways', (d, pv))
    with open(os.path.join(td, 'bad.net'), 'w') as fh:
        fh.write('.section MAIN 1\nQ1 NPN NOSUCH C=C B=B E=0V\nR1 R 1k 1=VCC 2=C\nR2 R 100k 1=VCC 2=B\n')
    rc, o = op('bad.net', '--models', os.path.join(BS, 'models.lib')); say(rc != 0 and not csv(o), 'control: a part without a model gives no voltages and rc != 0', f'rc {rc} {o}')
sys.exit(1 if bad else 0)
