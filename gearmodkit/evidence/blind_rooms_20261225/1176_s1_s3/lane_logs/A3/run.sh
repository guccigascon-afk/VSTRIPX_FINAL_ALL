#!/bin/bash
# run.sh NAME CMD... : command, full output, rc -> log_A3/NAME.log
n=$1; shift; f=/home/claude/lanes/log_A3/$n.log
{ echo "# $(date -u +%FT%TZ) cwd=$PWD HEAD=$(git -C /home/claude/lanes/A3 rev-parse --short HEAD) dirty=$(git -C /home/claude/lanes/A3 status --porcelain | wc -l)"; printf '$'; printf ' %q' "$@"; echo; } > $f
timeout ${T:-600} "$@" >> $f 2>&1; rc=$?; echo "rc=$rc" >> $f; tail -${L:-15} $f
