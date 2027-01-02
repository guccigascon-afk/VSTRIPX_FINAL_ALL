#!/usr/bin/env bash
# Dựng phòng phát lại cho agent lạ. Dùng: dung_phong.sh <A|B|C|D> <repo kit> <ref> <thư mục phòng, vd /home/user/pl_A1>
#  A = S0 từ đầu (N5, N6 chép file)        B = S1 khi đã có netlist và BOM (N1, N2, N3, card zener của N6)
#  C = S1 mô phỏng + S3 trên netlist gốc (N6: zener đối đầu, node hở; fit-physical)      D = S4 từ bản hết S3 (N4)
set -euo pipefail
P=$1; REPO=$2; REF=$3; R=$4; D=/mnt/project-files/exam_mp566_final/phat_lai; X=$D/..; [ ! -e "$R" ] || { echo "FAIL $R đã có"; exit 1; }
M0=/home/claude/guccigascon-afk/vstripx_final_all; T=$(mktemp -d /tmp/pl_src.XXXX); mkdir -p "$T/k"
if [ -d "$REPO" ]; then G=$REPO; else git -C $M0 fetch -q "$REPO" "+$REF:refs/pl/$(basename "$R")"; G=$M0; REF=refs/pl/$(basename "$R"); fi   # bundle: lấy vào ref riêng, không đụng nhánh nào
SHA=$(git -C "$G" rev-parse "$REF"); git -C "$G" archive "$REF" gearmodkit | tar x -C "$T/k"
(cd "$T/k/gearmodkit" && python3 -I kit/tools/gmk.py manifest --check | tail -1 && python3 -I make_slim.py --out "$T/slim.zip" >/dev/null)
mkdir -p "$R/kit" "$R/work" "$R/docs"; (cd "$R/kit" && unzip -q "$T/slim.zip"); cp $X/../env/setup_gmk_env.sh "$R/"; cp $X/../exam_mp566_2/vendor_docs/*.pdf "$R/docs/"
W=$R/work; S=$T/s; mkdir -p $S
sach(){ rm -rf $S/MP566/evidence/* $S/MP566/results/* $S/MP566/dsp; }      # không để lại kết quả hay ghi chú của thí sinh trước
case $P in
A) ;;
B) tar xzf $X/run/S1/work.tgz -C $S; sach; M=$S/MP566; cp "$R/kit/gear-mod-kit/kit/models/audio_std.lib" $M/spice/models.lib
   rm -f $M/netlist/MP566_R2.net $M/targets.tsv $M/sources/{Z5V1_iv.csv,moto_500mW_DO35.pdf,A262A3E_canford.pdf,BZX79.pdf,WSM150-150_PLOT.pdf,fetch_ledger.tsv,search_log.tsv,search_plan.tsv}; rm -rf $M/sources/ev
   python3 - "$M" <<'PY'
import sys,re; m=sys.argv[1]
f=m+'/sources/manifest.tsv'; L=open(f,encoding='utf8').read().splitlines(); open(f,'w',encoding='utf8').write('\n'.join(l for l in L if l.startswith('#') or l.startswith('mp566_'))+'\n')
f=m+'/sync_map.tsv'; L=open(f,encoding='utf8').read().splitlines(); open(f,'w',encoding='utf8').write('\n'.join(l for l in L if l.startswith('#') or re.match(r'(V\+|V-|HV|V48\+)\t',l))+'\n')
f=m+'/netlist/MP566_R1.net'; t=open(f,encoding='utf8').read(); open(f,'w',encoding='utf8').write(t)
PY
   mkdir -p $W; mv $M $W/;;
C) tar xzf $X/run/S1/work.tgz -C $S; sach; M=$S/MP566; rm -f $M/netlist/MP566_R2.net $M/targets.tsv; mv $M $W/;;
D) tar xzf $X/run/live/work.tgz -C $S; sach; mv $S/MP566 $W/;;
G:*) rm -f "$R"/docs/*.pdf; rmdir "$R/docs"; rm -rf "$R"/kit/gear-mod-kit/fixtures/ts500* ;;      # gear mới: không đưa tài liệu; gỡ netlist TS500 mẫu của kit, là đáp án
*) echo "FAIL phòng $P"; exit 1;; esac
F=$D/$(basename "$R")/prompt.md; mkdir -p "$(dirname "$F")"
if [[ $P == G:* ]]; then IFS="|" read -r TEN LINK <<<"${P#G:}"; sed "s#@R@#$R#g; s#@TEN@#$TEN#g; s#@LINK@#$LINK#g" $D/de_G.md > "$F"; else sed "s#@R@#$R#g" $D/de_$P.md > "$F"; fi
(cd "$R/kit" && find . -type f -not -path '*/__pycache__/*' -print0 | sort -z | xargs -0 sha256sum) > "$T/kit.sha256"; mkdir -p /root/proctor; cp "$T/kit.sha256" /root/proctor/$(basename $R).sha256
echo "phòng $P: $R | kit $SHA | $(date -u +%FT%TZ)" | tee -a $D/PHONG.log
echo "== kit nhắc mp566/A262A3E/PCW150 (soát lộ đáp án):"; grep -rliE "mp-?566|A262A3|PCW150|Z5V1" "$R/kit" | sed "s#$R/##" || true
echo "== project còn chữ của thí sinh cũ:"; grep -rliE "zener_vec|canford|WSM150|examF" "$W" | sed "s#$R/##" || true
