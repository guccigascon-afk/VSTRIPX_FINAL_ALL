#!/bin/bash
# THD of the whole preamp for the plausible range of T2_SAT (writes CSV for `gmk ear --thd`-style comparison)
K=/home/user/pl_mp573/kit/gear-mod-kit/kit; cd /home/user/pl_mp573/work
for s in 0.075 0.0893081 0.183295; do for f in 20 50 1000; do
 python3 -I $K/tools/gmk.py dk thd MP573/netlist/MP573_R1.net --models MP573/spice/models.lib --map /tmp/m_$s.tsv --set SW4?40=HI,SW3=HI,P1=0.5 --rs 150 --in INP,INN --out OUTP,OUTN --f $f --levels -40,-30,-20,-13 --csv MP573/results/t2sat_${s}_$f.csv | grep -v "^#" | cut -c1-150 | tail -5 | sed "s/^/T2_SAT=$s f=$f  /"; done; done
