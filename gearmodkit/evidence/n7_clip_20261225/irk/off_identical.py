#!/usr/bin/env python3
"""off_identical.py <repo> <base commit>: with InnerSteps off, output = the runtime of <base commit>, by sha256 of the raw doubles. Circuits of fixtures/bridge_suite, mono and stereo, 96 kHz, three levels.
Also instructions of the whole run (callgrind) for each build."""
import sys,os,re,subprocess,tempfile,hashlib,shutil
R,base=sys.argv[1:3]; K=R+'/gearmodkit/kit'; F=R+'/gearmodkit/fixtures/bridge_suite'; t=tempfile.mkdtemp(prefix='n7off_'); ok=True
SRC=r'''
#include GEAR
#include <cstdio>
#include <vector>
#ifdef INNER
using T=gmkdk::InnerSteps;
#else
using T=gmkdk::Model;
#endif
int main(int,char**v){ static T a,b,m; const double p[8]={.5,.5,.5,.5,.5,.5,.5,.5}; for(T*q:{&a,&b,&m})q->prepare(*NS::configs[0],96000,p); std::vector<double>o; const double A[3]={.01,.5,6};
 for(int i=0;i<36000;++i){ double t=i/96000.,u=A[i/12000]*(std::sin(6283.185307*t)+.5*std::sin(6283.185307*7.3*t)),l,r; a.processStereo(b,u,-.7*u,l,r); o.push_back(l);o.push_back(r);o.push_back(m.process(u)); }
 std::FILE*f=std::fopen(v[1],"wb");std::fwrite(o.data(),8,o.size(),f);std::fclose(f);double s=0;for(double q:o)s+=q*q;std::printf("%.17g",s);}'''
open(t+'/m.cpp','w').write(SRC); old=subprocess.run(['git','-C',R,'show',base+':gearmodkit/kit/templates/gmk_dk_runtime.h'],capture_output=True,check=True).stdout
for n,o,st in (('ce_bjt','OUT',''),('triode_12ax7','OUT','P1=0.5'),('opto_comp','OUT',''),('xfmr_amp','SEC','')):
    d=f'{t}/{n}'; r=subprocess.run([sys.executable,'-I',K+'/tools/gmk.py','dk','emit',f'{F}/{n}.net','--models',F+'/models.lib','--map',F+'/sync_map.tsv','--in','IN','--out',o,'--gnd','0V,GND','--config','MAIN='+st,'--name','g','--outdir',d],capture_output=True,text=True)
    if r.returncode: sys.exit(r.stdout[-500:]+r.stderr[-500:])
    d0=d+'_old'; shutil.copytree(d,d0); open(d0+'/gmk_dk_runtime.h','wb').write(old); shutil.copy(K+'/templates/gmk_dk_runtime.h',d); h={}; hw=os.path.isdir(d+'/hwy')
    for tag,inc,df in (('old Model',d0,[]),('new Model',d,[]),('new InnerSteps, steps 0',d,['-DINNER'])):
        r=subprocess.run(['g++','-std=c++17','-O2','-DNS=g','-DGEAR="g_dk.h"',*df,'-I'+inc,t+'/m.cpp','-o',t+'/x'],capture_output=True,text=True)
        if r.returncode: sys.exit(r.stderr[-1500:])
        e=subprocess.run([t+'/x',t+'/o'],capture_output=True,text=True).stdout; h[tag]=hashlib.sha256(open(t+'/o','rb').read()).hexdigest()
        c=subprocess.run(['valgrind','--tool=callgrind','--callgrind-out-file=/dev/null',t+'/x',t+'/o'],capture_output=True,text=True).stderr
        print(f'{n:13s} {tag:24s} sha256 {h[tag]} energy {float(e):.6g} instructions {re.search(r"Collected : (\d+)",c).group(1)} tube kernel headers {hw}',flush=True)
    same=len(set(h.values()))==1 and float(e)>0; ok&=same; print('PASS' if same else 'FAIL',n,'three builds, same output bits',flush=True)
sys.exit(0 if ok else 1)
