#!/bin/bash
# run.sh <logname> <timeout_s> cmd... : logs command, output, rc. never overwrites
W=/home/claude/room1176/work; n=$1; t=$2; shift 2
f=$W/logs/$(date -u +%d%H%M%S)_$n.log
printf '$' >"$f"; printf ' %q' "$@" >>"$f"; echo >>"$f"
timeout "$t" "$@" >>"$f" 2>&1; rc=$?; echo "rc=$rc" >>"$f"; cat "$f" | tail -n ${TAILN:-400}; exit $rc
