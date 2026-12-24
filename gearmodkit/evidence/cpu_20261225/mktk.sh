set -e; N=$1; RT=$2; shift 2; D=/tmp/n8/v/$N; mkdir -p $D; cp $RT $D/gmk_dk_runtime.h; ln -sfn /root/.cache/gmk/highway-1.4.0/hwy $D/hwy; cp /tmp/n8/rtk_out/rtk_dk.h $D/
for x in "" "-DCG"; do g++ -O3 -std=c++17 -DHDR="\"rtk_dk.h\"" -DNS=rtk -DCFG=0 -DOS=4 -DVFS=13.79 -I$D $x "$@" /tmp/n8/b.cpp -o $D/tk${x:+_cg} & done; wait
