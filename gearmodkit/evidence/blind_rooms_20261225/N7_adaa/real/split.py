# Is the one-block solver block-triangular? K = Nv A^-1 Ni of the full circuit at 4x (192 kHz)
from common import *
S=dk_setup(NET,opt()); m=S['model']; m.set_fs(192000.); K=m.Kmat
lab=[]
for d in S['devs']:
    n={'V':2}.get(d['kind'],1); lab+=[f"{d['ref']}.{d['kind']}{j if n>1 else ''}" for j in range(n)]
print('\n'.join(S['head'])); print('port scale-free influence |K_ij| (row = driven port, col = source part)')
print(' '*16+' '.join(f'{x[:9]:>9s}' for x in lab))
for i,r in enumerate(K): print(f'{lab[i]:16s}'+' '.join(f'{x:9.1e}' for x in r))
