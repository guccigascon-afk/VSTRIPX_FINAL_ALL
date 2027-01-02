#!/bin/bash
# usage: run.sh <logname> <cmd...> : logs command, output, rc into work/logs
L=/home/user/pl_mp573/work/logs/$1.log; shift
n=1; while [ -e "$L" ]; do n=$((n+1)); L=${L%.log}; L=${L%.try*}.try$n.log; done
export PYTHONDONTWRITEBYTECODE=1
printf '%s\n' "$*" > "$L"; "$@" 2>&1 | tee -a "$L"; r=${PIPESTATUS[0]}; echo "rc=$r" | tee -a "$L"; exit $r
