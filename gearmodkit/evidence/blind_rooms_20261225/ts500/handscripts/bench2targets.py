# bench table of topic 83 (maker, S002) -> targets.tsv rows. dBu = 20*log10(V/0.7746); switch positions -> netlist names as read on sheets 1 and 3
import math
dbu = lambda v: 20*math.log10(v/0.7745966692)
SAT = {'left':'SW1=LO','center':'SW1=MID','right':'SW1=HI'}
SP = {'7.5':('1','1','U7=1111,U8=1111'), '15':('0','1','U7=1100,U8=1100'), '30':('0','0','U7=0000,U8=0000')}   # LP2, LP1, HB1/HB2
def u6(bias, sp):
    lp2, lp1, _ = SP[sp]; hbe = '0' if bias == 'right' else '1'
    if bias != 'left': lp1 = lp2 = '0'
    return f'U6={hbe}{lp2}{lp1}{hbe},{SP[sp][2]}'       # mask order pins 2-3 (HBE), 6-7 (LP2), 10-11 (LP1), 14-15 (HBE)
R = [(1000,.4,'left','right','7.5',9.2),(1000,.4,'center','right','7.5',7.4),(1000,.4,'right','right','7.5',7.1),
 (40,.25,'left','center','7.5',9.4),(40,.25,'left','center','15',8.5),(40,.25,'left','center','30',7.5),
 (60,.25,'left','center','7.5',7.5),(60,.25,'left','center','15',9.3),(60,.25,'left','center','30',8.7),
 (80,.25,'left','center','7.5',5.4),(80,.25,'left','center','15',7.9),(80,.25,'left','center','30',9.3),(80,.25,'left','right','30',6.1),
 (10000,.25,'left','left','7.5',2.5),(10000,.25,'left','left','15',4.1),(10000,.25,'left','left','30',5.1),(10000,.25,'left','right','7.5',5.1)]
fit = {6, 13, 17}
for i,(f,vi,sat,bias,sp,vo) in enumerate(R,1):
    note = f'{vi} VAC in, {vo} VAC out; TAPE SAT {sat}, BIAS {bias}, SPEED {sp}, TS500 ON, both pots on 10 (maker, topic 83, values "approximate")'
    if i <= 3: note += '; speed not stated by the maker, no effect with BIAS right'
    print('\t'.join([f'B{i:02d}','out_dbu','fit' if i in fit else 'holdout',f'f={f};set={SAT[sat]},SW2=HI,{u6(bias,sp)},P1=1,P2=1',f'{dbu(vi):.3f}',f'{dbu(vo):.2f}','-','ss_forum83','service_manual' if 0 else 'forum',note]))
