#!/bin/bash
# real results, saved unchanged by the four connectors on 25/12/2026, one public page
G="python3 -I /home/claude/lanes/A1/gearmodkit/kit/tools/gmk.py"; F=/home/claude/lanes/log_A1/real; T=$(mktemp -d); cd $T; $G sources init --root P >/dev/null; sha256sum $F/*
for n in tinyfish apify bright parallel; do echo "\$ sources attach web $F/$n.txt"; $G sources attach web $F/$n.txt --quote "became available as software plugins that run in" --quote "component that transfers electrical energy" --root P 2>&1 | cut -c1-400; echo "rc=${PIPESTATUS[0]}"; done
grep "^S" P/sources/search_log.tsv; grep "" P/sources/ev/S*.txt | grep "capture:\|quote:" | cut -c1-260; ls P/sources/ev/_pending 2>/dev/null
for f in P/sources/ev/_pending/* P/sources/ev/S*.txt; do echo "== $f"; sed -n 6,12p $f | cut -c1-200; done
