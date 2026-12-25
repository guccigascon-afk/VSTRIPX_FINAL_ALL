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


def gear():
    """1176: `init --name UA1176LN` made every search ask for "UA1176LN", a string no page holds"""
    rc, o = gmk('init', 'g1', '--name', 'UA1176LN', '--gear', '1176LN'); plan = gmk('sources', 'plan', '--root', 'g1')[1]
    chk('init --gear: the ledger title and the plan name the gear', rc == 0 and rd('g1/DECISIONS.md').startswith('# <Donor> → 1176LN |') and 'gear=1176LN ' in plan and '"1176LN" schematic' in plan and 'UA1176LN' not in plan, (rc, o, plan))
    gmk('init', 'g2', '--name', 'MP573'); chk('without --gear the plugin name is searched, as before', 'gear=MP573 ' in gmk('sources', 'plan', '--root', 'g2')[1])
    rc, o = gmk('init', 'g1', '--gear', 'LA-2A'); chk('NEG the ledger exists: --gear changes nothing and says so', rc == 0 and '→ 1176LN' in rd('g1/DECISIONS.md') and 'WARN' in o and '→' in o, (rc, o))
    rc, o = gmk('init', 'g3', '--gear'); chk('NEG --gear without a name: refused, no traceback, no folder', rc != 0 and 'Traceback' not in o and not os.path.exists(os.path.join(TD, 'g3')), (rc, o))


def keyword():
    """MP573: the maker prints `VTB 9045`, the keyword is VTB9045: logged NOT_FOUND although the page holds the part"""
    P = proj('kw'); say = lambda w: put('kw_t.txt', f'{w} is described in this paragraph of the page. ' + 'Nothing else of interest stands here. ' * 130); U = 'https://maker.example/VTB9045'
    go = lambda w, q=None, u=U: gmk('sources', 'attach', 'datasheet', u, '--text', say(w), *(['--quote', q] if q else []), '--root', P)
    for w in ('VTB 9045', 'VTB-9045', 'VTB9045'):
        rc, o = go(w); chk(f'{w}: seen, so a quote is asked', rc == 1 and '--quote missing' in o, (rc, o))
        rc, o = go(w, f'{w} is described in this paragraph'); chk(f'{w}: FOUND with its quote, the audit agrees', rc == 0 and rows(P)[-1][7] == 'FOUND' and f'({rows(P)[-1][0]})' not in gmk('sources', 'audit', '--root', P)[1], (rc, o))
    for w, u in (('VTB 90451', U), ('XVTB 9045', U), ('VTB then 9045', U), ('from 110 to 2200 V', 'https://maker.example/TO2200'), ('units 5000', 'https://maker.example/TS5000')):
        rc, o = go(w, u=u); chk(f'NEG "{w}" is not {u[22:]}: NOT_FOUND', rc == 0 and rows(P)[-1][7] == 'NOT_FOUND', (rc, o))
    put('kw/DECISIONS.md', '# Testgear 0.1\n\n## Gap\n\n| Gap | Cần |\n|---|---|\n| T1 | Carnhill VTB9045 |\n'); o = gmk('sources', 'plan', '--root', P)[1]; i = re.search(r'SEARCH (P\w+) \[datasheet\].*VTB9045', o).group(1)
    ev = lambda w: gmk('sources', 'log', 'datasheet', 'https://maker.example/a', '--evidence', put('kw_e.txt', w), '--result', 'FOUND', '--plan', i, '--root', P)
    rc, o = ev('The VTB 9045 input transformer'); a = gmk('sources', 'audit', '--root', P)[1]; chk('--plan: the page with the space holds the keyword, for `log` and for `audit`', rc == 0 and 'none of the gap keywords' not in a, (rc, o, a))
    rc, o = ev('The VTB 9046 input transformer'); chk('NEG --plan: another part is still refused', rc == 1 and 'none of the gap keywords' in o, (rc, o))


def leads():
    """MP573: 14 OPEN rows were ads, logins, share and search links of a saved forum page (the URLs below are those rows)"""
    P = proj('le'); G = 'https://groupdiy.com'; junk = [f'{G}/misc/advertise', f'{G}/threads/mp573-is-there.40529/reply?quote=502011', f'{G}/cdn-cgi/content?id=iyHK', 'https://www.pcbway.com/?from=GroupDIY2025B', 'https://www.justway.com/?from=gpdiy2026A', G,
        f'{G}/misc/location-info?location=West+Sussex.+UK', 'https://gather.forum/groupdiy?utm_source=groupdiy&utm_medium=display', f'{G}/search/?type=post', 'http://www.soundskulptor.com/index.html', f'{G}/login/', f'{G}/register/', 'https://www.facebook.com/sharer/sharer.php?u=x', 'https://ads.example/banner']
    good = ['https://www.soundskulptor.com/forum/index.php?topic=83.0', 'http://www.soundskulptor.com/uk/proddetail.php?prod=MP573', f'{G}/threads/marinair-10468.13601', 'https://maker.example/research/login-free-notes.html']
    put('le/sources/docs/page.md', '# MP573, is there\n' + ''.join(f'[x]({u})\n' for u in junk[:-1]) + f'[![buy](https://ads.example/b.gif)]({junk[-1]})\n' + ''.join(f'see [the page]({u}) on the MP573\n' for u in good))
    put('le/DECISIONS.md', '# MP573\n'); go = lambda: re.findall(r'(?m)^OPEN \S+ \[\S+\] (\S+)', gmk('sources', 'plan', '--root', P)[1]); got = go()
    chk('no ad, login, share, search or front page is a lead', not set(got) & set(junk), sorted(set(got) & set(junk)))
    chk('NEG the real pages stay leads', set(good) <= set(got), (sorted(set(good) - set(got)), got))
    put('t83.txt', 'Bench readings of the MP573 on the test table. ' * 100); rc, o = gmk('sources', 'attach', 'bench', good[0], '--text', 't83.txt', '--quote', 'Bench readings of the MP573 on the test table', '--root', P); got = go()
    chk('a page already attached is not asked for again', rc == 0 and good[0] not in got and good[2] in got, (rc, o, got))


W = 'https://maker.example'; TXT = lambda w: f'The {w} preamp gives 65 dB of gain, as the maker prints it. ' + 'Nothing else of interest stands in this paragraph. ' * 100
Q = lambda w: ['--quote', f'The {w} preamp gives 65 dB of gain']
def connector():
    """all three rooms: a home-made script (json2txt.py, tf_text.py) turned each connector result into text, then one attach per page. Shapes below: real results saved on 25/12/2026"""
    P = proj('co'); at = lambda *a: gmk('sources', 'attach', 'web', *a, '--root', P); n = lambda: len(rows(P)); fire = lambda w, **k: dict(markdown=TXT(w), metadata=dict(sourceURL=f'{W}/{w}', url=f'{W}/{w}', statusCode=200) | k)
    f = put('c/fire.json', json.dumps(fire('MP573') | {'tools': [{'provider': 'x', 'description': 'y'}]})); rc, o = at(f, *Q('MP573'))
    r = (rows(P) or [[''] * 9])[-1]; ev = rd(P, r[5]); chk('Firecrawl page: URL from the result, text without the JSON around it', rc == 0 and r[2] == f'{W}/MP573#browser' and r[7] == 'FOUND' and '"markdown"' not in ev and 'provider' not in ev, (rc, o, r))
    chk('the audit agrees; the header names the file the text came from', f'({r[0]})' not in gmk('sources', 'audit', '--root', P)[1] and 'from=fire.json' in ev, ev[:400])
    tiny = dict(results=[dict(url=f'{W}/{w}', final_url=f'{W}/{w}', title=w, text=TXT(w).replace('65 dB', '65\r\ndB'), links=['x']) for w in ('TS500', 'TS501')], errors=[dict(url=f'{W}/gone', error='page_not_found', status=404)])
    k = n(); rc, o = at(put('c/tiny.json', json.dumps([dict(type='text', text=json.dumps(tiny))])), *Q('TS500'), *Q('TS501')); got = [x[2] for x in rows(P)[k:]]
    chk('TinyFish, several pages in one call, a quote for each', got == [f'{W}/TS500#browser', f'{W}/TS501#browser'], (rc, o, got)); chk('NEG the page it could not open is named, not logged, rc 1', rc == 1 and re.search(r'FAIL .*/gone.*page_not_found', o) and 'gone' not in rd(P, 'sources/search_log.tsv'), (rc, o))
    a = gmk('sources', 'audit', '--root', P)[1]; chk('the audit agrees on all of them', not re.search(r'row \d+', a), a)
    b = json.dumps(dict(url=f'{W}/LA2', title='t', format='markdown', content=TXT('LA2'))); rc, o = at(put('c/bright.txt', f'SECURITY NOTICE: x\n=====UNTRUSTED_ab12_BEGIN=====\n{b}\n=====UNTRUSTED_ab12_END====='), *Q('LA2')); chk('Bright Data', rc == 0 and rows(P)[-1][2] == f'{W}/LA2#browser', (rc, o))
    par = lambda **k: json.dumps(dict(results=[dict(url=f'{W}/API3', title='t', excerpts=[TXT('API3')], **k)], errors=[])); rc, o = at(put('c/par.txt', par(full_content=TXT('API3'))), *Q('API3')); chk('Parallel, full content', rc == 0 and rows(P)[-1][2] == f'{W}/API3#browser', (rc, o))
    md = json.dumps(fire('EQ4') | dict(markdown='\\\\[sticky\\\\] ' .replace('\\\\', chr(92)) + TXT('EQ4') + ' https://f.example/i.php?PHPSESSID=0a1b2c&topic=3')); rc, o = at(put('d/a.json', md), '--quote', '[sticky] The EQ4 preamp gives 65 dB'); chk('markdown escapes and session ids are gone', rc == 0 and 'PHPSESSID' not in rd(P, rows(P)[-1][5]) and 'i.php?topic=3' in rd(P, rows(P)[-1][5]), (rc, o))
    put('d/b.json', json.dumps(fire('EQ5'))); k = n(); rc, o = at(W + '/', 'd', *Q('EQ4'), *Q('EQ5')); chk('a folder of results, each with its own URL', rc == 0 and {x[2] for x in rows(P)} >= {f'{W}/EQ4#browser', f'{W}/EQ5#browser'}, (rc, o))
    rc, o = at(f'{W}/MP573', '--text', f, *Q('MP573')); chk('the old form `<url> --text FILE` reads the same result', rc == 0 and '"markdown"' not in rd(P, rows(P)[-1][5]), (rc, o))
    before = rd(P, 'sources/search_log.tsv'), rd(P, 'sources/fetch_ledger.tsv')
    def no(what, body, *a, want=''): rc, o = at(*[x for x in a if x.startswith('http')], put('c/no.json', body if isinstance(body, str) else json.dumps(body)), *([] if '--quote' in a else Q('MP573')), *[x for x in a if not x.startswith('http')]); chk('NEG ' + what, rc == 1 and re.search(f'(?m)^FAIL .*(?:{want})', o) and (rd(P, 'sources/search_log.tsv'), rd(P, 'sources/fetch_ledger.tsv')) == before, (rc, o))
    no('excerpts are not the page', par(), want='excerpt'); no('search results are not the page', dict(success=True, data=dict(web=[dict(url=f'{W}/MP573', title='t', description=TXT('MP573'))])), want='excerpt')
    no('a 404 with a text', fire('MP573') | dict(metadata=dict(sourceURL=f'{W}/MP573', statusCode=404)), want='404'); no('the connector failed', dict(success=False, error='SCRAPE_TIMEOUT'), want='SCRAPE_TIMEOUT')
    no('a login wall', dict(markdown='MP573 thread. You must be logged in to see this. ' * 3, metadata=dict(sourceURL=f'{W}/x', statusCode=200)), want='chars'); no('a long login wall', dict(markdown='Please log in to view this. ' * 40, metadata=dict(sourceURL=f'{W}/x', statusCode=200)), want='wall')
    no('sent on to a login page', fire('MP573', url=f'{W}/login?next=MP573'), want='login'); no('another page than the URL named', fire('MP573'), f'{W}/TS500', want='not .*TS500')
    no('JSON without a page', dict(a=[1, 2], note=TXT('MP573')), f'{W}/MP573', want='no page'); no('a JSON cut in half', json.dumps(fire('MP573'))[:3000], f'{W}/MP573', want='JSON'); no('no quote: refused', fire('MP573'), '--quote', 'an invented line of thirty chars', want='_pending')
    no('a page the connector cut proves no NOT_FOUND', dict(url=f'{W}/zz99', content='Nothing of interest. ' * 400, next=dict(start=40000)), want='cut')


ROWS = dict(path=path, gear=gear, keyword=keyword, leads=leads, connector=connector)
for n_ in sys.argv[2:] or ROWS: print(n_ + ': ' + ROWS[n_].__doc__); ROWS[n_]()
print(f'=> {"FAIL" if bad else "PASS"} ({bad} failed)'); sys.exit(1 if bad else 0)
