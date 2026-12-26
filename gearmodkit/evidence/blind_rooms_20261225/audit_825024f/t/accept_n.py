import sys,os,subprocess,tempfile,shutil,re
KIT=os.path.abspath(sys.argv[1]); G=KIT+'/tools/gmk.py'; C=KIT+'/tools/extra/hph_check.py'
src=open('/home/claude/verR3/gearmodkit/kit/tests/test_hph_validator.py').read()
ns={}; exec(src[src.index("REAL = '''"):src.index("HEAP =")],ns); REAL,ed,RT=ns['REAL'],ns['ed'],ns['RT_BAD']
FAKE=re.search(r'FAKE = r"""(.*?)"""',src,re.S).group(1)
T=tempfile.mkdtemp(dir='/home/claude/scratchV'); open(T+'/p.c','w').write(FAKE); subprocess.run(['gcc','-w','-pthread','-o',T+'/hph',T+'/p.c'],check=True)
FX=KIT+'/../fixtures/handwritten_ref'; only=sys.argv[2:] ; n=0
def sh(name,s): p=T+'/'+name; open(p,'w').write('#!/bin/sh\n'+s+'\n'); os.chmod(p,0o755); return p
def case(title,want,name='MP566.vst3',body=REAL,mode='clean',hph=None,env={},append='',prepend='',old=False,twice=None,show=False):
    global n; n+=1
    if only and str(n) not in only: return
    P=f'{T}/p{n}'; shutil.copytree(FX,P); V=f'{P}/build/{name}'; os.makedirs(V); open(V+'/x.so','w').write('ships'); b=T+'/body.txt'; 
    e={**os.environ,'HPH':hph or T+'/hph','BODY':b,'MODE':mode,'TMPDIR':T,**env}
    def tool(save,b_,**k):
        open(b,'w').write(b_); return subprocess.run([sys.executable,'-I',C,V,'--root',P,'--save',save],env={**e,**k},capture_output=True,text=True,timeout=100)
    S=P+'/evidence/superseded/hph_first.txt'
    if old: os.utime(V+'/x.so',(1e9,1e9))
    r=tool(S,body); 
    if old: os.utime(V+'/x.so')
    t=open(S).read() if os.path.isfile(S) else ''
    hdr=''.join(l+'\n' for l in t.splitlines()[:2])
    if twice is not None: tool(S+'2',twice); t+=open(S+'2').read(); os.remove(S+'2')
    t=prepend.replace('@H',hdr)+t+append.replace('@H',hdr); open(S,'w').write(t)
    r2=tool(P+'/evidence/hph.txt',REAL,HPH=T+'/hph',MODE='clean')
    c=subprocess.run([sys.executable,'-I',G,'check','--root',P,'--release'],capture_output=True,text=True,timeout=200); o=c.stdout+c.stderr
    l=[x for x in o.splitlines() if 'superseded/' in x]; got='BLOCK' if c.returncode else 'pass'
    print(f'{"ok  " if got==want else "DIFF"} #{n} {title}: first rc={r.returncode} rerun rc={r2.returncode} gate rc={c.returncode} want={want} | {(l or [""])[0].strip()[:230]}' + ('' if l or not c.returncode else ' OTHER: '+' '.join(x for x in o.splitlines() if 'FAIL' in x)[:300]))
    if show: print('   |'+'\n   |'.join(x for x in t.splitlines() if x.startswith(('FAIL','=>','# hph','# heap'))))
BLK='across block sizes: 0.00e0'; BADBLK=ed((BLK,'across block sizes: 1.04e0'))
# way out: ACCEPT line, for the plugin name with a space
P=f'{T}/a'; shutil.copytree(FX,P); V=P+'/build/TGL 1176.vst3'; os.makedirs(V); open(V+'/x.so','w').write('ships'); open(T+'/b','w').write(REAL); os.utime(V+'/x.so',(1e9,1e9)); e={**os.environ,'HPH':T+'/hph','BODY':T+'/b','MODE':'clean','TMPDIR':T}
S=P+'/evidence/superseded/hph_first.txt'; r=subprocess.run([sys.executable,'-I',C,V,'--root',P,'--save',S],env=e,capture_output=True,text=True)
os.utime(V+'/x.so'); r=subprocess.run([sys.executable,'-I',C,V,'--root',P,'--save',P+'/evidence/hph.txt'],env=e,capture_output=True,text=True); print('rerun rc',r.returncode)
def g(w): c=subprocess.run([sys.executable,'-I',G,'check','--root',P,'--release'],capture_output=True,text=True); print(w,'gate rc',c.returncode,[l[:260] for l in c.stdout.splitlines() if 'superseded' in l or 'FAIL' in l])
g('as is'); import hashlib
D=P+'/DECISIONS.md'; open(D,'a').write(f'\n- ACCEPT evidence/superseded/hph_first.txt sha256={hashlib.sha256(open(S,"rb").read()).hexdigest()[:8]}: file times only, same binary, rerun is clean\n'); g('with ACCEPT'); os.remove(S); s_=open(D).read(); open(D,'w').write(s_[:s_.index(chr(10)+'- ACCEPT ev')]); g('file deleted, no ACCEPT')
shutil.rmtree(T)
