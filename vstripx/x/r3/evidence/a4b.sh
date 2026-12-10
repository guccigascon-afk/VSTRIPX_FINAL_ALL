#!/bin/bash
# a4b.sh <tag> <nt-binary> <f> <levels>
cd /home/claude/w/mpx; ws=""; for L in ${4//,/ }; do $2 96000 $3 $L 0.5 1 > /tmp/$1_$3_$L.bin 2>/dev/null; python3 -I /home/claude/w/tools/mkwav.py /tmp/$1_$3_$L.bin a4b/$1_$3_$L.wav 96000; ws="$ws,a4b/$1_$3_$L.wav"; done
python3 -I /root/.claude/plugins/synced/0a31a49d-ab7c-41aa-bffe-ce5fba55afac_5d88f6e5-c283-41d0-b99a-cc3b18e21fe9/gear-mod-kit/kit/tools/gmk.py audit-4b netlist/MP573_R2.net --models spice/models_dk.lib --map docs/sync_map.tsv --set "SW4?30=HI,RLY1?=LO,SW1=LO,RLY2?=HI,RLY3?=LO,P2=0.11287,P1=0.5" --rs 150 --load OUT_P,OUT_N=24k --in IN_P,IN_N --out OUT_P,OUT_N --product ${ws#,} --f $3 --levels $4 --null -60 > /home/claude/w/ev/audit4b_$1_$3.txt 2>&1; echo "done $1 $3 $?"
