#!/usr/bin/env python3
"""A guessed circuit cannot pass. Gate line `- schematic: <id>[, <id> ...]` = the drawing(s) the wiring was read from (`sources/manifest.tsv`, kind=file + page);
`- schematic: NONE <reason>` = wiring GUESSED: allowed in work, never releases. `sources add --excerpt` = kind=excerpt: never backs a VERIFIED model, a target or the schematic.
Runs on a throw-away copy of fixtures/handwritten_ref. Usage: python3 -I kit/tests/test_schematic_gate.py <path/to/gmk.py>"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'): _s.reconfigure(encoding='utf-8', errors='replace')

GMK = os.path.abspath(sys.argv[1])
REF = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(GMK))), 'fixtures', 'handwritten_ref')
td = tempfile.mkdtemp(prefix='gmk_sch_'); fails = []; n = 0


def run(*args):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *args], cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
    return r.returncode, r.stdout + r.stderr


def chk(name, cond, out=''):
    global n
    n += 1
    if not cond: fails.append(f'{name}\n   {out[-700:]}')


def bad_lines(out):
    """FAIL lines of `check`, without the verdict and the `kit` line (a stale kit/MANIFEST is not what this file tests)."""
    return [l for l in out.splitlines() if 'FAIL' in l and not l.startswith(('=>', 'kit '))]


def rd(p, *f): return open(os.path.join(p, *f), encoding='utf-8').read()
def wr(p, t, *f): open(os.path.join(p, *f), 'w', encoding='utf-8').write(t)


def proj(schematic=None):
    """copy of the reference project; schematic = text of the Gate line, '' = line removed, None = as shipped."""
    p = os.path.join(td, 'P'); shutil.rmtree(p, ignore_errors=True); shutil.copytree(REF, p)
    if schematic is not None:
        t = re.sub(r'^- schematic:.*\n', '', rd(p, 'DECISIONS.md'), flags=re.M)
        wr(p, t.replace('- targets: targets.tsv\n', '- targets: targets.tsv\n' + (f'- schematic: {schematic}\n' if schematic else ''), 1), 'DECISIONS.md')
    return p


def add_src(p, sid, kind, target='sources/ev/ref_bench.txt', page='p.1'):
    h = '-' if kind == 'url' else hashlib.sha256(open(os.path.join(p, target), 'rb').read()).hexdigest()
    with open(os.path.join(p, 'sources', 'manifest.tsv'), 'a', encoding='utf-8') as f: f.write(f'{sid}\t{kind}\t{target}\t2026-12-24\t{h}\t{page}\ttest\n')


def s1_issues(p):
    rc, o = run('stage', 'check', 'S1', '--root', p, '--json')
    return rc, json.loads(o)['stages']['S1'], o


try:
    # --- the shipped reference project has a true line: release and S1 stay green
    p = proj()
    rc, o = run('check', '--root', p, '--release'); chk('reference project: --release has no FAIL line, names the drawing', not bad_lines(o) and re.search(r'^schematic +ref_sch ', o, re.M), o)
    rc, st, o = s1_issues(p); chk('reference project: stage check S1 PASS', rc == 0 and st['pass'], o)

    # --- line missing: --release = exactly ONE FAIL line, which says what to add; S1 FAILs; plain check only WARNs
    p = proj('')
    rc, o = run('check', '--root', p, '--release'); b = bad_lines(o)
    chk('missing line: --release FAILs with one line that tells what to add', rc == 1 and len(b) == 1 and b[0].startswith('schematic ') and '- schematic: <id>' in b[0] and 'sources/manifest.tsv' in b[0], '\n'.join(b) or o)
    rc, st, o = s1_issues(p); chk('missing line: stage check S1 FAILs', rc == 1 and any('- schematic: <id>' in i for i in st['issues']), o)
    rc, o = run('check', '--root', p); chk('missing line: plain check only WARNs', not bad_lines(o) and re.search(r'^schematic +WARN .*- schematic: <id>', o, re.M), o)

    # --- a bad id FAILs both gates and is named, plain check only WARNs
    for name, line, prep, why in (
        ('id not in manifest', 'nope_9', None, 'nope_9: not in'),
        ('second id not in manifest', 'ref_bench, nope_9', None, 'nope_9: not in'),
        ('kind=url: nobody opened it', 'web_1', lambda q: add_src(q, 'web_1', 'url', 'https://example.com/s.pdf'), 'web_1: kind=url'),
        ('file without a page', 'np_1', lambda q: add_src(q, 'np_1', 'file', page='-'), 'np_1: no page'),
        ('search-engine excerpt', 'ex_1', lambda q: add_src(q, 'ex_1', 'excerpt'), 'ex_1: kind=excerpt'),
    ):
        p = proj(line)
        if prep: prep(p)
        rc, o = run('check', '--root', p, '--release'); b = bad_lines(o)
        chk(f'{name}: --release FAILs on the schematic line only', rc == 1 and len(b) == 1 and b[0].startswith('schematic ') and why in b[0], '\n'.join(b) or o)
        rc, st, o = s1_issues(p); chk(f'{name}: stage check S1 FAILs', rc == 1 and any(why in i for i in st['issues']), o)
        rc, o = run('check', '--root', p); chk(f'{name}: plain check only WARNs', not bad_lines(o) and why in o, o)

    # --- NONE <reason>: allowed in work (S1 passes), always printed as GUESSED, never releases
    p = proj('NONE maker refuses automated access, BOM only')
    rc, o = run('check', '--root', p); chk('NONE: plain check says wiring GUESSED, no FAIL', not bad_lines(o) and 'wiring GUESSED: maker refuses automated access, BOM only' in o, o)
    rc, o = run('stage', 'check', 'S1', '--root', p); chk('NONE: S1 passes and says wiring GUESSED', rc == 0 and 'wiring GUESSED: maker refuses' in o, o)
    for extra in ((), ('--allow-accept',)):
        rc, o = run('check', '--root', p, '--release', *extra); b = bad_lines(o)
        chk(f'NONE: --release {" ".join(extra)} always FAILs', rc == 1 and len(b) == 1 and 'wiring GUESSED' in b[0], '\n'.join(b) or o)
    p = proj('ref_sch, none output stage not visible'); rc, o = run('check', '--root', p, '--release'); chk('a partly guessed wiring is a guessed wiring', rc == 1 and any('wiring GUESSED' in l for l in bad_lines(o)), o)
    p = proj('NONE'); rc, st, o = s1_issues(p); chk('NONE without a reason: S1 FAILs', rc == 1 and any('NONE needs a reason' in i for i in st['issues']), o)

    # --- `init` leaves the line as a hole: counts as missing
    q = os.path.join(td, 'New'); run('init', q, '--name', 'New', '--code', 'Nw01', '--no-study')
    chk('init writes the line as a hole', re.search(r'^- schematic: <[^>\n]+>$', rd(q, 'DECISIONS.md'), re.M))
    rc, st, o = s1_issues(q); chk('unfilled hole = missing line in S1', any('- schematic: <id>' in i for i in st['issues']), o)

    # --- `sources add --excerpt`: a search-engine excerpt is recorded as one, and backs nothing
    p = proj(); wr(p, 'search result text: 1N4148 IS=2.52e-9\n', 'sources', 'ev', 'hit.txt')
    rc, o = run('sources', 'add', 'hit_1', 'sources/ev/hit.txt', '--page', 'p.4', '--excerpt', '--root', p)
    chk('sources add --excerpt writes kind=excerpt', rc == 0 and re.search(r'^hit_1\texcerpt\tsources/ev/hit\.txt\t', rd(p, 'sources', 'manifest.tsv'), re.M), o)
    rc, o = run('sources', 'check', '--root', p); chk('sources check counts and names the excerpts', rc == 0 and '4 entries' in o and '1 excerpt' in o and 'hit_1' in o, o)
    rc, o = run('check', '--root', p); chk('an excerpt nobody relies on does not block work', not bad_lines(o), o)
    lib0 = rd(p, 'spice', 'models.lib'); assert 'UNVERIFIED src=ref_d1' in lib0, lib0
    for sid, want in (('ref_d1', False), ('hit_1', True)):      # ref_d1 = same card, opened file with a page: control
        wr(p, lib0.replace('UNVERIFIED src=ref_d1', f'VERIFIED src={sid}'), 'spice', 'models.lib')
        rc, o = run('check', '--root', p); hit = [l for l in bad_lines(o) if l.startswith('models ')]
        chk(f'VERIFIED model src={sid}: {"refused, names the excerpt" if want else "source accepted"}', bool(hit) == want and (not want or 'got excerpt' in hit[0]), o)
        rc, o = run('stage', 'check', 'S0', '--root', p); chk(f'VERIFIED model src={sid}: stage S0 {"FAIL" if want else "PASS"}', (rc == 1) == want, o)
    wr(p, lib0, 'spice', 'models.lib')
    tg0 = rd(p, 'targets.tsv'); wr(p, tg0.replace('ref_bench', 'hit_1'), 'targets.tsv')
    rc, o = run('check', '--root', p); chk('target with src_id = excerpt: check FAILs', any(l.startswith('anchor ') and 'hit_1' in l and 'excerpt' in l for l in bad_lines(o)), o)
    rc, o = run('anchor', os.path.join(p, 'netlist', 'REF.net'), '--targets', 'targets.tsv', '--root', p, '--in', 'IN', '--out', 'OUT')
    chk('target with src_id = excerpt: anchor FAILs', rc == 1 and 'hit_1' in o and 'excerpt' in o, o)
    wr(p, tg0, 'targets.tsv')
    wr(p, 'edited after capture\n', 'sources', 'ev', 'hit.txt'); rc, o = run('sources', 'check', '--root', p); chk('an excerpt file is still sha-checked', rc == 1 and 'hit_1: sha256 mismatch' in o, o)
    rc, o = run('sources', 'add', 'hit_2', 'https://example.com/x', '--excerpt', '--root', p); chk('--excerpt on a bare URL is refused (nothing was read)', rc != 0 and '--excerpt' in o and 'hit_2' not in rd(p, 'sources', 'manifest.tsv'), o)
finally:
    shutil.rmtree(td, ignore_errors=True)

print('FAIL:\n' + '\n'.join(fails) if fails else f'PASS test_schematic_gate ({n} checks)')
sys.exit(1 if fails else 0)
