#!/usr/bin/env python3
"""L45/C1/C3 test. Usage: test_release_verdict.py <gmk.py>."""
import hashlib, importlib.util, os, re, sys, tempfile
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'): _s.reconfigure(encoding='utf-8', errors='replace')
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
sys.path.insert(0, os.path.dirname(G))
sys.path.insert(0, os.path.dirname(os.path.abspath(G))); from gmk import gate as gm
t = tempfile.mkdtemp()
def mk(name, body):
    p = os.path.join(t, name)
    with open(p, 'w', encoding='utf8', newline='\n') as fh:
        fh.write(body)
    return p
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

# ---- 0.16.32 (G6): branches of validators.py that no test protected (each was proven by a mutation, see the CHANGELOG)
from gmk.gate import _validate_cpu, _validate_audit4b
def has(errs, rx): return any(re.search(rx, e) for e in errs)
# CPU `x % @ Nk` branch (vp > max_pct only counts at <= 96 kHz; a negative / non-finite figure is invalid at any rate)
chk('K1: 99 % @ 48k exceeds the ceiling', has(_validate_cpu('CPU 99.0% @ 48k\n', 'c.txt'), r'99\.0% @ 48k invalid or exceeds'))
chk('K2: 30 % @ 48k is fine (no 25 % WARN threshold)', _validate_cpu('CPU 30.0% @ 48k\n', 'c.txt') == [])
chk('K3: 99 % @ 192k is not a FAIL (192 kHz hosts: WARN only)', _validate_cpu('CPU 99.0% @ 192k\n', 'c.txt') == [])
chk('K4: -1 % @ 48k is invalid', has(_validate_cpu('CPU -1.0% @ 48k\n', 'c.txt'), r'invalid or exceeds'))
chk('K5: nan % @ 48k is invalid', has(_validate_cpu('CPU nan% @ 48k\n', 'c.txt'), r'invalid or exceeds'))
chk('K6: 99 % @ 96k still counts (the exemption starts above 96 kHz)', has(_validate_cpu('CPU 99.0% @ 96k\n', 'c.txt'), r'invalid or exceeds'))
chk('K7: 0.0 % @ 48k is invalid (dead/fake bench)', has(_validate_cpu('CPU 0.0% @ 48k\n', 'c.txt'), r'invalid or exceeds'))
chk('K8: 0.0 % CPU is invalid (dead/fake bench)', has(_validate_cpu('0.0% CPU\n', 'c.txt'), r'invalid or exceeds'))
# ---- P21b Task 1: Gate CPU Addendum (CPU_WARN removed, CPU_FAIL=95% RT fuse, cpu_report flatness)
from gmk.gate import validators as _gv
chk('K9: CPU_WARN is not exported by gmk.gate or gmk.gate.validators', not hasattr(gm, 'CPU_WARN') and not hasattr(_gv, 'CPU_WARN'))
chk('K10: CPU_FAIL stays 95.0 (RT dropout/xrun fuse)', gm.CPU_FAIL == 95.0 and _gv.CPU_FAIL == 95.0)
_cpu_report = getattr(gm, 'cpu_report', None)
_jf = (
    '# comment: 1 kHz at 0.01 FS: 99.00% @ 48k\n'
    'stereo product, 1 kHz at 0.05 FS: 15.49% @ 48k\n'
    'stereo product, 1 kHz at 0.50 FS: 19.15% @ 48k\n'
    'stereo product, 1 kHz at 2.00 FS (clip): 21.65% @ 48k\n'
    'stereo product, 15 kHz at 0.50 FS: 27.20% @ 48k\n'
)
_r_jf = _cpu_report(_jf) if callable(_cpu_report) else ''
chk('K11: cpu_report emits factual % + flatness worst/1kHz without WARN/above 25',
    callable(_cpu_report) and '15.49%' in _r_jf and '27.20%' in _r_jf
    and 'worst/1kHz=1.76x @ 48k' in _r_jf and 'WARN' not in _r_jf and 'above 25' not in _r_jf)
_multi = (
    'stereo product, 1 kHz at 0.05 FS: 15.49% @ 48k\n'
    'stereo product, 15 kHz at 0.50 FS: 27.20% @ 48k\n'
    'stereo product, 1 kHz at 0.05 FS: 15.50% @ 192k\n'
    'stereo product, 15 kHz at 0.50 FS: 28.53% @ 192k\n'
)
_r_mu = _cpu_report(_multi) if callable(_cpu_report) else ''
chk('K12: cpu_report handles multi-rate cpu_product.txt cleanly',
    callable(_cpu_report) and '15.49%' in _r_mu and '28.53% @ 192k' in _r_mu
    and '1.76x @ 48k' in _r_mu and '1.84x @ 192k' in _r_mu and 'WARN' not in _r_mu)
_r_no1k = _cpu_report('CPU 30.0% @ 48k\nCPU 40.0% @ 48k\n') if callable(_cpu_report) else ''
chk('K13: cpu_report falls back gracefully when no 1 kHz label exists',
    callable(_cpu_report) and '30.00%' in _r_no1k and '40.00%' in _r_no1k
    and 'worst/1kHz' not in _r_no1k and 'WARN' not in _r_no1k and 'above 25' not in _r_no1k)
chk('K14: cpu_report returns empty string when no % @ fs measurements exist',
    callable(_cpu_report) and _cpu_report('# empty\n') == '')
import subprocess as _sp
_cs = os.path.join(os.path.dirname(G), 'check_sync.py')
_net = mk('smuggle.net', 'R1 R 10k 1=IN 2=OUT\n')
_cpp = mk('smuggle.cpp', 'constexpr double R1 = 10000.0;\n// gmk:off smuggle test\nconstexpr double R1 = 99999.0;\n// gmk:on\n')
_r_sm = _sp.run([sys.executable, '-I', _cs, _net, _cpp], capture_output=True, text=True)
chk('S1: check_sync catches netlist constant re-declared inside // gmk:off', _r_sm.returncode != 0)
# verdict lines: `rc=[1-9]` and a bare `NOT RUN`
for k_, body_, want_ in (('rc=1', 'rc=1\n', 1), ('rc=-11', 'rc=-11\n', 1), ('rc=0', 'rc=0\n', 0), ('bare NOT RUN', 'audit-diff NOT RUN: ngspice not installed\n', 1),
                         ('NOT RUN inside a word', 'CANNOT RUNTIME\n', 0)):
    chk(f'V1: verdict line {k_}', len(gm.release_verdict_bad(mk('verify_cpp_v1.txt', body_), '')) == want_)
# audit-4b level block: the relaxed branch (no `>= 2` harmonic rows when >= 2 `H<k> > fs/2` rows AND a Spur row say why) in both directions
HDR = '=== 4B vs 4A ORACLE (0 dBu)\nNull (B-A re A rms)            -90.0 dB  PASS (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\n'
NY = 'H2   > fs/2 (30.0 kHz), không đo bậc này; xem dòng Spur\nH3   > fs/2 (45.0 kHz), không đo bậc này; xem dòng Spur\n'
SP = 'Spur không hài (alias)   -95.0 @1000 Hz /   -95.0 @1000 Hz dBc  (bỏ qua < -80)  BỎ QUA\n'
H1 = 'H2   -90.0 /   -90.0 dBc  (bỏ qua < -60.0)  BỎ QUA\n'
chk('B1: Null+Gain, 0 H rows, 2 `> fs/2` rows + Spur row = complete', not has(_validate_audit4b(HDR + NY + SP, 'a.txt'), r'incomplete'))
chk('B2: ... without the Spur row = incomplete', has(_validate_audit4b(HDR + NY, 'a.txt'), r'level block 1 incomplete'))
chk('B3: ... with only ONE `> fs/2` row + Spur = incomplete', has(_validate_audit4b(HDR + NY.splitlines(True)[0] + SP, 'a.txt'), r'level block 1 incomplete'))
chk('B4: 1 H row alone (no `> fs/2`, no Spur) = incomplete', has(_validate_audit4b(HDR + H1, 'a.txt'), r'incomplete'))
chk('B5: 2 normal H rows = complete', not has(_validate_audit4b(HDR + H1 + 'H3   -90.0 /   -90.0 dBc  (bỏ qua < -67.0)  BỎ QUA\n', 'a.txt'), r'incomplete'))
chk('B6: a Spur row cannot excuse a block without Null', has(_validate_audit4b('=== 4B vs 4A ORACLE (0 dBu)\nGain tuyệt đối B/A             +0.000 dB  PASS\n' + NY + SP, 'a.txt'), r'incomplete'))
chk('B7: an audible alias spur is still caught in the relaxed branch', has(_validate_audit4b(HDR + NY + 'Spur không hài (alias)  -70.0 @1000 Hz /   -50.0 @1000 Hz dBc  (bỏ qua < -80)  SỬA\n', 'a.txt'), r'audible spur'))
# audit4b_coverage: what the cited audit-4b files leave out together (the attacks on a whole project are F15-F17 of test_audit_fixes)
from gmk.gate.validators import audit4b_coverage
def lv(*dbu, h2='-50.0', head=''): return head + ''.join(f'=== 4B vs 4A ORACLE (48000 samples @ 48000 Hz, 1000 Hz @ {d} dBu, Oracle 8x) ===\nH2   {h2} /   {h2} dBc\n' for d in dbu)
NL_, LIN_ = {'Q1': ('NPN', 'BC547'), 'R1': ('R', '1k')}, {'R1': ('R', '1k'), 'SW1': ('SWITCH', '-'), 'T1': ('XFMR', '1:2')}
chk('L1: 3 levels, one loud', audit4b_coverage([lv(-20, 0), lv(6)], NL_) == [])
chk('L2: 2 levels', has(audit4b_coverage([lv(-20, 0), lv(0)], NL_), r'only 2 different level'))
chk('L3: transistor, nothing audible', has(audit4b_coverage([lv(-20, 0, 6, h2='-61.0')], NL_), r'no level with a harmonic'))
chk('L4: linear parts only have no harmonic to show', audit4b_coverage([lv(-20, 0, 6, h2='-150.0')], LIN_) == [])
chk('L5: a transformer with a core curve has', has(audit4b_coverage([lv(-20, 0, 6, h2='-150.0')], LIN_, ['T1']), r'no level with a harmonic'))
Q3 = [lv(-20, 0, 6, h2='-150.0')]; only = lambda typ: audit4b_coverage(Q3, {'R1': ('R', '1k'), 'X1': (typ, '1k')})
for typ in ('C_FILM', 'C_POL', 'R_FUSE', 'L_AIR', 'RHEOSTAT', 'HEAD_COIL', 'REG_ADJ', 'DG412', 'TESTPOINT'): chk(f'L6: {typ} is linear, as in gmk ac', only(typ) == [])
for typ in ('LED', 'D', 'NJF', 'TRIODE', 'OPAMP_DIP8', 'NE5532', 'VCA', 'RELAY', 'CD4066', 'LM13700'): chk(f'L7: {typ} is not', has(only(typ), r'no level with a harmonic'))
chk('L8: every nonlinear part constant in the product: nothing to compare', audit4b_coverage(Q3, NL_, constant=True) == [])
chk('L9: ... three levels are still asked', has(audit4b_coverage([lv(-20, 0, h2='-150.0')], NL_, constant=True), r'only 2 different level'))
chk('L10: the FAIL says what a linearised product can do', has(audit4b_coverage(Q3, NL_), r'raise the highest of --levels.*os-pick .*--no-auto.*without --linearize'))
BR = lambda a, b: f"product: dsp Engine @ 48000 Hz, controls {{'drive': 0.0, 'pot_P1': {a}, 'pot_P2': {b}, 'config': 0}}\n"
chk('P1: one more run moves every pot', audit4b_coverage([lv(-20, 0, 6, head=BR(0.5, 0.5)), lv(6, head=BR(1, 0.2))], NL_) == [])
e_ = audit4b_coverage([lv(-20, 0, 6, head=BR(0.5, 0.5)), lv(6, head=BR(1, 0.5))], NL_)
chk('P2: the pot that did not move is named, with what to change in the command that was run', len(e_) == 1 and has(e_, r'P2 only at 0\.5: .*audit-4b.*P2=1 in place of P2=\.\. in --set / --config.*pot_P2=1 in --params.*ONE level is enough.*audit4b_pots\.txt') and not has(e_, 'P1 only'))
chk('P3: no second --set / --params to append: audit-4b refuses them', not has(e_, r'<the same arguments>|--set P2'))
e_ = audit4b_coverage([lv(-20, 0, 6, head='Oracle config: netlist x.net --set P1=0.5,SW1=LO\n')], {**NL_, 'P1': ('POT', '10k')})
chk('P4: a plain product: its own control, no pot_P1', has(e_, r'P1 only at 0\.5: .*P1=1 in place of P1=\.\. in --set / --config.*ONE level') and not has(e_, 'pot_P1'))
import shutil
shutil.rmtree(t, ignore_errors=True)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
