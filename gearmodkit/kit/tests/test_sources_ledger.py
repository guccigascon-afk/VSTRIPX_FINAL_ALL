#!/usr/bin/env python3
"""G1 test (C6 hole): web evidence carries its own body_sha, so a writer who edits the captured body can recompute body_sha and the row sha and `sources audit` stays green.
Fix under test: every kit capture (fetch/attach) also appends a chained line to sources/fetch_ledger.tsv; audit re-checks body_sha against it and verifies the chain.
Usage: test_sources_ledger.py <gmk.py>. No network: captures go through `sources attach` (tool=browser).
Checks: (1) attach -> FOUND, ledger line written, audit clean for the row; (2) FORGE (edit body + recompute body_sha in header + row sha) -> audit FAIL naming the ledger [the must-FAIL strike];
(3) naive edit (body only) still FAIL; (4) ledger line deleted for a row -> FAIL; (5) ledger line edited (body_sha swapped to the forged one, chain untouched) -> chain FAIL;
(6) honest second capture keeps audit clean; (7) a project with NO ledger, or a row older than it, FAILs unless DECISIONS has ACCEPT_SRC for that row (blind audit H7)."""
import hashlib, os, re, subprocess, sys, tempfile, shutil
G = os.path.abspath(sys.argv[1]); fails = []
sys.path.insert(0, os.path.join(os.path.dirname(G)))
from gmk.core import sha
def chk(n, ok):
    if not ok: fails.append(n)
t = tempfile.mkdtemp(); P = os.path.join(t, 'proj'); os.makedirs(P + '/sources')
with open(P + '/DECISIONS.md', 'w') as fh: fh.write('# Testgear 0.1\n')
def run(*a):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', G, *a, '--root', P], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=t, timeout=120); return r.returncode, r.stdout + r.stderr
def rowfail(o): return [l for l in o.splitlines() if l.startswith('FAIL row')]
def rd(p):
    if not os.path.isfile(p): return ''
    with open(p, encoding='utf8') as fh: return fh.read()
def wr(p, s):
    with open(p, 'w', encoding='utf8', newline='\n') as fh: fh.write(s)
Q = 'The MX400 output stage idles at twenty milliamps according to the builder'
LOREM = (Q + ', bias set with the trimmer. ') * 3 + ' '.join('filler%d' % i for i in range(900))
def attach(url):
    txt = t + '/page.txt'; wr(txt, LOREM + url)
    return run('sources', 'attach', 'web', url + '?kw=MX400', '--text', txt, '--quote', Q)
def forge(sid):
    ev = f'{P}/sources/ev/{sid}.txt'; raw = rd(ev); h, b = raw.split('\n# ---\n', 1)
    b = b.replace('twenty milliamps', 'forty milliamps', 1) + '\nINJECTED\n'
    h = re.sub(r'body_sha=[0-9a-f]{64}', 'body_sha=' + hashlib.sha256(b.encode('utf8')).hexdigest(), h); wr(ev, h + '\n# ---\n' + b)
    lp = P + '/sources/search_log.tsv'; L = rd(lp).splitlines()
    for i, l in enumerate(L):
        if l.startswith(sid + '\t'):
            c = l.split('\t'); c[6] = sha(ev); L[i] = '\t'.join(c)
    wr(lp, '\n'.join(L) + '\n')
try:
    rc, o = attach('https://x.example/a'); LG = P + '/sources/fetch_ledger.tsv'
    chk('1a attach rc 0', rc == 0)
    chk('1b ledger line written', os.path.isfile(LG) and 'S001' in rd(LG))
    rc, o = run('sources', 'audit'); chk('1c audit clean for an honest capture', not rowfail(o))
    keep = (rd(P + '/sources/ev/S001.txt'), rd(P + '/sources/search_log.tsv'), rd(LG))
    forge('S001')
    rc, o = run('sources', 'audit'); chk('2 FORGED body + recomputed body_sha + row sha -> row FAIL naming the ledger', any('ledger' in l and 'S001' in l for l in rowfail(o)))
    wr(P + '/sources/ev/S001.txt', keep[0]); wr(P + '/sources/search_log.tsv', keep[1])
    wr(P + '/sources/ev/S001.txt', keep[0] + 'x')
    rc, o = run('sources', 'audit'); chk('3 naive body edit -> row FAIL', bool(rowfail(o)))
    wr(P + '/sources/ev/S001.txt', keep[0])
    rc, o = run('sources', 'audit'); chk('3b restored -> clean again', not rowfail(o))
    attach('https://x.example/b')
    L = rd(LG).splitlines(); L = L or ['S001\tnone']; wr(LG, '\n'.join(l for l in L if not l.startswith('S001\t')) + '\n')
    rc, o = run('sources', 'audit'); chk('4 ledger line for S001 deleted -> row FAIL naming the ledger', any('ledger' in l and 'S001' in l for l in rowfail(o)))
    wr(LG, keep[2] if False else '\n'.join(L) + '\n')
    rc, o = run('sources', 'audit'); chk('4b ledger restored -> clean', not rowfail(o))
    L2 = [l.split('\t') for l in L if l.startswith('S001\t')]
    forge('S001'); nb = re.search(r'body_sha=([0-9a-f]{64})', rd(P + '/sources/ev/S001.txt')).group(1)
    out = []
    for l in rd(LG).splitlines():
        c = l.split('\t')
        if c[0] == 'S001': c = [x if not re.fullmatch(r'[0-9a-f]{64}', x) or x == c[-1] else nb for x in c]
        out.append('\t'.join(c))
    wr(LG, '\n'.join(out) + '\n')
    rc, o = run('sources', 'audit'); chk('5 ledger line edited to the forged sha, chain untouched -> FAIL naming the ledger', any('ledger' in l for l in rowfail(o)))
    shutil.rmtree(P + '/sources'); os.makedirs(P + '/sources')
    attach('https://x.example/c'); os.remove(LG)
    rc, o = run('sources', 'audit'); chk('7 no ledger file -> the row FAILs and names it', any('fetch_ledger.tsv' in l for l in rowfail(o)))
    attach('https://x.example/d'); rc, o = run('sources', 'audit'); chk('6 one honest capture later: it is clean, the row older than the ledger still FAILs', len(rowfail(o)) == 1 and 'S001' in rowfail(o)[0])
    wr(P + '/DECISIONS.md', '# Testgear 0.1\n- ACCEPT_SRC S001: page read by a person before the ledger existed\n'); rc, o = run('sources', 'audit'); chk('8 a person vouches for that row in DECISIONS -> clean', not rowfail(o))
except Exception as e:
    fails.append('crash: %r' % (e,))
print('FAIL: ' + ', '.join(fails) if fails else 'PASS test_sources_ledger (12 checks)'); sys.exit(1 if fails else 0)
