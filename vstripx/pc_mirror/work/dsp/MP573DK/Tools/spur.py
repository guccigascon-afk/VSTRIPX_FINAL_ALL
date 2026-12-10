import sys, numpy as np
from scipy.io import wavfile
for p in sys.argv[1:]:
    fs, x = wavfile.read(p); x = np.asarray(x, float); x = x[len(x)//4:]
    w = np.blackman(len(x)); X = np.abs(np.fft.rfft(x * w)); f = np.fft.rfftfreq(len(x), 1/fs)
    db = 20*np.log10(X/X.max() + 1e-20); k0 = np.argmax(X)
    m = np.ones_like(db, bool); m[max(0,k0-40):k0+40] = False; m[:20] = False
    idx = np.argsort(db*m - 300*(~m))[::-1]
    out = [];
    for i in idx:
        if all(abs(i-j) > 40 for j in out): out.append(i)
        if len(out) == 5: break
    print(p.split('\\')[-2], f'f0 {f[k0]:.0f}', ' | '.join(f'{f[i]:.0f}Hz {db[i]:.1f}' for i in out))
