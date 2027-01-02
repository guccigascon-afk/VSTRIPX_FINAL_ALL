# T2_LM (one P winding) from the datasheet's input impedance and phase curves (primaries and secondaries in series, 600 ohm load)
import numpy as np, csv, sys
rd=lambda p:np.array([[float(x) for x in r] for r in csv.reader(l for l in open(p) if not l.startswith('#') and l[0].isdigit())])
up=lambda a:a[:int(np.argmax(a[:,0]))+1]      # the PDF path runs out and back: keep the way out
z=up(rd(sys.argv[1])); p=up(rd(sys.argv[2]))
for f in (20,30,50,100,200,500):
    zm=np.interp(np.log(f),np.log(z[:,0]),z[:,1]); ph=np.interp(np.log(f),np.log(p[:,0]),p[:,1])
    Z=zm*np.exp(1j*np.radians(ph))-18.0            # minus the DCR of both primaries
    Y=1/Z-1/(600+22.8); X=-1/Y.imag; print(f'{f:5d} Hz |Z| {zm:6.1f} ph {ph:5.2f} deg -> L(series) {X/2/np.pi/f:7.3f} H, core loss R {1/Y.real:9.0f} ohm -> LM per winding {X/2/np.pi/f/4:6.3f} H')
