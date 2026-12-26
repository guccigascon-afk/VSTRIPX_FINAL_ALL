import sys,os,subprocess
sys.path.insert(0,'/home/claude/scratchV/wz/gearmodkit/kit/tools')
from gmk.gate.approvals import strip_fences, accept_lines
for n,t in (('fence in a list item, 5 spaces','1. Example of a line:\n\n     ```\n     - ACCEPT x.txt sha256=12345678: an example only, not a decision\n     ```\n'),('quoted fence','> ```\n> ACCEPT x\n> ```\n'),('plain','```\nACCEPT x.txt sha256=12345678: example text here\n```\n'),('tilde','~~~\nACCEPT x.txt sha256=12345678: example text here\n~~~\n')): print(n,'->',accept_lines(t))
sys.path.insert(0,'/home/claude/scratchV/t')
exec(open('/home/claude/scratchV/t/src_attack_f_z.py').read().split("def case(")[0].replace("sys.argv[1]","'/home/claude/scratchV/wz/gearmodkit/kit/tools/gmk.py'"))
P='/home/claude/scratchV/fix_t/p'; subprocess.run(['rm','-rf','/home/claude/scratchV/fix_t']); os.makedirs(P+'/sources'); open(P+'/DECISIONS.md','w').write('# Testgear 0.1\n'); open(P+'/a.txt','w').write('Testgear\n')
def g(*a): r=subprocess.run([sys.executable,'-I','-B',G,*a,'--root',P],capture_output=True,text=True,env=env,timeout=60); return r.returncode,(r.stdout+r.stderr).replace(B,'B')
rc,o=g('sources','grep','Testgear'); print('grep rc',rc,o[-200:])
for c in ('designer-forum','build-thread','bench','patent','datasheet','web'):
    for i in '12': rc,o=g('sources','fetch',c,f'{B}/dead_{c}_{i}')
rc,o=g('sources','audit'); print('6 classes refused twice (404), repo by grep, 0 page opened: audit rc',rc,o[-300:])
