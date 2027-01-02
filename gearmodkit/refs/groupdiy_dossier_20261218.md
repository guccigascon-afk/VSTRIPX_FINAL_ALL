# GroupDIY dossier (đọc 18/12/2026, Browser 2, chỉ đọc)
Nhãn: [FORUM] = người dùng forum phát biểu/đo, chưa kiểm; [SCHEM-IMG] = có trong ảnh schematic, chưa trích giá trị. Không có [SIM]/[MEASURED] của ta.
Phạm vi đã đọc thật: Transformerless Vari Mu (pages 1-3, ~60 post), 2254C (page 1), NU VARIMU 436 (page 1), Forssell (page 1, ít giá trị), RCA BA-6A from scratch (post #1 ảnh), Rude Tube (vài post), Neve Silk #24, Discrete 202 VCA #1-#8, Voltage Starved Vari-Mu #1.
Chưa đọc: DB54, GSSL add-on, TG1 Zener, PYE, SB4000, STA Level, CLX-VU, Calrec PQ 10, Neve Portico, DIY DUAL GE, [BUILD] The F.

## 1. Transformerless Vari Mu (Heikki) — groupdiy.com/threads/transformerless-vari-mu-compressor-build-thread.78043/
- Core: vari-mu 6SK7 (cặp/kênh), điều khiển CV vào **cathode** các tube (post #12). Không biến áp audio; ra bằng INA2134 (mastering: INA2137), điện trở ra 100 Ω, tụ ghép C29-32 (2,2 µF cho -0,5 dB @20 Hz, 3,3 µF cho phẳng tới 20 Hz) [FORUM #84,#85].
- Nguồn 36 V ≥800 mA wall wart + DC-DC ±15 V (Recom R24-150B / Mean Well DCWN06B-15); heater 6SK7 300 mA, 6SS7 150 mA, 6SG7 và 6K3 tương đương chân [FORUM #1,#2,#60,#83,#85].
- Sidechain (post #12, scott2000): T1 (Hammond 107N/107V) cấp audio vào D2/D3 chỉnh lưu → xung âm so với V+; Q4 khuếch đại (RV4 = gain); Q3 buffer; C2 nạp qua R6+RV2 (**attack**), xả qua RV3+R8+R6+RV2 (**release**, attack cộng vào release, #13); Q2/Q1 Darlington cấp CV. R1 sidechain 1 Ω; điện áp lặng chỉnh 4,00 V / 4,25 V bằng trimmer.
- Hi-lo threshold switch: điện trở 4,7 kΩ nếu 107N, 5,6 kΩ nếu 107V [FORUM #87].
- Calibration (#29, Heikki): attack/release nhanh, ratio max, threshold max, gain max, 1 kHz -10 dBu vào → ~+7 dBu ra (đo mẫu: +6,55/+7,05 dBu, 6,43/6,92 dBu); lệch >0,5 dB giữa kênh thì đổi tube. Ra không có volume, tăng input thì output tăng (ratio hữu hạn) [#27].
- Stereo link = song song pot ratio (cộng CV); Heikki tự nhận không hoàn hảo [#21,#24].
- Mastering mod (#79): unity ở giữa, gain ±5,5 dB bước 0,5 dB, threshold bước 1 dB + switch +10 dB, R43-R46 = 330 Ω, trimmer 1k làm U-pad ra.
- Hạng mục dùng cho DSP: bảng điện áp bias, hằng số thời gian RC (cần ảnh schematic để lấy giá trị R6/RV2/C2), phép đo mức ở trên làm [MEASURED-forum] để kiểm sau.

## 2. 2254C (Igor) — groupdiy.com/threads/2254c-build-support-thread.32605/
- Là sidechain 33609 + make-up amp 2254, thêm attack và HPF sidechain bậc 2 (#1). Đã rõ: release nhỏ nhất 100 ms; trên bản vẽ Neve, 6k8 ở switch recovery thực ra là 24 kΩ (R'10) [#22].
- Mod timing [FORUM #24,#26]: R'10 xuống 12-18 kΩ + R'11 lên ~82 kΩ → release đầu nhanh hơn; R'31 (emitter TR8) 560/680 Ω → 150 Ω thì attack nhanh ≥3 lần; C13' 10 µF nhỏ hơn = attack/release nhanh hơn; quá nhanh thì sidechain có thể dao động.
- PSU: LM317T, 1N5400 x4, 2200-3500 µF/50 V (#30). BC184C cho tầng ồn thấp.

## 3. NU VARIMU 436 (bernbrue) — groupdiy.com/threads/build-nu-varimu-436-build-help-thread.69593/
- Bản clone Altec 436: B+ 269 VDC, F+ 6,3 V, heater 12AT7 (lỗi schematic); điện áp prototype: B 248 V, C 250 V, D 212 V, E 213 V, F 3,81 V, G/H 1,15 V, I/J 250 V; đo bằng DMM + đồng hồ 1 mA, bắt buộc có biến áp ra (#4) [FORUM]. Chi tiết ở ảnh schematic.

## 4. RCA BA-6A (DaveP) — groupdiy.com/threads/rca-ba-6a-from-scratch.44312/ (#1, ảnh)
- 6SK7 push-pull V1/V2 (R11 100 Ω, R16 10k balance), input Sowter 8540 600:10k 1:4, output Edcor 8k:600 3,65:1; điện áp ghi trên ảnh (V1 135 V, V3/V4 71 V/42 V, V5/V6 285 V...).
- Timing SW6: attack 0,6 ms / 0,6 ms:1 s / 0,6-100 ms; release 0,33 s / 0,33:2 s / 10-200 ms (C26 270 nF, R52 3,3 M, R53 5 M, R54 100k, R56 820 Ω, R55 390 Ω) [SCHEM-IMG, đọc từ ảnh chụp].

## 5. Rude Tube (bernbrue) — groupdiy.com/threads/the-rude-tube.45502/
- EF86 → 6AS6 → ECC88; meter = dòng cathode 6AS6 (post #94); pentode 2 mode: giảm HT + G3 dòng không đổi ~+4 V (#106) [FORUM].

## 6. Neve Silk (RND) — groupdiy.com/threads/neve-silk.64978/ (#24)
- Mode Silk/Bloom dùng NFB lọc tần số; OptoFET "Grit": bỏ smoothing sidechain, FET×detector tạo IMD (lời hãng).

## 7. Discrete 202 VCA (elskardio) — groupdiy.com/threads/discrete-202-vca-in-sip-8-format-drop-in-replacement-for-the-2181.95134/
- THAT Corp thông báo ngừng VCA; có bản discrete dbx 202 SIP-8 thay 2181 (#1). → mô hình VCA theo hành vi.

## 8. Voltage Starved Vari-Mu (Tpaschke) — groupdiy.com/threads/voltage-starved-vari-%CE%9Cu.95013/
- Altec 436 và Neve 2254: audio vi sai, CV chung pha, biến áp thứ hai triệt CV; đề xuất vari-mu rail ~24 V (#1). Đính kèm PDF 436A và 2254.

## Đề xuất cho DSP (PROPOSAL)
1. Gain cell: parametrize [core: 6SK7 vari-mu cathode-CV | cầu diode 2254 | VCA hành vi] dùng chung sidechain.
2. Sidechain mẫu (Transformerless vari-mu): rectifier D2/D3 → gain Q4 → buffer → C2 attack/release + Darlington; attack cộng vào release. Có số đo mức để kiểm.
3. Mod timing 2254C làm bảng tham số kiểm tra (R'10, R'11, R'31, C13').
Rủi ro: toàn bộ là lời người dùng, cần SPICE từ netlist/ảnh trước khi gọi SIM.
