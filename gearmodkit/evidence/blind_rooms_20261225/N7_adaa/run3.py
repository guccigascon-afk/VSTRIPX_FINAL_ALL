import sys,os,subprocess,numpy as np,tempfile
sys.path.insert(0,'/tmp/w/x10/gearmodkit/kit/tools'); from gmk.ospick import nmr,linear_and_alias,wave,MUSIC
FS=48000; d=tempfile.mkdtemp()
def dec(x,os_,delay=0.):      # last second, exact FFT decimation (all signals are 1 s periodic), delay in samples of the high rate taken out
    x=x[-FS*os_:]; X=np.fft.rfft(x)[:FS//2+1]; f=np.arange(len(X)); X=X*np.exp(2j*np.pi*f*delay/(FS*os_)); X[-1]=0; return np.fft.irfft(X,FS)/os_
def run(mode,os_,name,peak,pole):
    u=peak*wave(name,FS*os_,2*FS); u.tofile(d+'/u'); r=subprocess.run([sys.argv[1],str(mode),str(FS*os_),str(pole),d+'/u',d+'/o'],capture_output=True,text=True,check=True)
    y=np.fromfile(d+'/o'); assert np.isfinite(y).all(),'NaN'; return dec(y,os_,.5 if mode in (1,2) else 0.),float(r.stdout)

def raw(mode,os_,u,env): u.tofile(d+'/u'); subprocess.run([sys.argv[1],str(mode),str(FS*os_),'0',d+'/u',d+'/o'],check=True,capture_output=True,env={**os.environ,**env}); return np.fromfile(d+'/o')
U1=dict(SV='14',SRB='1000',SC='1'); U2={}            # U1 = unity buffer OPA134 (+-14 V), U2 = LT1206 x2.2 (+-12.5 V)
def chain(mode,os_,name,peak):
    u=peak*wave(name,FS*os_,2*FS); y=raw(mode,os_,raw(mode,os_,u,U1),U2); y=dec(y,os_,1. if mode else 0.); return y
def eq(y,os_,n): X=np.fft.rfft(y); f=np.arange(len(X)); return np.fft.irfft(X/np.cos(np.pi*f/(FS*os_))**n,FS)      # the half-sample average of ADAA, undone by a fixed linear filter
for peak in (30.,100.):
    print(f'### two clipping op-amps in series, input peak {peak:g} V. Reference: plain 64x'); print('signal | OS | plain | ADAA both | ADAA both + fixed EQ | lin dB before EQ')
    for name in MUSIC:
        ref=chain(0,64,name,peak)
        for os_ in (2,4,8):
            a,b=chain(0,os_,name,peak),chain(1,os_,name,peak); n=lambda y: nmr(ref,y-ref,FS,music=True)[0]
            print(f'{name:26s} | {os_}x | {n(a):6.1f} | {n(b):6.1f} | {n(eq(b,os_,2)):6.1f} | {linear_and_alias(ref,b-ref,FS)["lin_db"]:+.2f}',flush=True)
