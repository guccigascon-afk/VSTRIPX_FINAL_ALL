#!/usr/bin/env python3
"""M3: (a) fence parity: sources._src_accept phai doc ACCEPT_SRC giong gate.approvals (fence khong dong => an het phan con lai, fail-closed);
stage._holes khong duoc AN placeholder sau fence khong dong (fail-closed theo huong nguoc lai). (b) thieu compiler: tablegen/bridge_suite bao 1 dong + cach cai theo HDH;
co g++ thi van build. Usage: test_fence_parity.py <gmk.py>."""
import os, shutil, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); TOOLS = os.path.dirname(G); fails = []
sys.path.insert(0, TOOLS); sys.path.insert(0, os.path.join(os.path.dirname(TOOLS), 'tools', 'extra'))
def chk(n, ok, extra=''):
    if not ok: fails.append(n + (f' [{str(extra)[-220:]!r}]' if extra else ''))
from gmk.gate.approvals import accept_lines
from gmk import sources, stage, tablegen
ACC = 'ACCEPT_SRC S1: ly do du dai hon muoi lam ky tu'
t = tempfile.mkdtemp(prefix='gmk_m3_')
def led(txt):
    p = os.path.join(t, 'D.md')
    with open(p, 'w', encoding='utf-8') as f:
        f.write(txt)
    return p
CASES = {'khong fence': f'# D\n{ACC}\n', 'fence dong': f'```\n{ACC}\n```\n', 'fence khong dong': f'# D\n```\n{ACC}\n', 'fence lac roi ACCEPT dong': f'```\nx\n```\n{ACC}\n',
         'ACCEPT truoc fence lac': f'{ACC}\n```\nnote\n'}
for n, txt in CASES.items():
    p = led(txt); gate = bool(accept_lines(txt)); src = sources._src_accept(t, 'S1', p)
    chk(f'parity sources/gate [{n}]: gate={gate} sources={src}', gate == src)
for n, txt, want in (('fence khong dong', '# x\n```\nchu <placeholder bo trong> o day\n', True), ('fence dong', '```\n<a b>\n```\n', False)):
    chk(f'stage._holes [{n}] holes={want}', bool(stage._holes(txt)) == want)
# (b) thieu compiler
empty = os.path.join(t, 'empty'); os.makedirs(empty)
e = {k: v for k, v in os.environ.items() if k not in ('CXX', 'GMK_PROBE_WINDOWS')}; e['PATH'] = empty
from gmk.core import install_hint
logs = []; old = os.environ.get('PATH'); os.environ.pop('CXX', None); os.environ['PATH'] = empty
try: r = tablegen.make(lambda x: t, 'ns', 0, [48000], 4, 4, 8, 1.0, log=logs.append)
finally: os.environ['PATH'] = old
chk('tablegen.make thieu compiler: tra {} (Newton)', r == {}, r)
chk('tablegen.make thieu compiler: dong WARN co install_hint', len(logs) == 1 and install_hint('g++') in logs[0], logs)
r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'extra', 'bridge_suite.py'), '--only', 'ce_bjt'], capture_output=True, text=True, env=e, timeout=60)
ls = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
chk('bridge_suite thieu compiler: rc!=0', r.returncode != 0, r.stdout + r.stderr)
chk('bridge_suite thieu compiler: 1 dong FAIL + install_hint', len(ls) == 1 and ls[0].startswith('FAIL') and install_hint('g++') in ls[0], ls)
if shutil.which('g++') or shutil.which('clang++'):
    import bridge_suite
    src = os.path.join(t, 'a.cpp')
    with open(src, 'w') as f:
        f.write('int main(){return 0;}\n')
    rc, log = bridge_suite.cpp_build(src, os.path.join(t, 'a.out'), t)
    chk('bridge_suite.cpp_build voi g++ thuc: rc 0', rc == 0 and os.path.isfile(os.path.join(t, 'a.out')), log)
shutil.rmtree(t, ignore_errors=True)
print('FAIL ' + '; '.join(fails) if fails else 'PASS test_fence_parity'); sys.exit(1 if fails else 0)
