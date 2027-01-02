set -e; K=/home/claude/scratchV/${1:-wt}/gearmodkit/kit; T=$(mktemp -d -p /home/claude/scratchV); cd $T
printf '.section MAIN 1\nP1 POT 5M HI=IN W=OUT LO=0V\nR1 R 10M 1=OUT 2=0V\nP2 POT 10k HI=IN W=X LO=0V\nR2 R 100k 1=X 2=0V\n' > c.net; echo '* gmk: UNVERIFIED src=x' > models.lib; printf '# name\texpr\tsource\tstatus\tvalue\n' > map.tsv
python3 -I $K/tools/gmk.py dk emit c.net --models models.lib --map map.tsv --in IN --out OUT --gnd 0V --config MAIN=P1=0,P2=0.5 --name syn --outdir o
cat > h.cpp <<'C'
#include <cstdio>
#include "syn_dk.h"
int main(){int bad=0; for(double start:{0.0,1.0}){ gmkdk::Model rt,f; double x[2]={start,.5},t[2]={.6,.5}; rt.prepare(*syn::configs[0],96000,x); for(int k=0;k<4000;++k){ x[0]+=.01*(t[0]-x[0]); rt.setPotsRt(x);} rt.setPotsRt(t); double y1=rt.process(1); f.prepare(*syn::configs[0],96000,t); double y2=f.process(1);
 bool d=std::fabs(y1-y2)>1e-3; bad|=d; std::printf("smoothed as dk bridge does, 5M volume from %.0f to 0.6: output %.6f, fresh build %.6f (%.1f dB) %s\n",start,y1,y2,20*std::log10(y1/y2),d?"WRONG":"ok");} return bad;}
C
g++ -O1 -std=c++17 -Io h.cpp -o h; set +e; ./h; rc=$?; cd /; rm -rf $T; exit $rc
