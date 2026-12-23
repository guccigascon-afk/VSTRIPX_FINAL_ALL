#!/bin/bash
# ins.sh bin : instructions per host sample, incremental (4800-sample runs)
cd /tmp/claude-0/s/965460109556/scratchpad/cpu
for a in "0 1000 -18" "0 1000 0" "0 15000 -18" "0 15000 0" "3 1000 -18" "3 15000 0" "5 1000 -18" "5 1000 0" "5 15000 0"; do
 n=$(valgrind --tool=callgrind --toggle-collect='hotrun*' --callgrind-out-file=cg/tmp_$1.out ./$1 $a 4800 - ${2:-sine} 0.5 1 ${3:-2} 2>&1 | grep Collected | awk '{print $4}'); echo "$1 | $a | $((n/4800))"; done
