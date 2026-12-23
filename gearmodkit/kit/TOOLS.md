# TOOLS: việc nào dùng tool nào

Trước khi tự viết script hoặc đọc bằng mắt: tìm việc ở bảng này. Không có trong bảng thì tìm trên mạng trước (GitHub, PyPI/npm, chợ skill/MCP của agent bạn đang dùng), chạy thử trên một file thật, rồi thêm một dòng vào đây kèm số đo. "Không có tool" chỉ được nói khi kèm danh sách truy vấn đã chạy.

| Việc | Tool | Đã đo |
|---|---|---|
| Đồ thị trong PDF hoặc ảnh → CSV | **WebPlotDigitizer** (`WPD`, AGPL, chạy tách riêng, không chép vào kit hay plugin) | JJ E88CC trang 2, 23/12/2026, so với nét vector của chính PDF (2 đường, phần Ia > 1 mA): lệch trung vị 0,13 %, tối đa 1,34 %. Số đọc mắt cũ của cùng đồ thị (18 điểm): 9,1 % / 18,8 % |
| Chữ, bảng số trong PDF | `pdftotext -layout`, `pdfplumber` | dùng trong `gmk.py sources` |
| PDF có nét vector hay chỉ là ảnh quét | `pdfimages -list <pdf>`; WPD `vectors <pdf> --page N` | JJ E88CC: có nét vector; EF86 Philips, 6AS6 Tung-Sol: ảnh quét |
| CSV → `.MODEL` | `fit_curve.py`, kiểm bằng `gmk.py curve-check` | selftest |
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
- Ảnh quét nghiêng: `draft --clean`. Lưới dày (E88CC Philips trang C, 40 × 60 ô): `draft` chưa xong sau 60 giây; cắt nhỏ hoặc tự khai trục trong spec.
- Mở overlay soi trước khi dùng số. Điểm trục kiểm phải lệch < 0,3 %.

Dòng đầu CSV đưa vào kit: `# src=<id> page=<p> method=plot tool=WebPlotDigitizer`. PDF vector: `method=vector tool=...`. Bảng số in sẵn: `method=table`.
`fit_curve.py` và `gmk.py curve-check` từ chối `method=plot` không ghi `tool=`, hoặc ghi `tool=eye`.

## Đã thử hoặc đã xem, không dùng
- `pdf-mcp` 3.10.0: từ chối cả E88CC JJ lẫn EF86 Philips ("no valid tick-series axes").
- `fl4p/datasheet-chart-digitizer`: chỉ có họ đồ thị MOSFET, không có giấy phép; chưa chạy.
- `easyeda/spice-model-skill` (Apache-2.0): dựng macromodel SPICE cho IC, không số hóa đồ thị; chưa chạy.
- `AutoLineDigitizer` (LineFormer): app desktop; chưa chạy.
