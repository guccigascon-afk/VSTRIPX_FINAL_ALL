#!/bin/bash
# usage: ref.sh <kit> <out prefix>: audit-diff on every bridge_suite circuit and ts500_r2; prints seconds and rc
K=$1; P=$2; W=/home/claude/lanes/log_A4/w; F=/home/claude/lanes/A4/gearmodkit/fixtures; B=$F/bridge_suite; G=$K/tools/gmk.py
go(){ n=$1; shift; t=$(date +%s.%N); timeout 1500 python3 -I $G audit-diff "$@" > $W/$P.$n.txt 2> $W/$P.$n.err; r=$?; echo "$n rc=$r seconds=$(echo "$(date +%s.%N)-$t"|bc) $(tail -1 $W/$P.$n.txt)"; }
for n in ce_bjt jfet_cs opto_comp triode_12ax7 xfmr_amp; do go $n $B/$n.net --models $B/models.lib --map $B/sync_map.tsv --gnd 0V --in IN --out OUT --levels -10,0,10; done
go discrete_preamp $B/discrete_preamp.net --models $B/models.lib --map $B/discrete_preamp_map.tsv --gnd 0V --in IN --out OUT --levels -20,-10,0
go ts500_r2 $F/ts500_r2/TS500.net --board MAIN --models $W/ts.lib --map $W/ts_map.tsv --gnd 0V --set SW1=MID,SW2=HI,SW3=MID,SW4=MID --in IN_HOT,IN_COLD --out OUT_HOT,OUT_COLD --load OUT_HOT,OUT_COLD=10k --levels -20,-10
