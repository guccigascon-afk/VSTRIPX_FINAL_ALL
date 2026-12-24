v=$1; set -- $2; F=; [ $v = mask ] && { [ $1 = rt ] && F=-DGMK_DEV_MASK=0x210 || F=-DGMK_DEV_MASK=0x6; }; cd /tmp/n8
g++ -O3 -std=c++17 $F -DHDR="\"$2_dk.h\"" -DNS=$2 -DCFG=$3 -DOS=$4 -DVFS=$5 -Iv/$v b2.cpp -o v/$v/$1n
