# Real MP566 cut where K is block-triangular: [T1, V1A, V1B, D3/D4] -> TP3 -> [U1, U2] -> TP4 -> [T2, load]. chain.py <MODE> <peak V in> <OS list>
from common import *
import tempfile
st,pk,oss=sys.argv[1],float(sys.argv[2]),[int(x) for x in sys.argv[3].split(',')]; REF=32; d=tempfile.mkdtemp()
def dec(x,os_,delay=0.):
    x=x[-FS*os_:]; X=np.fft.rfft(x)[:FS//2+1]; f=np.arange(len(X)); X=X*np.exp(2j*np.pi*f*delay/(FS*os_)); X[-1]=0; return np.fft.irfft(X,FS)/os_
def op(mode,u,fs):
    u.tofile(d+'/u'); subprocess.run(['/tmp/w/opblock',str(mode),str(fs),d+'/u',d+'/o'],check=True,capture_output=True); return np.fromfile(d+'/o')
sig=[pk*0+0 for _ in MUSIC]
def x(os_): return [pk*wave(n,FS*os_,2*FS) for n in MUSIC]
def full(os_): return kit(opt(st=st),x(os_),FS*os_)
def tp3(os_,lin=''): return kit(opt(o='TP3',load='',st=st,lin=lin),x(os_),FS*os_)
def t2(ys,os_): return kit(opt(i='TP4',st=st),ys,FS*os_)
n=lambda r,y: nmr(r,y-r,FS,music=True)[0]
# two rates: tubes + zeners at oa, op-amp block + T2 at ob (exact FFT resampling, so the filters of a real plugin are not in these numbers)
def up(y,oa,ob):
    N=len(y)//2; y=y[-N:]; Y=np.fft.rfft(y); Z=np.zeros(N*(ob//oa)//2+1,complex); Z[:len(Y)-1]=Y[:-1]; z=np.fft.irfft(Z,N*(ob//oa))*(ob//oa); return np.concatenate([z,z])
T=tp3(REF); Rc=[dec(y,REF) for y in t2([op(0,y,FS*REF) for y in T],REF)]; Rt=[dec(y,REF) for y in T]; del T
print(f'### {st} {pk:g} V. columns:',' | '.join(MUSIC),flush=True)
for oa in (4,8):
    A=tp3(oa)
    for ob in (oa,16,32):
        U=[up(y,oa,ob) for y in A]
        for m in (0,1): print(f'tubes {oa}x, op-amps {ob:2d}x {"ADAA " if m else "plain"}',' '.join(f'{n(r,dec(y,ob,.5*m)):6.1f}' for r,y in zip(Rc,t2([op(m,u,FS*ob) for u in U],ob))),flush=True)
