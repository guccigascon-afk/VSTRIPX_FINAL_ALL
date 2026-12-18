import sys,os,subprocess,numpy as np
sys.path.insert(0,'/home/user/vstripx_final_all/gearmodkit/evidence/table_engine_20261217')
from common import *
from attack import S as ATK
cfg=sys.argv[1]; lvls=[float(x) for x in sys.argv[2].split(',')]; fsr=96000
d='/tmp/b/rho'+cfg; os.makedirs(d,exist_ok=True)
xs=[]
for s in list(MUSIC)+list(SINES)+list(ATK):
    for l in lvls:
        x=amp(l)*(ATK[s][:64000] if s in ATK else wave(s,fsr,64000)); p=f'{d}/x{len(xs)}'; x.astype(float).tofile(p); xs.append(p)
env=dict(os.environ,CFG=cfg)
subprocess.run(['/tmp/b/dump_ab',str(fsr),d+'/k',*xs],check=True,cwd=d,env=env)
z=np.fromfile(d+'/k'); nv=int(z[0]); ns=int(z[1]); p=2
K=z[p:p+nv*nv].reshape(nv,nv); p+=nv*nv; v0=z[p:p+nv]; p+=nv; i0=z[p:p+nv]; p+=nv; J0=z[p:p+nv*nv].reshape(nv,nv); p+=nv*nv
X=z[p:].reshape(-1,2*nv+nv*nv); Js=X[:,2*nv:].reshape(-1,nv,nv)
print('cfg',cfg,'nv',nv,'ns',ns,'samples',len(Js))
pat=np.zeros((nv,nv),bool)
for J in Js[::50]: pat|=np.abs(J)>1e-9*np.abs(J).max()
import scipy.sparse.csgraph as cg, scipy.sparse as sp
nc,lab=cg.connected_components(sp.csr_matrix(pat|pat.T)); print('device blocks (J pattern)',nc,lab)
# device groups = ports of same BJT (be,bc)/diode; blocks = devices
dev=[list(np.where(lab==b)[0]) for b in range(nc)]
def rho(J,blocks):
    A=np.eye(nv)+K@J
    D=np.zeros_like(A);L=np.zeros_like(A);U=np.zeros_like(A)
    for bi,b in enumerate(blocks):
        for bj,c in enumerate(blocks):
            T=D if bi==bj else (L if bj<bi else U); T[np.ix_(b,c)]=A[np.ix_(b,c)]
    return max(abs(np.linalg.eigvals(-np.linalg.solve(D+L,U)))),max(abs(np.linalg.eigvals(-np.linalg.solve(D,L+U))))
r=np.array([rho(J,dev) for J in Js]); r0=rho(J0,dev)
print('per-device blocks: GS DC %.3f max %.3f p99 %.3f | Jacobi DC %.3f max %.3f'%(r0[0],r[:,0].max(),np.percentile(r[:,0],99),r0[1],r[:,1].max()))
# spectral radius of K J itself (how coupled the ports are)
print('||K|| diag/offdiag ratio: ',np.round(np.linalg.norm(K-np.diag(np.diag(K)))/np.linalg.norm(np.diag(K)),2))
