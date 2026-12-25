#!/bin/bash
# what the kit at HEAD does for the 5 items, real connector files as input
G="python3 -I /home/claude/lanes/A1/gearmodkit/kit/tools/gmk.py"; F=/home/claude/lanes/log_A1/fx; T=$(mktemp -d); cd $T
r(){ echo "\$ $*"; "$@" 2>&1 | cut -c1-600; echo "rc=${PIPESTATUS[0]}"; }
r $G init P --name UA1176LN --gear 1176LN; r $G init P --name UA1176LN; head -1 P/DECISIONS.md
r $G sources plan --root P
U=https://en.wikipedia.org/wiki/1176_Peak_Limiter; Q="The 1176 uses a field-effect transistor"
r $G sources attach web $F/firecrawl_page.json --quote "$Q" --root P
r $G sources attach web $U --text $F/firecrawl_page.json --quote "$Q" --root P
r $G sources attach datasheet https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf --text $F/firecrawl_file.pdf --root P
mkdir -p P/sources/docs; cp $F/firecrawl_file.pdf P/sources/docs/a.pdf; r $G sources add a P/sources/docs/a.pdf --root P
printf 'Spec of VTB 9045 input transformer. %.0s' $(seq 200) > v.txt; r $G sources attach datasheet https://maker.example/VTB9045 --text v.txt --root P
r $G sources fetch datasheet https://no-such-maker.example/x.pdf --root P
