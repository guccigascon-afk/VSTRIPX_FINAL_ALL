import sys,time,cProfile,pstats,math
sys.path.insert(0,sys.argv[1]+'/tools')
import numpy as np
from gmk.dk import dk_setup
w='/home/claude/lanes/log_A4/w/'
S=dk_setup(w+'big.net',{'--board':None,'--set':'','--close':'','--gnd':'0V','--map':w+'big_map.tsv','--models':sys.argv[1]+'/models/audio_std.lib','--load':'','--in':'IN','--out':'OUT','--f':'1000','--ppc':'512','--rs':'0'})
M=S['model']; n=1024; u=math.sqrt(2)*.7746*1e-3*np.sin(2*math.pi*np.arange(n)/512)
t=time.time(); M.run(u[:0]); t0=time.time()-t
t=time.time(); y=M.run(u); t1=time.time()-t
import hashlib; print('dc s',round(t0,3),'ms/sample',round((t1-t0)/n*1e3,4),'y sha',hashlib.sha256(y.tobytes()).hexdigest()[:16])
if len(sys.argv)>2:
    p=cProfile.Profile(); p.enable(); M.run(u); p.disable(); pstats.Stats(p).sort_stats('tottime').print_stats(16)
