#!/bin/bash
# probe.sh <gear> <id=file[=note]>... : a fresh project with these sources; prints anchor specs, then the S0 line
G=$1; shift; P=$(mktemp -d); K=/home/claude/lanes/A2/gearmodkit/kit; mkdir $P/sources; S=/home/claude/lanes/log_A2/src
printf "# $G | So\n\n## Gate\n\n- sources: sources/manifest.tsv\n- targets: targets.tsv\n" > $P/DECISIONS.md
for x in "$@"; do IFS== read -r i f n <<<"$x"; cp $S/$f $P/sources/; python3 -I $K/tools/gmk.py sources add $i sources/$f --page 1 ${n:+--note "$n"} --root $P >/dev/null || echo "add $i failed"; done
echo "--- anchor specs $X"; python3 -I $K/tools/gmk.py anchor specs $X --root $P | tee $P/targets.tsv; echo "rc=${PIPESTATUS[0]}"; echo "--- stage check S0 with these rows"; python3 -I $K/tools/gmk.py stage check S0 --root $P | grep '^S0'
