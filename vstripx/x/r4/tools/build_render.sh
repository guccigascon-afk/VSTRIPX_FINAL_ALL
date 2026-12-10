#!/bin/bash
S=$1; O=$2; shift 2
g++ -O2 -std=c++17 -DNOMINMAX -I$S/source $S/tests/render.cpp "$@" -o $O
