sys_=__import__('sys');sys_.path.insert(0,'/mnt/project-files/audit_2512/adaa/real')
from common import *
import time
o=8; w=lambda s:[.1*wave(MUSIC[3],FS*o,s*FS)]
def ns(op_,scale=1):
    t=[]
    for s in (2,8):
        x=[scale*w(s)[0]]; a=time.time(); kit(op_,x,FS*o); t.append(time.time()-a)
    return (t[1]-t[0])/(6*FS*o)*1e9
for k in range(2):
    a=ns(opt()); b=ns(opt(o='TP3',load='')); c=ns(opt(i='TP4'),100.); print(f'HIGH 0.1 V pink noise, 8x, ns per sample: full 12 ports {a:.0f} | T1 tubes zeners (7) {b:.0f} | T2 (1) {c:.0f}',flush=True)
