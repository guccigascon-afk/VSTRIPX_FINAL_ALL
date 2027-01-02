import os,sys;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *;BB=dict(B);net,op,lv=C['mp573'];src=open(HERE+'nn.py').read();a=src.index('def T(');b=src.index('def emitb');fsr=96000;exec(src[a:b])
for v in sys.argv[1:] or ('0.12039',):
    d='kn_'+v;os.makedirs(d,exist_ok=True);o={**BB,**op,'--set':op['--set'].replace('0.12039',v)};q=emit_cmd(G,net,o,d);assert q.returncode==0;open(d+'/a.cpp','w').write(open(HERE+'net.cpp').read());assert subprocess.run(['g++','-O3','-march=native','-ffast-math','-fno-finite-math-only','-fno-access-control','-std=c++17','-I'+d,d+'/a.cpp','-o',d+'/a']).returncode==0
    sg=[(s,l) for s in list(MUSIC)+list(SINES)+['LA kick','LA gtr','LA 1k'] for l in lv];ar=[]
    for i,(s,l) in enumerate(sg): T(s,l,48000).tofile(f'{d}/x{i}');ar+=[f'{d}/x{i}',f'{d}/y{i}']
    g=subprocess.run([d+'/a','96000',HERE+'net_mp573_48_32.bin',*ar],capture_output=True,text=True);t=np.array([q.split() for q in g.stdout.split('\n') if q],float);print('ns mang %.0f..%.0f | Newton %.0f..%.0f'%(t[:,0].min(),t[:,0].max(),t[:,1].min(),t[:,1].max()))
    for l in lv:
        r=[]
        for i,(s,m) in enumerate(sg):
            if m==l: y=np.fromfile(f'{d}/y{i}').reshape(2,-1)[:,16000:];y=y-y[0].mean();e=y[1]-y[0];r.append('%+.0f/%.0f'%(nmr(y[0],e,fsr,music=True)[0],20*np.log10(np.std(e)/np.std(y[0]))))
        print('num P2',v,l,'dBu',*r,flush=True)
