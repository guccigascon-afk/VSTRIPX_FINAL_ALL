"""Lần đọc 2: dây lấy bằng hình học từ nét vector của bản vẽ mnats Rev D v2.2 (PDF trang 2), không nhìn netlist R1.
Điện trở = đường gấp khúc 8 điểm, tụ = hai bản cực song song, transistor = vòng tròn 10 pt; dây nối khi chạm đầu mút hoặc có chấm.
T1, bộ suy giảm vào: chép riêng từ ua_manual_2002 Fig.2 (bản vẽ mnats dùng chiết áp T ba tầng)."""
import re, sys, pdfplumber
p=pdfplumber.open(sys.argv[1]).pages[1]; dbg='-v' in sys.argv
E=.45
circ=[((c['x0']+c['x1'])/2,(c['top']+c['bottom'])/2) for c in p.curves if len(c['pts'])==6 and abs(c['width']-10)<.3]
dots=[((c['x0']+c['x1'])/2,(c['top']+c['bottom'])/2) for c in p.curves if len(c['pts'])==6 and c['fill'] and abs(c['width']-1.4)<.15]
H=lambda l:abs(l[1]-l[3])<.06; V=lambda l:abs(l[0]-l[2])<.06
segs=[(l['x0'],l['top'],l['x1'],l['bottom']) for l in p.lines]
segs=[s for s in segs if H(s) or V(s)]
for c in p.curves:                       # dây gấp khúc vuông góc
    q=c['pts']
    if 3<=len(q)<=7 and not c['fill'] and all(abs(a[0]-b[0])<.06 or abs(a[1]-b[1])<.06 for a,b in zip(q,q[1:])):
        segs+=[(min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])) for a,b in zip(q,q[1:]) if a!=b]
inside=lambda s:any(all((x-a)**2+(y-b)**2<4.9**2 for x,y in ((s[0],s[1]),(s[2],s[3]))) for a,b in circ)
segs=[s for s in segs if not inside(s)]
par=list(range(len(segs)))
def f(i):
    while par[i]!=i: par[i]=par[par[i]]; i=par[i]
    return i
on=lambda x,y,s:s[0]-E<=x<=s[2]+E and min(s[1],s[3])-E<=y<=max(s[1],s[3])+E
ends=lambda s:((s[0],s[1]),(s[2],s[3]))
plate=lambda s:5.2<abs(s[2]-s[0])+abs(s[3]-s[1])<6.3
for i,a in enumerate(segs):
    for j,b in enumerate(segs):
        if i<j and (any(on(x,y,b) for x,y in ends(a)) or any(on(x,y,a) for x,y in ends(b))): par[f(i)]=f(j)
for x,y in dots:
    h=[i for i,s in enumerate(segs) if on(x,y,s)]
    for i in h[1:]: par[f(i)]=f(h[0])
def net(x,y,r=1.0):
    c=[(max(0,s[0]-x,x-s[2])+max(0,min(s[1],s[3])-y,y-max(s[1],s[3])),i) for i,s in enumerate(segs)]
    d,i=min(c); return f'N{f(i)}' if d<=r else f'?{x:.0f}_{y:.0f}'
# chữ
W=[(w['text'],(w['x0']+w['x1'])/2,(w['top']+w['bottom'])/2) for w in p.extract_words(x_tolerance=2.2,y_tolerance=1)]
W+=[(w['text'],(w['x0']+w['x1'])/2,(w['top']+w['bottom'])/2) for w in p.extract_words(x_tolerance=4,y_tolerance=1)]
# chữ rời "R"+"26": ghép thô bằng ký tự
ch=sorted(p.chars,key=lambda c:(round(c['top'],0),c['x0'])); T=[]
for c in ch:
    if T and abs(T[-1]['top']-c['top'])<.8 and -1<c['x0']-T[-1]['x1']<1.6: T[-1]['t']+=c['text']; T[-1]['x1']=c['x1']
    else: T.append(dict(t=c['text'],x0=c['x0'],x1=c['x1'],top=c['top'],b=c['bottom']))
W=[(t['t'].strip(),(t['x0']+t['x1'])/2,(t['top']+t['b'])/2) for t in T if t['t'].strip()]
lab={t:(x,y) for t,x,y in W if re.fullmatch(r'(R|C|CR|Q)\d+',t)}
val=[(t,x,y) for t,x,y in W if re.fullmatch(r'\.?\d+(\.\d+)?(k|M|R|uF|pF)?|2N\d+|1N\d+',t)]
def value(n):
    x,y=lab[n]; c=sorted((abs(b-x)*.6+abs(q-y-4.3),t) for t,b,q in val if 1.5<q-y<8 and abs(b-x)<12); return c[0][1] if c else '?'
used=set(); out=[]
rz=[(c['pts'][0],c['pts'][-1]) for c in p.curves if len(c['pts'])==8 and not c['fill'] and max(c['width'],c['height'])<9]
mids=[((a[0]+b[0])/2,(a[1]+b[1])/2) for a,b in rz]
pl=[('s',s) for s in segs if plate(s)]+[('c',(c['x0'],c['top'],c['x1'],c['bottom'])) for c in p.curves if len(c['pts'])==3 and 5.2<max(c['width'],c['height'])<6.3]
caps=[]
for i,(ka,a) in enumerate(pl):
    for kb,b in pl[i+1:]:
        va=(a[3]-a[1])>(a[2]-a[0]); vb=(b[3]-b[1])>(b[2]-b[0])
        if va!=vb: continue
        ca,cb=((a[0]+a[2])/2,(a[1]+a[3])/2),((b[0]+b[2])/2,(b[1]+b[3])/2)
        g,o=(abs(ca[0]-cb[0]),abs(ca[1]-cb[1])) if va else (abs(ca[1]-cb[1]),abs(ca[0]-cb[0]))
        if .8<g<4 and o<.8: caps.append((ca,cb,va))
def assign(names,pts):
    c=sorted(((lab[n][0]-x)**2+(lab[n][1]-y)**2,n,i) for n in names for i,(x,y) in enumerate(pts)); r={};u=set()
    for d,n,i in c:
        if n not in r and i not in u and d<20**2: r[n]=i;u.add(i)
    return r
Rn=[n for n in lab if n[0]=='R']; Cn=[n for n in lab if re.fullmatch(r'C\d+',n)]
ra=assign(Rn,mids); ca=assign(Cn,[((a[0]+b[0])/2,(a[1]+b[1])/2) for a,b,_ in caps])
def capnet(c,o,va):   # bản cực + dây chạm nó từ phía ngoài
    d=1 if ((c[0]-o[0]) if va else (c[1]-o[1]))>0 else -1
    x,y=(c[0]+d*1.2,c[1]) if va else (c[0],c[1]+d*1.2)
    return net(x,y,.8)
comp={}
for n,i in ra.items(): comp[n]=('R',value(n),net(*rz[i][0]),net(*rz[i][1]),mids[i])
for n,i in ca.items(): a,b,va=caps[i]; comp[n]=('C',value(n),capnet(a,b,va),capnet(b,a,va),((a[0]+b[0])/2,(a[1]+b[1])/2))
Q={}
qa=assign([n for n in lab if n[0]=='Q'],circ)
for n,i in qa.items():
    a,b=circ[i]; r={}
    for s in segs:
        for x,y in ends(s):
            d2=(x-a)**2+(y-b)**2
            far=max((u-a)**2+(v-b)**2 for u,v in ends(s))
            if d2<=5.4**2 and far>5.0**2:
                side='B' if V(s)==False and abs(y-b)<2 and abs(x-a)<5.4 else 'top' if y<b else 'bot'
                r.setdefault(side,net(x,y))
    Q[n]=(value(n),r)
def wiper(n):
    i=ra[n]; mx,my=mids[i]; a,b=rz[i]; vert=abs(a[0]-b[0])<abs(a[1]-b[1]); best=None
    for s in segs:
        for x,y in ends(s):
            d=(abs(x-mx),abs(y-my)) if vert else (abs(y-my),abs(x-mx))
            if d[0]<4.5 and d[1]<3 and net(x,y) not in (): best=min(best or (9,),(d[0]+d[1],net(x,y),(x,y)))
    return best
if dbg:
    for n in sorted(comp,key=lambda s:(s[0],int(s[1:]))): print(n,comp[n])
    for n in Q: print(n,Q[n])
    for n in ('R23','R55','R56','R59','R86','R44','R75','R71'): print('W',n,wiper(n) if n in ra else 'no symbol')
    print('missing',[n for n in lab if n not in comp and n not in Q])
    for t,x,y in W:
        if re.fullmatch(r'(BRN|BLK|BLUE|YEL|ORN|RED|WHTBLK|WHTRED|GREY|VIOLET|30V|S4\(.\)|GR OFF|CR\d+|T1|T2|-10V)',t): print(t,round(x,1),round(y,1))
if len(sys.argv)>2 and sys.argv[2]!='-v':
    P=lambda x,y:net(x,y,1.2)
    alias={}
    def join(a,b): alias[a]=b
    # cực ghi tên trên bản vẽ: ba cọc "30V", một cọc "-10V" (đầu R64/R35)
    for a in (comp['R34'][2],comp['R51'][3],comp['R17'][3],P(630.7,74)): join(a,'V30')
    join(comp['R35'][3],'VM10')
    gnd=comp['R4'][2]; join(gnd,'0V')
    N=lambda n:alias.get(n,n)
    L=['# Lan doc 2: sinh boi work/handscripts/read2_vector.py tu net vector cua mnats_revD_v22.pdf tr.2; bo suy giam vao + T1 doc lai tu ua_manual_2002 PDF tr.11 (Fig.2).','.section MAIN 1']
    skip={f'R{i}' for i in (44,65,66,67,68,69,70,71,72,73,74,75,76,77,16,79,81,82,87,89)}|{'C23','C24','C25','C26'}  # đồng hồ, nguồn (scope.tsv)
    pot={'R23':('POT','250kA'),'R55':('POT','25k'),'R56':('POT','5M'),'R59':('POT','2k')}
    def ohm(v): return re.sub(r'(R|uF|pF)$',lambda m:{'R':'','uF':'u','pF':'p'}[m[1]],v)
    def emit(n,k,v,pins): L.append(f'{n} {k} {v} '+' '.join(f'{a}={N(b)}' for a,b in pins))
    key=lambda s:(s[0],int(s[1:]))
    for n in sorted(comp,key=key):
        if n in skip or n in pot or n=='R86': continue
        t,v,a,b,_=comp[n]; emit(n,t,ohm(v),[(1,a),(2,b)])
    W=lambda n:wiper(n)[1]
    emit('R86','RHEOSTAT','100',[(1,comp['R86'][2]),(2,comp['R86'][3])]); assert W('R86') in comp['R86'][2:4],'R86 con chay phai noi mot dau'
    emit('R23','POT','250kA',[('HI',comp['R23'][2]),('W',W('R23')),('LO',comp['R23'][3])])
    emit('R55','POT','25k',[('HI',comp['R55'][2]),('W',W('R55')),('LO',comp['R55'][3])])
    emit('R56','POT','5M',[('HI',comp['R56'][3]),('W',W('R56')),('LO',comp['R56'][2])])
    emit('R59','POT','2k',[('HI',comp['R59'][3]),('W',W('R59')),('LO',comp['R59'][2])])
    for n in sorted(Q,key=key):
        if n in('Q11','Q12','Q13'): continue
        v,r=Q[n]; emit(n,'NJF' if n=='Q1' else 'NPN',v,[('D' if n=='Q1' else 'C',r['top']),('G' if n=='Q1' else 'B',r['B']),('S' if n=='Q1' else 'E',r['bot'])])
    # đi-ốt: anode/cathode theo mũi tam giác, toạ độ đọc trên hình
    emit('CR1','DIODE','1N914',[('A',P(506.2,111)),('K',P(506.2,117.5))])
    emit('CR2','DIODE','FDH333',[('A',P(490,326.8)),('K',P(502,326.8))])
    emit('CR3','DIODE','FDH333',[('A',P(490,394.5)),('K',P(502,394.5))])
    # gang tỉ số: tiếp điểm trên = nấc, dưới = chân chung
    for nm,x in zip((4,8,12,20),(286.7,315.8,348,377.3)): emit(f'SW{nm}A','SWITCH','SPDT',[('C',P(x,214)),('HI',P(x,190)),('LO','-')])
    for nm,x in zip((4,8,12,20),(474.2,503.3,535.3,564.9)): emit(f'SW{nm}B','SWITCH','SPDT',[('C',P(x,214)),('HI',P(x,190)),('LO','-')])
    emit('SW9','SWITCH','SPDT',[('C',P(277.6,262)),('HI',P(279.1,247.5)),('LO',P(276.3,247.5))])
    # T2 theo nhãn dây; tỉ số và chiều cuộn không có trên bản vẽ này (lấy cùng quy ước với bản 1)
    emit('T2','XFMR','20:1',[('P1_TOP',P(640,60)),('P1_BOTTOM',P(640,73.1)),('P2_TOP','OUTA'),('P2_BOTTOM','0V'),('P3_TOP','FBX'),('P3_BOTTOM',P(651.6,130)),('S1_TOP',P(643,111.6)),('S1_BOTTOM',P(640,89.3))])
    emit('RT2F','R','225',[(1,'FBX'),(2,P(661.7,112))])
    # ua_manual_2002 Fig.2
    ts=comp['R5'][2]
    L+=['J1 EDGE IO 1=XIN 2=OUTA 3=0V 4=V30 5=VM10','R1A RHEOSTAT 600 1=XIN 2=XB','R2 R 620 1=XIN 2=XM','R3 R 620 1=XM 2=XB','R1B RHEOSTAT 600 1=XM 2=0V',f'T1 XFMR 1.5811:1 P1_TOP=XB P1_BOTTOM=0V S1_TOP={ts} S1_BOTTOM=0V']
    open(sys.argv[2],'w').write('\n'.join(L)+'\n'); print(len(L)-2,'linh kien ->',sys.argv[2])
