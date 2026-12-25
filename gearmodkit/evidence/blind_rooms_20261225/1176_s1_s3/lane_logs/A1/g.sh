#!/bin/bash
n=$1; shift; exec /home/claude/lanes/log_A1/r.sh $n python3 -I gearmodkit/kit/tests/test_friction_gates.py gearmodkit/kit/tools/gmk.py "$@"
