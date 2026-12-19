import subprocess, sys, numpy as np
R = sys.argv[1]; RATE = 96000
def run(freq, dbfs, comp, secs=6.0, extra=()):
    t = np.arange(int(RATE*secs)) / RATE
    x = (10**(dbfs/20) * np.sin(2*np.pi*freq*t)).astype(np.float32)
    args = [R, str(RATE), 'channels=1', f'compression={comp}', 'byMp573=1', 'byMu524=1', 'byTs500=1', 'byDriver=1', 'byLa502=0', 'quality=1'] + list(extra)
    r = subprocess.run(args, input=x.tobytes(), capture_output=True)
    y = np.frombuffer(r.stdout, dtype=np.float32)
    n = len(y)
    seg = y[int(n*0.75):]; sx = x[int(n*0.75):len(y)][:len(seg)]
    return 20*np.log10(np.sqrt(np.mean(seg.astype(np.float64)**2))/np.sqrt(np.mean(sx.astype(np.float64)**2)) + 1e-30), r.stderr.decode()[-120:]
lvl = float(sys.argv[2]); comp = float(sys.argv[3])
g_lin = {f: run(f, -60, comp)[0] for f in (1000, 10000, 20000)}   # small-signal gain (no compression)
for f in (1000, 10000, 20000):
    g, _ = run(f, lvl, comp)
    print(f'{f:6d} Hz  gain@{lvl:g} dBFS {g:+7.2f} dB   small-signal {g_lin[f]:+7.2f} dB   GR {g_lin[f]-g:5.2f} dB')
