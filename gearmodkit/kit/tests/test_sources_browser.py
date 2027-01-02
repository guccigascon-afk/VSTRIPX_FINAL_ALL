#!/usr/bin/env python3
"""`sources fetch`: optional rendered-browser step after `direct`. Usage: test_sources_browser.py <gmk.py>. No real browser: a fake `playwright` package records every URL it is asked to open.
(1) JavaScript shell (200, <script>, almost no text) + Playwright -> page text comes from the browser, via=browser, FOUND; (2) same page without Playwright -> same attempts and BLOCKED row as before the step existed;
(3) robots.txt disallows the page -> browser never opened; (4) bot check page -> browser never opened; (5) 403 -> browser never opened; (6) a normal page -> browser never opened;
(7) browser that crashes -> the chain goes on, no traceback; (8) a rendered login wall is a wall, not a page."""
import os, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok, why=''):
    if not ok: fails.append(n + (f' [{" ".join(str(why).split())[-200:]}]' if why else ''))
Q = 'The MX400 output stage idles at twenty milliamps according to the builder'
FULL = f'<html><body><p>{Q}, bias set with the trimmer.</p><p>' + ' '.join(f'filler{i}' for i in range(900)) + '</p></body></html>'
SHELL = '<html><head><script src="/app.js"></script></head><body><div id="root">Loading</div><noscript>Please enable JavaScript</noscript></body></html>'
PAGES = {'/js': SHELL, '/crash': SHELL, '/private/js': SHELL, '/jswall': SHELL, '/ok': FULL, '/bot': '<html><body>Validating browser... This should only take a moment.<script>x</script></body></html>'}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split('?')[0]
        if p == '/robots.txt': c, t, b = 200, 'text/plain', b'User-agent: *\nDisallow: /private/\n'
        elif p in PAGES: c, t, b = 200, 'text/html', PAGES[p].encode()
        else: c, t, b = 403, 'text/html', b'no'
        self.send_response(c); self.send_header('Content-Type', t); self.end_headers(); self.wfile.write(b)
srv = HTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); B = f'http://127.0.0.1:{srv.server_address[1]}'
t = tempfile.mkdtemp(); P = t + '/proj'; os.makedirs(P + '/sources')
with open(P + '/DECISIONS.md', 'w') as fh: fh.write('# Testgear 0.1\n')
os.makedirs(t + '/fake/playwright')
with open(t + '/fake/playwright/__init__.py', 'w'): pass
seen = t + '/opened.txt'
with open(t + '/full.html', 'w') as fh: fh.write(FULL)
with open(t + '/fake/playwright/sync_api.py', 'w') as fh:
    fh.write(f'''
class R: status = 200
class Page:
    def goto(self, url, **k):
        with open({seen!r}, 'a') as _f: _f.write(url + '\\n')
        self.url = url
        if '/crash' in url: raise RuntimeError('browser crashed')
        return R()
    def wait_for_timeout(self, ms): pass
    def content(self):
        if '/jswall' in self.url: return '<html><body>Please log in to view this thread. Captcha required.</body></html>'
        with open({t + '/full.html'!r}) as _f: return _f.read()
class Br:
    def new_page(self, **k): return Page()
    def close(self): pass
class Ch:
    def launch(self, **k): return Br()
class PW: chromium = Ch()
class sync_playwright:
    def __enter__(self): return PW()
    def __exit__(self, *a): return False
''')
with open(t + '/run.py', 'w') as fh:
    fh.write('import sys, runpy\nmode, g = sys.argv[1:3]\nif mode == "with": sys.path.insert(0, %r)\nelse: sys.modules["playwright"] = None\nsys.argv = [g] + sys.argv[3:]\nrunpy.run_path(g, run_name="__main__")\n' % (t + '/fake'))
env = {k: v for k, v in os.environ.items() if k.lower() not in ('http_proxy', 'https_proxy')}; env.update(GMK_WAYBACK=B + '/web/2/', NO_PROXY='127.0.0.1', no_proxy='127.0.0.1')
def run(mode, page, *a):
    with open(seen, 'w'): pass
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', t + '/run.py', mode, G, 'sources', 'fetch', 'web', f'{B}{page}?kw=MX400', *a, '--root', P], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=t, env=env, timeout=120)
    with open(seen) as fh: opened = fh.read().split()
    return r.returncode, r.stdout + r.stderr, opened
def ev():
    with open(P + '/sources/ev/' + sorted(os.listdir(P + '/sources/ev'))[-1]) as fh: return fh.read()
try:
    rc, o, s = run('with', '/js', '--quote', Q); chk('1 JavaScript page read through the browser', rc == 0 and 'FOUND' in o and len(s) == 1 and 'via=browser ' in ev() and Q in ev(), o)
    rc, o, s = run('without', '/js', '--quote', Q); chk('2 without Playwright: BLOCKED with the old attempts only', rc == 2 and 'direct:200:' in o and 'browser-ua:' not in o and 'wayback:403:' in o and 'browser:' not in o, o)
    rc, o, s = run('with', '/private/js'); chk('3 robots.txt disallow -> browser not opened', rc == 2 and s == [] and 'robots' in o, o)
    for n, p in (('4 bot check', '/bot'), ('5 403', '/dead')):
        rc, o, s = run('with', p); chk(n + ' -> browser not opened', rc == 2 and s == [], o)
    rc, o, s = run('with', '/ok', '--quote', Q); chk('6 normal page -> browser not opened', rc == 0 and s == [] and 'via=direct' in ev(), o)
    rc, o, s = run('with', '/crash'); chk('7 browser crash -> chain goes on, no traceback', rc == 2 and len(s) == 1 and 'wayback:403:' in o and 'Traceback' not in o, o)
    rc, o, s = run('with', '/jswall'); chk('8 rendered login wall -> BLOCKED', rc == 2 and len(s) == 1, o)
except Exception as e: fails.append(f'crash: {e!r}')
print('FAIL: ' + '; '.join(fails) if fails else 'PASS test_sources_browser (8 checks)'); sys.exit(1 if fails else 0)
