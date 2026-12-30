#!/bin/bash
# fetch_match.sh URL... : download each URL into work/dl, copy to sources/ when the sha256 equals a manifest row
W=/home/claude/room1176/work; M=$W/UA1176LN/sources/manifest.tsv
for u in "$@"; do f=$W/dl/$(echo -n "$u"|md5sum|cut -c1-10); 
 r=$(curl -sSL -m 120 -o "$f" -w '%{http_code}' "$u" 2>&1); s=$(sha256sum "$f" 2>/dev/null|cut -d' ' -f1)
 t=$(awk -F'\t' -v s="$s" '$5==s{print $3}' $M); echo "$r $(stat -c %s "$f" 2>/dev/null) ${s:0:12} ${t:-no-match} $u"
 [ -n "$t" ] && cp "$f" "$W/UA1176LN/$t" && printf '%s\t%s\t%s\n' "$t" "$s" "$u" >> $W/UA1176LN/sources/urls.tsv; done
