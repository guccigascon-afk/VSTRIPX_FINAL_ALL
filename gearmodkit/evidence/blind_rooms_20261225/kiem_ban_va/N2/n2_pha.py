import sys,math,subprocess,re,csv,io,os
from reportlab.pdfgen import canvas
K=sys.argv[1]; T=[sys.executable,'-I',K+'/gearmodkit/kit/tools/extra/pdf_curve.py']
f=lambda x: 0.2*math.sin(3*math.log10(x))-0.02*(math.log10(x)-3)**4        # đáp án
X=lambda v: 60+100*math.log10(v/10)*1.0; Y=lambda y: 300+80*y
def mk(name,mode):
    c=canvas.Canvas(name,pagesize=(500,600))
    if mode=='xoay': c.setPageRotation(90)
    if mode=='cropbox': c.setCropBox((20,30,480,580))
    if mode=='ma_tran': c.saveState(); c.scale(.5,.5); c.translate(70,90)
    c.setLineWidth(.3)
    for d in range(5): c.line(X(10**(d+1)),220,X(10**(d+1)),380)
    for y in (-1,-.5,0,.5,1): c.line(60,Y(y),460,Y(y))
    c.setLineWidth(1.2); 
    if mode=='net_dut': c.setDash(6,3)
    P=[10*10**(4*i/400) for i in range(401)]; pts=[(X(x),Y(f(x))) for x in P]
    if mode=='manh':
        for a,b in zip(pts,pts[1:]): c.line(*a,*b)
    elif mode=='da_giac_to':                                  # nét vẽ bằng hình tô (font/đường viền), không stroke
        p=c.beginPath(); p.moveTo(pts[0][0],pts[0][1]+.6); [p.lineTo(x,y+.6) for x,y in pts[1:]]; [p.lineTo(x,y-.6) for x,y in pts[::-1]]; p.close(); c.drawPath(p,stroke=0,fill=1)
    else:
        p=c.beginPath(); p.moveTo(*pts[0]); [p.lineTo(*q) for q in pts[1:]]; c.drawPath(p,stroke=1,fill=0)
    if mode=='ma_tran': c.restoreState()
    c.save()
for m in ('thuong','manh','net_dut','ma_tran','cropbox','xoay','da_giac_to'):
    n=f'/tmp/w/n2_{m}.pdf'; mk(n,m); r=subprocess.run(T+['list',n,'--page','1'],capture_output=True,text=True); o=r.stdout
    ln=[l for l in o.splitlines() if re.match(r'#\d+ \d+',l)]; big=[l for l in ln if int(l.split()[1])>=300]
    gx=[l for l in o.splitlines() if l.startswith('vertical x')]; gy=[l for l in o.splitlines() if l.startswith('horizontal y')]
    if not big or not gx: print(m,'KHÔNG THẤY ĐƯỜNG rc',r.returncode,(r.stderr or o)[:200].replace('\n',' / ')); continue
    k=big[0].split()[0][1:]; xs=[float(v) for v in gx[0].split(':')[1].split()]; ys=[float(v) for v in gy[0].split(':')[1].split()]
    if m=='xoay': print(m,'lưới x',xs[:6],'lưới y',ys[:6],big[0]); xs,ys=xs,ys
    a=['--x',f'{xs[0]}=10,{xs[-1]}=100000,{xs[2]}=1000','--xlog','--y',f'{ys[0]}=1,{ys[-1]}=-1,{ys[2]}=0']
    r=subprocess.run(T+['read',n,'--page','1','--line',k,*a,'--src','T','--out','-','--cols','x=x,y=y'],capture_output=True,text=True)
    rows=[tuple(map(float,l.split(','))) for l in r.stdout.splitlines() if re.match(r'^[\d.-]',l)]
    e=max((abs(y-f(x))/2*100 for x,y in rows),default=None); print(m,'rc',r.returncode,'điểm',len(rows),'lệch tối đa % của thang y:',e and round(e,4),r.stderr.strip()[-160:].replace('\n',' / '))
