#!/usr/bin/env python3
"""0.14.1 audit-4b --band: a product error above the band (22 kHz spur, -45 dBc) is not a defect at the default --band 20000
(null PASS, no `=> SỬA` line from the diagnostic), but IS with --band 0 (rc != 0). A 5 kHz in-band spur still FAILs at 20000.
Usage: python3 -I kit/tests/test_audit_band.py <path/to/gmk.py>"""
import os, shutil, subprocess, sys, tempfile
import numpy as np
from scipy.io import wavfile
GMK = os.path.abspath(sys.argv[1]); td = tempfile.mkdtemp(prefix='gmk_band_'); fails = []
try:
    with open(os.path.join(td, 't.net'), 'w') as fh:
        fh.write('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\n')
    fs = 48000; t = np.arange(fs) / fs; a = np.sqrt(2) * 0.7745966692414834 * 0.5
    def wav(name, f_spur):
        wavfile.write(os.path.join(td, name), fs, (a * np.sin(2 * np.pi * 1000 * t) + a * 10 ** (-45 / 20) * np.sin(2 * np.pi * f_spur * t)).astype(np.float32))
    wav('hf.wav', 22000); wav('lf.wav', 5000)
    def run(w, *extra):
        return subprocess.run([sys.executable, '-I', GMK, 'audit-4b', 't.net', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--product', w, '--level', '0', '--allow-quiet', *extra], cwd=td, capture_output=True, text=True, timeout=180)
    r = run('hf.wav')
    if r.returncode != 0 or '=> SỬA' in r.stdout: fails.append('22 kHz spur at default band must PASS without a `=> SỬA` line\n' + r.stdout[-400:])
    if run('hf.wav', '--band', '0').returncode == 0: fails.append('--band 0: the 22 kHz spur must FAIL (full band)')
    if run('lf.wav').returncode == 0: fails.append('5 kHz in-band spur must FAIL at --band 20000')
    rj = run('hf.wav', '--json')
    if not rj.stdout.strip().splitlines()[-1].startswith('{"pass": true'): fails.append('--json last line\n' + rj.stdout[-200:])
finally:
    shutil.rmtree(td, ignore_errors=True)
print('FAIL:\n' + '\n'.join(fails) if fails else 'PASS (--band 20000 default, --band 0, in-band spur, --json)')
sys.exit(1 if fails else 0)
