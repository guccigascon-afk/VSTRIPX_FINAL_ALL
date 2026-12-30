cd /home/claude/room1176/work/UA1176LN; . ../handscripts/env.sh
$H/gmk.sh osALL_Q10 2400 os-pick $NL --set $ALL,$HOT $V --levels -30,-19 --os-list 8 --linearize $LIN,Q10 --save ../logs/osALL_Q10.txt
$H/gmk.sh osALL_Q7Q10 2400 os-pick $NL --set $ALL,$HOT $V --levels -30,-19 --os-list 8 --linearize $LIN,Q7,Q10 --save ../logs/osALL_Q7Q10.txt
$H/gmk.sh osR20_Q7Q10 2400 os-pick $NL --set SW9=HI,SW20A=HI,SW20B=HI,$HOT $V --levels -30,-19 --os-list 8 --linearize $LIN,Q7,Q10 --save ../logs/osR20_Q7Q10.txt
