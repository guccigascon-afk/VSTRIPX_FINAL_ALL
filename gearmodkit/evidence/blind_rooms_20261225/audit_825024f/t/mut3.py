import subprocess,sys,os,shutil,time
SRC='/home/claude/scratchV/wz/gearmodkit'; W='/home/claude/scratchV/mut3/gearmodkit'
shutil.rmtree('/home/claude/scratchV/mut3',ignore_errors=True); shutil.copytree(SRC,W)
RT='kit/templates/gmk_dk_runtime.h'; CO='kit/tools/gmk/dk/common.py'; BG='kit/tools/gmk/gate/bridge_gate.py'; VA='kit/tools/gmk/gate/validators.py'; SO='kit/tools/gmk/sources.py'; CM='kit/tools/gmk/gate/commands.py'; WG='kit/tools/gmk/gate/wrapper_gate.py'; CR='kit/tools/gmk/core.py'
A=['test_d4_rt_pot_ydc']; B=['test_hph_validator']; C=['test_sources_fetch','test_sources_browser']; N=['test_a2_timeout_hardening','test_bundle3_vca_hardening','test_bundle3b_freeze_wrapper','test_w8_v4_fixes','test_w10_slot1_phase20','test_w12_hardening']
M=[('base',None,'','',N+['test_inner_steps','test_selftest_contract','test_slim_portable','test_sources_fetch','test_gate_integrity']),
('D1 anchor not moved off the ends',RT,'if (atEnd) rebuild(2 * fs);','if (atEnd) { pot = saved; atEnd = false; }',A),('D2 no way back to the real pots',RT,'if (atEnd) { const std::vector<double> x = saved; setPots(x.data(), true); dcStale = false; }','',A),('D3 fails not counted',RT,'++fails;                                                        // the knob did not move: never without a sign','',A),
('D4 no check in partition',CO,'    pots_live(name, pots)\n','',A),
('E1 archive step not compared',SO,"page=url) if name","page=url if name == 'direct' else None) if name",C),('E2 meta refresh ignored',SO,"if b'<' in got[2][:200] else None","if 0 else None",C),('E3 browser step not compared',SO,"return _sent_on(url, pg.url) or (","return (",C),('E4 archive prefix not taken off',SO,"at = re.sub(r'^https?://[^/]+/web/\\d+[a-z_]*/(?=https?:)', '', at, flags=re.I)","at = at",C),
('F1 superseded audit-4b not read',BG,"if bad_a and not","if 0 and not",N[3:4]+['test_gate_integrity']),('F2 wrapper: hidden .h not seen',WG,"f.lower().endswith(_src_exts) or ","",N),('F3 probe outside the project',CR,"if not _inside(root, os.path.realpath(p)):","if 0:",N),('F4 all-blocked rule off',SO,"if blocked and found_count == 0 and","if 0 and",N[3:4]),
('G1 FAILED of the whole file not read',BG," + re.findall(r'^!!! .*$|^(?!.*\\b0 FAILED\\b).*\\bFAILED\\b.*$', t, re.M)","",B),('G2 crash rc list',VA,"-(?:4|6|7|8|10|11)|","",B),('G3 last line kept',VA,"if '=== Validation Report: ' in body and","if 0 and",B)]
only=sys.argv[1:]
for n,f,a,b,ts in M:
    if only and n.split()[0] not in only: continue
    if f:
        p=W+'/'+f; s=open(p).read()
        if s.count(a)<1: print('NOT APPLIED',n,flush=True); continue
        open(p,'w').write(s.replace(a,b,1)); u=subprocess.run([sys.executable,'-I','tools/gmk.py','manifest','--update'],cwd=W+'/kit',capture_output=True,text=True); assert u.returncode==0
    red=[]
    for t in ts:
        t0=time.time()
        try: r=subprocess.run([sys.executable,'-I',f'tests/{t}.py','tools/gmk.py'],cwd=W+'/kit',capture_output=True,text=True,timeout=300); rc=r.returncode
        except subprocess.TimeoutExpired: rc='TIMEOUT'
        if rc or not f: red.append(f'{t} rc={rc} {time.time()-t0:.0f}s '+(' ; '.join(l.strip()[:110] for l in (r.stdout+r.stderr).splitlines() if l.strip().startswith(('FAIL','AssertionError')))[:230] if rc else ''))
    print(f'{"BASE" if not f else "KILLED" if red else "SURVIVED"} {n}: {" | ".join(red)}',flush=True)
    if f: open(p,'w').write(s)
