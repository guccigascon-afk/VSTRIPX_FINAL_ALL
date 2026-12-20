#!/usr/bin/env python3
"""L45/C1/C3 test. Usage: test_release_verdict.py <gmk.py>."""
import hashlib, importlib.util, os, sys, tempfile
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'): _s.reconfigure(encoding='utf-8', errors='replace')
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
sys.path.insert(0, os.path.dirname(G))
sys.path.insert(0, os.path.dirname(os.path.abspath(G))); from gmk import gate as gm
t = tempfile.mkdtemp()
def mk(name, body): p = os.path.join(t, name); open(p, 'w', encoding='utf8', newline='\n').write(body); return p
from gmk.core import sha as _sha
def s8(p): return _sha(p, 8)
bad = mk('audit4b_x.txt', '## level 0 dBu\n=> BỎ QUA\nH4 -71.9 / -83.3 SỬA\n=> SỬA\n')
bsha = s8(bad)
chk('A: => SỬA without ACCEPT is reported', len(gm.release_verdict_bad(bad, 'no accept here')) == 1)
chk('B: ACCEPT <file> sha256=<hash>: <reason> clears it', gm.release_verdict_bad(bad, f'- ACCEPT audit4b_x.txt sha256={bsha}: H4 0 dBu Oracle -71.9 vs floor -72.0, 0.1 dB above floor') == [])
chk('B2: ACCEPT without sha256 is rejected (C1)', len(gm.release_verdict_bad(bad, '- ACCEPT tests/audit4b_x.txt: H4 0 dBu Oracle -71.9 vs floor -72.0')) == 1)
chk('B3: ACCEPT in code fence is rejected (C1)', len(gm.release_verdict_bad(bad, f'```\n- ACCEPT audit4b_x.txt sha256={bsha}: H4 0 dBu Oracle -71.9 vs floor -72.0\n```')) == 1)
chk('B4: ACCEPT with wrong sha256 is rejected (C1)', len(gm.release_verdict_bad(bad, '- ACCEPT audit4b_x.txt sha256=00000000: H4 0 dBu Oracle -71.9 vs floor -72.0')) == 1)
chk('C: ACCEPT with a short reason does not clear it', len(gm.release_verdict_bad(bad, f'ACCEPT audit4b_x.txt sha256={bsha}: ok')) == 1)
chk('D: clean file passes', gm.release_verdict_bad(mk('audit4b_ok.txt', '=> BỎ QUA\n=> PASS\n'), '') == [])
chk('E: a FAIL line is caught', len(gm.release_verdict_bad(mk('verify_cpp_f.txt', 'null -50 dB\nFAIL verify-cpp: null above -120\n'), '')) == 1)
vc = mk('verify_cpp_g.txt', 'MAIN : null -198 dB (PASS <= -120 dB)\noracle ngspice: gain diff 0.0826 dB (FAIL: gain <= 0.05 dB; each harmonic <= 0.2 dB)\nrc=1\n')
vsha = s8(vc)
chk('F: verify-cpp with "(FAIL: ...)" and rc=1 is caught', len(gm.release_verdict_bad(vc, '')) == 1)
chk('G: ... and ACCEPTed with sha256 + reason clears', gm.release_verdict_bad(vc, f'ACCEPT tests/verify_cpp_g.txt sha256={vsha}: gain 0.082 dB < 0.1 dB ear, harm 0.56 dB < 1 dB ear table') == [])
chk('H: compile : FAIL and oracle ngspice: NOT RUN caught (C3)', len(gm.release_verdict_bad(mk('verify_cpp_c3.txt', 'compile : FAIL (err)\noracle ngspice: NOT RUN\n'), '')) == 1)
chk('I: mid-line FAIL no signal caught (C3)', len(gm.release_verdict_bad(mk('verify_cpp_ns.txt', 'MAIN : FAIL no signal\n'), '')) == 1)
multi_blk = f'## Block\n### R1\n- ACCEPT audit4b_x.txt sha256={bsha}: H4 0 dBu Oracle -71.9 vs floor -72.0, 0.1 dB above floor\n### R2\n- Kết quả: ok\n'
chk('J: ACCEPT in earlier ### block is rejected', len(gm.release_verdict_bad(bad, multi_blk)) == 1)
import shutil
shutil.rmtree(t, ignore_errors=True)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
