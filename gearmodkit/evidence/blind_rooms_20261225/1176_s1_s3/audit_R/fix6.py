s=open('/home/claude/scratchR/n2_r2.py').read(); exec(s[:s.index("go('base'")])
import subprocess
T2='/home/claude/scratchR/new2/gearmodkit/kit/tools/'
def L(n,a,b): 
    open(f'{t}/{n}1.net','w').write(a); open(f'{t}/{n}2.net','w').write(b); r=run(T2+'extra/s1_check.py','lvs',f'{n}1.net',f'{n}2.net'); print(f'{n:28s} lvs rc',r[0],r[1].strip().splitlines()[-1][:160])
A=FIRST
L('hand_other_names',A,A.replace('=A','=n1').replace('=B','=n2').replace('=C ','=n3 ').replace('=C\n','=n3\n'))
sm='.section MAIN 1\nR1 R 10k 1=IN 2=OUT\nC1 C 10n 1=OUT 2=0V\n'
L('RC, all nets named in drawing',sm,'# typed by B\n'+sm); L('.. other row order',sm,'.section MAIN 1\nC1 C 10n 1=OUT 2=0V\nR1 R 10k 1=IN 2=OUT\n'); L('.. value 10K vs 10k',sm,sm.replace('10k','10K')); L('.. pins swapped',sm,sm.replace('1=IN 2=OUT','1=OUT 2=IN'))
rc,o,nets,_=read('a',[page1(),page2]); x=open(t+'/a.net').read(); L('read2 first, hand second',x,A); L('hand first, read2 second',A,x); L('hand quoting read2 in a note',"# compared with the second reading by s1_check.py read2\n"+A,x)
# eye: dot / skip answers
tail = zig(300, 75) + text(302, 67, 'R4') + wire((290, 75), (300, 75)) + gnd(290, 75) + zig(440, 75) + text(442, 67, 'R5') + wire((454.4, 75), (470, 75)) + gnd(470, 75); bom45='R4,1k,\nR5,1k,\n'
one = sorted(map(sorted, [s_ | ({'R4.1', 'R5.2'} if 'C1.2' in s_ else {'R4.2', 'R5.1'} if 'Q1.C' in s_ else set()) for s_ in WANT])); apart=sorted(map(sorted, [s_ | ({'R4.1', 'R5.2'} if 'C1.2' in s_ else set()) for s_ in WANT] + [{'R4.2', 'R5.1'}]))
sq=lambda x,y,r=1.7: path([(x-r,y-r),(x+r,y-r),(x+r,y+r),(x-r,y+r)],'h f')
pg=[page1(cross=wire((314.4,75),(440,75))+sq(400,75)+tail),page2]
for n,row,w in (('dot',"dot 1:400,75\n",one),('skip why','skip 1:400,75 a test pad\n',apart),('skip no why','skip 1:400,75\n',None),('dot elsewhere','dot 1:410,75\n',None),('? as drafted',None,None)):
    rc,o,nets,eye=read('q',pg,bom=bom45); open(t+'/q.txt','w').write(row or eye); rc,o,nets,_=read('q',pg,'--eye','q.txt',bom=bom45); print(f'eye {n:14s} rc',rc,'as answered' if nets==w else 'other',o.strip().splitlines()[-1][:170])
# honest crossings near symbols on normal page, dot pages with small shapes elsewhere
for n,c in (('gnd triangle at a crossing',wire((330,130),(370,130))+gnd(350,130)),('testpad ring away',ring(500,300,3,'h S')),('3 mm circle around crossing',wire((330,130),(370,130))+ring(350,130,3,'h S')),('arrow port on crossing',wire((330,130),(370,130))+path([(347,127),(353,130),(347,133)],'h S')),('big circle r=8',wire((330,130),(370,130))+ring(350,130,8,'h S')),('dot off by 1pt',wire((330,130),(370,130))+dot(351,130))):
    rc,o,nets,_=read('w',[page1(cross=c),page2]); print(f'{n:30s} rc',rc,'RIGHT(not joined)' if nets==sorted(map(sorted,WANT)) else 'OTHER',o.strip().replace('\n',' / ')[:230])
