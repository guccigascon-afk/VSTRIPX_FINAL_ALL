import sys,os,subprocess,numpy as np
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/home/user/w/v/gearmodkit/kit/tools')
from gmk.ospick import wave,nmr,MUSIC,SINES
from scipy.signal import resample_poly
tag,vin=sys.argv[1],float(sys.argv[2]); fs=48000;n=fs+4800+2400
prods=[('base',2),('t0.505',2),('t0.51',2),('t0.5263',2),('t0.5556',2),('base',4),('t0.5263',4)]
os.makedirs('tmp',exist_ok=True)
def run(a):
    b,k,s,l=a; u=f'tmp/{tag}_{b}_{k}_{abs(hash((s,l)))%10**9}'; x=vin*10**(l/20)*wave(s,fs*k,n); x.tofile(u+'.i')
    r=subprocess.run([f'./{tag}_{b}',str(fs*k),u+'.i',u+'.o'],capture_output=True,text=True,timeout=500); y=np.fromfile(u+'.o'); os.remove(u+'.i');os.remove(u+'.o')
    return resample_poly(y,1,k), r.stdout.split()
w=slice(n-fs-2400,n-2400)
SINES.update({f'{f/1000:g} kHz sine':(f,) for f in (8003,12007,15013)}); cases=[(s,l) for l in (-6,-3,0,3) for s in (*list(SINES)[2:],*MUSIC[2:3],MUSIC[4])]
jobs=[('base',16,s,l) for s,l in cases]+[(b,k,s,l) for b,k in prods for s,l in cases]
with ThreadPoolExecutor(4) as ex: R=dict(zip(jobs,ex.map(run,jobs)))
print(tag,'NMR dB (<=0 inaudible) | columns',[f'{b}@{k}x' for b,k in prods])
for s,l in cases:
    ref=R[('base',16,s,l)][0][w]; print(f'{l:+3d} {s[:24]:24s}',' '.join(f'{nmr(ref,R[(b,k,s,l)][0][w]-ref,fs,music=True)[0]:+8.1f}' for b,k in prods),'  ref fails',R[('base',16,s,l)][1][0])
print('CPU % mono, mean      ',' '.join(f'{np.mean([float(R[(b,k,s,l)][1][1]) for s,l in cases]):8.1f}' for b,k in prods))
print('fails                 ',' '.join(f'{sum(int(R[(b,k,s,l)][1][0]) for s,l in cases):8d}' for b,k in prods))
