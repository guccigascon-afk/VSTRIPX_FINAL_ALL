#!/usr/bin/env python3
"""score.py <runner.cpp> <include dir of gmk_dk_runtime.h> [--k 2,4] [--cases chaos,opclip,diode,mp573p1,mp573] [--defs -DX=1,..] [--cpu] [--all]
GOAL per case: NMR <= 0 dB (worst signal, 0 dBFS), chaos null <= -120 dB, 20 kHz small-signal within 0.1 dB of the 64x solve or no worse than plain at the same rate, fails 0. Reference: plain.cpp at 64x of the kit runtime (cached in ref/)."""
import sys,os,subprocess,hashlib,numpy as np
from concurrent.futures import ThreadPoolExecutor
HERE=os.path.dirname(os.path.abspath(__file__)); KIT=os.environ.get('GMK_KIT','/home/user/w/n7/gearmodkit/kit'); sys.path.insert(0,KIT+'/tools')
from gmk.ospick import wave,nmr,MUSIC
from scipy.signal import resample_poly
CASES={'chaos':('chaos',8.,.5),'opclip':('opclip',12.,.5),'diode':('diode',5.,.5),'mp573p1':('mp573',13.794,1.),'mp573':('mp573',13.794,.5)}
fs=48000;n=fs+4800+2400;w=slice(n-fs-2400,n-2400);REF=64
def arg(k,d): return sys.argv[sys.argv.index(k)+1] if k in sys.argv else d
W=os.environ.get('SCORE_TMP','/tmp/score_%d'%os.getpid()); os.makedirs(W,exist_ok=True); os.makedirs(HERE+'/ref',exist_ok=True)
def build(src,inc,ns,defs=()):
    exe=f'{W}/{os.path.basename(src)}_{ns}_{hashlib.md5((src+inc+str(defs)).encode()).hexdigest()[:6]}'
    r=subprocess.run(['g++','-std=c++17','-O2','-mavx2','-mfma','-fno-access-control','-DGMK_TK_OFF',f'-DNS={ns}',f'-DGEAR="{ns}_dk.h"',*defs,'-I'+inc,'-I'+HERE+'/hdr',src,'-o',exe],capture_output=True,text=True)
    if r.returncode: sys.exit(r.stderr[-3000:])
    return exe
def runs(exe,k,pot,xs,reps=1,par=int(os.environ.get('SCORE_PAR','1'))):
    def one(i):
        a,b=f'{W}/{os.path.basename(exe)}_{k}_{pot}_{i}.i',f'{W}/{os.path.basename(exe)}_{k}_{pot}_{i}.o'; np.asarray(xs[i],float).tofile(a)
        r=subprocess.run([exe,repr(float(fs*k)),str(pot),str(reps),a,b],capture_output=True,text=True)
        if r.returncode: sys.exit(f'runner rc={r.returncode} {r.stderr[-500:]}')
        y=np.fromfile(b); os.remove(a); os.remove(b); f=r.stdout.split(); return y,int(f[0]),float(f[1]),float(f[2]),int(f[3])
    with ThreadPoolExecutor(par) as ex: return list(ex.map(one,range(len(xs))))
def fix(y,k,lat,order):
    """remove the reported latency and the exactly known droop sinc^order of a B-spline kernel (a short FIR does this in a product), then to 48 kHz"""
    if lat or order:
        N=len(y); f=np.fft.rfftfreq(N,1/(fs*k)); G=np.fft.rfft(y)*np.exp(2j*np.pi*f*lat/(fs*k)); G/=np.maximum(np.sinc(f/(fs*k))**order,0.05); y=np.fft.irfft(G,N)
    return resample_poly(y,1,k)
def main():
    src,inc=os.path.abspath(sys.argv[1]),os.path.abspath(sys.argv[2]); ks=[int(x) for x in arg('--k','2,4').split(',')]; defs=[d for d in arg('--defs','').split(',') if d]
    sigs=list(MUSIC) if '--all' in sys.argv else [MUSIC[0],MUSIC[1],MUSIC[2],MUSIC[4]]; print('runner',src,defs,'| signals',' | '.join(s[:14] for s in sigs)); ok=True
    for cn in arg('--cases','chaos,opclip,diode,mp573p1').split(','):
        ns,A,pot=CASES[cn]; exe=build(src,inc,ns,defs); refexe=None; refs=[]
        t20=lambda k:0.001*A*np.sin(2*np.pi*20000*np.arange(n*k)/(fs*k)); mk=lambda s,k:A*wave(s,fs*k,n)
        for tag,x in [(s,None) for s in sigs]+[('t20',None)]:
            p=f'{HERE}/ref/{cn}_{hashlib.md5(tag.encode()).hexdigest()[:8]}.npy'
            if not os.path.exists(p):
                refexe=refexe or build(HERE+'/plain.cpp',KIT+'/templates',ns); y=runs(refexe,REF,pot,[t20(REF) if tag=='t20' else mk(tag,REF)])[0]; assert y[1]==0; np.save(p,resample_poly(y[0],1,REF))
            refs.append(np.load(p))
        t=np.arange(n)/fs; amp=lambda y:20*np.log10(abs(np.sum(y[w]*np.exp(-2j*np.pi*20000*t[w]))))
        px=build(HERE+'/plain.cpp',KIT+'/templates',ns)
        for k in ks:
            x=2*np.pi*15000*np.arange(n*k)/(fs*k); L=[A*np.sin(x),A*np.sin(x)*(1+1e-9)]
            R=runs(exe,k,pot,[mk(s,k) for s in sigs]+[t20(k)]+L); Y=[fix(r[0],k,r[3],r[4]) for r in R]
            m=[nmr(refs[i][w],Y[i][w]-refs[i][w],fs,music=True)[0] for i in range(len(sigs))]; d20=amp(Y[len(sigs)])-amp(refs[-1]); p20=amp(fix(runs(px,k,pot,[t20(k)])[0][0],k,0,0))-amp(refs[-1])
            a,b=R[-2][0][len(R[-2][0])//2:],R[-1][0][len(R[-1][0])//2:]; null=10*np.log10(np.sum((a-b)**2)/np.sum(a**2)+1e-40); fails=sum(r[1] for r in R)
            good=max(m)<=0 and null<=-120 and abs(d20)<=max(0.1,abs(p20)) and fails==0; ok&=good; cpu=''
            if '--cpu' in sys.argv: C=runs(exe,k,pot,[mk(s,k) for s in sigs]+[0.01*mk(sigs[1],k)],reps=3,par=1); cpu=' | CPU % mono '+' '.join(f'{c[2]:.1f}' for c in C[:-1])+f' quiet {C[-1][2]:.1f}'
            print(f'{"PASS" if good else "FAIL"} {cn:8s} {k:2d}x NMR',' '.join(f'{v:+7.1f}' for v in m),f'| 1e-9 null {null:6.0f} dB | 20 kHz {d20:+.3f} dB (plain {p20:+.3f}) | fails {fails}{cpu}',flush=True)
    sys.exit(0 if ok else 1)
if __name__=='__main__': main()
