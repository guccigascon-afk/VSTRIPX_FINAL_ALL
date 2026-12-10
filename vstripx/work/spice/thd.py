import re,sys,math,os,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import mp573_spice as M
P2=0.11162
def dbu2vpk(d): return math.sqrt(2)*0.7746*10**(d/20)
def tran(cfg, f, dbu, per=30, ana=10, model=None, ppc=256):
    A=dbu2vpk(dbu)
    src=f'VINP IN_P 0 dc 0 sin(0 {A/2} {f})\nVINN IN_N 0 dc 0 sin(0 {-A/2} {f})'
    T=per/f; dt=1/(f*ppc)
    out=f'/tmp/tr_{os.getpid()}.txt'
    d=M.deck(dict(cfg,p2=P2,src=src), f'.tran {dt} {T} 0 {dt}\n.control\nrun\nlinearize v(out_p) v(out_n)\nwrdata {out} v(out_p)-v(out_n)\n.endc')
    if model: d=d.replace(' 2N6488\n',f' {model}\n')
    o,_=M.run(d,'tr')
    a=np.loadtxt(out); t,y=a[:,0],a[:,1]
    N=ana*ppc; y=y[-N:]; Y=np.fft.rfft(y)/N*2
    h=[abs(Y[ana*k]) for k in range(1,8)]
    return h, y
def row(cfg,f,dbu,**k):
    h,_=tran(cfg,f,dbu,**k); g=20*math.log10(h[0]/dbu2vpk(dbu))
    return g,[20*math.log10(max(x,1e-15)/h[0]) for x in h[1:]], 20*math.log10(h[0]/(math.sqrt(2)*0.7746))
if __name__=='__main__':
    g=int(sys.argv[1]); f=float(sys.argv[2]); levels=[float(x) for x in sys.argv[3].split(',')]
    cfg={'gain':g,'pad':'LINE','trim':float(sys.argv[4]) if len(sys.argv)>4 else 0.5}
    for L in levels:
        gg,hh,odbu=row(cfg,f,L)
        print(f'gain{g} {f:.0f}Hz in {L:+.0f} dBu out {odbu:+.2f} dBu G {gg:+.3f}  H2..H7 dBc ' + ' '.join(f'{x:7.1f}' for x in hh), flush=True)
