# Real MP566 cut where K is block-triangular: [T1, V1A, V1B, D3/D4] -> TP3 -> [U1, U2] -> TP4 -> [T2, load]. chain.py <MODE> <peak V in> <OS list>
sys_=__import__('sys');sys_.path.insert(0,'/mnt/project-files/audit_2512/adaa/real')
from common import *
import tempfile
st,pk,oss=sys.argv[1],float(sys.argv[2]),[int(x) for x in sys.argv[3].split(',')]; REF=32; d=tempfile.mkdtemp()
def dec(x,os_,delay=0.):
    x=x[-FS*os_:]; X=np.fft.rfft(x)[:FS//2+1]; f=np.arange(len(X)); X=X*np.exp(2j*np.pi*f*delay/(FS*os_)); X[-1]=0; return np.fft.irfft(X,FS)/os_
def op(mode,u,fs):
    u.tofile(d+'/u'); subprocess.run(['/tmp/w/opblock',str(mode),str(fs),d+'/u',d+'/o'],check=True,capture_output=True); return np.fromfile(d+'/o')
# one signal (the worst one), reference 64x: which rate is enough, and which stage needs it
nm=MUSIC[4]; REF=64; W=lambda o:[pk*wave(nm,FS*o,2*FS)]; n=lambda r,y: nmr(r,y-r,FS,music=True)[0]
full=lambda o: kit(opt(st=st),W(o),FS*o)[0]; tp=lambda o: kit(opt(o='TP3',load='',st=st),W(o),FS*o)[0]; t2=lambda y,o: kit(opt(i='TP4',st=st),[y],FS*o)[0]
print(f'### {st} {pk:g} V, {nm}, reference 64x',flush=True)
R=dec(full(REF),REF); Tr=tp(REF); Rt=dec(Tr,REF); Rc=dec(t2(op(0,Tr,FS*REF),REF),REF); print(f'cut chain vs full kit, both 64x: {n(R,Rc):.1f}; TP3 the same: 0',flush=True)
for o in oss:
    A=tp(o); r=[n(R,dec(full(o),o)),n(Rt,dec(A,o))]+[n(Rc,dec(t2(op(m,A,FS*o),o),o,.5*m)) for m in (0,1)]
    z=linear_and_alias(Rt,dec(A,o)-Rt,FS); print(f'{o:2d}x: full kit {r[0]:6.1f} | TP3 {r[1]:6.1f} (level {z["lin_db"]:+.2f} dB {z["lin_deg"]:+.1f} deg, alias {z["alias_nmr"]:.1f} at {z["alias_fc"]:.0f} Hz) | cut chain plain {r[2]:6.1f} | ADAA {r[3]:6.1f}',flush=True)
