# the room's bom-diff command (logs/52_bomdiff.try2.log) without its SW4 list in --ignore
cd /home/claude/lanes/rooms/mp573/project
python3 -I /home/claude/lanes/A3/gearmodkit/kit/tools/extra/s1_check.py bom-diff netlist/MP573_R1.net sources/BOM.csv --ignore-file sources/scope.tsv --ignore CT1S --allow "T1:1:2=VTB9045,T2:1:1.7=VTB1847,P1a:4k7B=1KA+4K7A,P1b:1kB=1KA+4K7A,P2:5k@602=5K,RLY1a:DPDT=Submin relay DPDT 24V,RLY1b:DPDT=Submin relay DPDT 24V,RLY2a:DPDT=Submin relay DPDT 24V,RLY2b:DPDT=Submin relay DPDT 24V,RLY3a:DPDT=Submin relay DPDT 24V,RLY3b:DPDT=Submin relay DPDT 24V" --board MAIN
