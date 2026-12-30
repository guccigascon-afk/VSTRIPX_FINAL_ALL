#!/usr/bin/env python3
"""Hand-work rows of the MP566 trial of 25/12 (kit 10f8ed6), one check per row: the step that needed a hand must now run by itself.
usage: python3 -X utf8 -I tests/test_exam_rows.py tools/gmk.py [row ...]   rc 0 = all pass."""
import hashlib, os, re, shutil, subprocess, sys, tempfile
GMK = os.path.abspath(sys.argv[1]); KIT = os.path.dirname(os.path.dirname(GMK)); bad = 0; TD = tempfile.mkdtemp(prefix='gmk_rows_')
def chk(what, ok, got=''):
    global bad; bad += not ok; print(f'  {"PASS" if ok else "FAIL"}  {what}' + ('' if ok else f'\n        got: {str(got)[-900:]}'))
def gmk(*a, cwd=TD, t=600): r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', cwd=cwd, timeout=t); return r.returncode, r.stdout + r.stderr
def put(p, s, mode='w'):
    p = os.path.join(TD, p); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, mode, **({} if 'b' in mode else {'encoding': 'utf-8', 'newline': '\n'})) as f: f.write(s)
    return p
def sha(p):
    if not os.path.isfile(p):
        return '-'
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def sources_add():
    """S0: a drawing downloaded somewhere else is copied into sources/ by the kit"""
    P = os.path.join(TD, 'p'); gmk('sources', 'init', '--root', P); a = put('dl/sch.pdf', b'%PDF-1.4 drawing', 'wb')
    def man():
        with open(os.path.join(P, 'sources', 'manifest.tsv'), encoding='utf-8') as f:
            return f.read()
    C = os.path.join(P, 'sources', 'sch.pdf')
    rc, o = gmk('sources', 'add', 'sch', a, '--page', '1', '--drawing', '--root', P)
    chk('--drawing of a file outside the project: rc 0, copied, the manifest names the copy', rc == 0 and os.path.isfile(C) and sha(C) == sha(a) and re.search(r'(?m)^sch\tdrawing\tsources/sch\.pdf\t', man()), (rc, o))
    rc, o = gmk('sources', 'add', 'sch', a, '--page', '1', '--drawing', '--root', P); chk('the same command again: rc 0, still one row', rc == 0 and len(re.findall(r'(?m)^sch\t', man())) == 1, (rc, o))
    b = put('dl/ds.pdf', b'%PDF-1.4 datasheet', 'wb'); rc, o = gmk('sources', 'add', 'ds', b, '--page', '2', '--root', P); chk('a datasheet outside the project is copied too', rc == 0 and '\tsources/ds.pdf\t' in man(), (rc, o, man()))
    c = put('dl2/sch.pdf', b'%PDF-1.4 another drawing', 'wb'); h = sha(C); rc, o = gmk('sources', 'add', 'sch2', c, '--page', '1', '--drawing', '--root', P)
    chk('NEG another file of the same name: refused, the first copy untouched', rc == 1 and 'sources/sch.pdf' in o and sha(C) == h and 'sch2' not in man(), (rc, o))
    put('p/netlist/A.net', '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n'); rc, o = gmk('sources', 'add', 'n', 'netlist/A.net', '--page', '1', '--drawing', '--root', P)
    chk('NEG a file of the project itself is still refused, not copied', rc == 1 and 'outside sources/' in o and not os.path.exists(os.path.join(P, 'sources', 'A.net')), (rc, o))
    d = put('dl/A.net', '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\n'); rc, o = gmk('sources', 'add', 'n', d, '--page', '1', '--drawing', '--root', P)
    chk('NEG a copy of the netlist kept outside: refused, nothing left in sources/', rc == 1 and not os.path.exists(os.path.join(P, 'sources', 'A.net')), (rc, o))


def zener_pair():
    """S1: two back-to-back zeners: ngspice stopped with 'Timestep too small' (no capacitance at the node between them)"""
    lib = put('z/m.lib', '* gmk: UNVERIFIED src=t\n.MODEL Z5V1 D (IS=8.180065e-13 N=1.3183259 RS=3.8881328e-05 BV=5.1064 IBV=0.003834079 NBV=8.7182662)\n* gmk: UNVERIFIED src=t\n.MODEL ZCJ D (IS=8.180065e-13 N=1.3183259 RS=3.8881328e-05 BV=5.1064 IBV=0.003834079 NBV=8.7182662 CJO=168p VJ=1.55 M=.853)\n')
    net = lambda m: put(f'z/{m}.net', f'.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nD1 ZENER {m} A=OUT K=DZ\nD2 ZENER {m} A=0V K=DZ\nRL R 100k 1=OUT 2=0V\n')
    rc, o = gmk('spice', 'thd', net('Z5V1'), '--models', lib, '--in', 'IN', '--out', 'OUT', '--f', '1000', '--levels', '0,20'); chk('spice thd of two back-to-back zeners without CJO runs', rc == 0 and 'Timestep' not in o, (rc, o))
    deck = lambda m: gmk('spice', 'deck', net(m), '--models', lib, '--in', 'IN', '--out', 'OUT')[1]
    zf = re.search(r'(?im)^\.model D1_ZF .*$', deck('ZCJ')); chk('a card with CJO keeps it when the kit splits the diode', zf and all(t in zf.group(0).upper() for t in ('CJO=1.68E-10', 'VJ=1.55', 'M=0.853')), zf and zf.group(0))
    rc, o = gmk('audit-diff', net('Z5V1'), '--models', lib, '--in', 'IN', '--out', 'OUT', '--levels', '0,20'); chk('audit-diff of the same pair: PASS (dk and ngspice still agree)', rc == 0 and '=> PASS audit-diff' in o, (rc, o))


def open_node():
    """S3: a node that only touches a header and an open contact is in no ngspice deck: audit-diff called the correct circuit FAIL"""
    n = put('o/a.net', '.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\nRB R 1k 1=V+ 2=B\nRC R 1k 1=B 2=0V\nCN2 HEADER SIL_2 1=DI 2=0V\nSW1 SWITCH SPDT C=OUT HI=B LO=DI\n'); m = put('o/m.tsv', 'net:V+\tfixture\t10\tt\n')
    go = lambda *a: gmk('audit-diff', n, '--map', m, '--in', 'IN', '--out', 'OUT', '--levels', '0', *a)
    rc, o = go('--set', 'SW1=HI'); chk('contact open: not compared, named, PASS', rc == 0 and re.search(r'(?m)^DI .*not in the circuit at this --set', o) and '=> PASS audit-diff' in o, (rc, o))
    rc, o = go('--set', 'SW1=LO'); chk('contact closed: the node is compared', rc == 0 and re.search(r'(?m)^DI +-?\d', o), (rc, o))
    rc, o = gmk('spice', 'op', n, '--map', m, '--set', 'SW1=HI', '--print', 'B,TYPO'); chk('NEG a name that is not in the netlist still FAILs', rc == 1 and 'TYPO' in o, (rc, o))
    rc, o = gmk('spice', 'op', n, '--map', m, '--set', 'SW1=HI', '--print', 'DI'); chk('NEG no node left to read: FAIL', rc == 1, (rc, o))
    src = os.path.join(TD, 'k'); shutil.copytree(KIT, os.path.join(src, 'kit'), ignore=shutil.ignore_patterns('__pycache__')); s = os.path.join(src, 'kit', 'tools', 'gmk', 'spice.py')
    with open(s, encoding='utf-8') as f:
        t = f.read()
    put('k/kit/tools/gmk/spice.py', t.replace("print(l.strip())", "print(l.strip() if not l.strip().lower().startswith('v(b)') else '')", 1))
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', os.path.join(src, 'kit', 'tools', 'gmk.py'), 'audit-diff', n, '--map', m, '--in', 'IN', '--out', 'OUT', '--levels', '0', '--set', 'SW1=HI'], capture_output=True, text=True, encoding='utf-8', cwd=TD)
    chk('NEG a node of the deck whose voltage is lost: FAIL', t.count('print(l.strip())') >= 1 and r.returncode == 1 and re.search(r'(?m)^B .*FAIL', r.stdout), (r.returncode, r.stdout + r.stderr))


def fit_physical():
    """S2: `anchor fit-physical` measured all nine target rows at every step (9 minutes, cut off, nothing printed); only the fit rows steer it"""
    sys.path.insert(0, os.path.dirname(GMK)); import contextlib, io, gmk.anchor as A
    n = put('f/a.net', '.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\nT1 XFMR 1:1 P_TOP=OUT P_BOTTOM=0V S_TOP=S S_BOTTOM=0V\nR3 R 100k 1=S 2=0V\n'); put('f/sources/manifest.tsv', '# id\n'); seen = []; real = A.evaluate_anchor
    row = lambda i, role, f, t: f'{i}\tfr_db\t{role}\tf={f};ref_f=1000\t-\t{t}\t0.5\tds_onsemi_1n5221b\tservice_manual\tx\n'
    t = put('f/t.tsv', row('T1', 'fit', 20, -3.0) + ''.join(row(f'H{k}', 'holdout', f, 0) for k, f in enumerate((500, 2000, 5000))))
    def spy(*a): r = real(*a); seen.append([x['role'] for x in r['results']] or r['errors']); return r
    A.evaluate_anchor = spy; o, e = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e): A._cmd_anchor_fit_physical([n, '--targets', t, '--bounds', 'T1_LM=0.5:20', '--root', os.path.join(TD, 'f'), '--in', 'IN', '--out', 'S', '--maxiter', '12'])
    except SystemExit: pass
    finally: A.evaluate_anchor = real
    chk('every step measures the fit row only; the last one measures all', len(seen) > 5 and all(r == ['fit'] for r in seen[:-1]) and sorted(seen[-1]) == ['fit', 'holdout', 'holdout', 'holdout'], seen[:2] + seen[-1:])
    chk('it prints where it is', len(re.findall(r'(?m)^# step \d+', e.getvalue())) > 5, e.getvalue()); chk('the answer still comes out with the holdout rows', 'fitted=' in o.getvalue() and 'holdout=3' in o.getvalue(), o.getvalue()); print(o.getvalue()) if '-v' in sys.argv else None


def model_gap():
    """a MODEL GAP line written once hid every later gap (independent check of 25/12): the figures of this report must be in it"""
    sys.path.insert(0, os.path.dirname(GMK)); from gmk.gate.commands import gap_unwritten
    v = 'x\n=> MODEL GAP audit-diff: solver PASS; the full cards differ at FR 20000 Hz: gain 2.113 dB | +0 dBu: gain 0.007 dB, harmonics 2.51 dB\n'
    for what, led, want in (('an old line about something else', '- MODEL GAP: H2 5.0 dB (recorded)\n', ['2.113', '2.51']), ('only one of two', '- MODEL GAP: 20 kHz 2.113 dB\n', ['2.51']), ('both, rounded', '- MODEL GAP: FR 20 kHz 2.11 dB; 0 dBu harmonics 2.5 dB: CJO\n', []), ('the figures on a line that is no MODEL GAP', '2.113 2.51\nMODEL GAP: see above\n', ['2.113', '2.51']), ('nothing', '', ['2.113', '2.51'])):
        got = gap_unwritten(v, led); chk(f'{what}: asks for {want or "nothing"}', got == want, got)
    chk('a verdict without figures needs the word only', gap_unwritten('=> MODEL GAP audit-diff: solver PASS\n', '- MODEL GAP: noted\n') == [] and gap_unwritten('=> MODEL GAP audit-diff: solver PASS\n', '') != [])


ROWS = [sources_add, zener_pair, open_node, fit_physical, model_gap]
for f in ROWS:
    if not [a for a in sys.argv[2:] if a != '-v'] or f.__name__ in sys.argv[2:]: print(f'== {f.__name__}: {f.__doc__}'); f()
shutil.rmtree(TD, ignore_errors=True); print(f'=> {"FAIL" if bad else "PASS"} ({bad} failed)'); sys.exit(1 if bad else 0)
