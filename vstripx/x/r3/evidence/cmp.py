import sys,numpy as np
a=np.fromfile(sys.argv[1]);b=np.fromfile(sys.argv[2]);f0=float(sys.argv[3]);fs=96000;s=slice(len(a)//2,None)
n=20*np.log10(np.sqrt(np.mean((a[s]-b[s])**2))/np.sqrt(np.mean(b[s]**2)))
def h(y):
  y=y[s];w=np.hanning(len(y));Y=np.abs(np.fft.rfft(y*w));f=np.fft.rfftfreq(len(y),1/fs);i=lambda F:Y[np.argmin(abs(f-F))];return [round(20*np.log10(i(f0*k)/i(f0)+1e-30),1) for k in range(2,6) if f0*k<fs/2]
print(f"null {n:7.1f} dB  H2-5 {h(a)}")
