#!/bin/bash
# the real connector files saved on 25/12/2026 (fx/), not the shapes of the test
G="python3 -I /home/claude/lanes/A1/gearmodkit/kit/tools/gmk.py"; F=/home/claude/lanes/log_A1/fx; T=$(mktemp -d); cd $T; $G sources init --root P >/dev/null
r(){ echo "\$ $*"; "$@" 2>&1 | cut -c1-500; echo "rc=${PIPESTATUS[0]}"; }
U=https://en.wikipedia.org/wiki/1176_Peak_Limiter
r $G sources attach web $F/firecrawl_page.json $F/brightdata.txt $F/parallel.txt --quote "Will Shanks invented nothing of this line" --quote "underwent a number of revisions" --root P
r $G sources attach datasheet $F/firecrawl_file.txt --root P
r $G sources attach datasheet https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf $F/firecrawl_file.pdf --root P
cat P/sources/search_log.tsv P/sources/manifest.tsv | grep -v "^#"; head -8 P/sources/ev/S00*.txt | cut -c1-200; r $G sources audit --root P
