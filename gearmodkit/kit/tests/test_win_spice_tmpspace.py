#!/usr/bin/env python3
"""B1 (Windows, TMPDIR/TEMP co dau cach): `spice ac|thd|gr` phai chay khi thu muc tam co dau cach (C:\\Users\\Nguyen Van A\\AppData\\Local\\Temp).
ngspice `wrdata <duong dan tuyet doi co dau cach>` hong ke ca khi quote => file ten tuong doi + cwd = thu muc tam.
Usage: test_win_spice_tmpspace.py <gmk.py>. NOT RUN (rc 0, in 'NOT RUN') neu khong co ngspice."""
import os, shutil, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1])
FX = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(G))), 'fixtures', 'bridge_suite')     # <gearmodkit>/fixtures/bridge_suite
if not (shutil.which('ngspice') or shutil.which('ngspice_con')):
    print('NOT RUN: ngspice not installed'); sys.exit(0)
fails = []
base = tempfile.mkdtemp(prefix='gmk_b1_'); sp = os.path.join(base, 'a b'); os.makedirs(sp)
fx2 = os.path.join(base, 'Nguy\u1ec5n V\u0103n \u1ea0', 'GMK kit (b\u1ea3n 1)'); shutil.copytree(FX, fx2)    # du an cung co dau cach + chu Viet
FX = fx2
env = dict(os.environ, TMPDIR=sp, TEMP=sp, TMP=sp)
common = [os.path.join(FX, 'ce_bjt.net'), '--models', os.path.join(FX, 'models.lib'), '--map', os.path.join(FX, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND']
def run(*a):
    r = subprocess.run([sys.executable, '-I', G, 'spice', *a], capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, cwd=base, timeout=300)
    return r.returncode, r.stdout + r.stderr
try:
    for name, args, want in (('ac', ['ac', *common, '--f', '100:1000:3'], 'f_hz,db,deg'),
                             ('thd', ['thd', *common, '--levels', '-20', '--per', '6', '--ana', '2', '--ppc', '256'], 'in_dbu,out_dbu'),
                             ('gr', ['gr', *common, '--f', '1000', '--pre', '0.005', '--atk', '0.01', '--rel', '0.01', '--ppc', '64'], 'gr_ss')):
        rc, o = run(*args)
        if rc != 0 or want not in o or 'no such vector' in o: fails.append(f'spice {name} voi TMPDIR co dau cach: rc={rc}: {o.strip()[-160:]!r}')
    left = [x for x in os.listdir(sp) if x.startswith('gmk_')]
    if left: fails.append(f'thu muc tam khong duoc don: {left}')
finally:
    shutil.rmtree(base, ignore_errors=True)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
