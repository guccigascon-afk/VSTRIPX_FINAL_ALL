# every guard of s1_check.py switched off in a COPY of the kit tools: the test must FAIL
set -u; K=/home/claude/lanes/A3/gearmodkit/kit; D=$(mktemp -d)
m() { rm -rf $D/kit; mkdir -p $D/kit; cp -r $K/tools $K/tests $K/VERSION $D/kit/; python3 -I - "$D/kit/tools/extra/s1_check.py" "$2" "$3" <<'P' || { echo "MUTANT NOT APPLIED: $1"; return; }
import sys; p,a,b=sys.argv[1:]; t=open(p).read(); assert t.count(a)==1,(t.count(a),a); open(p,'w').write(t.replace(a,b))
P
timeout 200 python3 -I $D/kit/tests/test_read2.py $D/kit/tools/gmk.py > $D/out; r=$?; echo "== $1: rc=$r $([ $r = 1 ] && echo RED || echo 'SURVIVES')"; grep "  FAIL" $D/out | cut -c1-150; }
m "crossing always joined" "if not hit and on(p, b, 0)" "if False and on(p, b, 0)"
m "pieces that end on a crossing are joined" "or hit and flat[i] != flat[j]" "or False and flat[i] != flat[j]"
m "dots ignored" "for d in P.dots: join(" "for d in []: join("
m "no-dot page accepted" "(note if P.dots else bad)" "(note)"
m "pin without number accepted" "elif len(got) < len(e): bad" "elif False: bad"
m "line through plates ignored" "'a line runs through both plates' if l & r else ''" "''"
m "symbol without ref dropped" "if not r: lost.append((no, k, b, ks.values()))" "if not r: pass"
m "missing BOM refs not said" "if miss := [" "if miss := [] and ["
m "a pin row without pin names accepted" "or not all(at) or w == 'part' and not all(m[1] for m in at)" "or not all(at)"
m "place without wire accepted" "if d > t: sys.exit" "if False: sys.exit"
m "scan accepted" "if not P.segs: bad.append" "if not P.segs: note.append"
rm -rf $D
