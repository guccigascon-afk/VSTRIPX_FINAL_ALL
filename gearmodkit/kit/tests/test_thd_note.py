#!/usr/bin/env python3
"""audit-4b, THD line per level: harmonics above the ear floor and equal in 4a and 4b = PASS (that is the evidence of a match); every harmonic under
the floor = 'too small to conclude', never PASS; loud harmonics that differ = neither. Evidence frozen with the old text still compares equal.
Usage: python3 -I kit/tests/test_thd_note.py <path/to/gmk.py>"""
import json, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
HERE = os.path.dirname(os.path.abspath(__file__))
GMK = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'tools', 'gmk.py'))
FX = os.path.join(HERE, '..', '..', 'fixtures', 'bridge_suite'); td = tempfile.mkdtemp(prefix='gmk_thdnote_'); fails = []
sys.path.insert(0, os.path.dirname(GMK))
from gmk.dk.setup import dk_setup
from gmk.freeze import compare
def chk(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok: fails.append(name); print(str(info)[-1500:])
try:
    net, lib, mp = (os.path.abspath(os.path.join(FX, f)) for f in ('ce_bjt.net', 'models.lib', 'sync_map.tsv'))
    opt = {'--board': None, '--set': '', '--close': '', '--gnd': '0V,GND', '--map': mp, '--models': lib, '--load': '', '--in': 'IN', '--out': 'OUT', '--rs': '0', '--core': 'on', '--fit': '', '--linearize': '', '--f': '1000', '--ppc': 'auto'}
    S = dk_setup(net, opt); fs = 48000; n = fs // 8; wavs = []
    for i, (lev, h3) in enumerate(((-60, 0), (6, 0), (6, .1))):      # third file: the same level with 10 % of extra H3
        S['model'].set_fs(8 * fs); x = 2 ** .5 * 0.7745966692414834 * 10 ** (lev / 20) * np.sin(2 * np.pi * 1000 / (8 * fs) * np.arange(8 * n))
        y = resample_poly(S['model'].run(x), 1, 8); y += h3 * np.abs(y).max() * np.sin(2 * np.pi * 3000 / fs * np.arange(n))
        wavs.append(os.path.join(td, f'p{i}.wav')); wavfile.write(wavs[-1], fs, y.astype(np.float32))
    r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'audit-4b', net, '--models', lib, '--map', mp, '--gnd', '0V,GND', '--in', 'IN', '--out', 'OUT', '--levels', '-60,6,6', '--product', ','.join(wavs), '--json'],
                       cwd=td, capture_output=True, text=True, encoding='utf-8', timeout=300)
    note = {i: next((l for l in b.splitlines() if l.startswith('THD ')), '') for i, b in enumerate((r.stdout + r.stderr).split('=== 4B vs 4A ORACLE')[1:])}
    js = [l['thd'] for l in json.loads(r.stdout.strip().splitlines()[-1])['levels']]
    chk('quiet level: too small to conclude, not PASS', 'BỎ QUA' in note.get(0, '') and 'KHÔNG phải PASS' in note[0] and js[:1] == ['BỎ QUA'], (note, js, r.stdout, r.stderr))
    chk('loud equal harmonics: PASS, and the line names the loudest one', re.match(r'THD 6 dBu: PASS \(H\d+ -\d+\.\d / -\d+\.\d dBc', note.get(1, '')) and 'quá nhỏ' not in note[1] and js[1:2] == ['PASS'], (note, js))
    chk('loud different harmonics: SỬA, no PASS line', 'PASS' not in note.get(2, '') and js[2:] == ['SỬA'] and r.returncode != 0, (note, js))
    old = 'H2    -12.8 /   -12.8 dBc  (bỏ qua < -60.0)  BỎ QUA\nTHD 6 dBu: BỎ QUA (KHÔNG phải PASS: mức quá nhỏ để kết luận; mọi hài dưới ngưỡng nghe, cần ít nhất một mức có hài trên ngưỡng)\n'
    new = old.split('\n')[0] + '\n' + 'THD 6 dBu: PASS (H2 -12.8 / -12.8 dBc)\n'
    chk('freeze: evidence with the old THD text = the same evidence', compare(old, new)[0] == [], compare(old, new))
    chk('freeze: a changed harmonic is still a drift', compare(old, new.replace('H2    -12.8', 'H2    -14.8'))[0], '')
finally:
    shutil.rmtree(td, ignore_errors=True)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
