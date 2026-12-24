# T1 = OEP A262A3E, two windings in series each side (1:6.45). Leakage L (secondary side) + winding C fitted to ONE printed user measurement:
# groupdiy 6045, klahal: load 47k + zobel 5k6 + 220p -> "1 dB peak at 15 kHz". Source of that test is not printed: tried 50/150/200 ohm.
import numpy as np
from scipy.optimize import fsolve
N2=6.45**2; f=np.geomspace(1000,60000,4000); s=2j*np.pi*f; P=lambda a,b:a*b/(a+b)
def H(L,C,rs,RL,Rz,Cz,f=f):
    s=2j*np.pi*f; Zs=(rs+20.6)*N2+1143+s*L; Y=1/RL+s*C+1/(Rz+1/(s*Cz)); h=1/(1+Zs*Y); return 20*np.log10(abs(h))
def fit(rs):
    def e(q):
        h=H(q[0],q[1]*1e-12,rs,47e3,5.6e3,220e-12); h=h-h[0]; i=np.argmax(h[:-1]); return [np.log(f[i]/15e3)*5,h[i]-1]
    best=None
    for L0 in np.geomspace(.02,3,40):
        for C0 in np.geomspace(20,2000,40):
            r=np.hypot(*e((L0,C0)))
            if best is None or r<best[0]: best=(r,L0,C0)
    from scipy.optimize import minimize
    m=minimize(lambda q:np.hypot(*e(np.exp(q))),np.log(best[1:]),method='Nelder-Mead',options=dict(xatol=1e-5,fatol=1e-6,maxiter=4000)); return (*np.exp(m.x),m.fun)
q=np.array([5e3,1e4,15e3,2e4,2.5e4,3e4])
c8=lambda f:-10*np.log10(1+(2*np.pi*f*47e-12*1e5)**2)*0+np.interp(f,[5e3,1e4,15e3,2e4,2.5e4,3e4],[-.10,-.36,-.76,-1.27,-1.83,-2.43])
print('C8//R22 droop is taken from fr_tung_phan_tu.log at 20/30 kHz (-1,2x/-2,4x MID), the points between are interpolated by the same 1-pole law')
for rs in (50,150,200):
    L,C,r=fit(rs); CF=C*1e-12; print(f'\nsource {rs} ohm in that test: L_leak {L*1e3:.0f} mH at the secondary = {L/N2*1e6:.0f} uH at the primary, C {C:.0f} pF, misfit {r:.3f}')
    for name,RL,Rz,Cz in (('27k only (JLM: usable)',27e3,1e9,1e-15),('21k + 800p, no load (chrissugar: best square wave)',1e9,21e3,800e-12),('no load (chrissugar: large overshoot)',1e6,1e9,1e-15),('OEP sheet 25k load',25e3,1e9,1e-15)):
        h=H(L,CF,rs if 'OEP' not in name else 600,RL,Rz,Cz); h-=h[0]; print(f'  check {name:52s} peak {h.max():+.2f} dB at {f[np.argmax(h)]:.0f} Hz, 25 kHz {np.interp(25e3,f,h):+.2f}')
    for rs2 in (0,50,150):
        RL=P(P(180e3,100e3),1e6); h=H(L,CF,rs2,RL,180e3,100e-12,q)-H(L,CF,rs2,RL,180e3,100e-12,np.array([1e3])); print(f'  MP566 load (R8 180k, P1 100k, R7 180k + C2 100p), source {rs2:3d}: T1 '+' '.join(f'{x/1e3:g}k:{y:+.2f}' for x,y in zip(q,h))+'  | with C8 '+' '.join(f'{y+c8(x):+.2f}' for x,y in zip(q,h)))
