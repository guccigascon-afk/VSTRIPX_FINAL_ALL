# kit NMR against published hearing thresholds: Lehtonen et al. JASA 132(4) 2012, trivial sawtooth, 44.1 kHz, 60 dB SPL; aliased parts above f0 attenuated by A dB, below f0 by B dB = just inaudible
import sys; sys.path.insert(0,'../table_engine_20261217')
from common import *
fs_=44100;N=fs_;t=np.arange(N)/fs_
for f,Ab,Be in zip((415,932,1480,2093,3136,3951),(0,19,26,27,32,41),(0,3,6,11,12,11)):
    r=np.zeros(N);e=np.zeros(N);e0=np.zeros(N)
    for k in range(1,400):
        a=1/k;fr=f*k
        if fr<fs_/2: r+=a*np.sin(2*np.pi*fr*t);continue
        g=fr%fs_;s=1
        if g>fs_/2: g=fs_-g;s=-1
        if g<1: continue
        at=Ab if g>f else Be
        c=s*a*np.sin(2*np.pi*g*t);e0+=c;e+=c*10**(-at/20)
    q=lambda x:nmr(r,x,fs_,spl_loud=60.,music=True)
    print(f'f0 {f:5d}: kit NMR of raw alias {q(e0)[0]:+6.1f} dB | at the published threshold {q(e)[0]:+6.1f} dB @ {q(e)[1]:.0f} Hz | alone at 85 dB SPL {nmr(r,e,fs_,music=True)[0]:+.1f}')
