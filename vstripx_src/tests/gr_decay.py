# LA502-only release: loud 1 kHz burst, then quiet probe tone; envelope gain vs time -> time to recover 63% / 90% of GR.
import subprocess, sys, numpy as np
R = sys.argv[1]; RATE = 96000; comp = sys.argv[2]; f = 1000
def render(x):
    a = [R, str(RATE), 'channels=1', f'compression={comp}', 'byMp573=1', 'byMu524=1', 'byTs500=1', 'byDriver=1', 'byLa502=0', 'quality=1'] + sys.argv[3:]
    return np.frombuffer(subprocess.run(a, input=x.astype(np.float32).tobytes(), capture_output=True).stdout, dtype=np.float32)
t = np.arange(int(RATE*8)) / RATE
tb = 4.0                                        # burst 0..4 s at -10 dBFS, probe -50 dBFS after
amp = np.where(t < tb, 10**(-10/20), 10**(-50/20))
x = amp * np.sin(2*np.pi*f*t)
y = render(x); n = len(y); t = t[:n]; x = x[:n]
ref = render(10**(-50/20)*np.sin(2*np.pi*f*t))  # probe alone = small-signal gain
w = int(RATE*0.02); k = np.hanning(w)
def env(s): return np.sqrt(np.convolve(s.astype(np.float64)**2, k/k.sum(), 'same')*2)
g0 = np.mean(env(ref)[int(RATE*6):int(RATE*7)]) / (10**(-50/20))
gr = lambda i: -20*np.log10(env(y)[i] / 10**(-50/20) / g0 + 1e-12)
ei = env(y) / 10**(-50/20) / g0
i0 = int(RATE*tb); gr_t = -20*np.log10(ei[i0:] + 1e-12)
gstart = gr_t[int(RATE*0.03)]; gend = np.mean(gr_t[int(RATE*3.5):int(RATE*3.9)])
print(f'GR at 30 ms after burst {gstart:.2f} dB, residual at 3.5-3.9 s {gend:.2f} dB')
for frac in (0.5, 0.37, 0.1):
    thr = gend + (gstart-gend)*frac
    j0 = int(RATE*0.03); idx = j0 + np.argmax(gr_t[j0:] < thr)
    print(f'GR falls to {frac*100:.0f}% of step ({thr:.2f} dB) after {1000*(idx-j0)/RATE:.0f} ms')
