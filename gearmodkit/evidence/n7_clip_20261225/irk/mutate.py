#!/usr/bin/env python3
"""mutate.py <kit>: break 04b_inner_steps.h one line at a time in a copy of the kit; test_inner_steps.py must go red each time."""
import sys,os,shutil,subprocess,tempfile
K=sys.argv[1]; t=tempfile.mkdtemp(prefix='n7mut_'); k=t+'/kit'; shutil.copytree(K,k); p=k+'/templates/dk_rt/04b_inner_steps.h'; o=open(p,encoding='utf8').read(); bad=0
M={'device clock not corrected':('(1 - kGamma) / kGamma * (*q','1.0 * (*q'),'wrong BDF2 weight':('kR * (l.d0[a]','1.0 * (l.d0[a]'),'no return to the start of a refused step':('if (lost) for (size_t a = 0; a < l.s0.size()','if (false) for (size_t a = 0; a < l.s0.size()'),
 'no droop correction':('return f0 * out[2] + f1 * (out[1] + out[3]) + f2 * (out[0] + out[4])','return out[2]'),'point sample instead of the mean':('const double z = carry + m0; carry = m1;','(void)m0; (void)m1; const double z = last;'),
 'latency off by one':('return n ? kHalf + 2 : 0','return n ? kHalf + 1 : 0'),'on by default':('int steps = 0; ','int steps = 1; ')}
for n,(a,b) in M.items():
    assert o.count(a)==1,(n,o.count(a)); open(p,'w',encoding='utf8').write(o.replace(a,b)); subprocess.run([sys.executable,'-I',k+'/tools/bundle_runtime.py'],check=True,capture_output=True)
    r=subprocess.run([sys.executable,k+'/tests/test_inner_steps.py',k+'/tools/gmk.py'],capture_output=True,text=True); red=[l for l in r.stdout.splitlines() if l.startswith('FAIL ')]; bad+=r.returncode==0
    print('CAUGHT' if r.returncode else 'MISSED',n,'|',' || '.join(x[5:120] for x in red) or r.stderr[-300:],flush=True)
sys.exit(bad)
