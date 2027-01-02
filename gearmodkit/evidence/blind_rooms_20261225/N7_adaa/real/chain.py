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
Rf=[dec(y,REF) for y in full(REF)]; T=tp3(REF); Rt=[dec(y,REF) for y in T]
Rc=[dec(y,REF) for y in t2([op(0,y,FS*REF) for y in T],REF)]
print(f'### {st}, input peak {pk:g} V, P1=P2=1, NMR dB (<= 0 passes), reference {REF}x'); print(f'cut chain without op-amp poles against the full kit circuit, both {REF}x:',' '.join(f'{n(a,b):6.1f}' for a,b in zip(Rf,Rc)),flush=True)
print('signals:',' | '.join(MUSIC)); print('TP3 peak V',' '.join(f'{np.abs(y[-FS*REF:]).max():.2f}' for y in T),flush=True); del T
for o in oss:
    F=full(o); A=tp3(o); print(f'{o}x full kit circuit, plain       ',' '.join(f'{n(r,dec(y,o)):6.1f}' for r,y in zip(Rf,F)),flush=True)
    print(f'{o}x at TP3 only (tubes, zeners)  ',' '.join(f'{n(r,dec(y,o)):6.1f}' for r,y in zip(Rt,A)),flush=True)
    for m in (0,1):
        Y=t2([op(m,y,FS*o) for y in A],o); D=[dec(y,o,.5*m) for y in Y]
        print(f'{o}x cut chain, op-amp block '+('ADAA ' if m else 'plain')+' ',' '.join(f'{n(r,y):6.1f}' for r,y in zip(Rc,D)),flush=True)
    # reference tubes, only the op-amp block at the low rate
