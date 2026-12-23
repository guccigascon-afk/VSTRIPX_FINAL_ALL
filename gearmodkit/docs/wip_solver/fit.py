import numpy as np
from numpy.polynomial import chebyshev as C, polynomial as P
from mpmath import mp, mpf, exp, log, atan
mp.dps=40
def fit(f,a,b,deg):
    n=400; x=np.cos(np.pi*(np.arange(n)+.5)/n); X=(a+b)/2+(b-a)/2*x; y=np.array([float(f(mpf(float(t)))) for t in X])
    c=C.cheb2poly(C.chebfit(x,y,deg)); # to X variable
    p=np.zeros(1)
    for k,ck in enumerate(c): p=P.polyadd(p,ck*P.polypow([-(a+b)/(b-a),2/(b-a)],k))
    return p, max(abs(P.polyval(X,p)-y))
L=float(log(2))/2
p,e=fit(lambda r:(exp(r)-1-r)/r**2 if r else mpf(.5),-L,L,4); print('exp',[repr(float(v)) for v in p],e*L*L)
zm=((2**.5-1)/(2**.5+1))**2
g=lambda z:(log((1+mp.sqrt(z))/(1-mp.sqrt(z)))/mp.sqrt(z)-2)/z
p,e=fit(g,1e-9,zm,2); print('log',[repr(float(v)) for v in p],e*zm)
p,e=fit(lambda z:(atan(mp.sqrt(z))/mp.sqrt(z)-1)/z,1e-9,0.1716,4); print('atan',[repr(float(v)) for v in p],e*.17)
