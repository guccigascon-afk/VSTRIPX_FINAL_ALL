import sys,os,subprocess,tempfile,shutil
KIT=os.path.abspath(sys.argv[1]); G=KIT+'/tools/gmk.py'; T=tempfile.mkdtemp(dir='/home/claude/scratchV')
MOD="* gmk: UNVERIFIED src=x\n.MODEL D1N4148 D (IS=2.52e-9 N=1.752 RS=0.568)\n.MODEL 1N4148 D (IS=2.52e-9 N=1.752 RS=0.568)\n"
def ladder(n,tot,diodes=False,rheo=0,caps=True,shunt='100k'):
    l=['.section MAIN 1']; k=0
    for i in range(n):
        a='IN' if i==0 else f'N{i}'; b='OUT' if i==n-1 else f'N{i+1}'
        l.append(f'P{i+1} POT {tot[i%len(tot)]} HI={a} W=W{i+1} LO=0V'); l.append(f'R{i+1} R 4k7 1=W{i+1} 2={b}')
        l.append(f'R{i+101} R {shunt} 1={b} 2=0V')
        if caps and i%3==0: l.append(f'C{i+1} C 1n 1={b} 2=0V')
        if diodes and i%4==1: l.append(f'D{i+1} DIODE 1N4148 A={b} K=0V'); l.append(f'D{i+51} DIODE 1N4148 A=0V K={b}')
    return '\n'.join(l+[''])
cases=[(f'lin{2*n}',ladder(n,['10k'])) for n in (4,5,8,12,16)]+[(f'mix{2*n}',ladder(n,['1k','1M','100k','2M2'])) for n in (4,5,8,16)]+[(f'nl{2*n}',ladder(n,['10k','100k'],True)) for n in (5,8,16)]+[(f'nlmix{2*n}',ladder(n,['1k','1M','100k','2M2'],True)) for n in (5,16)]+[('hiz_1M_open10M',ladder(5,['1M'],shunt='10M')),('hiz_2M2x2 (4 elements)',ladder(2,['2M2'],shunt='10M'))]
flags=sys.argv[2:] ; bad=0
for name,net in cases:
    d=T+'/'+name.split()[0]; os.makedirs(d); open(d+'/c.net','w').write(net); open(d+'/models.lib','w').write(MOD); open(d+'/map.tsv','w').write('# name\texpr\tsource\tstatus\tvalue\n')
    n=net.count(' POT ')
    p=subprocess.run([sys.executable,'-I',G,'dk','emit','c.net','--models','models.lib','--map','map.tsv','--in','IN','--out','OUT','--gnd','0V','--config','MAIN='+','.join(f'P{i+1}=0.5' for i in range(n)),'--name','syn','--outdir','o'],cwd=d,capture_output=True,text=True,timeout=120)
    if p.returncode: print(name,'emit rc',p.returncode,(p.stdout+p.stderr)[-300:]); bad=1; continue
    c=subprocess.run(['g++','-O2','-std=c++17','-Io',*flags,'/home/claude/scratchV/t/pots.cpp','-o','h'],cwd=d,capture_output=True,text=True,timeout=300)
    if c.returncode: print(name,c.stderr[-600:]); bad=1; continue
    r=subprocess.run(['./h'],cwd=d,capture_output=True,text=True,timeout=200); print(name,'rc',r.returncode,(r.stdout+r.stderr[-1500:]).strip(),flush=True); bad|=r.returncode
shutil.rmtree(T); sys.exit(bool(bad))
