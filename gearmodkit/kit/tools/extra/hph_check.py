#!/usr/bin/env python3
"""hph_check.py — second VST3 check beside pluginval: block size, state after reset, NaN, heap calls in process().
Usage: python3 -I kit/tools/extra/hph_check.py <plugin.vst3> [--root PROJECT] [--save evidence/hph.txt]
hph = github.com/cyrillsemenov/headless-plugin-host (MIT), v0.2.0: unpack hph on PATH, or set HPH=<file>. rc 0 PASS, 1 FAIL, 2 usage, 3 NOT RUN (no hph).
The verdict comes from the numbers (gmk.gate.validators._validate_hph), not from the [PASS] badges or the exit code of hph.
Linux: hph compares the heap of ALL threads before and after process(): false alarms from the message thread, and blind to malloc + free in one call.
hph_heap.c (needs gcc) counts the calls per thread; the gate judges `same thread N`."""
import os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))

def build_heap_counter(folder):
    """-> path of the LD_PRELOAD library, or None (not Linux, no compiler)."""
    cc = shutil.which('gcc') or shutil.which('cc') or shutil.which('clang')
    if not sys.platform.startswith('linux') or not cc: return None
    so = os.path.join(folder, 'hph_heap.so')
    r = subprocess.run([cc, '-O1', '-shared', '-fPIC', '-o', so, os.path.join(HERE, 'hph_heap.c'), '-ldl'], capture_output=True, text=True)
    if r.returncode: print('WARN hph_heap.c did not compile: ' + r.stderr.strip()[-300:], file=sys.stderr)
    return so if r.returncode == 0 else None

def main(a):
    from gmk.core import dsp_stamp_line
    from gmk.gate.validators import _validate_hph
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    opt = {'--root': '.', '--save': None}
    for k in opt:
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a): print(__doc__, file=sys.stderr); return 2
            opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or a[0].startswith('-'): print(__doc__, file=sys.stderr); return 2
    if not os.path.exists(a[0]): print(f'FAIL no such plugin: {a[0]}', file=sys.stderr); return 2
    exe = os.environ.get('HPH') or shutil.which('hph')
    if not exe or not os.path.isfile(exe):
        print('NOT RUN: hph not found (PATH, or HPH=<file>): github.com/cyrillsemenov/headless-plugin-host/releases v0.2.0', file=sys.stderr); return 3
    with tempfile.TemporaryDirectory(prefix='gmk_hph_') as td:
        so = build_heap_counter(td); env = {**os.environ, **({'LD_PRELOAD': so} if so else {})}
        try: r = subprocess.run([exe, 'validate', a[0]], capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, timeout=300)
        except subprocess.TimeoutExpired: print('=> FAIL (1)\nFAIL hph did not finish in 300 s'); return 1
    heap = ''.join(l + '\n' for l in r.stderr.splitlines() if re.match(r'# (heap|process\(\)) calls', l))
    if not heap: heap = '# heap calls per thread: NOT COUNTED (needs Linux and gcc); hph itself misses a malloc and free inside one process() call\n'
    body = f'{dsp_stamp_line(opt["--root"])}\n# hph validate {os.path.basename(a[0].rstrip("/"))} (rc {r.returncode})\n{heap}{r.stdout}'
    errs = _validate_hph(body, 'hph')
    if r.returncode not in (0, 1): errs.append(f'hph ended with rc {r.returncode}: {r.stderr.strip()[-200:]}')
    body += ''.join(f'FAIL {e}\n' for e in errs) + (f'=> FAIL ({len(errs)})\n' if errs else '=> PASS\n')
    print(body, end='')
    if opt['--save']:
        os.makedirs(os.path.dirname(os.path.abspath(opt['--save'])), exist_ok=True)
        with open(opt['--save'], 'w', encoding='utf-8') as f: f.write(body)
    return 1 if errs else 0

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
