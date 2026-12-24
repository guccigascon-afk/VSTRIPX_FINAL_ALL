import pdfplumber,math
p=pdfplumber.open('/mnt/project-files/exam_mp566_final/nguon_T1/OEP_A262A3E_issue7_RS.pdf').pages[1]
nav=[o for o in p.curves+p.rects if str(o.get('non_stroking_color'))=='(0.0, 0.0, 0.5)']
blk=[r for r in p.rects if str(r.get('non_stroking_color'))=='(0.0, 0.0, 0.0)']
panels={'FR':(430,275,790,475),'IL':(430,58,790,250),'THD':(48,275,405,475),'RL':(48,58,402,253)}
ax={'FR':(1,1e5,1,-2),'IL':(1,1e5,-4,-6),'THD':(10,1e5,3,-.5),'RL':(1,1e5,-7,-37)}
out=open('/mnt/project-files/exam_mp566_final/phat_lai/N2/OEP_dap_an_may3.csv','w'); out.write('# máy 3 đọc riêng bằng pdfplumber: tâm các mảnh hình tô màu (0,0,0.5) của đường; trục = mép khung lưới (rect đen)\npanel,f_hz,y\n')
for n,(x0,y0,x1,y1) in panels.items():
    g=[r for r in blk if r['x0']>=x0-5 and r['x1']<=x1+5 and r['top']>=y0-5 and r['bottom']<=y1+5]
    v=sorted(((r['x0']+r['x1'])/2) for r in g if r['bottom']-r['top']>100); h=sorted(((r['top']+r['bottom'])/2) for r in g if r['x1']-r['x0']>100)
    h=[q for q in h if q>={'FR':277,'THD':277}.get(n,0)]; X0,X1,Y0,Y1=v[0],v[-1],h[0],h[-1]; f0,f1,a,b=ax[n]
    pts=sorted(((o['x0']+o['x1'])/2,(o['top']+o['bottom'])/2) for o in nav if x0<o['x0']<x1 and y0<o['top']<y1)
    P=[(f0*(f1/f0)**((x-X0)/(X1-X0)),a+(b-a)*(y-Y0)/(Y1-Y0)) for x,y in pts]
    print(n,'lưới dọc',len(v),'ngang',len(h),'khung',[round(q,2) for q in(X0,X1,Y0,Y1)],'mảnh',len(P)); 
    # kiểm trục: vạch dọc thứ k của thập kỷ
    chk=[round(f0*(f1/f0)**((x-X0)/(X1-X0)),1) for x in v][:14]; print('  vạch dọc =',chk,' vạch ngang =',[round(a+(b-a)*(y-Y0)/(Y1-Y0),3) for y in h][:6])
    [out.write(f'{n},{f:.2f},{y:.4f}\n') for f,y in P]
    for t in (15,20,30,50,100,1000,5000,8000,10000,20000,25000,30000,40000,50000):
        q=min(P,key=lambda z:abs(math.log(z[0]/t))); print(f'  {t}: {q[1]:.3f} (@{q[0]:.0f})',end=';')
    print()
