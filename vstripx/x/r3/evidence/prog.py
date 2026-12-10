import sys,numpy as np
fs=96000;n=fs*4;rng=np.random.default_rng(1);dbu=float(sys.argv[1])
# bass-heavy program: pink noise (-3 dB/oct) + kick-like 50 Hz bursts, scaled to dbu RMS
w=rng.standard_normal(n);W=np.fft.rfft(w);f=np.fft.rfftfreq(n,1/fs);W[1:]/=np.sqrt(f[1:]);W[f<20]=0;W[f>20000]=0;p=np.fft.irfft(W,n)
t=np.arange(n)/fs;k=np.sin(2*np.pi*50*t)*np.exp(-((t%0.5)/0.12))*3*np.std(p);x=p+k
x*=np.sqrt(2)*0.7745966692*10**(dbu/20)/np.sqrt(2)/np.std(x)
x.astype(np.float64).tofile(sys.stdout.buffer)
