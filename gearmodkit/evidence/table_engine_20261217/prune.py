import sys,re,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from attack import S as ATK
net,op,lv=C['mp573'];src=open(net,encoding='utf8').read().split('\n');O={**B,**op}
TM=r'''#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
#include <ctime>
int main(int c,char**v){ for(int a=2;a+1<c;a+=2){gmkdk::Model m;FILE*f=fopen(v[a],"rb");std::vector<double>x;double u;while(fread(&u,8,1,f)==1)x.push_back(u);fclose(f);std::vector<double>y(x.size());double b=1e9;for(int r=0;r<3;++r){m.prepare(*orc::configs[0],atof(v[1]),nullptr);timespec s,e;clock_gettime(CLOCK_MONOTONIC,&s);for(size_t n=0;n<x.size();++n)y[n]=m.process(x[n]);clock_gettime(CLOCK_MONOTONIC,&e);b=std::min(b,(e.tv_sec-s.tv_sec)*1e9+(e.tv_nsec-s.tv_nsec));}f=fopen(v[a+1],"wb");fwrite(y.data(),8,y.size(),f);fclose(f);printf("%g %d %d\n",b/x.size(),m.ns,(int)m.fails);}}'''
sg=[(s,l) for s in (MUSIC[0],MUSIC[2],MUSIC[3],MUSIC[4]) for l in (4,18)]+[('sine 30',18),('bass+snare',18)]
for i,(s,l) in enumerate(sg): (amp(l)*(ATK[s] if s in ATK else wave(s,96000,96000))).tofile(f'x{i}')
def run(drop):
    L=[l for l in src if not (l.split() and l.split()[0] in drop)];open('MP573_R2.net','w',encoding='utf8').write('\n'.join(L));os.makedirs('b',exist_ok=True);q=emit_cmd(G,'MP573_R2.net',O,'b')
    if q.returncode: return None,q.stderr[-150:]
    open('b/a.cpp','w').write(TM);q=subprocess.run(['g++','-O3','-march=native','-fno-access-control','-std=c++17','-Ib','b/a.cpp','-o','b/a'],capture_output=True,text=True);assert q.returncode==0,q.stderr[-400:]
    g=subprocess.run(['taskset','-c','1','b/a','96000',*[z for i in range(len(sg)) for z in (f'x{i}',f'y{i}')]],capture_output=True,text=True);t=np.array([l.split() for l in g.stdout.split('\n') if l],float);return t,[np.fromfile(f'y{i}')[32000:] for i in range(len(sg))]
t0,ref=run(());print('day du: trang thai',int(t0[0,1]),'ns %.0f..%.0f'%(t0[:,0].min(),t0[:,0].max()),flush=True)
def sc(y): 
    r=[]
    for a,b in zip(ref,y): a=a-a.mean();b=b-b.mean();g=b@a/(a@a);r.append((nmr(a,b-a,96000,music=True)[0],20*np.log10(np.std(b-a)/np.std(a)+1e-15),20*np.log10(abs(g))))
    return max(x[0] for x in r),max(x[1] for x in r),max(abs(x[2]) for x in r)
val=lambda s:float(re.match(r'([\d.]+)',s.replace('n','.') if re.fullmatch(r'\d+n\d+',s) else s).group(1))*(1e-9 if 'n' in s else 1e-12 if 'p' in s else 1e-6)
caps=[(l.split()[0],l.split()[2]) for l in src if len(l.split())>3 and l.split()[1]=='C'];ok=[]
for n,v in caps:
    t,y=run((n,))
    if t is None: print(n,v,'loi',y);continue
    s=sc(y);print(f'bo {n} {v}: NMR {s[0]:+.0f} null {s[1]:.0f} gain {s[2]:.3f} dB | trang thai {int(t[0,1])} ns {t[:,0].min():.0f}..{t[:,0].max():.0f}',flush=True)
    if s[0]<=-6: ok.append((s[0],n))
d=[]
for _,n in sorted(ok):
    t,y=run((*d,n))
    if t is None: continue
    s=sc(y)
    if s[0]<=0: d.append(n);last=(s,t)
print('bo duoc cung luc:',d,'| NMR %+.0f null %.0f gain %.3f'%last[0],'| trang thai',int(last[1][0,1]),'ns %.0f..%.0f'%(last[1][:,0].min(),last[1][:,0].max()))
