#!/usr/bin/env python3 -I
import sys,subprocess,numpy as np
fs=96000
def h(y,f):
    y=y[len(y)//2:]; t=np.arange(len(y))/fs; w=np.hanning(len(y)); out=[]
    for k in range(1,10):
        z=abs(np.sum(w*y*np.exp(-2j*np.pi*k*f*t))); out.append(z)
    return [20*np.log10(o/out[0]+1e-30) for o in out[1:]]
for f,L,g in [(20,4,0),(30,4,0),(50,4,0),(50,20,0),(1000,4,0),(1000,20,0),(15000,4,0),(60,10,10),(1000,10,10)]:
    r=[]
    for b in ("/tmp/mps_r3","/tmp/mps_q"):
        subprocess.run([b,str(fs),str(f),str(L),str(g),"/tmp/o.bin"],check=True); r.append(np.fromfile("/tmp/o.bin"))
    a,b=r; n=len(a)//2
    null=20*np.log10(np.sqrt(np.mean((a[n:]-b[n:])**2))/np.sqrt(np.mean(a[n:]**2)))
    ha,hb=h(a,f),h(b,f)
    print(f"{f:6d} Hz {L:3d} dBu g{g:2d} null {null:7.1f} dB | H2 {ha[0]:6.1f}/{hb[0]:6.1f} H3 {ha[1]:6.1f}/{hb[1]:6.1f} dBc")
