import sys,os,shutil,tempfile,subprocess,re
T=tempfile.mkdtemp()
def ed(p,f):
    l=p+'/sources/search_log.tsv'; t=open(l,encoding='utf8').read(); r=f(t)
    if r is None: os.remove(l)
    else: open(l,'wb').write(r if isinstance(r,bytes) else r.encode())
rows=lambda t:[l for l in t.splitlines(True) if l[0]=='S']; head=lambda t:''.join(l for l in t.splitlines(True) if l[0]=='#')
def drop(k): return lambda t: head(t)+''.join(r for i,r in enumerate(rows(t)) if i!=k)
C={'same':lambda t:t,'missing':lambda t:None,'empty':lambda t:'','header':head,'utf16':lambda t:t.encode('utf-16'),'crlf':lambda t:t.replace('\n','\r\n'),'snippet':lambda t:t.replace('OPENED','SNIPPET_ONLY',1),'blocked':lambda t:t.replace('OPENED','BLOCKED',1),'none all':lambda t:t.replace('OPENED','NONE').replace('NOT_FOUND','-').replace('FOUND','-'),
 'swap sha':lambda t:re.sub(r'\t[0-9a-f]{12,64}\t','\t'+'0'*64+'\t',t,count=1),'class typo':lambda t:t.replace('\tpatent\t','\tpatents\t'),'dup':lambda t:t+rows(t)[0],'class word':lambda t:t.replace('\tpatent\t','\tclass web: no row\t')}
for i in range(9): C[f'drop{i}']=drop(i)
for n,f in C.items():
    o={}
    for v in ("old","new2"):
        R=f'/home/claude/scratchR/{v}/gearmodkit'; p=f'{T}/{v}{n}'; shutil.copytree(R+'/fixtures/handwritten_ref',p); ed(p,f); g=lambda *a:subprocess.run([sys.executable,'-I',R+'/kit/tools/gmk.py',*a,'--root',p],capture_output=True,text=True)
        r=g('check','--release'); o[v]=(r.returncode,' '.join(re.findall(r'(?m)^search_log.*',r.stdout+r.stderr)))
        o[v+'S0']=g('stage','check','S0').returncode; o[v+'S1']=g('stage','check','S1').returncode; o[v+'chk']=g('check').returncode
    print(f'{n:10s}','RELEASE SAME' if o['old']==o['new2'] else 'RELEASE DIFF',o['new2'][0],o['new2'][1][:110],'' if o['old']==o['new2'] else o['old'],'| S0 S1 check old->new',[(o['old'+k],o['new2'+k]) for k in('S0','S1','chk')],flush=True)
