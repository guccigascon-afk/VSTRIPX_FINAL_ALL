#!/bin/bash
# t.sh <logname> [row...]: the new test file
n=$1; shift; exec /home/claude/lanes/log_A1/r.sh $n python3 -I gearmodkit/kit/tests/test_sources_connector.py gearmodkit/kit/tools/gmk.py "$@"
