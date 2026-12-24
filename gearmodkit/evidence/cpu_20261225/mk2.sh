#!/bin/bash
# mk2.sh NAME RUNTIME.h circuits(rt,mp,op) [flags]: build with that runtime file (timing + callgrind builds)
set -e; N=$1; RT=$2; CS=$3; shift 3; D=/tmp/n8/v/$N; mkdir -p $D; cp $RT $D/gmk_dk_runtime.h; ln -sfn /root/.cache/gmk/highway-1.4.0/hwy $D/hwy
cp /tmp/n8/rt_out/rudetube_dk.h /tmp/n8/mp_out/mp573_dk.h /tmp/n8/mp5_out/mp566_dk.h $D/
b() { g++ -O3 -std=c++17 -DHDR="\"$2_dk.h\"" -DNS=$2 -DCFG=$3 -DOS=$4 -DVFS=$5 -I$D "${@:6}" /tmp/n8/b.cpp -o $D/$1; }
[[ $CS == *rt* ]] && { b rt rudetube 0 4 13.79 "$@" & b rt_cg rudetube 0 4 13.79 -DCG "$@" & }
[[ $CS == *mp* ]] && { b mp mp573 0 2 1.0954 "$@" & b mp_cg mp573 0 2 1.0954 -DCG "$@" & }
[[ $CS == *op* ]] && { b op mp566 0 8 1.0 "$@" & b op_cg mp566 0 8 1.0 -DCG "$@" & }
wait
