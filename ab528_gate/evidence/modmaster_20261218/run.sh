#!/bin/bash
# usage: run.sh tag "REF=newvalue"   (value replaces 3rd field of the REF row)
cd /home/user/vstripx_final_all/ab528_gate
tag=$1; shift
cp netlist/AB528_R1.net /tmp/mod/$tag.net
for kv in "$@"; do ref=${kv%%=*}; val=${kv#*=}; sed -i "s/^\($ref [A-Z_]* \)[^ ]*/\1$val/" /tmp/mod/$tag.net; done
SET=RLY1a=HI,RLY1b=HI,RLY2a=HI,RLY2b=HI,RLY3a=HI,RLY3b=HI,SW4a=HI,SW4b=HI,SW3A456=HI,SW3B1234=HI,P1=1
G="python3 -I ../gearmodkit/kit/tools/gmk.py spice"
C="--models spice/models.lib --map sync_map.tsv --board MAIN --load OUT_HOT,OUT_COLD=10k --in IN_HOT,IN_COLD --out OUT_HOT,OUT_COLD --set $SET"
for f in 40 1000; do $G thd /tmp/mod/$tag.net $C --rs 150 --f $f --levels -41,-26,-16 --csv /tmp/mod/${tag}_thd$f.csv >/dev/null 2>&1; done
$G ac /tmp/mod/$tag.net $C --rs 150 --f 10:40000:24 --csv /tmp/mod/${tag}_ac.csv >/dev/null 2>&1
echo $tag done
