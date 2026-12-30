# what |Vhd1/Vtp2| the bench numbers ask for, from the drawn values of U2b's feedback (sheet 2). linear hand estimate
import numpy as np
par=lambda *z:1/sum(1/x for x in z)
def Zf(f):
    s=2j*np.pi*f; return par(180e3,*[R+1/(s*C) for R,C in ((22e3,22e-9),(15e3,10e-9),(10e3,4.7e-9),(8.2e3,2.2e-9))])
pre=lambda f:1+par(5600,1/(2j*np.pi*f*220e-12))/(1000+1/(2j*np.pi*f*10e-9))
de=lambda f:par(5600,1000+1/(2j*np.pi*f*10e-9),1/(2j*np.pi*f*220e-12))/5600
def need(f,ratio):   # ratio = |TP3/TP2|
    h=ratio*3300/abs(Zf(f)); return h
for f,r,n in ((1000,2.7/6.0,'JPK 1k'),(1000,.910/2.547,'t176 1k'),(1000,1.075/2.623,'t176b 1k'),(100,.97/2.08,'t134 good 100'),(100,1.18/2.08,'t134 bad coil 100')):
    h=need(f,r); wl=124*h/np.sqrt(1-h*h); print(f'{n:18s} TP3/TP2 {r:.3f} -> |Vhd/V2| {h:.4f}; pure L: wL {wl:.2f} ohm L {wl/2/np.pi/f*1e3:.2f} mH')
# from the output table, BIAS right, relative to TP1 of nominal gain g (0.4 V -> TP1 1.4 V, JPK)
g=1.4/.4; post=lambda f:abs(de(f))
for f,vi,vo in ((80,.25,6.1),(1000,.4,9.2),(10000,.25,5.1)):
    tp2=vi*g*abs(pre(f))*4.03; tp3=vo/(9.2/2.7)/post(f)*post(1000)
    h=need(f,tp3/tp2); wl=124*h/np.sqrt(max(1e-9,1-h*h)); print(f, f'TP2 {tp2:.2f} V TP3 {tp3:.2f} V |Vhd/V2| {h:.4f} wL {wl:.2f} L {wl/2/np.pi/f*1e3:.2f} mH; |Zf|/3k3 {abs(Zf(f))/3300:.3f}')
