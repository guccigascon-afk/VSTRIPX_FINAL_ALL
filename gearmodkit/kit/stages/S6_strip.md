# S6 — Strip / Composite (nhiều gear trong một plugin) (`ROLE: Gate` + `ROLE: DSP`)
Rút ra từ V-STRIP X (phiên kiểm toán 2026-12-12). Strip không có netlist chung nên `gmk check` không phủ được; phần này là quy trình thay thế, mỗi bước có lệnh hoặc file.

## Vào
- Từng gear thành phần đã qua S0–S5 (MP573, LA502, MU524, TS500…). Strip = ghép + chọn kiến trúc, KHÔNG phải gear mới.

## Bước
1. **Ghi kiến trúc ghép trước khi code**: gear nào lái gear nào (V-STRIP X: opto LA502 do sidechain MU524 lái = thiết kế lai). Mỗi chỗ lai là một SAI LỆCH ĐÃ BIẾT so với hardware → ghi vào DECISIONS (ngày, ai quyết, đo được bao nhiêu). Ví dụ: GR theo tần số LA502 hardware 10/5,5/2,5 dB ở 1/10/20 kHz, strip phẳng 12,5 dB (`tests/gr_freq.py`).
2. **Bảng tham chiếu hardware cho từng gear, trước khi đo** (file `evidence/hw_refs_<ngày>.txt`): mỗi dòng = số + nguồn (URL, sha256 PDF, topic forum + ai nói) + loại (DESIGNER / builder / manual). Cấm số không nguồn. Chưa tìm thấy thì ghi "KHÔNG TÌM THẤY", không đoán.
3. **Mỗi số tham chiếu có một test đo trong strip**, script nằm trong `tests/` của strip, in số + số hardware cạnh nhau, ghi vào `evidence/`. Mỗi độ lệch PHẢI xếp theo bảng ngưỡng tai của `kit/AGENTS.md` (§Ngưỡng tai, `gmk.py ear`) trước: dưới ngưỡng tai = ghi và đóng, KHÔNG đuổi số; nghe ra = mới là việc. Ưu tiên của kit: nghe được → CPU → khớp số. Kết quả chỉ có 4 loại: KHỚP / LỆCH (ghi lượng + nghe ra hay không) / ĐÃ BIẾT (quyết định thiết kế) / KHÔNG KIỂM ĐƯỢC (nêu lý do). Không đổi DSP trong bước này.
4. **Cấu trúc gain**: ghi mỗi gear đang ở vị trí nào (MP573 MIC10 vs LINE30), gain mạch bao nhiêu, bù digital bao nhiêu, headroom trước clip tính theo dBu ở input. Khi đổi vị trí/config, chạy lại probe VÀ dò nguyên nhân bằng `gmk spice thd` so với `gmk dk thd` trước khi kết luận lỗi hay không (ví dụ r6: clip "sớm hơn r5" thực ra là cấu trúc gain, không phải lỗi mô hình).
5. **Probe phải có tiêu chí pass** (số ngưỡng ghi trong file). Probe không ngưỡng chỉ được ghi "đã chạy", cấm ghi PASS.
6. **Evidence theo bản (r-tag)**: mỗi file có hash cây nguồn + git + lệnh (`# cmd`). Nguồn đổi thì r cũ thành CŨ, chạy lại r mới; so r mới với r cũ bằng diff trước khi tin (sound_probe r6 khác r5 là phát hiện, không phải nhiễu).
7. **Chạy cả bộ**: ctest, same_files (bản sao mô hình byte-giống gear gốc), ASAN/UBSAN (liệt kê test KHÔNG chạy, ví dụ target chỉ có khi build plugin), pluginval strictness 10, bench CPU (nhiều lần, máy rảnh), alias/THD ở mức cao.
8. **Dữ liệu CHƯA có thì nói**: CPU so với mục tiêu tự đặt (không có chuẩn công khai), alias không có cổng, chưa build Windows/macOS, chưa ABX. Cấm "sẵn sàng phát hành" khi còn dòng này.

## Ra
- `evidence/hw_refs_*.txt` + một test cho mỗi dòng + bảng KHỚP/LỆCH/ĐÃ BIẾT/KHÔNG KIỂM ĐƯỢC trong DECISIONS của strip + r-tag evidence mới nhất.

## Cấm
- Không nói "1:1 hardware" ở chỗ có dòng LỆCH hoặc ĐÃ BIẾT. Không ghi PASS cho thứ không có ngưỡng. Không đổi DSP trong lúc đo.

## Việc còn thiếu trong kit (chưa làm, cần duyệt)
- `gmk sources harvest`: tải forum/PDF vào thư mục riêng, lưu sha256 + URL (hiện là script rời `harvest.py` ngoài repo, mất khi hết phiên).
- `gmk probe`: quét mức/tần số với ngưỡng đọc từ `targets.tsv`, thay cho `sound_probe.py` không ngưỡng của từng strip.
- Cổng cho strip (không netlist): kiểm bảng hw_refs + evidence r-tag + replay.
