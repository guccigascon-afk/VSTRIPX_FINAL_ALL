import re
s=open('/home/claude/scratchR/n2_r2.py').read(); exec(s[:s.index("go('base'")]); sys.path.insert(0,'/home/claude/scratchR/new2/gearmodkit/kit/tools')
from gmk.gate.s1_gate import _netgen
from gmk.core import sha
import subprocess
sq=lambda x,y,r=1.7: path([(x-r,y-r),(x+r,y-r),(x+r,y+r),(x-r,y+r)],'h f')
tail = zig(300, 75) + text(302, 67, 'R4') + wire((290, 75), (300, 75)) + gnd(290, 75) + zig(440, 75) + text(442, 67, 'R5') + wire((454.4, 75), (470, 75)) + gnd(470, 75); bom45='R4,1k,\nR5,1k,\n'
def gate(n,edit):
    p=t+'/P_'+n; os.makedirs(p+'/netlist'); os.makedirs(p+'/sources'); os.makedirs(p+'/evidence'); x=open(f'{t}/{n}.net').read(); open(p+'/sources/read2.net','w').write(x); open(p+'/netlist/A.net','w').write(edit(x))
    G='/home/claude/scratchR/new2/gearmodkit/kit/tools/'; r=subprocess.run([sys.executable,'-I',G+'extra/s1_check.py','lvs','netlist/A.net','sources/read2.net','--save','evidence/netgen.txt'],cwd=p,capture_output=True,text=True)
    open(p+'/DECISIONS.md','w').write('# X\n\n## Gate\n\n- board: MAIN\n\n## Netlist (nguồn duy nhất)\n\n| Netlist | File | sha256 | Ngày |\n|---|---|---|---|\n| A | netlist/A.net | '+sha(p+'/netlist/A.net',8)+' | 2026 |\n')
    print('lvs rc',r.returncode,'=> gate netgen:',_netgen(p,open(p+'/DECISIONS.md').read()))
rc,o,nets,_=read('j',[page1(cross=wire((314.4,75),(440,75))+sq(400,75)+tail),page2],bom=bom45); print('read2 (square dot at 1:400,75 on a page with round dots) rc',rc,o.strip()); gate('j',lambda x:x+'\n')
rc,o,nets,_=read('inc',[page1(cross=wire((330,130),(370,130)),dots=0),page2]); print('read2 INCOMPLETE rc',rc,o.strip()[:200]); gate('inc',lambda x:FIRST)
