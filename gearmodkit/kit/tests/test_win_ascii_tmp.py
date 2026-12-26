#!/usr/bin/env python3
"""W1 (Windows, TEMP/TMP co chu Viet): MSVC `cl` tao response file cua linker trong %TMP% bang API ANSI -> `D8018 cannot create linker response file`
khi TMP co ky tu ngoai code page (CI job 'Netlist -> plugin (Windows, staff path)', 21/12). compile_cpp phai (a) chon thu muc tam toan ASCII khi tempdir co dau,
(b) dat TEMP/TMP cua tien trinh cl = thu muc ASCII do. MO PHONG tren Linux (khong co Windows/cl that): patch toolchain + subprocess.run, kiem cmd/env.
Usage: test_win_ascii_tmp.py <gmk.py>."""
import importlib.util, os, sys, tempfile
G = os.path.abspath(sys.argv[1]); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(G)))
fails = []
def load(name):
    p = os.path.join(ROOT, name, 'tools', 'compiler.py'); s = importlib.util.spec_from_file_location('c_' + name, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
for base in ('VDL_COMP_DSP_Base_1_0_4', 'VDL_SAT_DSP_Base_1_0_0'):
    m = load(base)
    with tempfile.TemporaryDirectory() as fb:
        fn = getattr(m, 'ascii_tmp_base', None)
        if fn is None: fails.append(f'{base}: ascii_tmp_base missing'); continue
        if fn('/tmp/ascii only', fallback=fb) != '/tmp/ascii only': fails.append(f'{base}: ASCII path must be kept')
        r = fn('D:\\a\\_temp\\Th\u01b0 m\u1ee5c th\u1eed', fallback=fb)
        if not (r.isascii() and os.path.isdir(r)): fails.append(f'{base}: non-ASCII tempdir must map to an existing ASCII dir, got {r!r}')
        # (b) cl gets TEMP/TMP = ASCII td even when the machine TEMP has accents
        seen = {}
        m.toolchain = lambda: ('cl', {'TEMP': 'D:\\Nguy\u1ec5n', 'TMP': 'D:\\Nguy\u1ec5n', 'PATH': ''})
        m.exec_tmp = lambda: fn('D:\\Nguy\u1ec5n V\u0103n \u1ea0', fallback=fb)
        class P:  # fake CompletedProcess
            returncode = 0; stdout = ''; stderr = ''
        def fake_run(cmd, **k): seen.update(cmd=cmd, env=k.get('env'), cwd=k.get('cwd')); return P()
        m.subprocess.run = fake_run
        m.compile_cpp(os.path.join(ROOT, 'VDL_COMP_DSP_Base_1_0_4', 'tests', 'core_check.cpp'), os.path.join(fb, 'o.exe'), [fb])
        e = seen.get('env') or {}
        if not (e.get('TEMP', 'x').isascii() and e.get('TMP', 'x').isascii() and e.get('TEMP') == seen.get('cwd')): fails.append(f'{base}: cl env TEMP/TMP must equal the ASCII work dir (env={e.get("TEMP")!r} cwd={seen.get("cwd")!r})')
if fails:
    print('FAIL win ascii tmp:'); [print('  ' + f) for f in fails]; sys.exit(1)
print('PASS win ascii tmp: non-ASCII tempdir -> ASCII dir; cl process gets TEMP/TMP = that dir (COMP + SAT base)')
