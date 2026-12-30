"""Second reading of the MP573 drawing (S1 `lvs`), wiring taken from the VECTOR LINES of the PDF, not from the first netlist.
I give where each symbol sits on the page (pixels of the 170 dpi picture); which pins share a net comes from the geometry: axis-parallel strokes,
joined where end points touch or where the drawing has a filled junction dot. Crossings without a dot stay apart."""
import sys, pdfplumber
S=170/72.0; EPS=0.45
pdf=pdfplumber.open(sys.argv[1]); out=sys.argv[2]
par={}
def find(a):
    par.setdefault(a,a)
    while par[a]!=a: par[a]=par[par[a]]; a=par[a]
    return a
def union(a,b): par[find(a)]=find(b)
SEG={}
CUT=[(int(pg),*map(float,l.split()[1:7])) for pg,l in (lambda L:[(next(x.split()[1] for x in reversed(L[:i]) if x.startswith('page')),l) for i,l in enumerate(L) if l.startswith('cut ')])(open(sys.argv[3]).read().splitlines())]
for pn,p in enumerate(pdf.pages,1):
    segs=[]
    def add(x0,y0,x1,y1):
        if (abs(x0-x1)<0.05)!=(abs(y0-y1)<0.05): segs.append((min(x0,x1),min(y0,y1),max(x0,x1),max(y0,y1)))
    for l in p.lines:
        if l['linewidth']<0.3: add(l['x0'],l['top'],l['x1'],l['bottom'])
    dots=[]
    for c in p.curves:
        w,h=c['x1']-c['x0'],c['bottom']-c['top']
        if c['fill'] and len(c['pts'])>=5 and 2.0<w<5 and abs(w-h)<0.3: dots.append(((c['x0']+c['x1'])/2,(c['top']+c['bottom'])/2))
        elif not c['fill'] and c['linewidth']<0.3:
            q=c['pts']
            for a,b in zip(q,q[1:]): add(a[0],a[1],b[0],b[1])
    segs=[s for s in segs if s[2]-s[0]+s[3]-s[1]>0.3]
    for c in CUT:
        for k,s_ in enumerate(segs):
            if c[0]==pn and all(abs(v*S-w)<0.6 for v,w in zip(s_,c[1:5])): segs[k]=(c[5]/S,s_[1],c[6]/S,s_[3]); print(f'page {pn}: 1 stroke shortened by a `cut` line')
    SEG[pn]=(segs,dots)
    on=lambda s,x,y,e: s[0]-e<=x<=s[2]+e and s[1]-e<=y<=s[3]+e
    for i,s in enumerate(segs):
        find((pn,i))
        for j in range(i):
            t=segs[j]
            if any(abs(a[0]-b[0])<EPS and abs(a[1]-b[1])<EPS for a in ((s[0],s[1]),(s[2],s[3])) for b in ((t[0],t[1]),(t[2],t[3]))): union((pn,i),(pn,j))
            elif (abs(s[0]-s[2])<.05)==(abs(t[0]-t[2])<.05) and (on(s,t[0],t[1],.1) or on(s,t[2],t[3],.1) or on(t,s[0],s[1],.1)): union((pn,i),(pn,j))   # overlap on one line
    for x,y in dots:
        h=[i for i,s in enumerate(segs) if on(s,x,y,0.6)]
        for a in h[1:]: union((pn,h[0]),(pn,a))
    print(f'page {pn}: {len(segs)} strokes, {len(dots)} junction dots')
bad=[]
def ends(pn): return [(x,y,i) for i,s in enumerate(SEG[pn][0]) for x,y in ((s[0],s[1]),(s[2],s[3]))]
def point(pn,px,py,what,r=7.0):
    x,y=px/S,py/S; c=sorted(((a-x)**2+(b-y)**2,i) for a,b,i in ends(pn))
    on=[i for i,s in enumerate(SEG[pn][0]) if s[0]-1<=x<=s[2]+1 and s[1]-1<=y<=s[3]+1]
    if c and c[0][0]<=r*r: return (pn,c[0][1])
    if on: return (pn,on[0])
    bad.append(f'{what}: no wire near {px},{py} page {pn}'); return ('none',what)
def two(pn,px,py,o,what):
    x,y=px/S,py/S; E=ends(pn); r=[]
    for sg in (-1,1):
        c=[(abs((b-y) if o=='v' else (a-x)),i) for a,b,i in E if (abs(a-x)<2.5 and sg*(b-y)>1 if o=='v' else abs(b-y)<2.5 and sg*(a-x)>1)]
        c=[k for k in c if k[0]<18]
        if not c: bad.append(f'{what}: no {"upper/left" if sg<0 else "lower/right"} end'); r.append(('none',what,sg)); continue
        r.append((pn,min(c)[1]))
    return r
rows=[]; ports=[]
for l in open(sys.argv[3]):
    l=l.split('#')[0].split()
    if not l: continue
    if l[0]=='page': pn=int(l[1]); continue
    if l[0]=='cut': continue
    if l[0]=='net':                                     # net NAME x y [x y ..] : a label, ground sign, port or pad at these places
        for k in range(2,len(l),2): ports.append((l[1],point(pn,float(l[k]),float(l[k+1]),'net '+l[1])))
        continue
    ref,typ,val=l[:3]
    if l[3] in ('h','v'): a,b=two(pn,float(l[4]),float(l[5]),l[3],ref); rows.append((ref,typ,val,[('1',a),('2',b)]))
    else:
        pins=[]
        for t in l[3:]:
            p_,_,xy=t.partition('='); px,py=map(float,xy.split(',')); pins.append((p_,point(pn,px,py,ref+'.'+p_)))
        o=next((r for r in rows if r[0]==ref),None)
        if o: o[3].extend(pins)
        else: rows.append((ref,typ,val,pins))
byname={}
for n,g in ports:
    if n in byname: union(g,byname[n])
    byname[n]=g
name={}
for n,g in byname.items():
    r=find(g)
    if r in name: print('SHORT or alias:',name[r],'=',n)
    name[r]=n
auto={}
def nn(g):
    r=find(g)
    return name.get(r) or auto.setdefault(r,f'w{len(auto)+1}')
with open(out,'w') as f:
    f.write(f'# second reading of ss_mp573_sch04 by handscripts/read2_vector.py: wiring from the vector strokes of the PDF\n.section MAIN 1\n')
    for ref,typ,val,pins in rows: f.write(f'{ref} {typ} {val} '+' '.join(f'{p}={nn(g)}' for p,g in pins)+'\n')
print(len(rows),'parts',len({nn(g) for r in rows for _,g in r[3]}),'nets'); print('\n'.join(bad) or 'every pin met a wire')
