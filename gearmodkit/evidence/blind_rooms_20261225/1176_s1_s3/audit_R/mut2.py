import subprocess,sys,os,time
K='/home/claude/scratchR/mut/gearmodkit/kit'; T=K+'/tools/'
M=[m for m in [('test_sources_connector',None,None,None),('test_hph_validator',None,None,None),('test_read2',None,None,None),('test_s0_s1_hardening',None,None,None),('test_friction_gates',None,None,None),('test_freeze_two_decisions',None,None,None),('test_s1_check',None,None,None),('test_bom_parse',None,None,None),('test_anchor_specs',None,None,None),('test_anchor',None,None,None),
('test_sources_connector','gmk/sources.py',"if not h.startswith(e['sha'].lower()):","if False:"),
('test_sources_connector','gmk/sources.py',"if not os.path.realpath(to).startswith(os.path.realpath(root) + os.sep):","if False:"),
('test_sources_connector','gmk/sources.py',"if cut: sys.exit(","if False: sys.exit("),
('test_sources_connector','gmk/sources.py',"if was and new is None:","if False:"),
('test_sources_connector','gmk/sources.py',"or m.group().isupper() for m in near","or True for m in near"),
('test_sources_connector','gmk/sources.py',"if set(own) & set(g['urls']):","if False:"),
('test_sources_connector','gmk/sources.py',"if len(own) < len(errs): bad","if False: bad"),
('test_sources_connector','gmk/sources.py',"if old and ents[old]['kind'] == 'excerpt':","if False:"),
('test_sources_connector','gmk/sources.py',"if stem in ents or os.path.exists(to) and sha(to) != h:","if False:"),
('test_sources_connector','gmk/sources.py',"if shots and len(pages) != 1:","if False:"),
('test_sources_connector','gmk/sources.py',"next((str(i) for i, t in enumerate(g['text'].split('\\f'), 1)","next((str(1) for i, t in enumerate(g['text'].split('\\f'), 1)"),
('test_sources_connector','gmk/sources.py',"hit or qt_ok and not opt['--plan']","hit or qt_ok"),
('test_hph_validator','gmk/gate/bridge_gate.py',"if bad and set(named) & ship and not _has_valid_accept(f, ledger):","if bad and set(named) & ship:"),
('test_hph_validator','gmk/gate/bridge_gate.py',"if bad and set(named) & ship and","if bad and"),
('test_hph_validator','gmk/gate/bridge_gate.py',"if not os.path.isdir(d): continue","if True: continue"),
('test_hph_validator','gmk/gate/bridge_gate.py',"if n and net_sha and n == net_sha[:8] for w","for w"),
('test_read2','extra/s1_check.py',"if any(n == o and find(k) != find(l) for i, (n, k) in enumerate(p) for o, l in p[:i]):","if False:"),
('test_read2','extra/s1_check.py',"if len(p) == 2 and r not in by_eye and find(p[0][1]) == find(p[1][1]):","if False:"),
('test_read2','extra/s1_check.py',"(bad if P.pic > .25 else note)","note"),
('test_read2','extra/s1_check.py',"if miss := [r","if False and [r"),
('test_read2','extra/s1_check.py',"if (o.get('dash') or ([],))[0]: continue","pass"),
('test_s1_check','extra/s1_check.py',"if rot and mm and (len(","if False and (len("),
('test_s1_check','extra/s1_check.py',"if n: errs.append(f'FAIL {bn} line {ln}: refs are joined","if False: errs.append(f'FAIL {bn} line {ln}: refs are joined"),
('test_bom_parse','extra/s1_check.py',"if mech(v) and set(refs) <= electric:","if mech(v):"),
('test_friction_gates','extra/s1_check.py',"max(0.1, 0.05 * abs(float(exp_s))) if rule","max(0.1, 0.5 * abs(float(exp_s))) if rule"),
('test_friction_gates','gmk/stage.py',"    if log_bad: issues.append(","    if False: issues.append("),
('test_friction_gates','gmk/spice.py',"HEAT_W = 0.1","HEAT_W = 9"),
('test_s0_s1_hardening','check_sync.py',"        if b and '.' in a: return None\n        return float(f\"{a}{'.' + b if b else ''}e6\")","        return float(f\"{a}e6\")"),
('test_s0_s1_hardening','gmk/highway.py',"if hashlib.sha256(data).hexdigest() != want:","if False:"),
('test_freeze_two_decisions','gmk/freeze.py',"cur = dsp_stamp_line(root, given)","cur = dsp_stamp_line(root)"),
('test_freeze_two_decisions','gmk/freeze.py',"parse_dsp_stamp(dsp_stamp_line(root, given))","parse_dsp_stamp(dsp_stamp_line(root))"),
('test_anchor','gmk/anchor.py',"if m == 'out_dbu' and 'ref_f' in c: meas -=","if False: meas -="),
('test_anchor','gmk/anchor.py',"if abs(row[1] - lv) > 0.3: short","if False: short"),
('test_anchor','gmk/anchor.py',"'128' if m == 'out_dbu'","'auto' if m == 'out_dbu'"),
('test_anchor_specs','gmk/specs.py',"if bad or not dc and (not cond or x <= 0):","if not dc and (not cond or x <= 0):"),
('test_anchor_specs','gmk/specs.py',"elif age > 6: cond = None","elif False: cond = None"),
('test_anchor_specs','gmk/specs.py',"return round(x + 2.218, 1)","return x"),
('test_anchor_specs','gmk/specs.py',"if other and covered(*other): return True","pass"),] if m[1] is None and m[0]=='test_s0_s1_hardening' or m[1] and m[0] in ('test_s0_s1_hardening','test_hph_validator')]
M+=[('test_anchor_specs','gmk/specs.py','round(x + 2.218, 1)','x')]
base={}
for t,f,a,b in M:
    if f:
        p=T+f; s=open(p,encoding='utf8').read()
        if s.count(a)<1: print('NOTFOUND',f,a[:60]); continue
        open(p,'w',encoding='utf8').write(s.replace(a,b,1))
    if f: subprocess.run([sys.executable,'-I',T+'gmk.py','version','--write'],capture_output=True)
    t0=time.time()
    try: r=subprocess.run([sys.executable,'-I',f'gearmodkit/kit/tests/{t}.py','gearmodkit/kit/tools/gmk.py'],cwd='/home/claude/scratchR/mut',capture_output=True,text=True,timeout=400); rc=r.returncode; o=r.stdout+r.stderr
    except subprocess.TimeoutExpired: rc='TIMEOUT'; o=''
    if f: open(p,'w',encoding='utf8').write(s)
    nf=[l.strip()[:90] for l in o.splitlines() if l.strip().startswith('FAIL')][:3]
    if not f: base[t]=rc
    print(('BASE  ' if not f else 'KILLED ' if rc and not base.get(t) else 'SURVIVED' if not rc else 'BASERED'),t,rc,f'{time.time()-t0:.0f}s',f and a[:75].replace('\n',' '),nf,flush=True)
