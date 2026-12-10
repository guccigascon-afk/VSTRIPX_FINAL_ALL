#!/usr/bin/env python3 -I
# usage: sound_probe.py <render_dir_prefix> ; harmonic/alias/clip measurements at 44.1k, Thang's Ableton settings
import sys, subprocess, numpy as np
pre = sys.argv[1]; rate = 44100
BASE = ["gain=10","compression=0.7","timing=2","scFilter=2","drive=0"]
def run(suf, x, args):
    p = subprocess.run([pre+suf, str(rate), "channels=1"]+args, input=x.astype(np.float32).tobytes(), capture_output=True)
    return np.frombuffer(p.stdout, dtype=np.float32).astype(float)
def tone(f, db, sec=2.0): t=np.arange(int(rate*sec))/rate; return 10**(db/20)*np.sin(2*np.pi*f*t)
def analyze(y, f0):
    y=y[len(y)//2:]; n=len(y); w=np.blackman(n); S=np.abs(np.fft.rfft(y*w)); fr=np.fft.rfftfreq(n,1/rate)
    def pk(f): i=np.argmin(abs(fr-f)); return S[max(0,i-3):i+4].max()
    p1=pk(f0); h=[20*np.log10(pk(k*f0)/p1+1e-30) for k in range(2,6) if k*f0<rate/2]
    m=np.ones(len(S),bool)
    for k in range(1,int(rate/2/f0)+1): m&=abs(fr-k*f0)>40
    spur=20*np.log10(S[m].max()/p1+1e-30); thd=20*np.log10(np.sqrt(sum(10**(x/10) for x in h)) +1e-30) if h else -999
    return thd, h, spur, 20*np.log10(np.max(np.abs(y))+1e-30)
print("Params:", BASE, "(+output as stated)")
for outdb in (0, 11.5):
  print(f"\n=== output={outdb} dB")
  for f0, lvl in [(60,-18),(60,-6),(100,-6),(1000,-18),(1000,-6),(5000,-6),(10000,-6)]:
    row=[]
    for suf in ("_PREONLY","_NODRV","_NOPRE",""):
        y=run(suf, tone(f0,lvl), BASE+[f"output={outdb}"])
        thd,h,spur,pkdb=analyze(y,f0)
        row.append(f"{suf or 'FULL':8s} THD {thd:6.1f} H2 {h[0] if h else 0:6.1f} spur {spur:6.1f} pk {pkdb:5.1f}")
    print(f"{f0:5d} Hz {lvl:4d} dBFS | "+" | ".join(row))
