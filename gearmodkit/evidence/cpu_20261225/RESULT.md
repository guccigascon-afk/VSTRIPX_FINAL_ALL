# CPU của bộ giải DK: đo dở, dừng 25/12 11:57 NZ theo lệnh Thang

Hai mạch: `rt` = rude_tube (đèn, 4x), `mp` = MP573 (2x). Tín hiệu: im lặng, 1 kHz -18 dBFS, 1 kHz +20 dBFS, 5 kHz +6 dBFS.
Số dưới: trung vị tỉ số từng cặp chạy xen kẽ so với `base`, thời gian trung bình (`ab_all.log`, `ab30_rt.log`, `ab30_mp.log`). Máy lúc đo có việc khác chạy, sai số vài %.
Luật giữ: nhẹ hơn ≥ 5 % ở CẢ hai mạch, không nặng hơn khi quá tải, null không xấu đi. **Chưa bản nào đạt đủ. Chưa đổi gì trong kit.**

| Bản thử | rt: im / -18 / +20 / 5k | mp: im / -18 / +20 / 5k | Null | Kết quả |
|---|---|---|---|---|
| `mask`: bật sẵn cờ `GMK_DEV_MASK` đã có trong runtime (chỉ biên dịch loại linh kiện mạch dùng) | -5,8 / -20,0 / -5,0 / -0,4 % | -3,3 / -6,5 / -3,1 / -7,6 % | NOT RUN (số vòng lặp y hệt base) | hứa hẹn nhất: không ô nào nặng hơn, nhưng 3 ô dưới 5 % |
| `g`: nhân khối Jacobian không vòng lặp trong (code đang nằm trên nhánh này) | -2,8 / -6,8 / -2,7 / +2,0 % | -1,2 / +2,2 / +1,9 / -2,3 % | giống từng bit, 24/24 (`null_blockjac.log`) | loại |
| `d1` (`dropped_d1.patch`) | -7,5 / -16,0 / -5,2 / -3,9 % | +1,4 / +1,1 / +2,3 / +0,3 % | NOT RUN riêng ở đây | loại: mp nặng hơn |
| `p1`, `p2`, `p3`: điểm đoán trước Newton | p2: -5,6 / -29,4 / -4,7 / +1,6 %; p1 ở 5k: +23,2 % | p2: +3,0 / +3,7 / +1,7 / -5,0 % | p2 xấu nhất -178,9 dB (rt, 1 kHz -18) | loại: quá tải nặng hơn |
| `tol6`, `tol5`: nới ngưỡng dừng Newton | tol5: +3,0 / -22,7 / -13,8 / -3,4 % | tol5: +5,2 / -2,7 / +3,3 / +6,2 % | rt: tol6 xấu nhất -160,1 dB, tol5 -140,4 dB (base -179,8) | loại |
| `avx` | -0,9 / +4,8 / -1,0 / +6,3 % | +26,2 / -1,6 / -1,5 / -7,8 % | NOT RUN | loại |
| `HWY_RESTRICT` (`dropped_restrict.patch`) | chưa có số thời gian ở hai mạch này | | | loại, xem patch |

Số lệnh máy của `mask` so với base (callgrind, không lệ thuộc máy bận, `callgrind_instructions.txt`): rt -3,9 / -4,5 / -4,3 / -4,1 %, mp -3,6 / -3,6 / -3,1 / -2,9 %. Tức là lợi thật khoảng 3 tới 4,5 %, dưới ngưỡng 5 %.

NOT RUN: minimax Exp/Tanh/Log với `llvm-mca`; nạp căn lề ở nhân ma trận; bản gộp `mask` + `g` (đã dựng, chưa đo); test của kit trên bản `g`, trừ test mới `test_dk_block_jac`: đỏ có log, xanh không có log.
Việc kế: `mask` riêng thì chưa đủ 5 %; đo gộp `mask` + `g` trên máy rảnh và kiểm null. Đạt thì cho `gmk dk` tự ghi cờ vào header sinh ra.
Script chạy trên `/tmp/n8`, cần header của rude_tube và MP573 (repo gears, không chép vào đây vì repo này công khai).
