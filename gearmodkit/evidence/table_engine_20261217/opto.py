import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from attack import S as ATK,fr
d='opto';open(d+'/a.cpp','w').write(open(HERE+'opto.cpp').read());q=subprocess.run(['g++','-O3','-march=native','-fno-access-control','-std=c++17','-I'+d,d+'/a.cpp','-o',d+'/a'],capture_output=True,text=True);assert q.returncode==0,q.stderr[-600:]
ss=[(s,l) for s in list(MUSIC)+list(ATK) for l in (0,12,24)];ar=[]
for i,(s,l) in enumerate(ss): (amp(l)*(ATK[s] if s in ATK else wave(s,96000,96000))).tofile(f'{d}/x{i}');ar+=[f'{d}/x{i}',f'{d}/y{i}']
t=np.array([a.split() for a in subprocess.run([d+'/a','96000',*ar],capture_output=True,text=True).stdout.split('\n') if a],float)
for l in (0,12,24):
    R=[]
    for i,(s,l2) in enumerate(ss):
        if l2!=l: continue
        y=np.fromfile(f'{d}/y{i}').reshape(2,-1)[:,32000:];y=y-y[0].mean();e=y[1]-y[0];R.append((nmr(y[0],e,96000,music=True)[0],20*np.log10(np.std(e)/np.std(y[0])+1e-15),s,20*np.log10(np.std(y[0])/np.std(np.fromfile(f'{d}/x{i}')[32000:]))))
    j=[i for i,a in enumerate(ss) if a[1]==l];print(f'opto {l:+} dBu: NMR xau nhat {max(R)[0]:+.0f} null te nhat {max(r[1] for r in R):.0f} | nen {min(r[3] for r in R):.1f} dB | moi {t[j,0].min():.0f}..{t[j,0].max():.0f} ns | Newton {t[j,1].min():.0f}..{t[j,1].max():.0f}')
