K=/home/claude/scratchV/wz/gearmodkit/kit; T=$(mktemp -d -p /home/claude/scratchV); cd $T
printf '.section MAIN 1\nRS R 1k 1=IN 2=A\nU1 VCA MYVCA IN=A OUT=OUT EC=EC GND=0V\nRL R 10k 1=OUT 2=0V\nCL C 10n 1=OUT 2=0V\nRE R 1k 1=VC 2=EC\nRE2 R 1M 1=EC 2=0V\n' > c.net; printf '* gmk: UNVERIFIED src=x\n.MODEL MYVCA VCA (EC_MV=6.1 R_IN=20000 I_MAX=0.02)\n' > m.lib; printf '# name\texpr\tsource\tstatus\tvalue\nVC\t-\trail\thãng\t0.0366\n' > map.tsv
A="--models m.lib --map map.tsv --in IN --out OUT --gnd 0V"
python3 -I -B $K/tools/gmk.py dk fr c.net $A --f 1000:1001:2 --fs 96000 2>&1 | tail -3 | cut -c1-200
python3 -I -B $K/tools/gmk.py dk emit c.net $A --config M= --name syn --outdir o >/dev/null 2>&1; printf '#include <cstdio>\n#include <cmath>\n#include "syn_dk.h"\nint main(){gmkdk::Model m;m.prepare(*syn::configs[0],96000,nullptr);std::printf("nonlinear core small signal at 1 kHz %%.4f dB\\n",20*std::log10(m.gainAt(1000)));}' > h.cpp; g++ -O1 -std=c++17 -Io h.cpp -o h && ./h; rm -rf $T
