#!/usr/bin/env python3
"""hph_check.py — second VST3 check beside pluginval: block size, state after reset, NaN, heap calls in process(). Linux only.
Usage: python3 -I kit/tools/extra/hph_check.py <plugin.vst3> [--root PROJECT] [--save evidence/hph.txt]
hph = github.com/cyrillsemenov/headless-plugin-host (MIT), v0.2.0: unpack hph on PATH, or set HPH=<file>. rc 0 PASS, 1 FAIL, 2 usage, 3 NOT RUN (no hph).
The verdict comes from the numbers (gmk.gate.validators._validate_hph), not from the [PASS] badges or the exit code of hph.
hph compares the heap of ALL threads before and after process(): false alarms from the message thread, and blind to malloc + free in one call.
hph_heap.c (needs gcc) counts the calls per thread; the gate judges `same thread N`. hph compares the LEFT channel only (block size, reset)."""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))

_LAST_HEAP_ERR = ''

def build_heap_counter(folder):
    """hph_heap.c -> hph_heap.so in `folder` (LD_PRELOAD library). False: not Linux, no compiler, or compile failure."""
    global _LAST_HEAP_ERR
    _LAST_HEAP_ERR = ''
    cc = shutil.which('gcc') or shutil.which('cc') or shutil.which('clang')
    if not sys.platform.startswith('linux') or not cc: return False
    try:
        r = subprocess.run([cc, '-O1', '-shared', '-fPIC', '-o', 'hph_heap.so', os.path.join(HERE, 'hph_heap.c'), '-ldl'], cwd=folder, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        _LAST_HEAP_ERR = str(e).strip()[-300:] or type(e).__name__
        print('WARN hph_heap.c did not compile: ' + _LAST_HEAP_ERR, file=sys.stderr)
        return False
    if r.returncode:
        _LAST_HEAP_ERR = (r.stderr.strip() or f'rc={r.returncode}')[-300:]
        print('WARN hph_heap.c did not compile: ' + _LAST_HEAP_ERR, file=sys.stderr)
    return r.returncode == 0

def older_than_source(plugin, root):
    """The newest DSP source file (Gate `dsp_src:` + `lib:`) when it is newer than the plugin, else None."""
    from gmk.core import find_ledger, dsp_stamp, gate_cfg
    dec, err = find_ledger(root, None)
    if err: return None
    try:
        with open(dec, encoding='utf-8') as f: files, _ = dsp_stamp(root, gate_cfg(f.read()))
        built = max((os.lstat(os.path.join(dp, x)).st_mtime for dp, _, fn in os.walk(plugin) for x in fn), default=os.path.getmtime(plugin))
        new = max(files or [], key=lambda f: os.path.getmtime(os.path.join(root, f)), default=None)
        return new if new and os.path.getmtime(os.path.join(root, new)) > built else None
    except OSError:
        return None

def main(a):
    from gmk.core import dsp_stamp_line
    from gmk.gate.validators import _validate_hph, vst3_sha
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'): s.reconfigure(encoding='utf-8', errors='replace')
    opt = {'--root': '.', '--save': None}
    for k in opt:
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a) or not a[i + 1].strip(): print(__doc__, file=sys.stderr); return 2
            opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or a[0].startswith('-'): print(__doc__, file=sys.stderr); return 2
    if not os.path.isdir(opt['--root']): print(f'FAIL no such project: {opt["--root"]}', file=sys.stderr); return 2
    if opt['--save'] and os.path.isdir(opt['--save']): print(f'FAIL --save {opt["--save"]} is a folder', file=sys.stderr); return 2
    from gmk.core import effective_timeout
    try: limit = effective_timeout(300.0)
    except ValueError as e: print(str(e), file=sys.stderr); return 2
    if not os.path.exists(a[0]): print(f'FAIL no such plugin: {a[0]}', file=sys.stderr); return 2
    plugin, name = os.path.abspath(a[0]), os.path.basename(os.path.abspath(a[0]))
    exe = os.path.abspath(os.environ['HPH']) if os.environ.get('HPH') else shutil.which('hph')
    if not exe or not os.path.isfile(exe) or not os.access(exe, os.X_OK):
        print('NOT RUN: no runnable hph (PATH, or HPH=<file>): github.com/cyrillsemenov/headless-plugin-host/releases v0.2.0', file=sys.stderr); return 3
    global _LAST_HEAP_ERR
    errs = []
    with tempfile.TemporaryDirectory(prefix='gmk_hph_') as td:
        env = {**os.environ, 'GMK_HPH_HEAP': os.path.join(td, 'heap.txt')}
        _LAST_HEAP_ERR = ''
        if build_heap_counter(td):
            env['LD_PRELOAD'] = './hph_heap.so'                                           # relative: ld.so splits the list on spaces and colons
        elif _LAST_HEAP_ERR:
            print(f'FAIL hph_heap.c did not compile: {_LAST_HEAP_ERR}', file=sys.stderr)
            return 1
        try:
            r = subprocess.run([exe, 'validate', plugin], cwd=td, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, timeout=limit); rc, out = r.returncode, r.stdout
            if rc not in (0, 1) or not out.strip(): errs.append(f'hph ended with rc {rc}: {" ".join(r.stderr.split())[-300:]}')
        except subprocess.TimeoutExpired: rc, out = -9, ''; errs.append(f'hph did not finish in {limit:g} s')
        except OSError as e: rc, out = 126, ''; errs.append(f'hph did not start: {e}')
        if os.path.isfile(env['GMK_HPH_HEAP']):
            try:
                with open(env['GMK_HPH_HEAP'], encoding='utf-8') as _f: heap = _f.read()
            except OSError as e:
                heap = ''; errs.append(f'cannot read heap log: {e}')
        else:
            heap = ''
    old = older_than_source(plugin, opt['--root'])
    if old: errs.append(f'{name} is older than {old} (file times): build it again')
    body = f'{dsp_stamp_line(opt["--root"])}\n# vst3 {name} sha256 {vst3_sha(plugin)}\n# hph validate {name} (rc {rc})\n# hph compares the left channel only (block size, reset)\n{heap}{out}'
    errs += [e[4:] for e in _validate_hph(body + '=> PASS\n', 'hph')]
    body += ('' if body.endswith('\n') else '\n') + ''.join(f'FAIL {e}\n' for e in errs) + (f'=> FAIL ({len(errs)})\n' if errs else '=> PASS\n')
    print(body, end='')
    if opt['--save']:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(opt['--save'])), exist_ok=True)
            with open(opt['--save'], 'w', encoding='utf-8') as f: f.write(body)
        except OSError as e:
            print(f'FAIL cannot write --save {opt["--save"]}: {e}', file=sys.stderr)
            return 1
    return 1 if errs else 0

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
