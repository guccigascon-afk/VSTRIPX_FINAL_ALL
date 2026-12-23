# TOOLS: việc nào dùng tool nào

Trước khi tự viết script hoặc đọc bằng mắt: tìm việc ở bảng này. Không có trong bảng thì tìm trên mạng trước (GitHub, PyPI/npm, chợ skill/MCP của agent bạn đang dùng), chạy thử trên một file thật, rồi thêm một dòng vào đây kèm số đo. "Không có tool" chỉ được nói khi kèm danh sách truy vấn đã chạy.

| Việc | Tool | Đã đo |
|---|---|---|
| Đồ thị trong PDF hoặc ảnh → CSV | **WebPlotDigitizer** (`WPD`, AGPL, chạy tách riêng, không chép vào kit hay plugin) | JJ E88CC trang 2, 23/12/2026, so với nét vector của chính PDF (2 đường, phần Ia > 1 mA): lệch trung vị 0,13 %, tối đa 1,34 %. Số đọc mắt cũ của cùng đồ thị (18 điểm): 9,1 % / 18,8 % |
| Chữ, bảng số trong PDF | `pdftotext -layout`, `pdfplumber` | dùng trong `gmk.py sources` |
| PDF có nét vector hay chỉ là ảnh quét | `pdfimages -list <pdf>`; WPD `vectors <pdf> --page N` | JJ E88CC: có nét vector; EF86 Philips, 6AS6 Tung-Sol: ảnh quét |
| CSV → `.MODEL` | `fit_curve.py`, kiểm bằng `gmk.py curve-check` | selftest |
| Đường cong đèn → card TRIODE/PENTODE | `fit_curve.py triode\|pentode` (pentode cần cả hàng Ia lẫn Ig2) | EF86 Philips, 210 điểm Ia: trung vị 3,36 %, tối đa 26,4 %. Khớp đường cong chưa đủ: cùng card đó cho gain tầng RC thấp 1,4 đến 6,8 dB so với bảng datasheet, nên phải so thêm bảng tầng khuếch đại |
| File đo đèn uTracer `.utd` → subckt SPICE | [`safe-tube-model-fit`](https://github.com/ivanshyu/safe-tube-model-fit) (MIT), chỉ để đối chiếu | Cùng 210 điểm EF86, công thức `derk`: trung vị 1,16 % (tốt hơn), tối đa 35,2 % (xấu hơn). Phương trình của nó không có trong runtime của kit, nên card không dùng được cho `dk` |
| Số đo đèn thật (`.utd`) | [`audio-projects/tube-models`](https://github.com/audio-projects/tube-models), thư mục `src/test-assets` | ECC81, ECC82, ECC83 (155 đến 186 hàng), PF86 nối triode (217 hàng). Repo không có file giấy phép: đừng chép vào kit. Không có E88CC, 6AS6, EF86 nối pentode |
| SPICE → `.net` | `extra/import_cir.py` | selftest |
| Mô phỏng | `gmk.py spice` (ngspice), `gmk.py dk` | selftest |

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
