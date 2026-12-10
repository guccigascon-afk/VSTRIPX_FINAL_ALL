import sys,os,math,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import mp573_spice as M
P2=0.11162
def dbu2vpk(d): return math.sqrt(2)*0.7746*10**(d/20)
def tr(cfg,f,dbu,nodes,per=30,ana=10,ppc=256):
    A=dbu2vpk(dbu); src=f'VINP IN_P 0 dc 0 sin(0 {A/2} {f})\nVINN IN_N 0 dc 0 sin(0 {-A/2} {f})'
    out=f'/tmp/a1_{os.getpid()}.txt'; dt=1/(f*ppc)
    d=M.deck(dict(cfg,p2=P2,src=src), f'.tran {dt} {per/f} 0 {dt}\n.control\nrun\nlinearize\nwrdata {out} {" ".join(nodes)}\n.endc')
    M.run(d,'tr'); a=np.loadtxt(out); N=ana*ppc
    cols=[a[-N:,2*i+1] for i in range(len(nodes))]; return cols
def harm(y,ana=10):
    Y=np.fft.rfft(y)/len(y)*2; h=[abs(Y[ana*k]) for k in range(1,6)]
    return h[0],[20*math.log10(max(x,1e-15)/h[0]) for x in h[1:]]
if __name__=='__main__':
    g=int(sys.argv[1]); tr_=float(sys.argv[2])
    for L in [float(x) for x in sys.argv[3].split(',')]:
        a1,o=tr({'gain':g,'pad':'LINE','trim':tr_},1000,L,['v(a1_out)','v(out_p)-v(out_n)'])
        h1,d1=harm(a1); h2,d2=harm(o)
        print(f'g{g} trim{tr_} in {L:+.1f} dBu | A1_OUT {20*math.log10(h1/1.0954):+.2f} dBu H2,H3 {d1[0]:.1f},{d1[1]:.1f} pk+ {a1.max():.2f} pk- {a1.min():.2f} | OUT {20*math.log10(h2/1.0954):+.2f} dBu H2,H3 {d2[0]:.1f},{d2[1]:.1f}',flush=True)
