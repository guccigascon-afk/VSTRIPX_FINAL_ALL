#!/usr/bin/env python3 -I
import sys, subprocess, numpy as np
ref,new=sys.argv[1],sys.argv[2]; rate=float(sys.argv[3]); lvl=float(sys.argv[4]) if len(sys.argv)>4 else -30
args=sys.argv[5:]
def run(b,x):
    p=subprocess.run([b,str(int(rate)),"channels=1"]+args,input=x.astype(np.float32).tobytes(),capture_output=True); return np.frombuffer(p.stdout,dtype=np.float32).astype(float)
for f in [100,1000,5000,10000,15000,20000,25000,30000,40000]:
    n=int(rate*1.0); t=np.arange(n)/rate; x=10**(lvl/20)*np.sin(2*np.pi*f*t)
    a=run(ref,x)[n//2:]; b=run(new,x)[n//2:]; tt=t[n//2:]
    def ph(y): z=np.sum(y*np.exp(-2j*np.pi*f*tt)); return z
    za,zb=ph(a),ph(b)
    print(f"{f:6d} Hz  gain diff {20*np.log10(abs(zb)/abs(za)):7.3f} dB  phase diff {np.degrees(np.angle(zb/za)):7.2f} deg  (ref {20*np.log10(abs(za)*2/len(a)/10**(lvl/20)):6.2f} dB)")
