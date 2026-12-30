#!/usr/bin/env python3
"""B2 (Windows, locale cp1252): moi open() text va subprocess(text=True) phai co encoding='utf-8' (duong dan/netlist co chu Viet khong duoc UnicodeEncodeError).
(a) Dong: `dk emit` tren netlist nam trong thu muc 'Nguyen Van A' (co dau) voi open() mac dinh cp1252 => rc 0, khong UnicodeEncodeError. MO PHONG tren Linux (runner patch open/Popen); khong co Windows that.
(b) Tinh: AST quet kit/tools + VDL_COMP/SAT_DSP_Base (tru TS500, tests): open() text / read_text / write_text / subprocess text=True thieu encoding.
Usage: test_win_encoding.py <gmk.py>."""
import ast, os, shutil, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); KIT = os.path.dirname(os.path.dirname(G)); ROOT = os.path.dirname(KIT)
fails = []
# ---- (a)
# Windows: open() va subprocess(text=True) khong encoding dung cp1252 (ANSI). Chay gmk.py duoi mot runner mo phong dung viec do (tren Linux; khong co Windows that):
# builtins.open mac dinh cp1252, va Popen text-mode ma khong co encoding => loi ro rang (UTF-8 mode chi dung de argv Unicode nhu Windows).
RUNNER = """import builtins, runpy, subprocess, sys
_o = builtins.open
def _open(f, mode='r', buffering=-1, encoding=None, *a, **k):
    if 'b' not in str(mode) and encoding is None and isinstance(f, (str, bytes, __import__('os').PathLike)): encoding = 'cp1252'
    return _o(f, mode, buffering, encoding, *a, **k)
builtins.open = _open
_i = subprocess.Popen.__init__
def _init(self, *a, **k):
    if (k.get('text') or k.get('universal_newlines')) and not k.get('encoding'): raise UnicodeError('subprocess text=True without encoding= (locale cp1252 on Windows)')
    return _i(self, *a, **k)
subprocess.Popen.__init__ = _init
g = sys.argv[1]; sys.argv = sys.argv[1:]; sys.path.insert(0, __import__('os').path.dirname(g))
runpy.run_path(g, run_name='__main__')
"""
FX = os.path.join(ROOT, 'fixtures', 'bridge_suite'); base = tempfile.mkdtemp(prefix='gmk_b2_')
try:
    d = os.path.join(base, 'Nguy\u1ec5n V\u0103n \u1ea0'); shutil.copytree(FX, d)
    out = os.path.join(base, 'dsp')
    r = subprocess.run([sys.executable, '-X', 'utf8=1', '-I', '-c', RUNNER, G, 'dk', 'emit', os.path.join(d, 'ce_bjt.net'), '--models', os.path.join(d, 'models.lib'), '--map', os.path.join(d, 'sync_map.tsv'),
                        '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--config', 'MAIN=', '--outdir', out, '--name', 't1', '--os', '2'],
                       capture_output=True, cwd=base, timeout=240)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace'); tail = txt.strip().splitlines()[-1:]
    if r.returncode != 0 or 'UnicodeEncodeError' in txt or 'Traceback' in txt: fails.append(f'dk emit duong dan co chu Viet, open() mac dinh cp1252: rc={r.returncode} {tail}')
finally:
    shutil.rmtree(base, ignore_errors=True)
# ---- (b)
def kw(c, n): return any(k.arg == n for k in c.keywords)
hits = []
for top in (os.path.join(KIT, 'tools'), os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4'), os.path.join(ROOT, 'VDL_SAT_DSP_Base_1_0_0')):
    for dp, dn, fn in os.walk(top):
        dn[:] = [x for x in dn if x not in ('tests', '__pycache__', 'sources')]
        for f in fn:
            if not f.endswith('.py'): continue
            p = os.path.join(dp, f)
            try:
                with open(p, encoding='utf-8') as _f:
                    t = ast.parse(_f.read())
            except Exception as e: hits.append(f'{p}: khong parse {e}'); continue
            for n in ast.walk(t):
                if not isinstance(n, ast.Call): continue
                fx = n.func; name = fx.attr if isinstance(fx, ast.Attribute) else getattr(fx, 'id', '')
                own = fx.value.id if isinstance(fx, ast.Attribute) and isinstance(fx.value, ast.Name) else ''
                if any(k.arg is None for k in n.keywords): continue          # **kw (run_cmd dat encoding qua setdefault)
                if name == 'open' and own in ('', 'io'):
                    m = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else next((k.value.value for k in n.keywords if k.arg == 'mode' and isinstance(k.value, ast.Constant)), 'r')
                    if isinstance(m, str) and 'b' in m: continue
                    if not kw(n, 'encoding'): hits.append(f'{os.path.relpath(p, ROOT)}:{n.lineno} open')
                elif isinstance(fx, ast.Attribute) and name in ('read_text', 'write_text') and not kw(n, 'encoding'): hits.append(f'{os.path.relpath(p, ROOT)}:{n.lineno} {name}')
                elif own == 'subprocess' and name in ('run', 'check_output', 'Popen'):
                    tv = [k for k in n.keywords if k.arg in ('text', 'universal_newlines')]
                    if tv and not (isinstance(tv[0].value, ast.Constant) and tv[0].value.value is False) and not kw(n, 'encoding'): hits.append(f'{os.path.relpath(p, ROOT)}:{n.lineno} subprocess text')
if hits: fails.append(f'{len(hits)} cho thieu encoding=: ' + '; '.join(hits[:12]) + (' ...' if len(hits) > 12 else ''))
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
