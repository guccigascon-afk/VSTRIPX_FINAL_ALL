"""PN100A Fig.1 (hFE-Ic) + Fig.4 (VBEon-Ic) -> CSV 4 cột của fit_curve bjt. Dưới 10 mA Fig.1 không vẽ: giữ hFE ở 10 mA (giả định). >100 mA bỏ.
Đối số 4 = hFE của nhóm (2N3391A: 250-500 @2 mA, trung bình nhân 354): cả đường Fig.1 nhân tỉ số (cùng chip Process 10)."""
import sys, numpy as np
r=lambda f:np.array([[float(x) for x in l.split(',')] for l in open(f) if l[0] not in '#abcdefghijklmnopqrstuvwxyz'])
h=r(sys.argv[1]); v=r(sys.argv[2])
if len(sys.argv)>4: h[:,1]*=float(sys.argv[4])/h[0,1]
with open(sys.argv[3],'w') as f:
    f.write('# src=ds_onsemi_pn100a page=4 method=vector tool=pdf_curve+merge_bjt VCE=5V 25C Fig.4+Fig.1; hFE below 10 mA held at the 10 mA value; hFE scaled to the 2N3391A group (354 = sqrt(250*500), ds_fairchild_2n3391a p.2)\nvbe_v,vce_v,ic_a,ib_a\n')
    for i,b in v[np.argsort(v[:,0])]:
        if i<=100: f.write(f'{b:.4f},5,{i/1e3:.5g},{i/1e3/np.interp(np.log10(i),np.log10(h[:,0]),h[:,1]):.5g}\n')
