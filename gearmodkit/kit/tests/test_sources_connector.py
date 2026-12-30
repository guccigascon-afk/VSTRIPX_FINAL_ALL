#!/usr/bin/env python3
"""Hand-work rows of the three blind rooms of 25/12 (MP573, TS500, 1176LN), S0: sources that come through a web connector. One function per behaviour, NEG = an input that must still be refused.
usage: python3 -X utf8 -I tests/test_sources_connector.py tools/gmk.py [row ...]   rc 0 = all pass. No network."""
import hashlib, json, os, re, subprocess, sys, tempfile
GMK = os.path.abspath(sys.argv[1]); bad = 0; TD = tempfile.mkdtemp(prefix='gmk_conn_')
def chk(what, ok, got=''):
    global bad; bad += not ok; print(f'  {"PASS" if ok else "FAIL"}  {what}' + ('' if ok else f'\n        got: {str(got)[-900:]}'))
def gmk(*a, cwd=TD, env=None): r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], capture_output=True, text=True, encoding='utf-8', cwd=cwd, env=env, timeout=180); return r.returncode, r.stdout + r.stderr
def put(p, s, mode='w'):
    p = os.path.join(TD, p); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, mode, **({} if 'b' in mode else {'encoding': 'utf-8', 'newline': '\n'})) as f: f.write(s)
    return p
def _rb(p):
    with open(p, 'rb') as f: return f.read()
def rd(*p):
    p = os.path.join(TD, *p)
    if not os.path.isfile(p): return ''
    with open(p, encoding='utf-8') as f: return f.read()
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


def mkpdf(*pages):
    """smallest PDF: one content stream per page"""
    o = ['<</Type/Catalog/Pages 2 0 R>>', f'<</Type/Pages/Count {len(pages)}/Kids[{" ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))}]>>', '<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>']
    for i, c in enumerate(pages): o += [f'<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 800]/Resources<</Font<</F1 3 0 R>>>>/Contents {5 + 2 * i} 0 R>>', f'<</Length {len(c)}>>stream\n{c}\nendstream']
    b = '%PDF-1.4\n'; at = []
    for i, x in enumerate(o, 1): at.append(len(b)); b += f'{i} 0 obj{x}endobj\n'
    return (b + f'xref\n0 {len(o) + 1}\n0000000000 65535 f \n' + ''.join(f'{a:010d} 00000 n \n' for a in at) + f'trailer<</Size {len(o) + 1}/Root 1 0 R>>\nstartxref\n{len(b)}\n%%EOF').encode('latin1')
def pdf():
    """all three rooms: every PDF of the maker was renamed, copied, added and turned to text by hand (`sources add` x7 in MP573, x11 in TS500)"""
    P = proj('pd'); at = lambda *a: gmk('sources', 'attach', 'datasheet', *a, '--root', P); log = lambda: rd(P, 'sources/search_log.tsv'); man = lambda: rd(P, 'sources/manifest.tsv')
    page = lambda *l: 'BT /F1 9 Tf 40 780 Td 11 TL ' + ' '.join(f'({x}) Tj T*' for x in l) + ' ET'; fill = [f'line {i} of the manual says nothing of interest to anybody at all' for i in range(30)]
    A = mkpdf(page('Cover', *fill), page('MP573 maximum output level is +26 dBu', *fill)); U = f'{W}/skdocs/mp573-manual-02.pdf'; QA = ['--quote', 'MP573 maximum output level is +26 dBu']
    a = put('p/mcp-blob-17.pdf', A, 'wb'); rc, o = at(U, a, *QA); C = 'sources/docs/mp573-manual-02.pdf'; r = (rows(P) or [[''] * 9])[-1]
    chk('one call: text, hash, log row', rc == 0 and r[2] == U + '#browser' and r[7] == 'FOUND' and f'({r[0]})' not in gmk('sources', 'audit', '--root', P)[1], (rc, o, r))
    chk('the PDF itself is kept under the name of its URL and in the manifest, page of the quote and URL noted', re.search(rf'(?m)^mp573-manual-02\tfile\t{C}\t\S+\t\w{{64}}\t2\t{re.escape(U)}$', man()) and _rb(os.path.join(TD, P, C)) == A and 'sources PASS' in gmk('sources', 'check', '--root', P)[1], man())
    gmk('sources', 'add', 'mp573-manual-02', C, '--page', '2', '--drawing', '--root', P); m = man(); rc, o = at(U, a, *QA); chk('again: still one entry, `--drawing` stays', rc == 0 and man() == m and '\tdrawing\t' in m, (rc, o, man()))
    f = put('q/res.txt', f'[Resource from Firecrawl at {W}/b.pdf] Binary content (application/pdf, 13KB) saved to /tmp/else/blob.pdf\n{{"metadata":{{"statusCode":200}}}}'); put('q/blob.pdf', mkpdf(page('TS500 maximum output', *fill)), 'wb'); rc, o = at(f, '--quote', 'line 7 of the manual says nothing'); chk('the text Firecrawl saves beside a PDF names URL and file', rc == 0 and rows(P)[-1][2] == f'{W}/b.pdf#browser' and '\tsources/docs/b.pdf\t' in man(), (rc, o))
    put('f/x1.pdf', mkpdf(page('X1', *fill)), 'wb'); put('f/x2.pdf', mkpdf(page('X2', *fill[::-1])), 'wb'); b4 = log(); rc, o = at(f'{W}/dl/', 'f', '--quote', 'line 8 of the manual says nothing'); chk('NEG a folder of PDFs: no URL is made up from their names', rc == 1 and all(f'no URL for this file ({n})' in o for n in ('x1.pdf', 'x2.pdf')) and log() == b4, (rc, o))
    rc, o = at(f'{W}/dl/x1.pdf', 'f/x1.pdf', f'{W}/dl/x2.pdf', 'f/x2.pdf', '--quote', 'line 8 of the manual says nothing'); chk('several PDFs, each behind its URL', rc == 0 and [x[2] for x in rows(P)[-2:]] == [f'{W}/dl/x1.pdf#browser', f'{W}/dl/x2.pdf#browser'], (rc, o))
    b4 = log(); rc, o = at(f'{W}/sch-04.pdf', put('p/sch.pdf', mkpdf(page('R1 10k') + ' 50 50 m 300 300 l S'), 'wb')); chk('a drawing or a scan without text: kept, NOT logged as opened, rc 2, next command printed', rc == 2 and log() == b4 and '\tsources/docs/sch-04.pdf\t' in man() and 'NOT logged' in o and '--drawing' in o, (rc, o))
    b4 = log(), man(), rd(P, 'sources/fetch_ledger.tsv')
    def no(what, body, want, *a): rc, o = at(f'{W}/mp573-n.pdf', put('p/n.pdf', body, 'wb'), *a); chk('NEG ' + what, rc == 1 and re.search(f'(?m)^FAIL .*(?:{want})', o) and 'Traceback' not in o and (log(), man(), rd(P, 'sources/fetch_ledger.tsv')) == b4 and not os.path.exists(os.path.join(TD, P, 'sources/docs/mp573-n.pdf')), (rc, o))
    no('an empty page', mkpdf(''), 'blank'); no('a file of 0 bytes', b'', 'chars'); no('a PDF cut in half', A[:300], 'pdftotext|blank'); no('a login page saved as .pdf', b'<html><body>' + b'Please log in to view this file. ' * 40 + b'</body></html>', 'wall'); no('text there, quote invented', A, 'quote', '--quote', 'MP573 maximum output level is +99 dBu')
    rc, o = at(U, put('p/other.pdf', mkpdf(page('MP573 maximum output level is +26 dBu, issue 3', *fill, *fill)), 'wb'), *QA); chk('NEG another file under a kept name: refused, the first stays', rc == 1 and re.search('(?m)^FAIL .*another file', o) and (log(), man()) == b4[:2] and _rb(os.path.join(TD, P, C)) == A, (rc, o))
    rc, o = at(a, *QA); chk('NEG a PDF without its URL', rc == 1 and re.search('(?m)^FAIL .*URL', o) and log() == b4[0], (rc, o))
    gmk('sources', 'add', 'ex', put('p/ex.pdf', mkpdf(page('EX9', *fill)), 'wb'), '--excerpt', '--root', P); b4 = log(); rc, o = at(f'{W}/ex9.pdf', 'p/ex.pdf', '--quote', 'line 7 of the manual says nothing'); chk('NEG a file recorded as an excerpt is not logged as opened', rc == 1 and 'excerpt' in o and log() == b4, (rc, o))
    h = hashlib.sha256(_rb(os.path.join(TD, 'p/ex.pdf'))).hexdigest(); put('pd/sources/manifest.tsv', man().replace(h, h[:12].upper())); rc, o = at(f'{W}/ex9.pdf', 'p/ex.pdf', '--quote', 'line 7 of the manual says nothing'); chk('NEG the same with 12 hex of the sha in the manifest', rc == 1 and 'excerpt' in o and log() == b4, (rc, o))


def blocked():
    """all three rooms: the network of the machine refused every maker; the kit said "read it with your web connector" and not how, above all for a PDF"""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    class Px(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_CONNECT(self): self.send_response(403); self.end_headers()
    px = HTTPServer(('127.0.0.1', 0), Px); threading.Thread(target=px.serve_forever, daemon=True).start(); env = {k: v for k, v in os.environ.items() if k.lower() not in ('no_proxy', 'all_proxy')} | {'HTTPS_PROXY': f'http://127.0.0.1:{px.server_address[1]}', 'https_proxy': f'http://127.0.0.1:{px.server_address[1]}'}
    P = proj('bl'); go = lambda u, *a: gmk('sources', 'fetch', 'datasheet', u, *a, '--root', P, env=env); call = lambda o: json.loads(re.search(r'firecrawl_scrape (\{.*?\})`', o).group(1)) if 'firecrawl_scrape {' in o else {}
    rc, o = go(f'{W}/sch-04.PDF?v=1&x=2'); chk('a PDF: the connector call that gives the original file, then the attach line, URL quoted for the shell', rc == 2 and call(o) == {'url': f'{W}/sch-04.PDF?v=1&x=2', 'formats': ['file']} and f"sources attach datasheet '{W}/sch-04.PDF?v=1&x=2' <saved file>" in o, (rc, o))
    rc, o = go(f'{W}/page', '--quote', "the maker's own line of text"); chk('a page: the call for its text; the quote you gave is kept', rc == 2 and call(o) == {'url': f'{W}/page', 'formats': ['markdown']} and '<saved file> --quote \'the maker\'"\'"\'s own line of text\' --root bl' in o, (rc, o))
    chk('NEG a refused fetch is still a BLOCKED row without a result', [x[3] + x[7] for x in rows(P)] == ['BLOCKED-'] * 2, rows(P)); px.shutdown()


def failed():
    """a result that says it failed, at any depth and in any type, is no opened page even with a text beside it; its good neighbours still are"""
    P = proj('fa'); T = TXT('MP573'); U = f'{W}/MP573'; good = lambda w='MP573', **k: dict(url=f'{W}/{w}', markdown=TXT(w), metadata=dict(sourceURL=f'{W}/{w}', statusCode=200) | k)
    at = lambda d, *a: gmk('sources', 'attach', 'web', *a, put('c/fa.json', d if isinstance(d, str) else json.dumps(d)), *Q('MP573'), *Q('TS500'), '--root', P); log = lambda: rd(P, 'sources/search_log.tsv')
    for what, d in (('statusCode "403"', good(statusCode='403')), ('statusCode "403 Forbidden"', good(statusCode='403 Forbidden')), ('statusCode 0', good(statusCode=0)), ('success false beside the text', dict(good(), success=False)), ('success "false"', dict(good(), success='false')), ('success false above the text', dict(success=False, data=good())), ('success false two levels up', dict(success=False, data=dict(results=[good()]))),
                    ('status "error"', dict(good(), status='error')), ('status "failed" above', dict(status='failed', data=[good()])), ('status "blocked"', dict(good(), status='blocked')), ('error beside the text', dict(good(), error=dict(code='E1', message='boom'))), ('error above the text', dict(error='SCRAPE_TIMEOUT', data=good())), ('metadata.error', good(error='net::ERR_FAILED')),
                    ('crawl.httpStatusCode "500"', dict(good(), crawl=dict(httpStatusCode='500'))), ('response.status 403', dict(good(), response=dict(status=403))), ('isError of an MCP result', dict(isError=True, content=[dict(type='text', text=json.dumps(good()))])), ('an MCP text under a failed status', dict(status=502, body=json.dumps(good()))),
                    ('errors with no URL next to it: which page failed is unknown', dict(results=[good()], errors=['timeout'])), ('its own URL among the errors', dict(results=[good()], errors=[dict(url=U, error='x')])), ('errors on the page itself', dict(good(), errors=[dict(message='partial')]))):
        for a in ((), (U,)): b4 = log(), rd(P, 'sources/fetch_ledger.tsv'); rc, o = at(d, *a); chk(f'NEG {what}{", URL named" if a else ""}', rc == 1 and re.search('(?m)^FAIL ', o) and 'Traceback' not in o and (log(), rd(P, 'sources/fetch_ledger.tsv')) == b4, (rc, o))
    for what, d in (('a list where one page failed', [good(), dict(good('TS500'), success=False)]), ('an error with its own URL next to a good page', dict(results=[good()], errors=[dict(url=f'{W}/TS500', error='gone')]))):
        with open(os.path.join(TD, P, 'sources/search_log.tsv'), 'w') as fh: fh.write('')
        rc, o = at(d); chk(f'{what}: the good one is logged, the other named, rc 1', rc == 1 and [r[2] for r in rows(P)] == [U + '#browser'] and re.search('(?m)^FAIL .*/TS500', o), (rc, o, log()))
    for what, d in (('statusCode "200"', good(statusCode='200')), ('status "completed", error null, errors []', dict(success=True, status='completed', error=None, errors=[], data=[good()]))): rc, o = at(d); chk(f'{what}: opened', rc == 0, (rc, o))
    b = dict(url=U, fetch=dict(loadedUrl=U, httpStatusCode=200), metadata=dict(title='t'), markdown=T); ap = lambda b_: json.dumps(dict(actorName='apify/web-fetch', status=200, body=json.dumps(b_), bytes=9)) + '\nGET /?url=x on apify/web-fetch returned HTTP 200'
    rc, o = at(ap(b)); chk('Apify web-fetch as saved: JSON inside JSON, a line behind it', rc == 0 and rows(P)[-1][2] == U + '#browser' and 'actorName' not in rd(P, rows(P)[-1][5]), (rc, o))
    n = log(); rc, o = at(ap(b | dict(fetch=dict(loadedUrl=U, httpStatusCode=404)))); chk('NEG Apify, the page itself answered 404', rc == 1 and '404' in o and log() == n, (rc, o)); rc, o = at(ap(b | dict(fetch=dict(loadedUrl=f'{W}/login', httpStatusCode=200)))); chk('NEG Apify, sent on to a login page', rc == 1 and 'login' in o and log() == n, (rc, o))


def moved():
    """audit R, H5: a page that ended on another address (a parked domain, the front page) was logged OPENED for the address that was asked"""
    P = proj('mo'); U = f'{W}/threads/zx98.1'; log = lambda: (rd(P, 'sources/search_log.tsv'), rd(P, 'sources/fetch_ledger.tsv'))
    def at(asked, final, *a, how='fire', **md):
        T = TXT('MP573'); d = dict(fire=dict(markdown=T, metadata=dict(sourceURL=asked, url=final, statusCode=200) | md), tiny=dict(results=[dict(url=asked, final_url=final, text=T)], errors=[]), apify=dict(url=asked, markdown=T, fetch=dict(loadedUrl=final)))[how]
        return gmk('sources', 'attach', 'web', *a, put('c/mo.json', json.dumps(d)), *Q('MP573'), '--root', P)
    for f in ('https://parked.example/', W + '/', W + '/threads/other.2', W + '/threads/ZX98.1', 'https://forum.maker.example/threads/zx98.1', U + '?page=2', W + '/en/threads/zx98.1'):
        for a in ((), (U,)): b4 = log(); rc, o = at(U, f, *a); chk(f'NEG sent on to {f}{", asked URL named" if a else ""}: not logged, the final URL is named', rc == 1 and re.search(f'(?m)^FAIL .*{re.escape(f)}(?!\\w)', o) and log() == b4, (rc, o))
    for how in ('tiny', 'apify'): b4 = log(); rc, o = at(U, 'https://parked.example/', how=how); chk(f'NEG the same from {how}', rc == 1 and 'https://parked.example/' in o and log() == b4, (rc, o))
    b4 = log(); rc, o = at(W + '/i.php?topic=83.0', W + '/i.php'); chk('NEG a dead topic sent to the index', rc == 1 and log() == b4, (rc, o))
    b4 = log(); rc, o = at(W + '/de/x', W + '/en/x', language='en'); chk('NEG from one language to another', rc == 1 and log() == b4, (rc, o))
    rc, o = at(U, W + '/threads/zx98-1.html', W + '/threads/zx98-1.html'); chk('the final URL named: logged under it', rc == 0 and rows(P)[-1][2] == W + '/threads/zx98-1.html#browser', (rc, o))
    for what, a, f, md in (('https, www, slash, case of the host', 'http://maker.example/a/B', 'https://www.Maker.example/a/B/', {}), ('front page with and without its slash', W, W + '/', {}), ('order of the query', W + '/i.php?a=1&b=2', W + '/i.php?b=2&a=1', {}), ('a session id', W + '/i.php?topic=3', W + '/i.php?PHPSESSID=0a1b&topic=3', {}),
                           ('%20', W + '/a%20b', W + '/a b', {}), ('the language that the page declares', W + '/x/y', W + '/en-us/x/y', dict(language='en')), ('the same, taken away', W + '/en/x', W + '/x', dict(language='en-US'))):
        rc, o = at(a, f, **md); chk(f'the same page: {what}', rc == 0 and rows(P)[-1][2] == a + '#browser', (rc, o))
    b4 = log(); rc, o = at(U, U, status=404); chk('NEG metadata.status 404', rc == 1 and '404' in o and log() == b4, (rc, o)); rc, o = at(U, U, status='published'); chk('metadata.status of an article is no HTTP status', rc == 0, (rc, o))
    put('fo/readme.txt', TXT('MP573')); b4 = log(); rc, o = gmk('sources', 'attach', 'web', W + '/', 'fo', *Q('MP573'), '--root', P); chk('NEG a file of a folder that does not say its URL: none is made up from its name', rc == 1 and re.search('(?m)^FAIL .*no URL.*readme', o) and log() == b4, (rc, o))
    put('c/two.json', json.dumps(dict(results=[dict(url=f'{W}/{w}', text=TXT(w)) for w in ('MP573', 'TS500')]))); b4 = log(); rc, o = gmk('sources', 'attach', 'web', 'c/two.json', '--shot', put('c/s.png', b'x', 'wb'), *Q('MP573'), *Q('TS500'), '--root', P); chk('NEG one --shot, two pages', rc == 1 and 'belongs to one page' in o and log() == b4, (rc, o))


def handover():
    """1176, second person: 13 PDFs of the maker were gone, the manifest had no URL, each was searched again by hand; `sources add` put another file under an old id without a word"""
    import http.server, threading
    P = proj('ha'); man = lambda: rd(P, 'sources/manifest.tsv'); row = lambda i: (re.findall(rf'(?m)^{i}\t.*$', man()) or [''])[0].split('\t'); A, B = mkpdf('0 0 m 9 9 l S'), mkpdf('0 0 m 99 9 l S'); web = {'/a.pdf': A, '/b.pdf': B}
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self): b = web.get(self.path); self.send_response(200 if b else 404); self.end_headers(); self.wfile.write(b or b'')
    srv = http.server.HTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); S = f'http://127.0.0.1:{srv.server_address[1]}'; env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    go = lambda *a: gmk('sources', *a, '--root', P, env=env); f = lambda n: os.path.join(TD, P, 'sources', n)
    for n, b in (('a', A), ('b', A + b'%b'), ('c', A + b'%c'), ('d', A + b'%d')): put(f'ha/sources/{n}.pdf', b, 'wb')
    rc, o = go('add', 'a', 'sources/a.pdf', '--page', '1', '--drawing', '--note', 'Rev D', '--url', S + '/a.pdf'); chk('add --url: kept in the row, still 7 columns', rc == 0 and len(row('a')) == 7 and row('a')[6] == f'{S}/a.pdf | Rev D', (rc, o, row('a')))
    go('add', 'a', 'sources/a.pdf', '--page', '1', '--drawing'); chk('added again without --url: URL and note stay', row('a')[6] == f'{S}/a.pdf | Rev D', row('a'))
    rc, o = go('add', 'x', 'sources/a.pdf', '--url', 'maker.example/a'); chk('NEG --url that is no URL: refused', rc == 1 and re.search('(?m)^FAIL .*--url', o) and not row('x')[0], (rc, o))
    go('add', 'b', 'sources/b.pdf', '--page', '1', '--note', f'the manual, {S}/b.pdf, issue 2'); go('add', 'c', 'sources/c.pdf', '--page', '1'); go('add', 'd', 'sources/d.pdf', '--page', '1', '--url', S + '/gone.pdf')
    for n in 'abcd': os.remove(f(n + '.pdf'))
    rc, o = go('check'); chk('check names every missing file, its URL (an old free-text note counts) and the command', rc == 1 and all(re.search(rf'(?m)^MISSING {n}: sources/{n}\.pdf .*{re.escape(u)}.*`gmk\.py sources refetch {n}{w} --root ha`', o) for n, u, w in (('a', S + '/a.pdf', ''), ('b', S + '/b.pdf', ''), ('c', 'no URL', ' <file>'), ('d', S + '/gone.pdf', ''))), (rc, o))
    m = man(); rc, o = go('refetch', 'a'); chk('refetch: the same bytes are put back, the manifest untouched', rc == 0 and os.path.isfile(f('a.pdf')) and _rb(f('a.pdf')) == A and man() == m, (rc, o))
    rc, o = go('refetch', 'b'); chk('NEG the URL gives another version: FAIL with both sha, nothing put in place', rc == 1 and re.search('(?m)^FAIL b: another version', o) and row('b')[4][:12] in o and not os.path.exists(f('b.pdf')) and man() == m, (rc, o)); kept = re.search(r'sources/ev/_pending/\S+\.pdf', o); chk('what came is kept aside, with the command that adds it under a new id', kept and _rb(os.path.join(TD, P, kept.group())) == B and 'sources add b_2 ' in o, o)
    rc, o = go('refetch', 'd'); chk('NEG 404: FAIL, the connector call and the command to go on', rc == 1 and '404' in o and 'firecrawl_scrape {' in o and 'refetch d <saved file>' in o and not os.path.exists(f('d.pdf')), (rc, o))
    rc, o = go('refetch', 'c'); chk('NEG no URL and no file given: FAIL', rc == 1 and re.search('(?m)^FAIL c: no URL', o), (rc, o)); rc, o = go('refetch', 'c', put('dl/found.pdf', A + b'%c', 'wb')); chk('a file found elsewhere: the sha decides', rc == 0 and os.path.isfile(f('c.pdf')), (rc, o))
    rc, o = go('refetch'); chk('without an id: every missing file, rc 1 while one is left', rc == 1 and re.search('(?m)^FAIL b', o) and re.search('(?m)^FAIL d', o) and not re.search(r'(?m)^\w+ [ac]\b', o), (rc, o))
    web['/e.pdf'] = A + b'%e'; put('ha/sources/e.pdf', A + b'%e', 'wb'); go('add', 'e', 'sources/e.pdf', '--url', S + '/e.pdf'); os.remove(f('e.pdf')); rc, o = go('refetch'); chk('NEG a good file after a failed one does not turn rc to 0', rc == 1 and 'restored e' in o and 'FAIL b' in o, (rc, o))
    put('ha/sources/d.pdf', b'mine', 'wb'); rc, o = go('refetch', 'd', put('dl/d.pdf', A + b'%d', 'wb')); chk('NEG another file already stands there: not overwritten', rc == 1 and _rb(f('d.pdf')) == b'mine', (rc, o))
    put('ha/sources/manifest.tsv', man() + f'evil\tfile\t../out.pdf\t2026-12-25\t{hashlib.sha256(A).hexdigest()}\t1\t{S}/a.pdf\n'); rc, o = go('refetch', 'evil'); chk('NEG a manifest that points outside the project writes nothing there', rc == 1 and not os.path.exists(os.path.join(TD, 'out.pdf')), (rc, o));
    put('ha/sources/manifest.tsv', m + f'../../../../esc\tfile\tsources/z.pdf\t2026-12-25\t{"0" * 64}\t1\t{S}/a.pdf\n'); rc, o = go('refetch', '../../../../esc'); kept = re.search(r'kept as (\S+),', o); chk('NEG an id with ../ : what came stays inside the project', rc == 1 and kept and '..' not in kept.group(1) and not [x for x in os.listdir(TD) + os.listdir(os.path.join(TD, P)) if x.startswith('esc')], (rc, o))
    web['/w.html'] = b'<p>\r\nMP573\r\n</p>\r\n'; put('ha/sources/w.html', web['/w.html'], 'wb'); go('add', 'w', 'sources/w.html', '--url', S + '/w.html'); os.remove(f('w.html')); rc, o = go('refetch', 'w'); chk('a text with CRLF: the same file is taken back, byte for byte', rc == 0 and os.path.isfile(f('w.html')) and _rb(f('w.html')) == web['/w.html'], (rc, o)); srv.shutdown()


def version():
    """1176: `sources add` with an id in use replaced the row and its sha256 in silence: what cited the id now rests on another file"""
    P = proj('ve'); man = lambda: rd(P, 'sources/manifest.tsv'); add = lambda *a: gmk('sources', 'add', *a, '--page', '1', '--root', P); old = hashlib.sha256(b'issue 1').hexdigest()
    put('ve/sources/m.txt', 'issue 1'); add('m', 'sources/m.txt', '--note', 'the manual'); m = man(); put('ve/sources/m.txt', 'issue 2'); put('ve/sources/n.txt', 'issue 3')
    for what, t in (('the file changed', 'sources/m.txt'), ('another file', 'sources/n.txt'), ('a bare URL', f'{W}/m')): rc, o = add('m', t); chk(f'NEG same id, {what}: refused, old sha named, row untouched', rc == 1 and re.search(f'(?m)^FAIL m .*{old[:12]}', o) and '--new-version' in o and man() == m, (rc, o))
    rc, o = add('m', 'sources/m.txt', '--new-version', ' '); chk('NEG --new-version without a reason', rc == 1 and man() == m, (rc, o))
    rc, o = add('m', 'sources/m.txt', '--new-version', 'issue 2 corrects R5'); chk('--new-version "<reason>": replaced, the old sha and the reason stay in the row', rc == 0 and re.search(rf'(?m)^m\tfile\t.*\twas sha256 {old[:12]}: issue 2 corrects R5$', man()), (rc, o, man()))


ROWS = dict(path=path, gear=gear, keyword=keyword, leads=leads, connector=connector, pdf=pdf, blocked=blocked, failed=failed, moved=moved, handover=handover, version=version)
for n_ in sys.argv[2:] or ROWS: print(n_ + ': ' + ROWS[n_].__doc__); ROWS[n_]()
print(f'=> {"FAIL" if bad else "PASS"} ({bad} failed)'); sys.exit(1 if bad else 0)
