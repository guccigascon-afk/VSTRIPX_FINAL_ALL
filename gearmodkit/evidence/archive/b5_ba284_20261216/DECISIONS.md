# Neve 1073 mic stage (T1 10468 + BA284) → BA284Mic | Sổ

Sổ duy nhất của Project. Bảng Netlist và mục Block do `gmk.py lock` ghi; phần còn lại viết một lần, sửa khi đổi.

## Gate

Netlist hiện hành = dòng cuối bảng Netlist. `map:` = fixture cho `spice`/`dk` (`check` đếm PLACEHOLDER/PROXY/UNVERIFIED).
`lib:` = model SPICE (`init` chép `audio_std.lib` của kit; nhãn `src=` tra sổ Project rồi sổ kit). `dsp:` cần từ giai đoạn DSP:
mỗi mục là `header[+sync_map][@BOARD]` (thiếu `@BOARD` thì dùng `board:`); `<…>` = chưa điền, `check` bỏ qua.
`dsp_src:` = mọi file nguồn DSP sản phẩm (glob được; cộng `lib:`): `--release` đòi evidence mang `# dsp sha256` của đúng các file này.

- board: MAIN
- map: sync_map.tsv
- lib: spice/models.lib
- sources: sources/manifest.tsv
- targets: targets.tsv
- mod: none
- dsp: dsp/source/ba284_dk.h@MAIN
- dsp_src: dsp/source/*.h dsp/source/*.cpp
- emit: dsp/source/ba284_dk.h --in MIC --out P

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| BA284MIC R1 | `netlist/BA284MIC_R1.net` | b6ee6b4c | 2026-12-16 | golden |

## Đích và cách đo (chốt 2026-12-16)

- Tham chiếu: Neve 1073 service info (EH 10023, EX/10,284 issue C, parts list BA284 + bảng gain, trang 2/7/8; src neve_1073). Không có điện áp DC in trên schematic; không có capture máy thật.
- Sound brief: (1) sạch, đầy, hơi dày dải trầm khi mức thấp; (2) H2 trội và nhỏ dần đều khi chưa kẹt; (3) đẩy mạnh thì kẹt một phía trước (class A, TR3 phát không đối xứng), sinh hài chẵn lẫn lẻ; (4) trên 20 kHz không bóp; (5) transient trống qua không bệt khi ngõ ra < +13 dBu.
- Điều kiện: ngõ vào mic HI (1200 ohm, hai sơ cấp nối tiếp), nguồn 200 ohm, sensitivity -80 dBm (S2a thẳng vào U, lấy ngõ ra ở P, tải = thang 3k9+3k3+2k7+2k7). SW1=HI: R10 91 ohm như 1073; SW1=LO: chân T hở = cột 18 dB của bảng gain BA284.
- Mốc mức của donor: 1.0 FS vào = 1 V tại MIC (+2,2 dBu). Máy thật nhận mic, kẹt ở khoảng -16 dBu vào: dùng núm Drive âm cho tín hiệu mức line.

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| TR1-TR3 + hồi tiếp tổng R9/R10 (BA284) | H2 nhẹ, kẹt class A | gain theo R(T-V); THD 1 kHz -30..-15 dBu vào | card BC184C, điện áp nguồn | gain 18/23/28/33/38/43/48 dB với R = hở/330/120/56/27/15/8.2 (neve_1073 trang 7) |
| T1 10468 vào mic | dải trầm | FR 10 Hz, 60 kHz; méo lõi +16 dBu vào | tỉ số, DCR, Lm | 1:2 nối tiếp, DCR 190 ohm qui về thứ cấp, ±0,5 dB 10 Hz-60 kHz, 0,005 % ở 50 Hz (sowter_9145, bản thay thế 10468) |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Tầng mic 1073 | mạch 1:1 theo EX/10,284 và EH 10023 | không mod | R10 91 ohm chân T | card BC184C |

Đã tìm: hai bộ tài liệu Neve (barryrudolph.com), trang Sowter 9145, datasheet BC184C CDIL và Fairchild. Nhật ký đủ lớp: sources/search_log.tsv.
Thứ tự block: 1. Golden BA284 + T1 (không mod).

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| Card BC184C | swap BC550C/BC547C: -40..-20 và -10 dBu BỎ QUA (H7 GHI), -16 dBu (mép kẹt) H4/H6 GHI; `evidence/ear_gap_q.txt` | 1: datasheet CDIL/Fairchild → chỉ có điểm, không đường cong; 2: SPICE hãng → không tìm thấy; 3: part tương đương BC550C | card BC550C của kit, UNVERIFIED | mở, gần ngưỡng |
| T1 Lm, K | Lm x2 và rò x2,5: gain và THD BỎ QUA, pha 20 kHz GHI 6-10 độ (không có Blend); `evidence/ear_gap_lm.txt`, `ear_gap_k.txt` | 1: datasheet 10468 → không có; 3: Sowter 9145 cho FR và DCR | Lm 4,28 H mỗi cuộn, K 0,99996, suy từ FR | đóng |
| Lõi T1 | chưa kiểm bằng mô phỏng (model không có lõi). Mạch kẹt quanh -16 dBu vào (`evidence/ear_gap_q.txt`), lõi Sowter 9145 chịu +16 dBu ở 50 Hz (`sources/ev/S008.txt`) | 3: Sowter 9145 | lõi tuyến tính | mở: méo lõi ở dải trầm khi Drive lớn chưa có trong model |
| Nguồn chân N | 20,6 → 21,6 V: gain nhỏ BỎ QUA, điểm kẹt +0,4 dB, hài ở mép kẹt SỬA; `evidence/ear_gap_v.txt` | 1: EH 10023: 270 ohm từ 24 V, hai preamp giống nhau; dòng tính từ `dk op` | 20,6 V (suy ra, không đo) | mở |
| Tải sau P (BA283 ngõ vào U) | 15,65 k: điểm kẹt -0,4 dB, H2 GHI; 5 k: -1,3 dB, SỬA; `evidence/ear_gap_load2.txt`, `ear_gap_load.txt` | 1: EH 10023 | chỉ thang 12,6 k, không có tầng sau | mở, SAI LỆCH ĐÃ BIẾT |
| C6, C7, C8: bản vẽ issue C 125/22/22 uF, parts list 100/25/25 uF | chọn bản vẽ; chênh ở < 20 Hz | 1: neve_1073 trang 7 và 8 | bản vẽ | đóng |
| MODEL GAP: điện dung tiếp giáp BC184C (dk không có CJC/CJE/TF) | audit-diff SW1=HI ở -10 dBu (6 dB sau điểm kẹt): gain 0,061 dB, hài lệch tối đa 3,84 dB; -30/-20 dBu: 0,12/0,20 dB; solver PASS (0,010 dB); `evidence/audit_diff_HI.txt` | CJC 3,7 pF của card, datasheet CDIL Cob tối đa 5 pF: trị có thật | bỏ điện dung trong DK | mở, chỉ ở vùng kẹt nặng |

D2 BC184C UNVERIFIED: dưới ngưỡng ở mức trước kẹt (`spice thd` swap BC547C + `ear`, gain lệch <= 0,004 dB, H2 -73,8/-73,2 dBc ở -20 dBu); ở -16 dBu H4 -52,5/-57,9 dBc là vùng GHI.

## Block

### BA284MIC R1 · golden netlist + DSP 4a/4b — FAIL CPU (netlist BA284MIC R1 b6ee6b4c)

- Không mod: golden 1:1 theo EX/10,284 issue C và EH 10023. BOM `evidence/bom_diff.txt`, dây `evidence/wire_diff.txt`, điểm DC so với tính tay (không có số in trên schematic) `evidence/op_compare_hand.txt`.
- Neo ngoài: bảng gain BA284 7 điểm, lệch tối đa 0,72 dB `evidence/gain_table.txt`; cột 18 dB qua gate: `evidence/anchor_main.txt` PASS. Lần đầu dùng metric fr_db thì FAIL -52 dB vì `gmk ac` để hở BJT, giữ ở `evidence/frdb_bjt_open_FAIL.txt`.
- 4a: `evidence/audit_diff_HI.txt` (MODEL GAP ở -10 dBu, solver PASS), `evidence/audit_diff_LO.txt` PASS, `evidence/audit_mutate.txt` 20/20, `evidence/verify_cpp_m16dbu.txt` ở -16 dBu (mép kẹt).
- LỆCH ĐÃ BIẾT: verify-cpp ở mức mặc định 0 dBu (16 dB sau điểm kẹt) oracle ngspice lệch hài 9,18 dB, gain 0,064 dB, do thiếu điện dung tiếp giáp trong DK; kết quả gốc giữ ở file verify_cpp_0dbu trong thư mục evidence.
- Mức (chốt S4): 1.0 FS vào = 0,1 V (-17,8 dBu, ngay dưới điểm kẹt khoảng -16 dBu), 1.0 FS ra = 5 V; Drive tới +24 dB để đẩy kẹt. `--vfs-in 0.1 --vfs-out 5`.
- 4b: `evidence/audit4b_1000.txt`, `evidence/audit4b_5000.txt`, `evidence/audit4b_50.txt`, `evidence/os_pick_20261216.txt`, `evidence/cpu_product.txt`, negative control +1 dB bị bắt: file negctrl_output1 trong thư mục evidence. Build `dsp/build/plugin/VDLComp_artefacts/Release/VST3/BA284Mic.vst3`, `evidence/pluginval.txt`.
- **CPU CHƯA ĐẠT**: 27,9-29,0 % (trần 25 %). Đã thử và không dùng: (1) linearize TR3: 17,9 % nhưng audit-4b SỬA ở -16 và -10 dBu (file tried_linTR3_FAIL trong evidence); (2) bỏ tụ không nghe ra C3/C4/C26/M_C1 + gộp sơ cấp: 26,5-27,6 %; (3) 4x: 16,8 % nhưng os-pick vượt ngưỡng che 52,7 dB ở -6/+6 dBu; (4) hiệu chỉnh mức vào: chỉ hạ CPU lúc kẹt, không hạ CPU nền. Khi Drive đẩy kẹt khoảng 12 dB, CPU khoảng 63 % (đo ở -3,8 dBu vào, bản 1 V/FS).

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| bridge 8x, đủ 3 BJT, 1 V/FS | BA284MIC R1 | stereo 48k: 28,0 % ở 0,05 FS; 63,6 % ở 0,5 FS | os-pick --cpu-only | như dưới |
| bridge 8x, đủ 3 BJT, 0,1 V/FS (bản giao) | BA284MIC R1 | stereo 27,9 % @48k, 28,5 % @96k, 29,0 % @192k | `evidence/cpu_product.txt` | -125,8 dB ở -20 dBu 1 kHz |

## Trả lại từ DSP

- 2026-12-16 · chưa có
