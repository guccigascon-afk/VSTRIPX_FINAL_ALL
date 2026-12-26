import os,sys;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
def mats(name,o,d):
    net,op,lv=C[name];op={**op,**o};os.makedirs(d,exist_ok=True);r=emit_cmd(G,net,{**B,**op},d);assert r.returncode==0,r.stderr
    open(d+'/a.cpp','w').write(DUMP);q=subprocess.run(['g++','-O1','-fno-access-control','-std=c++17','-I'+d,d+'/a.cpp','-o',d+'/a'],capture_output=True,text=True);assert q.returncode==0,q.stderr[-500:]
    np.zeros(20100).tofile(d+'/z');subprocess.run([d+'/a','96000',d+'/k',d+'/z'],check=True);z=np.fromfile(d+'/k');nv=int(z[0]);K=z[2:2+nv*nv].reshape(nv,nv);p=2+nv*nv+2*nv;return K,z[p:p+nv*nv].reshape(nv,nv)
for name,a,b in (('jfetdi',{'--set':'SW1=LO,P1=0.1'},{'--set':'SW1=LO,P1=0.9'}),('mp573',{'--set':S.replace('0.12039','0.1')},{'--set':S.replace('0.12039','0.9')})):
    (Ka,_),(Kb,_)=mats(name,a,'kn1'),mats(name,b,'kn2');n=np.sqrt(np.abs(np.outer(np.diag(Ka),np.diag(Ka))))+1e-30
    print(name,'K doi theo num, lon nhat theo cong (tuong doi):',np.round((np.abs(Ka-Kb)/n).max(1),5))
K,J=mats('mp573',{},'kn1');Cp=np.abs(K@J);np.set_printoptions(linewidth=200,precision=2,suppress=False);print('|K J| mp573');print(Cp)
