import os,sys;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
BB=dict(B);name=sys.argv[1];BL=[(eval('['+a.split(':')[0]+']'),*map(int,a.split(':')[1].split(','))) for a in sys.argv[2].split(';')]
net,op,lv=C[name];fsr=96000
d='d_'+name;tr=np.fromfile(d+'/k') if os.path.exists(d+'/k') else None
# huan luyen: 5 tin hieu x 3 muc, thu: hat giong khac = sine thuan + muc khac
def T(sig,l,n=24000):
    tt=np.arange(n)/fsr
    if sig=='LA kick': x=np.sin(2*np.pi*(55*tt%0.25*0+55*(tt%.25)+ 8*(1-np.exp(-(tt%.25)*40))))*np.exp(-(tt%.25)*9)
    elif sig=='LA gtr': x=sum(np.sin(2*np.pi*82.4*h*tt+h*h)/h for h in range(1,60) )*np.exp(-(tt%.17)*6);x/=np.abs(x).max()
    elif sig=='LA 1k': x=np.sin(2*np.pi*997*tt)
    else: return amp(l)*wave(sig,fsr,n)
    return amp(l)*x
if not os.path.exists(d+'/k3'):
    build(name,d,DUMP);ar=[]
    for i,(s,l) in enumerate((s,l) for s in list(MUSIC)+list(SINES) for l in (lv[0],lv[1],lv[2]+1.5)): T(s,l,32000).tofile(f'{d}/x{i}');ar.append(f'{d}/x{i}')
    subprocess.run([d+'/a','96000',d+'/k3',*ar],check=True);os.replace('mats',d+'/mats')
z=np.fromfile(d+'/k3');nv=int(z[0]);p=2
K=z[p:p+nv*nv].reshape(nv,nv);p+=nv*nv;v0=z[p:p+nv];p+=nv;i0=z[p:p+nv];p+=nv;J0=z[p:p+nv*nv].reshape(nv,nv);p+=nv*nv
X=z[p:].reshape(-1,2*nv+nv*nv);Vv,I=X[:,:nv],X[:,nv:2*nv];p0=v0+K@i0;dP=Vv+I@K.T-p0;G0=J0@np.linalg.inv(np.eye(nv)+K@J0)
ns=int(z[1]);w_=np.fromfile(d+'/mats');c_=np.cumsum([0,ns*ns,ns*nv,ns,nv,nv*ns]);SU,SN,DU,DN,PU=[w_[c_[i]:c_[i+1]] for i in range(5)];SU=SU.reshape(ns,ns);SN=SN.reshape(ns,nv);PU=PU.reshape(nv,ns)
AA=SU-SN@G0@PU;CC=DU-DN@G0@PU;H=[]
for f in (60,200,700,2000,5000,10000,16000,24000): h=-CC@np.linalg.solve(np.exp(2j*np.pi*f/fsr)*np.eye(ns)-AA,SN)-DN;H+=[h.real,h.imag]
H=np.array(H);JJ=X[:,2*nv:].reshape(-1,nv,nv);E1=np.eye(nv)
sP=dP.std(0)+1e-12;_,sv0,U8=np.linalg.svd(dP/sP,full_matrices=False);m8=int((sv0>sv0[0]*1e-6).sum());sc=sv0[:m8]/np.sqrt(len(dP));B8=(U8[:m8]*sP).T*sc;W8=U8[:m8]/sP/sc[:,None]   # dP=B8 z, z trang
np.set_printoptions(linewidth=200,precision=3)
nk=np.sqrt(np.abs(np.outer(np.diag(K),np.diag(K))));allp=sum((b[0] for b in BL),[]);print('K cheo khoi lon nhat:',max([0]+[np.abs((K/nk)[np.ix_(x[0],y[0])]).max() for x in BL for y in BL if x is not y]))
rest0=I-i0-dP@G0.T;out=[np.array([nv,len(BL)],float),p0,i0,G0]
for P_,k,r,NN in BL:
    M_=np.zeros(nv);M_[P_]=1;sP=(dP.std(0)+1e-12);dPb=dP*M_;_,sv0,U8=np.linalg.svd(dPb/sP,full_matrices=False);m8=int((sv0>sv0[0]*1e-6).sum());sc=sv0[:m8]/np.sqrt(len(dP));B8=(U8[:m8]*sP).T*sc;W8=U8[:m8]/sP/sc[:,None]
    DD=np.zeros((m8,m8))
    for j in JJ[::7]: dg=H@(M_[:,None]*(j@np.linalg.inv(E1+K@j)-G0))@B8;DD+=dg.T@dg
    ev,Q=np.linalg.eigh(DD);Q=Q[:,::-1];ev=ev[::-1];print(name,P_,'truc (dB):',np.round(10*np.log10(np.abs(ev/ev[0])+1e-20)).astype(int)[:8])
    W=Q[:,:k].T;Wi=W@W8;Bb=B8@W.T;q=dPb@Wi.T;rest=rest0*M_;Y_=rest@H.T;_,sy,UY=np.linalg.svd(Y_,full_matrices=False);r=min(r,len(P_));UY=UY[:r];RT=(UY@H)*M_
    R=np.linalg.lstsq(RT@rest.T@rest@RT.T,RT@rest.T@rest,rcond=None)[0].T;lo,hi=q.min(0),q.max(0);m=.08*(hi-lo);lo-=m;hi+=m;out+=[np.array([k,r,NN],float),Bb,Wi,R,RT,lo,hi]
np.concatenate([a.ravel() for a in out]).tofile(d+'/b')
build(name,d+'/t',open(HERE+'tabb.cpp').read(),'-O3 -march=native -ffast-math'.split()[0]) if 0 else None
os.makedirs(d+'/t',exist_ok=True);emit_cmd(G,net,{**BB,**op},d+'/t');open(d+'/t/a.cpp','w').write(open(HERE+'tabb.cpp').read())
g=subprocess.run(['g++','-O3','-march=native','-fno-access-control','-std=c++17','-I'+d+'/t',d+'/t/a.cpp','-o',d+'/t/a'],capture_output=True,text=True);assert g.returncode==0,g.stderr[-900:]
for N in ['0']:
    LA=['LA kick','LA gtr','LA 1k'];sigs=[(s,l) for s in list(MUSIC)+list(SINES)+LA for l in lv];ar=[]
    for i,(s,l) in enumerate(sigs): T(s,l,48000).tofile(f'{d}/t/x{i}');ar+=[f'{d}/t/x{i}',f'{d}/t/y{i}']
    g=subprocess.run([d+'/t/a','96000',N,d+'/b',*ar],capture_output=True,text=True);print(name,g.stderr.strip(),'rc',g.returncode)
    t=np.array([l.split() for l in g.stdout.split('\n') if l],float)
    for li,l in enumerate(lv):
        o=[]
        for i,(s,l2) in enumerate(sigs):
            if l2!=l: continue
            y=np.fromfile(f'{d}/t/y{i}').reshape(2,-1)[:,16000:];y=y-y[0].mean();e=y[1]-y[0]
            o.append('%+.0f/%.0f'%(nmr(y[0],e,fsr,music=True)[0],20*np.log10(np.std(e)/np.std(y[0])+1e-12)))
        j=[i for i,a in enumerate(sigs) if a[1]==l]
        print('  %+5.1f dBu NMR/null:'%l,' '.join(o),'| bang ns %.0f..%.0f | Newton %.0f..%.0f | tran bien %d'%(t[j,0].min(),t[j,0].max(),t[j,1].min(),t[j,1].max(),t[j,2].max()))
