# measure.sh ROOM NET PDF PAGES [--eye FILE]: read2 on the maker's drawing, then (reading finished) the comparison with the room's netlist
R=/home/claude/lanes/rooms/$1/project; K=/home/claude/lanes/A3/gearmodkit/kit/tools/extra/s1_check.py; O=/home/claude/lanes/log_A3/out_$1${5:+_eye}.net
sha256sum /home/claude/lanes/docs_A3/$3; python3 -I $K read2 /home/claude/lanes/docs_A3/$3 --pages $4 --bom $R/sources/BOM.csv --ignore-file $R/sources/scope.tsv -o $O $5 $6; echo "read2 rc=$?"
echo '--- draft rows'; [ -f $O.eye ] && cat $O.eye; echo '--- reading'; cat $O
echo '--- comparison'; python3 -I /home/claude/lanes/log_A3/compare_nets.py $R/netlist/$2.net $O
if [ -n "$5" ]; then python3 -I $K lvs $R/netlist/$2.net $O; echo "lvs rc=$?"; fi; true
