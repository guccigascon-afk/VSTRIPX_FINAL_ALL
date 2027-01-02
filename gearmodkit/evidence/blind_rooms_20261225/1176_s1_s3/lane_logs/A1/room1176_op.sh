A="/home/claude/lanes/rooms/1176/project/netlist/UA1176LN_R1.net --models /home/claude/lanes/rooms/1176/project/spice/models.lib --map /home/claude/lanes/rooms/1176/project/sync_map.tsv"
for e in spice dk; do echo "$ gmk.py $e op $A"; python3 -I gearmodkit/kit/tools/gmk.py $e op $A | grep -i "warn\|error\|fail\|v30\|brn"; echo "rc=${PIPESTATUS[0]}"; done
