#!/usr/bin/env python3
"""hph (headless-plugin-host) 0.2.0 evidence: the gate reads the numbers, not the [PASS] badges.
Why: in hph 0.2.0 `Variable Block-Size Invariance` and the reset check print [PASS] at any difference (crates/hph-validate/src/checks/rt_and_invariance.rs:49-60,
params_and_state.rs:223-228: a warning only); a plugin that kept old state came out as [PASS] beside `Max delta across block sizes: 1.04e0`.
Its heap count is the opposite: Linux mallinfo2 covers every thread, so the message thread of JUCE makes a clean plugin FAIL in some runs.
tools/extra/hph_check.py counts per thread (hph_heap.c) and writes `# heap calls inside process(): same thread N, other threads M`.
Usage: test_hph_validator.py [path/to/gmk.py]"""
import json, os, shutil, subprocess, sys, tempfile
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, 'reconfigure'): _s.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, '..', 'tools', 'gmk.py')
TOOLS = os.path.dirname(GMK); sys.path.insert(0, TOOLS); sys.path.insert(0, os.path.join(TOOLS, 'extra'))
fails = []
def chk(name, cond, detail=''):
    print(f'  {"PASS" if cond else "FAIL"}  {name}' + ('' if cond else f' :: {str(detail)[-900:]}'))
    if not cond: fails.append(name)
from gmk.gate.validators import _validate_hph as V

# output of hph 0.2.0 on a kit-built VST3 (MP566, 24/12/2026), warnings kept
REAL = '''=== Validation Report: MP566 (ABCDEF019182FAEB5664616E4D353636) ===
  [PASS] ABI & Extensions   | Descriptor & Extension VTable Integrity       (0.00 ms)
         -> 8/12 extensions implemented with valid function tables
  [PASS] Ports              | Audio & Note Port Topology                    (0.01 ms)
         -> 2 audio ports, 0 note ports verified
  [PASS] Parameters         | Parameter Bounds, Uniqueness & Text Formatting (0.05 ms)
         -> Audited 7 parameters
  [PASS] State & Determinism | State Save/Load Roundtrip & Reset Determinism (18.88 ms)
         -> State bytes: 356, post-reset max sample delta: 0.00e0
  [PASS] DSP Invariance     | Variable Block-Size Invariance (1, 17, 64, 512) (7.68 ms)
         -> Max delta across block sizes: 0.00e0
  [PASS] Numerical Health   | Subnormal, +24 dBFS Overload & Recovery Health (84.79 ms)
         -> NaNs: 0, Infs: 0, Subnormals: 0 | Nom(-12dB) Gain=-11.7dB | Hot(+24dB) Gain=-20.9dB (TP=1.8dBTP) | Recovery delta=10.44dB
         WARN: Extended post-overload release/tail decay: output at -12 dBFS differed from pre-overload nominal by 10.44 dB after 128 ms
  [PASS] Real-Time Safety   | Zero-Allocation Audio Thread & Thread-Check Audit (87.11 ms)
         -> RT allocs: 0, RT frees: 0, bytes: 0, thread violations: 0
  [PASS] Bypass & Smoothing | Bypass Null-Test & Parameter Zipper-Noise Audit (28.09 ms)
         -> Bypass null residual: -400.0 dBFS | Max step slew: 2.0941/sample
         WARN: Param 'Drive dB' exhibited high step discontinuity (slew=2.094/sample; consider parameter smoothing)
  [PASS] Extended Contracts | Format-Specific Extended Host & Plugin Contracts (0.02 ms)
         -> IHostApplication::createInstance (IMessage + IAttributeList), IComponentHandler2 (setDirty & groupEdit)

Summary: 9/9 checks passed (0 failed)
'''
def ed(*prs):
    s = REAL
    for a, b in prs:
        assert s.count(a) == 1, a; s = s.replace(a, b)
    return s
RT_BAD = (('RT allocs: 0, RT frees: 0, bytes: 0', 'RT allocs: 1, RT frees: 1, bytes: 80'), ('[PASS] Real-Time', '[FAIL] Real-Time'), ('9/9 checks passed (0 failed)', '8/9 checks passed (1 failed)'))
HEAP = '# heap calls inside process(): same thread %d, other threads 12\n'
BLK, RST = 'across block sizes: 0.00e0', 'sample delta: 0.00e0'

print('=== numbers beat badges ===')
chk('real clean report', V(REAL, 'h') == [], V(REAL, 'h'))
chk('[PASS] with block-size delta 1.04 -> FAIL', any('block' in e for e in V(ed((BLK, 'across block sizes: 1.04e0')), 'h')))
chk('block delta at float noise 1.2e-7 -> ok', V(ed((BLK, 'across block sizes: 1.19e-7')), 'h') == [])
chk('[PASS] with post-reset delta 0.48 -> FAIL', any('reset' in e for e in V(ed((RST, 'sample delta: 4.80e-1')), 'h')))
chk('delta that is not a number -> FAIL', V(ed((BLK, 'across block sizes: NaN')), 'h') != [] and V(ed((BLK, 'across block sizes: inf')), 'h') != [])
chk('block line missing -> FAIL', V(ed(('         -> Max delta across block sizes: 0.00e0\n', '')), 'h') != [])
chk('[PASS] with NaNs: 3 -> FAIL', V(ed(('NaNs: 0', 'NaNs: 3')), 'h') != [])
print('=== heap calls ===')
chk('hph says 1 malloc 1 free, nothing per thread -> FAIL', V(ed(*RT_BAD), 'h') != [])
chk('hph says 1 malloc 1 free, process() thread clean -> ok', V(HEAP % 0 + ed(*RT_BAD), 'h') == [], V(HEAP % 0 + ed(*RT_BAD), 'h'))
chk('process() thread allocates while hph says 9/9 -> FAIL', any('heap' in e for e in V(HEAP % 2 + REAL, 'h')))
chk('two heap lines, one bad -> FAIL', V(HEAP % 0 + HEAP % 2 + REAL, 'h') != [])
chk('allocs with [PASS] badge -> FAIL', V(ed(RT_BAD[0]), 'h') != [])
chk('thread violation is never excused by the heap line', V(HEAP % 0 + ed(('thread violations: 0', 'thread violations: 1')), 'h') != [])
chk('another [FAIL] is never excused by the heap line', V(HEAP % 0 + ed(('[PASS] Ports', '[FAIL] Ports'), ('9/9 checks passed (0 failed)', '8/9 checks passed (1 failed)')), 'h') != [])
chk('RT FAIL and a second failure hidden in the summary -> FAIL', V(HEAP % 0 + ed(RT_BAD[0], RT_BAD[1], ('9/9 checks passed (0 failed)', '7/9 checks passed (2 failed)')), 'h') != [])
print('=== not a report ===')
for n, b in (('empty', ''), ('hello', 'hello\n'), ('no summary', REAL.split('\nSummary')[0]), ('0 checks', '=== Validation Report: a (b) ===\nSummary: 0/0 checks passed (0 failed)\n'), ('bad json', '{x'), ('other json', '{"foo": 1}'), ('json list', '[1]')):
    chk(f'{n} -> FAIL', V(b, 'h') != [])
print('=== --json form gives the same verdict ===')
def js(text):
    L = text.splitlines(); c = []
    for i, l in enumerate(L):
        if l.startswith('  ['): c.append({'category': l[9:].split('|')[0].strip(), 'name': l.split('|')[1].rsplit('(', 1)[0].strip(), 'passed': l[3:7] == 'PASS', 'duration_ms': 1.0, 'details': L[i + 1].split('-> ')[1], 'warnings': []})
    p = sum(x['passed'] for x in c)
    return json.dumps({'descriptor': {'name': 'MP566'}, 'total_checks': len(c), 'passed_checks': p, 'failed_checks': len(c) - p, 'checks': c, 'extensions': [], 'diagnostics': {}}, indent=2)
chk('json clean', V(js(REAL), 'h') == [], V(js(REAL), 'h'))
chk('json clean behind # lines', V(HEAP % 0 + js(ed(*RT_BAD)), 'h') == [])
chk('json block delta 1.04 -> FAIL', V(js(ed((BLK, 'across block sizes: 1.04e0'))), 'h') != [])
chk('json RT FAIL without heap line -> FAIL', V(js(ed(*RT_BAD)), 'h') != [])
chk('json counts that lie -> FAIL', V(js(REAL).replace('"passed": true', '"passed": false', 1), 'h') != [])

print('=== check --release ===')
FX = os.path.join(HERE, '..', '..', 'fixtures', 'handwritten_ref'); tmp = tempfile.mkdtemp(prefix='gmk_hph_')
def release(name, body, stamp=True):
    p = os.path.join(tmp, name); shutil.copytree(FX, p)
    if body is not None:
        st = subprocess.run([sys.executable, '-I', GMK, 'dsp-stamp', '--root', p], capture_output=True, text=True, encoding='utf-8').stdout if stamp else ''
        os.makedirs(os.path.join(p, 'evidence'), exist_ok=True); open(os.path.join(p, 'evidence', 'hph.txt'), 'w', encoding='utf-8').write((st.replace('=', '=0', 1) if stamp == 'old' else st) + body)
    r = subprocess.run([sys.executable, '-I', GMK, 'check', '--root', p, '--release'], capture_output=True, text=True, encoding='utf-8'); return r.returncode, r.stdout + r.stderr
try:
    rc, o = release('none', None); chk('no hph file: still PASS and says NOT RUN', rc == 0 and 'hph         NOT RUN' in o, o)
    rc, o = release('ok', REAL); chk('good report: PASS', rc == 0, o)
    rc, o = release('blk', ed((BLK, 'across block sizes: 1.04e0'))); chk('block delta 1.04 beside [PASS]: rc 1', rc == 1 and 'evidence/hph.txt' in o, o)
    rc, o = release('old', REAL, 'old'); chk('report of older DSP source: rc 1', rc == 1 and 'evidence/hph.txt' in o, o)
    rc, o = release('nost', REAL, False); chk('report without a source stamp: rc 1', rc == 1 and 'evidence/hph.txt' in o, o)
finally: shutil.rmtree(tmp, ignore_errors=True)

print('=== hph_check.py ===')
C = os.path.join(TOOLS, 'extra', 'hph_check.py'); tmp = tempfile.mkdtemp(prefix='gmk_hphc_')
def fake(body, rc):   # stands in for the hph binary: the runner must judge its text, not its exit code
    f = os.path.join(tmp, 'hph'); open(f, 'w', encoding='utf-8').write(f'#!{sys.executable}\nimport sys\nsys.stdout.write({body!r})\nsys.exit({rc})\n'); os.chmod(f, 0o755); return f
def cli(*a, **env):
    r = subprocess.run([sys.executable, '-I', C, *a], capture_output=True, text=True, encoding='utf-8', cwd=tmp, env={**os.environ, **env}); return r.returncode, r.stdout + r.stderr
try:
    os.makedirs(os.path.join(tmp, 'X.vst3'))
    rc, o = cli('X.vst3', HPH=os.path.join(tmp, 'no_such_hph'), PATH=''); chk('hph not installed: rc 3 NOT RUN', rc == 3 and 'NOT RUN' in o, o)
    if os.name != 'nt':
        rc, o = cli('X.vst3', '--save', 'e/hph.txt', HPH=fake(REAL, 0)); chk('clean plugin: rc 0, evidence saved', rc == 0 and '=> PASS' in o and os.path.isfile(os.path.join(tmp, 'e', 'hph.txt')), o)
        rc, o = cli('X.vst3', HPH=fake(ed((BLK, 'across block sizes: 1.04e0')), 0)); chk('delta 1.04, hph rc 0: rc 1', rc == 1 and '=> FAIL' in o, o)
        rc, o = cli('X.vst3', HPH=fake('', 139)); chk('hph crashed: rc 1', rc == 1 and '139' in o, o)
        rc, o = cli('nope.vst3', HPH=fake(REAL, 0)); chk('no such plugin: rc 2', rc == 2, o)
    if sys.platform.startswith('linux') and shutil.which('gcc'):
        # a program that brackets a call with mallinfo2() the way hph does; the call allocates, or a second thread does
        src = '''#include <malloc.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static void*th(void*a){for(int i=0;i<3;++i){char*p=malloc(50);p[0]=1;free(p);}return 0;}
int main(int c,char**v){int own=!strcmp(v[1],"own");pthread_t t;
 struct mallinfo2 a=mallinfo2(); if(own)th(0); struct mallinfo2 b=mallinfo2();
 a=mallinfo2(); if(!own){pthread_create(&t,0,th,0);pthread_join(t,0);} b=mallinfo2(); th(0); return (int)((a.arena+b.arena)*0);}'''
        import hph_check
        open(os.path.join(tmp, 'p.c'), 'w').write(src); subprocess.run(['gcc', '-O0', '-pthread', '-o', 'p', 'p.c'], cwd=tmp, check=True)
        so = hph_check.build_heap_counter(tmp)
        def heap(a): return subprocess.run([os.path.join(tmp, 'p'), a], capture_output=True, text=True, env={**os.environ, 'LD_PRELOAD': so}).stderr
        o = heap('own'); chk('counter: 3 malloc + 3 free on the process() thread', 'same thread 6, other threads 0' in o, o)
        import re
        o = heap('other'); m = re.search(r'same thread (\d+), other threads (\d+)', o); chk('counter: work of another thread is told apart', bool(m) and int(m.group(2)) >= 6, o)
finally: shutil.rmtree(tmp, ignore_errors=True)
print('\n=> ' + (f'FAIL ({len(fails)}): ' + ', '.join(fails) if fails else 'PASS')); sys.exit(1 if fails else 0)
