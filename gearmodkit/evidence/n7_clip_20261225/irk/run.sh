#!/bin/bash
# run.sh <log name> <command...>: command, raw output, rc
L=/home/claude/lanes/log_N7/$1; shift; echo "\$ $*" >>$L; nice -n 15 timeout ${TMO:-3000} "$@" >>$L 2>&1; r=$?; echo "rc=$r" >>$L; exit $r
