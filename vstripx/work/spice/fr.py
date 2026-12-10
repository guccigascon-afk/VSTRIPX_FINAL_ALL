import sys,math,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import mp573_spice as M
P2=0.11162
SRC='VINP IN_P 0 dc 0 ac 0.5\nVINN IN_N 0 dc 0 ac 0.5 180'
def ac(cfg, freqs='dec 40 2 200k', out='/tmp/ac.txt'):
    d=M.deck(dict(cfg,p2=P2,src=SRC), f'.ac {freqs}\n.control\nrun\nwrdata {out} v(out_p)-v(out_n)\n.endc')
    M.run(d,'ac'); R=[]
    for l in open(out):
        f,re_,im=map(float,l.split()[:3]); R.append((f,20*math.log10(math.hypot(re_,im)),math.degrees(math.atan2(im,re_))))
    return R
if __name__=='__main__':
    for g in (60,50,40,30,20,10):
        r=ac({'gain':g,'pad':'LINE','trim':0.5})
        g1k=[x for x in r if abs(x[0]-1000)<60][0][1]
        pick=lambda f: min(r,key=lambda x:abs(x[0]-f))
        s=' '.join(f'{f}:{pick(f)[1]-g1k:+.2f}' for f in (5,10,20,50,100,5000,10000,20000,40000,80000))
        print(f'gain{g} G1k {g1k:+.2f} | {s}')
