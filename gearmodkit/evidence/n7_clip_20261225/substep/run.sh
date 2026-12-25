#!/bin/bash
# run.sh <src> <log> [score args...]: runs score.py, appends command, raw output, rc
cd /mnt/project-files/audit_2512/n7_goc/substep; src=$1; log=$2; shift 2
export SCORE_TMP=/tmp/score_substep GMK_KIT=/home/user/w/n7_substep/gearmodkit/kit
sed 's/par=4/par=2/' ../lab/score.py > /tmp/score_par2.py 2>/dev/null
echo "\$ score.py $src $*" | tee -a $log
python3 - "$src" "$GMK_KIT/templates" "$@" <<'P' 2>&1 | tee -a $log
import sys,runpy
src=open('/mnt/project-files/audit_2512/n7_goc/lab/score.py').read().replace('par=4','par=2')
sys.argv[0]='/mnt/project-files/audit_2512/n7_goc/lab/score.py'
exec(compile(src,sys.argv[0],'exec'),{'__name__':'__main__','__file__':sys.argv[0]})
P
echo "rc=${PIPESTATUS[0]}" | tee -a $log
