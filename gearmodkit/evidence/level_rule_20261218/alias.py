# split error of 1x/2x into linear part (small-signal transfer, bilinear warping) and alias/nonlinear part
from grid import *
import sys
M='../../../mp573_gate/'; sm={'--map':BS+'sync_map.tsv','--models':BS+'models.lib'}
j,jo,_=C['jfetdi']; mp,mo,_=C['mp573']; mo={**mo,'--map':M+'docs/sync_map.tsv','--models':M+'spice/models.lib'}; line={**mo,'--set':mo['--set'].replace('RLY2?=LO','RLY2?=HI')}
jobs=[('MP573 LINE P2=.12 (0 dBFS=+22)',mp,line,(16,22)),('MP573 LINE P2=.5',mp,{**line,'--set':line['--set'].replace('0.12039','0.5')},(4,10,16)),('MP573 MIC P2=.12',mp,mo,(4,16,22)),
('jfetdi P1=.5 (0 dBFS=-0.8)',j,jo,(-6.8,-.8,5.2)),('jfetdi P1=1',j,{**jo,'--set':'SW1=LO,P1=1'},(-6.8,-.8,5.2)),('triode',BS+'triode_12ax7.net',{**sm,'--set':'P1=0.5'},(-.8,5.2,16,22))]
rng=np.random.default_rng(3)
def probe(k):  # periodic multisine 20-23k, -60 dBu: transfer at fs 48k
    f=np.arange(20,23500,2); ph=rng_ph[:len(f)]; S=np.zeros(24000*k//2+1,complex); S[f//2]=np.exp(1j*ph)*k; x=np.fft.irfft(S,24000*k); return np.tile(x,3)
rng_ph=rng.uniform(0,2*np.pi,20000)
for name,net,op,levels in jobs:
    o={**B,**op}; pk=np.abs(probe(1)).max()
    def small(k):
        y=oracle_runs(G,net,o,48000.*k,[amp(-50)*probe(k)/pk])[0]; return np.fft.rfft(dn(y,k)[-36000:-12000]) if False else np.fft.rfft(dn(y,k)[24000:48000])
    H={k:small(k) for k in (1,2,4,16)}; ff=np.arange(12001)*2.
    print('##',name)
    cs=[(s,l) for s in SIG for l in levels]
    R_=lambda k:[dn(y,k) for y in oracle_runs(G,net,o,48000.*k,[amp(l)*X[s,k] for s,l in cs])]
    ref=R_(16); g=np.arange(20,23500,2)//2
    for k in (1,2,4):
        c=H[16][g]/H[k][g]; at=lambda f:c[np.argmin(abs(ff[g]-f))]
        print(f' {k}x linear error (16x/{k}x):',' '.join(f'{f/1000:g}k {20*np.log10(abs(at(f))):+.2f}dB/{np.degrees(np.angle(at(f))):+.1f}deg' for f in (1000,5000,10000,15000,18000,20000)))
        ys=R_(k); F=np.fft.rfftfreq(n,1/48000.); cc=np.interp(F,ff[g],abs(c))*np.exp(1j*np.interp(F,ff[g],np.unwrap(np.angle(c))))
        for l in levels:
            row={}
            for (s,l2),r,y in zip(cs,ref,ys):
                if l2!=l: continue
                z=np.fft.irfft(np.fft.rfft(y)*cc,n); row[s]=(nmr(r[w],(y-r)[w],48000,music=True)[0],nmr(r[w],(z-r)[w],48000,music=True)[0])
            f=lambda S,i:'%6.1f %-8s'%max((row[s][i],s) for s in S)
            sy=[s for s in SIG if s not in REAL and 'sine' not in s]
            print(f'  {k}x {l:+5.1f} dBu synth total {f(sy,0)} alias-only {f(sy,1)} | real total {f(REAL,0)} alias-only {f(REAL,1)} | 15k alias-only {row["sine15k"][1]:.1f}',flush=True)
