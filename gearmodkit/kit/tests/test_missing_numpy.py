#!/usr/bin/env python3
"""G14: a gmk.py command that needs numpy or scipy says in ONE line which module is missing, for which Python, and how to install it (rc 3), never a traceback.
The module is blocked inside the process (sys.modules[m] = None makes `import m` raise ModuleNotFoundError); nothing is uninstalled. A module that is not numpy/scipy keeps its traceback: that is a bug
of the kit, `pip install` would not help. Usage: test_missing_numpy.py <gmk.py>."""
import os, subprocess, sys, tempfile
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py')
FX = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(GMK))), 'fixtures'); BS = os.path.join(FX, 'bridge_suite'); REF = os.path.join(FX, 'handwritten_ref')
BLOCK = 'import sys, runpy; m = sys.argv[1]; sys.modules[m] = None; sys.argv = sys.argv[2:]; runpy.run_path(sys.argv[0], run_name="__main__")'
NL = [os.path.join(BS, 'ce_bjt.net'), '--models', os.path.join(BS, 'models.lib'), '--map', os.path.join(BS, 'sync_map.tsv'), '--in', 'IN', '--out', 'OUT', '--gnd', '0V,GND']
NET = next(os.path.join(d, f) for d, _, fs in os.walk(os.path.join(REF, 'netlist')) for f in sorted(fs) if f.endswith('.net'))
bad = 0


def run(mod, args, script=GMK):
    with tempfile.TemporaryDirectory() as t:
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', '-c', BLOCK, mod, script, *args], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=100, cwd=t)
    return r.returncode, r.stdout + r.stderr


def say(ok, name, o=''):
    global bad
    bad += not ok; print(f'{"PASS" if ok else "FAIL"} {name}' + ('' if ok else ' | ' + ' '.join(o.split())[-220:]))


ANCHOR = ['anchor', NET, '--targets', os.path.join(REF, 'targets.tsv'), '--root', REF, '--in', 'IN,GND', '--out', 'OUT,GND']
CASES = [('numpy', c) for c in (['ac', *NL], ['spice', 'op', *NL], ['dk', 'op', *NL], ['dk', 'fr', *NL], ['dk', 'bridge', *NL, '--outdir', 'o'], ['os-pick', *NL], ['audit-diff', *NL], ['audit-4b', *NL, '--dsp', 'd'],
                                ['ear', 'a', 'b'], ['curve-check', 'a.lib', 'X', 'x.csv', '--kind', 'diode'], ANCHOR)]
CASES += [('scipy', c) for c in (['os-pick', *NL], ['audit-4b', *NL, '--dsp', 'd'], ['curve-check', 'a.lib', 'X', 'x.csv', '--kind', 'diode'], ['anchor', 'fit-physical', *ANCHOR[1:], '--bounds', 'A=1:2'])]
for mod, args in CASES:
    rc, o = run(mod, args)
    say(rc == 3 and o.strip().splitlines()[-1:] == [f'FAIL {mod} is not installed for this Python: "{sys.executable}" -m pip install {mod}'] and 'Traceback' not in o and o.count('FAIL') == 1, f'{" ".join(args[:2 if args[0] in ("dk", "spice") else 1])} without {mod}: ends with that one line, rc 3', f'rc {rc} {o}')
FIT = os.path.join(os.path.dirname(GMK), 'fit_curve.py')                 # also a script of its own (`fit_curve.py triode x.csv ..`)
for mod in ('numpy', 'scipy'):
    rc, o = run(mod, ['diode', 'x.csv', '--name', 'D', '--src', 's'], FIT)
    say(rc == 3 and o.strip() == f'FAIL {mod} is not installed for this Python: "{sys.executable}" -m pip install {mod}', f'fit_curve.py run directly without {mod}: that one line, rc 3', f'rc {rc} {o}')
rc, o = run('dk_engine', ['dk', 'op', *NL]); say(rc not in (0, 3) and 'pip install' not in o and 'dk_engine' in o, 'control: a missing module of the kit itself is not reported as a pip package', f'rc {rc} {o}')
rc, o = run('scipy', ['dk', 'op', *NL]); say(rc == 0, 'control: dk op needs no scipy and runs without it', f'rc {rc} {o}')
sys.exit(1 if bad else 0)
