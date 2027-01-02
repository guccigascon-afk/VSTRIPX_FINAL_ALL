# is the ruler result fragile? other plausible readings of the published thresholds + the same test at 85 dB, and the ear margin when N plug-ins stack
import re; s=open('ruler.py').read()
exec(s.split("for f,Ab,Be")[0])
def mk(f,Ab,Be,only=None):
    r=np.zeros(N);e=np.zeros(N)
    for k in range(1,1500):
        fr=f*k
        if fr<fs_/2: r+=np.sin(2*np.pi*fr*t)/k;continue
        if k>400: break
        g=fr%fs_;sg=1
        if g>fs_/2: g=fs_-g;sg=-1
        if g<1 or (only=='first' and fr>fs_*1.0): continue
        e+=sg/k*np.sin(2*np.pi*g*t)*10**(-(Ab if g>f else Be)/20)
    return r,e
for f,A_,B_ in zip((415,932,1480,2093,3136,3951),(0,19,26,27,32,41),(0,3,6,11,12,11)):
    r,e=mk(f,A_,B_);r2,e2=mk(f,A_,A_);r3,e3=mk(f,A_,B_,'first')
    v=lambda r,e:nmr(r,e,fs_,spl_loud=60.,music=True);sn=lambda r,e:10*np.log10((r**2).mean()/(e**2).mean())
    print(f, 'as published %+.1f@%d'%v(r,e),'| A everywhere %+.1f@%d'%v(r2,e2),'| first fold only %+.1f@%d'%v(r3,e3),'| SNR %.0f dB'%sn(r,e))
