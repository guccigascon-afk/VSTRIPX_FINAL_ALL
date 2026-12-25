#!/usr/bin/env python3
"""Hand-work rows of the three blind rooms of 25/12 (MP573, TS500, 1176LN), S0: sources that come through a web connector. One function per behaviour, NEG = an input that must still be refused.
usage: python3 -X utf8 -I tests/test_sources_connector.py tools/gmk.py [row ...]   rc 0 = all pass. No network."""
import json, os, re, subprocess, sys, tempfile, zlib
GMK = os.path.abspath(sys.argv[1]); bad = 0; TD = tempfile.mkdtemp(prefix='gmk_conn_')
def chk(what, ok, got=''):
    global bad; bad += not ok; print(f'  {"PASS" if ok else "FAIL"}  {what}' + ('' if ok else f'\n        got: {str(got)[-900:]}'))
def gmk(*a, cwd=TD, env=None): r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', cwd=cwd, env=env, timeout=180); return r.returncode, r.stdout + r.stderr
def put(p, s, mode='w'):
    p = os.path.join(TD, p); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, mode, **({} if 'b' in mode else {'encoding': 'utf-8', 'newline': '\n'})) as f: f.write(s)
    return p
def rd(*p):
    p = os.path.join(TD, *p); return open(p, encoding='utf-8').read() if os.path.isfile(p) else ''
def proj(n): gmk('sources', 'init', '--root', n); return n
rows = lambda P: [l.split('\t') for l in rd(P, 'sources/search_log.tsv').splitlines() if re.match(r'S\d+\t', l)]


def path():
    """MP573: 6 failed calls, the path was joined to --root and nothing said so"""
    P = proj('pa'); put('pa/sources/docs/a.txt', 'a'); put('pa/sources/docs/b.txt', 'b')
    rc, o = gmk('sources', 'add', 'a', 'pa/sources/docs/a.txt', '--root', P); chk('add: a path from the current folder', rc == 0 and '\tsources/docs/a.txt\t' in rd(P, 'sources/manifest.tsv'), (rc, o))
    rc, o = gmk('sources', 'add', 'b', 'sources/docs/b.txt', '--root', P); chk('add: a path from --root, as before', rc == 0 and '\tsources/docs/b.txt\t' in rd(P, 'sources/manifest.tsv'), (rc, o))
    rc, o = gmk('sources', 'add', 'c', 'sources/none.txt', '--root', P); chk('NEG no such file: FAIL names both places it looked in', rc == 1 and re.search(r'FAIL source file not found: pa/sources/none\.txt.*\bsources/none\.txt', o) and 'current folder' in o, (rc, o))


ROWS = dict(path=path)
for n_ in sys.argv[2:] or ROWS: print(n_ + ': ' + ROWS[n_].__doc__); ROWS[n_]()
print(f'=> {"FAIL" if bad else "PASS"} ({bad} failed)'); sys.exit(1 if bad else 0)
