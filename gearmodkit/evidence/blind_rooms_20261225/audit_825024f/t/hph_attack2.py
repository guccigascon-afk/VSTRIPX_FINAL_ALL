import sys,os,subprocess,tempfile,shutil,re
KIT=os.path.abspath(sys.argv[1]); G=KIT+'/tools/gmk.py'; C=KIT+'/tools/extra/hph_check.py'
src=open('/home/claude/verR3/gearmodkit/kit/tests/test_hph_validator.py').read()
ns={}; exec(src[src.index("REAL = '''"):src.index("HEAP =")],ns); REAL,ed,RT=ns['REAL'],ns['ed'],ns['RT_BAD']
FAKE=re.search(r'FAKE = r"""(.*?)"""',src,re.S).group(1)
T=tempfile.mkdtemp(dir='/home/claude/scratchV'); open(T+'/p.c','w').write(FAKE); subprocess.run(['gcc','-w','-pthread','-o',T+'/hph',T+'/p.c'],check=True)
FX=KIT+'/../fixtures/handwritten_ref'; only=sys.argv[2:] ; n=0
def sh(name,s): p=T+'/sh_'+name; open(p,'w').write('#!/bin/sh\n'+s+'\n'); os.chmod(p,0o755); return p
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
case('clean first run','pass')
case('delta 1.04','BLOCK',body=BADBLK)
case('timeout','pass',mode='hang',env={'GMK_TIMEOUT':'1'},show=True)
case('uncounted','pass',mode='nocount')
case('uncounted + RT FAIL','pass',mode='nocount',body=ed(*RT))
case('older than source','pass',old=True,show=True)
case('older than source, plugin name with a SPACE','pass',old=True,name='TGL 1176.vst3',show=True)
case('timeout, name with a space','pass',mode='hang',env={'GMK_TIMEOUT':'1'},name='TGL 1176.vst3')
case('hph not a program','pass',hph=(open(T+'/np','w').write('junk'),os.chmod(T+'/np',0o755),T+'/np')[2])
case('hph cannot load GLIBC (rc 1, no output)','pass',hph=sh('gl','echo "hph: /lib/x86_64-linux-gnu/libc.so.6: version GLIBC_2.39 not found" >&2; exit 1'),show=True)
case('hph shared library missing (rc 127, no output)','pass',hph=sh('so','echo "hph: error while loading shared libraries: libasound.so.2: cannot open shared object file" >&2; exit 127'),show=True)
case('killed from outside SIGKILL (OOM) no output','pass',hph=sh('k9','kill -9 $$'),show=True)
case('killed from outside SIGTERM mid report','pass',hph=sh('k15','head -5 "$BODY"; kill -15 $$'),show=True)
case('crash mid report SIGSEGV','BLOCK',hph=sh('k11','head -5 "$BODY"; kill -11 $$'))
case('cut output rc 0','pass',body=REAL.split('  [PASS] Extended')[0])
case('cut mid number','pass',body=REAL.split('sizes: 0.00e0')[0]+'sizes: 0.0')
case('cut mid number b','pass',body=REAL.split('sizes: 0.00e0')[0]+'sizes: 0.00e')
case('empty output rc 0','pass',body='')
case('BADBLK cut','BLOCK',body=BADBLK.split('  [PASS] Extended')[0])
case('BADBLK uncounted','BLOCK',mode='nocount',body=BADBLK)
case('RT thread violation uncounted','BLOCK',mode='nocount',body=ed((RT[0][0]+', thread violations: 0',RT[0][1]+', thread violations: 3'),RT[1],RT[2]))
case('RT FAIL + Ports FAIL uncounted','BLOCK',mode='nocount',body=ed(RT[0],RT[1],('[PASS] Ports','[FAIL] Ports'),('9/9 checks passed (0 failed)','7/9 checks passed (2 failed)')))
case('heap in process','BLOCK',mode='malloc')
case('Bypass FAIL','BLOCK',body=ed(('[PASS] Bypass','[FAIL] Bypass'),('9/9 checks passed (0 failed)','8/9 checks passed (1 failed)')))
case('NaN 3','BLOCK',body=ed(('NaNs: 0','NaNs: 3')))
case('bad then clean run appended','BLOCK',body=BADBLK,twice=REAL)
case('clean then clean appended','pass',twice=REAL)
case('hph cannot load the plugin, said on stdout','BLOCK',hph=sh('ld','echo "error: failed to load plugin: undefined symbol"; exit 1'),show=True)
case('pluginval FAILED after','BLOCK',append='@HStrictness level: 10\n!!! Test 3 failed: x\nFAILED\n')
case('wrapper FAIL line after','BLOCK',append='@HFAIL the plugin is not the engine: gain +0.5 dB\n=> FAIL\n')
case('wrapper FAIL "missing" after','BLOCK',append='@HFAIL parameter "Drive" missing in the plugin\n=> FAIL\n')
case('wrapper bare => FAIL after','BLOCK',append='@H=> FAIL\n')
case('pluginval timeout/crash text after','BLOCK',append='@HStrictness level: 10\nSegmentation fault (core dumped)\n')
PV='@HStrictness level: 10\nStarted validating\n!!! Test 3 failed: x\nFAILED\n'
def cut_end(f): return f
def raw(title,want,text,name='MP566.vst3'):
    # text built from what hph_check.py wrote, then cut or joined
    global n; n+=1
    if only and str(n) not in only: return
    P=f'{T}/p{n}'; shutil.copytree(FX,P); V=f'{P}/build/{name}'; os.makedirs(V); open(V+'/x.so','w').write('ships'); b=T+'/body.txt'; e={**os.environ,'HPH':T+'/hph','BODY':b,'MODE':'clean','TMPDIR':T}
    def tool(b_,**k):
        open(b,'w').write(b_); return subprocess.run([sys.executable,'-I',C,V,'--root',P],env={**e,**k},capture_output=True,text=True,timeout=100).stdout
    t=text(tool); S=P+'/evidence/superseded/x.txt'; os.makedirs(os.path.dirname(S),exist_ok=True); open(S,'w').write(t); open(P+'/evidence/hph.txt','w').write(tool(REAL))
    c=subprocess.run([sys.executable,'-I',G,'check','--root',P,'--release'],capture_output=True,text=True,timeout=200); l=[x for x in c.stdout.splitlines() if 'superseded/' in x]; got='BLOCK' if c.returncode else 'pass'
    print(f'{"ok  " if got==want else "DIFF"} #{n} {title}: gate rc={c.returncode} want={want} | {(l or [""])[0].strip()[:200]}')
hd=lambda t: ''.join(x+'\n' for x in t.splitlines()[:2])
pv=lambda t: PV.replace('@H',hd(t))
cut=lambda t,at: t.split(at)[0]
raw('hph report cut (no => line), then pluginval FAILED','BLOCK',lambda f:(lambda t:cut(t,'  [PASS] Extended')+pv(t))(f(REAL)))
raw('pluginval FAILED, then hph report cut','BLOCK',lambda f:(lambda t:pv(t)+cut(t,'  [PASS] Extended'))(f(REAL)))
raw('hph report whole but => PASS line lost, then pluginval FAILED','BLOCK',lambda f:(lambda t:t.replace('=> PASS\n','')+pv(t))(f(REAL)))
raw('hph bad and cut (no =>), then a clean report','BLOCK',lambda f:cut(f(BADBLK),'  [PASS] Numerical')+f(REAL))
raw('hph bad, whole, then a clean report','BLOCK',lambda f:f(BADBLK)+f(REAL))
raw('hph clean, then bad','BLOCK',lambda f:f(REAL)+f(BADBLK))
raw('output ends right after the bad number, whole line','BLOCK',lambda f:f(BADBLK.split('  [PASS] Numerical')[0]))
raw('same, delta 1.04 and then hph was killed (rc -15)','BLOCK',lambda f:f(BADBLK.split('  [PASS] Numerical')[0],HPH=sh('kk','cat "$BODY"; kill -15 $$')))
raw('killed by -15 after delta 1.04 and more lines','BLOCK',lambda f:f(BADBLK.split('  [PASS] Bypass')[0],HPH=sh('kk','cat "$BODY"; kill -15 $$')))
raw('hph rc 101 (Rust panic), no output','?',lambda f:f(REAL,HPH=sh('p101',"echo \"thread 'main' panicked\" >&2; exit 101")))
raw('hph rc 101 after a complete good report','?',lambda f:f(REAL,HPH=sh('p101',"cat \"$BODY\"; exit 101")))
raw('SIGTRAP -5','?',lambda f:f(REAL,HPH=sh('p5',"kill -5 $$")))
raw('SIGABRT -6','BLOCK',lambda f:f(REAL,HPH=sh('p6',"kill -6 $$")))
raw('whole report, delta 1.04, uncounted','BLOCK',lambda f:f(BADBLK,MODE='nocount'))
raw('delta NaN','BLOCK',lambda f:f(ed((BLK,'across block sizes: NaN'))))
raw('delta inf','BLOCK',lambda f:f(ed((BLK,'across block sizes: inf'))))
raw('reset 4.8e-1','BLOCK',lambda f:f(ed(('sample delta: 0.00e0','sample delta: 4.80e-1'))))
raw('State row FAIL','BLOCK',lambda f:f(ed(('[PASS] State','[FAIL] State'),('9/9 checks passed (0 failed)','8/9 checks passed (1 failed)'))))
raw('pluginval of its own when the plugin crashes it','BLOCK',lambda f:(lambda t:t+hd(t)+'Strictness level: 10\nStarted validating\n*** FAILED: VALIDATION CRASHED\n')(f(REAL)))
shutil.rmtree(T)
