"""inner.py <runner.cpp> <cases> <outer ks> <Ns> <orders> [defs]: solve with N inner steps per outer sample, average with a B-spline kernel of one outer sample, score. Tells how fine the path INSIDE the sample must be."""
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))+'/../lab'); import score as s, numpy as np
src,cases,ks,Ns,orders=sys.argv[1],sys.argv[2].split(','),*[[int(x) for x in a.split(',')] for a in sys.argv[3:6]]; defs=sys.argv[6].split(',') if len(sys.argv)>6 else []
sigs=[s.MUSIC[i] for i in (0,1,2,4)]
import hashlib
for cn in cases:
    ns,A,pot=s.CASES[cn]; exe=s.build(os.path.abspath(src),s.KIT+'/templates',ns,defs); refs=[np.load(f'{s.HERE}/ref/{cn}_{hashlib.md5(t.encode()).hexdigest()[:8]}.npy') for t in sigs]
    for r in sorted({k*N for k in ks for N in Ns}):
        R=s.runs(exe,r,pot,[A*s.wave(t,s.fs*r,s.n) for t in sigs],par=2)
        for k in ks:
            if r%k or r//k not in Ns: continue
            N=r//k
            for o in orders:
                m=[]
                for i,(y,f,c,lat,oo) in enumerate(R):
                    F=np.fft.rfft(y); f_=np.fft.rfftfreq(len(y),1/(s.fs*r)); 
                    F*=np.exp(2j*np.pi*f_*lat/(s.fs*r))/np.maximum(np.sinc(f_/(s.fs*r))**oo,.05)   # own latency and droop of the inner scheme
                    D=1.
                    for _ in range(o): D=D*np.sinc(f_/(s.fs*k))
                    z=np.fft.irfft(F*D,len(y))[::N]; G=np.fft.rfft(z); f2=np.fft.rfftfreq(len(z),1/(s.fs*k)); z=np.fft.irfft(G/np.maximum(np.sinc(f2/(s.fs*k))**o,.05),len(z))
                    d=s.resample_poly(z,1,k); m.append(s.nmr(refs[i][s.w],d[s.w]-refs[i][s.w],s.fs,music=True)[0])
                print(f'{cn:8s} outer {k}x inner {N:2d} (total {r:3d}x) kernel {o}: '+' '.join(f'{v:+7.1f}' for v in m)+f' | fails {sum(x[1] for x in R)} cpu {max(x[2] for x in R):.1f}',flush=True)
