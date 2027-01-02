import sys,os
G='/home/claude/scratchR/new2/gearmodkit/kit/tools/gmk.py'; sys.argv=['x',G]
s=open('/home/claude/scratchR/new2/gearmodkit/kit/tests/test_read2.py').read(); exec(s[:s.index("pdf('a.pdf', [page1()])")])
want=sorted(map(sorted,WANT))
def go(n,pages,*a,bom=''):
    rc,o,nets,eye=read(n,pages,*a,bom=bom); L=lvs(n); print(f'## {n}: rc={rc} reading {"RIGHT" if nets==want else "WRONG"} | lvs rc {L[0]} |',o.strip().replace('\n',' / ')[-420:]); return nets
go('base',[page1(),page2])
# bigger junction dots
bigdot=lambda x,y,r=3.2: ring(x,y,r,'h f'); sq=lambda x,y,r=1.7: path([(x-r,y-r),(x+r,y-r),(x+r,y+r),(x-r,y+r)],'h f')
def poly(x,y,r=1.7,n=16):
    import math; return path([(x+r*math.cos(2*math.pi*i/n),y+r*math.sin(2*math.pi*i/n)) for i in range(n)],'h f')
tail = zig(300, 75) + text(302, 67, 'R4') + wire((290, 75), (300, 75)) + gnd(290, 75) + zig(440, 75) + text(442, 67, 'R5') + wire((454.4, 75), (470, 75)) + gnd(470, 75); bom45='R4,1k,\nR5,1k,\n'
one = sorted(map(sorted, [s | ({'R4.1', 'R5.2'} if 'C1.2' in s else {'R4.2', 'R5.1'} if 'Q1.C' in s else set()) for s in WANT]))
F0=FIRST+'R4 R 1k 1=0V 2=OUT\nR5 R 1k 1=OUT 2=0V\n'
for nm,d in (('normal',dot),('big r=3.2',bigdot),('square',sq),('polygon16',poly),('hollow',lambda x,y: ring(x,y,1.7,'h S'))):
    open(os.path.join(t,'first.net'),'w').write(F0); rc,o,nets,_=read('j',[page1(cross=wire((314.4,75),(440,75))+d(400,75)+tail),page2],bom=bom45); print('## 4-way joint with dot',nm,'rc',rc,'RIGHT' if nets==one else 'WRONG','lvs',lvs('j')[0],o.strip().replace('\n',' / ')[-300:])
open(os.path.join(t,'first.net'),'w').write(FIRST)
# dashed wire link
go('dashed extra link',[page1(extra='[2 2] 0 d\n'+wire((150,130),(200,130),(200,100))+'[] 0 d\n'),page2])
# gray/white covered (erased) line, i.e. white-coloured wire
go('white wire shorts R1',[page1(extra='1 G\n'+wire((95,100),(95,110),(120,110),(120,100))+'0 G\n'),page2])
# near-miss wire ends
go('wire end 0.6pt short of wire',[page1().replace(wire((150,100),(150,148)),wire((150,100.6),(150,148))),page2])
# net name typo between pages
go('name OUT vs OUTX',[page1(),page2.replace('(OUT)','(OUTX)')])
# value on drawing differs from BOM
go('value text 100k drawn beside R1',[page1(extra=text(102,110,'100k')),page2])
# npn arrow
# INCOMPLETE feeding lvs
rc,o,nets,_=read('inc',[page1(cross=wire((330,130),(370,130)),dots=0),page2]); L=lvs('inc'); print('## INCOMPLETE rc',rc,'lvs',L[0],L[1][-120:].replace('\n',' / '),open(t+'/inc.net').readline().strip())
rc,o,nets,_=read('inc2',[page1(extra=text(20,300,'R1')),page2],bom='R77,1k,\n'); L=lvs('inc2'); print('## INCOMPLETE2 rc',rc,'lvs',L[0],open(t+'/inc2.net').readline().strip()[-60:])
# same reading fed twice
rc,o,nets,_=read('a',[page1(plus='2',minus='3'),page2]); x=open(t+'/a.net').read(); open(t+'/first.net','w').write('# first reading\n'+x.split('\n',1)[1]); L=lvs('a'); print('## read2 output copied as first netlist: lvs rc',L[0]); open(t+'/first.net','w').write(x+'\n'); print('## header kept, one newline added: lvs rc',lvs('a')[0],lvs('a')[1][-200:].replace('\n',' / '))
