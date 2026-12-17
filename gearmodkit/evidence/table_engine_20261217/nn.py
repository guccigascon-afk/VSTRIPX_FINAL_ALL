import os,sys;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import torch,time; torch.set_default_dtype(torch.float64); torch.manual_seed(1); BB=dict(B)
name=sys.argv[1];H1,H2=map(int,sys.argv[2].split(','));T_=float(sys.argv[3]);fsr=int(os.environ.get('FS','96000'));net,op,lv=C[name];d='n_'+name
LA=['LA kick','LA gtr','LA 1k']
def T(sig,l,n):
    tt=np.arange(n)/fsr
    if sig=='LA kick': x=np.sin(2*np.pi*(55*(tt%.25)+8*(1-np.exp(-(tt%.25)*40))))*np.exp(-(tt%.25)*9)
    elif sig=='LA gtr': x=sum(np.sin(2*np.pi*82.4*h*tt+h*h)/h for h in range(1,60))*np.exp(-(tt%.17)*6);x/=np.abs(x).max()
    elif sig=='LA 1k': x=np.sin(2*np.pi*997*tt)
    elif sig.startswith('tr'):                       # huan luyen: sine/da am ngau nhien, KHONG dung 3 tin hieu LA
        rg=np.random.default_rng(int(sig[2:]));fr=np.exp(rg.uniform(np.log(25),np.log(16000),rg.integers(1,5)));x=sum(np.sin(2*np.pi*q*tt+rg.uniform(0,6)) for q in fr)/len(fr);x*=.3+.7*np.abs(np.sin(2*np.pi*rg.uniform(1,9)*tt))
    else: return amp(l)*wave(sig,fsr,n)
    return amp(l)*x
def emitb(sub,src,o):
    os.makedirs(d+'/'+sub,exist_ok=True);q=emit_cmd(G,net,{**BB,**op},d+'/'+sub);assert q.returncode==0,q.stderr;open(f'{d}/{sub}/a.cpp','w').write(src)
    q=subprocess.run(['g++',*o,'-fno-access-control','-std=c++17','-I'+d+'/'+sub,f'{d}/{sub}/a.cpp','-o',f'{d}/{sub}/a'],capture_output=True,text=True);assert q.returncode==0,q.stderr[-900:]
os.makedirs(d,exist_ok=True)
if not os.path.exists(d+'/k'):
    emitb('dump',DUMP.replace('t>20000&&t%11==0','t>6000&&t%5==0'),['-O2']);emitb('ev',open(HERE+'ev.cpp').read(),['-O2']);ar=[]
    sg=[(s,l) for s in list(MUSIC)+list(SINES) for l in (lv[0],lv[1],(lv[1]+lv[2])/2,lv[2],lv[2]+1.5)]+[(f'tr{i}',lv[i%3]+(1.5 if i%3==2 else 0)) for i in range(24)]
    for i,(s,l) in enumerate(sg): T(s,l,26000).tofile(f'{d}/x{i}');ar.append(f'{d}/x{i}')
    subprocess.run([d+'/dump/a',str(fsr),d+'/k',*ar],check=True);os.replace('mats',d+'/mats')
z=np.fromfile(d+'/k');nv=int(z[0]);ns=int(z[1]);p=2
K=z[p:p+nv*nv].reshape(nv,nv);p+=nv*nv;v0=z[p:p+nv];p+=nv;i0=z[p:p+nv];p+=nv;J0=z[p:p+nv*nv].reshape(nv,nv);p+=nv*nv
X=z[p:].reshape(-1,2*nv+nv*nv);Vv,I,JJ=X[:,:nv],X[:,nv:2*nv],X[:,2*nv:].reshape(-1,nv,nv);E=np.eye(nv);p0=v0+K@i0;G0=J0@np.linalg.inv(E+K@J0)
w_=np.fromfile(d+'/mats');c_=np.cumsum([0,ns*ns,ns*nv,ns,nv,nv*ns]);SU,SN,DU,DN,PU=[w_[c_[i]:c_[i+1]] for i in range(5)];SU=SU.reshape(ns,ns);SN=SN.reshape(ns,nv);PU=PU.reshape(nv,ns)
AA=SU-SN@G0@PU;CC=DU-DN@G0@PU;Hq=[]
for f in (4,15,40,120,400,1000,2500,5000,9000,15000): h=-CC@np.linalg.solve(np.exp(2j*np.pi*f/fsr)*np.eye(ns)-AA,SN)-DN;Hq+=[h.real,h.imag]
# anh huong toi p ke tiep (vong hoi tiep qua trang thai) de on dinh
Hq=np.array(Hq);dP=Vv+I@K.T-p0;sP=dP.std(0)+1e-12;_,sv,U=np.linalg.svd(dP/sP,full_matrices=False);k=int((sv>sv[0]*1e-5).sum());sc=sv[:k]/np.sqrt(len(dP));W8=U[:k]/sP/sc[:,None];B8=(U[:k]*sP).T*sc
rg=np.random.default_rng(3);dz=rg.normal(size=(len(dP),k))*rg.choice([.02,.1,.3],size=(len(dP),1));dv=np.linalg.solve(E+K@JJ,(dz@B8.T)[...,None])[...,0];vp=Vv+dv;vp.tofile(d+'/vp');subprocess.run([d+'/ev/a',str(fsr),d+'/vp',d+'/ip'],check=True);Ip=np.fromfile(d+'/ip').reshape(-1,nv)
Pp=vp+Ip@K.T-p0;ok=np.isfinite(Pp).all(1)&(np.abs(Pp@W8.T).max(1)<1.3*np.abs(dP@W8.T).max());ZZ=np.r_[dP,Pp[ok]]@W8.T;RR=np.r_[I-i0-dP@G0.T,Ip[ok]-i0-Pp[ok]@G0.T]
wt=np.r_[np.ones(len(dP)),.15*np.ones(ok.sum())]
Yh=RR@Hq.T;_,s2,U2=np.linalg.svd(Yh[:len(dP)],full_matrices=False);Fp=(SN.T@PU.T@np.diag(1/sP));L=np.c_[Hq.T/(Yh[:len(dP)].std()),.05*Fp/((RR[:len(dP)]@Fp).std()+1e-30)]   # nv x m: sai so ngo ra + sai so trang thai
sR=RR[:len(dP)].std(0)+1e-15
Zt=torch.tensor(ZZ);Rt=torch.tensor(RR/sR);Lt=torch.tensor(L*sR[:,None]);wt=torch.tensor(wt);lev=torch.tensor(1/np.sqrt(.003+(np.abs(ZZ)**2).mean(1)));wt=wt*lev;wt/=wt.mean()
act=lambda x:.5*(x+torch.sqrt(x*x+1));dact=lambda x:.5*(1+x/torch.sqrt(x*x+1))
w1=torch.randn(H1,k)*1.0;b1=torch.randn(H1)*1.5;w2=torch.randn(H2,H1)/max(H1,1)**.5 if H2 else torch.zeros(0,H1);b2=torch.randn(H2);wo=torch.randn(nv,H2 or H1)*.05
pr=[w1,b1,w2,b2,wo];[q.requires_grad_() for q in pr]
def core(z):
    a=z@w1.T+b1;h=act(a)
    if H2: h=act(h@w2.T+b2)
    return h@wo.T
def at0():
    a=b1;h=act(a);D=dact(a)[:,None]*w1
    if H2: a2=w2@h+b2;D=dact(a2)[:,None]*(w2@D);h=act(a2)
    return wo@h,wo@D
def net_(z): f0,D=at0();return core(z)-f0-z@D.T
def loss(ix): e=(net_(Zt[ix])-Rt[ix])@Lt;return (wt[ix]*(e**2).mean(1)).mean()
emitb('t',open(HERE+'net.cpp').read(),['-O3','-march=native','-ffast-math','-fno-finite-math-only']);emitb('so',open(HERE+'so.cpp').read(),['-O2'])
tag=f'{H1}_{H2}_{os.environ.get("TAG","a")}';ZB,RB,WB=Zt,Rt,wt;RND=int(os.environ.get('RND','3'));T1=T_
for rd_ in range(RND):
    Zt,Rt,wt=ZB,RB,WB;T_=T1*(1.0 if rd_ else 1.5)
    N=len(Zt);t0=time.time();opt=torch.optim.Adam(pr,3e-3);lr0=8e-3 if rd_==0 else 1.5e-3;it=0
    while time.time()-t0<T_*.45: 
        for g in opt.param_groups: g['lr']=lr0*(.02**((time.time()-t0)/(T_*.45)))
        opt.zero_grad();l=loss(torch.randint(0,N,(4096,)));l.backward();opt.step();it+=1
    la=float(l);sub=torch.randperm(N)[:60000]
    lb=torch.optim.LBFGS(pr,max_iter=20,history_size=60,line_search_fn='strong_wolfe')
    while time.time()-t0<T_:
        def cl(): lb.zero_grad();q=loss(sub);q.backward();return q
        l=lb.step(cl)
    with torch.no_grad():
        f0,D=at0();e=((net_(Zt[:len(dP)])-Rt[:len(dP)])@Lt)[:,:20];ref=(Rt[:len(dP)]@Lt)[:,:20];print(name,'mang',k,H1,H2,nv,'mau',N,'vong',rd_,'adam',it,'%.1e'%la,'lbfgs %.1e'%float(l),'sai so ho %.1f dB'%float(10*torch.log10((e**2).mean()/(ref**2).mean())),flush=True)
        f0,D=f0.numpy()*sR,(D.numpy()*sR[:,None])@W8
        np.concatenate([np.ravel(a) for a in (np.array([nv,k,H1,H2,nv],float),p0,i0-f0,G0-D,W8,np.diag(sR),*[q.detach().numpy() for q in pr])]).tofile(d+'/net_'+tag)


    if rd_==RND-1: break
    ar=[];sg=[(s,l) for s in list(MUSIC)+list(SINES) for l in (lv[0],lv[1],lv[2],lv[2]+1)]+[(f'tr{i}',lv[1+i%2]) for i in range(40+20*rd_,56+20*rd_)]
    for i,(s,l) in enumerate(sg): T(s,l,30000).tofile(f'{d}/dx_{tag}{i}');ar+=[f'{d}/dx_{tag}{i}',f'{d}/dy_{tag}']
    subprocess.run([d+'/t/a',str(fsr),d+'/net_'+tag,*ar],env={**os.environ,'DG':f'{d}/dg_{tag}'},capture_output=True)
    subprocess.run([d+'/so/a',str(fsr),f'{d}/dg_{tag}',f'{d}/di_{tag}'],check=True);pp=np.fromfile(f'{d}/dg_{tag}').reshape(-1,nv)-p0;ii=np.fromfile(f'{d}/di_{tag}').reshape(-1,nv);zz=pp@W8.T
    g_=np.isfinite(pp).all(1)&np.isfinite(ii).all(1)&(np.abs(zz).max(1)<1.5*np.abs(ZZ[:len(dP)]).max());zz=zz[g_];r_=(ii[g_]-i0-pp[g_]@G0.T)/sR;lw=1/np.sqrt(.003+(zz**2).mean(1));ZB=torch.cat([ZB,torch.tensor(zz)]);RB=torch.cat([RB,torch.tensor(r_)]);WB=torch.cat([WB,torch.tensor(lw/lw.mean())]);print('  them mau',len(zz),'bo',int((~g_).sum()),flush=True)
sigs=[(s,l) for s in list(MUSIC)+list(SINES)+LA for l in lv];ar=[]
for i,(s,l) in enumerate(sigs): T(s,l,48000).tofile(f'{d}/t/x{tag}{i}');ar+=[f'{d}/t/x{tag}{i}',f'{d}/t/y{tag}{i}']
g=subprocess.run([d+'/t/a',str(fsr),d+'/net_'+tag,*ar],capture_output=True,text=True);t=np.array([l.split() for l in g.stdout.split('\n') if l],float);assert len(t)==len(sigs),g.stderr
for l in lv:
    o=[]
    for i,(s,l2) in enumerate(sigs):
        if l2==l: y=np.fromfile(f'{d}/t/y{tag}{i}').reshape(2,-1)[:,16000:];y=y-y[0].mean();e=y[1]-y[0];o.append('%+.0f/%.0f'%(nmr(y[0],e,fsr,music=True)[0],20*np.log10(np.std(e)/np.std(y[0])+1e-12)))
    j=[i for i,a in enumerate(sigs) if a[1]==l];print('  %+5.1f dBu NMR/null:'%l,' '.join(o),'| mang ns %.0f..%.0f | Newton %.0f..%.0f'%(t[j,0].min(),t[j,0].max(),t[j,1].min(),t[j,1].max()),flush=True)
