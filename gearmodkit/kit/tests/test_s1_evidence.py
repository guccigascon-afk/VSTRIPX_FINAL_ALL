"""E1 H6 (audit 2512): `check --release` and `stage check S1` said nothing when bom-diff, netgen-lvs, op-compare, audit-mutate or audit-diff was missing; a drawing with R5 = 10k and a netlist with 1k was FROZEN.
Each one that is missing is named with the command that makes it; the reference project, which has them all, passes."""
import hashlib, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(KIT, 'tools')); GMK = os.path.join(KIT, 'tools', 'gmk.py'); S1 = os.path.join(KIT, 'tools', 'extra', 's1_check.py')
REF = os.path.join(KIT, '..', 'fixtures', 'handwritten_ref'); bad = []
for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')

def chk(name, ok, o=''):
    print(f'  {"PASS" if ok else "FAIL"}  {name}' + ('' if ok else f'\n{str(o)[-1500:]}'), flush=True)
    if not ok: bad.append(name)
def run(tool, *a, cwd=None, env=None):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', tool, *a], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300, cwd=cwd, env=env); return r.returncode, r.stdout + r.stderr
def rd(*f):
    with open(os.path.join(*f), encoding='utf-8') as fh:
        return fh.read()
def wr(t, *f):
    with open(os.path.join(*f), 'w', encoding='utf-8') as fh:
        fh.write(t)
def sub(p, a, b, *f):
    t = rd(p, *f); assert re.search(a, t, re.M), a; wr(re.sub(a, lambda m: b, t, flags=re.M), p, *f)
rows = lambda o: {m.group(1): m.group(2) for m in re.finditer(r'^S1 (\S+)\s+(.*)$', o, re.M)}

with tempfile.TemporaryDirectory(prefix='gmk_s1ev_') as td:
    def proj(): p = os.path.join(td, 'P'); shutil.rmtree(p, ignore_errors=True); shutil.copytree(REF, p); return p
    release = lambda p: run(GMK, 'check', '--root', p, '--release')
    p = proj(); rc, o = release(p); r = rows(o)
    chk('the reference project has all five: PASS, each one has its line', all(r.get(k, '').startswith('PASS') for k in ('bom-diff', 'netgen', 'audit-mutate', 'audit-diff')) and r.get('op-compare', '').startswith('NOT RUN: NONE ') and not [l for l in o.splitlines() if 'FAIL' in l and not l.startswith(('=>', 'kit '))], o)
    rc, o = run(GMK, 'stage', 'check', 'S1', '--root', p); chk('... and stage check S1 passes', rc == 0, o)

    # each one missing: named, with what to do; at a plain check it is said and does not block; S1 asks for its own three
    GONE = {'bom-diff': (lambda: sub(p, r'^- bom_args:.*\n', '', 'DECISIONS.md'), 'bom_args:', True), 'netgen': (lambda: os.remove(os.path.join(p, 'tests', 'netgen_ref.txt')), 's1_check.py lvs ', True),
            'op-compare': (lambda: sub(p, r'^- op_args:.*\n', '', 'DECISIONS.md'), 'op_args:', True), 'audit-diff': (lambda: os.remove(os.path.join(p, 'tests', 'audit_diff_ref.txt')), 'gmk.py audit-diff', False)}
    for k, (gone, say, s1) in GONE.items():
        p = proj(); gone(); rc, o = release(p); r = rows(o); chk(f'no {k}: --release FAILs and names it', rc == 1 and r.get(k, '').startswith('FAIL') and say in r[k], o)
        chk(f'no {k}: the others are judged as before, and it is said once', [x for x in r if r[x].startswith('FAIL')] == [k] and 'stage S1' not in o, o)
        rc, o = run(GMK, 'check', '--root', p); chk(f'no {k}: a plain check says NOT RUN', rows(o).get(k, '').startswith('NOT RUN'), o)
        rc, o = run(GMK, 'stage', 'check', 'S1', '--root', p); chk(f'no {k}: stage check S1 ' + ('FAILs and names it' if s1 else 'does not ask for it (S3)'), (rc == 1 and k in o and say in o) if s1 else rc == 0, o)

    # the audit: R5 is 10k on the drawing (and in the list typed from it), 1k in the netlist
    p = proj(); sub(p, r'^(R5\s+R\s+)10k', 'R5  R     1k ', 'netlist', 'REF.net'); rc, o = run(GMK, 'lock', 'netlist/REF.net', '--name', 'x', '--note', 'test', '--root', p)
    rc, o = release(p); r = rows(o); chk('R5 10k on the drawing, 1k in the netlist: blocked by bom-diff, the part is named', rc == 1 and r['bom-diff'].startswith('FAIL') and 'R5' in r['bom-diff'], o)

    p = proj(); shutil.copy(os.path.join(p, 'netlist', 'REF.net'), os.path.join(p, 'netlist', 'REF_R2.net')); sub(p, r'^(R5\s+R\s+)10k', 'R5  R     22k', 'netlist', 'REF_R2.net'); rc, o = run(GMK, 'lock', 'netlist/REF_R2.net', '--name', 'r2', '--note', 'mod: less level', '--root', p); assert rc == 0, o
    rc, o = release(p); r = rows(o); chk('a mod (r2 locked after r1): bom-diff and netgen judge the netlist of the drawing, and say which', r['bom-diff'].startswith('PASS') and 'REF.net' in r['bom-diff'] and r['netgen'].startswith('PASS'), o)
    chk('... the audit-diff of r1 does not cover r2', r['audit-diff'].startswith('FAIL') and 'STALE' in r['audit-diff'], o)

    # the commands in the FAIL lines run as they are printed, from the folder of the project, and what they write is accepted
    p = proj(); os.remove(os.path.join(p, 'tests', 'audit_diff_ref.txt')); os.remove(os.path.join(p, 'tests', 'netgen_ref.txt')); shutil.copy(os.path.join(p, 'sources', 'REF_read2.net'), os.path.join(p, 'sources', 'read2.net')); rc, o = release(p); r = rows(o)
    for k in ('audit-diff', 'netgen') if os.name != 'nt' and shutil.which('netgen-lvs') else ('audit-diff',):
        c = next((c for c in re.findall(r'`([^`]+)`', r[k]) if 'python3 ' in c), ''); q = subprocess.run(c, shell=True, cwd=p, capture_output=True, text=True, timeout=300); chk(f'the {k} command of the FAIL line runs as printed', bool(c) and '<' not in c and q.returncode == 0, (c, q.stdout[-300:], q.stderr[-600:]))
        rc, o = release(p); chk(f'... and the gate takes what it wrote', rows(o)[k].startswith('PASS'), o)

    # NONE + reason: for what the outside world may not give (test points, netgen on this computer); never for the values and never silent
    for k, key, line, ok in (('op-compare', 'op_args', 'NONE the maker prints no voltages', True), ('op-compare', 'op_args', 'NONE', False), ('netgen', 'netgen', 'NONE netgen-lvs does not run on this computer', True), ('netgen', 'netgen', 'NONE', False), ('bom-diff', 'bom_args', 'NONE no parts list', False)):
        p = proj(); os.remove(os.path.join(p, 'tests', 'netgen_ref.txt')) if k == 'netgen' else sub(p, rf'^- {key}:.*\n', '', 'DECISIONS.md'); sub(p, r'^- schematic:', f'- {key}: {line}\n- schematic:', 'DECISIONS.md')
        rc, o = release(p); r = rows(o); chk(f'`{key}: {line}` -> ' + ('NOT RUN, said' if ok else 'FAIL'), (r[k].startswith('NOT RUN: ' + line) and '=> PASS' in o) if ok else r[k].startswith('FAIL'), o)

    # the evidence must be of this netlist and of a second reading
    NG = ('tests', 'netgen_ref.txt')
    for name, a, b, say in (('a netgen report of another netlist', r'^# netlist netlist/REF\.net sha256 \w+', '# netlist netlist/REF.net sha256 00000000', 'not a locked netlist'), ('a report that does not match', r'^Result: .*', 'Result: Netlists do not match.', 'do not match'),
                            ('a netlist compared with itself', r'^# netlist (\S+read2\S*) sha256 \w+', '# netlist netlist/REF.net sha256 ' + re.search(r'^# netlist netlist/REF\.net sha256 (\w+)', rd(REF, *NG), re.M).group(1) if os.path.isfile(os.path.join(REF, *NG)) else '', 'itself')):
        p = proj(); sub(p, a, b, *NG); rc, o = release(p); r = rows(o); chk(f'{name} -> FAIL, said', r['netgen'].startswith('FAIL') and say in r['netgen'], o)
    p = proj(); sub(p, r'^\Z', '# read again\n', 'sources', 'REF_read2.net'); rc, o = release(p); chk('the second reading changed after the report -> FAIL', rows(o)['netgen'].startswith('FAIL'), o)
    # audit R, H6: the output of read2 plus one newline passed as both readings; an unfinished reading passed
    HD = '# second reading by s1_check.py read2, x.pdf sha256 00000000'; pin = lambda l: ' '.join(l.split()[:3] + l.split()[:2:-1])      # the pins of a row in another order
    def pair(p, first, second):
        """both files written, first one locked, the report made to fit them"""
        for f, t in (('netlist/REF.net', first), ('sources/REF_read2.net', second)):
            old = re.search(rf'^# netlist {re.escape(f)} sha256 (\w+)', rd(p, *NG), re.M).group(1); wr(t, p, f); new = hashlib.sha256(t.encode()).hexdigest(); sub(p, old, new[:8], *NG); d = rd(p, 'DECISIONS.md'); assert f[0] == 's' or old in d; wr(re.sub(old + r'\w*', lambda m: new[:len(m[0])], d), p, 'DECISIONS.md')
    net, sec = rd(REF, 'netlist', 'REF.net'), rd(REF, 'sources', 'REF_read2.net'); rows_ = [l.split('#')[0].rstrip() for l in net.splitlines() if l.strip() and l.lstrip()[0] not in '#.']; again = '# my own reading\n.section MAIN 1\n' + '\n\n'.join(map(pin, rows_[::-1])) + '  # last\n'
    CASES = (('both carry the header of read2', HD + '\n' + net, HD + '\n\n' + sec, 'both'), ('the same but for blanks, comments and order', net, again, 'same'), ('the second one is INCOMPLETE', net, HD + ': INCOMPLETE, 1 EYE point(s)\n' + sec, 'INCOMPLETE'), ('the first one is INCOMPLETE', HD + ': INCOMPLETE, 2 EYE point(s)\n' + net, sec, 'INCOMPLETE'),
             ('control: one by read2, one by hand', net, HD + '\n' + sec, ''))
    for name, x, y, say in CASES:
        p = proj(); pair(p, x, y); rc, o = release(p); r = rows(o); chk(f'gate netgen: {name} -> ' + ('FAIL, said' if say else 'PASS'), (r['netgen'].startswith('FAIL') and say in r['netgen']) if say else r['netgen'].startswith('PASS'), r['netgen'])
        if shutil.which('netgen-lvs'): wr(x, td, 'x1.net'); wr(y, td, 'x2.net'); rc, o = run(S1, 'lvs', 'x1.net', 'x2.net', '--save', 'x.txt', cwd=td); chk(f'lvs: {name} -> rc {int(bool(say))}', rc == int(bool(say)) and (not say or re.search(f'(?m)^FAIL lvs: .*{say}', o)) and os.path.exists(os.path.join(td, 'x.txt')) == (not say), (rc, o))
    p = proj(); sub(p, r'^# netlist .*', '# netlist netlist/REF.net sha256 00000000', 'tests', 'audit_diff_ref.txt'); rc, o = release(p); chk('audit-diff of another netlist -> FAIL', rows(o)['audit-diff'].startswith('FAIL') and 'netlist' in rows(o)['audit-diff'], o)
    p = proj(); wr('node\texpected_v\ttol_v\nOUT\t1.0\t0.1\n', p, 'tp.tsv'); sub(p, r'^- op_args:.*', '- op_args: tp.tsv --models spice/models.lib --map sync_map.tsv --gnd 0V', 'DECISIONS.md'); rc, o = release(p); chk('op-compare is run by the gate: a wrong voltage -> FAIL OUT', rows(o)['op-compare'].startswith('FAIL') and 'OUT' in rows(o)['op-compare'], o)

    # a netlist with a board name, asked without --board: a part that the list marks dnp is named as such (audit-mutate M15 escaped, so an honest project without `- board:` was refused)
    wr('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 10k 1=OUT 2=0V\n', td, 'dnp.net'); wr('refs,value,status,qty\nR1,1k,fitted,1\nR2,10k,dnp,0\n', td, 'dnp.csv')
    rc, o = run(S1, 'bom-diff', 'dnp.net', 'dnp.csv', cwd=td); chk('bom-diff without --board: R2 dnp in the list, present in the netlist -> said', rc == 1 and 'R2: dnp in BOM but present' in o, (rc, o))
    rc, o = run(os.path.join(KIT, 'tools', 'extra', 'audit_mutate.py'), 'audit-mutate', 'dnp.net', cwd=td); chk('audit-mutate without --board on a netlist that names its board: 20/20', rc == 0 and '20/20' in o, (rc, o))

    # a machine of two boards (the TS500 of the kit): audit-mutate is run on each of them, with or without a `- board:` line in the Gate
    from gmk.gate.s1_gate import s1_evidence
    G5 = os.path.join(KIT, '..', 'fixtures', 'ts500_golden'); TWO = sorted({l.split()[1] for l in rd(G5, 'netlist', 'TS500.net').splitlines() if l.startswith('.section ')})
    for cfg in ({}, {'board': TWO}): got = s1_evidence(G5, cfg, '', 'netlist/TS500.net', ('audit-mutate',)); chk(f'two boards, Gate board: {" ".join(cfg.get("board", ["(none)"]))}: audit-mutate PASS, both named', len(TWO) == 2 and got[0][1] == 'PASS' and all(b in got[0][2] for b in TWO), got)

    # MP566 on f162dc7: three things of the new gate that only made hand work
    p = proj(); sub(p, r'^J1,IO,1\n', '', 'sources', 'BOM.csv'); rc, o = release(p); chk('J1 EDGE, the edge of the model that the kit itself asks for, is on no parts list: no FAIL', rows(o)['bom-diff'].startswith('PASS'), o)
    p = proj(); sub(p, r'^R5,10k,1', 'R5,Metal film 10k 1%,1', 'sources', 'BOM.csv'); rc, o = release(p); chk('control: a value in other words is a FAIL', rows(o)['bom-diff'].startswith('FAIL') and 'R5' in rows(o)['bom-diff'], o)
    sub(p, r'^- bom_args:.*', '- bom_args: sources/BOM.csv --allow "R5:10k=Metal film 10k 1%"', 'DECISIONS.md'); rc, o = release(p); chk('--allow with spaces, in quotes, on the Gate line', rows(o)['bom-diff'].startswith('PASS'), o)
    p = proj(); sub(p, r'^- op_args:.*', "- op_args: NONE the maker doesn't print them", 'DECISIONS.md'); rc, o = release(p); chk('... an apostrophe in a reason breaks nothing', rows(o)['op-compare'].startswith('NOT RUN: NONE the maker doesn'), o)

    # E1 H2 again: an audit-diff that nobody cites is found wherever the project lies
    for d, extra, say in (('amp [v2]', '=> FAIL audit-diff (1 row(s) above tolerance)', '=> FAIL audit-diff on disk'), ('superseded/amp', '=== LAYER 1B: FR ===\nSKIPPED: x\n=> PASS audit-diff', 'LAYER 1B SKIPPED')):
        q = os.path.join(td, 'where', d); shutil.rmtree(q, ignore_errors=True); shutil.copytree(REF, q); os.makedirs(os.path.join(q, 'evidence')); wr('=== LAYER 1A ===\n' + extra + '\n', q, 'evidence', 'audit_diff_x.txt')
        rc, o = release(q); chk(f'a bad audit-diff in a project at {d} is named', say in o and 'evidence/audit_diff_x.txt' in o, o)

    # the tool: two readings of one drawing; the names of the nets are free, values may be written in two ways
    A = '.section MAIN 1\nR1 R 4k7 1=IN 2=A\nC1 C 100n 1=A 2=0V\nQ1 NPN 2N3904 C=OUT B=A E=0V\nR2 R 1k 1=VCC 2=OUT\nJ1 EDGE IO 1=IN 2=OUT 3=0V 4=VCC\n'
    wr(A, td, 'a.net'); wr(A.replace('4k7', '4.7K').replace('100n', '0.1uF').replace('=A', '=N7').replace('1=IN 2=N7', '1=N7 2=IN'), td, 'same.net'); wr(A.replace('C=OUT B=A E=0V', 'C=0V B=A E=OUT'), td, 'ce.net'); wr(A.replace('4k7', '47k'), td, 'val.net'); wr(A.replace('2=0V\nQ1', '2=OUT\nQ1'), td, 'wire.net'); wr('R1 R\n', td, 'junk.net')
    if not shutil.which('netgen-lvs'): print('  SKIP  s1_check.py lvs: no netgen-lvs here')
    else:
        rc, o = run(S1, 'lvs', 'a.net', 'same.net', '--save', 'ng.txt', cwd=td); chk('lvs: other net names, turned resistor, 4k7 = 4.7K -> rc 0, report saved', rc == 0 and 'Result: Circuits match uniquely.' in o and rd(td, 'ng.txt').count('# netlist ') == 2 and '=> PASS' in rd(td, 'ng.txt'), (rc, o))
        for f, say in (('ce.net', 'NPN'), ('val.net', '47000'), ('wire.net', 'OUT')): rc, o = run(S1, 'lvs', 'a.net', f, cwd=td); chk(f'lvs: {f} -> rc 1', rc == 1 and '=> FAIL' in o and say in o and 'Traceback' not in o, (rc, o))
        rc, o = run(S1, 'lvs', 'a.net', 'junk.net', cwd=td); chk('lvs: a file that is no netlist -> rc 1, not a match', rc == 1 and 'Traceback' not in o and '=> PASS' not in o, (rc, o))
        rc, o = run(S1, 'lvs', 'a.net', 'a.net', cwd=td); chk('lvs: a file against itself -> refused', rc == 1 and 'itself' in o, (rc, o))
    rc, o = run(S1, 'lvs', 'a.net', 'same.net', cwd=td, env={**os.environ, 'PATH': os.path.join(td, 'empty')}); chk('lvs without netgen-lvs: rc 3, says what to install', rc == 3 and 'apt-get install netgen-lvs' in o and '=> PASS' not in o, (rc, o))
print('=> FAIL (%d)' % len(bad) if bad else '=> PASS'); sys.exit(1 if bad else 0)
