#!/usr/bin/env python3
"""B3: PowerShell 5.1 `cmd > evidence/x.txt` ghi UTF-16 LE co BOM (Notepad cu: UTF-8 BOM). Gate doc UTF-8 => van ban rac => `=> FAIL`/`rc=1` KHONG bi thay (PASS gia)
hoac `SUCCESS` cua pluginval khong thay. core.read_text phai nhan ra BOM UTF-16 LE/BE va UTF-8 va decode dung.
Usage: test_win_utf16_evidence.py <gmk.py>."""
import os, shutil, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
sys.path.insert(0, os.path.dirname(G))
from gmk import gate as gm
import gmk.core as core
def chk(n, ok):
    if not ok: fails.append(n)
t = tempfile.mkdtemp()
def mk(name, text, enc):
    p = os.path.join(t, name)
    with open(p, 'wb') as f:
        f.write(text.replace('\n', '\r\n').encode(enc))
    return p
ENCS = (('utf-16 (LE+BOM, PowerShell 5.1 >)', 'utf-16'), ('utf-16-be + BOM', None), ('utf-8-sig', 'utf-8-sig'))
def enc_bytes(text, kind):
    if kind == 'utf-16-be + BOM': return b'\xfe\xff' + text.encode('utf-16-be')
    return text.encode(dict(ENCS)[kind])
for kind, _ in ENCS:
    def mkp(name, text):
        p = os.path.join(t, name)
        with open(p, 'wb') as f:
            f.write(enc_bytes(text.replace('\n', '\r\n'), kind))
        return p
    chk(f'{kind}: `=> FAIL` bi bat', len(gm.release_verdict_bad(mkp('verify_cpp_f.txt', 'MAIN : null -50 dB\n=> FAIL (1)\n'), '')) == 1)
    chk(f'{kind}: `rc=1` bi bat', len(gm.release_verdict_bad(mkp('verify_cpp_r.txt', 'compile : PASS\nrc=1\n'), '')) == 1)
    chk(f'{kind}: file sach van PASS', gm.release_verdict_bad(mkp('audit4b_ok.txt', '=> B\u1ece QUA\n=> PASS\n'), '') == [])
    txt = core.read_text(mkp('pluginval.txt', 'Starting tests in: pluginval / Open plugin (cold)...\nSUCCESS\nTests completed successfully\n=> PASS\n')) if hasattr(core, 'read_text') else ''
    chk(f'{kind}: read_text thay dong SUCCESS cua pluginval, CRLF -> LF, khong con BOM', 'SUCCESS\nTests' in txt and not txt.startswith(('\ufeff', '\xff', '\xfe')) and '\r' not in txt)
chk('utf-8 thuong + chu Viet khong doi', hasattr(core, 'read_text') and core.read_text(mk('v.txt', 'SỬA: gain l\u1ec7ch\n', 'utf-8')) == 'SỬA: gain l\u1ec7ch\n')
shutil.rmtree(t, ignore_errors=True)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
