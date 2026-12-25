import sys,os,subprocess,numpy as np
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/home/user/w/n7/gearmodkit/kit/tools')
from gmk.ospick import wave,nmr,MUSIC
from scipy.signal import resample_poly
exe,vin,lev=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]); fs=48000;n=fs+4800+2400;w=slice(n-fs-2400,n-2400)
sigs=[MUSIC[0],MUSIC[1],MUSIC[2],MUSIC[4]]; T='tmp/'; os.makedirs(T,exist_ok=True)
def run(a):
    k,s=a; u=T+f'sp_{os.path.basename(exe)}_{k}_{sigs.index(s)}_{lev}'; (vin*10**(lev/20)*wave(s,fs*k,n)).tofile(u+'.i')
    r=subprocess.run(['./'+exe,str(fs*k),u+'.i',u+'.o'],capture_output=True,text=True); y=np.fromfile(u+'.o'); os.remove(u+'.i'); os.remove(u+'.o'); return y,r.stdout.split()
R=64; ks=[2,4,8,16,32,R]
with ThreadPoolExecutor(4) as ex: J=[(k,s) for k in ks for s in sigs]; Y=dict(zip(J,ex.map(run,J)))
dec=lambda y,k: resample_poly(y,1,k)[w]
def kern(y,r,order):                       # B-spline kernel of width r samples, order times, sampled every r; then exact inverse droop up to 20 kHz
    z=y.copy(); 
    for _ in range(order): z=np.convolve(z,np.ones(r)/r)[(r-1)//2:][:len(y)]      # box
    return z
print(exe,'level',lev,'NMR dB, ref',R,'x | signals',[s[:14] for s in sigs])
for k in ks[:-1]: print(f'{k:3d}x plain            ',' '.join(f'{nmr(dec(Y[(R,s)][0],R),dec(Y[(k,s)][0],k)-dec(Y[(R,s)][0],R),fs,music=True)[0]:+8.1f}' for s in sigs),' cpu',' '.join(Y[(k,s)][1][1] for s in sigs),'fails',[Y[(k,s)][1][0] for s in sigs])
for k in (2,4,8):
    r=R//k
    for o in (0,1,2,4):
        row=[]
        for s in sigs:
            y=Y[(R,s)][0]; ref=dec(y,R)
            if o==0: z=y[::r]
            else:
                N=len(y); F=np.fft.rfft(y); f=np.fft.rfftfreq(N,1/(fs*R)); Hk=np.sinc(f/(fs*k))**o; z=np.fft.irfft(F*Hk,N)[::r]
                G=np.fft.rfft(z); f2=np.fft.rfftfreq(len(z),1/(fs*k)); G/=np.maximum(np.sinc(f2/(fs*k))**o,0.05); z=np.fft.irfft(G,len(z))
            row.append(nmr(ref,dec(z,k)-ref,fs,music=True)[0])
        print(f'{k:3d}x exact ODE, kernel {o}',' '.join(f'{v:+8.1f}' for v in row))
