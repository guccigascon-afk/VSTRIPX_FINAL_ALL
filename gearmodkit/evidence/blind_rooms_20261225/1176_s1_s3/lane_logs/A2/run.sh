#!/bin/bash
# run.sh <log name> <command...> : command line, whole output, rc
L=/home/claude/lanes/log_A2/$1.log; shift; cd /home/claude/lanes/A2
{ echo "\$ $*"; echo "# $(date -u +%FT%TZ) HEAD $(git rev-parse --short HEAD) dirty: $(git status --short | tr '\n' ' ')"; timeout 900 "$@" 2>&1; echo "rc=$?"; } > $L; tail -${T:-6} $L
