# joins the WPD exports of RCA File 432 Fig.7 (hFE, 125 C) and Fig.9 (VBE, 125 C) into the kit's vbe_v,vce_v,ic_a,ib_a table
import csv,sys,numpy as np
f9,f7,out=sys.argv[1:]
r=list(csv.reader(open(f9)))[2:]; P=[]
for l in r:
    P+=[(float(l[i]),float(l[i+1])) for i in range(0,len(l)-1,2) if l[i]]
h=np.array([[float(a) for a in l[:2]] for l in list(csv.reader(open(f7)))[2:]])
P=sorted(P)
w=open(out,'w'); w.write('# 2N3053 NPN VBE and hFE at VCE=10V, free-air temperature 125 C, RCA File 432 Fig.7 and Fig.9 (p.4-5)\n# src=ds_rca_2n3053 page=5 method=plot tool=WebPlotDigitizer\nvbe_v,vce_v,ic_a,ib_a\n')
n=0
for v,i in P:
    if not 11.5<=i<=126 : continue
    hf=np.interp(np.log(i),np.log(h[:,0]),h[:,1]); w.write(f'{v:.4f},10,{i/1e3:.5g},{i/1e3/hf:.4e}\n'); n+=1
print(n,'points')
