#!/usr/bin/env python3
"""Hand-work rows of the live blind room 1176 of 25/12, S0-S1. One function per row, NEG = what must still be refused.
usage: python3 -X utf8 -I tests/test_friction_gates.py tools/gmk.py [row ...]   rc 0 = all pass."""
import os, re, shutil, subprocess, sys, tempfile
GMK = os.path.abspath(sys.argv[1]); KIT = os.path.dirname(os.path.dirname(GMK)); S1 = os.path.join(KIT, 'tools', 'extra', 's1_check.py'); FX = os.path.join(os.path.dirname(KIT), 'fixtures', 'handwritten_ref'); bad = 0; TD = tempfile.mkdtemp(prefix='gmk_fg_')
def chk(what, ok, got=''):
    global bad; bad += not ok; print(f'  {"PASS" if ok else "FAIL"}  {what}' + ('' if ok else f'\n        got: {str(got)[-900:]}'))
def run(*a): r = subprocess.run([sys.executable, '-X', 'utf8', '-I', *a], capture_output=True, text=True, encoding='utf-8', cwd=TD, timeout=300); return r.returncode, r.stdout + r.stderr
def put(p, s):
    p = os.path.join(TD, p); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(s)
    return p


def coverage():
    """S0 passed with an empty search log and failed as soon as one page was logged"""
    with open(os.path.join(FX, 'sources', 'search_log.tsv'), encoding='utf-8') as f:
        full = f.read()
    head = ''.join(l for l in full.splitlines(True) if l.startswith('#')); one = head + next(l for l in full.splitlines(True) if l[0] == 'S'); say = {}
    def proj(n, log):
        P = os.path.join(TD, n); shutil.copytree(FX, P); p = os.path.join(P, 'sources', 'search_log.tsv')
        os.remove(p) if log is None else put(f'{n}/sources/search_log.tsv', log); return P
    note = lambda o: (re.findall(r'--release still needs (\d+) of the 7 source classes: ([\w, -]+) \(([^)]*)\)', o) or [None])[0]
    for n, log, k in (('absent', None, 7), ('empty', head, 7), ('started', one, 6), ('complete', full, 0)):
        P = proj(n, log); st = [run(GMK, 'stage', 'check', s, '--root', P) for s in ('S0', 'S1')]; rc, o = run(GMK, 'check', '--root', P); say[n] = note(st[0][1])
        chk(f'{n} log: S0 and S1 PASS, ' + (f'both name the {k} classes still missing' if k else 'nothing to name'), all(r == 0 for r, _ in st) and all((note(x) or ('0',))[0] == str(k) for _, x in st), st)
        chk(f'{n} log: `check` says the same words and does not stop on them', note(o) == say[n] and not re.search('(?m)^search_log .*FAIL', o), re.findall('(?m)^search_log.*', o))
        o = run(GMK, 'check', '--root', P, '--release')[1]; ln = ' '.join(re.findall('(?m)^search_log.*', o)); chk(f'NEG --release, {n} log: ' + ('FAIL' if k else 'PASS'), ('FAIL' in ln and 'no row in search_log.tsv' in ln) if k else re.search(r'row\(s\): PASS', ln), ln)
    chk('empty and started: the same sentence', say['absent'] and say['empty'] == say['absent'] and say['started'] and say['started'][2] == say['empty'][2], say)
    ev = one.splitlines()[-1].split('\t')[5]; P = proj('wrong', one); put(f'wrong/{ev}', 'edited afterwards\n')
    for s in ('S0', 'S1'): rc, o = run(GMK, 'stage', 'check', s, '--root', P); chk(f'NEG evidence with a wrong sha: {s} FAILs at once', rc == 1 and (s == 'S1' or 'evidence sha mismatch' in o), (rc, o))
    rc, o = run(GMK, 'check', '--root', P); chk('NEG ... and `check`', re.search('(?m)^search_log .*FAIL .*sha mismatch', o), re.findall('(?m)^search_log.*', o))
    P = proj('bin', head)
    with open(os.path.join(P, 'sources', 'search_log.tsv'), 'wb') as f:
        f.write(b'\xff\xfe\x00')
    rc, o = run(GMK, 'stage', 'check', 'S0', '--root', P); chk('NEG a log nobody can read: S0 FAILs', rc == 1 and 'not readable' in o, (rc, o))


def tolerance():
    """op-compare: no rule for the voltages a maker prints as typical, the tolerance was free"""
    net = put('t/a.net', '.section MAIN 1\nR1 R 10k 1=V+ 2=A\nR2 R 10k 1=A 2=0V\nR3 R 99k 1=V+ 2=B\nR4 R 1k 1=B 2=0V\n'); mp = put('t/m.tsv', 'V+\t-\tt\tFIXTURE\t20\n')
    go = lambda rows, *a: run(S1, 'op-compare', net, put('t/tp.tsv', rows), '--map', mp, *a)
    rc, o = go('node\texpected_v\nA\t10.4\nB\t0.28\n'); chk('no tolerance given: 5 %, at least 0.1 V, and the rule is printed', rc == 0 and 'tol 0.5200 V' in o and 'tol 0.1000 V' in o and re.search(r'max\(0\.1 V, 5 %\)', o), (rc, o))
    for w, r in (('6 % off', 'A\t10.6'), ('0.11 V off at a low voltage', 'B\t0.31')): rc, o = go(f'node\texpected_v\n{r}\n'); chk(f'NEG {w}: FAIL', rc == 1 and 'FAIL op-compare' in o, (rc, o))
    for w, r, a in (('--tol', 'A\t10.4', ('--tol', '0.1')), ('--rel', 'A\t10.4', ('--rel', '0.01'))): rc, o = go(f'node\texpected_v\n{r}\n', *a); chk(f'NEG {w} given: it decides, no rule printed', rc == 1 and '5 %' not in o, (rc, o))
    rc, o = go('node\texpected_v\ttol_v\nA\t10.4\t0.1\n'); chk('NEG tol_v of the row decides', rc == 1 and 'tol 0.1000 V' in o, (rc, o))


def scope():
    """bom-diff refused a part of the netlist that the parts list does not hold and did not say what to do"""
    net = put('s/a.net', '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR9 R 85 1=OUT 2=0V\n'); bom = put('s/BOM.csv', 'refs,value_as_printed,source\nR1,10k,l1\n')
    rc, o = run(S1, 'bom-diff', net, bom, '--board', 'MAIN'); chk('not in the parts list: still FAIL, and the row to add is written out', rc == 1 and re.search(r'R9: in netlist.*missing in BOM.*BOM\.csv.*refs=R9 value_as_printed=85 source=<', o), (rc, o))
    rc, o = run(S1, 'bom-diff', net, bom, '--board', 'MAIN', '--ignore-file', put('s/scope.tsv', 'R9 DCR of the transformer\n')); chk('put into scope.tsv: still FAIL, the message names the way out', rc == 1 and re.search(r'scope\.tsv line 1: R9 .*BOM\.csv', o), (rc, o))
    put('s/BOM.csv', 'refs,value_as_printed,source\nR1,10k,l1\nR9,85,sch_revD p1\n'); rc, o = run(S1, 'bom-diff', net, bom, '--board', 'MAIN'); chk('the row as told: PASS', rc == 0, (rc, o))


def heat():
    """a transistor at 1.4 W ran on a card of 27 C and nothing said so"""
    lib = put('h/m.lib', '* gmk: UNVERIFIED src=t\n.MODEL QN NPN (IS=1e-14 BF=100)\n* gmk: UNVERIFIED src=t\n.MODEL QP PNP (IS=1e-14 BF=100)\n* gmk: UNVERIFIED src=t\n.MODEL JN NJF (VTO=-2 BETA=5e-3 LAMBDA=0)\n* gmk: UNVERIFIED src=t\n.MODEL DN D (IS=1e-14 N=1 BV=10 IBV=1e-3)\n* gmk: UNVERIFIED src=t\n.MODEL Z5V1 D (IS=8.180065e-13 N=1.3183259 RS=3.8881328e-05 BV=5.1064 IBV=0.003834079 NBV=8.7182662)\n* gmk: UNVERIFIED src=t\n.MODEL OA OPAMP (A0=1e5 GBW=1e6)\n.SUBCKT OTHER 1 2\nDX1 1 2 DN\n.ENDS\n'); mp = put('h/m.tsv', 'V+\t-\tt\tFIXTURE\t30\n')
    net = lambda n, k: put(f'h/{n}.net', f'.section MAIN 1\nRB R {430 * k:g}k 1=V+ 2=B\nQ6 NPN QN C=V+ B=B E=E\nRE R {100 * k:g} 1=E 2=0V\nRP R {430 * k:g}k 1=0V 2=BP\nQ7 PNP QP C=0V B=BP E=EP\nRF R {100 * k:g} 1=EP 2=V+\nJ1 NJF JN D=V+ G=0V S=S\nRS R {10 * k:g} 1=S 2=0V\nRD R {100 * k:g} 1=V+ 2=K\nD1 ZENER DN A=0V K=K\nRZ R {100 * k:g} 1=V+ 2=KZ\nD2 ZENER Z5V1 A=0V K=KZ\n')
    hot, cool = net('hot', 1), net('cool', 1000); want = {}
    for eng in ('spice', 'dk'):
        rc, o = run(GMK, eng, 'op', hot, '--models', lib, '--map', mp); w = (re.findall(r'(?m)^# WARN .*25-27 C.*', o) or [''])[0]; got = want[eng] = dict(re.findall(r'\b([QJD]\d) (\d+\.\d+) W', w))
        chk(f'{eng} op: the hot parts by name with their watts, rc 0', rc == 0 and set(got) == {'Q6', 'Q7', 'J1', 'D1', 'D2'} and '200 C/W' in w, (rc, o))
        rc, o = run(GMK, eng, 'op', cool, '--models', lib, '--map', mp); chk(f'NEG {eng} op: the same circuit at milliwatts prints nothing', rc == 0 and '25-27 C' not in o, (rc, o))
        rc, o = run(GMK, eng, 'op', hot, '--models', lib, '--map', mp, '--print', 'E'); chk(f'{eng} op --print: said too, the voltage lines unchanged', rc == 0 and '25-27 C' in o and len(re.findall(r'(?m)^v\(', o)) == 1, (rc, o))
    v = dict(re.findall(r'(?m)^(\w+),([-\d.e+]+)$', run(GMK, 'dk', 'op', hot, '--models', lib, '--map', mp)[1])); g = lambda n: float(v[n]); ib = (30 - g('B')) / 430e3
    hand = dict(Q6=(30 - g('E')) * (g('E') / 100 - ib) + (g('B') - g('E')) * ib, J1=(30 - g('S')) * g('S') / 10, D1=g('K') * (30 - g('K')) / 100, D2=g('KZ') * (30 - g('KZ')) / 100, Q7=g('EP') * (30 - g('EP')) / 100)
    chk('both solvers agree with volts x amps from the resistors, 2 %', all(want[e].get(r) and abs(float(want[e][r]) - x) < 0.02 * x + 0.006 for e in want for r, x in hand.items()), (want, hand))


ROWS = dict(coverage=coverage, tolerance=tolerance, scope=scope, heat=heat)
for n_ in sys.argv[2:] or ROWS: print(n_ + ': ' + ROWS[n_].__doc__); ROWS[n_]()
print(f'=> {"FAIL" if bad else "PASS"} ({bad} failed)'); sys.exit(1 if bad else 0)
