import sys,subprocess,numpy as np,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))+'/../table_engine_20261217')
from common import *;E=HERE
from scipy.signal import butter,sosfilt
fsr=int(os.environ.get('FS','96000'));n=96000;tt=np.arange(n)/fsr;rg=np.random.default_rng(99)
def nz(x): return x/np.abs(x).max()
S={'sine 30':np.sin(2*np.pi*30*tt),'sine 80+7k':.8*np.sin(2*np.pi*80*tt)+.2*np.sin(2*np.pi*7013*tt),
'bass+snare':nz(np.sin(2*np.pi*41*tt)+.9*rg.normal(size=n)/3*np.exp(-((tt+.1)%.3)*30)),
'burst 400':np.sin(2*np.pi*400*tt)*(((tt*4)%1)<.4),
'square 110':nz(sosfilt(butter(4,18000,'lp',fs=fsr,output='sos'),np.sign(np.sin(2*np.pi*110*tt+.1)))),
'white':nz(sosfilt(butter(6,20000,'lp',fs=fsr,output='sos'),rg.normal(size=n)).clip(-3,3)),
'chord':nz(sum(np.sin(2*np.pi*f*h*tt+h*f)/h**1.3 for f in (110,138.6,164.8,220) for h in range(1,30))*(.3+.7*np.exp(-(tt%.5)*5))),
'asym pulse':nz(np.exp(-((tt%(1/90.))*2500))-.0)}
def fr(r,e,N=4096):   # khung 43 ms; muc goc = toan tin hieu (bo khung im lang < -50 dB so voi dinh)
    v=[];pk=np.sqrt(np.mean(r**2))
    for a in range(0,len(r)-N,N//2):
        R=r[a:a+N];
        rm=np.sqrt(np.mean(R**2))
        if rm<pk*10**(-40/20): continue
        # spl cua khung theo muc chung 85 dB
        v.append(nmr(R,e[a:a+N],fsr,spl_loud=85+20*np.log10(rm/pk),music=True)[0])
    return np.array(v)
def run(tag,exe,mid,levels):
    fs_=[];d='atk_'+tag;os.makedirs(d,exist_ok=True);sg=[(s,l) for l in levels for s in S]
    for i,(s,l) in enumerate(sg): (amp(l)*S[s]).tofile(f'{d}/x{i}');fs_+=[f'{d}/x{i}',f'{d}/y{i}']
    g=subprocess.run([exe,str(fsr),*mid,*fs_],capture_output=True,text=True);t=np.array([q.split() for q in g.stdout.split('\n') if q],float)
    print('##',tag,'| ns moi',t[:,0].min(),t[:,0].max(),'ty so %.2f'%(t[:,0].max()/t[:,0].min()),'| Newton %.0f..%.0f'%(t[:,1].min(),t[:,1].max()),'| cot3',t[:,2].max() if t.shape[1]>2 else '-')
    for i,(s,l) in enumerate(sg):
        y=np.fromfile(f'{d}/y{i}').reshape(2,-1)[:,32000:];y=y-y[0].mean();e=y[1]-y[0];f=fr(y[0],e)
        print('%5.1f dBu %-11s NMR dai %+5.0f | khung xau nhat %+5.0f, khung>0: %3.0f%% | null %4.0f | dinh ra %.2f V'%(l,s,nmr(y[0],e,fsr,music=True)[0],f.max(),100*np.mean(f>0),20*np.log10(np.std(e)/np.std(y[0])+1e-15),np.abs(y[0]).max()))
w=sys.argv[1] if __name__=='__main__' else ''
if w=='preamp': run(w,'d_preamp/t/a',['256','d_preamp/b'],(-4,5.2,11))
if w=='jfetdi': run(w,'d_jfetdi/t/a',['512','d_jfetdi/b'],(-6,6,12))
if w=='mp573': run(w,'kn_0.12039/a',[E+'net_mp573_48_32.bin'],(4,18,24,30))
