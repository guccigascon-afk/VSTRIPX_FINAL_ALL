sys_=__import__('sys');sys_.path.insert(0,'/mnt/project-files/audit_2512/adaa/real')
from common import *
import tempfile,time
# chain3.py <MODE> <peak V>: all six signals; tubes+zeners at a, op-amps+T2 at b
st,pk=sys.argv[1],float(sys.argv[2]); REF=32; d=tempfile.mkdtemp()
def dec(x,os_,delay=0.):
    x=x[-FS*os_:]; X=np.fft.rfft(x)[:FS//2+1]; f=np.arange(len(X)); X=X*np.exp(2j*np.pi*f*delay/(FS*os_)); X[-1]=0; return np.fft.irfft(X,FS)/os_
def op(mode,u,fs):
    u.tofile(d+'/u'); subprocess.run(['/tmp/w/opblock',str(mode),str(fs),d+'/u',d+'/o'],check=True,capture_output=True); return np.fromfile(d+'/o')
def up(y,oa,ob):
    if oa==ob: return y
    N=len(y)//2; y=y[-N:]; Y=np.fft.rfft(y); Z=np.zeros(N*(ob//oa)//2+1,complex); Z[:len(Y)-1]=Y[:-1]; z=np.fft.irfft(Z,N*(ob//oa))*(ob//oa); return np.concatenate([z,z])
X=lambda o:[pk*wave(n,FS*o,2*FS) for n in MUSIC]; n=lambda r,y: nmr(r,y-r,FS,music=True)[0]
tp3=lambda o: kit(opt(o='TP3',load='',st=st),X(o),FS*o); t2=lambda ys,o: kit(opt(i='TP4',st=st),ys,FS*o)
Rc=[dec(y,REF) for y in t2([op(0,y,FS*REF) for y in tp3(REF)],REF)]
print(f'### {st} {pk:g} V. columns:',' | '.join(MUSIC),flush=True); C={}
for a,b,m in ((2,8,1),(4,4,0),(4,4,1),(4,8,1),(4,16,1),(8,8,0),(8,8,1),(8,16,1)):
    if a not in C: C[a]=tp3(a)
    v=[n(r,dec(y,b,.5*m)) for r,y in zip(Rc,t2([op(m,up(u,a,b),FS*b) for u in C[a]],b))]
    print(f'tubes {a}x op-amps {b:2d}x {"ADAA " if m else "plain"}',' '.join(f'{q:6.1f}' for q in v),f'| worst {max(v):+.1f}',flush=True)
