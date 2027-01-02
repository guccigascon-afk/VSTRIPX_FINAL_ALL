#!/usr/bin/env python3
"""L50 test: the kit owns page capture. Usage: test_sources_fetch.py <gmk.py>. Local http.server plays: /ok (long page, keyword MX400, 2 content images), /ua (403 unless browser UA),
/dead (403 always, incl. fake wayback), /wall (200 login wall), /tiny (200, 300 chars, no keyword), /big (200, 6000 chars, no keyword).
Checks: (1) no --quote on a keyword page -> refused, nothing logged; (2) fabricated quote -> refused; (3) real quote -> FOUND, tool=kit-fetch; (4) 403 for default UA -> browser-UA chain recovers;
(5) always-403 -> BLOCKED row rc 2, NOT concluded, class not covered; (6) login wall -> blocked; (7) tiny page no keyword -> BLOCKED, never NOT_FOUND; (8) big page no keyword -> NOT_FOUND;
(9) audit: page with content images needs a paired attach shot; fake 1 KB shot refused; real PNG accepted; (10) `sources log` on forum class = tool=manual -> audit refuses, ACCEPT_SRC releases;
(11) editing the evidence body -> audit FAIL; (12) legacy tool=WebFetch row -> audit FAIL. FAILs on the pre-L50 gmk.py (no fetch/attach, WebFetch rows pass), PASSes on the current one."""
import os, re, subprocess, sys, tempfile, threading, zlib, struct, random
from http.server import BaseHTTPRequestHandler, HTTPServer
G = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'tools', 'gmk.py')); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
LOREM = ('The MX400 output stage idles at twenty milliamps according to the builder, bias set with the trimmer. ' * 3)
FILL = ' '.join('filler%d' % i for i in range(900))
PAGES = {'/ok': f'<html><body><p>{LOREM}</p><p>{FILL}</p><img src="/attachments/scope1.png"><img src="/attachments/scope2.png"><img src="/images/avatar.gif"></body></html>',
         '/ok2': f'<html><body><p>{LOREM}</p><p>{FILL}</p><img src="/attachments/scope1.png"></body></html>',
         '/short': '<html><body>LOGIN REGISTER Home Help Search ' + ('Testing your TS500 MX400 table 1kHz 0.4VAC output 9.2V. ' * 40) + '</body></html>',
         '/wall': '<html><body>Please log in to view this thread. Captcha required.</body></html>',
         '/tiny': '<html><body>Nothing about it here at all.</body></html>',
         '/big': f'<html><body><p>{FILL} {FILL}</p></body></html>',
         '/ua': f'<html><body><p>{LOREM}</p><p>{FILL}</p></body></html>'}
def png(w, h):
    raw = b''.join(b'\x00' + bytes(random.randrange(256) for _ in range(w * 3)) for _ in range(h))
    def ck(tag, d): return struct.pack('>I', len(d)) + tag + d + struct.pack('>I', zlib.crc32(tag + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + ck(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + ck(b'IDAT', zlib.compress(raw, 1)) + ck(b'IEND', b'')

PNG1 = png(320, 320)
MOVED = {'/patent/US123zx': '/big', '/txt-old': '/plain', '/nt-old': '/notype', '/pdf-old.pdf': '/other.pdf', '/big2': '/big2/'}; TYPES = {'/plain': 'text/plain', '/notype': None, '/other.pdf': 'application/pdf'}; PAGES['/big2/'] = PAGES['/big']; PAGES.update({k: PAGES['/big'] for k in TYPES}); PAGES['/meta-old'] = PAGES['/big'].replace('<body>', '<head><meta http-equiv="refresh" content="0; url=/ok"></head><body>')
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split('?')[0]
        if p.startswith('/web/2/'): p = p[6:]   # fake wayback prefix /web/2/<url path>
        if p.startswith('/http'): p = re.sub(r'^/https?://[^/]+', '', p) or '/'
        ua = self.headers.get('User-Agent', '')
        if p == '/attachments/scope1.png': self.send_response(200); self.send_header('Content-Type', 'image/png'); self.end_headers(); self.wfile.write(PNG1); return
        if p in MOVED: self.send_response(302); self.send_header('Location', MOVED[p]); self.end_headers(); return
        if p == '/dead' or (p == '/ua' and 'Mozilla' not in ua) or p not in PAGES: self.send_response(403); self.end_headers(); return
        self.send_response(200); t_ = TYPES.get(p, 'text/html'); t_ and self.send_header('Content-Type', t_); self.end_headers(); self.wfile.write(PAGES[p].encode())
import contextlib, types
@contextlib.contextmanager
def mock_browser(at):
    from unittest import mock
    sys.path.insert(0, os.path.dirname(os.path.abspath(G))); import gmk.sources as gs
    pg = mock.MagicMock(); pg.url = at; pg.goto.return_value.status = 200; pg.content.return_value = 'x'; pw = mock.MagicMock(); pw.__enter__.return_value.chromium.launch.return_value.new_page.return_value = pg
    with mock.patch.dict(sys.modules, {'playwright': types.ModuleType('playwright'), 'playwright.sync_api': types.SimpleNamespace(sync_playwright=lambda: pw)}), mock.patch.object(gs, '_robots_ok', return_value=True): yield gs
srv = HTTPServer(('127.0.0.1', 0), H); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{port}'
env = dict(os.environ, GMK_WAYBACK=B + '/web/2/', NO_PROXY='127.0.0.1', no_proxy='127.0.0.1'); env.pop('HTTP_PROXY', None); env.pop('HTTPS_PROXY', None); env.pop('http_proxy', None); env.pop('https_proxy', None)
t = tempfile.mkdtemp(); P = os.path.join(t, 'proj'); os.makedirs(P + '/sources')
def _rd(p, mode='r', encoding=None):
    with open(p, mode, encoding=encoding) as fh: return fh.read()
def _wr(p, data, mode='w', encoding=None):
    with open(p, mode, encoding=encoding) as fh: fh.write(data)
_wr(P + '/DECISIONS.md', '# Testgear 0.1\n')
def run(*a):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', G, *a, '--root', P], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=t, env=env, timeout=180); return r.returncode, r.stdout + r.stderr
def last():
    r = rows(); return r[-1] if r else [""] * 9
def rows(): 
    f = P + '/sources/search_log.tsv'; return [l.split('\t') for l in _rd(f).splitlines() if l.strip() and not l.startswith('#')] if os.path.isfile(f) else []
try:
    rc, o = run('sources', 'fetch', 'designer-forum', B + '/ok?kw=MX400')
    chk('1 keyword page without --quote refused, nothing logged', rc != 0 and 'quote' in o and len(rows()) == 0)
    rc, o = run('sources', 'fetch', 'designer-forum', B + '/ok?kw=MX400', '--quote', 'The MX400 idles at forty amps and glows red nicely')
    chk('2 fabricated quote refused, nothing logged', rc != 0 and len(rows()) == 0)
    Q = 'The MX400 output stage idles at twenty milliamps according to the builder'
    rc, o = run('sources', 'fetch', 'designer-forum', B + '/ok?kw=MX400', '--quote', Q)
    r = rows(); chk('3 real quote -> FOUND, tool=kit-fetch', rc == 0 and len(r) == 1 and r[0][7] == 'FOUND' and 'tool=kit-fetch' in r[0][8] and 'img_content=2' in r[0][8])
    n0 = len(rows())
    for u, to in (('/patent/US123zx', '/big'), ('/txt-old', '/plain'), ('/nt-old', '/notype'), ('/pdf-old.pdf', '/other.pdf'), ('/meta-old', '/ok')):      # the archive of this server sends on too
        rc, o = run('sources', 'fetch', 'patent', B + u); chk(f'3b {u} sends on to another page: rc 2, no row, the command for the new URL', rc == 2 and f"fetch patent {B}{to}" in o and len(rows()) == n0)
    with mock_browser(B + '/big') as gs_: chk('3b in the browser step too', gs_._http_render(B + '/ok')[:2] == (302, B + '/big') and gs_._http_render(B + '/big')[0] == 200)
    rc, o = run('sources', 'fetch', 'web', 'file:///etc/hostname'); chk('3b a file: URL is refused without a crash', rc != 0 and 'Traceback' not in o)
    rc, o = run('sources', 'fetch', 'web', B + '/big2'); chk('3c sent on to the same page with a slash: logged as before', rc == 0 and rows()[-1][7] == 'NOT_FOUND')
    sys.path.insert(0, os.path.dirname(os.path.abspath(G))); import gmk.sources as gs; from unittest import mock
    with tempfile.TemporaryDirectory() as d2, mock.patch.dict(os.environ, env), mock.patch.object(gs, '_src_plan', return_value=('G', [], [dict(id='P1', kws=['zz9001'])])):
        for k in ('HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy'): os.environ.pop(k, None)
        os.makedirs(d2 + '/sources'); gs._src_fetch_cmd(d2, ['web', B + '/ok2', '--plan', 'P1', '--quote', Q]); row = _rd(d2 + '/sources/search_log.tsv')
        chk('3b a true quote from a page without the keyword of the gap is no FOUND', 'NOT_FOUND' in row)
        gs._src_fetch_cmd(d2, ['web', B + '/ok', '--quote', Q]); chk('3c ... without a gap the quote is the evidence', '\tFOUND\t' in _rd(d2 + '/sources/search_log.tsv'))
    rc, o = run('sources', 'fetch', 'web', B + '/ua?kw=MX400', '--quote', Q)
    chk('4 403 for default UA is NOT auto-spoofed with Chrome UA (rc 2, BLOCKED, no browser-ua)', rc == 2 and last()[3] == 'BLOCKED' and last()[7] == '-' and 'browser-ua' not in o and 'browser-ua' not in _rd(P + '/sources/ev/S002.txt'))
    rc, o = run('sources', 'fetch', 'patent', B + '/dead?kw=MX400')
    r = rows(); chk('5 always-403 -> rc 2, BLOCKED row, no result', rc == 2 and r[-1][3] == 'BLOCKED' and r[-1][7] == '-' and 'attach' in o)
    rc, o = run('sources', 'fetch', 'bench', B + '/wall?kw=MX400')
    chk('6 login wall -> blocked (rc 2)', rc == 2 and last()[3] == 'BLOCKED')
    rc, o = run('sources', 'fetch', 'datasheet', B + '/tiny?kw=MX400')
    _tiny_ev = _rd(P + '/sources/ev/' + last()[0] + '.txt', encoding='utf-8')
    chk('7 tiny page without keyword never becomes NOT_FOUND (status=NO_TEXT, not BLOCKED)', rc == 2 and last()[3] == 'BLOCKED' and last()[7] == '-' and 'status=NO_TEXT' in _tiny_ev and '\nNO_TEXT ' in o)
    rc, o = run('sources', 'fetch', 'datasheet', B + '/big?kw=MX400')
    chk('8 big page without keyword -> NOT_FOUND', rc == 0 and last()[7] == 'NOT_FOUND')
    rc, o = run('sources', 'audit'); sid1 = rows()[0][0] if rows() else 'S001'
    chk('9a audit FAILs the image page without paired browser shot', 'content image' in o and sid1 in o)
    txt = t + '/page.txt'; _wr(txt, LOREM + FILL)
    fake = t + '/fake.png'; _wr(fake, b'\x89PNG\r\n\x1a\n' + b'0' * 900, mode='wb')
    rc, o = run('sources', 'attach', 'designer-forum', B + '/ok?kw=MX400', '--text', txt, '--shot', fake, '--quote', Q)
    chk('9b 1 KB fake screenshot refused', rc != 0 and 'screenshot' in o)
    real = t + '/real.png'; _wr(real, png(320, 320), mode='wb')
    rc, o = run('sources', 'attach', 'designer-forum', B + '/ok?kw=MX400', '--text', txt, '--shot', real, '--quote', Q)
    chk('9c real PNG + quote attach accepted', rc == 0)
    rc, o = run('sources', 'audit'); chk('9d audit no longer flags the image page', 'content image' not in o)
    rc, o = run('sources', 'fetch', 'bench', B + '/ok2?kw=MX400', '--quote', Q)
    chk('9e kit downloads the content image itself (saved 1/1, # img: line, file on disk)', rc == 0 and 'saved 1/1' in o and '# img: ' in _rd(P + '/sources/ev/' + last()[0] + '.txt'))
    rc, o = run('sources', 'audit'); chk('9f audit accepts the page whose images the kit saved (no attach needed)', last()[0] + '): page has' not in o)
    short = t + '/short.txt'; _wr(short, 'Thread title Quad Tape thing. ' + 'Hank says the hum is 50Hz on channel two and four of his quad build. ' * 14)
    rc, o = run('sources', 'attach', 'build-thread', B + '/q1?kw=MX400', '--text', short)
    chk('9h short browser page, no keyword, no quote -> NOT_FOUND refused', rc != 0 and 'NOT_FOUND needs --quote' in o)
    rc, o = run('sources', 'attach', 'build-thread', B + '/q1?kw=MX400', '--text', short, '--quote', 'Hank says the hum is 50Hz on channel two and four')
    chk('9i same page with a verbatim quote -> NOT_FOUND accepted and audit clean for it', rc == 0 and last()[7] == 'NOT_FOUND' and (last()[0] + '): NOT_FOUND') not in run('sources', 'audit')[1])
    rc, o = run('sources', 'fetch', 'web', B + '/short?kw=MX400', '--quote', 'Testing your TS500 MX400 table 1kHz 0.4VAC')
    chk('9g short legit page with a LOGIN nav link is NOT treated as a wall', rc == 0 and last()[7] == 'FOUND')
    rc, o = run('sources', 'log', 'build-thread', B + '/ok?kw=MX400', '--evidence', txt, '--result', 'FOUND')
    rc, o = run('sources', 'audit'); chk('10a pasted text (tool=manual) refused by audit', 'tool=manual' in o)
    sidm = [x for x in rows() if 'tool=manual' in x[8]][0][0]
    _wr(P + '/DECISIONS.md', f'\n- ACCEPT_SRC {sidm}: thread read in full by Thang on 07/12, text pasted by hand\n', mode='a')
    rc, o = run('sources', 'audit'); chk('10b ACCEPT_SRC with reason releases it', f'({sidm}): tool=manual' not in o)
    ev = P + '/sources/ev/S001.txt'; s = _rd(ev); _wr(ev, s.replace('twenty milliamps', 'forty milliamps', 1) if 'twenty milliamps' in s else s + 'x')
    rc, o = run('sources', 'audit'); chk('11 evidence body edited after capture -> audit FAIL', ('sha mismatch' in o or 'body_sha' in o) and 'S001' in o)
    lp = P + '/sources/search_log.tsv'; L = _rd(lp).splitlines()
    _wr(lp, 'S099\tweb\thttps://x.example/q?MX400\tOPENED\t2026-12-07\tsources/ev/S003.txt\t' + 'ab' * 32 + '\tFOUND\ttool=WebFetch(condensed)\n', mode='a')
    rc, o = run('sources', 'audit'); chk('12 legacy tool=WebFetch row -> audit FAIL (tool=webfetch)', 'S099' in o and 'tool=webfetch' in o.lower())
    # Task 1.3: _pending save on quote miss, grep excludes manifest/fetch_ledger/search_log, _html_text keeps [LINK: ...], no _UA_BROWSER/Chrome spoof
    rc, o = run('sources', 'fetch', 'web', B + '/ok?kw=MX400')
    chk('13a quote miss saves _pending/*.txt', rc != 0 and '_pending/' in o and os.path.isdir(P + '/sources/ev/_pending') and any(f.endswith('.txt') for f in os.listdir(P + '/sources/ev/_pending')))
    rc, o = run('sources', 'grep', 'MX400')
    chk('13b sources grep excludes search_log.tsv / manifest.tsv / fetch_ledger.tsv', rc == 0 and 'search_log.tsv' not in o and 'manifest.tsv' not in o and 'fetch_ledger.tsv' not in o)
    sys.path.insert(0, os.path.dirname(G))
    import gmk.sources as _gs
    _tx, _ = _gs._html_text('<a href="https://example.com/model.lib">Download SPICE</a> <a href="https://example.com/spec.pdf">Datasheet</a>')
    chk('13c _html_text preserves .lib/.pdf/.cir/.zip href as [LINK: ...]', '[LINK: https://example.com/model.lib]' in _tx and '[LINK: https://example.com/spec.pdf]' in _tx)
    _src_txt = _rd(os.path.join(os.path.dirname(G), 'gmk', 'sources.py'), encoding='utf-8')
    chk('13d no Chrome/Mozilla _UA_BROWSER auto-spoof in sources.py', '_UA_BROWSER' not in _src_txt and 'Chrome/124' not in _src_txt)
    chk('13e short HTTP 200 tagged :NO_TEXT and status=NO_TEXT', ':NO_TEXT' in _tiny_ev and 'status=NO_TEXT' in _tiny_ev)
    # 15: the network of this machine refuses the host (the proxy answers CONNECT with 403): stop there, one line, no archive copy; 16: another proxy error keeps the old chain
    class Px(BaseHTTPRequestHandler):
        code = 403; asked = []
        def log_message(self, *a): pass
        def do_CONNECT(self): Px.asked.append(self.path); self.send_response(Px.code); self.end_headers()
    px = HTTPServer(('127.0.0.1', 0), Px); threading.Thread(target=px.serve_forever, daemon=True).start(); old_env = env; env = dict(old_env, HTTPS_PROXY=f'http://127.0.0.1:{px.server_address[1]}'); env.pop('GMK_WAYBACK')
    for k in ('no_proxy', 'NO_PROXY', 'all_proxy', 'ALL_PROXY'): env.pop(k, None)
    rc, o = run('sources', 'fetch', 'web', 'https://maker.example/mx400.html', '--quote', Q); r = last()
    chk('15a policy 403: only the page itself was asked for, never the archive', Px.asked == ['maker.example:443'])
    chk('15b policy 403: rc 2, BLOCKED row, no result', rc == 2 and r[3] == 'BLOCKED' and r[7] == '-')
    said = [l for l in o.splitlines() if 'maker.example' in l and not l.startswith('logged ')]
    chk('15c policy 403: one line names the host, the web connector and the attach command', len(said) == 1 and 'this machine cannot reach maker.example' in said[0] and 'web connector' in said[0] and 'sources attach web https://maker.example/mx400.html' in said[0] and 'NEXT' not in o)
    Px.code = 502; Px.asked.clear(); rc, o = run('sources', 'fetch', 'web', 'https://maker.example/mx400b.html', '--quote', Q)
    chk('16 proxy 502 is not a policy: the archive is still tried', rc == 2 and Px.asked == ['maker.example:443', 'web.archive.org:443'] and 'NEXT' in o)
    env = old_env; rc, o = run('sources', 'fetch', 'patent', B + '/dead?kw=MX400c'); chk('17 a 403 of the site itself still tries the archive', rc == 2 and 'direct:403' in o and 'wayback:403' in o)
    # C1 (RED->GREEN): 2 NO_TEXT captures for web class must NOT satisfy class coverage in _sources_audit
    P2 = os.path.join(t, 'proj_c1'); os.makedirs(P2 + '/sources/ev')
    import hashlib
    _ev_lines = []
    for _i, _u in enumerate((B + '/tiny?a=1', B + '/tiny?a=2'), 1):
        _sid = f'S{_i:03d}'
        _body = f'URL {_u}\nall attempts failed: direct:200:50B:NO_TEXT wayback:200:50B:NO_TEXT\n'
        _bsha = hashlib.sha256(_body.encode('utf-8')).hexdigest()
        _txt = f'# sid: {_sid}\n# status=NO_TEXT attempts=direct:200:50B:NO_TEXT body_sha={_bsha}\n# ---\n{_body}'
        _fp = os.path.join(P2, 'sources', 'ev', f'{_sid}.txt')
        _wr(_fp, _txt, encoding='utf-8')
        _fsha = hashlib.sha256(_rd(_fp, mode='rb')).hexdigest()
        _ev_lines.append(f'{_sid}\tweb\t{_u}\tBLOCKED\t2026-12-24\tsources/ev/{_sid}.txt\t{_fsha}\t-\ttool=kit-fetch')
    _wr(P2 + '/sources/search_log.tsv', '\n'.join(_ev_lines) + '\n', encoding='utf-8')
    _n_c1, _bad_c1 = _gs._sources_audit(P2)
    chk('14 C1: 2 NO_TEXT captures must NOT cover web class', any('class web:' in b for b in _bad_c1))
    # Medium 1: direct archive URL -> OPENED (not MOVED); archive redirecting to another URL -> MOVED; meta-refresh &amp; + malformed + comment
    PAGES['/meta_amp'] = PAGES['/big'].replace('<body>', '<head><meta http-equiv="refresh" content="0;url=/meta_amp?a=1&amp;b=2"></head><body>')
    PAGES['/meta_cmt'] = PAGES['/big'].replace('<body>', '<head><!-- <meta http-equiv="refresh" content="0;url=/ok"> --></head><body>')
    PAGES['/meta_bad'] = PAGES['/big'].replace('<body>', '<head><meta http-equiv="refresh" content="0;url=http://[bad"></head><body>')
    rc, o = run('sources', 'fetch', 'web', B + '/web/2/' + B + '/big')
    chk('18a M1: direct archive URL opens as NOT_FOUND, not MOVED', rc == 0 and 'MOVED ' not in o and last()[7] == 'NOT_FOUND')
    rc, o = run('sources', 'fetch', 'web', B + '/web/2/' + B + '/patent/US123zx')
    chk('18b M1: archive URL redirecting to another page still MOVED', rc == 2 and 'MOVED ' in o and f'{B}/big' in o)
    rc, o = run('sources', 'fetch', 'web', B + '/meta_amp?a=1&b=2')
    chk('18c M1: meta refresh to self with &amp; opens cleanly', rc == 0 and 'MOVED ' not in o)
    rc, o = run('sources', 'fetch', 'web', B + '/meta_cmt')
    chk('18d M1: meta refresh inside HTML comment ignored', rc == 0 and 'MOVED ' not in o)
    rc, o = run('sources', 'fetch', 'web', B + '/meta_bad')
    chk('18e M1: meta refresh to malformed URL does not crash', rc != 0 and 'Traceback' not in o)
except Exception as e:
    fails.append('crash: %r' % (e,))
print('FAIL: ' + ', '.join(fails) if fails else 'PASS test_sources_fetch (%d checks)' % 42)
if fails:
    sys.exit(1)

import unittest
from unittest import mock

class TestPdfBlank(unittest.TestCase):
    def setUp(self):
        tools_dir = os.path.dirname(os.path.abspath(G))
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        import gmk.sources as gs
        self.gs = gs

    def _run_attach(self, pdf_path, fake_run, fake_text=('', '')):
        with tempfile.TemporaryDirectory() as td:
            proj = os.path.join(td, 'proj')
            os.makedirs(os.path.join(proj, 'sources'), exist_ok=True)
            with mock.patch.object(self.gs, '_pdf_text', return_value=fake_text), \
                 mock.patch.object(self.gs.subprocess, 'run', fake_run):
                return self.gs._src_attach_cmd(proj, ['datasheet', 'https://example.com/doc.pdf', pdf_path])

    def test_rc_nonzero_empty_stdout_returns_none(self):
        r = subprocess.CompletedProcess(['pdftoppm'], 1, stdout=b'', stderr=b'error')
        with mock.patch.object(self.gs.subprocess, 'run', return_value=r):
            self.assertIsNone(self.gs._pdf_blank('dummy.pdf'))

    def test_rc_nonzero_nonempty_stdout_returns_none(self):
        r = subprocess.CompletedProcess(['pdftoppm'], 2, stdout=b'P5\n1 1\n255\n\x00', stderr=b'partial')
        with mock.patch.object(self.gs.subprocess, 'run', return_value=r):
            self.assertIsNone(self.gs._pdf_blank('dummy.pdf'))

    def test_timeout_expired_returns_none(self):
        with mock.patch.object(self.gs.subprocess, 'run', side_effect=subprocess.TimeoutExpired(['pdftoppm'], 60)):
            self.assertIsNone(self.gs._pdf_blank('dummy.pdf'))

    def test_oserror_permission_returns_none(self):
        with mock.patch.object(self.gs.subprocess, 'run', side_effect=PermissionError('denied')):
            self.assertIsNone(self.gs._pdf_blank('dummy.pdf'))

    def test_oserror_not_found_returns_none(self):
        with mock.patch.object(self.gs.subprocess, 'run', side_effect=FileNotFoundError('pdftoppm')):
            self.assertIsNone(self.gs._pdf_blank('dummy.pdf'))

    def test_normal_blank_pdf_returns_true(self):
        r = subprocess.CompletedProcess(['pdftoppm'], 0, stdout=b'P5\n2 2\n255\n\xff\xff\xff\xff', stderr=b'')
        with mock.patch.object(self.gs.subprocess, 'run', return_value=r):
            self.assertIs(self.gs._pdf_blank('dummy.pdf'), True)

    def test_normal_nonblank_pdf_returns_false(self):
        r = subprocess.CompletedProcess(['pdftoppm'], 0, stdout=b'P5\n2 2\n255\n\xff\x00\xff\xff', stderr=b'')
        with mock.patch.object(self.gs.subprocess, 'run', return_value=r):
            self.assertIs(self.gs._pdf_blank('dummy.pdf'), False)

    def test_attach_fails_closed_on_nonzero_rc(self):
        with tempfile.TemporaryDirectory() as td:
            pdf = os.path.join(td, 'scan.pdf')
            with open(pdf, 'wb') as fh:
                fh.write(b'%PDF-1.4\n%%EOF\n')
            r = subprocess.CompletedProcess(['pdftoppm'], 1, stdout=b'', stderr=b'bad')
            with mock.patch('sys.stderr') as fake_err:
                rc = self._run_attach(pdf, lambda *a, **k: r)
            self.assertEqual(rc, 1)
            msg = ''.join(c.args[0] for c in fake_err.write.call_args_list)
            self.assertIn('pdftoppm', msg)
            self.assertNotIn('blank PDF', msg)

    def test_attach_fails_closed_on_timeout(self):
        with tempfile.TemporaryDirectory() as td:
            pdf = os.path.join(td, 'scan.pdf')
            with open(pdf, 'wb') as fh:
                fh.write(b'%PDF-1.4\n%%EOF\n')
            def _boom(*a, **k):
                raise subprocess.TimeoutExpired(['pdftoppm'], 60)
            with mock.patch('sys.stderr') as fake_err:
                rc = self._run_attach(pdf, _boom)
            self.assertEqual(rc, 1)
            msg = ''.join(c.args[0] for c in fake_err.write.call_args_list)
            self.assertIn('pdftoppm', msg)

    def test_attach_rejects_blank_pdf(self):
        with tempfile.TemporaryDirectory() as td:
            pdf = os.path.join(td, 'blank.pdf')
            with open(pdf, 'wb') as fh:
                fh.write(b'%PDF-1.4\n%%EOF\n')
            r = subprocess.CompletedProcess(['pdftoppm'], 0, stdout=b'P5\n2 2\n255\n\xff\xff\xff\xff', stderr=b'')
            with mock.patch('sys.stderr') as fake_err:
                rc = self._run_attach(pdf, lambda *a, **k: r)
            self.assertEqual(rc, 1)
            msg = ''.join(c.args[0] for c in fake_err.write.call_args_list)
            self.assertIn('a blank PDF', msg)

    def test_attach_keeps_nonblank_drawing_pdf(self):
        with tempfile.TemporaryDirectory() as td:
            pdf = os.path.join(td, 'drawing.pdf')
            with open(pdf, 'wb') as fh:
                fh.write(b'%PDF-1.4\n%%EOF\n')
            r = subprocess.CompletedProcess(['pdftoppm'], 0, stdout=b'P5\n2 2\n255\n\xff\x00\xff\xff', stderr=b'')
            rc = self._run_attach(pdf, lambda *a, **k: r)
            self.assertEqual(rc, 2)

if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])

