import re,subprocess,sys,os,json,shlex
from concurrent.futures import ThreadPoolExecutor
P='/home/user/gmk-gears/rude_tube_proj_src'; os.chdir(P); K='../../kit-solver/gearmodkit/kit/tools/gmk.py'
h=open('dsp/source/rudetube_dk.h',encoding='utf8').read(); C=re.findall(r'^// (\w+): --set (\S+) \|',h,re.M)
B=['--models','spice/models.lib','--map','sync_map.tsv','--gnd','GND,0V','--rs','150','--in','XLR_IN_2,XLR_IN_3','--out','XLR_OUT_2,XLR_OUT_3','--load','XLR_OUT_2,XLR_OUT_3=10k']
def run(a):
    r=subprocess.run([sys.executable,'-I',K,*a],capture_output=True,text=True); return r.returncode,'# cmd: '+shlex.join(['python3','-I',K,*a])+f'\n# rc {r.returncode}\n'+r.stdout+r.stderr
stamp=subprocess.run([sys.executable,'-I',K,'dsp-stamp','--root','.'],capture_output=True,text=True).stdout
if sys.argv[1]=='verify':
    out=[]
    for l in ('-30','-12','0','6'):
        rc,t=run(['dk','verify-cpp','netlist/RUDETUBE_R7.net',*B,'--config',';'.join(f'{n}={s}' for n,s in C),'--os','8','--level',l,'--outdir','dsp/source','--name','rudetube']); out.append(t); print(l,rc,t[-300:],flush=True)
    open(P+'/evidence/verify_cpp_r7_product.txt','w').write('# shipped header (cut SWA_2, 8x, plugin mode setRtMode) against the undivided Python dk at -30, -12, 0, +6 dBu\n'+stamp+'\n'.join(out))
else:
    jobs=[(i,n,s,f) for i,(n,s) in enumerate(C) for f in ('60','1000','5000')]
    def one(j):
        i,n,s,f=j; return j,run(['audit-4b','netlist/RUDETUBE_R7.net',*B,'--set',s,'--dsp','dsp','--params',json.dumps({'config':i,'pot_P_BIAS':0.5,'pot_P_DRIVE':0.5,'pot_P_OUT':0.15}),'--levels','-30,-12,6','--f',f,'--sec','0.5'])
    res=[]
    with ThreadPoolExecutor(2) as ex:
        for r in ex.map(one,jobs): res.append(r); print(r[0][1],r[0][3],r[1][0],flush=True)
    bad=sum(r[1][0]!=0 for r in res)
    open(P+'/evidence/audit4b_r7.txt','w').write(f'# audit-4b, shipped product against the 8x reference, 13 configurations x 60 / 1000 / 5000 Hz x -30 / -12 / +6 dBu (0 dBFS)\n# result: {39-bad} of 39 runs exit 0\n'+stamp+'\n'.join(f'## {j[1]} {j[3]} Hz\n{t}' for j,(rc,t) in res)); print('BAD',bad)
