import numpy as np, math
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt
sp = r'C:\Users\batroc\AppData\Local\Temp\claude\s\046217019682\scratchpad'
fs, g = wavfile.read(sp + r'\glide\prod_0.wav'); _, f = wavfile.read(sp + r'\fixed\prod_0.wav')
g = g.astype(float); f = f.astype(float); n = len(g)
tail = slice(n - fs, n)                                   # last 1 s, > 1 s after the switch
null = 20 * math.log10(np.sqrt(np.mean((g[tail] - f[tail]) ** 2)) / np.sqrt(np.mean(f[tail] ** 2)))
print(f'null glide-vs-fixed last 1 s: {null:.1f} dB')
lvl = lambda x: 20 * math.log10(np.sqrt(np.mean(x ** 2)))
print(f'level before switch {lvl(g[fs//2:n//2]):.2f} dBFS-V, after {lvl(g[tail]):.2f}, fixed {lvl(f[tail]):.2f}')
sos = butter(8, 4000, 'hp', fs=fs, output='sos')            # 1 kHz sine: anything > 4 kHz is distortion / zipper
h = sosfiltfilt(sos, g); ref = np.sqrt(np.mean(g[tail] ** 2))
win = slice(n // 2 - fs // 10, n // 2 + fs // 2)              # switch + 0.5 s glide window
steady = slice(fs // 2, n // 2 - fs // 5)
print(f'HF (>4 kHz) peak re signal rms: glide window {20*math.log10(np.abs(h[win]).max()/ref):.1f} dB, steady before {20*math.log10(np.abs(h[steady]).max()/ref):.1f} dB')
