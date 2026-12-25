# TOOLS: việc nào dùng tool nào

Trước khi tự viết script hoặc đọc bằng mắt: chạy `gmk.py tools <từ khóa hoặc S0..S5>` (kho đầy đủ: `kit/tools.tsv`, ý nghĩa cột ở đầu file); bảng dưới là các tool kit dùng thường xuyên. Không có thì tìm trên mạng trước (GitHub, PyPI/npm, chợ skill/MCP của agent bạn đang dùng), chạy thử trên một file thật, rồi thêm một dòng vào `kit/tools.tsv` kèm số đo. "Không có tool" chỉ được nói khi kèm danh sách truy vấn đã chạy.

| Việc | Tool | Đã đo |
|---|---|---|
| Đồ thị trong PDF hoặc ảnh → CSV | **WebPlotDigitizer** (`WPD`, AGPL, chạy tách riêng, không chép vào kit hay plugin) | JJ E88CC trang 2, 23/12/2026, so với nét vector của chính PDF (2 đường, phần Ia > 1 mA): lệch trung vị 0,13 %, tối đa 1,34 %. Số đọc mắt cũ của cùng đồ thị (18 điểm): 9,1 % / 18,8 % |
| Chữ, bảng số trong PDF | `pdftotext -layout`, `pdfplumber` | dùng trong `gmk.py sources` |
| PDF có nét vector hay chỉ là ảnh quét | `pdf_curve.py list <pdf> --page N`; `pdfimages -list <pdf>`; WPD `vectors <pdf> --page N` (cần trình duyệt) | JJ E88CC: có nét vector; EF86 Philips, 6AS6 Tung-Sol: ảnh quét |
| Đường cong vẽ bằng nét vector trong PDF → CSV | **`tools/extra/pdf_curve.py`** (cần `pip install pdfplumber`, không cần trình duyệt), xem mục dưới | Motorola 500 mW DO-35 (6-101) hình 11, đường 5,1 V, 11 điểm so với script đọc riêng: lệch tối đa 0,024 %. PDF dựng từ công thức: tối đa 0,01 %. Nét tô kín (không có nét kẻ): OEP A262A3E issue 7 trang 2, 4 đồ thị ra 4 đường; đường đáp tuyến và đường tổn hao, đọc riêng từng hình, khớp nhau trong 0,010 dB (201 tần số) |
| CSV → `.MODEL` | `fit_curve.py`, kiểm bằng `gmk.py curve-check`; diode, zener (có `NBV`), BJT, JFET fit thẳng trên ngspice (cần cài ngspice). `--ia-min AMP` bỏ điểm nhỏ hơn bậc đọc của máy đo và in số điểm đã bỏ (bằng chứng có bỏ điểm kiểu này không cho VERIFIED); `--loss soft_l1` chỉ dùng khi có vài điểm số hóa hỏng | `test_fit_closed_loop.py`: card biết trước → ngspice → nhiễu 1,5 % → fit. Zener cần ít nhất 3 điểm ngược và vài điểm thuận |
| Đường cong đèn → card PENTODE/TRIODE | **VTSpicer** (`4109code/vtspicer`, MIT), model `koren`, chạy bằng Node, xem mục dưới; triode còn có `fit_curve.py triode`, đọc thẳng `.utd` | EF86 Philips, 210 điểm Ia: trung vị 3,29 %, tối đa 24,3 % (`curve-check`). Khớp đường cong chưa đủ: card đó cho gain tầng RC thấp 1,7 đến 7,0 dB so với bảng datasheet, nên phải so thêm bảng tầng khuếch đại bằng `gmk.py spice ac` |
| File đo đèn uTracer `.utd` → subckt SPICE | [`safe-tube-model-fit`](https://github.com/ivanshyu/safe-tube-model-fit) (MIT), chỉ để đối chiếu | Cùng 210 điểm EF86, công thức `derk`: trung vị 1,16 % (tốt hơn), tối đa 35,2 % (xấu hơn). Phương trình của nó không có trong runtime của kit, nên card không dùng được cho `dk` |
| Số đo đèn thật (`.utd`) | [`audio-projects/tube-models`](https://github.com/audio-projects/tube-models), thư mục `src/test-assets` | ECC81, ECC82, ECC83 (155 đến 186 hàng), PF86 nối triode (217 hàng). Repo không có file giấy phép: đừng chép vào kit. Không có E88CC, 6AS6, EF86 nối pentode |
| Hai lần đọc schematic có ra cùng một mạch không | **netgen** (`netgen-lvs`, GPL, chạy tách riêng), xem mục dưới | TS500 golden so với bản chép nhóm dây độc lập: 198 linh kiện, 153 net, `match uniquely`. Đổi R6 5k6 thành 56k, nối sai R7, đảo D3, bỏ C5: báo lệch 4/4 |
| Mô phỏng | `gmk.py spice` (ngspice), `gmk.py dk` | selftest |

## Tìm web và đọc trang: thang cho mọi agent

Mọi tool ở `kit/tools.tsv`. Làm từ trên xuống, dừng khi có số cần tìm.

1. **Tìm trang.** Agent có sẵn MCP thì dùng: Parallel Search, TinyFish, Firecrawl, Bright Data, Exa, Tavily, Brave, hoặc web search có sẵn của agent. Chưa có gì: SearXNG tự dựng, `ddgs` (chạy ở máy nhà; từ máy đám mây ra 0 kết quả), hoặc người mở Google.
2. **Đọc và lưu bằng chứng:** `gmk.py sources fetch <lớp> <url>`. Trang thường và PDF không cần cài gì. Trang chỉ hiện chữ sau khi chạy JavaScript: `pip install playwright && playwright install chromium`, rồi chạy lại đúng lệnh đó.
3. **Chưa đủ chữ:** đọc bằng Firecrawl, TinyFish, Bright Data (MCP), Jina Reader (`curl https://r.jina.ai/<url>`) hoặc Crawl4AI (tại máy). Lưu chữ ra file rồi `gmk.py sources attach`. TinyFish và trafilatura bỏ bớt bài trong forum: đếm số bài trước khi kết luận "không có".
4. **Trang từ chối** (403, kiểm tra bot, đòi đăng nhập, robots cấm): dừng với tool tự động. Không giải captcha, không đổi proxy, không gửi sang dịch vụ khác để vượt. Người mở bằng trình duyệt của mình, lưu chữ và ảnh, rồi `sources attach`; hoặc tìm nguồn khác.
5. **Video đo máy:** phụ đề bằng `yt-dlp --write-auto-subs --skip-download <url>` ở máy nhà. **Trang đã mất:** Wayback (`sources fetch` tự thử).

Trang nhiều số đo mà không nêu máy đo, mạch đo, ảnh chụp thì chưa phải bằng chứng: đối chiếu với nguồn thứ hai.

Đo 23/12/2026 từ một máy đám mây, số ký tự chữ đọc được:

| Trang | `sources fetch` (urllib) | Playwright | trafilatura | Crawl4AI |
|---|---|---|---|---|
| soundskulptor.com, topic 101 | 7439 | 7168 | 1564 | 21003 (markdown) |
| soundonsound.com, review MP573 | 8597 | 8777 | 4797 | 24996 (markdown) |
| onsemi MJE15032 (PDF) | 36314 byte | không mở PDF | không đọc PDF | chưa thử |
| groupdiy.com | 403 | 403 | 0 | không thử tiếp |
| diyaudio.com | trang kiểm tra bot, 71 | trang kiểm tra bot, 52 | 51 | không thử tiếp |
| skills.sh, trang tìm | 653 | 4691 | chưa thử | chưa thử |
| registry.modelcontextprotocol.io | 437 | 16058 | chưa thử | chưa thử |

## netgen: so hai lần đọc schematic

`sudo apt-get install netgen-lvs` (Windows: chạy trong WSL). Tên net của hai bản không cần giống nhau; tên chân phải giống (`B/C/E`, `A/K`, `1/2`…). R, C không phân cực: đảo chân không tính là lệch.
```
python3 -I kit/tools/extra/s1_check.py lvs netlist/X_R1.net sources/read2.net --save evidence/netgen.txt
```
ĐẠT chỉ khi có `Result: Circuits match uniquely.` và rc 0 (netgen tự nó trả 0 cả khi lệch, tool đọc kết quả thay cho rc). Lệch thì tool in chỗ lệch: soi lại đúng chỗ đó trên bản vẽ. Hai bản cùng đọc sai một chỗ thì netgen không thấy: vẫn phải `bom-diff` và `op-compare`. Máy không cài được: Gate `- netgen: NONE <lý do>`.

## pdf_curve.py: đường vẽ bằng nét vector trong PDF

Thử tool này trước WebPlotDigitizer. Đọc được cả đường vẽ bằng hình tô kín (Excel, driver in: mảnh tứ giác, thanh mảnh, hoặc một viền khép kín), `list` ghi `filled` cuối dòng. Ví dụ đường 5,1 V của hình VZ-IZ (trục I log), rồi nửa thuận của cùng card:
```
T="python3 -I kit/tools/extra/pdf_curve.py"
$T list d.pdf --page 5                      # số thứ tự các đường, vị trí lưới, chữ số nhãn trục; --box x0,y0,x1,y1 để lọc một đồ thị
$T list d.pdf --page 5 --line 7             # tọa độ các điểm của đường 7
$T read d.pdf --page 5 --line 7 --x 124.4=-1,496.6=-16,298.1=-8 --y 217.9=-1e-4,93.9=-1e-2,155.9=-1e-3 --ylog --src ID --out z.csv
$T read d.pdf --page 4 --line 356,23:5-8 --x 336.2=0.4,549.5=1.1,427.6=0.7 --y 650.3=1e-3,554.7=1e-1,602.4=1e-2 --ylog --y-in 1e-3,2e-2 --src ID --out z.csv --append
```
- Mốc trục = vị trí đường lưới, không phải tâm chữ số. Mốc thứ ba là mốc kiểm: lệch quá 0,3 % thì FAIL (sai mốc, hoặc quên `--xlog`/`--ylog`). Dòng nghịch: ghi giá trị trục âm.
- Đồ thị biến áp, đáp tuyến: `--xlog`, `--cols f_hz=x,fr_db=y`. Đường bị cắt khúc: đọc từng khúc, `--append`.
- Không đọc được: ảnh quét (`list` in `image` hoặc FAIL), nét đứt bằng hình tô kín → WebPlotDigitizer, mục dưới.
- `356,23:5-8` = đường giữa của đường 356 (min) và điểm 5 đến 8 của đường 23 (max).
- Đèn, transistor: mỗi đường một lệnh, `--cols vg_v=-2,va_v=x,ia_a=y`, từ đường thứ hai thêm `--append`.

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
`w/spec.json` (tọa độ px đọc trên `w/open.png`; mỗi đường một mục trong `datasets`, `near` = chỗ đường đó cắt hàng y = 911):
```
{"name": "e88", "images": ["open.png"],
 "axes": [{"name": "P", "type": "xy", "xLog": false, "yLog": false,
   "calibration": {"x1": [95.6, 991, 0], "x2": [1506.1, 992.7, 300], "y1": [95.6, 991, 0], "y2": [96.3, 56.7, 20]},
   "checks": [{"px": [801, 991.8], "x": 150}, {"px": [800, 524.4], "y": 10}]}],
 "datasets": [{"name": "Vg0", "axes": "P", "extract": {"algorithm": "curves", "color": "#000000", "distance": 120,
   "ignoreGrid": false, "box": [99, 60, 1503, 986], "params": {"near": [131, 911], "step": 10}}}]}
```
`near` x cho Vg 0 đến -10 V: 131, 241, 386, 532, 687, 821, 948, 1062, 1179, 1309, 1436. `ignoreGrid` phải là `false` vì lưới đã bị xóa.
Kết quả so với 375 điểm số hóa bằng script riêng (hai cách khớp nhau, chưa phải sự thật): phủ 357 điểm, Ia > 1 mA lệch trung vị 0,45 %, tối đa 3,5 %. Không xóa lưới: phủ 0 đến 2 điểm. Tool vẫn báo `check FAILED` ở 10 đường vì đoạn sát trục hoành (dưới khoảng 1 mA) bị thiếu: đừng dùng đoạn đó.

Dòng đầu CSV đưa vào kit: `# src=<id> page=<p> method=plot tool=WebPlotDigitizer`. PDF vector: `method=vector tool=...`. Bảng số in sẵn: `method=table`.
`fit_curve.py` và `gmk.py curve-check` từ chối `method=plot` không ghi `tool=`, hoặc ghi `tool=eye`.

## Fit card PENTODE bằng VTSpicer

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
Bốn skill số hóa khác, cùng ảnh JJ E88CC trang 2 (7 đường cùng màu trên lưới cùng màu), so với nét vector của PDF, phần Ia > 1 mA. Mỗi tool lấy cách chạy tốt nhất trong các cách đã thử:

| Tool | Số đường ra | Lệch trung vị | Lệch tối đa |
|---|---|---|---|
| **WebPlotDigitizer** `run`, `curves` | 7 | 0,18 % | 2,2 % |
| [`atomisticskills`](https://github.com/learningmatter-mit/atomisticskills) general-plot-digitizer, mỗi đường một khung | 6 | 1,27 % | 743 % |
| [`quantumbfs`](https://github.com/quantumbfs/claude-code-skills) digitize-plots | 1 | 1,17 % | 69 % |
| [`scientific-plot-digitizer`](https://github.com/huangjn58/scientific-plot-digitizer), mỗi đường một khung | 7 | 33,6 % | 743 % |
| [`thu-digitizer`](https://github.com/rimagination/thu-digitizer), `continuity` | 7 | 8,95 % | 695 % |

Sai lớn là do nhảy sang đường lưới: không tool nào trong bốn tool tách được đường cong cùng màu với lưới.

- `pdf-mcp` 3.10.0: từ chối cả E88CC JJ lẫn EF86 Philips ("no valid tick-series axes").
- `fl4p/datasheet-chart-digitizer`: chỉ có họ đồ thị MOSFET, không có giấy phép; chưa chạy.
- `easyeda/spice-model-skill` (Apache-2.0): dựng macromodel SPICE cho IC, không số hóa đồ thị; chưa chạy.
- `AutoLineDigitizer` (LineFormer): app desktop; chưa chạy.
