K=/home/claude/scratchV/wn/gearmodkit/kit; T=/home/claude/scratchV/ms2; rm -rf $T; mkdir -p $T/fixtures; ln -s $K $T/kit; cp -r $K/../fixtures/handwritten_ref $T/fixtures/p; cd $T/fixtures/p
g(){ timeout 100 python3 -I -B $K/tools/gmk.py "$@" 2>&1; }
echo "== rail names with a sign or digit in sync_map"; cp sync_map.tsv /tmp/sm.bak; for n in '+15V' '48V' '-15V' 'VCC.A'; do cp /tmp/sm.bak sync_map.tsv; printf -- "$n\t-\trail\thãng\t15\n" >> sync_map.tsv; g check --root . --release | grep -i "invalid ident\|^=>" | head -3; done
cp /tmp/sm.bak sync_map.tsv
echo "== bad GMK_TIMEOUT"; for v in abc 0 90000; do echo "- $v"; GMK_TIMEOUT=$v g check --root . --release | tail -2 | cut -c1-200; done
echo "== NOT RUN claims"; cp DECISIONS.md /tmp/d.bak
t(){ cp /tmp/d.bak DECISIONS.md; mkdir -p evidence; echo x > evidence/probe_2026-12-26.txt; printf -- "$2\n" >> DECISIONS.md; echo "- $1: $(g check --root . --release | grep '^capability\|^=>' | tr '\n' '|' | cut -c1-260)"; }
t "claim, no probe" "- pluginval NOT RUN"; t "claim in a fence" '```\n- pluginval NOT RUN\n```'; t "claim with ./evidence probe" "- pluginval NOT RUN (./evidence/probe_2026-12-26.txt)"; t "claim with evidence probe" "- pluginval NOT RUN (evidence/probe_2026-12-26.txt)"
cp /tmp/d.bak DECISIONS.md; rm -rf evidence
