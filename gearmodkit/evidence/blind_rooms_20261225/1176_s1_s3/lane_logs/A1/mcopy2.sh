#!/bin/bash
# scratch COPY of the commit with a refreshed MANIFEST (the worktree keeps the old one): do the two red tests go green?
T=$(mktemp -d); git -C /home/claude/lanes/A1 archive HEAD | tar x -C $T; cd $T; K=gearmodkit/kit
python3 -I $K/tools/gmk.py manifest --update; echo "rc=$?"
for t in slim_portable blind_audit_holes gate_integrity n5_gate_hardening release_attacks; do timeout 400 python3 -I $K/tests/test_$t.py $K/tools/gmk.py | tail -3; echo "$t rc=${PIPESTATUS[0]}"; done
