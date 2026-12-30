# lvs of the TS500 reading; only the taper letters of P1, P2 (drawing: 10KA, 10KB) are set as the room wrote them (10kB, 10kA; reason in its netlist head)
sed "s/^P1 POT 10kA/P1 POT 10kB/;s/^P2 POT 10kB/P2 POT 10kA/" /home/claude/lanes/log_A3/out_ts500_eye.net > /home/claude/lanes/log_A3/scratch/tapers.net
diff /home/claude/lanes/log_A3/out_ts500_eye.net /home/claude/lanes/log_A3/scratch/tapers.net
python3 -I /home/claude/lanes/A3/gearmodkit/kit/tools/extra/s1_check.py lvs /home/claude/lanes/rooms/ts500/project/netlist/TS500_R1.net /home/claude/lanes/log_A3/scratch/tapers.net
