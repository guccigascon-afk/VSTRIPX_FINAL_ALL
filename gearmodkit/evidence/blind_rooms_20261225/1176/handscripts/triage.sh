#!/usr/bin/env bash
# biến thể map/model → ac + thd, so với bản gốc bằng ear
cd /home/user/pl_1176/work/UA1176LN; G="python3 -I /home/user/pl_1176/kit/gear-mod-kit/kit/tools/gmk.py"
N=netlist/UA1176LN_R1.net; SET=R1A=0,R1B=1,R23=1,SW9=LO,R59=0.253; O=evidence/triage; mkdir -p $O
C="--in IN --out OUT --load OUT=600 --set $SET"
var(){ # tên map lib
 $G spice ac $N --models $3 --map $2 $C --at 20,1000,20000 --csv $O/$1_ac.csv >$O/$1.txt 2>&1; echo "rc=$?" >>$O/$1.txt
 for f in 50 1000; do $G spice thd $N --models $3 --map $2 $C --f $f --levels -40,-23 --csv $O/$1_thd$f.csv >>$O/$1.txt 2>&1; echo "rc=$?" >>$O/$1.txt; done; }
m(){ sed -E "s/^($1\t.*\t)[^\t]+$/\1$2/" sync_map.tsv >$O/map_$3.tsv; diff -q sync_map.tsv $O/map_$3.tsv >/dev/null && echo "KHONG DOI $3"; var $3 $O/map_$3.tsv spice/models.lib; }
var base sync_map.tsv spice/models.lib &
m T1_LM 6.2 t1lm_x2 & m T1_DCR_P 36 t1dcrp_p20 & m T1_K 0.999 t1k_999 &
wait
m T2_LM 0.5 t2lm_05 & m T2_DCR_P 54 t2dcrp_54 & m T2_DCR_S 2.28 t2dcrs_p50 & m T2_K 0.999 t2k_999 &
wait
# thay thẻ bán dẫn: 2N3707 -> thẻ 2N3391 (PN100A); 2N3391 hFE x0.7 / x1.4; 2N5457 VTO -20 %
sed -E '/^\.model 2N3707 /Id' spice/models.lib >$O/lib_q3707.lib; grep -iE '^\.model 2N3391 ' spice/models.lib | sed 's/2N3391/2N3707/' >>$O/lib_q3707.lib
sed -E '/^\.model 2N3391 /I s/BF=2000/BF=1200/' spice/models.lib >$O/lib_q3391bf.lib
sed -E '/^\.model 2N5457 /I s/VTO=-1.2516109/VTO=-1.5/' spice/models.lib >$O/lib_vto15.lib
sed -E '/^\.model 2N3053 /I s/\)$/ CJC=15p CJE=80p)/' spice/models.lib >$O/lib_q3053c.lib
for x in q3707 q3391bf vto15 q3053c; do cmp -s spice/models.lib $O/lib_$x.lib && echo "KHONG DOI $x"; var $x sync_map.tsv $O/lib_$x.lib & done; wait
for v in t1lm_x2 t1dcrp_p20 t1k_999 t2lm_05 t2dcrp_54 t2dcrs_p50 t2k_999 q3707 q3391bf vto15 q3053c; do
 for k in ac thd50 thd1000; do echo "== $v $k"; $G ear $O/${v}_$k.csv $O/base_$k.csv 2>&1 | tail -6; done; done
