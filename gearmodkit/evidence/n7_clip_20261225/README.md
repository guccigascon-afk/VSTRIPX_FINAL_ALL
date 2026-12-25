# Alias và hỗn loạn khi clip nặng (N7, rung 15 kHz). 26/12/2026: ĐẠT 5/5 ca, đã vào kit, mặc định TẮT

Kit: `gmkdk::InnerSteps` (`templates/dk_rt/04b_inner_steps.h`), test `kit/tests/test_inner_steps.py`. Kết quả ở mục "Hướng 3"; các mục trước đó là lịch sử 25/12 và chưa sửa kit. Đích: NMR <= 0 dB ở 2x hoặc 4x, null với đầu vào lệch 1e-9 <= -120 dB, trên cả 5 ca (`chaos`, `opclip`, `diode` là mạch tổng hợp; `mp573`, `mp573p1` = MP573 với P1 = 0,5 và 1). Mức 0 dBFS. Bốn số NMR theo thứ tự: 3 tông | sawtooth | cymbal | nốt cao 3,1 kHz. "4x" = 192 kHz.

## Gốc lỗi (đã đo, `split_p1.log`, rc=0)
MP573 P1=1, nốt cao: 4x thường +23,0 dB; lời giải 64x lấy một điểm mỗi mẫu 4x vẫn +26,5 dB; cùng lời giải đó lấy trung bình trên mẫu: -20,1 dB (kernel hộp, 4x), -23,6 dB (kernel tam giác, 2x). Vậy chỉ đổi bộ tích phân (theta, TR-BDF2...) không thể đủ: phải tính diễn biến bên trong mẫu VÀ lấy trung bình. Runtime thường 16x thì đạt cả 4 tín hiệu nhưng nặng CPU.

## Nền đỏ (`lab/red_plain.log`, rc=1)
4x thường: chaos -12,0/-16,5/+14,8/+9,4; opclip -14,4/-14,3/+2,7/+18,2; diode -23,5/-23,7/-10,2/+3,2; mp573p1 -11,2/-14,0/+14,5/+23,0, null -8 dB; mp573 đạt ở 4x.

## Hướng 1: chia nhỏ bước rồi lấy trung bình (`substep/`) — hứa hẹn nhất
- **Luôn chia 4 ở 4x** (`sub1.cpp -DTOL=-1`, `sub1.log`, rc=0): chaos, opclip, diode đều PASS, NMR xấu nhất -12,2 dB, null <= -179 dB. CPU mono lúc yên 58,0 / 12,6 / 10,1 %.
- **Chỉ chia khi clip** (`sub1.log`, lần chạy 2, rc=1): opclip PASS, chaos PASS sát (-1,3 dB), diode đạt NMR nhưng `score.py` báo FAIL vì 20 kHz lệch -0,196 so với -0,194 dB của bản thường. CPU lúc yên 13,5 / 5,0 / 4,3 %.
- **MP573** (`sweep1.log`): luôn chia thì NMR xấu nhất -16,0 và -22,0 dB ở P1=1 nhưng null chỉ -21 và -132 dB tùy cấu hình; chỉ chia khi clip thì có bản đạt ở P1=1 (TOL=1e-4: -0,3 dB, null -184 dB) nhưng P1=0,5 cymbal ở TOL=1e-4 và 1e-5 còn +4,3 và +7,9 dB, xấu hơn bản thường (-2,5). TOL=1e-2 có một nhóm đạt ở P1=0,5 (-0,4 dB), nhưng mức đó trượt ở P1=1 (+11,6 và +21,8 dB). Chưa có một mức TOL nào đạt cả hai. ĐOÁN: chuyển qua lại giữa bước to và bước nhỏ sinh sai số ở treble. Log không ghi hết cấu hình của từng nhóm.
- `null.log`: null của bản thường ở nhiều tốc độ, chỉ sạch từ 32x (log không ghi tên ca).
- `sub2.cpp` (gộp các bước nhỏ thành một lần giải): mới viết, chưa có số đo; `sweep2.log` rỗng.

## Hướng 2: lấy trung bình dòng linh kiện ngay trong vòng giải (`vadaa/`)
- `avf1.cpp` (ADAA dạng vector, đoạn thẳng): KHÔNG đạt. 4x: diode +11,6, opclip +7,3 dB (`avf1_small.log`, rc=1). Mã thử dùng tích phân số thô nên CPU của nó không có nghĩa.
- `poly1.cpp` (chia đôi đoạn khi cần, trung bình bằng kernel): 4x PASS diode (xấu nhất -8,6 dB) và opclip (-7,6 dB), null <= -188 dB; 2x trượt (+7,9 / +7,8). CPU mono 21 đến 78 % khi clip, chưa tối ưu. Chưa chạy chaos, mp573. `poly1_a.log` bị dừng giữa chừng, không có rc.

## Hướng 3: bước TR-BDF2 bên trong mẫu rồi lấy trung bình (`irk/`), ĐẠT
Cách làm: mỗi mẫu giải `steps` bước TR-BDF2 (mỗi bước 2 lần giải), lấy trung bình trên kernel tam giác rộng 2 mẫu, rồi 5 hệ số FIR bù độ tụt của kernel tới 20 kHz. Không có chuyển chế độ.
- TR-BDF2 với gamma = 2 - căn 2 là L-stable và hai tầng dùng chung ma trận: Bonaventura & Della Rocca, MOX 50/2020, công thức (1), (2), https://www.mate.polimi.it/biblioteca/add/qmox/50-2020.pdf. Vì chung ma trận nên runtime cũ giải được cả hai tầng, chỉ đổi trạng thái đưa vào.
- Holters 2020 (Appl. Sci. 10(1) 20): §2 "The Higher-Dimensional Case" và §6 giới hạn ADAA ở phi tuyến có đầu vào vô hướng hoặc rất ít chiều. MP573 có 8 cổng, nên lấy trung bình bằng số trên các bước bên trong.
- Bằng chứng L-stable là phần quyết định (mp573p1, 4x, cùng 4 lần giải mỗi mẫu): hình thang null -21 dB (`substep/sweep1.log`), TR-BDF2 -183 dB (`irk/irk_scan_p1.log`).

Bản trong kit, NMR xấu nhất trong 4 tín hiệu (riêng 4x/3 bước: đủ 6 tín hiệu của os-pick) | null 1e-9 | lệch 20 kHz sau bộ hạ mẫu | lệnh máy mỗi mẫu 48 kHz (mono, nốt cao 0 dBFS, chỉ bộ giải, không tính bộ đổi tần số mẫu):

| Ca | 4x thường | mức thường rẻ nhất đạt | 4x, 3 bước | 2x, 5 bước |
|---|---|---|---|---|
| chaos | +14,8 / -173 / -0,029 / 80 k | 16x: -12,2 / -172 / -0,002 / 117 k | -8,5 / -180 / -0,002 / 172 k | -15,8 / -182 / -0,002 / 147 k |
| opclip | +18,2 / -197 / -0,004 / 12 k | 16x: -15,8 / -187 / 0,000 / 36 k | -7,4 / -188 / 0,000 / 59 k | -13,2 / -199 / -0,001 / 47 k |
| diode | +3,2 / -187 / -0,194 / 10 k | 8x: -16,5 / -191 / -0,046 / 16 k | -46,0 / -192 / -0,010 / 48 k | -29,9 / -194 / -0,014 / 40 k |
| mp573p1 | +23,0 / -8 / -0,023 / 67 k | 32x: -22,0 / -124 / 0,000 / 245 k | -9,9 / -183 / -0,002 / 207 k | -17,9 / -186 / -0,002 / 177 k |
| mp573 | -2,5 / -177 / -0,023 / 47 k | 4x (cột trước) | -46,6 / -180 / -0,002 / 213 k | -30,9 / -182 / -0,002 / 181 k |

Log: `irk/base_plain4x.log`, `plain_8_16.log`, `plain_32.log`, `kit_4x3_all6.log`, `kit_2x5.log`, `callgrind.log`, `kit_callgrind.log`. NMR xấu nhất của "16x mp573p1" là -16,0 nhưng null -19 dB nên TRƯỢT.

**CPU, nói thẳng:** bộ giải tốn theo số lần giải. So với mức thường rẻ nhất đạt, 2x/5 bước chỉ rẻ hơn ở mp573p1 (-28 %); đắt hơn ở chaos (+26 %), opclip (+30 %), diode (2,5 lần), mp573 (3,9 lần). Cái được: cả plugin chạy ở 2x thay vì 16x-32x (chi phí bộ đổi tần số mẫu CHƯA ĐO), và hết hỗn loạn. Mạch đã đạt ở 4x-8x thường thì đừng bật.
4x/2 bước: trượt riêng opclip (+4,0), 4 ca kia đạt (`irk/irk_trbdf2_m2_4x.log`, bản thử).

- TẮT = từng bit như cũ: `irk/off_identical.log`, 4 mạch `fixtures/bridge_suite`, mono và stereo, sha256 bằng nhau với runtime ở `361d2d4`; Model tốn đúng bằng số lệnh cũ.
- Test đỏ trước, xanh sau: `irk/test_red.log`, `irk/test_green.log`, `irk/test_green3.log`. Phá 7 chỗ trong mã, test bắt cả 7: `irk/mutate.log`.
- Hai hướng cũ, đo nốt: `poly1.cpp` 4x trượt chaos +4,7, mp573p1 +0,8, mp573 +13,2 (`irk/poly1_4x.log`); `sub2.cpp` trượt 4/5 ca (`irk/sub2_m8_4x.log`).

**Giới hạn đã đo:** hai tầng op-amp cắt nối tiếp (`irk/chain.log`, chuẩn so 128x, nốt cao). Vào 12 V: 4x/3 bước +21,3, 2x/5 bước +14,5, 4x/8 bước +6,1 dB, đều TRƯỢT; bản thường 32x cũng trượt (+12,2), 64x mới đạt (-3,6). Vào 3 V: -4,6 và -11,3, đạt. Tăng số bước thì sai số giảm dần về chuẩn so, nên đây là mạch khó hơn, không phải lỗi nối tầng (`irk/test_green2.log` là lượt đỏ đã phát hiện việc này). Bước tiếp theo nên làm cho loại mạch này: đặt nút thời gian đúng lúc op-amp chạm nguồn, thay vì chia đều. ĐOÁN, chưa thử.

## Thước đo
`score.py` nới hơn đích ở một chỗ: 20 kHz đạt khi lệch <= max(0,1; bản thường). Mọi số của Hướng 3 đều dưới 0,1 dB nên đạt cả mức chặt. Chuẩn so không đổi: `lab/plain.cpp` ở 64x; chỉ thêm biến `SCORE_PAR` (số luồng). Nền đỏ dựng lại khớp từng chữ số NMR (`irk/base_plain4x.log`).
Header MP573 là hàng riêng, không để ở repo này: chép `mp573_gate/dsp/source/mp573_dk.h` của `gmk-gears` vào `lab/hdr/` trên máy trước khi chạy ca mp573, đừng commit.

## NOT RUN
Selftest cả kit; nghe thử (ABX); đo CPU cả plugin có bộ đổi tần số mẫu; `processStereo` bằng callgrind; ARM/Windows/macOS; 44,1 kHz; xoay pot khi đang chạy với InnerSteps bật; người khác kiểm (mã và test do cùng một agent viết).

Chạy lại: `GMK_KIT=<repo>/gearmodkit/kit python3 lab/score.py irk/kit.cpp <repo>/gearmodkit/kit/templates --k 2 --cases chaos,opclip,diode,mp573p1,mp573 --defs -DSTEPS=5`; CPU: `python3 lab/cg.py "irk/kit.cpp 2 -DSTEPS=5"`.
