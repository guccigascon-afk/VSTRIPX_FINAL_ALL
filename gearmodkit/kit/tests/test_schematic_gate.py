#!/usr/bin/env python3
"""A guessed circuit cannot pass. Gate line `- schematic: <id>[, <id> ...]` = the drawing(s) the wiring was read from (`sources/manifest.tsv`, kind=drawing + page, `sources add --drawing`);
`- schematic: NONE <reason>` = wiring GUESSED: allowed in work, never releases. `sources add --excerpt` = kind=excerpt: never backs a VERIFIED model, a target or the schematic.
Second half = one section per way a reviewer got `check --release` => PASS on a guessed circuit (C1..C5, I1), each with a control that must stay green.
Runs on a throw-away copy of fixtures/handwritten_ref. Usage: python3 -I kit/tests/test_schematic_gate.py <path/to/gmk.py>"""
import hashlib, json, os, re, shlex, shutil, struct, subprocess, sys, tempfile, zlib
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


def rd(p, *f):
    with open(os.path.join(p, *f), encoding='utf-8') as fh:
        return fh.read()
def wr(p, t, *f):
    with open(os.path.join(p, *f), 'w', encoding='utf-8') as fh:
        fh.write(t)


def proj(schematic=None):
    """copy of the reference project; schematic = text of the Gate line, '' = line removed, None = as shipped."""
    p = os.path.join(td, 'P'); shutil.rmtree(p, ignore_errors=True); shutil.copytree(REF, p)
    if schematic is not None:
        t = re.sub(r'^- schematic:.*\n', '', rd(p, 'DECISIONS.md'), flags=re.M)
        wr(p, t.replace('- targets: targets.tsv\n', '- targets: targets.tsv\n' + (f'- schematic: {schematic}\n' if schematic else ''), 1), 'DECISIONS.md')
    return p


def add_src(p, sid, kind, target='sources/ev/ref_d1.txt', page='p.1'):
    if kind == 'url':
        h = '-'
    else:
        with open(os.path.join(p, target), 'rb') as fh:
            h = hashlib.sha256(fh.read()).hexdigest()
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
        ('drawing without a page', 'np_1', lambda q: add_src(q, 'np_1', 'drawing', page='-'), 'np_1: no page'),
        ('search-engine excerpt', 'ex_1', lambda q: (wr(q, 'search result text\n', 'sources', 'ev', 'ex.txt'), add_src(q, 'ex_1', 'excerpt', 'sources/ev/ex.txt')), 'ex_1: kind=excerpt'),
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
        if want: chk('the refusal names both kinds that do', all('requires kind=file or drawing' in x for x in (hit[0] if hit else '', o)), '\n'.join(hit) + o)
    wr(p, lib0, 'spice', 'models.lib')
    tg0 = rd(p, 'targets.tsv'); wr(p, tg0.replace('ref_bench', 'hit_1'), 'targets.tsv')
    rc, o = run('check', '--root', p); chk('target with src_id = excerpt: check FAILs', any(l.startswith('anchor ') and 'hit_1' in l and 'excerpt' in l for l in bad_lines(o)), o)
    rc, o = run('anchor', os.path.join(p, 'netlist', 'REF.net'), '--targets', 'targets.tsv', '--root', p, '--in', 'IN', '--out', 'OUT')
    chk('target with src_id = excerpt: anchor FAILs', rc == 1 and 'hit_1' in o and 'excerpt' in o, o)
    wr(p, tg0, 'targets.tsv')
    wr(p, 'edited after capture\n', 'sources', 'ev', 'hit.txt'); rc, o = run('sources', 'check', '--root', p); chk('an excerpt file is still sha-checked', rc == 1 and 'hit_1: sha256 mismatch' in o, o)
    rc, o = run('sources', 'add', 'hit_2', 'https://example.com/x', '--excerpt', '--root', p); chk('--excerpt on a bare URL is refused (nothing was read)', rc != 0 and '--excerpt' in o and 'hit_2' not in rd(p, 'sources', 'manifest.tsv'), o)
    # ================================================================ what a reviewer got through (each: --release must FAIL on the schematic line; `ok` = control that must stay green)
    def rel(name, p, why, ok=False, only=True):
        """--release on p: FAIL, on the schematic line (only that one unless only=False), which says `why`; ok=True: no FAIL line at all."""
        rc, o = run('check', '--root', p, '--release'); b = bad_lines(o); sl = [l for l in b if l.startswith('schematic ')]
        chk(f'{name}: ' + ('stays green' if ok else f'--release FAILs, says {why!r}'), not b if ok else rc == 1 and len(sl) == 1 and re.search(why, sl[0]) and (not only or len(b) == 1), '\n'.join(b) or o)
        return o

    def gate(p, new, old='- schematic: ref_sch\n'):
        t = rd(p, 'DECISIONS.md'); assert t.count(old) == 1, old
        wr(p, t.replace(old, new), 'DECISIONS.md'); return p

    # --- C1: a line the reader of the ledger does not see as text of the Gate is no line of the Gate
    L = '- schematic: ref_sch\n'
    for name, new in (('``` fence', f'```\n{L}```\n'), ('~~~ fence', f'~~~\n{L}~~~\n'), ('~~~ fence, a ``` line inside', f'~~~\n```\n{L}~~~\n'), ('```` fence, a ``` line inside', f'````\n```\n{L}````\n'),
                      ('fence opened in a bullet', f'- ```\n  {L}  ```\n'), ('4-space block', f'\n    {L}\n'), ('tab block', f'\n\t{L}\n'), ('4 spaces under a bullet', f'    {L}'), ('comment', f'<!-- example:\n{L}-->\n'),
                      ('comment on one line', '<!-- - schematic: ref_sch -->\n'), ('text after a comment block', '<!-- old\n--> - schematic: ref_sch\n')):
        rel(f'C1 line in a {name}', gate(proj(), new), r'- schematic: <id>|no id')
    n0 = rd(proj(), 'DECISIONS.md').split('\n').index(L.strip()) + 1
    for name, new, at in (('unclosed comment', f'<!-- example:\n{L}', 0), ('unclosed ~~~ fence', f'~~~\n{L}', 0), ('unclosed fence after it', f'{L}```\n', 1), ('`<!-->`, a whole comment for some readers only', f'<!-->\n{L}', 0), ('unclosed comment inside a line, then a fence', f'text <!-- b\n~~~\n~~~\n~~~ x\n-->\n{L}', 0),
                          ('indented fence that the next line may end', f'- x\n  ```\n  a\n```\n{L}', 1)): rel(f'C1 {name}: fail closed, names the line', gate(proj(), new), f'DECISIONS line {n0 + at}: ', only=False)
    p = gate(proj(), f'~~~\n- board: X\n- lib: nope.lib\n~~~\n<!-- - targets: nope.tsv -->\n\n    - map: nope.tsv\n\n{L}'); rel('C1 control: a real line next to hidden ones; other hidden keys are ignored too', p, '', ok=True)
    p = gate(proj(), f'{L}- netlist: netlist/REF.net <!-- the only one -->\n'); rel('C1 control: a comment after a value', p, '', ok=True)
    sys.path.insert(0, os.path.dirname(GMK)); from gmk.gate.approvals import accept_lines, accept_scope
    A = '- ACCEPT x.txt sha256=00000000: a reason of enough characters'
    for name, t, want in (('plain', f'## Block\n### B\n{A}\n', 1), ('~~~ fence', f'## Block\n### B\n~~~\n{A}\n~~~\n', 0), ('comment', f'## Block\n### B\n<!--\n{A}\n-->\n', 0), ('``` fence', f'## Block\n### B\n```\n{A}\n```\n', 0)):
        chk(f'C1 the same rule for ACCEPT: {name}', len(accept_lines(t)) == want and ('ACCEPT' in accept_scope(t)) == bool(want), str(accept_lines(t)))

    # --- C2: a guess written anywhere on the line(s) is a guess; text that is no id is refused
    for name, new in (('in brackets after an id', 'ref_sch (NONE: output stage guessed)'), ('in <> after an id', 'ref_sch <NONE output stage guessed>'), ('in [] after an id', 'ref_sch [none, output stage guessed]')):
        rel(f'C2 NONE {name}', proj(new), 'wiring GUESSED: output stage guessed')
    for name, new in (('word in brackets', 'ref_sch (guessed)'), ('word in <>', 'ref_sch <output stage guessed>'), ('comment', 'ref_sch <!-- output stage guessed -->'), ('plain words', 'ref_sch output stage guessed')):
        rel(f'C2 leftover text, {name}', proj(new), r'no id|not in sources/manifest')
    for l2 in ('- Schematic: NONE output stage guessed', '- schematic : NONE output stage guessed', '- **schematic**: NONE output stage guessed', '- **Schematic:** NONE output stage guessed', '* SCHEMATIC: NONE output stage guessed',
               '1. schematic: NONE output stage guessed', '  NONE output stage guessed', 'NONE: output stage guessed', '    NONE: output stage guessed', '\n    NONE: output stage guessed', '  - NONE: output stage guessed', '- map: sync_map.tsv\n    - schematic: NONE output stage guessed', '- map: sync_map.tsv\n\n    - schematic: NONE output stage guessed'):
        rel(f'C2 second line {l2!r}', gate(proj(), f'{L}{l2}\n'), 'wiring GUESSED: output stage guessed')
    p = gate(proj(), L + '- schematic: <id>\n'); rel('C2 an unfilled hole beside a filled line', p, 'unfilled')
    p = proj('NONE: maker refuses, BOM only'); rc, st, o = s1_issues(p); chk('C2 `NONE: <reason>` is a guess with a reason', rc == 0 and 'wiring GUESSED: maker refuses, BOM only' in o, o)
    for v in ('NONE:', 'NONE <reason>', 'NONE ?', 'ref_sch (NONE)'): rc, st, o = s1_issues(proj(v)); chk(f'C2 {v!r} has no reason: S1 FAILs', rc == 1 and any('NONE needs a reason' in i for i in st['issues']), o)
    for name, new in (('bold key, code span', '- **Schematic**: `ref_sch`\n'), ('two ids, wrapped line', '- schematic: ref_sch,\n  sch_2\n'), ('1-space list', ' - schematic: ref_sch\n - targets: targets.tsv\n')):
        p = gate(proj(), new); wr(p, 'sheet 2 of the same drawing\n', 'sources', 'ev', 's2.txt'); add_src(p, 'sch_2', 'drawing', 'sources/ev/s2.txt', 'p.2'); rel(f'C2 control: {name}', p, '', ok=True)

    # --- C3: an excerpt does not come in through a second entry
    def man_errs(p): return run('sources', 'check', '--root', p)
    def hit(p): wr(p, 'search result text: R1 10k R5 10k\n', 'sources', 'ev', 'hit.txt'); return p
    for name, prep in (('two ids, one file', (('hit_1', 'excerpt'), ('sch_2', 'drawing'))), ('two ids, file row first', (('sch_2', 'file'), ('hit_1', 'excerpt'))), ('one id on two rows', (('sch_2', 'excerpt'), ('sch_2', 'drawing')))):
        p = hit(proj('sch_2'))
        for sid, k in prep: add_src(p, sid, k, 'sources/ev/hit.txt')
        rc, o = man_errs(p); chk(f'C3 {name}: sources check FAILs', rc == 1 and 'sch_2' in o and ('excerpt' in o or 'two rows' in o), o)
        rel(f'C3 {name}', p, 'sch_2: ', only=False)
    p = proj(); add_src(p, 'ref_sch', 'drawing', 'sources/ev/ref_sch.txt'); rc, o = man_errs(p); chk('C3 the same row twice is an error too', rc == 1 and 'ref_sch: two rows' in o, o)
    for name, args in (('file', ()), ('drawing', ('--drawing',))):
        p = hit(proj()); run('sources', 'add', 'hit_1', 'sources/ev/hit.txt', '--page', 'p.4', '--excerpt', '--root', p); m0 = rd(p, 'sources', 'manifest.tsv'); assert '\texcerpt\t' in m0, m0
        rc, o = run('sources', 'add', 'hit_1', 'sources/ev/hit.txt', '--page', 'p.4', *args, '--root', p); chk(f'C3 sources add: excerpt -> {name}, same content: refused', rc == 1 and 'excerpt' in o and rd(p, 'sources', 'manifest.tsv') == m0, o)
        rc, o = run('sources', 'add', 'other', 'sources/ev/hit.txt', '--page', 'p.4', *args, '--root', p); chk(f'C3 sources add: the excerpt under a second id as {name}: refused', rc == 1 and 'hit_1' in o and rd(p, 'sources', 'manifest.tsv') == m0, o)
    rc, o = run('sources', 'add', 'hit_1', 'https://example.com/x', '--root', p); chk('C3 sources add: excerpt -> url (then file) is no way round', rc == 1 and rd(p, 'sources', 'manifest.tsv') == m0, o)
    wr(p, 'the opened document itself, sheet 1\n', 'sources', 'ev', 'hit.txt'); rc, o = run('sources', 'add', 'hit_1', 'sources/ev/hit.txt', '--page', 'p.4', '--root', p)
    chk('C3 control: the opened document (other content) replaces the excerpt', rc == 0 and man_errs(p)[0] == 0 and '\nhit_1\tfile\t' in rd(p, 'sources', 'manifest.tsv'), o)

    # a real drawing that was added once with --excerpt by mistake: one command with a reason corrects it, and the refusal prints that command
    for name, args, kind in (('drawing', ('--drawing',), 'drawing'), ('file', (), 'file')):
        p = proj(); base = ('sources', 'add', 'ref_sch', 'sources/ev/ref_sch.txt', '--page', 'p.1'); rc, o = run(*base, '--excerpt', '--root', p); assert rc == 0, o
        rc, o = run(*base, *args, '--root', p); cmd = re.search(r'`gmk\.py (sources add [^`]*)`', o); chk(f'C3 excerpt by mistake -> {name}: refused, prints the correcting command', rc == 1 and cmd and '--not-excerpt' in cmd.group(1) and (kind == 'drawing') == ('--drawing' in cmd.group(1)), o); m0 = rd(p, 'sources', 'manifest.tsv')
        line = cmd.group(1) if cmd else ''; rc, o = run(*shlex.split(line)); chk(f'C3 ... -> {name}: the unfilled <reason> is refused', rc == 1 and 'reason' in o and rd(p, 'sources', 'manifest.tsv') == m0, o)
        rc, o = run(*shlex.split(re.sub('<[^>]*>', 'typed --excerpt by mistake, I opened the sheet', line))); chk(f'C3 ... -> {name}: with a reason it is corrected, the reason stays in the note', rc == 0 and re.search(rf'^ref_sch\t{kind}\t.*\twas excerpt: typed --excerpt by mistake, I opened the sheet', rd(p, 'sources', 'manifest.tsv'), re.M) and man_errs(p)[0] == 0, o + rd(p, 'sources', 'manifest.tsv'))
    p = proj()
    for sid in ('hit_1', 'hit_2'): hit(p); run('sources', 'add', sid, 'sources/ev/hit.txt', '--page', 'p.4', '--excerpt', '--root', p)
    for sid in ('hit_1', 'hit_2'): rc, o = run('sources', 'add', sid, 'sources/ev/hit.txt', '--page', 'p.4', '--not-excerpt', 'it is the whole page', '--root', p); chk(f'C3 the same mistake under two ids: {sid} corrected', rc == 0, o)
    chk('C3 ... then sources check passes', man_errs(p)[0] == 0, man_errs(p)[1])
    for args, why in ((('ref_d1', 'sources/ev/ref_d1.txt', '--page', 'p.1', '--not-excerpt', 'a good reason'), 'not recorded as an excerpt'), (('hit_1', 'sources/ev/hit.txt', '--excerpt', '--not-excerpt', 'a good reason'), 'exclude'), (('hit_9', 'https://example.com/x', '--not-excerpt', 'a good reason'), 'file on disk'), (('hit_1', 'sources/ev/hit.txt', '--not-excerpt'), '--not-excerpt "<reason>"')):
        rc, o = run('sources', 'add', *args, '--root', p); chk(f'C3 --not-excerpt out of place {args[0]}: refused', rc == 1 and why in o and 'Traceback' not in o, o)

    # --- C4: what cannot be the drawing
    net = rd(REF, 'netlist', 'REF.net')
    with open(os.path.join(os.path.dirname(os.path.dirname(GMK)), 'templates', 'CASE_STUDY.md'), encoding='utf-8') as fh:
        kit_case_study = fh.read()
    for name, f, body, why in (('the netlist itself', 'netlist/REF.net', None, 'outside sources/'), ('a copy of the netlist', 'sources/ev/s.txt', net, 'netlist'), ('the netlist with a title and other spacing', 'sources/ev/s.txt', 'drawing\n' + net.replace(' ', '  '), 'netlist'),
                               ('an empty file', 'sources/ev/s.txt', '', 'empty'), ('a blank file', 'sources/ev/s.txt', ' \n\n', 'empty'), ('the ledger', 'DECISIONS.md', None, 'outside sources/'), ('a copy of the model library', 'sources/ev/s.txt', rd(REF, 'spice', 'models.lib'), 'models.lib'),
                               ('the search log', 'sources/search_log.tsv', None, 'ledger of the kit'), ('a kit file', 'sources/ev/s.txt', kit_case_study, 'file of the kit')):
        p = proj('sch_2')
        if body is not None: wr(p, body, *f.split('/'))
        m0 = rd(p, 'sources', 'manifest.tsv'); rc, o = run('sources', 'add', 'sch_2', f, '--page', 'p.1', '--drawing', '--root', p); chk(f'C4 {name}: sources add --drawing refuses', rc == 1 and re.search(why, o) and rd(p, 'sources', 'manifest.tsv') == m0, o)
        add_src(p, 'sch_2', 'drawing', f); rel(f'C4 {name}, row typed by hand', p, 'sch_2: .*' + why)
    for name, sub in (('netlist/', 'netlist'), ('spice/', 'spice'), ('the project folder', '.')):      # an honest scan that somebody kept beside the netlist: copied into sources/ it is the drawing
        p = proj('sch_2')
        for f in (f'{sub}/MX_schematic.pdf', 'sources/ev/MX_schematic.pdf'): wr(p, '%PDF-1.4 the scanned sheet\n', *f.split('/'))
        rc, o = run('sources', 'add', 'sch_2', 'sources/ev/MX_schematic.pdf', '--page', 'p.1', '--drawing', '--root', p); chk(f'C4 control: a scan that also lies in {name} is taken', rc == 0, o); rel(f'C4 control: a scan that also lies in {name}', p, '', ok=True)
    for ext in ('net', 'cir', 'lib', 'tsv', 'map'):
        p = proj('sch_2'); [wr(p, 'R1 a b 1k\n', *f.split('/')) for f in (f'netlist/old.{ext}', 'sources/ev/s.txt')]; rc, o = run('sources', 'add', 'sch_2', 'sources/ev/s.txt', '--page', 'p.1', '--drawing', '--root', p); chk(f'C4 a copy of netlist/old.{ext}: refused', rc == 1 and f'netlist/old.{ext}' in o, o)
    if hasattr(os, 'symlink') and os.name != 'nt':
        p = proj('sch_2'); os.symlink('../../netlist/REF.net', os.path.join(p, 'sources', 'ev', 's.txt')); add_src(p, 'sch_2', 'drawing', 'sources/ev/s.txt'); rel('C4 a link to the netlist', p, 'outside sources/')
    p = proj(); f = os.path.join(p, 'sources', 'ev', 'ref_sch.txt'); wr(p, rd(p, 'sources', 'ev', 'ref_sch.txt') + 'x', 'sources', 'ev', 'ref_sch.txt'); o = rel('drawing changed after it was recorded', p, 'ref_sch: sha256 mismatch', only=False)
    os.remove(f); rel('drawing file gone', p, 'ref_sch: file .* missing', only=False)

    # --- prose that begins with the word is still read as the line (a guess could stand there), but the FAIL shows the line it read
    p = gate(proj(), L + '\nSchematic redrawn in KiCad.\n'); rel('C2 prose in the Gate: the FAIL quotes the line of the ledger', p, r'"Schematic redrawn in KiCad\."')
    for name, new, q in (('a line under it', L + '  - read on 24 Dec\n', r'"- schematic: ref_sch / - read on 24 Dec"'), ('a paragraph right after it', L + 'Read twice.\n', r'"- schematic: ref_sch / Read twice\."'), ('a comment on it', '- schematic: ref_sch <!-- main sheet -->\n', r'"- schematic: ref_sch <!-- -->"')): rel(f'C2 {name}: quoted too', gate(proj(), new), q)
    rel('C2 control: what the FAIL says to write instead', gate(proj(), L + '- note: Schematic redrawn in KiCad.\n'), '', ok=True)
    p = proj('ref_sch, nope_9'); rel('C2 a wrong id: the FAIL quotes the line', p, r'"- schematic: ref_sch, nope_9"')

    # --- C5: an opened file is a drawing only when somebody put that on record; the FAIL line prints the command that does it
    def follow(name, p, sid):
        o = rel(f'C5 {name}: kind=file', p, sid + ': kind=file'); cmd = re.search(r'`gmk\.py (sources add [^`]*)`', o); chk(f'C5 {name}: the line prints the command', bool(cmd), o)
        rc, o = run(*shlex.split(cmd.group(1))) if cmd else (9, ''); chk(f'C5 {name}: the printed command works as it stands', rc == 0 and f'\n{sid}\tdrawing\t' in rd(p, 'sources', 'manifest.tsv'), o)
        rel(f'C5 {name}: then', p, '', ok=True); rc, o = man_errs(p); chk(f'C5 {name}: sources check', rc == 0, o)
    p = proj('ref_bench'); follow('bench numbers', p, 'ref_bench'); chk('C5 the command keeps the note', re.search(r'^ref_bench\tdrawing\t.*\tsynthetic flat divider targets$', rd(p, 'sources', 'manifest.tsv'), re.M), rd(p, 'sources', 'manifest.tsv'))
    p = proj('sch_2'); wr(p, 'sheet with an awkward name\n', 'sources', 'ev', "it's sheet 2.txt"); add_src(p, 'sch_2', 'file', "sources/ev/it's sheet 2.txt", 'p.2 left half'); follow('spaces and a quote in name and page', p, 'sch_2')
    p = proj('shot_1'); W, H = 400, 400; noise = b''.join(hashlib.sha512(b'%d' % i).digest() for i in range(W * H * 3 // 64)); ck = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    png = b'\x89PNG\r\n\x1a\n' + ck(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) + ck(b'IDAT', zlib.compress(b''.join(b'\0' + noise[y * W * 3:(y + 1) * W * 3] for y in range(H)))) + ck(b'IEND', b'')
    with open(os.path.join(td, 'shot.png'), 'wb') as fh:
        fh.write(png)
    q = 'the schematic of the MX400 preamplifier is drawn below'
    with open(os.path.join(td, 'page.txt'), 'w', encoding='utf-8') as fh:
        fh.write((q + '. ') * 90)
    rc, o = run('sources', 'attach', 'web', 'https://example.com/MX400', '--text', 'page.txt', '--shot', 'shot.png', '--quote', q, '--root', p); shot = [f for f in os.listdir(os.path.join(p, 'sources', 'ev')) if '_shot1' in f]; chk('C5 attach kept the picture', rc == 0 and len(shot) == 1, o)
    rc, o = run('sources', 'add', 'shot_1', f'sources/ev/{(shot or ["-"])[0]}', '--page', 'sheet 1', '--drawing', '--root', p); chk('C5 an attached picture: one command marks it', rc == 0, o); rc, o = run('check', '--root', p, '--release'); chk('C5 an attached picture is the drawing', re.search(r'^schematic +shot_1 sources/ev/S\d+_shot1\.png sheet 1$', o, re.M), o)
    for args, why in ((('sources/ev/ref_d1.txt', '--drawing'), '--page'), (('sources/ev/ref_d1.txt', '--page', '?', '--drawing'), '--page'), (('https://example.com/s.pdf', '--page', 'p.1', '--drawing'), 'URL'), (('sources/ev/ref_d1.txt', '--page', 'p.1', '--drawing', '--excerpt'), 'excerpt')):
        rc, o = run('sources', 'add', 'z', *args, '--root', p); chk(f'C5 sources add {" ".join(args)}: refused', rc != 0 and why in o and '\nz\t' not in rd(p, 'sources', 'manifest.tsv'), o)
    p = proj(); m0 = rd(p, 'sources', 'manifest.tsv'); wr(p, m0.replace('ref_d1\tfile', 'ref_d1\tdrawing').replace('ref_bench\tfile', 'ref_bench\tdrawing'), 'sources', 'manifest.tsv'); wr(p, lib0.replace('UNVERIFIED src=ref_d1', 'VERIFIED src=ref_d1'), 'spice', 'models.lib')
    rc, o = run('check', '--root', p); chk('C5 kind=drawing is good where kind=file is: VERIFIED model, target', not [l for l in bad_lines(o) if l.startswith(('models ', 'anchor ', 'sources '))], o)
    rc, o = run('stage', 'check', 'S0', '--root', p); chk('C5 ... and in S0', rc == 0, o)

    # --- I1: a page nobody can open is no page
    BAD = ('?', '--', 'none', 'NONE', 'unknown', 'N/A', 'n.a.', 'TODO', 'TBD', '<p>', 'p.<N>', '0', 'p.0', 'p.?', 'page', 'p.', '\u2014', 'kh\u00f4ng r\u00f5', 'x', 'N', 'p.N', 'xx', 'sheet', 'sheet ?')
    GOOD = ('p.1', '1-5', '7', 'p.1,3', 'sheet A', 'Fig.3', 'Table 1', 'p2 table, p4 Fig.7-8', 'topic 5 msg 5', 'all', 'Ext 42/2018 Date 2026-03-10', 'LL5402 datasheet', 'p.10', 'iv', 'p.x', 'page X', 'Sheet X', 'sheet N')
    from gmk.core import page_ok
    chk('I1 placeholder pages', not [x for x in BAD if page_ok(x)], str([x for x in BAD if page_ok(x)])); chk('I1 control: real pages', not [x for x in GOOD if not page_ok(x)], str([x for x in GOOD if not page_ok(x)]))
    p = proj(); wr(p, rd(p, 'sources', 'manifest.tsv').replace('\tp.1\t', '\tp.?\t'), 'sources', 'manifest.tsv'); rel('I1 schematic', p, 'ref_sch: no page')
    wr(p, lib0.replace('UNVERIFIED src=ref_d1', 'VERIFIED src=ref_d1'), 'spice', 'models.lib')
    rc, o = run('check', '--root', p); chk('I1 VERIFIED model: check', any(l.startswith('models ') and 'requires page' in l for l in bad_lines(o)), o)
    rc, o = run('stage', 'check', 'S0', '--root', p); chk('I1 VERIFIED model: S0', rc == 1 and 'requires page' in o, o)
finally:
    shutil.rmtree(td, ignore_errors=True)

print('FAIL:\n' + '\n'.join(fails) if fails else f'PASS test_schematic_gate ({n} checks)')
sys.exit(1 if fails else 0)
