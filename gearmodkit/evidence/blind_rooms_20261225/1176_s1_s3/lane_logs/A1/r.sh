#!/bin/bash
# r.sh <logname> <cmd...>: run from the worktree, keep command, whole output, rc
L=/home/claude/lanes/log_A1/$1.log; shift; cd /home/claude/lanes/A1
{ echo "\$ $*"; echo "HEAD $(git rev-parse --short HEAD) dirty: $(git status --short | tr '\n' ' ')"; timeout 900 "$@" 2>&1; echo "rc=$?"; } > $L; cat $L | cut -c1-${W:-700} | tail -${N:-25}
