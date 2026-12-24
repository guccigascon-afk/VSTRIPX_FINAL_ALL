"""Đọc đường 25C của RCA 2N3053 (File 432, 1975) Fig.7 (hFE-Ic) và Fig.9 (Ic-Vbe) từ ảnh quét 600 dpi, giữa hai vạch lưới.
Trục lấy từ vị trí vạch lưới (chiếu tối), WebPlotDigitizer không chạy được vì máy không có Chromium. -> CSV vbe,vce,ic,ib"""
import sys, numpy as np
from PIL import Image
d, out = sys.argv[1:3]
def runs(v):
    r=[];i=0
    while i<len(v):
        if v[i]:
            j=i
            while j<len(v) and v[j]: j+=1
            r.append(((i+j-1)/2,j-i)); i=j
        else: i+=1
    return r
def follow(a, start, ks, axis, jump, tmin):
    """a: ảnh đen=True; bám vệt đen dày >= tmin gần vị trí trước."""
    pts=[]; p=start; slope=0; k0=ks[0]
    for k in ks:
        v=a[:,k] if axis=='x' else a[k,:]
        c=[x for x,t in runs(v) if t>=tmin and abs(x-(p+slope*(k-k0)))<jump]
        if c:
            n=min(c,key=lambda x:abs(x-(p+slope*(k-k0))))
            if k!=k0: slope=.6*slope+.4*(n-p)/(k-k0)
            p,k0=n,k; pts.append((k,n))
    return pts
f7=np.array(Image.open(d+'/fig7.png').convert('L'))<128; f9=np.array(Image.open(d+'/fig9.png').convert('L'))<128
gx=[412.5,501,591,641.5,680.5,710,797.5,884.5,932.5,974.5,1005,1090,1180,1228,1268.5,1298.5,1384,1470.5,1522.5,1563.5,1592]
mid=[int((a+b)/2) for a,b in zip(gx,gx[1:])]
ks=[k for k in range(425,1475,5) if min(abs(k-g) for g in gx)>7]
i0=min(range(len(ks)),key=lambda i:abs(ks[i]-750))
h=sorted(set(follow(f7,566,ks[i0:],'x',18,4)+follow(f7,566,ks[i0::-1],'x',18,4)))
X7=lambda x:10**(-1+(x-412.5)/(1592-412.5)*4); Y7=lambda y:(869-y)/(869-124.5)*175
ic7=np.array([X7(x) for x,_ in h]); hf=np.array([Y7(y) for _,y in h])
gy=[392.5+ (1015.5-392.5)/39*i for i in range(40)]
rows=[int(round((a+b)/2)) for a,b in zip(gy,gy[1:])][::-1]
rows=[r for r in rows if 860<r<1006]; j0=min(range(len(rows)),key=lambda i:abs(rows[i]-880))
v=sorted(set(follow(f9,1026,rows[j0:],'y',26,7)+follow(f9,1026,rows[j0::-1],'y',26,7)))
X9=lambda x:(x-394)/(1363.5-394)*1.2; Y9=lambda y:(1015.5-y)/(1015.5-855.5)*100
print('hFE:',[(round(a,2),round(b,1)) for a,b in zip(ic7,hf)][::12]); print('Vbe:',[(round(Y9(y),1),round(X9(x),3)) for y,x in v])
with open(out,'w') as f:
    f.write('# src=rca_2n3053 page=4,5 method=plot tool=handscripts/trace_scan.py VCE=10V TA=25C Fig.9 (Ic-Vbe) + Fig.7 (hFE)\nvbe_v,vce_v,ic_a,ib_a\n')
    for y,x in v[::-1]:
        i=Y9(y); b=np.interp(np.log10(i),np.log10(ic7),hf); f.write(f'{X9(x):.4f},10,{i/1e3:.5g},{i/1e3/b:.5g}\n')
