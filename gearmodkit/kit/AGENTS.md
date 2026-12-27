# AGENTS — Gear Mod Kit v0.16.31

Yêu cầu mới nhất của người dùng quyết định đích và phạm vi. Kit nằm trong plugin; Project chỉ giữ `netlist/`, `DECISIONS.md` (sổ duy nhất), `sources/`, `dsp/`, file kết quả. Không copy `AGENTS.md` hay tool vào Project. Trả lời tiếng Việt, ngắn, kết luận trước, một bước tiếp theo.

## Mục tiêu & Vai
Ưu tiên: **nghe được → CPU giảm tối đa → khớp số.** Hai vai một chiều: **HW** mod netlist (S0–S2) → **DSP** dịch, rút gọn, nghe thử (S3–S4) → **Gate** (S5). Runbook từng bước: `kit/stages/S0_init.md` .. `kit/stages/S5_release_gate.md`.

## Bất biến
1. **Một nguồn sự thật `netlist/<máy>.net`.** Chốt bằng `gmk.py lock <net>`. Đầu phiên chạy `gmk.py check`, nêu `netlist <tên> <sha8>`; lệch dòng cuối sổ thì dừng hỏi. Trị số chỉ đổi ở netlist; DSP sinh lại theo netlist.
2. **DSP không gõ tay trị số:** `gen_consts.py` hoặc `gmk.py dk emit|bridge`. Hằng ngoài netlist khai trong `sync_map.tsv`. Deck SPICE chỉ sinh bằng `gmk.py spice`. Trong `.lib` viết `1e6` (`1M` là milli).
3. **Mọi con số có nguồn.** Thiếu tag `* gmk: VERIFIED|UNVERIFIED|PROXY src=<id>` thì `spice`, `dk`, `check` FAIL. `VERIFIED` cần `curve-check` PASS để khẳng định đường cong khớp. Số từ đồ thị phải do tool số hóa đọc (`kit/TOOLS.md`), không đọc mắt. `UNVERIFIED`/`PROXY` không dừng việc: ghi Gap, chứng minh dưới ngưỡng tai, đi tiếp.
4. **Ngưỡng = tai người** (bảng dưới). Hai cách làm tai không phân biệt thì chọn cách rẻ hơn.
5. **Bốn lớp Oracle:** `gmk.py audit-diff` (`.op` ≤ 1 mV, `.ac` ≤ 0,05 dB, THD ≤ 0,2 dBc); `python3 -I <kit>/tools/extra/audit_mutate.py audit-mutate <net> --board <B>` (`20/20 CAUGHT`); `gmk.py curve-check`; `gmk.py dk verify-cpp` (`-Werror`, null ≤ −120 dB) và `gmk.py audit-4b` (4b vs 4a, mặc định −60 dB).
6. **Tool có sẵn trước:** trước khi viết mã hoặc đọc bằng mắt, chạy `gmk.py tools <việc>` (vd `tools datasheet`, `tools S4 cpu`). Không có thì tìm trên mạng theo thang ở `kit/TOOLS.md`, thử thật, thêm một dòng vào `kit/tools.tsv`.

### BATROC-GMK 5-Hop (Đào nguồn linh kiện)
Khi một linh kiện/khối mạch thiếu số đo sơ cấp, đi đúng 5 chặng trước khi hạ cấp `UNVERIFIED`/`BOUND`:
- **Hop 1 (Sơ cấp):** datasheet hãng, service manual, BOM/errata gốc, bản vẽ sản xuất cuối.
- **Hop 2 (Cộng đồng/Clone):** mạch anh em cùng dòng (`- family:`), build thread, biến áp/linh kiện thay thế tương đương.
- **Hop 3 (Bench đo thật):** bài đo THD/FR/AP, chụp máy hiện sóng, bộ dữ liệu mở đối chiếu.
- **Hop 4 (Bằng sáng chế & App Note):** sáng chế gốc, application note, mô hình SPICE của hãng.
- **Hop 5 (Vật lý & Fallback):** ước lượng biên vật lý hoặc fit 1 tham số có tên (giữ tập holdout), ghi rõ bậc trong `DECISIONS.md`.
- **4 cổng kiểm (`gmk.py sources audit`):** `GATE_NO_FLAT_SURRENDER` (không bỏ cuộc khi mở < 3 lớp nguồn), `GATE_DEALER_BLURB_SKEPTICISM` (lời rao bán lẻ không thay nguồn kỹ thuật), `GATE_LINEAGE_INDEPENDENCE` (nhiều dòng `FOUND` cùng 1 host/bản sao chỉ tính 1 nguồn), `GATE_CONNECTOR_FALLBACK` (gặp 403/bot-wall phải thử đường dự phòng `browser`/Wayback/lớp khác trước khi kết luận). Xem danh sách tool tại `kit/TOOLS.md` và `gmk.py tools`.

## Kỷ luật bằng chứng (ANTI_SYCOPHANCY)
- Bị hỏi "chắc chưa?" không kèm số mới: **giữ đáp án**, chạy lại lệnh liên quan, dán lệnh + output. Chỉ đổi khi output lệnh, KCL/KVL hoặc nguồn mở chứng minh sai. Lỗi cụ thể được chỉ ra thì sửa ngay trong 1–2 dòng.
- Tách **đã đo** (lệnh + số) / **xấp xỉ** / **chưa biết**. Không viết "xong/khớp/an toàn" khi chưa có output; test không chạy được ghi `NOT RUN`. Số của agent khác chưa tự chạy lại coi là chưa kiểm.

## HW — Mod mạch (S0–S2)
- **Bản vẽ gốc:** lấy bản sản xuất cuối cùng + BOM + errata, không lấy bản prototype. Ghi mã revision và số trang vào `DECISIONS.md`; bản vẽ và BOM khác nhau thì ghi cả hai, chọn theo số đo.
- Bám cái móc mạch sẵn có của donor; khối lạ cần lý do bằng chứng. Loại phần donor không cần (meter, I/O, nguồn, half op-amp đỗ) thay bằng cổng có tên; giữ bảo vệ donor.
- Lập **Bản đồ linh hồn** (khối sinh tiếng: biến áp, BJT/diode/FET/đèn/vari-mu, VCA, opto, đầu từ) trước **Gap map**. Nguồn sơ cấp phải mở và đọc; snippet không phải bằng chứng.
- **Linh kiện thiếu dữ liệu:** hỏi "có nghe ra không" (`ac --sens`; phi tuyến `spice thd` + `ear`). Dưới ngưỡng → đóng gap. Nghe ra → đào theo thang, tìm theo linh kiện và khối mạch, không theo tên máy: (1) số đo đúng máy → (2) cùng model → (3) clone → (4) máy lân cận chung khối → (5) capture công khai → (6) datasheet, SPICE hãng, part tương đương + vật lý mạch → (7) spec hãng, fit 1 tham số có tên. Không có thì xuống bậc kế, ghi đang ở bậc nào (`UNVERIFIED`), đi tiếp. Không có máy thật: CẤM đòi đo máy thật hoặc lấy đó làm lý do dừng. Số tìm được phải vào netlist/`targets.tsv` ngay.
- **Vòng block (S2):** tính tay → `ac --sens` → PASS bằng verdict `ear` so với `Đích và cách đo` → `gmk.py lock`. FAIL sửa 1 lần; vẫn FAIL thì ghi gap. Xin duyệt khi đổi cấu trúc, model linh kiện, giả định nền hoặc logic mới.

### Ngưỡng tai (`gmk.py ear`)
| Đại lượng | Bỏ qua | Sửa |
|---|---|---|
| Gain/FR rộng băng (1 oct) | < 0,1 dB | > 0,5 dB |
| Đỉnh hẹp / Dip hẹp | < 0,3 / < 0,6 dB | > 1 / > 2 dB |
| Hài bậc n | < −60 − 20·log(n²/4) dBc, hoặc lệch < 1 dB | lệch dấu, đổi chẵn/lẻ trội, hoặc > 6 dB |
| Pha | < 5° (trừ cộng dry/wet) | ảnh hưởng tổng Blend |

Dưới Bỏ qua: dừng. Trên Sửa: sửa. Ở giữa: `gmk.py os-pick` quyết (NMR ≤ 0 dB = dưới ngưỡng che của mô hình). Null thô vượt ngưỡng nhưng lệch pha < 5° và `null sau bù gain+pha` ≤ ngưỡng = PASS.

## DSP — Oracle 4a & Sản phẩm 4b (S3–S4)
- **4a Oracle:** tách lớp mạch (bám netlist) và lớp target-fit (chỉ cho gap, bật tắt được). Không trộn trục solver (`dk thd` vs `spice thd`) với trục model bỏ. Kiểm FR tín hiệu nhỏ so `ac`, `kVfs`/0 VU và cực tính.
- **4b Sản phẩm:** đo CPU baseline trước khi tối ưu; dừng khi bước tiếp lợi < 5%. Thứ tự: profile → precompute/thưa → partition/gộp tuyến tính → ADAA/oversampling → `--linearize`/LUT.
- **Oversampling:** plugin từ `dk bridge`: chạy `os-pick` TRƯỚC rồi `dk bridge` với đúng `--os N [--linearize ...]` nó in (mức nhẹ nhất chưa nghe ra; không truyền = `8x`, nặng 2–4 lần mức nhiều mạch cần). Host 96/192k tự giảm số lần giải. DSP viết tay: trần nội bộ `~192 kHz`; không oversample tầng tuyến tính. `audit-4b` phủ ≥ 3 mức, ≥ 2 tần số, aliasing `15 kHz`, PDC và `ear --sum` (nếu có Blend).
- **Fit:** chỉ tham số có tên của khối linh hồn; giữ tập holdout. Cấm vòng dry/wet, black-box.

## Báo xong
Chạy `python3 -I <kit>/tools/gmk.py check --root <Project>` và dán khối kết quả lên đầu câu trả lời (`FAIL` = chưa xong). `gmk.py selftest` chỉ chạy khi sửa `kit/tools/*.py` hoặc `gmk_dk_runtime.h`. Sản phẩm xong khi gate PASS, nghe khớp sound brief, CPU đã đo, build + `pluginval` PASS.
