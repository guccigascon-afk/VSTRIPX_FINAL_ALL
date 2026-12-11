# Render MP573Engine product (mp573_render.exe) at host fs to volt-unit WAVs for gmk audit-4b --product.
# usage: python render4b.py <exe> <outdir> <fs> <mode> <gainIdx> <fit 0|1> <f_hz> <lev_dBu,...> [sec]
import sys, os, math, subprocess, numpy as np
from scipy.io import wavfile
exe, od, fs, mode, gi, fit, f = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6], float(sys.argv[7])
levs = sys.argv[8].split(','); sec = float(sys.argv[9]) if len(sys.argv) > 9 else 1.0
V = 0.7746 * 10 ** (22 / 20) * math.sqrt(2)          # Engine::voltsPerUnit
os.makedirs(od, exist_ok=True)
n = int(round(sec * fs))
for lv in levs:
    x = math.sqrt(2) * 0.7745966692414834 * 10 ** (float(lv) / 20) * np.sin(2 * math.pi * f * np.arange(n) / fs)
    fi, fo = os.path.join(od, f'in_{lv}.f64'), os.path.join(od, f'out_{lv}.f64')
    (x / V).astype('<f8').tofile(fi)
    r = subprocess.run([exe, str(fs), mode, gi, os.environ.get('TRIM','0'), fi, fo, '512', fit], capture_output=True, text=True)
    print(lv, r.stderr.strip())
    y = np.fromfile(fo, '<f8') * V
    wavfile.write(os.path.join(od, f'prod_{lv}.wav'), fs, y.astype(np.float32))
