#!/usr/bin/env python3
"""B4: VDL_*_DSP_Base/tools/compiler.py doc `set` cua VsDevCmd (va vswhere) bang code page OEM cua console, khong phai ANSI/UTF-8: bien moi truong co dau (USERPROFILE, PATH) khong bi meo.
MO PHONG tren Linux: os/shutil/subprocess trong module bi thay bang gia (khong co VS/Windows that); mo phong stdout cua cmd.exe la bytes cp850.
Usage: test_win_compiler_oem.py <gmk.py>."""
import importlib.util, os, pathlib, subprocess, sys, types
G = os.path.abspath(sys.argv[1]); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(G))); fails = []
def load(base):
    sp = importlib.util.spec_from_file_location('compiler_' + base, os.path.join(ROOT, base, 'tools', 'compiler.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
SET = 'PATH=C:\\Users\\Nguy\u00ean\\bin;C:\\Windows\nUSERPROFILE=C:\\Users\\Nguy\u00ean\nCom=caf\u00e9\n'.encode('cp850')
class FakeOs:
    name = 'nt'
    def __getattr__(self, a): return getattr(os, a)
for base in ('VDL_COMP_DSP_Base_1_0_4', 'VDL_SAT_DSP_Base_1_0_0'):
    m = load(base); calls = []
    def run(cmd, **kw):
        calls.append(kw); out = b'C:\\VS\n' if isinstance(cmd, list) else SET
        if kw.get('text') or kw.get('encoding'): out = out.decode(kw.get('encoding') or 'utf-8', kw.get('errors') or 'strict')   # nhu subprocess that: text=True => da decode
        return types.SimpleNamespace(stdout=out, stderr=b'', returncode=0)
    m._oem = lambda: 'cp850'
    m.os = FakeOs(); m.shutil = types.SimpleNamespace(which=lambda n, path=None: '/fake/cl' if path else None)
    m.subprocess = types.SimpleNamespace(run=run, list2cmdline=subprocess.list2cmdline)
    old = pathlib.Path.is_file; pathlib.Path.is_file = lambda self: True
    try:
        try: c, env = m.toolchain()
        except Exception as e: fails.append(f'{base}: toolchain() loi {type(e).__name__}: {e}'); continue
    finally: pathlib.Path.is_file = old
    if env.get('USERPROFILE') != 'C:\\Users\\Nguy\u00ean' or env.get('Com') != 'caf\u00e9': fails.append(f'{base}: env sau VsDevCmd bi meo: USERPROFILE={env.get("USERPROFILE")!r} Com={env.get("Com")!r}')
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
