#!/usr/bin/env python3 -I
# usage: nulltest.py <render_ref> <render_new> [rate]; null of new vs ref (dB re ref rms) + spectral comparison
import sys, subprocess, numpy as np
ref, new = sys.argv[1], sys.argv[2]
rates = [float(a) for a in sys.argv[3:]] or [96000.0]
def run(b, x, rate, args, ch=1):
    p = subprocess.run([b, str(int(rate)), f"channels={ch}"] + args, input=x.astype(np.float32).tobytes(), capture_output=True)
    return np.frombuffer(p.stdout, dtype=np.float32).astype(np.float64)
def sine(f, db, rate, sec=2.0):
    t = np.arange(int(rate*sec))/rate; return 10**(db/20)*np.sin(2*np.pi*f*t)
def prog(rate, db, sec=3.0, seed=1):
    r = np.random.default_rng(seed); n = int(rate*sec); w = r.uniform(-.5,.5,n)
    lp = np.zeros(n); a = 0.05
    from numpy import convolve
    b = a*(1-a)**np.arange(2000); lp = np.convolve(w, b)[:n]
    t = np.arange(n)/rate
    return 10**(db/20)*(0.08*np.sin(2*np.pi*110*t)+0.05*np.sin(2*np.pi*1870*t)+0.6*lp)
def spec_floor(y, f0, rate):
    y = y[len(y)//2:]; w = np.hanning(len(y)); S = np.abs(np.fft.rfft(y*w)); fr = np.fft.rfftfreq(len(y), 1/rate)
    pk = S[np.argmin(abs(fr-f0))]; m = np.ones(len(S), bool)
    for h in range(1, 40): m &= abs(fr-h*f0) > 60
    return 20*np.log10(S[m].max()/pk)
cases = [("sine1k -18 g0", lambda r: sine(1000,-18,r), []),
         ("sine1k -3 gain10", lambda r: sine(1000,-3,r), ["gain=10"]),
         ("sine15k -8 gain10", lambda r: sine(15000,-8,r), ["gain=10"]),
         ("sine50 -8 gain10", lambda r: sine(50,-8,r), ["gain=10"]),
         ("prog 0dB", lambda r: prog(r,0), []),
         ("prog +10 gain10 comp100 drive10", lambda r: prog(r,10), ["gain=10","compression=100","drive=10"]),
         ("prog +10 gain10 timing1", lambda r: prog(r,10), ["gain=10","compression=60","timing=1"])]
for rate in rates:
    print(f"== {rate:.0f} Hz")
    for name, mk, args in cases:
        x = mk(rate); a = run(ref, x, rate, args); b = run(new, x, rate, args)
        n = min(len(a), len(b)); d = a[:n]-b[:n]; s = slice(n//4, n)
        def band(v, lo, hi):
            v = v[s]; V = np.fft.rfft(v*np.hanning(len(v))); fr = np.fft.rfftfreq(len(v), 1/rate)
            return np.sqrt(np.sum(np.abs(V[(fr>=lo)&(fr<hi)])**2)) + 1e-30
        null = 20*np.log10(band(d,20,20000)/band(a,20,20000))
        nullhf = 20*np.log10(band(d,20000,rate/2)/band(a,20,20000))
        extra = ""
        if "sine" in name:
            f0 = float(name.split()[0][4:].replace("k","e3")) if False else {"sine1k":1000,"sine15k":15000,"sine50":50}[name.split()[0]]
            extra = f"  floor ref {spec_floor(a,f0,rate):.1f} new {spec_floor(b,f0,rate):.1f} dBc"
        print(f"{name:34s} null(20-20k) {null:8.1f} dB  HF(>20k) re audio {nullhf:7.1f}{extra}")
