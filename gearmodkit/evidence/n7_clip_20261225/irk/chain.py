"""chain.py <test_inner_steps.py> <gmk.py>: two hard clippers in series (partitioned chain) against the plain chain at 64x and 128x: NMR by rate, steps and level."""
import sys,re
src=open(sys.argv[1],encoding='utf8').read(); G=sys.argv[2]; cut=src.index('for c, k, A in ((\'opclip\''); sys.argv=['x',G]; exec(src[:cut])
def dec(k,st,A,s):
    y,bad,L,_=run('chain',FS*k,st,A*wave(MUSIC[s],FS*k,N)); return resample_poly(np.concatenate([y[L:],np.zeros(L)]),1,k)[W]
for A in (12.,3.):
    for s in (4,2):
        r=dec(128,-1,A,s); print(f'level {A:g} V "{MUSIC[s][:14]}" ref plain 128x |',' '.join(f'plain{k}x {nmr(r,dec(k,-1,A,s)-r,FS,music=True)[0]:+.1f}' for k in (4,16,24,32,64)),'|',' '.join(f'inner {k}x/{st} {nmr(r,dec(k,st,A,s)-r,FS,music=True)[0]:+.1f}' for k,st in ((4,2),(4,3),(4,4),(4,6),(4,8),(2,5))),flush=True)
