import sys,subprocess,re
from cmp import *
ref,var=sys.argv[1],sys.argv[2]; cfgs=[int(x) for x in (sys.argv[3] if len(sys.argv)>3 else "0,3,5").split(',')]
pds=[float(x) for x in (sys.argv[4] if len(sys.argv)>4 else "0.5").split(',')]
def run(b,*a):
    o=f"/tmp/claude-0/s/965460109556/scratchpad/cpu/out/{b}_{'_'.join(map(str,a))}.f32"
    if b not in('h_base','h_truth') or not os.path.exists(o):
        e=subprocess.run([f"./{b}",*map(str,a[:4]),o,a[4],str(a[5])],capture_output=True,text=True).stderr
        open(o+'.log','w').write(e)
    return load(o),open(o+'.log').read()
os.makedirs('out',exist_ok=True); W=-999
for c in cfgs:
  for pd in pds:
    for f in (60,1000,5000,15000):
      row=[]
      for l in (-30,-18,-6,0):
        a,_e=run(ref,c,f,l,24000,'sine',pd); b,e=run(var,c,f,l,24000,'sine',pd)
        n=null(b,a); W=max(W,n)
        Ha,Aa=harm(a,f);Hb,Ab=harm(b,f)
        dh=max(abs(x-y) for x,y in zip(Ha,Hb) if x is not None and x>-120) if any(x is not None and x>-120 for x in Ha) else 0
        fl=lambda s:re.search(r'solve ([\d.]+) fails (\d+)',s).groups()
        row.append(f"{n:7.1f} dH{dh:.3f} al{Aa:.0f}/{Ab:.0f} it{fl(_e)[0][:4]}/{fl(e)[0][:4]} F{fl(_e)[1]}/{fl(e)[1]}")
      print(c,pd,f,' | '.join(row),flush=True)
print('WORST',W)
