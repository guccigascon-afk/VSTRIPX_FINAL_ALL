#!/usr/bin/env bash
# run.sh <logname> <cmd...>: log lệnh + output + rc
L=/home/user/pl_1176/work/logs/$1.log; shift
{ printf '$ %s\n' "$*"; bash -c "$*"; echo "rc=$?"; } >"$L" 2>&1; cat "$L"
