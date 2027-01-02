# lowest oversampling per level and knob, synthetic + real music. No plugin shell: same DK core at 48k*os (1x,2x,4x,8x) against 16x; resampling by scipy (cleaner than the product's filters)
import sys,glob; sys.path.insert(0,'../table_engine_20261217')
from common import *
from scipy.signal import resample_poly
from scipy.io import wavfile
import scipy.signal as ss, json
n=72000; w=slice(n-48000-2400,n-2400)
REAL={}
for p in sorted(glob.glob('./music/*.wav')):
    a=wavfile.read(p)[1].astype(float); a/=abs(a).max(); e=np.convolve(a**2,np.ones(48000),'valid')[::4800]; i=int(np.argmax(e))*4800; i=max(0,i-21600); REAL[os.path.basename(p)[:5]]=a[i:i+n]/abs(a[i:i+n]).max()
SIG={m.split()[0]+('1' if 'solo' in m else ''):(lambda m=m:(lambda k:wave(m,48000*k,n)))() for m in (*MUSIC,)}
SIG['sine5k']=lambda k:wave('5 kHz sine',48000*k,n); SIG['sine15k']=lambda k:np.sin(2*np.pi*15013*np.arange(n*k)/(48000*k))
for q in REAL: SIG[q]=(lambda q:(lambda k:resample_poly(REAL[q],k,1,window=('kaiser',12.)) if k>1 else REAL[q]))(q)
X={(s,k):SIG[s](k) for s in SIG for k in (1,2,4,8,16)}
def dn(y,k): return resample_poly(y,1,k,window=('kaiser',12.)) if k>1 else y
def run(name,net,op,levels,oss=(1,2,4,8)):
    o={**B,**op}; res={}
    cs=[(s,l) for s in SIG for l in levels]
    def R_(k):
        ys=oracle_runs(G,net,o,48000.*k,[amp(l)*X[s,k] for s,l in cs],False)
        return None if ys is None else [dn(y,k)[w] for y in ys]
    ref=R_(16)
    if ref is None: print(name,'oracle fail');return
    print(f'## {name}',flush=True)
    for k in oss:
        ys=R_(k)
        if ys is None: print(k,'x fail');continue
        v={c:nmr(r,y-r,48000,music=True)[0] for c,r,y in zip(cs,ref,ys)}
        for l in levels:
            m=lambda S:max((v[s,l],s) for s in S)
            a=m([s for s in SIG if s not in REAL and 'sine' not in s]);b=m(REAL);c=m(['sine5k']);d=m(['sine15k'])
            print(f'{k}x {l:+5.1f} dBu | synth {a[0]:6.1f} {a[1]:9s} | real {b[0]:6.1f} {b[1]:6s} | 5k {c[0]:6.1f} | 15k {d[0]:6.1f}',flush=True)
if __name__=='__main__':
    M='../../../mp573_gate/'; LV=(-24,-18,-12,-6,0,6)
    sm={'--map':BS+'sync_map.tsv','--models':BS+'models.lib'}
    j,jo,_=C['jfetdi']; mp,mo,_=C['mp573']; mo={**mo,'--map':M+'docs/sync_map.tsv','--models':M+'spice/models.lib'}
    jobs=[('jfetdi P1=.5',j,jo,LV),('jfetdi P1=1',j,{**jo,'--set':'SW1=LO,P1=1'},LV),('ce_bjt',BS+'ce_bjt.net',sm,LV),('jfet_cs',BS+'jfet_cs.net',sm,LV),('xfmr_amp',BS+'xfmr_amp.net',sm,LV),
     ('triode P1=.5',BS+'triode_12ax7.net',{**sm,'--set':'P1=0.5'},(*LV,12,22)),('opto',BS+'opto_comp.net',sm,(*LV,12,22)),('preamp7',*C['preamp'][:2],LV)]
    line={**mo,'--set':mo['--set'].replace('RLY2?=LO','RLY2?=HI')}
    jobs+=[('MP573 LINE P2=.12',mp,line,(4,10,16,22,28)),('MP573 LINE P2=.5',mp,{**line,'--set':line['--set'].replace('0.12039','0.5')},(4,10,16,22)),('MP573 MIC P2=.12',mp,mo,(4,10,16,22))]
    for q in jobs[int(sys.argv[1])::2]:
        try: run(*q)
        except SystemExit as e: print(q[0],'ERR',e,flush=True)
