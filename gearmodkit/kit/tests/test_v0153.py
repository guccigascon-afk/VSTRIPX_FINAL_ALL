#!/usr/bin/env python3
"""0.15.3 regressions from the V-STRIP X beta (vstripx CASE_STUDY). One check per kit bug; each was red on 0.15.2.
F1 ear --thd: orders above fs/2 are not fitted (15 kHz @48k clean pair = no SỬA); a non-harmonic spur (alias) IS caught.
Usage: python3 -I kit/tests/test_v0153.py <path/to/gmk.py>"""
import os, shutil, subprocess, sys, tempfile
import numpy as np
from scipy.io import wavfile
GMK = os.path.abspath(sys.argv[1]); td = tempfile.mkdtemp(prefix='gmk_0153_'); fails = []
def chk(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok: fails.append(name + ('\n' + info[-600:] if info else ''))
def gmk(*a, cwd=None):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, *a], cwd=cwd or td, capture_output=True, text=True, encoding='utf-8', timeout=180)
    return r.returncode, r.stdout + r.stderr
def last(o): return [l for l in o.splitlines() if l.startswith('=> ')][-1:] or ['']
try:
    # ---- F1 ear --thd above Nyquist + spur
    fs = 48000; t = np.arange(fs) / fs
    rng = np.random.default_rng(1)
    def w(name, f0, extra=()):
        x = 0.5 * np.sin(2 * np.pi * f0 * t) + 0.5 * 10 ** (-110 / 20) * rng.standard_normal(fs)   # -110 dB noise: a real render is never exact
        for f, dbc in extra: x = x + 0.5 * 10 ** (dbc / 20) * np.sin(2 * np.pi * f * t + 0.3)
        wavfile.write(os.path.join(td, name), fs, x.astype(np.float64)); return name
    a = w('a15.wav', 15000, [(9000, -92)]); b = w('b15.wav', 15000, [(9000, -91)])   # both carry the same fold (H7/H9 of 15k land on 9k)
    rc, o = gmk('ear', '--thd', a, b)
    chk('F1a 15 kHz @48k, two clean sines: no SỬA (orders > fs/2 not fitted)', last(o)[0] != '=> SỬA', o)
    rc, o = gmk('ear', '--thd', a, w('s15.wav', 15000, [(9000, -60)]))
    chk('F1b 15 kHz @48k + alias 9 kHz -60 dBc in B: SỬA from the spur row', last(o)[0] == '=> SỬA' and 'Spur' in o, o)
    rc, o = gmk('ear', '--thd', a, w('q15.wav', 15000, [(9000, -100)]))
    chk('F1c alias -100 dBc (below floor): not SỬA', last(o)[0] != '=> SỬA', o)
    rc, o = gmk('ear', '--thd', w('a1.wav', 1000, [(3000, -40)]), w('b1.wav', 1000, [(3000, -55)]))
    chk('F1d 1 kHz H3 -40 vs -55 dBc still SỬA (in-band orders unchanged)', last(o)[0] == '=> SỬA', o)
    # ---- F2 oracle circuit = product circuit (rs / load)
    open(os.path.join(td, 't.net'), 'w').write('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\nC1 C 100n 1=OUT 2=0V\n')
    rc, o = gmk('spice', 'thd', 't.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--rs', '1000', '--load', 'OUT=1k')
    sp = [l for l in o.splitlines() if l[:1] in '0123456789-' and ',' in l]
    rc2, o2 = gmk('dk', 'thd', 't.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--rs', '1000', '--load', 'OUT=1k')
    dkr = [l for l in o2.splitlines() if l[:1] in '0123456789-' and ',' in l]
    g = lambda r: float(r[-1].split(',')[2]) if r else 99.0
    chk('F2a spice thd --rs 1k --load OUT=1k (gnd 0V) = dk thd = -14.25 dB (rs/load honoured by both)',
        abs(g(sp) - g(dkr)) < 0.01 and abs(g(sp) + 14.246) < 0.01, o + o2)
    if shutil.which('g++'):
        rc, o = gmk('dk', 'verify-cpp', 't.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--rs', '1000', '--load', 'OUT=1k', '--oracle-spice')
        chk('F2b verify-cpp --oracle-spice passes --rs/--load to ngspice (gain diff <= 0.1 dB)', rc == 0 and 'oracle ngspice: gain' in o and '(PASS' in o.split('oracle ngspice:')[-1], o)
        rc, o = gmk('dk', 'emit', 't.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--rs', '1000', '--load', 'OUT=1k', '--config', 'MAIN=', '--name', 'tt', '--outdir', 'dsp/Source')
        hdr = open(os.path.join(td, 'dsp', 'Source', 'tt_dk.h'), encoding='utf8').read()
        chk('F2c dk emit stamps `// gmk dk circuit | rs 1000 | load OUT=1k`', '// gmk dk circuit | rs 1000 | load OUT=1k' in hdr, hdr[:600])
        rc, o = gmk('audit-4b', 't.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--dsp', 'dsp')
        chk('F2d audit-4b --dsp without the emit --rs/--load: FAIL names the mismatch', rc != 0 and 'Oracle circuit != product header' in o, o)
        rtp = os.path.join(td, 'dsp', 'Source', 'gmk_dk_runtime.h'); open(rtp, 'a').write('// hand edit\n')
        rc, o = gmk('dk', 'emit', 't.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--rs', '1000', '--load', 'OUT=1k', '--config', 'MAIN=', '--name', 'tt', '--outdir', 'dsp/Source')
        bakd = os.path.join(td, 'dsp', 'Source', '.gmk_bak'); baks = [f for f in (os.listdir(bakd) if os.path.isdir(bakd) else []) if f.startswith('gmk_dk_runtime.h.bak-')]
        chk('F4a dk emit over a hand-edited runtime: WARN + .bak kept (was overwritten silently)', 'WARN gmk_dk_runtime.h' in o and len(baks) == 1
            and open(os.path.join(bakd, baks[0])).read().endswith('// hand edit\n'), o)
        rt = open(rtp).read()
        chk('F4b kit runtime ships the fast path opt-in, default off (GMK_DK_FASTPATH 0, Newton tol 1e-10)',
            '#define GMK_DK_FASTPATH 0' in rt and '#define GMK_DK_NEWTON_TOL 1e-10' in rt and 'void buildLinear()' in rt, rt[:400])
        for fp_ in ('1', '0'):
            cpp = os.path.join(td, 'dsp', 'Source', f'fp{fp_}.cpp')
            open(cpp, 'w').write('#include "tt_dk.h"\n#include <cstdio>\nint main(){gmkdk::Model m; m.prepare(*tt::configs[0], 96000.0, nullptr); double y=0;'
                                 'for(int i=0;i<960;++i) y=m.process(std::sin(0.0654*i)); std::printf("%.17g %d\\n", y, (int)m.dcok); return 0;}\n')
            r_ = subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', f'-DGMK_DK_FASTPATH={fp_}', cpp, '-o', cpp[:-4]], capture_output=True, text=True, timeout=180)
            chk(f'F4c runtime compiles -Wall -Wextra -Werror with GMK_DK_FASTPATH={fp_}', r_.returncode == 0, r_.stderr)
        # F4d: the fast path really engages on a BJT-only stage and stays within -60 dB of Newton at -40 dBu (it is not dead code)
        C = os.path.join(td, 'ce'); os.makedirs(C)
        open(os.path.join(C, 'ce.net'), 'w').write('.section MAIN 1\nRIN R 1M 1=IN 2=0V\nC1 C 10u 1=IN 2=B\nR1 R 47k 1=VCC 2=B\nR2 R 10k 1=B 2=0V\n'
            'Q1 NPN 2N3904 C=COL B=B E=E\nRC R 4k7 1=VCC 2=COL\nRE R 1k 1=E 2=0V\nC2 C 10u 1=COL 2=OUT\nRL R 100k 1=OUT 2=0V\n')
        open(os.path.join(C, 'map.tsv'), 'w').write('VCC\t-\trail\ttest\t15\n')
        lib = os.path.join(os.path.dirname(os.path.dirname(GMK)), 'models', 'audio_std.lib')
        rc, o = gmk('dk', 'emit', 'ce.net', '--models', lib, '--map', 'map.tsv', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--config', 'MAIN=', '--name', 'ce', '--outdir', '.', cwd=C)
        open(os.path.join(C, 'r.cpp'), 'w').write('#include "ce_dk.h"\n#include <cstdio>\n#include <cmath>\nint main(int, char** v){double a=std::atof(v[1]); gmkdk::Model m; m.prepare(*ce::configs[0], 96000.0, nullptr);'
            'for(int i=0;i<9600;++i) std::printf("%.17g\\n", m.process(a*std::sin(2*3.141592653589793*1000.0*i/96000.0))); std::fprintf(stderr,"%ld %d\\n",(long)m.iters,(int)m.dcok); return 0;}\n')
        outs = {}
        for fp_ in ('0', '1'):
            r_ = subprocess.run(['g++', '-std=c++17', '-O2', f'-DGMK_DK_FASTPATH={fp_}', 'r.cpp', '-o', f'r{fp_}'], cwd=C, capture_output=True, text=True, timeout=180)
            q_ = subprocess.run([os.path.join(C, f'r{fp_}'), str(0.7746 * 2 ** 0.5 * 0.01)], cwd=C, capture_output=True, text=True, timeout=180) if r_.returncode == 0 else None
            outs[fp_] = (np.array([float(x) for x in q_.stdout.split()]), int(q_.stderr.split()[0])) if q_ and q_.returncode == 0 else (None, 0)
        ok_ = outs['0'][0] is not None and outs['1'][0] is not None
        if ok_:
            y0, y1 = outs['0'][0][4800:], outs['1'][0][4800:]; y0 = y0 - y0.mean(); y1 = y1 - y1.mean()
            nd = 20 * np.log10(max(np.sqrt(np.mean((y1 - y0) ** 2)), 1e-30) / max(np.sqrt(np.mean(y0 ** 2)), 1e-30))
        if ok_: print(f'    F4d iters Newton {outs["0"][1]} / fast {outs["1"][1]}, null {nd:.1f} dB')
        chk('F4d BJT stage -40 dBu: GMK_DK_FASTPATH=1 engages (Newton iterations < 1/2) and nulls <= -60 dB vs Newton',
            ok_ and outs['1'][1] < outs['0'][1] / 2 and nd <= -60, f'{o}\niters {outs["0"][1]} -> {outs["1"][1]}, null {nd if ok_ else "n/a"}')
    else:
        print('NOT RUN F2b-d, F4 (no g++)')
    # ---- F3 ledger kept in docs/ (DECISIONS_X.md): stamp, ACCEPT_SRC, study digest
    import hashlib
    P = os.path.join(td, 'P'); os.makedirs(os.path.join(P, 'docs')); os.makedirs(os.path.join(P, 'source')); os.makedirs(os.path.join(P, 'sources', 'ev'))
    open(os.path.join(P, 'source', 'a.h'), 'w').write('// dsp\n')
    ev = b'snippet text pasted from a forum page\n'; open(os.path.join(P, 'sources', 'ev', 'w.txt'), 'wb').write(ev)
    open(os.path.join(P, 'sources', 'search_log.tsv'), 'w', encoding='utf-8').write(
        '\t'.join(['S001', 'web', 'q', 'OPENED', '2026-12-10', 'sources/ev/w.txt', hashlib.sha256(ev).hexdigest(), 'FOUND', 'tool=WebFetch']) + '\n')
    open(os.path.join(P, 'docs', 'DECISIONS_X.md'), 'w', encoding='utf-8').write(
        '# X — DECISIONS\n\n## Gate\n- dsp_src: source/a.h\n\n## Block\n### B1\n- ACCEPT_SRC S001: forum page is image-only, quote typed by hand\n')
    rc, o = gmk('dsp-stamp', cwd=P)
    chk('F3a dsp-stamp finds docs/DECISIONS_X.md (stamp line, not `none (FAIL no DECISIONS*.md)`)', rc == 0 and o.startswith('# dsp sha256 source/a.h='), o)
    rc, o = gmk('sources', 'audit', '--root', P)
    chk('F3b sources audit honours ACCEPT_SRC in docs/DECISIONS_X.md', 'S001' not in o or 'condensed/snippet' not in o, o)
    rc, o = gmk('study', 'digest', '--root', P)
    chk('F3c study digest sees the ledger in docs/', 'DECISIONS=True' in o, o)
    # ---- F5 Gate `netlist:` left on the old file by lock; .include path with a space
    G = os.path.join(td, 'G'); gmk('init', G, '--name', 'Gx', '--code', 'Gx01')
    os.makedirs(os.path.join(G, 'netlist'), exist_ok=True)
    open(os.path.join(G, 'netlist', 'G_R1.net'), 'w').write('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\nR3 R 10k 1=IN 2=0V\n')
    rc, o = gmk('lock', 'netlist/G_R1.net', '--root', G)
    dp = [os.path.join(G, f) for f in os.listdir(G) if f.startswith('DECISIONS')][0]
    t0 = open(dp, encoding='utf-8').read(); open(dp, 'w', encoding='utf-8').write(t0.replace('- map: sync_map.tsv', '- netlist: netlist/G_R1.net\n- map: sync_map.tsv', 1))
    open(os.path.join(G, 'netlist', 'G_R2.net'), 'w').write('.section MAIN 1\nR1 R 2k2 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\nR3 R 10k 1=IN 2=0V\n')
    rc, o = gmk('lock', 'netlist/G_R2.net', '--root', G, '--note', 'test change of R1 value')
    chk('F5a lock R2 moves the Gate `netlist:` line to the new file', '- netlist: netlist/G_R2.net' in open(dp, encoding='utf-8').read(), o)
    t1 = open(dp, encoding='utf-8').read(); open(dp, 'w', encoding='utf-8').write(t1.replace('- netlist: netlist/G_R2.net', '- netlist: netlist/G_R1.net'))
    rc, o = gmk('check', '--root', G)
    chk('F5b check names the cause: Gate points at the older locked R1 (not "changed after lock")', 'older locked R1' in o and 'changed after lock' not in o, o)
    SP = os.path.join(td, 'sp ace'); os.makedirs(SP)
    open(os.path.join(SP, 'd.net'), 'w').write('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nD1 D DX A=OUT K=0V\n')
    open(os.path.join(SP, 'm.lib'), 'w').write('* gmk: UNVERIFIED src=test\n.MODEL DX D (IS=2.52n N=1.752 RS=0.568)\n')
    if shutil.which('ngspice'):
        rc, o = gmk('spice', 'thd', 'd.net', '--models', 'm.lib', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', cwd=SP)
        chk('F5c spice thd with the models file in a folder with a space (.include quoted)', rc == 0 and '\n0,' in o, o)
    else: print('NOT RUN F5c (no ngspice)')
    # ---- F6 doctor finds MSVC / JUCE off PATH; Claude Code hooks
    import json
    FK = os.path.join(td, 'fk'); cl = os.path.join(FK, 'PF', 'Microsoft Visual Studio', '18', 'Community', 'VC', 'Tools', 'MSVC', '14.50.1', 'bin', 'Hostx64', 'x64')
    os.makedirs(cl); open(os.path.join(cl, 'cl.exe'), 'w').close(); os.makedirs(os.path.join(FK, 'J', 'modules', 'juce_core'))
    env = dict(os.environ, GMK_PROBE_WINDOWS='1', ProgramFiles=os.path.join(FK, 'PF'), JUCE_DIR=os.path.join(FK, 'J'))
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'doctor', '--root', FK], capture_output=True, text=True, encoding='utf-8', env=env, timeout=180)
    chk('F6a doctor: MSVC under Program Files + JUCE tree found (summary msvc=OK, juce=OK)', 'msvc=OK' in r.stdout and 'juce=OK' in r.stdout, r.stdout + r.stderr)
    HK = os.path.join(os.path.dirname(GMK), 'gmk_hooks.py')
    U = os.path.join(td, 'U'); gmk('init', U, '--name', 'Ux', '--code', 'Ux01')
    def hook(mode, pl):
        r_ = subprocess.run([sys.executable, '-X', 'utf8', '-I', HK, mode], input=json.dumps(pl), capture_output=True, text=True, encoding='utf-8', timeout=180)
        try: return json.loads(r_.stdout)
        except Exception: return {'raw': r_.stdout + r_.stderr}
    d = hook('pre-tool-use', {'hook_event_name': 'PreToolUse', 'cwd': U, 'tool_name': 'Write', 'tool_input': {'file_path': 'dsp/source/x.cpp', 'content': 'int x;'}})
    chk('F6b Claude Code PreToolUse Write (relative path, netlist unlocked) -> hookSpecificOutput deny',
        d.get('hookSpecificOutput', {}).get('permissionDecision') == 'deny', str(d))
    hook('post-tool-use', {'hook_event_name': 'PostToolUse', 'cwd': U, 'tool_name': 'Bash', 'tool_input': {'command': f'python3 -I {GMK} check --root .'}, 'tool_response': {'stdout': ''}})
    tl = os.path.join(U, 'evidence', 'telemetry.jsonl')
    chk('F6c Claude Code PostToolUse Bash -> evidence/telemetry.jsonl row (subcmd check)', os.path.isfile(tl) and '"subcmd": "check"' in open(tl, encoding='utf-8').read(),
        open(tl, encoding='utf-8').read() if os.path.isfile(tl) else 'no telemetry.jsonl')
    HJ = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(GMK))), 'hooks', 'hooks.json')
    hj = json.load(open(HJ, encoding='utf-8')) if os.path.isfile(HJ) else {}
    pre = (hj.get('hooks', {}).get('PreToolUse') or [{}])[0]
    chk('F6d plugin hooks/hooks.json: Claude Code tool names + ${CLAUDE_PLUGIN_ROOT} path',
        all(t in pre.get('matcher', '') for t in ('Write', 'Edit', 'Bash', 'PowerShell')) and '${CLAUDE_PLUGIN_ROOT}/kit/tools/gmk_hooks.py' in json.dumps(hj), HJ)
finally:
    shutil.rmtree(td, ignore_errors=True)
print('FAIL:\n' + '\n'.join(fails) if fails else 'PASS (0.15.3 regressions)')
sys.exit(1 if fails else 0)
