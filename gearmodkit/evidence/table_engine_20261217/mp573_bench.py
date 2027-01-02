import sys,os,time,numpy as np

sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
M=R+'../mp573_gate/'
net,op,lv=C['mp573']
def opt(sat=True,line=False,**k):
    s=op['--set'].replace('RLY2?=LO','RLY2?=HI') if line else op['--set']
    return {**B,**op,'--set':s,'--map':M+'docs/sync_map.tsv','--models':M+'spice/models.lib',**k}
def thd(o,f,levels,fs_=96000,sec=4):
    n=int(fs_*sec);t=np.arange(n)/fs_;xs=[amp(l)*np.sin(2*np.pi*f*t) for l in levels]
    ys=oracle_runs(G,net,o,float(fs_),xs);out=[]
    for l,y in zip(levels,ys):
        N=int(fs_*2);y=y[-N:];h=np.abs(np.fft.rfft(y*np.hanning(N)))*4/N;k=lambda j:h[int(round(j*f*2))]
        H=[k(j) for j in range(1,10)];out.append((l,20*np.log10(H[0]/np.sqrt(2)/.7745966692),100*np.sqrt(sum(a*a for a in H[1:]))/H[0],*[20*np.log10(a/H[0]+1e-12) for a in H[1:5]]))
    return out
import tempfile
lv_=list(np.arange(-6,22,1.))
T={}
for f in (20,50,1000): T[f]=thd(opt(),f,lv_,sec=3)
def lev(f,x):
    r=T[f]
    for a,b in zip(r,r[1:]):
        if a[2]<x<=b[2]: return a[0]+(b[0]-a[0])*np.log(x/a[2])/np.log(b[2]/a[2])
    return np.nan
print('muc vao (dBu) de dat THD X, MIC10 trim giua | may that (SOS): 20 Hz +3, 50 Hz +17, 1 kHz +20')
for x in (.1,.2,.3,.4,.5,1,3): print('X=%.1f%%'%x,' '.join('%d Hz %+.1f'%(f,lev(f,x)) for f in T))
# T2 rieng: T1_SAT tat
s=open(M+'docs/sync_map.tsv',encoding='utf8').read().split('\n')
for who in ('T1_SAT','T2_SAT'):
    q=[l for l in s if not l.startswith(who+'\t')];p=f'map_no_{who}.tsv';open(p,'w',encoding='utf8').write('\n'.join(q))
    for f in (20,50):
        try:
            for r in thd(opt(**{'--map':os.path.abspath(p)}),f,(-4,4,12,16),sec=3): print('bo',who,f,'Hz vao %.0f ra %.1f THD %.4f%% H2 %.0f H3 %.0f'%r[:5])
        except SystemExit as e: print(who,e);break
# nghe ra khong: phan H3 tre tu (Rayleigh) ma model khong co
t=np.arange(96000)/96000
for f,d,c in ((20,.08,'Woods VTB1148 +4 dBu'),(50,.04,'Woods'),(20,.4,'+20 dBu so cap, tran'),(50,.07,'AMS 1073 tran +20'),(100,.044,'VTB2291 +22 dBm')):
    x=np.sin(2*np.pi*f*t);e=d/100*np.sin(6*np.pi*f*t);print('%d Hz H3 %.2f%% (%s): NMR %+.0f dB'%(f,d,c,nmr(x,e,96000,music=True)[0]))
