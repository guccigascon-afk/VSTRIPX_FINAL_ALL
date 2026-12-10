#!/bin/bash
# usage: cmp.sh binA binB ; min-of-5 for each case
for args in "48000 4" "44100 4 gain=10 level=5" "96000 4 gain=10 level=10"; do
 for b in $1 $2; do m=999; for i in 1 2 3 4 5; do v=$(./$b $args); m=$(python3 -c "print(min($m,$v))"); done; echo "$args $b $m"; done; done
