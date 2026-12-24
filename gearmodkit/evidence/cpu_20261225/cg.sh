#!/bin/bash
# cg.sh VARIANT CIRCUIT LEVEL FREQ HOSTSAMPLES -> instructions per host sample
cd /tmp/n8/v/$1; o=/tmp/n8/cgout/$1.$2.$3.$4; mkdir -p /tmp/n8/cgout
valgrind --tool=callgrind --collect-atstart=no --callgrind-out-file=$o ./$2_cg $3 $4 - 1 $5 > $o.log 2>&1
awk -v n=$5 -v t="$1 $2 $3 $4" '/^(summary|totals):/{print t, $2/n; exit}' $o
