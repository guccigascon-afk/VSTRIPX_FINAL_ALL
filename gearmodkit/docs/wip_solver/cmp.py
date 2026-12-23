import numpy as np,sys,subprocess,os
def load(p): return np.fromfile(p,dtype='<f4').reshape(-1,2).astype(float)
def null(a,b,skip=4800):
    r=0
    out=[]
    for c in (0,1):
        x=a[skip:,c];y=b[skip:,c]; out.append(10*np.log10(np.mean((x-y)**2)/max(np.mean(y**2),1e-30)+1e-20))
    return max(out)
def harm(a,f,sr=48000,skip=None):
    n=int(sr/np.gcd(int(sr),int(f)));  n=n*max(1,24000//n)
    x=a[-n:,0]; X=np.abs(np.fft.rfft(x*1.0))/n*2; k=int(round(f*n/sr))
    H=[20*np.log10(X[k*h]/X[k]+1e-12) if k*h<len(X) else None for h in range(2,6)]
    m=np.ones(len(X),bool); m[0]=False
    for h in range(1,len(X)//k+1): m[k*h]=False
    alias=10*np.log10(np.sum(X[m][:int(20000*n/sr)]**2)/X[k]**2+1e-24)
    return H,alias
