import os
src=open('/home/claude/scratchV/t/src_attack_f_n.py').read().split("def case(")[0].replace("sys.argv[1]","'/home/claude/scratchV/wn/gearmodkit/kit/tools/gmk.py'")
exec(src)
t='/home/claude/scratchV/fix_t'; subprocess.run(['rm','-rf',t]); os.makedirs(t); P=t+'/p'; os.makedirs(P+'/sources'); open(P+'/DECISIONS.md','w').write('# Testgear 0.1\n')
def g(*a): r=subprocess.run([sys.executable,'-I',G,*a,'--root',P],capture_output=True,text=True,env=env,timeout=60); print('$',*[x.replace(B,'B') for x in a],'\nrc',r.returncode,(r.stdout+r.stderr).replace(B,'B')[-900:])
ok('/other'); mv('/patent/US9zz','/other'); u=B+'/patent/US9zz'; mv('/web/2/'+u,'/web/20200102/'+B+'/other'); ok('/web/20200102/'+B+'/other')
g('sources','fetch','patent',u); print(open(P+'/sources/ev/S001.txt').read()[:420].replace(B,'B')); g('sources','audit')
mv('/m1','/other'); mv('/m2','/other'); g('sources','fetch','bench',B+'/m1'); g('sources','fetch','bench',B+'/m2'); g('sources','audit')
subprocess.run(['rm','-rf',t])
