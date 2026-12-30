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
# where the rest comes from at 8x: ideal input (64x tubes, exact decimation to b) into the op-amp block at b, against tubes at 8x into a 64x op-amp block
def rs(y,oa,ob):
    N=FS*oa; Y=np.fft.rfft(y[-N:]); M=FS*ob; Z=np.zeros(M//2+1,complex); k=min(len(Y),len(Z))-1; Z[:k]=Y[:k]; z=np.fft.irfft(Z,M)*(ob/oa); return np.concatenate([z,z])
Tr=tp(REF); Rc=dec(t2(op(0,Tr,FS*REF),REF),REF); A8=tp(8)
q=lambda y,o,m: n(Rc,dec(t2(op(m,y,FS*o),o),o,.5*m))
print(f'### {st} {pk:g} V {nm}, ref 64x | tubes 8x + op-amps 8x ADAA {q(A8,8,1):.1f} | tubes 64x + op-amps 8x ADAA {q(rs(Tr,REF,8),8,1):.1f} | tubes 64x + op-amps 8x plain {q(rs(Tr,REF,8),8,0):.1f} | tubes 8x + op-amps 64x {q(rs(A8,8,REF),REF,0):.1f}',flush=True)
