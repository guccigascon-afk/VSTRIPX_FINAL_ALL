#!/usr/bin/env python3
"""hph (headless-plugin-host) 0.2.0 evidence: the gate reads the numbers, not the [PASS] badges.
Why: in hph 0.2.0 `Variable Block-Size Invariance` and the reset check print [PASS] at any difference (crates/hph-validate/src/checks/rt_and_invariance.rs:49-60,
params_and_state.rs:223-228: a warning only); a plugin that kept old state came out as [PASS] beside `Max delta across block sizes: 1.04e0`.
Its heap count is the opposite: Linux mallinfo2 covers every thread, so the message thread of JUCE makes a clean plugin FAIL in some runs.
tools/extra/hph_check.py counts per thread (hph_heap.c) and writes `# heap calls inside process(): same thread N, other threads M`.
Usage: test_hph_validator.py [path/to/gmk.py]"""
import re, os, shutil, subprocess, sys, tempfile, time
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
def ev(report=REAL, heap=HEAP % 0, rc=0, end='=> PASS\n'): return f'# vst3 MP566.vst3 sha256 {"0" * 16}\n# hph validate MP566.vst3 (rc {rc})\n{heap}{report}{end}'      # the file hph_check.py writes
BLK, RST = 'across block sizes: 0.00e0', 'sample delta: 0.00e0'

print('=== numbers beat badges ===')
chk('real clean report', V(ev(), 'h') == [], V(ev(), 'h'))
for d, bad in (('1.04e0', 1), ('1.10e-4', 1), ('9.90e-5', 0), ('NaN', 1), ('inf', 1), ('-1.0e0', 1)):
    chk(f'block-size delta {d} beside [PASS] -> {"FAIL" if bad else "ok"}', any('block-size' in e for e in V(ev(ed((BLK, f'across block sizes: {d}'))), 'h')) == bool(bad))
for d, bad in (('4.80e-1', 1), ('1.10e-5', 1), ('9.90e-6', 0), ('NaN', 1)):
    chk(f'post-reset delta {d} beside [PASS] -> {"FAIL" if bad else "ok"}', any('post-reset' in e for e in V(ev(ed((RST, f'sample delta: {d}'))), 'h')) == bool(bad))
for k in ('NaNs', 'Infs', 'Subnormals'): chk(f'[PASS] with {k}: 3 -> FAIL', any('3' in e for e in V(ev(ed((f'{k}: 0', f'{k}: 3'))), 'h')))
for k in ('Max delta across block sizes', 'State bytes: 356, post-reset', 'NaNs: 0', 'RT allocs: 0'):
    chk(f'number line `{k}` missing -> FAIL', any('missing' in e for e in V(ev(''.join(l + '\n' for l in REAL.splitlines() if k not in l)), 'h')) or any('match' in e for e in V(ev(''.join(l + '\n' for l in REAL.splitlines() if k not in l)), 'h')))
    chk(f'number line `{k}` reworded -> FAIL', any('missing' in e for e in V(ev(REAL.replace(k, 'x')), 'h')))
print('=== heap calls ===')
chk('hph says 1 malloc 1 free, process() thread clean -> ok', V(ev(ed(*RT_BAD), rc=1), 'h') == [], V(ev(ed(*RT_BAD), rc=1), 'h'))
chk('process() thread allocates while hph says 9/9 -> FAIL', any('heap' in e for e in V(ev(heap=HEAP % 2), 'h')))
chk('two heap lines, one bad -> FAIL', V(ev(heap=HEAP % 0 + HEAP % 2), 'h') != [])
chk('heap calls not counted -> FAIL', any('heap' in e for e in V(ev(heap=''), 'h')))
chk('thread violation is never excused', V(ev(ed(('thread violations: 0', 'thread violations: 1'))), 'h') != [])
chk('another [FAIL] is never excused', any('Ports' in e for e in V(ev(ed(('[PASS] Ports', '[FAIL] Ports'), ('9/9 checks passed (0 failed)', '8/9 checks passed (1 failed)')), rc=1), 'h')))
chk('RT FAIL and a second failure hidden in the summary -> FAIL', V(ev(ed(RT_BAD[0], RT_BAD[1], ('9/9 checks passed (0 failed)', '7/9 checks passed (2 failed)')), rc=1), 'h') != [])
print('=== the runner said FAIL, or the report is not whole ===')
chk('hph crashed after a complete report (rc -6) -> FAIL', any('-6' in e for e in V(ev(rc=-6), 'h')))
chk('FAIL line of hph_check.py is read back -> FAIL', V(ev(end='FAIL older than the DSP source\n=> PASS\n'), 'h') != [])
chk('=> FAIL -> FAIL', V(ev(end='=> FAIL (1)\n'), 'h') != [])
chk('no verdict at the end (cut file) -> FAIL', V(ev(end=''), 'h') != [])
chk('raw hph output, not made by hph_check.py -> FAIL', V(REAL, 'h') != [])
two = ''.join(l + '\n' for i, l in enumerate(REAL.splitlines()) if i not in (3, 4, 5, 6)).replace('9/9', '7/7')
chk('two rows and the summary edited away -> FAIL', any('9' in e for e in V(ev(two), 'h')), V(ev(two), 'h'))
chk('second report behind the first -> FAIL', V(ev(REAL + ed((BLK, 'across block sizes: 9.0e0'))), 'h') != [])
for n, b in (('empty', ''), ('hello', 'hello\n'), ('no summary', REAL.split('\nSummary')[0]), ('0 checks', '=== Validation Report: a (b) ===\nSummary: 0/0 checks passed (0 failed)\n'), ('json', '{"total_checks": 9}')):
    chk(f'{n} -> FAIL', V(ev(b), 'h') != [] and V(b, 'h') != [])

print('=== check --release ===')
FX = os.path.join(HERE, '..', '..', 'fixtures', 'handwritten_ref'); tmp = tempfile.mkdtemp(prefix='gmk_hph_')
def gate(p): r = subprocess.run([sys.executable, '-I', GMK, 'check', '--root', p, '--release'], capture_output=True, text=True, encoding='utf-8'); return r.returncode, r.stdout + r.stderr
def release(name, body, stamp=True, fn='evidence/hph.txt', plugin=None, at='build/MP566.vst3', old=None):
    p = os.path.join(tmp, name); shutil.copytree(FX, p)
    for d, t in ((at, plugin), ('old/MP566.vst3', old)):
        if t is not None:
            os.makedirs(os.path.join(p, d))
            with open(os.path.join(p, d, 'x.so'), 'w') as _f: _f.write(t)
    if body is not None:
        st = subprocess.run([sys.executable, '-I', GMK, 'dsp-stamp', '--root', p], capture_output=True, text=True, encoding='utf-8').stdout if stamp else ''
        f = os.path.join(p, *fn.split('/')); os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, 'w', encoding='utf-8') as _f: _f.write((st.replace('=', '=0', 1) if stamp == 'old' else st) + body)
    return gate(p)
try:
    from gmk.gate.validators import vst3_sha
    rc, o = release('none', None); chk('no hph file: still PASS and says NOT RUN', rc == 0 and 'hph         NOT RUN' in o, o)
    rc, o = release('ok', ev()); chk('good report: PASS', rc == 0 and 'NOT RUN' not in ''.join(l for l in o.splitlines() if l.startswith('hph')), o)
    bad = ev(ed((BLK, 'across block sizes: 1.04e0')))
    for fn in ('evidence/hph.txt', 'evidence/HPH_run2.TXT', 'evidence/sub/hph.log', 'evidence/hph.json', 'evidence/MP566_hph.txt', 'evidence/hph/mp566.log', 'evidence/hph_run.md'):
        rc, o = release('b' + fn.replace('/', '_'), bad, fn=fn); chk(f'block delta 1.04 in {fn}: rc 1', rc == 1 and fn in o, o)
    rc, o = release('notes', '# notes\nhph is optional\n', False, fn='evidence/hph_notes.md'); chk('notes about hph are not a report: rc 0', rc == 0, o)
    if os.name != 'nt':
        rc, o = release('loop', None); p = os.path.join(tmp, 'loop'); os.symlink('.', os.path.join(p, 'loop')); t = time.time(); rc, o = gate(p)
        chk('a folder link to itself: rc 0, no endless scan', rc == 0 and time.time() - t < 10, o)
    rc, o = release('sup', bad, fn='evidence/superseded/hph.txt'); chk('superseded/ is not read', rc == 0, o)
    # a failing report of the very plugin that ships is not replaced by anything, wherever it lies
    VS = lambda p: f'# vst3 MP566.vst3 sha256 {vst3_sha(p)}\n'; pvf = lambda v: v + 'Strictness level: 10\nStarted validating: MP566.vst3\n!!! Test 1 failed\nFAILED\n'
    q = os.path.join(tmp, 'q', 'MP566.vst3'); os.makedirs(q)
    with open(os.path.join(q, 'x.so'), 'w') as _f: _f.write('ships')
    own, oth = VS(q), '# vst3 MP566.vst3 sha256 0123456789abcdef\n'
    for fn, mk in (('hph.txt', lambda v: v + bad), ('pluginval.txt', pvf), ('wrapper.txt', lambda v: '# callback_rt (rc 1)\n' + v + 'FAIL the plugin is not the engine\n=> FAIL\n')):
        rc, o = release('sh_' + fn, mk(own), fn='evidence/superseded/' + fn, plugin='ships'); chk(f'superseded/{fn} FAILs on the plugin that ships: rc 1, named', rc == 1 and f'superseded/{fn}' in o and 'that ships' in o, o)
        rc, o = release('so_' + fn, mk(oth), fn='evidence/superseded/' + fn, plugin='ships'); chk(f'superseded/{fn} of an older build: not read', 'superseded/' + fn not in o, o)
    for i, (n, fn, t) in enumerate((('hph under another name', 'MP566_val.txt', own + bad), ('pluginval under another name', 'run7.out', pvf(own)), ('the bundle was renamed', 'hph.txt', own.replace('MP566', 'Amp') + bad))):
        rc, o = release(f'ren{i}', t, fn='evidence/superseded/' + fn, plugin='ships'); chk(f'{n}: still found, rc 1', rc == 1 and 'superseded/' + fn in o and 'that ships' in o, o)
    PVOK = own + 'Started validating: MP566.vst3\nStrictness level: 10\n12 tests, 0 FAILED\nSUCCESS\n'
    for i, (n, fn, t) in enumerate((('a cut report', 'hph_cut.txt', (own + ev()).split('  [PASS] Extended')[0]), ('heap calls not counted (macOS)', 'hph_mac.txt', (own + ev()).replace(HEAP % 0, '')), ('`0 FAILED` of a SUCCESS', 'pluginval.txt', PVOK),
            ('wrapper report of an older kit', 'wrapper_old.txt', own + '# callback_rt sha256 00000000\n# callback_rt (rc 0)\nPLUGIN = ENGINE to the last bit\n=> PASS\n'))):
        rc, o = release(f'hon{i}', t, fn='evidence/superseded/' + fn, plugin='ships'); chk(f'{n} put away: measured no failure, not blocked', 'superseded/' not in o, o)
    # what hph_check.py itself writes after a run that went wrong (its FAIL lines and `=> FAIL (n)` with it), put away beside a clean rerun
    def tool(rc_, heap, out, *e):
        b = own + f'# hph validate MP566.vst3 (rc {rc_})\n# hph compares the left channel only (block size, reset)\n{heap}{out}'; b += '' if b.endswith('\n') else '\n'
        er = list(e) + [x[4:] for x in V(b + '=> PASS\n', 'hph')]; return b + ''.join(f'FAIL {x}\n' for x in er) + f'=> FAIL ({len(er)})\n'
    for i, (n, t) in enumerate((('heap calls not counted', tool(0, '', REAL)), ('... and hph saw 1 malloc of another thread', tool(1, '', ed(*RT_BAD))), ('timed out', tool(-9, '', '', 'hph did not finish in 30 s')), ('cut output', tool(0, HEAP % 0, REAL.split('  [PASS] Extended')[0])),
            ('hph not started', tool(126, '', '', 'hph did not start: x')), ('older than the source', tool(0, HEAP % 0, REAL, 'MP 566.vst3 is older than dsp/x.h (file times): build it again')), ('no GLIBC', tool(1, '', '', 'hph ended with rc 1: GLIBC_2.39 not found')), ('no library', tool(127, '', '', 'hph ended with rc 127: x')),
            ('killed', tool(-9, '', '', 'hph ended with rc -9: ')), ('terminated', tool(-15, HEAP % 0, '', 'hph ended with rc -15: ')), ('empty output', tool(0, '', '', 'hph ended with rc 0: ')),
            ('cut inside a number', tool(0, HEAP % 0, re.sub(r'(?s)(across block sizes: ).*', r'\g<1>9.0e-', REAL))),
            ('cut inside a number (0.00e)', tool(0, HEAP % 0, re.sub(r'(?s)(across block sizes: ).*', r'\g<1>0.00e', REAL))),
            ('cut inside a number (1.)', tool(0, HEAP % 0, re.sub(r'(?s)(across block sizes: ).*', r'\g<1>1.', REAL))))):
        rc, o = release(f'real{i}', t, fn='evidence/superseded/hph_first.txt', plugin='ships'); chk(f'{n}, as hph_check.py writes it: not blocked', 'superseded/' not in o, o)
    for i, (n, t) in enumerate((('block delta 1.04', tool(0, HEAP % 0, ed((BLK, 'across block sizes: 1.04e0')))), ('... in a cut report', tool(0, HEAP % 0, ed((BLK, 'across block sizes: 1.04e0')).split('  [PASS] Extended')[0])),
            ('block delta 1.04 on last line', own + '# hph validate MP566.vst3 (rc 0)\n# hph compares the left channel only (block size, reset)\n' + HEAP % 0 + ed((BLK, 'across block sizes: 1.04e0')).split('  [PASS] Numerical')[0]),
            ('block delta 1.04 (no exp)', own + '# hph validate MP566.vst3 (rc 0)\n# hph compares the left channel only (block size, reset)\n' + HEAP % 0 + re.sub(r'(?s)(across block sizes: ).*', r'\g<1>1.04', REAL)),
            ('block delta 2 (int)', own + '# hph validate MP566.vst3 (rc 0)\n# hph compares the left channel only (block size, reset)\n' + HEAP % 0 + re.sub(r'(?s)(across block sizes: ).*', r'\g<1>2', REAL)),
            ('post-reset delta 1.5 (no exp)', own + '# hph validate MP566.vst3 (rc 0)\n# hph compares the left channel only (block size, reset)\n' + HEAP % 0 + re.sub(r'(?s)(sample delta: ).*', r'\g<1>1.5', REAL)),
            ('block delta 1.04 on last line, rc -15', own + '# hph validate MP566.vst3 (rc -15)\n# hph compares the left channel only (block size, reset)\n' + HEAP % 0 + ed((BLK, 'across block sizes: 1.04e0')).split('  [PASS] Numerical')[0]),
            ('NaNs 3 on last line', own + '# hph validate MP566.vst3 (rc 0)\n# hph compares the left channel only (block size, reset)\n' + HEAP % 0 + ed(('NaNs: 0', 'NaNs: 3')).split('         WARN: Extended post-overload')[0]),
            ('crash', tool(-11, '', '', 'hph ended with rc -11: x')),
            ('crash without compares line', own + '# hph validate MP566.vst3 (rc -11)\nFAIL hph ended with rc -11: segfault\n=> FAIL (1)\n'),
            ('2 heap calls', tool(0, HEAP % 2, REAL)), ('pluginval FAILED behind a passing hph', own + ev() + pvf('')), ('pluginval FAILED before a passing hph', own + pvf('') + ev()), ('wrapper crash behind a passing hph', own + ev() + '# callback_rt (rc -11)\n=> FAIL\n'), ('wrapper `missing` behind a passing hph', own + ev() + 'FAIL parameter "Drive" missing\n=> FAIL\n'), ('wrapper FAIL behind a passing hph', own + ev() + 'FAIL the plugin is not the engine: gain +0.5 dB\n=> FAIL\n'),
            ('pluginval FAILED behind unclosed hph rc 1', own + '# hph validate MP566.vst3 (rc 1)\nhph: GLIBC_2.39 not found\n' + pvf('')),
            ('pluginval FAILED behind cut hph rc 0', (own + ev()).split('  [PASS] Extended')[0] + '\n' + pvf('')),
            ('wrapper crash behind unclosed hph rc 1', own + '# hph validate MP566.vst3 (rc 1)\nhph: GLIBC_2.39 not found\n# callback_rt (rc -11)\n=> FAIL\n'),
            *((f'block delta {d}', tool(0, HEAP % 0, ed((BLK, f'across block sizes: {d}')))) for d in ('-inf', '+inf', '-nan', 'NaN', 'inf')),
            ('post-reset delta -inf', tool(0, HEAP % 0, ed((RST, 'sample delta: -inf')))))):
        rc, o = release(f'meas{i}', t, fn='evidence/superseded/hph_first.txt', plugin='ships'); chk(f'{n}: a measured failure, rc 1', rc == 1 and 'superseded/hph_first.txt' in o and 'that ships' in o, o)
    rc, o = release('sg', own + ev(), fn='evidence/superseded/hph.txt', plugin='ships'); chk('a passing report in superseded/ is no trouble', 'superseded/' not in o, o)
    # os-pick: B5b (v4 hardening) blocks a failing run on the locked netlist put away in superseded/ unless validly ACCEPTed
    from gmk.core import sha as _s; sh = _s(os.path.join(FX, 'netlist', 'REF.net'), 8)
    osp = lambda s: f'# gmk 1 os-pick | netlist netlist/a.net sha256 {s}\n  8x: worst NMR 4.2 dB | over\n=> os-pick: no tested OS reaches the limit (closest: --os 8, +4.2 dB)\n'
    rc, o = release('os1', osp(sh), False, fn='evidence/superseded/os_pick_hot.txt'); chk('a put away os-pick FAIL on the locked netlist: rc 1, blocked (B5b)', rc == 1 and 'FAIL evidence/superseded/os_pick_hot.txt' in o, o)
    rc, o = release('os2', osp('deadbeef'), False, fn='evidence/superseded/os_pick_hot.txt'); chk('... of an older netlist: silent', rc == 0 and 'superseded/' not in o, o)
    rc, o = release('old', ev(), 'old'); chk('report of older DSP source: rc 1', rc == 1 and 'evidence/hph.txt' in o, o)
    rc, o = release('nost', ev(), False); chk('report without a source stamp: rc 1', rc == 1 and 'evidence/hph.txt' in o, o)
    rc, o = release('crash', ev(rc=-6, end='FAIL hph ended with rc -6: \n=> FAIL (1)\n')); chk('hph crashed: rc 1', rc == 1 and 'evidence/hph.txt' in o, o)
    rc, o = release('other', ev(), plugin='another build'); chk('the plugin on disk is not the one tested: rc 1', rc == 1 and 'MP566.vst3' in o, o)
    d = os.path.join(tmp, 'MP566.vst3'); os.makedirs(d)
    with open(os.path.join(d, 'x.so'), 'w') as _f: _f.write('this build')
    rc, o = release('same', ev().replace('0' * 16, vst3_sha(d)), plugin='this build'); chk('the plugin on disk is the one tested: rc 0', rc == 0, o)
    good = ev().replace('0' * 16, vst3_sha(d))
    rc, o = release('ren', good, plugin='changed', at='build/MP566v2.vst3'); chk('only a plugin of another name on disk: rc 1', rc == 1 and 'MP566v2.vst3' in o, o)
    rc, o = release('two', good, plugin='changed', old='this build'); chk('an old good copy does not cover the changed plugin: rc 1', rc == 1 and 'build/MP566.vst3' in o, o)
    a = vst3_sha(d); os.rename(os.path.join(d, 'x.so'), os.path.join(d, 'y.so')); chk('file names are part of the plugin hash', vst3_sha(d) != a)
    if os.name != 'nt': os.symlink('nowhere', os.path.join(d, 'dead')); chk('a dead link inside the .vst3 is hashed, not a traceback', vst3_sha(d) != a)
finally: shutil.rmtree(tmp, ignore_errors=True)

print('=== hph_check.py ===')
C = os.path.join(TOOLS, 'extra', 'hph_check.py'); tmp = tempfile.mkdtemp(prefix='gmk hphc ')      # a space: ld.so splits LD_PRELOAD on spaces
def cli(*a, **env):
    r = subprocess.run([sys.executable, '-I', C, *a], capture_output=True, text=True, encoding='utf-8', cwd=tmp, env={**os.environ, 'TMPDIR': tmp, **env}); return r.returncode, r.stdout + r.stderr
# stands in for hph: prints the report in $BODY and brackets a call with mallinfo2() the way hph does; $MODE says what happens inside
FAKE = r"""#define _GNU_SOURCE
#include <errno.h>
#include <malloc.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static char*m; static int is(const char*s){return !strcmp(m,s);}
static void*work(void*a){void*volatile p=0;
 if(is("calloc"))p=calloc(3,9); else if(is("realloc"))p=realloc(p,9); else if(is("memalign"))p=memalign(64,64); else if(is("aligned"))p=aligned_alloc(64,64);
 else if(is("posix")){void*q=0;if(!posix_memalign(&q,64,64))p=q;} else if(is("valloc"))p=valloc(64); else if(is("pvalloc"))p=pvalloc(64); else p=malloc(50);
 *(volatile char*)p=1; free(p); return a;}
static volatile int go,done; static void*late(void*a){while(!go);work(0);done=1;return a;}
int main(void){m=getenv("MODE"); if(!m)m="clean"; FILE*f=fopen(getenv("BODY"),"r"); int c; while((c=getc(f))!=EOF)putchar(c); fclose(f); fflush(stdout);
 struct mallinfo2 a={0},b={0}; int own=strcmp(m,"clean")&&strcmp(m,"thread")&&strcmp(m,"nocount")&&strcmp(m,"crash")&&strcmp(m,"hang")&&strcmp(m,"einval"); pthread_t t;
 if(is("nocount"))return 0;
 if(is("thread"))pthread_create(&t,0,late,0);
 a=mallinfo2(); if(own)work(0); if(is("thread")){go=1;while(!done);} if(is("einval")){void*q;if(posix_memalign(&q,3,8)!=EINVAL)return 1;} b=mallinfo2(); work(0);
 fprintf(stderr,"bye"); if(is("hang"))sleep(60); if(is("crash"))abort(); return (int)((a.arena+b.arena)*0);}"""
try:
    os.makedirs(os.path.join(tmp, 'X.vst3'))
    with open(os.path.join(tmp, 'X.vst3', 'x.so'), 'w') as _f: _f.write('x')
    body = os.path.join(tmp, 'body.txt')
    with open(body, 'w', encoding='utf-8') as _f: _f.write(REAL)
    rc, o = cli('X.vst3', HPH=os.path.join(tmp, 'no_such_hph'), PATH=''); chk('hph not installed: rc 3 NOT RUN', rc == 3 and 'NOT RUN' in o, o)
    if sys.platform.startswith('linux') and shutil.which('gcc'):
        with open(os.path.join(tmp, 'p.c'), 'w') as _f: _f.write(FAKE)
        subprocess.run(['gcc', '-O0', '-w', '-pthread', '-o', 'hph', 'p.c'], cwd=tmp, check=True); H = {'HPH': './hph', 'BODY': body}
        saved = os.path.join(tmp, 'e', 'hph.txt')
        rc, o = cli('X.vst3', '--save', 'e/hph.txt', **H)
        with open(saved, encoding='utf-8') as _f: _saved_t = _f.read()
        chk('clean plugin: rc 0, evidence saved and accepted', rc == 0 and '=> PASS' in o and V(_saved_t, 'h') == [], o)
        chk('clean plugin: no heap call on the process() thread', 'same thread 0, other threads 0' in o, o)
        chk('the report says what hph leaves out', 'left channel only' in o, o)
        rc, o = cli('X.vst3', '--root', 'nowhere', **H); chk('no such project: rc 2', rc == 2, o)
        rc, o = cli('X.vst3', '--save', '.', **H); chk('--save to a folder: rc 2', rc == 2 and 'Traceback' not in o, o)
        rc, o = cli('X.vst3', GMK_TIMEOUT='abc', **H); chk('GMK_TIMEOUT is not a number: rc 2', rc == 2 and 'Traceback' not in o, o)
        rc, o = cli('nope.vst3', **H); chk('no such plugin: rc 2', rc == 2, o)
        rc, o = cli('X.vst3', '--sav', 'x', **H); chk('unknown option: rc 2', rc == 2, o)
        for mode in ('malloc', 'calloc', 'realloc', 'memalign', 'aligned', 'posix', 'valloc', 'pvalloc'):
            rc, o = cli('X.vst3', MODE=mode, **H); chk(f'{mode} + free inside process(), report says 9/9: rc 1', rc == 1 and 'same thread 2, other threads 0' in o, o)
        rc, o = cli('X.vst3', MODE='thread', **H); chk('work of another thread is told apart: rc 0', rc == 0 and 'same thread 0' in o and 'other threads 0' not in o, o)
        rc, o = cli('X.vst3', MODE='einval', **H); chk('posix_memalign still refuses a bad alignment', '(rc 0)' in o, o)
        rc, o = cli('X.vst3', MODE='nocount', **H); chk('nothing counted: rc 1', rc == 1 and 'heap' in o, o)
        rc, o = cli('X.vst3', '--save', 'e/hph.txt', MODE='crash', **H)
        with open(saved, encoding='utf-8') as _f: _saved_t = _f.read()
        chk('hph crashed after a complete report: rc 1, evidence says so', rc == 1 and 'rc -6' in o and V(_saved_t, 'h') != [], o)
        cli('X.vst3', '--save', 'e/hph.txt', **H); rc, o = cli('X.vst3', '--save', 'e/hph.txt', MODE='hang', GMK_TIMEOUT='1', **H)
        with open(saved, encoding='utf-8') as _f: _saved_t = _f.read()
        chk('hph hangs: rc 1, the older PASS file is replaced', rc == 1 and 'did not finish' in o and V(_saved_t, 'h') != [], o)
        with open(body, 'w', encoding='utf-8') as _f: _f.write(ed((BLK, 'across block sizes: 1.04e0')))
        rc, o = cli('X.vst3', **H); chk('delta 1.04, hph rc 0: rc 1', rc == 1 and '=> FAIL' in o, o)
        with open(body, 'w', encoding='utf-8') as _f: _f.write(REAL)
        os.chmod(os.path.join(tmp, 'hph'), 0o644); rc, o = cli('X.vst3', **H); chk('hph not executable: rc 3', rc == 3 and 'Traceback' not in o, o); os.chmod(os.path.join(tmp, 'hph'), 0o755)
        p = os.path.join(tmp, 'proj'); shutil.copytree(FX, p); os.utime(os.path.join(tmp, 'X.vst3', 'x.so'), (1e9, 1e9))
        rc, o = cli('X.vst3', '--root', p, **H); chk('VST3 older than the DSP source: rc 1', rc == 1 and 'older' in o, o)
    if os.name != 'nt':
        f = os.path.join(tmp, 'h3')
        with open(f, 'w') as _f: _f.write('not a program')
        os.chmod(f, 0o755); rc, o = cli('X.vst3', '--save', 'e/h3.txt', HPH=f)
        with open(os.path.join(tmp, 'e', 'h3.txt'), encoding='utf-8') as _f: _h3_t = _f.read()
        chk('HPH is not a program: rc 1, evidence says so', rc == 1 and 'Traceback' not in o and '=> FAIL' in _h3_t, o)
        f = os.path.join(tmp, 'h2')
        with open(f, 'w') as _f: _f.write('#!/bin/sh\necho "GLIBC_2.39 not found" >&2; exit 1\n')
        os.chmod(f, 0o755)
        rc, o = cli('X.vst3', HPH=f); chk('hph cannot start: rc 1 and its own words are shown', rc == 1 and 'GLIBC_2.39' in o, o)
finally: shutil.rmtree(tmp, ignore_errors=True)
print('\n=> ' + (f'FAIL ({len(fails)}): ' + ', '.join(fails) if fails else 'PASS')); sys.exit(1 if fails else 0)
