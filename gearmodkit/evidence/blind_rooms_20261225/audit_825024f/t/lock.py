import subprocess,sys,os,shutil,re,hashlib
KIT=os.path.abspath(sys.argv[1]); G=KIT+'/tools/gmk.py'; T='/home/claude/scratchV/lk'; shutil.rmtree(T,ignore_errors=True)
os.makedirs(T+'/fixtures'); os.symlink(KIT,T+'/kit'); P=T+'/fixtures/p'; shutil.copytree(KIT+'/../fixtures/handwritten_ref',P)
def g(*a,t=300): r=subprocess.run([sys.executable,'-I','-B',G,*a],cwd=P,capture_output=True,text=True,timeout=t); return r.returncode,r.stdout,r.stderr
def gate(w):
    rc,o,e=g('check','--root','.','--release'); print(f'{w}: gate rc={rc}',*[l[:330] for l in o.splitlines() if 'superseded/' in l],sep='\n     ')
gate('clean project'); S=P+'/tests/superseded'; os.makedirs(S)
# 1. a first audit-4b on a DSP with a bug, then the DSP is mended
c=re.search(r'^# cmd: .*?gmk.py (.*)$',open(P+'/tests/audit4b_ref.txt').read(),re.M)[1].split()
d=open(P+'/source/ModelData.h').read(); open(P+'/source/ModelData.h','w').write(d.replace('R5 = 10000.0','R5 = 5000.0')); assert open(P+'/source/ModelData.h').read()!=d
rc,o,e=g(*c); open(P+'/source/ModelData.h','w').write(d); print('real audit-4b on the buggy DSP rc',rc,'|',[l for l in o.splitlines() if l.startswith(('=>','# dsp sha'))][:2],e[-200:])
f=S+'/audit4b_first.txt'; open(f,'w').write(o); gate('1. DSP mended, the old failing audit-4b (other dsp sha, same netlist) put in superseded/')
D=P+'/DECISIONS.md'; t=open(D).read(); open(D,'a').write(f'- ACCEPT tests/superseded/audit4b_first.txt sha256={hashlib.sha256(open(f,"rb").read()).hexdigest()[:8]}: made on the DSP before the R5 fix, replaced\n'); gate('   with an ACCEPT line'); open(D,'w').write(t); os.remove(f)
# 2. os-pick with a short list, then the longer list that passes
a=['os-pick','netlist/REF.net','--models','spice/models.lib','--map','sync_map.tsv','--board','MAIN','--gnd','0V','--in','IN','--out','OUT','--set','P1=0.6','--dbfs','0','--vfs-in','6','--vfs-out','6']
rc,o,e=g(*a,'--os-list','1',t=300); x=e+o; print('real os-pick --os-list 1 rc',rc,'|',[l[:200] for l in x.splitlines() if l.startswith(('=>','FAIL')) or 'no tested' in l]); 
open(S+'/os_pick_first.txt','w').write(x)
rc,o,e=g(*a,'--os-list','2,4,8',t=300); print('real os-pick --os-list 2,4,8 rc',rc,'|',[l[:200] for l in (e+o).splitlines() if l.startswith(('=>','FAIL')) or 'no tested' in l]); open(P+'/tests/os_pick_ok.txt','w').write(e+o)
gate('2. first os-pick (list too short) put in superseded/, as the kit itself says'); shutil.rmtree(S); os.remove(P+'/tests/os_pick_ok.txt'); os.makedirs(S)
# 3. audit-diff of an older kit, replaced
x=open(P+'/tests/audit_diff_ref.txt').read(); y=re.sub(r'(=== LAYER 1B[^\n]*\n).*?(?==== )',r'\1SKIPPED (transistors)\n',x,flags=re.S); assert y!=x; open(S+'/audit_diff_old.txt','w').write(y); gate('3. audit-diff of an older kit (LAYER 1B SKIPPED) put in superseded/, new one in tests/')
shutil.rmtree(T)
