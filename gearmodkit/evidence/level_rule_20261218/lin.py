from grid import *
from gmk import ospick
M='../../../mp573_gate/'
mp,mo,_=C['mp573']; mo={**mo,'--map':M+'docs/sync_map.tsv','--models':M+'spice/models.lib'}
sg=MUSIC
def go(name,net,o,posn,lv,osf=2):
    o={**B,**o}
    k,t=ospick.auto_linearize(G,net,o,posn,osf,lv,1e-9,sg,0.); print('##',name,lv); print('\n'.join(t),flush=True); return k
p,po,_=C['preamp']; j,jo,_=C['jfetdi']
a=go('preamp7 hot',p,po,[''],[-20,5.2]); b=go('preamp7 0 dBFS',p,po,[''],[-20,-.8])
go('jfetdi 0 dBFS, P1=.5 only',j,jo,['SW1=LO,P1=0.5'],[-20,-.8]); go('jfetdi -6 dBFS',j,jo,['SW1=LO,P1=0.5'],[-20,-6.8])
go('mp573 MIC10 0 dBFS',mp,mo,[mo['--set']],[4,22]); go('mp573 MIC10 -6 dBFS',mp,mo,[mo['--set']],[4,16])
# what the 0 dBFS choice costs when the user pushes
for tag,parts in (('hot pick',a),('0 dBFS pick',b)):
    for l in (-.8,2.2,5.2):
        xs=[amp(l)*X[s,2] for s in ('full','sawtooth',*REAL)]
        r=oracle_runs(G,p,{**B,**po},96000.,xs); y=oracle_runs(G,p,{**B,**po,'--linearize':','.join(parts)},96000.,xs,False)
        print(tag,f'{l:+.1f} dBu','unstable' if y is None else ' '.join(f'{s}:{nmr(dn(u,2)[w],(dn(v,2)-dn(u,2))[w],48000,music=True)[0]:.0f}' for s,u,v in zip(('full','saw',*REAL),r,y)),flush=True)
