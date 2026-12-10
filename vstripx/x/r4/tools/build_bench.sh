#!/bin/bash
# usage: build_bench.sh <srcroot/vsx> <out> [extra flags]
S=$1; O=$2; shift 2
g++ -O2 -std=c++17 -DNOMINMAX -I$S/source $S/tests/bench.cpp "$@" -o $O
