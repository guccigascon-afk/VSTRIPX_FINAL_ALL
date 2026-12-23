import subprocess,re,sys,os
from cmp import *
W=-999;F=0
for c in range(13):
  for pd,pts in ((0.5,[(60,0),(1000,-18),(1000,0),(5000,-6),(15000,-18),(15000,0)]),(1.0,[(1000,0),(15000,0)])):
    for f,l in pts:
      r={}
      for b in ('h_truth',sys.argv[1]):
        o=f'out/{b}_{c}_{f}_{l}_{pd}.f32'
        if b!='h_truth' or not os.path.exists(o):
          e=subprocess.run([f'./{b}',str(c),str(f),str(l),'9600',o,'sine',str(pd)],capture_output=True,text=True).stderr; open(o+'.log','w').write(e)
        r[b]=(load(o),int(re.search(r'fails (\d+)',open(o+'.log').read())[1]))
      n=null(r[sys.argv[1]][0],r['h_truth'][0]); W=max(W,n); F+=r[sys.argv[1]][1]
      print(c,pd,f,l,'null %.1f fails %d (truth %d)'%(n,r[sys.argv[1]][1],r['h_truth'][1]),flush=True)
print('WORST',W,'FAILS',F)
