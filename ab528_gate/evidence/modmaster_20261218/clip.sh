#!/bin/bash
cd /home/user/vstripx_final_all/ab528_gate
tag=$1; shift
cp netlist/AB528_R1.net /tmp/mod/$tag.net
for kv in "$@"; do ref=${kv%%=*}; val=${kv#*=}; sed -i "s/^\($ref [A-Z_]* \)[^ ]*/\1$val/" /tmp/mod/$tag.net; done
SET=RLY1a=HI,RLY1b=HI,RLY2a=HI,RLY2b=HI,RLY3a=HI,RLY3b=HI,SW4a=HI,SW4b=HI,SW3A456=HI,SW3B1234=HI,P1=1
python3 -I ../gearmodkit/kit/tools/gmk.py spice thd /tmp/mod/$tag.net --models spice/models.lib --map sync_map.tsv --board MAIN --load OUT_HOT,OUT_COLD=10k --in IN_HOT,IN_COLD --out OUT_HOT,OUT_COLD --set $SET --rs 150 --f 1000 --levels -16,-13,-11,-9 --csv /tmp/mod/${tag}_clip.csv >/dev/null 2>&1
echo "== $tag"; grep -v '^#' /tmp/mod/${tag}_clip.csv | cut -d, -f1-5
