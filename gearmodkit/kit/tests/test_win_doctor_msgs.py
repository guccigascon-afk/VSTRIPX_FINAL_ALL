#!/usr/bin/env python3
"""B5: thong bao cho nhan vien khong biet C++/dong lenh. (1) doctor: thieu cong cu => cach cai DUNG HDH (Windows: python.org, choco install ngspice, Visual Studio Build Tools
"Desktop development with C++", CMake, JUCE, pluginval; Linux: apt). (2) doctor khong --root khong tao ./evidence. (3) spice thieu ngspice: goi y theo HDH.
(4) dk emit thieu --outdir: rc != 0 + dong FAIL. (5) audit-4b THD 'BO QUA' ghi ro KHONG phai PASS.
MO PHONG: Windows gia lap bang GMK_PROBE_WINDOWS=1 (khong co Windows that); PATH rong de moi cong cu 'thieu'. Usage: test_win_doctor_msgs.py <gmk.py>."""
import os, shutil, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
sys.path.insert(0, os.path.dirname(G))
FX = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(G))), 'fixtures', 'bridge_suite')
t = tempfile.mkdtemp(prefix='gmk_b5_'); empty = os.path.join(t, 'empty'); os.makedirs(empty); cwd = os.path.join(t, 'cwd'); os.makedirs(cwd)
def run(args, **env):
    e = {k: v for k, v in os.environ.items() if k not in ('GMK_PROBE_WINDOWS', 'JUCE_DIR', 'JUCE_PATH')}; e.update(env)
    r = subprocess.run([sys.executable, '-I', G, *args], capture_output=True, text=True, encoding='utf-8', errors='replace', env=e, cwd=cwd, timeout=120)
    return r.returncode, r.stdout + r.stderr
def chk(n, ok, extra=''):
    if not ok: fails.append(n + (f' [{extra[-200:]!r}]' if extra else ''))
try:
    rc, o = run(['doctor'], GMK_PROBE_WINDOWS='1', PATH=empty, HOME=empty, USERPROFILE=empty)      # 'thieu het' = ca ~/JUCE cua may chay test
    for need in ('python.org', 'choco install ngspice', 'Desktop development with C++', 'cmake', 'JUCE', 'pluginval'):
        chk(f'doctor (Windows, thieu het): goi y co "{need}"', need in o, o)
    chk('doctor (Windows) khong goi y apt-get', 'apt-get' not in o, o)
    chk('doctor khong --root: khong tao ./evidence trong cwd', not os.path.exists(os.path.join(cwd, 'evidence')), str(os.listdir(cwd)))
    if os.name != 'nt':
        rc, o = run(['doctor'], PATH=empty)
        chk('doctor (Linux, thieu het): goi y apt-get, khong choco', 'apt-get install' in o and 'choco' not in o, o)
    rc, o = run(['doctor', '--root', cwd], PATH=empty)
    chk('doctor --root X: van ghi X/evidence/probe_*.txt', os.path.isdir(os.path.join(cwd, 'evidence')) and any(f.startswith('probe_') for f in os.listdir(os.path.join(cwd, 'evidence'))), o)
    nl = [os.path.join(FX, 'ce_bjt.net'), '--models', os.path.join(FX, 'models.lib'), '--map', os.path.join(FX, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND']
    rc, o = run(['spice', 'op', *nl], GMK_PROBE_WINDOWS='1', PATH=empty)
    chk('spice thieu ngspice (Windows): goi y choco, khong apt-get', rc != 0 and 'NOT RUN' in o and 'choco install ngspice' in o and 'apt-get' not in o, o)
    if os.name != 'nt':
        rc, o = run(['spice', 'op', *nl], PATH=empty)
        chk('spice thieu ngspice (Linux): goi y apt-get', rc != 0 and 'NOT RUN' in o and 'apt-get install ngspice' in o, o)
    rc, o = run(['dk', 'emit', *nl, '--name', 'x'])
    chk('dk emit thieu --outdir: rc != 0 va dong FAIL', rc != 0 and any(l.startswith('FAIL') and '--outdir' in l for l in o.splitlines()), f'rc={rc} {o}')
    try:
        from gmk.audit import bo_qua_note
        n = bo_qua_note('-100')
    except ImportError as e: n = f'ImportError {e}'
    chk('audit-4b THD BO QUA co "(KHÔNG phải PASS: mức quá nhỏ để kết luận" ', 'BỎ QUA' in n and 'KHÔNG phải PASS: mức quá nhỏ để kết luận' in n, n)
finally:
    shutil.rmtree(t, ignore_errors=True)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
