K=/home/claude/scratchR/$1/gearmodkit/kit/tools/gmk.py; cd /home/claude/scratchR/an
python3 -I $K anchor netlist/$2.net --targets $3 --root . --models audio_std.lib --map sync_map.tsv --in IN --out OUT; echo rc=$?
