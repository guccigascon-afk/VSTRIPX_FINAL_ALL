import glob,numpy as np
from scipy.io import wavfile
for p in sorted(glob.glob('./music/*.wav')):
    fs,x=wavfile.read(p); x=x.astype(float); pk=np.abs(x).max(); x/=pk; n=fs*4//10; b=x[:len(x)//n*n].reshape(-1,n); r=10*np.log10((b**2).mean(1)+1e-12)
    a=np.sort(np.abs(x)); q=lambda f:20*np.log10(a[int(f*(len(a)-1))]+1e-9)
    print(p[-16:],f'peak {20*np.log10(pk):.1f} rms re peak {10*np.log10((x**2).mean()):.1f} max400ms {r.max():.1f} p50 {np.median(r):.1f} | |x| 99% {q(.99):.1f} 99.9% {q(.999):.1f}  time above -6dB {np.mean(np.abs(x)>.5)*100:.3f}% above -12: {np.mean(np.abs(x)>.25)*100:.2f}%')
