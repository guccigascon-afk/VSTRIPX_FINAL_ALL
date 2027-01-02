"""Digitise one thick curve of a scanned graph with a thin grid (WebPlotDigitizer cannot run here: its Chromium download is refused by the network).
Steps: find the frame lines, open the image so that lines thinner than N px vanish, follow the thick stroke column by column from a start value."""
import sys, numpy as np
from PIL import Image
from scipy import ndimage as nd
src,out,box,x0,x1,y0,y1,start,N=sys.argv[1:10]
im=np.array(Image.open(src).convert('L'))<128
L,T,R,B=map(int,box.split(',')); c=im[T:B,L:R]
cols=c.mean(0); rows=c.mean(1)
xs=np.where(cols>0.75)[0]; ys=np.where(rows>0.75)[0]
def groups(v):
    g=[[v[0]]]
    for k in v[1:]:
        (g[-1].append(k) if k-g[-1][-1]<=3 else g.append([k]))
    return [float(np.mean(a)) for a in g]
print('vertical lines',groups(xs) if len(xs) else [],'horizontal',groups(ys) if len(ys) else [])
gx=groups(xs); gy=groups(ys); xl,xr,yt,yb=gx[0],gx[-1],gy[0],gy[-1]
x0,x1,y0,y1,start=map(float,(x0,x1,y0,y1,start)); N=int(N)
op=nd.binary_opening(c,np.ones((N,N)))
px=lambda x: xl+(x-x0)/(x1-x0)*(xr-xl); vy=lambda p: y0+(p-yb)/(yt-yb)*(y1-y0); vx=lambda p: x0+(p-xl)/(xr-xl)*(x1-x0)
# Viterbi path: one row per column from the right axis to the left, moves 0..+3 px down per column, cost = distance from the middle of a dark stroke
D=nd.distance_transform_edt(op); cost=np.where(op,1.0/(1+D),6.0)
ia=int(xr)-8; ib=int(xl)+12; H=op.shape[0]; ys0=yb+(start-y0)/(y1-y0)*(yt-yb)
acc=np.where(abs(np.arange(H)-ys0)<25,cost[:,ia],1e9); back=[]
for i in range(ia-1,ib,-1):
    cand=np.stack([np.concatenate([np.full(m,1e9),acc[:H-m]]) if m else acc for m in range(4)]); b=cand.argmin(0); acc=cand.min(0)+cost[:,i]; back.append(b)
y=int(np.argmin(np.where(np.arange(H)<=yb-1,acc,1e9))); path=[(ib+1,y)]
for i,b in zip(range(ib+2,ia+1),reversed(back)): y-=int(b[y]); path.append((i,y))
pts=[]
for i,y in path:
    if not op[y,i]: continue
    a=y; e=y
    while op[a-1,i]: a-=1
    while op[e+1,i]: e+=1
    if e-a<34: pts.append((vx(i),vy((a+e)/2)))
pts=pts[::-1]
pts=np.array(pts); print(len(pts),'columns followed; end',pts[-1])
sel=[pts[np.argmin(abs(pts[:,0]-v))] for v in np.arange(-0.02,pts[-1,0],-0.02)]
with open(out,'w') as f:
    f.write('# src=ds_toshiba_2sk170 page=2 method=plot tool=trace_curve.py(PIL+scipy)\n# ID-VGS graph, curve IDSS = 8 mA, VDS = 10 V, Ta = 25 C\nvgs_v,vds_v,id_a\n')
    for a,b in sel:
        if b>0.05: f.write(f'{a:.4f},10,{b*1e-3:.5e}\n')
