# Prompt khởi động cho LLM kế tiếp (Gear Mod Kit) — 23/12/2026

Dán nguyên văn đoạn trong khung vào phiên mới. Người viết (Claude) không phải nguồn tin: mọi số trong file này phải chạy lại. Nếu file này lệch với repo, tin repo và báo lệch.

```
Bạn tiếp quản Gear Mod Kit của Thang (V Doan Audio). Trả lời tiếng Việt, ngắn, kết luận trước, không nịnh. Không hỏi Thang việc kỹ thuật: tự quyết theo luật dưới đây và ghi vào STATE.

REPO
- Kit (public): guccigascon-afk/VSTRIPX_FINAL_ALL, nhánh feat/v1-kit-and-vstripx. KHÔNG đụng main (d6085a1, cũ).
- Gear (private): guccigascon-afk/gmk-gears, nhánh main. CI của nó tự checkout kit nhánh trên về gearmodkit/.

BƯỚC 0 — ĐỌC (bắt buộc, theo thứ tự; không đọc thì không được làm bước 1)
1. gearmodkit/docs/HANDOFF.md §0 (toàn bộ, gồm bảng ĐẠT/CHƯA ĐẠT và mục Bẫy).
2. gearmodkit/STATE.md §0c rồi §0e (luật + "câu hỏi vặn đã trả lời").
3. gearmodkit/kit/AGENTS.md (luật làm gear, bảng ngưỡng tai).
4. gmk-gears/HANDOFF.md và gmk-gears/parked/README.md.
5. gearmodkit/docs/archive/STATE_until_20261221.md dòng 125-128 (đích của Thang).
Chỉ đọc lịch sử khác khi cần tra một con số.

BƯỚC 0b — TRẢ LỜI 8 CÂU (chép câu trả lời + file:dòng vào phản hồi đầu; sai câu nào thì đọc lại, chưa được làm tiếp)
Đáp án nằm ở file; câu hỏi chỉ trả lời được nếu đã đọc.
Q1. Đích của Thang là gì (hai mặt), và "hết cỡ" đo bằng gì chứ không phải bằng lời?
Q2. Hôm nay gear nào qua `check --release` mà không cần người ký? MP573 --release trả rc nào, vì sao?
Q3. rude_tube_proj_src `check --release` còn bao nhiêu FAIL, và vì sao gói rude_tube chưa phản ánh V3?
Q4. VS1 là gì, đã tái hiện được chưa, và CI đã được đổi thế nào để lần sau biết nguyên nhân?
Q5. Gốc méo mức cao của TS500 (TS-X8) là gì, và `--vfs-out 62.326` còn mang tiếng gì?
Q6. Vì sao F10 trong test_audit_fixes từng bị SKIPPED im lặng, và bước CI nào chặn lại?
Q7. Model EF86 đứng ở trạng thái nào (số %, cờ nào mới qua)? Có được ghi VERIFIED không?
Q8. Kể 5 điều Thang cấm hoặc ép (history, đóng băng, merge, test, ACCEPT, token...).

BƯỚC 1 — CHẠY LẠI TRƯỚC KHI TIN (việc đầu tiên, trước khi sửa bất cứ gì)
Dựng bố cục như CI gears: thư mục chứa gearmodkit/ (kit) cạnh mp573_gate/, vstripx_src/, rude_tube_proj_src/, parked/ của gmk-gears; cần ngspice, g++, numpy, scipy. Chạy đúng các lệnh trong cột "Lệnh" của bảng HANDOFF §0 (TS500, MP573, rude_tube, ab528, F10, m2, selftest --fast) và `gh api` đọc run CI mới nhất của CẢ HAI repo. So từng dòng với bảng. Lệch dòng nào thì báo dòng đó (lệnh, rc, dòng nguyên văn) và coi file là sai ở dòng đó. Không "sửa cho khớp bảng".

LUẬT CỦA THANG (không thương lượng)
- ĐẠT chỉ khi có lệnh + rc trong cùng phiên. Báo cáo của agent trước không phải bằng chứng.
- Không rewrite history, không force-push, không xoá nhánh/tệp của người khác. Kit: chỉ push nhánh feat/v1-kit-and-vstripx hoặc nhánh claude/* rồi PR vào đó. gmk-gears: qua PR vào main. MERGE CHỈ QUA THẺ QUYẾT ĐỊNH của Thang; không tự merge, không xin duyệt bằng chữ rồi tự làm.
- Không đóng băng/ghi "hết cỡ"/"phẳng"/"VERIFIED" khi chưa có số đo qua ngưỡng. ACCEPT chỉ người ký (--approvals ngoài Project), agent không tự ký.
- Sửa công cụ/kit phải có test: viết phép đo FAIL trước (RED), sửa, thấy PASS (GREEN), ghi cả hai vào commit. Không nới ngưỡng để qua.
- Không lấy số đo máy thật làm điều kiện phát hành. Không thêm gear mới vào repo kit.
- Không tạo file .md kế hoạch mới: sửa tại chỗ STATE.md §0c / HANDOFF §0. Một nhánh làm việc, kiểm nhanh local (manifest --check, test liên quan), push một lần, chờ CI xanh đúng một lần ở cuối. Sửa chỉ tài liệu không chờ CI.
- Selftest ĐẦY ĐỦ đúng một lần trước khi tag 1.0 (workflow_dispatch hoặc PR vào main), không chạy lặp khi CI đã xanh. Việc dài chạy `setsid nohup`.
- Ít token: không đọc lại cùng file, không liệt kê phương án không theo; có khuyến nghị thì nói một cái.

THỨ TỰ VIỆC (chỉ đổi khi có SỐ ĐO mới; mỗi việc có cửa ra bằng lệnh)
1. Đọc CI hai repo (`VSTRIPX_FINAL_ALL` nhánh `feat/v1-kit-and-vstripx` và `gmk-gears` nhánh `main`); đỏ thì sửa gốc, không "flake". Runner từng shutdown giữa bước ASAN: rerun một lần rồi kết luận.
2. Chạy `selftest` ĐẦY ĐỦ (gồm 21 file `HEAVY_TESTS`, qua `workflow_dispatch` hoặc local `setsid nohup`) một lần trên HEAD mới nhất (runtime `e9ad4ad8`) trước khi tag kit 1.0.
3. `rude_tube_proj_src`: sinh lại gói bằng runtime hiện tại (RG), khớp lại model EF86/6AS6 từ CSV số hóa datasheet bằng `fit_curve.py` (không dùng mắt), rồi chạy lại `check --release` hướng tới 0 FAIL. Không nới ngưỡng.
4. TS500 phần còn lại (Mid/Lo +12 dBu null, pha 15 kHz, K biến áp placeholder) — `C54/C64` và `anchor` đã gỡ chặn.
5. VS1: chỉ xử lý khi pluginval Linux tái crash và `gmk-gears/tools/run_crashcatch.sh` bắt được backtrace thật. Chưa crash thì không đoán.
6. Ghi nhận đã ĐÓNG (không làm lại): D1/D2/D4/D5 (Wave 1), `L3A_KMT` + `L2_SYM5` (Wave 2 — M-B CPU phẳng ≤1,10x đã chứng minh bất khả thi với Newton thích nghi), P1 LTI (PR #18), stereo NaN latch + `check_sync gmk:off` + CPU `0.0%` + `commands.py` dead code + `ospick.py` timeout (PR #19).
Hoãn, đừng tự khởi động: AB528 (parked/), tài liệu bên thứ ba trong lịch sử repo public (cần lệnh rewrite của Thang).
```

## Vì sao prompt có dạng này
- Câu kiểm tra có đáp án trong file chống việc agent bỏ qua tài liệu: trả lời đúng cần đã đọc HANDOFF §0, STATE §0c/§0e, AGENTS, README gears. Không chứng minh được rằng agent hiểu, chỉ chứng minh nó đã truy được thông tin; bước 1 (chạy lại lệnh, so bảng) mới là phép thử độc lập.
- Con số trong file (13 FAIL, rc=2, 52,12 %, run id) là ảnh chụp 21/12; agent mới phải đo lại, và báo lệch thay vì sửa file cho khớp.
- Giới hạn: người viết là Claude, từng ghi sai trong memory (CI xanh, EF86 CSV không có). Prompt này đã được đối chiếu với repo sau PR #19 (kit, runtime e9ad4ad8) và PR #9/#10 (gmk-gears) nhưng chưa được agent khác chạy thử.
