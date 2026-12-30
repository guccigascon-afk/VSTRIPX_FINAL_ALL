import sys,os,shutil,tempfile,subprocess
v=sys.argv[1]; R=f'/home/claude/scratchR/{v}/gearmodkit'; exec(open('/home/claude/scratchR/hphlib.py').read()); K=R+'/kit/tools/'
T=tempfile.mkdtemp(); fake=T+'/hph'; open(T+'/rep.txt','w').write(REAL); open(T+'/cut.txt','w').write(REAL.split('  [PASS] Extended')[0])
nogcc=T+'/bin'; os.makedirs(nogcc); [os.symlink(shutil.which(x),nogcc+'/'+x) for x in ('sh','cat','sleep','python3','ngspice') if shutil.which(x)]
def one(n,script,env={},**k):
    p=f'{T}/{n}'; shutil.copytree(R+'/fixtures/handwritten_ref',p); b=p+'/build/MP566.vst3'; os.makedirs(b); open(b+'/x.so','wb').write(b'\x7fELFships')
    def hph(out,s,e={}):
        open(fake,'w').write('#!/bin/sh\n'+s+'\n'); os.chmod(fake,0o755); r=subprocess.run([sys.executable,'-I',K+'extra/hph_check.py',b,'--root',p,'--save',f'{p}/{out}'],capture_output=True,text=True,env={**os.environ,'HPH':fake,**e}); return r
    ok='''[ -n "$GMK_HPH_HEAP" ] && echo "# heap calls inside process(): same thread 0, other threads 12" > "$GMK_HPH_HEAP"; cat '''+T+'/rep.txt'
    if script: r=hph('evidence/superseded/hph_first.txt',script,env); print('  first run rc',r.returncode,'|',' / '.join(open(p+'/evidence/superseded/hph_first.txt').read().splitlines()[-2:]))
    g=hph('evidence/hph.txt',ok); r=subprocess.run([sys.executable,'-I',K+'gmk.py','check','--root',p,'--release'],capture_output=True,text=True)
    print(f'{v} {n:22s} rerun rc={g.returncode} RELEASE rc={r.returncode}',' || '.join(l[:260] for l in r.stdout.splitlines() if 'FAIL' in l))
one('no first run',None); one('heap not counted','cat '+T+'/rep.txt',{'PATH':nogcc}); one('timed out','exec sleep 5',{'GMK_TIMEOUT':'1'}); one('cut output','echo "# heap calls inside process(): same thread 0, other threads 1" > "$GMK_HPH_HEAP"; cat '+T+'/cut.txt')
