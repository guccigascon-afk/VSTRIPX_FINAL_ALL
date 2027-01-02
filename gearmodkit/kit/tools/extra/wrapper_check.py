#!/usr/bin/env python3
"""wrapper_check.py — build the VST3 and compare the plugin with Engine, which is what verify-cpp / audit-4b / os-pick measure (dk bridge products).
Usage: python3 -I kit/tools/extra/wrapper_check.py <dsp folder> [--juce JUCE] [--root PROJECT] [--save evidence/wrapper.txt]
Runs the callback_rt of the kit (stereo and mono; default, both ends and 8 mixed settings of every control): the output must be the same to the last bit;
then Drive, Output, Mix and Bypass of Engine away from their defaults: each must do what its name says (a wrong sign in Block.h);
then the hostile host of daw_torture.py (stop/play, sample rates, modes, automation, NaN).
--juce: default = the one of the last build, else JUCE_DIR / ~/JUCE.
--no-build (for `gmk.py freeze`, no --save): runs the callback_rt that lies beside the built .vst3 again; NOT RUN when a source file is newer than that build. rc 0 PASS, 1 FAIL, 2 usage, 3 NOT RUN (no JUCE or cmake)."""
import glob, os, re, shlex, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]

def main(a):
    from daw_torture import torture
    from gmk.admin import find_juce
    from gmk.core import dsp_stamp_line, read_text
    from gmk.gate.validators import vst3_sha
    from gmk.gate.wrapper_gate import HARNESS, _validate_wrapper, harness_sha
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    cmd = '# cmd: python3 -I ' + ' '.join(shlex.quote(x) for x in [os.path.relpath(os.path.abspath(__file__)).replace('\\', '/'), *a]); opt = {'--juce': None, '--root': '.', '--save': None, '--decisions': None}; t0 = time.time(); again = '--no-build' in a; a = [x for x in a if x != '--no-build']
    for k in opt:
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a): print(__doc__, file=sys.stderr); return 2
            opt[k] = a[i + 1]; del a[i:i + 2]
    if len(a) != 1 or a[0].startswith('-') or again and opt['--save']: print(__doc__, file=sys.stderr); return 2
    dsp, root = os.path.abspath(a[0]), opt['--root']; build = os.path.join(dsp, 'build', 'plugin'); cache = os.path.join(build, 'CMakeCache.txt')
    if not os.path.isfile(os.path.join(dsp, 'CMakeLists.txt')): print(f'FAIL no CMakeLists.txt in {a[0]}', file=sys.stderr); return 2
    if not os.path.isdir(root): print(f'FAIL no such project: {root}', file=sys.stderr); return 2
    from gmk.core import effective_timeout
    try: limit = effective_timeout(3600.0)
    except ValueError as e: print(str(e), file=sys.stderr); return 2
    for h in HARNESS:
        p = os.path.join(dsp, 'tests', os.path.basename(h))
        if not os.path.isfile(p) or read_text(p) != read_text(h): print(f'FAIL {p} is not the one of this kit: cp {shlex.quote(h)} {shlex.quote(p)}\n=> FAIL'); return 1
    last = re.search(r'^VDL_JUCE_DIR:\w+=(.+)$', read_text(cache), re.M) if os.path.isfile(cache) else None
    juce = opt['--juce'] or (last.group(1).strip() if last else None) or find_juce(root); cmake = shutil.which('cmake')
    if not again and (not juce or not os.path.isdir(os.path.join(juce, 'modules', 'juce_core')) or not cmake):
        print(f'NOT RUN: {"no JUCE source tree (--juce)" if cmake else "no cmake on PATH"}; `gmk.py doctor` prints what to install', file=sys.stderr); return 3
    run = lambda *c, **k: subprocess.run(c, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=limit, **k)
    try:
        for c in () if again else ([cmake, '-S', dsp, '-B', build, '-DVDL_BUILD_PLUGIN=ON', f'-DVDL_JUCE_DIR={os.path.abspath(juce)}', '-DCMAKE_BUILD_TYPE=Release'], [cmake, '--build', build, '--config', 'Release', '--parallel', str(os.cpu_count() or 2)]):
            r = run(*c)
            if r.returncode: print((r.stdout + r.stderr)[-3000:] + f'\nFAIL {" ".join(c[:3])} ended with rc {r.returncode}\n=> FAIL'); return 1
        exe = [p for p in (os.path.join(build, d, 'callback_rt' + x) for d in ('Release', '') for x in ('.exe', '')) if os.path.isfile(p)]
        vst = sorted(glob.glob(os.path.join(glob.escape(build), '*_artefacts', '**', '*.vst3'), recursive=True)); vst = [v for v in vst if '.vst3' not in os.path.dirname(v)]
        if again:
            src = [os.path.join(dsp, 'CMakeLists.txt'), *(os.path.join(dsp, 'tests', os.path.basename(h)) for h in HARNESS), *glob.glob(os.path.join(glob.escape(dsp), 'source', '**', '*.*'), recursive=True)]
            if not exe or len(vst) != 1: print(f'NOT RUN: {len(exe)} callback_rt and {len(vst)} .vst3 in {build}', file=sys.stderr); return 3
            if max(map(os.path.getmtime, src)) > os.path.getmtime(exe[0]): print('NOT RUN: a source file is newer than the build', file=sys.stderr); return 3
        if not exe or len(vst) != 1: print(f'FAIL the build left {len(exe)} callback_rt and {len(vst)} .vst3 in {build}, expected 1 and 1 (old builds: delete them)\n=> FAIL'); return 1
        r = run(exe[0], cwd=build)
    except subprocess.TimeoutExpired as e: print(f'FAIL {os.path.basename(str(e.cmd[0]))} did not finish in {limit:g} s\n=> FAIL'); return 1
    except OSError as e: print(f'FAIL could not run command: {e}\n=> FAIL'); return 1
    clean, said = torture(dsp)
    body = f'{cmd}\n{dsp_stamp_line(root, opt["--decisions"])}\n# vst3 {os.path.basename(vst[0])} sha256 {vst3_sha(vst[0])}\n# callback_rt sha256 {harness_sha()}\n{(r.stdout + r.stderr).strip()}\n# callback_rt (rc {r.returncode})\n{said}\n# took {time.time() - t0:.0f} s\n'
    errs = _validate_wrapper(body + '=> PASS\n', 'callback_rt')
    if not clean and not errs: errs = ['daw_torture failed']
    body += '=> FAIL\n' if errs else '=> PASS\n'
    print(body, end='')
    if opt['--save']:
        os.makedirs(os.path.dirname(os.path.abspath(opt['--save'])), exist_ok=True)
        with open(opt['--save'], 'w', encoding='utf-8') as f: f.write(body)
    return 1 if errs else 0

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
