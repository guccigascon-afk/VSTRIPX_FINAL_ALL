# Alias và hỗn loạn khi clip nặng (N7, rung 15 kHz). Dừng 25/12/2026 11:57 NZ, CHƯA XONG

Không sửa file nào của `gearmodkit/kit`. Đích: NMR <= 0 dB ở 2x hoặc 4x, null với đầu vào lệch 1e-9 <= -120 dB, trên cả 5 ca (`chaos`, `opclip`, `diode` là mạch tổng hợp; `mp573`, `mp573p1` = MP573 với P1 = 0,5 và 1). Mức 0 dBFS. Bốn số NMR theo thứ tự: 3 tông | sawtooth | cymbal | nốt cao 3,1 kHz. "4x" = 192 kHz.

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

## Chưa có
Không hướng nào đạt đủ 5 ca. Chưa có mã hay test trong kit, chưa chạy stereo, chưa so từng bit, chưa selftest (NOT RUN). CPU đo khi máy chạy nhiều việc: chỉ để so tương đối.

## Làm tiếp từ đâu
1. Chạy `poly1.cpp` ở 4x trên chaos, mp573p1, mp573. 2. Đo `sub2.cpp`. 3. Hướng nào đạt 5 ca mới viết test đỏ rồi đưa vào `templates/dk_rt/`, mặc định tắt.
Lệnh: `GMK_KIT=<repo>/gearmodkit/kit python3 lab/score.py <runner>.cpp <repo>/gearmodkit/kit/templates --k 4 --cases chaos,opclip,diode,mp573p1,mp573 --cpu` (lần đầu tự dựng lại `lab/ref/*.npy`, vài phút).
