#!/usr/bin/env python3
"""C2 (blind audit 24/12): a plugin that multiplied its output by -0.1 was FROZEN, because every measurement stops at Engine.
tools/extra/wrapper_check.py builds the plugin, runs the kit's callback_rt (plugin against Engine) and writes evidence/wrapper.txt; check --release asks for it.
The part that builds a real VST3 (~5 min) runs only with GMK_JUCE=<JUCE source root>. rc 0 = all pass."""
import os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.dirname(HERE); GMK = os.path.join(KIT, 'tools', 'gmk.py'); WC = os.path.join(KIT, 'tools', 'extra', 'wrapper_check.py')
BS = os.path.join(KIT, '..', 'fixtures', 'bridge_suite'); sys.path.insert(0, os.path.join(KIT, 'tools'))
from gmk.core import dsp_stamp_line, parse_dsp_stamp
from gmk.gate.validators import vst3_sha
bad = []
def chk(name, ok, detail=''):
    print(f'  {"PASS" if ok else "FAIL"}  {name}' + ('' if ok else f'\n        {str(detail)[-700:]}'))
    if not ok: bad.append(name)
def wr(p, s, mode='w'):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, mode, encoding='utf-8') as f: f.write(s)
def rd(p):
    with open(p, encoding='utf-8') as f: return f.read()
def run(*a, cwd=None, env=None):
    r = subprocess.run([sys.executable, '-I', *a], cwd=cwd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=1500); return r.returncode, r.stdout + r.stderr
try: from gmk.gate.wrapper_gate import _wrapper_gate, harness_sha, torture_sha
except ImportError as e: chk('gmk.gate.wrapper_gate exists', False, e); print('=> FAIL (1)'); sys.exit(1)

def gate(P):
    """-> (is a plugin product, 'PASS' or the text of the problems) as check --release reads it"""
    n, b = _wrapper_gate(P, parse_dsp_stamp(dsp_stamp_line(P))); return n, ' | '.join(b) or 'PASS'

with tempfile.TemporaryDirectory(prefix='gmk_wrap_') as td:
    P = os.path.join(td, 'p'); S = os.path.join(P, 'dsp', 'source'); V = os.path.join(P, 'dsp', 'build', 'plugin', 'T.vst3'); E = os.path.join(P, 'evidence', 'wrapper.txt')
    dec = '# T\n\n## Gate\n- board: MAIN\n- dsp: dsp/source/CompModel.h\n- dsp_src: dsp/source/*\n'
    wr(os.path.join(P, 'DECISIONS.md'), dec); wr(os.path.join(S, 'PluginProcessor.cpp'), 'int plugin;\n'); wr(os.path.join(S, 'CompModel.h'), '#pragma once\n'); wr(os.path.join(V, 'x.so'), 'binary')
    n, b = gate(P); chk('a project that is not a dk bridge plugin: nothing asked', n == 0 and b == 'PASS', b)
    wr(os.path.join(S, 'CompModel.h'), '#pragma once\n#define GMK_DK_BRIDGE 1\n')
    n, b = gate(P); chk('a bridge product without the evidence -> FAIL, the command is named', n == 1 and 'wrapper_check.py' in b, b)
    tool = re.search(r'`python3 -I (\S+wrapper_check\.py) ', b); chk('... with a path that runs from the folder of the project', bool(tool) and os.path.isfile(os.path.join(P, tool.group(1))), b)
    def good(**k):
        d = dict(stamp=dsp_stamp_line(P), vst=f'# vst3 T.vst3 sha256 {vst3_sha(V)}', har=f'# callback_rt sha256 {harness_sha()}', line='PLUGIN = ENGINE to the last bit: 30 settings of 3 control(s), stereo and mono, latency 69', knobs='KNOBS do what their names say: drive, output, mix, bypass, 13 settings away from the defaults', tort=f'# daw_torture sha256 {torture_sha()}\nDAW TORTURE: 4 session(s) of 24 step(s), 1 mode(s): clean', rc='# callback_rt (rc 0)', end='=> PASS')
        d.update(k); return '\n'.join(x for x in d.values() if x) + '\n'
    wr(E, good()); n, b = gate(P); chk('the real thing -> PASS', n == 1 and b == 'PASS', b)
    for name, k, say in (('a failing report', dict(line='FAIL the plugin is not Engine: stereo channel 0, plugin = -0.1 x Engine, at drive=0', rc='# callback_rt (rc 6)', end='=> FAIL'), '-0.1 x Engine'),
                         ('a failing report with its last line turned into PASS', dict(line='FAIL the plugin is not Engine: stereo channel 0, plugin = -0.1 x Engine, at drive=0'), '-0.1 x Engine'),
                         ('PASS without the comparison line', dict(line=''), 'PLUGIN = ENGINE'), ('nothing about the knobs', dict(knobs=''), 'KNOBS'), ('no hostile host', dict(tort=''), 'DAW TORTURE'), ('a hostile host that found something', dict(tort='FAIL daw torture, seed 1: the solver gave up 3 sample(s)'), 'gave up'), ('a knob that failed', dict(knobs='FAIL the knob drive does not do what its name says'), 'drive'), ('0 settings compared', dict(line='PLUGIN = ENGINE to the last bit: 0 settings of 3 control(s), stereo and mono, latency 69'), 'PLUGIN = ENGINE'),
                         ('a cut file', dict(end=''), '=> PASS'), ('callback_rt stopped with rc 4', dict(rc='# callback_rt (rc 4)'), 'rc 0'), ('no dsp stamp', dict(stamp=''), 'STALE'), ('an older callback_rt.cpp', dict(har='# callback_rt sha256 00000000'), 'callback_rt'),
                         ('another VST3', dict(vst='# vst3 T.vst3 sha256 0123456789abcdef'), 'T.vst3'), ('no VST3 line', dict(vst=''), 'vst3')):
        wr(E, good(**k)); n, b = gate(P); chk(f'{name} -> FAIL', b != 'PASS' and say in b, b)
    wr(E, good()); wr(os.path.join(S, 'PluginProcessor.cpp'), 'int plugin; // b.applyGain(-0.1f)\n')
    n, b = gate(P); chk('PluginProcessor.cpp edited after the evidence -> FAIL STALE', 'STALE' in b, b)
    wr(os.path.join(P, 'DECISIONS.md'), dec.replace('source/*', 'source/*.h')); wr(E, good())
    n, b = gate(P); chk('`dsp_src:` without PluginProcessor.cpp -> FAIL: its edits would go unseen', 'PluginProcessor.cpp' in b and 'dsp_src' in b, b)
    wr(os.path.join(P, 'DECISIONS.md'), dec); wr(E, good()); wr(os.path.join(P, 'evidence', 'superseded', 'wrapper.txt'), rd(E)); os.remove(E)
    n, b = gate(P); chk('evidence only in superseded/ -> FAIL', 'wrapper_check.py' in b, b)
    wr(E, good()); wr(os.path.join(P, 'evidence', 'wrapper_old.txt'), good(line='FAIL x', end='=> FAIL'))
    n, b = gate(P); chk('a second report that FAILs is not hidden by the good one', 'wrapper_old.txt' in b, b)
    os.remove(os.path.join(P, 'evidence', 'wrapper_old.txt'))
    wr(os.path.join(P, 'evidence', 'wrapper_notes.md'), 'what the wrapper does: nothing but call Engine\n'); wr(os.path.join(S, '.DS_Store'), 'x')
    n, b = gate(P); chk('a note named wrapper_notes.md and a .DS_Store block nothing', b == 'PASS', b)
    B = os.path.join(td, 'p [v2]'); shutil.copytree(P, B); n, b = gate(B); chk('a project folder with [ ] in its name', n == 1 and b == 'PASS', (n, b))
    import gmk.gate.wrapper_gate as wg; keep = wg.HARNESS; wg.HARNESS = [os.path.join(td, 'gone.cpp')]
    try: b = gate(P)[1]
    except SystemExit as e: b = f'exit {e}'
    except OSError as e: b = f'crash {e}'
    wg.HARNESS = keep; chk('a kit copied without VDL_COMP_DSP_Base -> a FAIL line, no crash', 'VDL_COMP_DSP_Base' in b and not b.startswith(('exit', 'crash')), b)
    wr(os.path.join(P, 'netlist', 'ce.net'), rd(os.path.join(BS, 'ce_bjt.net'))); wr(os.path.join(P, 'DECISIONS.md'), dec + '\n## Netlist (nguồn duy nhất)\n| Tên | File | sha256 (8) | Ngày | Từ |\n|---|---|---|---|---|\n\n## Block\n')
    rc, o = run(GMK, 'lock', 'netlist/ce.net', '--name', 'R1', '--root', '.', cwd=P); assert rc == 0, o
    rc, o = run(GMK, 'check', '--root', P, '--release'); chk('check --release prints the line', 'wrapper     PASS' in o, [l for l in o.splitlines() if 'wrap' in l] or o)
    wr(os.path.join(S, 'CompModel.h'), '#pragma once\n'); rc, o = run(GMK, 'check', '--root', P, '--release')
    chk('a plugin the check does not know (no dk bridge): said, not silent', 'wrapper     NOT CHECKED' in o, o)

    rc, o = run(GMK, 'check', '--root', P); chk('a plain check does not ask for it', 'wrapper ' not in o, o)

    # the tool, without a build
    rc, o = run(WC, os.path.join(td, 'none'), '--root', td); chk('no such dsp folder -> rc 2', rc == 2 and 'Traceback' not in o, (rc, o))
    Q = os.path.join(td, 'q'); rc, o = run(GMK, 'init', Q, '--name', 'Wrap', '--code', 'Wrp1', '--comp-base'); assert rc == 0, o
    rc, o = run(WC, os.path.join(Q, 'dsp'), '--root', Q, '--juce', os.path.join(td, 'nojuce')); chk('no JUCE -> rc 3 NOT RUN, not a pass', rc == 3 and 'NOT RUN' in o and '=> PASS' not in o, (rc, o))
    rc, o = run(WC, os.path.join(Q, 'dsp'), '--root', Q, '--no-build'); chk('--no-build where nothing is built -> rc 3 NOT RUN', rc == 3 and 'NOT RUN' in o, (rc, o))
    rc, o = run(WC, os.path.join(Q, 'dsp'), '--root', Q, '--no-build', '--save', os.path.join(td, 's.txt')); chk('--no-build makes no evidence file -> rc 2', rc == 2 and not os.path.exists(os.path.join(td, 's.txt')), (rc, o))
    wr(os.path.join(Q, 'dsp', 'tests', 'callback_rt.cpp'), 'int main(){return 0;}\n')
    rc, o = run(WC, os.path.join(Q, 'dsp'), '--root', Q, '--juce', td); chk('a callback_rt.cpp that is not the kit\'s -> rc 1, says what to copy', rc == 1 and 'callback_rt.cpp' in o and 'cp ' in o, (rc, o))

    # Kit Bug #2 (FTZ/DAZ parity): PluginProcessor::processBlock enables juce::ScopedNoDenormals, so every reference.process(...) in callback_rt.cpp must also run under ScopedNoDenormals to avoid 1-sample denormal mismatch (rc 6 / rc 4).
    import hashlib, json
    from gmk.core import resolve_vdl_base
    _vdl = resolve_vdl_base()
    _cb_path = os.path.join(_vdl, 'tests', 'callback_rt.cpp')
    _cb_src = rd(_cb_path)
    _ref_calls = re.findall(r'reference\.process\s*\([^;]+;', _cb_src)
    _guarded_calls = re.findall(r'\{\s*juce::ScopedNoDenormals\s+\w+\s*;\s*reference\.process\s*\([^;]+;\s*\}', _cb_src)
    chk('callback_rt.cpp wraps every reference.process(...) in juce::ScopedNoDenormals', len(_ref_calls) >= 2 and len(_ref_calls) == len(_guarded_calls), (len(_ref_calls), len(_guarded_calls)))
    _sha_path = os.path.join(_vdl, 'FILES_SHA256.json')
    chk('VDL FILES_SHA256.json exists', os.path.isfile(_sha_path), _sha_path)
    if os.path.isfile(_sha_path):
        _recorded = json.loads(rd(_sha_path)).get('tests/callback_rt.cpp')
        with open(_cb_path, 'rb') as _f:
            _actual = hashlib.sha256(_f.read()).hexdigest()
        chk('VDL FILES_SHA256.json matches tests/callback_rt.cpp', _recorded == _actual, (_recorded, _actual))

    # E1 H5: Drive, Output and Mix were measured at their defaults only, where a wrong sign or scale in Block.h does not show. knob_check.h turns them; Engine alone, so no JUCE
    sys.path.insert(0, os.path.join(KIT, 'tools')); from gmk.core import build_cpp
    OLD = 't.driveDb=p[0];t.outputDb=p[1];t.mix=p[2];t.bypass=bypass;'
    WRONG = (('Drive turned round (the audit)', 't.driveDb=p[0]', 't.driveDb=-p[0]', 'drive'), ('Drive 10 % off', 't.driveDb=p[0]', 't.driveDb=p[0]*.9f', 'drive'), ('Drive dead', 't.driveDb=p[0]', 't.driveDb=0', 'drive'), ('Drive stops at 6 dB', 't.driveDb=p[0]', 't.driveDb=p[0]>6?6:p[0]', 'drive'),
             ('Output turned round', 't.outputDb=p[1]', 't.outputDb=-p[1]', 'output'), ('Mix never below 0.5 (the audit)', 't.mix=p[2]', 't.mix=1.0f-0.5f*(1.0f-p[2])', 'mix'), ('Mix bent in the middle', 't.mix=p[2]', 't.mix=p[2]*p[2]', 'mix'),
             ('Drive and Output crossed', OLD[:31], 't.driveDb=p[1];t.outputDb=p[0];', 'drive'), ('Bypass does nothing', 't.bypass=bypass', 't.bypass=false', 'bypass'))
    K = os.path.join(td, 'k'); KD = os.path.join(K, 'dsp'); rc, o = run(GMK, 'init', K, '--name', 'Knob', '--code', 'Knb1', '--comp-base'); assert rc == 0, o
    BA = [os.path.join(BS, 'ce_bjt.net'), '--models', os.path.join(BS, 'models.lib'), '--map', os.path.join(BS, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--name', 'ce', '--os', '2']
    rc, o = run(GMK, 'dk', 'bridge', *BA, '--outdir', KD); assert rc == 0, o
    BH = os.path.join(KD, 'source', 'Block.h'); bh = rd(BH); assert bh.count(OLD) == 1, bh
    wr(os.path.join(td, 'kn.cpp'), '#include "knob_check.h"\nint main(){return knobs_as_named();}\n')
    def knobs(text):
        wr(BH, text); exe = os.path.join(td, 'kn.exe'); rc, log, _ = build_cpp(os.path.join(td, 'kn.cpp'), exe, include=[os.path.join(KD, 'source'), os.path.join(KD, 'tests')]); wr(BH, bh)
        if rc is None: return None, log
        if rc: return 99, log
        r = subprocess.run([exe], capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
    rc, o = knobs(bh); have_cc = rc is not None
    if not have_cc: print('  SKIP  knobs: ' + o)
    else:
        chk('knobs of an untouched dk bridge product -> rc 0', rc == 0 and re.search(r'^KNOBS do what their names say: drive, output, mix, bypass, \d+ settings', o, re.M), (rc, o[-900:]))
        for name, a, b_, say in WRONG:
            assert bh.count(a) == 1, a; rc, o = knobs(bh.replace(a, b_)); chk(f'{name} -> said', rc == 6 and f'FAIL the knob {say} ' in o, (rc, o[-900:]))

    # no false alarm: a circuit whose output passes 16 FS, where the runtime stops (tube stage, 40 V per FS): the knobs are right and must read right; and they are still caught there when wrong
    if have_cc:
        rc, o = run(GMK, 'dk', 'bridge', os.path.join(BS, 'triode_12ax7.net'), *BA[1:9], '--gnd', '0V,GND', '--set', 'P1=0.5', '--name', 'tri', '--os', '4', '--vfs-in', '40', '--outdir', KD); assert rc == 0, o
        bh = rd(BH); rc, o = knobs(bh); chk('knobs of a loud tube stage -> rc 0', rc == 0, (rc, o[-600:]))
        rc, o = knobs(bh.replace('t.outputDb=p[1]', 't.outputDb=p[1]*.9f')); chk('... Output 10 % off -> said', rc == 6 and 'FAIL the knob output ' in o, (rc, o[-600:]))

    J = os.environ.get('GMK_JUCE')
    if not J: print('  SKIP  real VST3 build: set GMK_JUCE=<JUCE source root>')
    else:
        Q = os.path.join(td, 'real'); D = os.path.join(Q, 'dsp'); E = os.path.join(Q, 'evidence', 'wrapper.txt')
        rc, o = run(GMK, 'init', Q, '--name', 'Wrap', '--code', 'Wrp1', '--comp-base'); assert rc == 0, o
        rc, o = run(GMK, 'dk', 'bridge', os.path.join(BS, 'ce_bjt.net'), '--models', os.path.join(BS, 'models.lib'), '--map', os.path.join(BS, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND', '--outdir', D, '--name', 'ce', '--os', '2'); assert rc == 0, o
        dp = os.path.join(Q, 'DECISIONS.md'); wr(dp, rd(dp).replace('- dsp_src: <dsp/source/*>', '- dsp_src: dsp/source/*'))
        rc, o = run(WC, 'dsp', '--juce', J, '--save', 'evidence/wrapper.txt', cwd=Q); n, b = gate(Q)
        chk('real VST3, untouched: rc 0, PLUGIN = ENGINE, and check --release takes the file', rc == 0 and 'PLUGIN = ENGINE' in o and b == 'PASS', (rc, o, b))
        chk('the report says how long it took', re.search(r'(?m)^# took \d+ s$', rd(E)), rd(E))
        from gmk import freeze; tree = lambda: {f: (os.path.getsize(f), os.stat(f).st_mtime_ns) for d, _, fs in os.walk(Q) for f in (os.path.join(d, x) for x in fs)}; t0 = tree()
        ok, say = freeze._rerun_wrapper(E, Q, 3600.0); chk('freeze: the build on disk is run again, nothing in the project changes', ok and 'not built again' in say and tree() == t0, (ok, say))
        cpp = os.path.join(D, 'source', 'PluginProcessor.cpp'); os.utime(cpp); t0 = tree(); ok, say = freeze._rerun_wrapper(E, Q, 3600.0); chk('freeze: a source newer than the build -> a fresh build in a copy, nothing in the project changes', ok and 'built again' in say and 'not built' not in say and tree() == t0, (ok, say))
        run(WC, 'dsp', cwd=Q)
        cpp = os.path.join(D, 'source', 'PluginProcessor.cpp'); hh = cpp[:-3] + 'h'; bk = os.path.join(D, 'source', 'Block.h'); s = rd(cpp); h = rd(hh)
        for f, t, x, y, say in ((bk, rd(bk), 't.driveDb=p[0]', 't.driveDb=-p[0]', 'FAIL the knob drive '),      # E1 H5: plugin = Engine, both with the wrong knob
                                (hh, h, 'setLatencySamples(engine.latencySamples())', 'setLatencySamples(sr>50000.?0:engine.latencySamples())', 'latency'),
                                (cpp, s, 'state.replaceState(juce::ValueTree::fromXml(*x))', '(void)x', 'saved'), (cpp, s, 'bypass->load(std::memory_order_relaxed)>.5f', 'false', 'bypass'),
                                (cpp, s, ',vdl_comp::kSkew[i])', ',vdl_comp::kSkew[i]*.5f)', 'half way')):
            assert t.count(x) == 1, x; wr(f, t.replace(x, y)); rc, o = run(WC, 'dsp', cwd=Q); wr(f, t); chk(f'{y} -> rc 1, said', rc == 1 and 'FAIL' in o and say in o, (rc, o))
        a = 'bypassOn,nullptr,0);\n#else'; assert s.count(a) == 1
        wr(cpp, s.replace(a, a.replace('\n', 'b.applyGain(-0.1f);\n'))); n, b = gate(Q); chk('the -0.1 of the audit, evidence kept -> FAIL STALE', 'STALE' in b, b)
        rc, o = run(WC, 'dsp', '--save', 'evidence/wrapper.txt', cwd=Q); n, b = gate(Q)      # the JUCE folder is remembered by the build
        chk('the -0.1 of the audit, evidence made again -> rc 1, plugin = -0.1 x Engine, and check --release FAILs', rc == 1 and 'plugin = -0.1 x Engine' in o and '-0.1 x Engine' in b, (rc, o, b))
print('=> FAIL (%d)' % len(bad) if bad else '=> PASS'); sys.exit(1 if bad else 0)
