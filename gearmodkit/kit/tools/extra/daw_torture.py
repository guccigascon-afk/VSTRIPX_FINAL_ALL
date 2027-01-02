#!/usr/bin/env python3
"""daw_torture.py — a hostile host against a finished dk bridge product: other block sizes, stop/play, sample rate changes, every control thrown about, modes switched, +30 dBu pulses, DC, subnormals, NaN and Inf.
Usage: python3 -I kit/tools/extra/daw_torture.py <dsp folder> [--sessions N]      (default 4). wrapper_check.py runs it too and keeps its line in evidence/wrapper.txt, which `check --release` reads.
Builds daw_torture.cpp with <dsp folder>/source (no JUCE). A finding names its seed: the same seed plays the same session. rc 0 clean, 1 FAIL, 2 usage."""
import hashlib, math, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); SRC = os.path.join(HERE, 'daw_torture.cpp')
STEPS = 24
LIMITS = (('cut', 0, 'the block size of the host changes the sound: 1/3/7/13/513 against 512 samples differ by {v:g}'), ('top', 16.0, 'the output reaches {v:g} full scales'), ('fails', 0, 'the solver gave up {v:g} sample(s)'),
          ('prepare', 1e-6, 'stop/play: after prepare() the output differs by {v:g} from a new instance'), ('reset', 1e-6, 'after reset() the output differs by {v:g} from a new instance'),
          ('rest', 1e-3, '20 s of silence after a loud pulse: still {v:g} full scales from rest'), ('click', 1e-3, 'another mode in silence, after a knob had moved: a pulse of {v:g} full scales'), ('knobs', 1e-3, 'a mode switched on after a knob had moved plays {v:g} full scales away from a new instance at the same knobs'), ('fails_end', 0, 'the solver gave up {v:g} sample(s) by the end'))


def sha():
    with open(SRC, encoding='utf-8') as f: return hashlib.sha256(f.read().encode()).hexdigest()[:8]


def readings(text):
    out = {}
    for l in text.splitlines():
        p = l.split()
        if len(p) != 2: continue
        try: out[p[0]] = float(p[1])
        except ValueError: pass
    return out


def judge(text):
    """readings of one session -> [what is wrong]"""
    m = readings(text)
    if m.get('end') != 1: return ['the session did not finish']
    modes = m.get('modes')
    if modes is None or not math.isfinite(modes) or modes < 1: return ['missing or invalid modes count']
    out = [] if m.get('finite') == 1 else ['NaN or Inf at the input comes out again']
    for k, top, say in LIMITS:
        v = m.get(k, 0.0 if k in ('click', 'knobs') and modes == 1 else math.nan)
        if not v <= top: out.append(say.format(v=v))
    return out


def torture(dsp, sessions=4, timeout=600):
    """-> (clean, text of the report)"""
    from gmk.core import build_cpp
    head = f'# daw_torture sha256 {sha()}\n'
    with tempfile.TemporaryDirectory(prefix='gmk_torture_') as d:
        exe = os.path.join(d, 'torture' + ('.exe' if os.name == 'nt' else ''))
        rc, log, _ = build_cpp(SRC, exe, [os.path.join(os.path.abspath(dsp), 'source')])
        if rc != 0: return False, head + f'FAIL daw_torture.cpp does not build with {dsp}/source: {(log or "no C++ compiler").strip()[-400:]}'

        def one(seed):
            try: r = subprocess.run([exe, str(seed)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
            except subprocess.TimeoutExpired: return seed, [f'not finished in {timeout:g} s'], ''
            except OSError as e: return seed, [f'could not run torture harness: {e}'], ''
            return seed, judge(r.stdout) if r.returncode == 0 else [f'the program stopped with rc {r.returncode}'], r.stdout
        with ThreadPoolExecutor(max(1, min(sessions, (os.cpu_count() or 2) // 2))) as ex: got = list(ex.map(one, range(sessions)))
    bad = [f'FAIL daw torture, seed {seed}: {e}' for seed, errs, _ in got for e in errs]
    if bad: return False, head + '\n'.join(bad)
    return True, head + f'DAW TORTURE: {sessions} session(s) of {STEPS} step(s), {int(readings(got[0][2])["modes"])} mode(s): clean'


def main(a):
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    n = 4
    if '--sessions' in a:
        i = a.index('--sessions'); v = a[i + 1] if i + 1 < len(a) else ''; n = int(v) if v.isdecimal() else 0; del a[i:i + 2]
    if len(a) != 1 or a[0].startswith('-') or n < 1: print(__doc__, file=sys.stderr); return 2
    if not os.path.isfile(os.path.join(a[0], 'source', 'CompModel.h')): print(f'FAIL {a[0]} is not a dk bridge product (no source/CompModel.h)', file=sys.stderr); return 2
    ok, text = torture(a[0], n); print(text + ('\n=> PASS' if ok else '\n=> FAIL')); return 0 if ok else 1


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
