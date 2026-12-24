import sys,os,subprocess,numpy as np,tempfile
sys.path.insert(0,'/tmp/w/x10/gearmodkit/kit/tools'); from gmk.ospick import nmr,linear_and_alias,wave,MUSIC
FS=48000; d=tempfile.mkdtemp()
def dec(x,os_,delay=0.):      # last second, exact FFT decimation (all signals are 1 s periodic), delay in samples of the high rate taken out
    x=x[-FS*os_:]; X=np.fft.rfft(x)[:FS//2+1]; f=np.arange(len(X)); X=X*np.exp(2j*np.pi*f*delay/(FS*os_)); X[-1]=0; return np.fft.irfft(X,FS)/os_
def run(mode,os_,name,peak,pole):
    u=peak*wave(name,FS*os_,2*FS); u.tofile(d+'/u'); r=subprocess.run([sys.argv[1],str(mode),str(FS*os_),str(pole),d+'/u',d+'/o'],capture_output=True,text=True,check=True)
    y=np.fromfile(d+'/o'); assert np.isfinite(y).all(),'NaN'; return dec(y,os_,.5 if mode else 0.),float(r.stdout)
for pole in (0,1):
  for peak in (14.,100.):
    print(f'### pole={pole} | stage input peak {peak:g} V, clean gain 2.2, swing 12.5 V: {20*np.log10(peak*2.2/12.5):.1f} dB into the clip'); print('signal | OS | NMR plain | NMR ADAA out only | NMR ADAA state+out | alias-only: plain, ADAA | lin dB ADAA | ns/sample plain, ADAA')
    for name in MUSIC:
        ref,_=run(0,64,name,peak,pole)
        for os_ in (2,4,8):
            R=[run(m,os_,name,peak,pole) for m in (0,2,1)]; N=[nmr(ref,y-ref,FS,music=True)[0] for y,_ in R]; L=[linear_and_alias(ref,y-ref,FS) for y,_ in R]
            print(f'{name:26s} | {os_}x | {N[0]:6.1f} | {N[1]:6.1f} | {N[2]:6.1f} | {L[0]["alias_nmr"]:6.1f} {L[2]["alias_nmr"]:6.1f} | {L[2]["lin_db"]:+.2f} | {R[0][1]:.0f} {R[2][1]:.0f}',flush=True)
