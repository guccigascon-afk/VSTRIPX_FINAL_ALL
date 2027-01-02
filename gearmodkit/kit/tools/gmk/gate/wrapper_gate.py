"""gmk.gate.wrapper_gate — the plugin against Engine. verify-cpp, audit-4b, os-pick and cpu all drive Engine; a gain in PluginProcessor.cpp showed nowhere and was released.
tools/extra/wrapper_check.py runs the kit's callback_rt on the built plugin and writes evidence/wrapper.txt; `check --release` reads it here."""
import glob, hashlib, os, re, shlex
from gmk.core import KIT, parse_dsp_stamp, read_text, resolve_vdl_base, tool_cmd
from gmk.gate.validators import hph_files, vst3_sha

HARNESS = [os.path.join(resolve_vdl_base(), 'tests', f) for f in ('callback_rt.cpp', 'rt_guard.h', 'knob_check.h')]
SAME = re.compile(r'^PLUGIN = ENGINE to the last bit: ([1-9]\d*) settings of [1-9]\d* control\(s\), stereo and mono, latency \d+$', re.M)

KNOBS = re.compile(r'^KNOBS do what their names say: (?:\w+, )*bypass, [1-9]\d* settings away from the defaults$', re.M)      # E1 H5: Drive, Output and Mix were measured at their defaults only

TORTURE = re.compile(r'^DAW TORTURE: (?:[4-9]|[1-9]\d+) session\(s\) of 24 step\(s\), [1-9]\d* mode\(s\): clean$', re.M)      # what wrapper_check.py runs, not less

def torture_sha(): return hashlib.sha256(read_text(os.path.join(KIT, 'tools', 'extra', 'daw_torture.cpp')).encode('utf-8')).hexdigest()[:8]

def how_to(root, juce=None, dsp='dsp'):
    """The command that writes evidence/wrapper.txt, as it runs from the folder of the project"""
    return f'{tool_cmd(root, "extra/wrapper_check.py")} {shlex.quote(dsp)} --juce {shlex.quote(juce) if juce else "<JUCE>"} --save evidence/wrapper.txt'

def harness_sha(): return hashlib.sha256('\0'.join(read_text(f) for f in HARNESS).encode('utf-8')).hexdigest()[:8]

def _validate_wrapper(body, bn):
    """Report of wrapper_check.py -> [error]"""
    errs = [f'{bn} {l}' for l in re.findall(r'^(?:FAIL |=> FAIL).*', body, re.M)]
    if not SAME.search(body): errs.append(f'{bn} has no `PLUGIN = ENGINE` line')
    if not KNOBS.search(body): errs.append(f'{bn} has no `KNOBS do what their names say` line (Drive, Output, Mix and Bypass away from their defaults)')
    if not TORTURE.search(body): errs.append(f'{bn} has no `DAW TORTURE: ... clean` line (stop/play, rate and mode changes, NaN; tools/extra/daw_torture.py)')
    else:
        try:
            t_sha = torture_sha()
        except OSError as e:
            errs.append(f'{bn} cannot read daw_torture.cpp of this kit ({e})')
        else:
            if not re.search(rf'^# daw_torture sha256 {t_sha}$', body, re.M): errs.append(f'{bn} was not made with the daw_torture.cpp of this kit')
    if not re.search(r'^# callback_rt \(rc 0\)$', body, re.M): errs.append(f'{bn} callback_rt did not end with rc 0')
    try:
        h_sha = harness_sha()
    except OSError as e:
        errs.append(f'{bn} cannot read callback_rt harness of this kit ({e})')
    else:
        if not re.search(rf'^# callback_rt sha256 {h_sha}$', body, re.M): errs.append(f'{bn} was not made with the callback_rt.cpp of this kit')
    if not re.search(r'^=> PASS\s*\Z', body, re.M): errs.append(f'{bn} does not end with => PASS')
    return errs

def _bridge_dirs(root):
    """The dsp/source folders of the plugins that `dk bridge` made here"""
    return sorted({os.path.dirname(f) for f in glob.glob(os.path.join(glob.escape(root), '**', 'CompModel.h'), recursive=True) if not _left_out(root, f) and 'GMK_DK_BRIDGE' in read_text(f)})

def _left_out(root, f): return {'superseded', 'fixtures', 'build'} & set(os.path.relpath(f, root).replace('\\', '/').split('/'))

def wrapper_files(root):
    """The reports of wrapper_check.py that count for the release; [] when no plugin here was made by `dk bridge`"""
    if not _bridge_dirs(root): return []
    return [f for f in sorted(glob.glob(os.path.join(glob.escape(root), '**', 'wrapper*.*'), recursive=True)) if os.path.isfile(f) and not _left_out(root, f) and f.lower().endswith(('.txt', '.log', '.md'))
            and (os.path.basename(f) == 'wrapper.txt' or re.search(r'^(?:# callback_rt |PLUGIN = ENGINE|FAIL the plugin)', read_text(f), re.M))]      # a note about the wrapper is not a report

def _wrapper_gate(root, cur_dsp=None):
    """-> (n, [problems]); n = 0: no plugin made by `dk bridge` here."""
    dirs = _bridge_dirs(root)
    if not dirs: return 0, []
    from gmk.admin import find_juce
    how = f'run `{how_to(root, find_juce(root))}`'
    if not all(os.path.isfile(h) for h in HARNESS): return 1, ['this kit has no VDL_COMP_DSP_Base beside kit/ (tests/callback_rt.cpp, rt_guard.h, knob_check.h): use the whole package']
    files = wrapper_files(root)
    if not files: return 1, [f'nothing shows that the plugin does what Engine does: {how}']
    bad, made = [], set()
    _src_exts = ('.cpp', '.cc', '.cxx', '.h', '.hpp')
    loose = [r for d in dirs for f in sorted(os.listdir(d)) if (f.lower().endswith(_src_exts) or ('.bak-' not in f and f[0] != '.')) and os.path.isfile(os.path.join(d, f)) for r in [os.path.relpath(os.path.join(d, f), root).replace(os.sep, '/')] if r not in (cur_dsp or {})]
    if cur_dsp is not None and loose: bad.append(f'Gate `dsp_src:` does not list {", ".join(loose[:4])}: an edit there would go unseen (write `- dsp_src: dsp/source/*`)')
    for f in files:
        bn = os.path.relpath(f, root).replace(os.sep, '/'); body = read_text(f); bad += _validate_wrapper(body, bn)
        stamp = parse_dsp_stamp(body)
        if not stamp or stamp != cur_dsp: bad.append(f'STALE {bn}: the DSP source is not the one it was made on ({how})')
        v = re.findall(r'^# vst3 (.+) sha256 ([0-9a-f]{16})$', body, re.M); made |= set(v)
        if not v: bad.append(f'{bn} names no vst3')
    off = [os.path.relpath(p, root).replace(os.sep, '/') for p in hph_files(root)[1] if (os.path.basename(p), vst3_sha(p)) not in made]
    if off: bad.append(f'STALE wrapper evidence: not made on {", ".join(off[:4])} ({how}; old builds: delete them or move them to superseded/)')
    return 1, bad

def wrapper_lines(root, cur_dsp):
    """-> [(text, ok)] for the `wrapper` line of check --release"""
    n, bad = _wrapper_gate(root, cur_dsp)
    if n: return [('PASS' if not bad else 'FAIL ' + ' | '.join(bad)[:900], not bad)]
    if any(os.path.isfile(f) for f in glob.glob(os.path.join(glob.escape(root), '**', 'PluginProcessor.cpp'), recursive=True)):
        return [('NOT CHECKED (not a dk bridge plugin): nothing here shows that the plugin does what the measured DSP does', True)]
    return []
