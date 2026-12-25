#!/usr/bin/env python3
"""sweep.py <src.cpp> <k> "<cases>" [ENV=v,ENV=v ...]...: same NMR/null as lab/score.py, binaries cached, every further argument is one setting of the runner's environment. Prints CPU ratio to plain at 4x (kit header) run in turn."""
import sys,os,hashlib,subprocess,numpy as np
from concurrent.futures import ThreadPoolExecutor
L='/mnt/project-files/audit_2512/n7_goc/lab'; os.environ.setdefault('GMK_KIT','/home/user/w/n7_substep/gearmodkit/kit'); os.environ.setdefault('SCORE_TMP','/tmp/sweep_substep')
src=open(L+'/score.py').read(); g={'__name__':'score','__file__':L+'/score.py'}; exec(compile(src,'score.py','exec'),g)
INC=os.environ.get('SUB_INC',g['KIT']+'/templates'); W=g['W']; fs,n,w=g['fs'],g['n'],g['w']; MUSIC=g['MUSIC']; sigs=[MUSIC[0],MUSIC[1],MUSIC[2],MUSIC[4]]; TAGS=['3tone','saw','noise','solo','t20','null','null2','quiet']
def exe(path,ns,inc):
    h=hashlib.md5((open(path).read()+open(inc+'/gmk_dk_runtime.h').read()+os.environ.get('SUB_DEFS','')).encode()).hexdigest()[:8]; e=f'{W}/{os.path.basename(path)}_{ns}_{h}'
    if not os.path.exists(e):
        r=subprocess.run(['g++','-std=c++17','-O2','-mavx2','-mfma','-fno-access-control','-DGMK_TK_OFF',f'-DNS={ns}',f'-DGEAR="{ns}_dk.h"',*os.environ.get('SUB_DEFS','').split(),'-I'+inc,'-I'+L+'/hdr',path,'-o',e],capture_output=True,text=True)
        if r.returncode: sys.exit(r.stderr[-3000:])
    return e
def run1(e,k,pot,x,tag,env):
    a=f'{W}/{os.path.basename(e)}_{k}_{tag}_{os.getpid()}'; np.asarray(x,float).tofile(a+'.i'); r=subprocess.run([e,repr(float(fs*k)),str(pot),'1',a+'.i',a+'.o'],capture_output=True,text=True,env={**os.environ,'SUBSTAT':'1',**env})
    if r.returncode: sys.exit(f'rc={r.returncode} {r.stderr[-300:]}')
    y=np.fromfile(a+'.o'); os.remove(a+'.i'); os.remove(a+'.o'); f=r.stdout.split(); return y,int(f[0]),float(f[1]),float(f[2]),int(f[3]),r.stderr.strip()
def main():
    path,k,cases=os.path.abspath(sys.argv[1]),int(sys.argv[2]),sys.argv[3].split(','); sets=sys.argv[4:] or ['']
    with ThreadPoolExecutor(2) as ex: list(ex.map(lambda a:exe(*a),[(p,g['CASES'][c][0],i) for c in cases for p,i in ((path,INC),(L+'/plain.cpp',g['KIT']+'/templates'))]))
    for cn in cases:
        ns,A,pot=g['CASES'][cn]; e=exe(path,ns,INC); px=exe(L+'/plain.cpp',ns,g['KIT']+'/templates'); refs=[np.load(f"{L}/ref/{cn}_{hashlib.md5(s.encode()).hexdigest()[:8]}.npy") for s in sigs]
        X=[A*g['wave'](s,fs*k,n) for s in sigs]; q=2*np.pi*15000*np.arange(n*k)/(fs*k); X+=[0.001*A*np.sin(2*np.pi*20000*np.arange(n*k)/(fs*k)),A*np.sin(q),A*np.sin(q)*(1+1e-9),0.01*X[1]]
        with ThreadPoolExecutor(2) as ex: P=list(ex.map(lambda i:run1(px,k,pot,X[i],TAGS[i]+'p',{}),(0,1,2,3,7)))
        print(f'{cn} {k}x plain cpu',' '.join(f'{p[2]:.1f}' for p in P),flush=True)
        for st in sets:
            env=dict(z.split('=') for z in st.split(',') if z)
            with ThreadPoolExecutor(2) as ex: R=list(ex.map(lambda i:run1(e,k,pot,X[i],TAGS[i],env),range(8)))
            m=[g['nmr'](refs[i][w],g['fix'](R[i][0],k,R[i][3],R[i][4])[w]-refs[i][w],fs,music=True) for i in range(4)]; h=len(R[5][0])//2; a,b=R[5][0][h:],R[6][0][h:]; null=10*np.log10(np.sum((a-b)**2)/np.sum(a**2)+1e-40)
            print(f'  {st:34s} NMR',' '.join(f'{v[0]:+6.1f}@{v[1]/1000:.1f}k' for v in m),f'| null {null:5.0f} | fails {sum(r[1] for r in R)} | cpu',' '.join(f'{r[2]:.1f}' for r in R[:4]),f'quiet {R[7][2]:.1f} | hard%',' '.join(r[5].split()[1] if r[5] else '-' for r in R[:4]+[R[7]]),flush=True)
main()
