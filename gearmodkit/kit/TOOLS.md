# TOOLS: việc nào dùng tool nào

Trước khi tự viết script hoặc đọc bằng mắt: chạy `gmk.py tools <từ khóa hoặc S0..S5>` (kho đầy đủ: `kit/tools.tsv`, ý nghĩa cột ở đầu file); bảng dưới là các tool kit dùng thường xuyên. Không có thì tìm trên mạng trước (GitHub, PyPI/npm, chợ skill/MCP của agent bạn đang dùng), chạy thử trên một file thật, rồi thêm một dòng vào `kit/tools.tsv` kèm số đo. "Không có tool" chỉ được nói khi kèm danh sách truy vấn đã chạy.

| Việc | Tool | Đã đo |
|---|---|---|
| Đồ thị trong PDF hoặc ảnh → CSV | **WebPlotDigitizer** (`WPD`, AGPL, chạy tách riêng, không chép vào kit hay plugin) | JJ E88CC trang 2, 23/12/2026, so với nét vector của chính PDF (2 đường, phần Ia > 1 mA): lệch trung vị 0,13 %, tối đa 1,34 %. Số đọc mắt cũ của cùng đồ thị (18 điểm): 9,1 % / 18,8 % |
| Đồ thị quét, ảnh JPG/PNG → CSV, tự đọc số trên trục và tách đường | **`tools/extra/scan_curve.py`** (cần `tesseract`, `pdfimages`, scipy, Pillow) | PCC189 trang 1: 16 đường Ia-Va, 3 mốc khớp mỗi trục, 5 giây, không gõ pixel. Không chắc trục thì FAIL chứ không đoán; ảnh `.overlay.png` in lại số trục màu đỏ: đối chiếu với số in (chữ số cao dưới 12 điểm ảnh, hoặc không thấy rõ có dấu chấm hay không: từ chối, cần bản quét lớn hơn hoặc `--words`; đồ thị vẽ thử có mờ, nhiễu, JPEG: chữ 6–14 điểm 40 đúng, 110 từ chối, 0 sai; chữ 12–18 điểm 59 đúng, 51 từ chối, 0 sai). Bản quét nghiêng hoặc xô lệch: tự nắn thẳng hàng và cột. Giấy kẻ ô dày đen trắng: xóa lưới bằng phép mở hình thái, cần nét đậm hơn lưới (Sylvania 6BC8 trang 3: 9/9 đường; Philips PCC189 trang 5: 12/13; trục số phải gõ qua `--words` vì chữ nhỏ hoặc dính tên trục xoay dọc). Nét mảnh bằng lưới thì từ chối hoặc bỏ sót, có dòng WARN: đếm lại số đường trong overlay, thiếu thì dùng WPD |
| Đường cong → thẻ model cho gối khó | `fit_curve.py triode --sections 2` (đèn vari-mu) và `zener --sections 2` (đánh thủng mềm + gắt): hai thẻ thường mắc song song, kiểm bằng `curve-check lib A+B`, `fit_curve.py opto` (LED + LDR, bảng tắt/bật `--off --on`) | ECC189 (PCC189): một triode sai tối đa 137 %, hai triode 7,9 % từ 1,25 mA (610 điểm). Z5V1: 78 % còn 14 %. VTL5C3: đuôi nhả của đồ thị là dạng hyperbol, hai hằng số thời gian còn lệch khoảng 2 lần, tool in WARN |
| Chữ, bảng số trong PDF | `pdftotext -layout`, `pdfplumber` | dùng trong `gmk.py sources` |
| PDF có nét vector hay chỉ là ảnh quét | `pdf_curve.py list <pdf> --page N`; `pdfimages -list <pdf>`; WPD `vectors <pdf> --page N` (cần trình duyệt) | JJ E88CC: có nét vector; EF86 Philips, 6AS6 Tung-Sol: ảnh quét |
| Đường cong vẽ bằng nét vector trong PDF → CSV | **`tools/extra/pdf_curve.py`** (cần `pip install pdfplumber`, không cần trình duyệt), xem mục dưới | Motorola DO-35 (6-101) hình 11: lệch tối đa 0,024 %; nét tô kín OEP A262A3E: hai đường khớp trong 0,010 dB |
| Bản vẽ schematic bằng nét vector → netlist lần 2 | **`s1_check.py read2`**, xem mục netgen | Net đúng so với netlist đọc tay, chưa điền dòng nào: MP573 62/75, TS500 85/90, 1176 Rev D 64/70. TS500 điền 20 linh kiện: khớp hết, trừ chữ taper P1, P2 |
| CSV → `.MODEL` | `fit_curve.py`, kiểm bằng `gmk.py curve-check`; diode, zener (có `NBV`), BJT, JFET fit thẳng trên ngspice (cần cài ngspice). `--ia-min AMP` bỏ điểm nhỏ hơn bậc đọc của máy đo và in số điểm đã bỏ (bằng chứng có bỏ điểm kiểu này không cho VERIFIED); `--loss soft_l1` chỉ dùng khi có vài điểm số hóa hỏng | `test_fit_closed_loop.py`: card biết trước → ngspice → nhiễu 1,5 % → fit. Zener cần ít nhất 3 điểm ngược và vài điểm thuận |
| Đường cong đèn → card PENTODE/TRIODE | **VTSpicer (OPTION — dùng khi cần, không bắt buộc)** (`4109code/vtspicer`, MIT), model `koren`, chạy bằng Node, xem mục dưới; triode còn có `fit_curve.py triode`, đọc thẳng `.utd` | EF86 Philips, 210 điểm Ia: trung vị 3,29 %, tối đa 24,3 % (`curve-check`). Khớp đường cong chưa đủ: card đó cho gain tầng RC thấp 1,7 đến 7,0 dB so với bảng datasheet, nên phải so thêm bảng tầng khuếch đại bằng `gmk.py spice ac` |
| Số đo đèn `.utd` (uTracer) | `tube-models`, để đối chiếu `safe-tube-model-fit`: link ở `kit/tools.tsv` | tube-models: ECC81, ECC82, ECC83, PF86 nối triode; không giấy phép, đừng chép vào kit. Card `derk` (EF86: trung vị 1,16 %, tối đa 35,2 %) không chạy được trong `dk` |
| Hai lần đọc schematic có ra cùng một mạch không | **netgen** (`netgen-lvs`, GPL, chạy tách riêng), xem mục dưới | TS500 golden so với bản chép nhóm dây độc lập: 198 linh kiện, 153 net, `match uniquely`. Đổi R6 5k6 thành 56k, nối sai R7, đảo D3, bỏ C5: báo lệch 4/4 |

## Tìm web và đọc trang: thang cho mọi agent

Mọi tool ở `kit/tools.tsv`. Làm từ trên xuống, dừng khi có số cần tìm.

1. **Tìm trang.** Agent có sẵn MCP thì dùng: Parallel Search, TinyFish, Firecrawl, Bright Data, Exa, Tavily, Brave, hoặc web search có sẵn của agent. Chưa có gì: SearXNG tự dựng, `ddgs` (chạy ở máy nhà; từ máy đám mây ra 0 kết quả), hoặc người mở Google.
2. **Đọc và lưu bằng chứng:** `gmk.py sources fetch <lớp> <url>`. Trang thường và PDF không cần cài gì. Trang chỉ hiện chữ sau khi chạy JavaScript: `pip install playwright && playwright install chromium`, rồi chạy lại đúng lệnh đó.
3. **Chưa đủ chữ:** đọc bằng Firecrawl, TinyFish, Bright Data (MCP), Jina Reader (`curl https://r.jina.ai/<url>`) hoặc Crawl4AI (tại máy). Lưu chữ ra file rồi `gmk.py sources attach`. TinyFish và trafilatura bỏ bớt bài trong forum: đếm số bài trước khi kết luận "không có".
4. **Trang từ chối** (403, kiểm tra bot, đòi đăng nhập, robots cấm): dừng với tool tự động. Không giải captcha, không đổi proxy, không gửi sang dịch vụ khác để vượt. Người mở bằng trình duyệt của mình, lưu chữ và ảnh, rồi `sources attach`; hoặc tìm nguồn khác.
5. **Video đo máy:** phụ đề bằng `yt-dlp --write-auto-subs --skip-download <url>` ở máy nhà. **Trang đã mất:** Wayback (`sources fetch` tự thử).

Trang nhiều số đo mà không nêu máy đo, mạch đo, ảnh chụp thì chưa phải bằng chứng: đối chiếu với nguồn thứ hai.

Đo 23/12/2026 từ máy đám mây: `sources fetch` đọc đủ soundskulptor.com, soundonsound.com và PDF onsemi; groupdiy.com trả 403, diyaudio.com chặn bot.

## netgen: so hai lần đọc schematic

`sudo apt-get install netgen-lvs` (Windows: chạy trong WSL). Tên net của hai bản không cần giống nhau; tên chân phải giống (`B/C/E`, `A/K`, `1/2`…). R, C không phân cực: đảo chân không tính là lệch.
```
python3 -I kit/tools/extra/s1_check.py lvs netlist/X_R1.net sources/read2.net --save evidence/netgen.txt
```
Bản đọc lần 2 lấy từ nét vector của chính bản vẽ:
```
python3 -I kit/tools/extra/s1_check.py read2 banve.pdf --bom sources/BOM.csv --ignore-file sources/scope.tsv -o sources/read2.net
```
Chỗ không đọc được là dòng `EYE` (rc 1): nhìn bản vẽ, điền dòng nháp trong `read2.net.eye`, chạy lại với `--eye <bản chép>`; không mở netlist lần 1 khi điền. Bản quét: đọc mắt.

ĐẠT chỉ khi có `Result: Circuits match uniquely.` và rc 0 (netgen tự nó trả 0 cả khi lệch, tool đọc kết quả thay cho rc). Lệch thì tool in chỗ lệch: soi lại đúng chỗ đó trên bản vẽ. Hai bản cùng đọc sai một chỗ thì netgen không thấy: vẫn phải `bom-diff` và `op-compare`. Máy không cài được: Gate `- netgen: NONE <lý do>`.

## pdf_curve.py: đường vẽ bằng nét vector trong PDF

Thử tool này trước WebPlotDigitizer. Cách gọi và ví dụ: `python3 -I kit/tools/extra/pdf_curve.py` không tham số. Hình tô kín (Excel, driver in) cũng đọc được.
- Mốc trục = vị trí đường lưới, không phải tâm chữ số; mốc thứ ba là mốc kiểm. Dòng nghịch: ghi giá trị trục âm.
- Đồ thị biến áp, đáp tuyến: `--xlog`, `--cols f_hz=x,fr_db=y`. Đèn, transistor: mỗi đường một lệnh, `--cols vg_v=-2,va_v=x,ia_a=y`, từ đường thứ hai thêm `--append`.
- Ảnh quét: `scan_curve.py` trước; nó từ chối, hoặc nét đứt bằng hình tô kín → WebPlotDigitizer, mục dưới.

## WebPlotDigitizer

Cần Node.js. Cài một lần (đặt chỗ khác thì khai biến `WPD_DIR`):
```
git clone https://github.com/automeris-io/WebPlotDigitizer.git ~/WebPlotDigitizer
cd ~/WebPlotDigitizer && npm install && npx playwright install chromium
```
Chạy trong thư mục đó. Agent nào cũng chạy được vì đây là lệnh thường; hướng dẫn đầy đủ cho agent: `.agents/skills/digitize/SKILL.md` của WPD.
```
T="node scripts/digitize/cli.js"
$T vectors data.pdf --page 2                                  # PDF vector: in khung, trục, sai số trục
$T prepare data.pdf --out w --pages 2 --scale 3               # trang → w/images/*.png
$T crop w/images/data_p2.png --box x0,y0,x1,y1 --out w/f.png  # cắt đúng một đồ thị
$T draft w/f.png                                              # tìm trục, in lệnh kế tiếp để ghi spec.json
$T run w/spec.json --out w --quiet --export csv --overwrite   # CSV + ảnh overlay để soi
```
- Mọi đường cùng màu trên lưới: `"algorithm": "curves"`, `"ignoreGrid": true`, `near` = một điểm trên đường đó.
- Ảnh quét nghiêng: `draft --clean`. Ảnh quét lưới dày: xem mục dưới.
- Mở overlay soi trước khi dùng số. Điểm trục kiểm phải lệch < 0,3 %.

### Ảnh quét lưới dày, trang nằm ngang
Đã chạy với `E88CC_Philips.pdf` trang 28 (trang C). `draft` đọc sai nhãn trục, nên xóa lưới trước rồi tự khai trục:
```
$T prepare data.pdf --out w --pages 28 --scale 4.1667
python3 -I open.py w/images/data_p28.png w/open.png 180 100 1800 1190
$T run w/spec.json --out w/out --quiet --export csv --overwrite
```
`open.py`: xoay, cắt, rồi xóa nét mảnh 2 đến 3 px (lưới), giữ nét dày (đường cong). Số `5` phải lớn hơn bề dày lưới và nhỏ hơn bề dày đường cong.
```
import sys
from PIL import Image, ImageFilter
src, dst, *box = sys.argv[1:]
im = Image.open(src).convert('L').transpose(Image.ROTATE_270).crop(tuple(map(int, box)))
im = im.point(lambda p: 0 if p < 128 else 255)
im.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)).save(dst)
```
`w/spec.json` theo mẫu trong `SKILL.md` của WPD: tự khai bốn điểm trục và hai điểm `checks` (px đọc trên `w/open.png`), mỗi đường một mục `datasets` với `"algorithm": "curves"`, `"ignoreGrid": false` (lưới đã xóa), `near` = chỗ đường đó cắt một hàng ngang chung, `step` 10.
So với 375 điểm số hóa bằng script riêng: phủ 357 điểm, Ia > 1 mA lệch trung vị 0,45 %, tối đa 3,5 %; không xóa lưới: phủ 0 đến 2 điểm. Đoạn dưới khoảng 1 mA bị thiếu (`check FAILED` ở 10 đường): đừng dùng đoạn đó.

Dòng đầu CSV đưa vào kit: `# src=<id> page=<p> method=plot tool=WebPlotDigitizer`. PDF vector: `method=vector tool=...`. Bảng số in sẵn: `method=table`.
`fit_curve.py` và `gmk.py curve-check` từ chối `method=plot` không ghi `tool=`, hoặc ghi `tool=eye`.

## Fit card PENTODE bằng VTSpicer (OPTION — dùng khi cần, không bắt buộc)

Phương trình `koren` của VTSpicer là đúng phương trình PENTODE của kit khi `VCT=0`, `KVC=0`; chỉ khác hệ số: **`KG1` của kit = `KG1` của VTSpicer / 2**. Tool không có lệnh dòng lệnh, gọi thẳng thư viện của nó (đơn vị ampe):
```
git clone https://github.com/4109code/vtspicer.git ~/vtspicer
node fit.mjs ~/vtspicer data.csv
```
`fit.mjs`, với CSV có cột `quantity,vg2_v,vg1_v,vg3_v,va_v,current_ma`, chỉ hàng Vg3 = 0, đủ cả Ia và Ig2:
```
import fs from 'node:fs';
const [dir, csv] = process.argv.slice(2);
const { fitToTargets, getModel } = await import(fs.realpathSync(dir) + '/lib/tube.js');
const rows = fs.readFileSync(csv, 'utf8').split(/\r?\n/).map(l => l.split(','));
const pts = (q, kind) => rows.filter(r => r[0] === q).map(r => ({ Eg: +r[2], Eg2: +r[1], Ep: +r[4], ip: r[5] / 1000, kind, w: 1 / r[5] }));
let p = { ...getModel('koren').defaults.pentode, VCT: 0, KVC: 0 };
for (let k = 0; k < 10; k++) p = fitToTargets('koren', 'pentode', p, pts('Ia', 'plate'), { iterations: 300, keys: ['MU', 'EX', 'KG1', 'KP', 'KVB'] });
for (let k = 0; k < 5; k++) p = fitToTargets('koren', 'pentode', p, pts('Ig2', 'screen'), { iterations: 300, keys: ['KG2'] });
const f = x => x.toPrecision(6);
console.log(`.MODEL NAME PENTODE (MU=${f(p.MU)} EX=${f(p.EX)} KG1=${f(p.KG1 / 2)} KG2=${f(p.KG2)} KP=${f(p.KP)} KVB=${f(p.KVB)})`);
```
`w: 1 / r[5]` = sai số tương đối (bỏ đi thì tối đa 41,7 %). Card in ra vẫn là UNVERIFIED cho tới khi `curve-check` và datasheet xác nhận.

## Đã thử hoặc đã xem, không dùng
Bốn skill số hóa khác và `pdf-mcp`, cùng ảnh JJ E88CC trang 2: số đo ở `kit/tools.tsv` (`gmk.py tools NO`), sai tối đa 69 % đến 743 % vì nhảy sang đường lưới cùng màu; WebPlotDigitizer 2,2 %.

Chưa chạy: `fl4p/datasheet-chart-digitizer` (chỉ MOSFET, không giấy phép), `easyeda/spice-model-skill` (macromodel cho IC), `AutoLineDigitizer` (app desktop).

## S5 Soul-Gap (chỉ dùng để bác bỏ — falsify-only)

Các bộ thu/mô hình ngoài chỉ dùng để **bác bỏ** (so sánh đáp tuyến, hành vi nén, hài/aliasing với bản vật lý DK/SPICE), **CẤM** fit hộp đen hoặc nhúng trọng số neural vào DSP sản phẩm:

- **SignalTrain LA-2A v1.1** (dữ liệu thu phần cứng quang-đèn): kiểm chéo thời gian attack/release và độ méo ở các mức nén.
- **Aalto Tape** (dữ liệu đo băng từ): kiểm chéo tổn hao cao tần, nén bão hòa từ và head-bump.
- **TONE3000** chạy qua **NeuralAmpModelerCore** (MIT, out-of-process): dựng tham chiếu A/B để soi sai biệt linh hồn (soul-gap) ở S5, tuyệt đối không dùng làm tầng xử lý trong plugin.

### External Arsenal (100% out-of-process, kiểm bằng `gmk.py doctor --arsenal`)

- **WebPlotDigitizer** (AGPLv3, `(oop)`): `gmk.py digitize <vectors|prepare|crop|draft|run>` gọi `node scripts/digitize/cli.js` + kiểm `overlay.png`.
- **VTSpicer (OPTION — dùng khi cần, không bắt buộc)** (MIT, Node.js): fit `koren` cho đèn 5 cực (`KG1` của kit = `KG1` VTSpicer / 2).
- **dawdreamer** (GPLv3, `(oop)`): render VST3 tự động bằng Python cho kiểm thử ngoài tiến trình.
- **netgen-lvs** (GPL, `(oop)`), **hph** (GPLv3, `(oop)`): LVS netlist và kiểm cấp phát bộ nhớ audio thread.
