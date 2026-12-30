# đỏ/xanh N6: 1) zener đối đầu 2) node chỉ chạm công tắc hở 3) sources add bản vẽ nằm ngoài sources/
K=$1; G="python3 -I $K/gearmodkit/kit/tools/gmk.py"; S=/tmp/w/S1/MP566; [ -d $S ] || S=$(ls -d /tmp/w/S1/*/MP566 | head -1); W=$(mktemp -d); cp -r $S $W/P; cd $W/P
r(){ echo "\$ gmk.py $*"; timeout 300 $G "$@" 2>&1 | tail -${N:-5} | cut -c1-260; echo "rc=${PIPESTATUS[0]}"; }
echo "## kit $(git -C $K rev-parse --short HEAD)"
r spice thd /mnt/project-files/exam_mp566_final/cham_doc_lap/zener_doi_dau.net --models spice/models.lib --map sync_map.tsv --in IN --out OUT --levels 0,20 --f 1000
r audit-diff netlist/MP566_R1.net --models spice/models.lib --map sync_map.tsv --in INP,INN --out OUTP,OUTN --set RLY1=LO,SW2=MID,SW1=HI,RLY2=HI,SW3=HI,P1=0.5,P2=0.5 --levels -30,-20
mkdir -p $W/docs; cp sources/mp566-schematic-03.pdf $W/docs/ban_ve.pdf; r sources add --root . thu_sch $W/docs/ban_ve.pdf --drawing --page 1; ls sources | grep ban_ve || echo "(không chép vào project)"; grep thu_sch sources/manifest.tsv
echo "## phá: cùng tên khác nội dung; tên có dấu cách, tiếng Việt; node thật bị đứt phải vẫn FAIL"
echo x >> $W/docs/ban_ve.pdf; r sources add --root . thu_sch2 $W/docs/ban_ve.pdf --page 1
mkdir -p "$W/Thư mục (1)"; cp sources/BOM.csv "$W/Thư mục (1)/bảng kê 1.csv"; r sources add --root . thu_vn "$W/Thư mục (1)/bảng kê 1.csv" --page 1; ls sources | grep bảng
python3 - <<'PY'
import re
t=open('netlist/MP566_R1.net',encoding='utf8').read()
m=re.search(r'^(R22 .*)$',t,re.M); print('gốc:',m[1]); open('netlist/dut.net','w',encoding='utf8').write(t.replace(m[1],re.sub(r'(\b1=)\S+',r'\1DUT_NODE',m[1])))
PY
r audit-diff netlist/dut.net --models spice/models.lib --map sync_map.tsv --in INP,INN --out OUTP,OUTN --set RLY1=LO,SW2=MID,SW1=HI,RLY2=HI,SW3=HI,P1=0.5,P2=0.5 --levels -30,-20
