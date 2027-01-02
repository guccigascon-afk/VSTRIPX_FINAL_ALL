#!/bin/bash
# gmk.sh <logname> <timeout_s> <gmk args...>
exec /home/claude/room1176/work/handscripts/run.sh "$1" "$2" python3 -B -I /home/claude/room1176/kit/gear-mod-kit/kit/tools/gmk.py "${@:3}"
