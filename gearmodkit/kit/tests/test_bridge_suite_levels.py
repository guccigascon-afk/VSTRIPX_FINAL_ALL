#!/usr/bin/env python3
"""tools/extra/bridge_suite.py: every circuit gets a full scale (--vfs-out) that fits its output.
Why: without it 1.0 = 1 V, and the plugin clamps its output at +-16 full scales (CompRuntime.h): xfmr_amp (28 V peak) and triode_12ax7 (26 V peak) were cut at
16 V and the suite blamed the model (null -14.8 / -15.4 dB; with room about -95 dB).
Usage: test_bridge_suite_levels.py [path/to/gmk.py]"""
import contextlib, csv, io, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, '..', 'tools', 'gmk.py')
sys.path.insert(0, os.path.join(os.path.dirname(GMK), 'extra'))
import bridge_suite as B
fails = []
def chk(name, cond, detail=''):
    print(f'  {"PASS" if cond else "FAIL"}  {name}' + ('' if cond else f' :: {str(detail)[-600:]}'))
    if not cond: fails.append(name)
class R: returncode, stdout, stderr = 1, '', ''
def flags(name):
    """The --vfs-out the suite really hands to `dk bridge` for this circuit (nothing is built)."""
    seen, real = [], B.run
    B.run = lambda cmd, **k: (seen.append(cmd), R)[1]
    try:
        with contextlib.redirect_stdout(io.StringIO()): B.main(["--only", name])
    finally: B.run = real
    c = next(c for c in seen if 'bridge' in c); return float(c[c.index('--vfs-out') + 1]) if '--vfs-out' in c else 1.0
def peak(name):
    """Peak output voltage at the hottest level of the suite, from ngspice (fundamental)."""
    i_, o_, st, levs = B.SUITE[name][:4]; n = lambda f: os.path.join(B.FX, f)
    r = subprocess.run([sys.executable, '-I', GMK, 'spice', 'thd', n(name + '.net'), '--models', n('models.lib'), '--map', n('sync_map.tsv'), '--in', i_, '--out', o_, '--gnd', '0V,GND',
                        *(['--set', st] if st else []), '--levels', levs.split(',')[-1], '--f', '1000'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    rows = list(csv.DictReader(l for l in r.stdout.splitlines() if l[:1] != '#'))
    return 0.7746 * 10 ** (float(rows[-1]['out_dbu']) / 20) * 2 ** .5 if rows else None
if not B.shutil.which('ngspice') and not B.shutil.which('ngspice_con'): print('SKIP: ngspice not installed'); sys.exit(0)
with ThreadPoolExecutor(5) as ex: peaks = dict(zip(B.SUITE, ex.map(peak, B.SUITE)))
for name, v in peaks.items():
    fs = flags(name); chk(f'{name}: {v if v is None else round(v, 2)} V peak fits a full scale of {fs:g} V', v is not None and v <= fs)
    chk(f'{name}: the full scale is not out of proportion (peak above -20 dBFS)', v is not None and v >= fs / 10)
print('\n=> ' + (f'FAIL ({len(fails)}): ' + ', '.join(fails) if fails else 'PASS')); sys.exit(1 if fails else 0)
