import subprocess,sys,os,shutil,time
SRC='/home/claude/scratchV/wt/gearmodkit'; W='/home/claude/scratchV/mut_b/gearmodkit'
shutil.rmtree('/home/claude/scratchV/mut_b',ignore_errors=True); shutil.copytree(SRC,W)
RT='kit/templates/gmk_dk_runtime.h'; CO='kit/tools/gmk/dk/common.py'; EM='kit/tools/gmk/dk/emit.py'; BG='kit/tools/gmk/gate/bridge_gate.py'; VA='kit/tools/gmk/gate/validators.py'; SO='kit/tools/gmk/sources.py'
A=['test_d4_rt_pot_ydc']; B=['test_hph_validator']; C=['test_sources_fetch','test_sources_browser']
M=[('base',None,'','',A+B+C+['test_pr_b_fixes','test_tool_rc_timeout','test_dk_rt_safety','test_dk_partition_table_pots']),
('A1 runtime 8',RT,'kMaxSmwPots = 32;','kMaxSmwPots = 8;',A),('A2 runtime 31',RT,'kMaxSmwPots = 32;','kMaxSmwPots = 31;',A),
('A3 limit 33',CO,'len(pots) > 32','len(pots) > 33',A),('A3b limit 34',CO,'len(pots) > 32','len(pots) > 34',A),('A4 no check in emit',EM,'        pots_live(name, pots)\n','',A),
('A5 no check in partition literal',CO,'    pots_live(name, pots)\n','',A+['test_dk_partition_table_pots','test_phase2_hil_partition']),
('A6 singular limit 1e-2',RT,'< 1e-9) return false','< 1e-2) return false',A),
('B1 !!! not kept',BG,"'!!!' in e or ",'',B),('B2 FAILED not kept',BG,"'FAILED' in e or ",'',B),('B3 gone off',BG,"if gone else ''","if 0 else ''",B),("B4 older not excused",BG,r"|\S+ is older than ",'',B),
('B5 RT excuse always',BG,"('' if re.search(r'^# heap calls inside', t, re.M) else ","('' if 0 else ",B),('B6 other tools FAIL lines ignored',BG," + [l for l in bad if l[:2] != '=>']",'',B),('B7 gone excuses any crash',BG,"(?:-9|126)$","-?\\d+$",B),
('B8 validator returns at a cut report',VA,"expected 1')\n    if len(reports) != 1: return errs","expected 1')\n    if len(reports) != 1 or not m: return errs",B),
('B9 validator: whole-report error dropped',VA,"    if len(reports) != 1 or not m: errs.append(","    if len(reports) != 1: errs.append(",B),
('B10 rc not judged',VA,"if head[0] not in ('0', '1')","if 0",B),
('C1 to_page off',SO,"to_page=name == 'direct'","to_page=False",C),('C2 render redirect off',SO,"if _page_key(pg.url) != _page_key(url) else","if 0 else",C),('C3 any html redirect refused',SO,"_page_key(r.geturl()) != _page_key(url)","r.geturl() != url",C),('C4 html test dropped',SO,"to_page and 'html' in ct.lower() and","to_page and",C),("C5 reason not shown",SO,"if st == 302 or name","if name",C)]
only=sys.argv[1:]
for n,f,a,b,ts in M:
    if only and n.split()[0] not in only: continue
    if f:
        p=W+'/'+f; s=open(p).read(); assert s.count(a)>=1,(n,s.count(a)); 
        s2=s.replace(a,b,1) if n!='A6 singular limit 1e-2' else s.replace(a,b); open(p,'w').write(s2)
        u=subprocess.run([sys.executable,'-I','tools/gmk.py','manifest','--update'],cwd=W+'/kit',capture_output=True,text=True); assert u.returncode==0,u.stdout+u.stderr
    red=[]
    for t in ts:
        t0=time.time()
        try: r=subprocess.run([sys.executable,'-I',f'tests/{t}.py','tools/gmk.py'],cwd=W+'/kit',capture_output=True,text=True,timeout=400); rc=r.returncode
        except subprocess.TimeoutExpired: rc='TIMEOUT'
        if rc or not f: red.append(f'{t} rc={rc} {time.time()-t0:.0f}s '+(' ; '.join(l.strip()[6:].split(' :: ')[0][:80] for l in (r.stdout+r.stderr).splitlines() if l.startswith(('  FAIL  ','FAIL')))[:420] if rc else ''))
    print(f'{"BASE" if not f else "KILLED" if red else "SURVIVED"} {n}: {" | ".join(red)}',flush=True)
    if f: open(p,'w').write(s)
