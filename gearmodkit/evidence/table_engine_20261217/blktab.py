# Bang co truc num: cac bang o nut luoi num dung chung truc tin hieu; o vi tri num bat ky bang = noi suy bac 3 giua 4 nut. Cham o vi tri num KHONG nam tren luoi.
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from attack import S as ATK, fr
name,knob=sys.argv[1],sys.argv[2];k=int(sys.argv[3]);r=int(sys.argv[4]);N=int(sys.argv[5])
NODES=[float(x) for x in sys.argv[6].split(',')];TEST=[float(x) for x in sys.argv[7].split(',')]
net,op,lv=C[name];fsr=96000;D=f'kt_{name}_{N}_{len(NODES)}';os.makedirs(D,exist_ok=True)
def T(sig,l,n):
    t=np.arange(n)/fsr
    if sig in ATK: return amp(l)*ATK[sig][:n]
    if sig.startswith('LF'): x=.75*np.sin(2*np.pi*float(sig[2:])*t)*(.7+.3*np.sin(2*np.pi*1.7*t))+.25*np.random.default_rng(5).normal(size=n).clip(-3,3)/3*(((t*5)%1)<.3);return amp(l)*x
    return amp(l)*wave(sig,fsr,n)
def emit(v,sub,src,o):
    d=f'{D}/{sub}_{v}';os.makedirs(d,exist_ok=True)
    if os.path.exists(d+'/a'): return d
    st=','.join(x if not x.startswith(knob+'=') else f'{knob}={v}' for x in op['--set'].split(','));q=emit_cmd(G,net,{**B,**op,'--set':st},d);assert q.returncode==0,q.stderr
    open(d+'/a.cpp','w').write(src);q=subprocess.run(['g++',*o,'-fno-access-control','-std=c++17','-I'+d,d+'/a.cpp','-o',d+'/a'],capture_output=True,text=True);assert q.returncode==0,q.stderr[-800:];return d
tr=[(s,l) for s in list(MUSIC)+list(SINES)+['LF22','LF45','LF70'] for l in (lv[0],lv[1],lv[2]+1)];xs=[]
for i,(s,l) in enumerate(tr): xs.append(f'{D}/x{i}');T(s,l,64000).tofile(xs[-1])
P_={}
def dump(v):
    d=emit(v,'d',DUMP.replace('t%11==0','t%37==0'),['-O2'])
    if not os.path.exists(d+'/k'): subprocess.run([os.path.abspath(d+'/a'),'96000','k',*[os.path.abspath(x) for x in xs]],check=True,cwd=d)
    z=np.fromfile(d+'/k');nv=int(z[0]);ns=int(z[1]);p=2;K=z[p:p+nv*nv].reshape(nv,nv);p+=nv*nv;v0=z[p:p+nv];p+=nv;i0=z[p:p+nv];p+=nv;J0=z[p:p+nv*nv].reshape(nv,nv);p+=nv*nv
    X=z[p:].reshape(-1,2*nv+nv*nv);p0=v0+K@i0;dP=X[:,:nv]+X[:,nv:2*nv]@K.T-p0;G0=J0@np.linalg.inv(np.eye(nv)+K@J0)
    w=np.fromfile(d+'/mats');c=np.cumsum([0,ns*ns,ns*nv,ns,nv,nv*ns]);SU,SN,DU,DN,PU=[w[c[i]:c[i+1]] for i in range(5)];SU=SU.reshape(ns,ns);SN=SN.reshape(ns,nv);PU=PU.reshape(nv,ns);AA=SU-SN@G0@PU;CC=DU-DN@G0@PU;H=[]
    for f in (60,200,700,2000,5000,10000,16000,24000): h=-CC@np.linalg.solve(np.exp(2j*np.pi*f/fsr)*np.eye(ns)-AA,SN)-DN;H+=[h.real,h.imag]
    V_=X[:,:nv];I_=X[:,nv:2*nv];return dict(v=V_,i=I_,J0=J0,pb=lambda ix:v0[ix]+K[np.ix_(ix,ix)]@i0[ix],nv=nv,K=K,p0=p0,i0=i0,G=G0,dP=dP,rest=X[:,nv:2*nv]-i0-dP@G0.T,H=np.array(H)/(np.abs(DU).max()+1e-30),J=X[:,2*nv:].reshape(-1,nv,nv))
BL=eval(os.environ['BLK']);SWP=os.environ.get('SW','1')   # vd [(0,1),(2,3)]
nd=[dump(v) for v in NODES];nv=nd[0]['nv'];RNG=[]
def jdc(q): return q['J0'] if 'J0' in q else None
for bl in BL:                                     # truc chung moi vi tri num: khong rut chieu nen khong mat gi
    ix=list(bl);dp=[]
    for q in nd: Kb=q['K'][np.ix_(ix,ix)];dp.append(q['v'][:,ix]+q['i'][:,ix]@Kb.T-q['pb'](ix))
    a=np.concatenate(dp);sc=np.abs(a).max(0)+1e-12;_,s0,U=np.linalg.svd(a/sc,full_matrices=False);Wb=U/sc;z=a@Wb.T;lo,hi=z.min(0),z.max(0);mg=.12*(hi-lo);RNG.append((Wb,lo-mg,hi+mg))
def basis(q):
    o=[np.array([len(BL)],float)]
    for bl,(Wb,lo,hi) in zip(BL,RNG):
        ix=list(bl);Kb=q['K'][np.ix_(ix,ix)];Jb=q['J0'][np.ix_(ix,ix)];Gb=Jb@np.linalg.inv(np.eye(2)+Kb@Jb);o+=[np.array([2,*ix],float),q['pb'](ix),q['i0'][ix],Gb.ravel(),Wb.ravel(),lo,hi]
    return np.concatenate(o)
src=open(HERE+'blk.cpp').read();o3=['-O3','-march=native','-ffast-math','-fno-finite-math-only'];TT=[]
for v,q in zip(NODES,nd):
    d=emit(v,'b',src,o3);basis(q).tofile(d+'/b');g=subprocess.run([d+'/a','96000',str(N),SWP,d+'/b'],env={**os.environ,'TOUT':d+'/T'},capture_output=True,text=True);TT.append(np.fromfile(d+'/T'))
    if 'bad 0' not in g.stderr or v==NODES[0]: print('nut',v,g.stderr.strip())
def lag(v):
    if len(NODES)<4: return TT[NODES.index(v)]
    j=int(np.clip(np.searchsorted(NODES,v)-2,0,len(NODES)-4));x=NODES[j:j+4];return sum(TT[j+a]*np.prod([(v-x[b])/(x[a]-x[b]) for b in range(4) if b!=a]) for a in range(4))
sg=[(s,l) for s in list(MUSIC)+list(ATK) for l in lv[1:]];ar=[]
for v in TEST:
    q=dump(v);d=emit(v,'b',src,o3);basis(q).tofile(d+'/b');lag(v).tofile(d+'/Ti');ar=[]
    for i,(s,l) in enumerate(sg): T(s,l,80000).tofile(f'{D}/e{i}');ar+=[f'{D}/e{i}',f'{D}/y{i}']
    g=subprocess.run(['taskset','-c','1',d+'/a','96000',str(N),SWP,d+'/b',*ar],env={**os.environ,'TIN':d+'/Ti'},capture_output=True,text=True);t=np.array([x.split() for x in g.stdout.split('\n') if x],float);res=[]
    for i,(s,l) in enumerate(sg):
        y=np.fromfile(f'{D}/y{i}').reshape(2,-1)[:,32000:];y=y-y[0].mean();e=y[1]-y[0];res.append((nmr(y[0],e,fsr,music=True)[0],fr(y[0],e).max(),s,l,20*np.log10(np.std(e)/np.std(y[0])+1e-15)))
    a=max(res);b=max(res,key=lambda z:z[1]);mu=max(z for z in res if z[2] in MUSIC)
    print(f'{knob}={v}: NMR nhac {mu[0]:+.0f} | xau nhat {a[0]:+.0f} ({a[2]} {a[3]:+}) | khung {b[1]:+.0f} ({b[2]} {b[3]:+}) | null te nhat {max(z[4] for z in res):.0f} | bang {t[:,0].min():.0f}..{t[:,0].max():.0f} ns | Newton {t[:,1].min():.0f}..{t[:,1].max():.0f} | ra bien {int(t[:,2].max())}',flush=True)
