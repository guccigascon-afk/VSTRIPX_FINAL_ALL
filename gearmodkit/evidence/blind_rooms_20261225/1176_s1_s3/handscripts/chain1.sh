cd /home/claude/room1176/work/UA1176LN; . ../handscripts/env.sh
$H/gmk.sh vcpp5 2400 dk verify-cpp $NL --config "$C" --set $S --linearize $LIN --os 8 --oracle-spice --level -30
$H/gmk.sh anchor5 900 anchor netlist/UA1176LN_R5.net --targets targets.tsv --root . --in IN --out OUT --map sync_map.tsv --models spice/models.lib --save evidence/anchor_main.txt
$H/gmk.sh auditdiff5 3000 audit-diff $NL --set R1=0,R23=1,SW9=LO --levels -43,-33,-23
$H/run.sh runpy5 900 python3 dsp/run.py check
$H/gmk.sh ospick5 9000 os-pick $NL --config "$C" --set $HOT $V --levels -30,-19 --os-list 8 --linearize $LIN
echo CHAIN1 DONE
