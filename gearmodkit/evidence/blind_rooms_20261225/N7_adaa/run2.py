import sys,os,subprocess,numpy as np,tempfile
sys.path.insert(0,'/tmp/w/x10/gearmodkit/kit/tools'); from gmk.ospick import nmr,linear_and_alias,wave,MUSIC
FS=48000; d=tempfile.mkdtemp()
def dec(x,os_,delay=0.):      # last second, exact FFT decimation (all signals are 1 s periodic), delay in samples of the high rate taken out
    x=x[-FS*os_:]; X=np.fft.rfft(x)[:FS//2+1]; f=np.arange(len(X)); X=X*np.exp(2j*np.pi*f*delay/(FS*os_)); X[-1]=0; return np.fft.irfft(X,FS)/os_
def run(mode,os_,name,peak,pole):
    u=peak*wave(name,FS*os_,2*FS); u.tofile(d+'/u'); r=subprocess.run([sys.argv[1],str(mode),str(FS*os_),str(pole),d+'/u',d+'/o'],capture_output=True,text=True,check=True)
    y=np.fromfile(d+'/o'); assert np.isfinite(y).all(),'NaN'; return dec(y,os_,.5 if mode in (1,2) else 0.),float(r.stdout)
R64={}
for peak in (14.,100.):
    print(f'### stage input peak {peak:g} V, {20*np.log10(peak*2.2/12.5):.1f} dB into the clip. NMR against the same reference: 64x, op-amp pole and anti-windup as in the kit, backward Euler'); print('signal | OS | kit-like trapezoid | pole by backward Euler | no pole (static loop) | no pole + ADAA | check of the reference: no pole 64x, kit-like 64x')
    for name in MUSIC:
        ref,_=run(4,64,name,peak,1); q=lambda m,o,p: nmr(ref,run(m,o,name,peak,p)[0]-ref,FS,music=True)[0]; c0,c1=q(0,64,0),q(3,64,1)
        for os_ in (2,4,8): print(f'{name:26s} | {os_}x | {q(3,os_,1):6.1f} | {q(4,os_,1):6.1f} | {q(0,os_,0):6.1f} | {q(1,os_,0):6.1f} | {c0:6.1f} {c1:6.1f}',flush=True)
