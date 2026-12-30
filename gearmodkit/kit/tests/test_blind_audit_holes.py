#!/usr/bin/env python3
"""Holes found by the blind audit of 25/12/2026: a check that looked at nothing, or a tool that failed, still said PASS / rc 0.
  H4  check_sync `PASS 0 constants checked` (a `dsp:` header that only mentions net::R1 while the real R1 = 11k sits elsewhere)
  H7  a source row with tool=kit-fetch and a home-made header, no sources/fetch_ledger.tsv
  H8  `spice op`: ngspice stops with an error, or --print names a node that does not exist
  G13b `bom-diff --ignore-file`: `-`, `?`, `...` or `tbd` is not a reason
Usage: test_blind_audit_holes.py [path/to/gmk.py]"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, '..', 'tools', 'gmk.py')
T = os.path.dirname(GMK); FX = os.path.join(HERE, '..', '..', 'fixtures'); fails = []; td = tempfile.mkdtemp(prefix='gmk_blind_')
def chk(name, cond, detail=''):
    print(f'  {"PASS" if cond else "FAIL"}  {name}' + ('' if cond else f' :: {str(detail)[-700:]}'))
    if not cond: fails.append(name)
def run(*a, cwd=td):
    r = subprocess.run([sys.executable, '-I', *a], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace'); o = r.stdout + r.stderr
    if 'Traceback' in o: fails.append('traceback'); print(o[-600:])
    return r.returncode, o
def w(name, text):
    p = os.path.join(td, name)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return p
try:
    print('=== H4 check_sync ===')
    net = w('n.net', '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 22k 1=OUT 2=0V\nC1 C 100n 1=OUT 2=0V\n'); CS = os.path.join(T, 'check_sync.py')
    w('net_consts.h', '#pragma once\nnamespace net { constexpr double R1 = 10000.0, R2 = 22000.0; }\n'); w('bad_consts.h', '#pragma once\nnamespace net { constexpr double R1 = 11000.0; }\n')
    USE = 'inline double g(double x) { return x / net::R1; }\n'
    for name, text, rc_, word in (('a header that only mentions net::R1 -> FAIL', '// uses net::R1\n#pragma once\n' + USE, 1, 'R1'),
            ('an empty header -> FAIL', '#pragma once\n', 1, 'FAIL'), ('constants of its own, none from the netlist -> FAIL', '#pragma once\nconstexpr double kGain = 3.0;\n', 1, 'FAIL'),
            ('net::R1 from an included header with the right value -> PASS, counted', '#pragma once\n#include "net_consts.h"\n' + USE, 0, '1 constants checked'),
            ('net::R1 from an included header with 11k -> FAIL', '#pragma once\n#include "bad_consts.h"\n' + USE, 1, '11000'),
            ('net::R9 that no included header defines -> FAIL', '#pragma once\n#include "net_consts.h"\n' + USE.replace('R1', 'R9'), 1, 'R9'),
            ('its own R1 = 10k -> PASS', '#pragma once\nconstexpr double R1 = 10000.0;\n', 0, '1 constants checked')):
        rc, o = run(CS, net, w('d.h', text)); last = (o.strip().splitlines() or [''])[-1]; chk(name, rc == rc_ and word in o and 'PASS 0 constants' not in o and last.startswith('PASS' if rc_ == 0 else 'FAIL'), o)
    C = os.path.join(td, 'clean'); os.makedirs(os.path.join(C, 'blocks', 'eq')); shutil.copy(os.path.join(td, 'net_consts.h'), C); two = w('two.net', '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\n.section EQ 1\nR1 R 22k 1=OUT 2=0V\n')
    w('eq_consts.h', '#pragma once\nnamespace net { constexpr double R1 = 22000.0; }\n'); w('hide.h', '#pragma once\nnamespace net { constexpr double R1 = 11000.0; }\nnamespace other { constexpr double R1 = 10000.0; }\n'); m1 = w('bad.map', 'R1\tFOO*2\n')
    for name, n_, f, text, more, rc_, word in (
            ('#include found from the source folder, as the build does -> PASS', net, 'clean/blocks/eq/Eq.h', '#include "net_consts.h"\n' + USE, [], 0, '1 constants checked'),
            ('net_consts.h pulled in by whoever includes this header -> PASS', net, 'clean/blocks/eq/Eq.h', USE, [], 0, '1 constants checked'),
            ('the same, with two headers that disagree on R1 -> FAIL', net, 'd2.h', USE, [], 1, 'R1'),
            ('a helper function net::par() is not a constant', net, 'd2.h', '#include "net_consts.h"\n' + USE + 'inline double h() { return net::par(net::R1, net::R2); }\n', [], 0, '2 constants checked'),
            ('net::R1 on two boards, none named -> AMBIGUOUS, not a pass', two, 'd2.h', '#include "eq_consts.h"\n' + USE, [], 1, 'AMBIGUOUS'),
            ('net::R1 = 11k behind the R1 = 10k of another namespace -> FAIL', net, 'd2.h', '#include "hide.h"\n' + USE, [], 1, '11000'),
            ('a sync_map expression that cannot be read -> FAIL, no traceback', net, 'd2.h', '#include "net_consts.h"\n' + USE, [m1], 1, 'FOO')):
        rc, o = run(CS, n_, w(f, '#pragma once\n' + text), *more); chk(name, rc == rc_ and word in o, o)
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', '-W', 'always::ResourceWarning', '-c', f'import sys; sys.path.insert(0, {T!r}); import check_sync; print(check_sync.sha_file({net!r}, 8))'], capture_output=True, text=True)
    chk('sha_file leaves no file open', r.returncode == 0 and len(r.stdout.strip()) == 8 and 'ResourceWarning' not in r.stderr, r.stdout + r.stderr)
    d = os.path.join(FX, 'bridge_suite'); emit = os.path.join(td, 'emit')
    rc, o = run(GMK, 'dk', 'emit', os.path.join(d, 'ce_bjt.net'), '--models', os.path.join(d, 'models.lib'), '--map', os.path.join(d, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--name', 'ce', '--config', 'MAIN=', '--outdir', emit)
    rc, o = run(CS, os.path.join(d, 'ce_bjt.net'), os.path.join(emit, next((f for f in sorted(os.listdir(emit)) if f.endswith('_dk.h')), 'none'))); chk('a header made by dk emit -> PASS, and the line says who checks its values', rc == 0 and 'PASS 0 constants' not in o and 'dk emit' in o.strip().splitlines()[-1], o)

    print('=== H8 spice op ===')
    if shutil.which('ngspice') or shutil.which('ngspice_con'):
        base = [GMK, 'spice', 'op', os.path.join(d, 'ce_bjt.net'), '--models', os.path.join(d, 'models.lib'), '--map', os.path.join(d, 'sync_map.tsv'), '--gnd', '0V,GND']
        rc, o = run(*base, '--print', 'OUT'); chk('control: a real node -> rc 0', rc == 0 and 'v(out)' in o.lower(), o)
        rc, o = run(*base); chk('control: no --print -> rc 0, every node', rc == 0 and o.lower().count('v(') > 3, o)
        rc, o = run(*base, '--print', 'OUT,0V'); chk('--print of the ground beside a node -> rc 0', rc == 0 and 'v(out)' in o.lower(), o)
        rc, o = run(*base, '--print', 'NOSUCHNODE'); chk('--print of a node that does not exist -> rc 1, named', rc == 1 and 'FAIL' in o and 'NOSUCHNODE' in o, o)
        rc, o = run(*base, '--print', 'OUT,NOSUCHNODE'); chk('one good node beside a wrong one -> rc 1, good value still shown', rc == 1 and 'NOSUCHNODE' in o and 'v(out)' in o.lower(), o)
        rc, o = run(*base, '--load', 'OUT=abc'); chk('--load OUT=abc: ngspice stops -> rc not 0', rc != 0 and 'FAIL' in o, o)
        for g in ('OUT=10k', 'COL,0V=10k', 'COL,0=10k', 'VCC,COL=10k'): rc, o = run(*base, '--print', 'COL', '--load', g); chk(f'control: --load {g}: real nodes -> rc 0', rc == 0 and 'v(col)' in o.lower(), o)
    else: print('  SKIP  ngspice not installed')

    print('=== H7 sources ===')
    P = os.path.join(td, 'P'); shutil.copytree(os.path.join(FX, 'handwritten_ref'), P); L = os.path.join(P, 'sources', 'fetch_ledger.tsv')
    rc, o = run(GMK, 'check', '--root', '.', '--release', cwd=P); chk('control: the fixture, with its ledger -> PASS', rc == 0 and os.path.isfile(L), o)
    if os.path.isfile(L): os.remove(L)
    rc, o = run(GMK, 'check', '--root', '.', '--release', cwd=P); chk('kit-fetch rows without fetch_ledger.tsv -> release FAIL, says how to capture again', rc == 1 and 'fetch_ledger.tsv' in o and 'sources fetch' in o, o)
    rc, o = run(GMK, 'sources', 'audit', '--root', '.', cwd=P); chk('kit-fetch rows without fetch_ledger.tsv -> sources audit FAIL', rc == 1 and 'fetch_ledger.tsv' in o, o)

    print('=== G13b --ignore-file ===')
    S1 = os.path.join(T, 'extra', 's1_check.py'); bom = w('bom.csv', 'refs,value\nR1,10k\nR2,22k\nC1,100n\nC20,10u\n')
    for why, ok in (('power supply', 1), ('nguồn', 1), ('PSU', 1), ('đế IC', 1), ('PS', 1), ('DC in', 1), ('电源', 1), ('later', 0), ('unknown', 0), ('R7', 0), ('-', 0), ('--', 0), ('?', 0), ('...', 0), ('n/a', 0), ('N/A', 0), ('tbd', 0), ('TODO', 0), ('x', 0), ('none', 0), ('', 0)):
        rc, o = run(S1, 'bom-diff', net, bom, '--board', 'MAIN', '--ignore-file', w('scope.tsv', f'C20 {why}\n')); chk(f'reason {why!r} -> {"PASS" if ok else "FAIL"}', rc == (0 if ok else 1) and (ok or 'reason' in o), o)
finally: shutil.rmtree(td, ignore_errors=True)
print('\n=> ' + (f'FAIL ({len(fails)}): ' + ', '.join(fails) if fails else 'PASS')); sys.exit(1 if fails else 0)
