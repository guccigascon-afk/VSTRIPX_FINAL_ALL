import sys,os,subprocess,tempfile,shutil
KIT=os.path.abspath(sys.argv[1]); G=KIT+'/tools/gmk.py'; T=tempfile.mkdtemp(dir='/home/claude/scratchV')
MOD="* gmk: UNVERIFIED src=x\n.MODEL 1N4148 D (IS=2.52e-9 N=1.752 RS=0.568)\n"
def ladder(n,tot,diodes=False,rheo=0,caps=True,shunt='100k'):
    l=['.section MAIN 1']; k=0
    for i in range(n):
        a='IN' if i==0 else f'N{i}'; b='OUT' if i==n-1 else f'N{i+1}'
        l.append(f'P{i+1} POT {tot[i%len(tot)]} HI={a} W=W{i+1} LO=0V'); l.append(f'R{i+1} R 4k7 1=W{i+1} 2={b}')
        l.append(f'R{i+101} R {shunt} 1={b} 2=0V')
        if caps and i%3==0: l.append(f'C{i+1} C 1n 1={b} 2=0V')
        if diodes and i%4==1: l.append(f'D{i+1} DIODE 1N4148 A={b} K=0V'); l.append(f'D{i+51} DIODE 1N4148 A=0V K={b}')
    return '\n'.join(l+[''])
def mixer(n,tot,diodes=False,load='1M',ser='100k',open_=False):
    l=['.section MAIN 1']
    for i in range(n):
        l.append(f'P{i+1} POT {tot[i%len(tot)]} HI=IN W=W{i+1} LO=0V'); l.append(f'R{i+1} R {ser} 1=W{i+1} 2=OUT')
        if i%3==0: l.append(f'C{i+1} C 1n 1=W{i+1} 2=0V')
        if diodes and i%4==1: l+= [f'D{i+1} DIODE 1N4148 A=W{i+1} K=0V',f'D{i+51} DIODE 1N4148 A=0V K=W{i+1}']
    return '\n'.join(l+[f'R200 R {load} 1=OUT 2=0V',''])
def tone(n,tot,diodes): # rheostats in series with caps: one element each
    l=['.section MAIN 1','R300 R 10k 1=IN 2=OUT']
    for i in range(n):
        l+=[f'P{i+1} RHEOSTAT {tot[i%len(tot)]} 1=OUT 2=X{i+1}',f'C{i+1} C {i+1}n 1=X{i+1} 2=0V']
    if diodes: l+=['D1 DIODE 1N4148 A=OUT K=0V','D2 DIODE 1N4148 A=0V K=OUT']
    return '\n'.join(l+['R200 R 100k 1=OUT 2=0V',''])
cases=[(f'mixer{2*n}{"nl" if d else ""}',mixer(n,['10k','1M','100k'],d)) for n in (4,5,8,16) for d in (0,1)]+[(f'rheo{n}{"nl" if d else ""}',tone(n,['10k','1M','5M'],d)) for n in (9,32) for d in (0,1)]
cases+=[(f'laddernl{2*n}',ladder(n,['10k','1M'],True)) for n in (5,16)]
cases+=[(f'grid_{t}_x2',mixer(2,[t],0,'10M','1M').replace('C1 C 1n 1=W1 2=0V\n','')) for t in ('500k','1M','2M2','5M','10M')]
flags=sys.argv[2:] ; bad=0
for name,net in cases:
    d=T+'/'+name.split()[0]; os.makedirs(d); open(d+'/c.net','w').write(net); open(d+'/models.lib','w').write(MOD); open(d+'/map.tsv','w').write('# name\texpr\tsource\tstatus\tvalue\n')
    n=net.count(' POT ')+net.count(' RHEOSTAT ')
    p=subprocess.run([sys.executable,'-I',G,'dk','emit','c.net','--models','models.lib','--map','map.tsv','--in','IN','--out','OUT','--gnd','0V','--config','MAIN='+','.join(f'P{i+1}=0.5' for i in range(n)),'--name','syn','--outdir','o'],cwd=d,capture_output=True,text=True,timeout=120)
    if p.returncode: print(name,'emit rc',p.returncode,(p.stdout+p.stderr)[-300:]); bad=1; continue
    c=subprocess.run(['g++','-O2','-std=c++17','-Io',*flags,'/home/claude/scratchV/t/pots.cpp','-o','h'],cwd=d,capture_output=True,text=True,timeout=300)
    if c.returncode: print(name,c.stderr[-600:]); bad=1; continue
    r=subprocess.run(['./h'],cwd=d,capture_output=True,text=True,timeout=200); print(name,'rc',r.returncode,(r.stdout+r.stderr[-1500:]).strip(),flush=True); bad|=r.returncode
shutil.rmtree(T); sys.exit(bool(bad))
