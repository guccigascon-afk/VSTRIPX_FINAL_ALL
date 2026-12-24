# Thử ADAA cho op-amp cắt cứng (25/12/2026). Không sửa kit
Nguồn phương pháp: M. Holters, "Antiderivative Antialiasing for Stateful Systems", Appl. Sci. 2020, 10(1), 20, https://www.mdpi.com/2076-3417/10/1/20 (bản mở rộng của DAFx-19 paper 4). Dùng công thức (4), (16)–(19); §3: hệ số tính ở 2/3 tần số mẫu; §6: chỉ cho mạch mà phi tuyến nhận một biến vô hướng hoặc rất ít chiều.
Thước đo: `nmr`, `wave`, `linear_and_alias` của kit `10f8ed6` (`gmk/ospick.py:30,59,110`), 6 tín hiệu nhạc của os-pick, 48 kHz. Mã: `stage.cpp`, `run.py`, `run2.py`, `run3.py`. Log thô có lệnh và rc: `proto1.log`, `proto2.log`, `proto3.log`.

NMR xấu nhất trong 6 tín hiệu (dB, đạt khi <= 0):

| Bản thử | OS | không ADAA | có ADAA | log |
|---|---|---|---|---|
| Một tầng LT1206, vào 100 V (quá 25 dB) | 4x | +24,7 | -4,5 | proto2 |
| như trên | 8x | +20,7 | -13,3 | proto2 |
| Một tầng, vào 14 V (quá 8 dB) | 4x | +9,8 | +4,7 (ghi chú) | proto2 |
| như trên | 8x | +6,0 | +3,9 (ghi chú) | proto2 |
| Hai op-amp cắt nối tiếp (OPA134 rồi LT1206), vào 100 V | 4x | +24,6 | +5,8 | proto3 |
| như trên | 8x | +20,4 | -8,2 | proto3 |
| Hai op-amp, vào 30 V | 4x | +9,5 | +4,8 | proto3 |
| như trên | 8x | +9,4 | -11,3 | proto3 |

Ghi chú: ở 14 V, sàn là +3,8 dB ngay cả ở 64x (cột cuối proto2, tín hiệu bass) vì bản ADAA bỏ cực op-amp và mạch chống tràn của kit. Đó là lệch do đổi mô hình, không phải alias.
CPU: thời gian mỗi mẫu của tầng op-amp tăng trung bình 1,17 lần ở cùng OS (cột cuối proto1, đo lúc máy bận, chỉ là ước lượng). 
2x: ADAA không cứu được (+10,8 một tầng, +33,6 hai tầng); còn tụt cao độ 0,8-1,9 dB. EQ bù cao độ làm NMR xấu đi ở 2x, 4x (cột EQ proto3).

## Trả lời
1. NMR sau: hai op-amp nối tiếp ở 8x từ +20,4 xuống -8,2 dB; ở 4x mới tới +5,8 dB, chưa đạt.
2. Thuộc nhóm bài báo bảo đảm: CÓ cho từng tầng op-amp riêng, khi bỏ cực op-amp: chỉ còn một phi tuyến một biến, có cả nguyên hàm viết ra được (không cần bảng). KHÔNG cho cả mạch MP566 giải chung một khối: đèn và biến áp cho phi tuyến nhiều biến.
3. Bản thử có lặp lại đúng lỗi thật: một tầng cắt ở 2x/4x/8x ra +45/+25/+21 dB, os-pick thật của kit ra +36,9/+23,9/+14,5 dB, cùng một tín hiệu xấu nhất (solo high note 3.1 kHz).

## Chưa làm, ĐOÁN
- Chưa gắn vào MP566 thật (đèn, biến áp, tải). Con số -8,2 dB không được dùng làm số của plugin.
- Gắn vào kit cần: tách mạch thành chuỗi tầng tại đầu ra op-amp, và bỏ cực op-amp ở tầng đó. Kit có sẵn đường tách tầng (`05_stage_chain.h`) nhưng MP566 có tách được đúng chỗ hay không: ĐOÁN.
- CPU cả plugin: ĐOÁN.
- Mạch thật khác bản thử: theo bản vẽ hãng (mp566-schematic-03.pdf trang 2), LT1206 nằm TRONG vòng hồi tiếp của OPA134 (R29 2k2, R28 1k), trước đó là cặp zener D3/D4 kẹp ở TP3. Bản thử nối tiếp theo kiểu đoán của lượt A. Nếu làm tiếp thì phải thử trên đúng mạch này.
- Skill đã mở: superpowers:systematic-debugging. Không mở test-driven-development (không viết mã cho kit). Không giao agent con: công cụ gọi agent ở máy này chặn tới khi agent xong, nên tự làm xen giữa các lệnh nền.
