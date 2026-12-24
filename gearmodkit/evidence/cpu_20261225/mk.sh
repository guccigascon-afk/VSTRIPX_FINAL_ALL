#!/bin/bash
# mk.sh NAME KITDIR [extra flags]: build the 3 circuits with that kit's runtime. O3 like os-pick cpu
set -e; N=$1; K=$2; shift 2; D=/tmp/n8/v/$N; mkdir -p $D; cp $K/templates/gmk_dk_runtime.h $D/; ln -sfn /root/.cache/gmk/highway-1.4.0/hwy $D/hwy
cp /tmp/n8/rt_out/rudetube_dk.h /tmp/n8/mp_out/mp573_dk.h /tmp/n8/mp5_out/mp566_dk.h $D/
b() { g++ -O3 -std=c++17 -g -DHDR="\"$2_dk.h\"" -DNS=$2 -DCFG=$3 -DOS=$4 -DVFS=$5 -I$D "${@:6}" /tmp/n8/b.cpp -o $D/$1; }
b rt rudetube 0 4 13.79 "$@" & b mp mp573 0 2 1.0954 "$@" & b op mp566 0 8 1.0 "$@" & wait
b rt_cg rudetube 0 4 13.79 -DCG "$@" & b mp_cg mp573 0 2 1.0954 -DCG "$@" & b op_cg mp566 0 8 1.0 -DCG "$@" & wait
