# Mang nho CHI cho nhom transistor (loi bien ap tinh bang cong thuc), num la ngo vao cua mang. Dung: RND=3 TAG=a python3 nn2.py mp573 P2 48,32 300 <nut num,...> <num cham,...>
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from attack import S as ATK,fr
import torch,time;torch.set_default_dtype(torch.float64);torch.manual_seed(1)
name,knob=sys.argv[1:3];H1,H2=map(int,sys.argv[3].split(','));T_=float(sys.argv[4]);NODES=sys.argv[5].split(',');TEST=sys.argv[6].split(',');TAG=os.environ.get('TAG','a');RND=int(os.environ.get('RND','3'))
net,op,lv=C[name];fsr=96000;D='nn2_'+name;os.makedirs(D,exist_ok=True);NT=int(os.environ.get('NT','6'))
def sig(s,l,n):
    t=np.arange(n)/fsr
    if s in ATK: x=ATK[s][:n]
    elif s.startswith('LF'): x=.8*np.sin(2*np.pi*float(s[2:])*t)*(.6+.4*np.sin(2*np.pi*1.7*t+1))+.2*np.random.default_rng(5).normal(size=n).clip(-3,3)/3*(((t*5)%1)<.3)
    elif s.startswith('tr'): g=np.random.default_rng(int(s[2:]));q=np.exp(g.uniform(np.log(16),np.log(16000),g.integers(1,5)));x=sum(np.sin(2*np.pi*f*t+g.uniform(0,6)) for f in q)/len(q)*(.3+.7*np.abs(np.sin(2*np.pi*g.uniform(1,9)*t)))
    else: x=wave(s,fsr,n)
    return amp(l)*x
DMP='''#include "orc_dk.h"
#include <cstdio>
#include <cstdlib>
int main(int c,char**v){ gmkdk::Model m; m.prepare(*orc::configs[0],atof(v[1]),nullptr); int nv=m.nv,ns=m.ns,nt=atoi(v[2]); std::vector<double> J(nv*nv),cu(nv);
 if(std::string(v[3])=="info"){ FILE*k=fopen(v[4],"wb"); double h[2]={double(nv),double(ns)};fwrite(h,8,2,k);m.eval(m.vdc.data(),cu.data(),J.data());for(auto*a:{&m.Km,&m.vdc,&cu,&J,&m.SU,&m.SN,&m.DU,&m.DN,&m.PU})fwrite(a->data(),8,a->size(),k);fclose(k);return 0;}
 if(std::string(v[3])=="solve"){ FILE*f=fopen(v[4],"rb"),*g=fopen(v[5],"wb"); std::vector<double> p(nv,0.0); while(fread(p.data(),8,nt,f)==size_t(nt)){ m.luValid=false; bool ok=m.newton(p.data(),60,1e-10); if(!ok){m.v=m.vdc;m.luValid=false;ok=m.newton(p.data(),300,1e-10,true);} m.eval(m.v.data(),cu.data(),J.data()); if(!ok){for(auto&q:cu)q=NAN;m.v=m.vdc;} fwrite(cu.data(),8,nt,g);} fclose(g);return 0;}
 FILE*k=fopen(v[4],"wb"); for(int a=5;a<c;++a){ m.prepare(*orc::configs[0],atof(v[1]),nullptr); FILE*f=fopen(v[a],"rb"); double u; long t=0; while(fread(&u,8,1,f)==1){ m.process(u); if(++t>3000&&t%13==0){ m.eval(m.v.data(),cu.data(),J.data()); for(int i=0;i<nt;++i){double p=m.v[i];for(int j=0;j<nt;++j)p+=m.Km[i*nv+j]*cu[j];fwrite(&p,8,1,k);} fwrite(cu.data(),8,nt,k);} } fclose(f);} fclose(k); }'''
def emit(v,sub,src,o):
    d=f'{D}/{sub}_{v}';os.makedirs(d,exist_ok=True)
    if os.path.exists(d+'/a') and os.path.exists(d+'/a.cpp') and open(d+'/a.cpp').read()==src: return d
    st=','.join(x if not x.startswith(knob+'=') else f'{knob}={v}' for x in op['--set'].split(','));q=emit_cmd(G,net,{**B,**op,'--set':st},d);assert q.returncode==0,q.stderr
    open(d+'/a.cpp','w').write(src);q=subprocess.run(['g++',*o,'-fno-access-control','-std=c++17','-I'+d,d+'/a.cpp','-o',d+'/a'],capture_output=True,text=True);assert q.returncode==0,q.stderr[-900:];return d
L5=(lv[0],lv[1],(lv[1]+lv[2])/2,lv[2],lv[2]+1.5)
sg=[(s,l) for s in list(MUSIC)+list(SINES)+['LF18','LF36','LF65'] for l in L5]+[(f'tr{i}',L5[1+i%4]) for i in range(16)];xs=[]
for i,(s,l) in enumerate(sg): xs.append(f'{D}/x{i}');sig(s,l,40000).tofile(xs[-1])
th=lambda v:np.array([np.log(float(v)+.05)])                      # dac trung cua num
def info(v):
    d=emit(v,'d',DMP,['-O2']);subprocess.run([d+'/a','96000',str(NT),'info',d+'/i'],check=True);z=np.fromfile(d+'/i');nv,ns=int(z[0]),int(z[1]);p=[2]
    def g(*s): n=int(np.prod(s));a=z[p[0]:p[0]+n].reshape(s);p[0]+=n;return a
    K,v0,i0,J0,SU,SN,DU,DN,PU=g(nv,nv),g(nv),g(nv),g(nv,nv),g(ns,ns),g(ns,nv),g(ns),g(nv),g(nv,ns);t=slice(0,NT);Kt=K[t,t];J=J0[t,t];G0=J@np.linalg.inv(np.eye(NT)+Kt@J);SN,DN,PU=SN[:,t],DN[t],PU[t];A=SU-SN@G0@PU;Cc=DU-DN@G0@PU;H=[]
    for f in (4,15,40,120,400,1000,2500,5000,9000,15000): h=-Cc@np.linalg.solve(np.exp(2j*np.pi*f/fsr)*np.eye(ns)-A,SN)-DN;H+=[h.real,h.imag]
    return dict(v=v,d=d,p0=v0[t]+Kt@i0[t],i0=i0[t],G=G0,H=np.array(H),F=(PU@SN).T)
nd=[info(v) for v in NODES]
def solve(q,p): p.tofile(q['d']+'/sp'+TAG);subprocess.run([q['d']+'/a','96000',str(NT),'solve',q['d']+'/sp'+TAG,q['d']+'/si'+TAG],check=True);return np.fromfile(q['d']+'/si'+TAG).reshape(-1,NT)
for q in nd:
    if not os.path.exists(q['d']+'/k'): subprocess.run([q['d']+'/a','96000',str(NT),'dump',q['d']+'/k',*xs],check=True)
    z=np.fromfile(q['d']+'/k').reshape(-1,2*NT);q['p'],q['i']=z[:,:NT]-q['p0'],z[:,NT:]
dP=np.concatenate([q['p'] for q in nd]);sP=dP.std(0)+1e-12;_,s0,U=np.linalg.svd((dP/sP)[::7],full_matrices=False);k=int((s0>s0[0]*1e-5).sum());sc=s0[:k]/np.sqrt(len(dP)/7);W8=U[:k]/sP/sc[:,None];B8=(U[:k]*sP).T*sc;k1=k+1
rg=np.random.default_rng(3);tn=np.array([th(q['v'])[0] for q in nd]);tm,ts=tn.mean(),tn.std()+1e-9
res=lambda q,p,i:i-q['i0']-p@q['G'].T
sR=np.sqrt(np.mean([res(q,q['p'],q['i']).var(0) for q in nd],0))+1e-15;zmax=np.abs(dP@W8.T).max()
def pack(q,p,i,w):
    z=p@W8.T;ok=np.isfinite(z).all(1)&np.isfinite(i).all(1)&(np.abs(z).max(1)<1.6*zmax);z,p,i=z[ok],p[ok],i[ok];lw=w/(.003+(z**2).mean(1))**float(os.environ.get('LEV','.5'));q.setdefault('Z',[]).append(z);q.setdefault('R',[]).append(res(q,p,i)/sR);q.setdefault('w',[]).append(lw);return int((~ok).sum())
for q in nd:
    pack(q,q['p'],q['i'],1.);sub=q['p'][::2];pp=sub+rg.normal(size=(len(sub),k))*rg.choice([.02,.1,.3],size=(len(sub),1))@B8.T;pack(q,pp,solve(q,pp+q['p0']),.15)
    r0=res(q,q['p'],q['i']);Y=r0@q['H'].T;Fs=q['F']/sP;q['L']=torch.tensor(np.c_[q['H'].T/(Y.std()),.05*Fs/((r0@Fs).std()+1e-30)]*sR[:,None]);q['t']=torch.tensor((th(q['v'])-tm)/ts)
act=lambda x:.5*(x+torch.sqrt(x*x+1));dact=lambda x:.5*(1+x/torch.sqrt(x*x+1))
w1=torch.randn(H1,k1);b1=torch.randn(H1)*1.5;w2=torch.randn(H2,H1)/H1**.5;b2=torch.randn(H2);wo=torch.randn(NT,H2)*.05;pr=[w1,b1,w2,b2,wo];[a.requires_grad_() for a in pr]
def f(z,t):                                       # ra(z) - ra(0) - z.D(0): dung tuyet doi o tin hieu nho, moi vi tri num
    bb=b1+w1[:,k]*t;W=w1[:,:k];h=act(act(z@W.T+bb)@w2.T+b2)@wo.T;h0=act(bb);a2=w2@h0+b2;D_=wo@(dact(a2)[:,None]*(w2@(dact(bb)[:,None]*W)));return h-wo@act(a2)-z@D_.T
def save(q,fn):
    with torch.no_grad():
        t=torch.tensor((th(q['v'])-tm)/ts);bb=b1+w1[:,k]*t;W=w1[:,:k];a2=w2@act(bb)+b2;D_=(wo@(dact(a2)[:,None]*(w2@(dact(bb)[:,None]*W)))).numpy();f0=(wo@act(a2)).numpy()
        np.concatenate([np.ravel(a) for a in (np.array([NT,k,H1,H2],float),q['p0'],q['i0']-f0*sR,q['G']-(D_*sR[:,None])@W8,W8,sR,W.numpy(),bb.numpy(),w2.numpy(),b2.numpy(),wo.numpy())]).tofile(fn)
src2=open(HERE+'net2.cpp').read();O3=['-O3','-march=native','-ffast-math','-fno-finite-math-only']
for rd in range(RND):
    TT=[(torch.tensor(np.concatenate(q['Z'])),torch.tensor(np.concatenate(q['R'])),torch.tensor(np.concatenate(q['w'])/np.mean(np.concatenate(q['w']))),q) for q in nd]
    t0=time.time();Tr=T_*(1.5 if rd==0 else 1.);opt=torch.optim.Adam(pr,3e-3);lr=8e-3 if rd==0 else 1.5e-3;it=0
    def loss(ix): return sum((w[j]*(((f(Z[j],q['t'])-R[j])@q['L'])**2).mean(1)).mean() for (Z,R,w,q),j in zip(TT,ix))/len(TT)
    while time.time()-t0<Tr*.5:
        for g in opt.param_groups: g['lr']=lr*(.02**((time.time()-t0)/(Tr*.5)))
        opt.zero_grad();l=loss([torch.randint(0,len(Z),(4096//len(TT),)) for Z,*_ in TT]);l.backward();opt.step();it+=1
    la=l.item();ix=[torch.randperm(len(Z))[:60000//len(TT)] for Z,*_ in TT];lb=torch.optim.LBFGS(pr,max_iter=20,history_size=60,line_search_fn='strong_wolfe')
    while time.time()-t0<Tr:
        def cl(): lb.zero_grad();a=loss(ix);a.backward();return a
        l=lb.step(cl)
    n0=[len(q['p']) for q in nd];
    with torch.no_grad(): er=[float(10*torch.log10((((f(Z[:n],q['t'])-R[:n])@q['L'][:,:20])**2).mean()/((R[:n]@q['L'][:,:20])**2).mean())) for (Z,R,w,q),n in zip(TT,n0)]
    print(f'vong {rd} k {k} mau {sum(len(Z) for Z,*_ in TT)} adam {it} {la:.1e} lbfgs {l.item():.1e} | sai so ho (dB)',np.round(er,1),flush=True)
    if rd==RND-1: break
    for q in nd:
        e=emit(q['v'],'t',src2,O3);save(q,e+'/n_'+TAG);ss=[(s,l) for s in list(MUSIC)+list(SINES)+['LF18','LF36','LF65','LF27'] for l in L5[1:]]+[(f'tr{i}',L5[1+i%4]) for i in range(40+8*rd,48+8*rd)];ar=[]
        for i,(s,l) in enumerate(ss): sig(s,l,30000).tofile(f'{D}/dx_{TAG}{i}');ar+=[f'{D}/dx_{TAG}{i}','/dev/null']
        subprocess.run([e+'/a','96000',e+'/n_'+TAG,*ar],env={**os.environ,'DG':e+'/dg_'+TAG});p=np.fromfile(e+'/dg_'+TAG).reshape(-1,NT);p=p[np.isfinite(p).all(1)&(np.abs((p-q['p0'])@W8.T).max(1)<1.6*zmax)];q['bo']=pack(q,p-q['p0'],solve(q,p),1.)
for v in TEST:
    q=info(v);e=emit(v,'t',src2,O3);fn=e+'/n_'+TAG;save(q,fn);ss=[(s,l) for s in list(MUSIC)+list(ATK) for l in lv];ar=[]
    for i,(s,l) in enumerate(ss): sig(s,l,80000).tofile(f'{D}/e{TAG}{i}');ar+=[f'{D}/e{TAG}{i}',f'{D}/y{TAG}{i}']
    g=subprocess.run(['taskset','-c','1',e+'/a','96000',fn,*ar],capture_output=True,text=True);t=np.array([a.split() for a in g.stdout.split('\n') if a],float);R=[]
    for i,(s,l) in enumerate(ss): y=np.fromfile(f'{D}/y{TAG}{i}').reshape(2,-1)[:,32000:];y=y-y[0].mean();e_=y[1]-y[0];ok=np.isfinite(e_).all() and np.abs(e_).max()<1e3;R.append((l,s,nmr(y[0],e_,fsr,music=True)[0] if ok else 999,fr(y[0],e_).max() if ok else 999,20*np.log10(np.std(e_)/np.std(y[0])+1e-15) if ok else 999))
    for l in lv:
        a=[r for r in R if r[0]==l];w=max(a,key=lambda r:r[2]);w2_=max(a,key=lambda r:r[3]);print(f'{knob}={v} {l:+} dBu: nhac',' '.join('%+.0f'%r[2] for r in a if r[1] in MUSIC),f'| tan cong xau nhat {w[2]:+.0f} ({w[1]}) khung {w2_[3]:+.0f} ({w2_[1]}) null {max(r[4] for r in a):.0f}',flush=True)
    print(f'   ns {t[:,0].min():.0f}..{t[:,0].max():.0f} (ty so {t[:,0].max()/t[:,0].min():.2f}) | Newton {t[:,1].min():.0f}..{t[:,1].max():.0f}',flush=True)
