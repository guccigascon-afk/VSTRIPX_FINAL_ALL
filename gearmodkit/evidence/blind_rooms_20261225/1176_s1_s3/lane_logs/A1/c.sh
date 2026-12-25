#!/bin/bash
# c.sh <msg> <changelog line>: changelog line, then a local commit of my files
cd /home/claude/lanes/A1; python3 -I - "$2" <<'P'
import sys; p='gearmodkit/docs/CHANGELOG.md'; s=open(p,encoding='utf8',newline='').read(); h='## Chưa phát hành'; i=s.index('\n',s.index(h))+1
j=i
while s[j:].startswith('- [phòng]'): j=s.index('\n',j)+1
open(p,'w',encoding='utf8',newline='').write(s[:j]+'- [phòng] '+sys.argv[1]+'\n'+s[j:])
P
git add gearmodkit/kit/tools/gmk gearmodkit/kit/tools/extra/s1_check.py gearmodkit/docs/CHANGELOG.md gearmodkit/kit/tools/gmk/sources.py gearmodkit/kit/tools/gmk/gate/commands.py gearmodkit/kit/stages/S0_init.md gearmodkit/kit/tests && git commit -q -m "$1" && git log --oneline -1 --stat
