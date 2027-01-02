# Neve BA283AM output stage → LineOut283 | Sổ

Sổ duy nhất của Project. Bảng Netlist và mục Block do `gmk.py lock` ghi; phần còn lại viết một lần, sửa khi đổi.

## Gate

Netlist hiện hành = dòng cuối bảng Netlist. `map:` = fixture cho `spice`/`dk` (`check` đếm PLACEHOLDER/PROXY/UNVERIFIED).
`lib:` = model SPICE (`init` chép `audio_std.lib` của kit; nhãn `src=` tra sổ Project rồi sổ kit). `dsp:` cần từ giai đoạn DSP:
mỗi mục là `header[+sync_map][@BOARD]` (thiếu `@BOARD` thì dùng `board:`); `<…>` = chưa điền, `check` bỏ qua.
`dsp_src:` = mọi file nguồn DSP sản phẩm (glob được; cộng `lib:`): `--release` đòi evidence mang `# dsp sha256` của đúng các file này.

- board: MAIN
- map: sync_map.tsv
- mod: none
- lib: spice/models.lib
- sources: sources/manifest.tsv
- dsp: dsp/source/ba283_dk.h@MAIN
- dsp_src: dsp/source/*
- emit: dsp/source/ba283_dk.h --in IN --out OUT --linearize TR2

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| R1 | `netlist/BA283AM_R1.net` | 1681932b | 2026-12-16 | golden |

## Đích và cách đo (chốt một lần)

- Tham chiếu: sources/neve_1073_service.pdf p.6 (EX/10283 BA283 AM&AV), p.2 (EH10023: R44 1k5 + C5 100u ở pin K, R64+C9 sau LO1166). Không có capture hay số đo phần cứng: chỉ chứng minh C++ = netlist
- Sound brief: (1) line amp class A gần trong suốt ở mức làm việc; (2) đẩy mạnh thì H2 trội lên dần, không gãy; (3) cắt đỉnh không đối xứng theo BIAS; (4) bass mềm nhẹ do Lm biến áp ra; (5) GAIN boost tăng gain, giảm hồi tiếp nên méo nhiều hơn
- Điều kiện: -30..0 dBu tại pin L, RV1 (BIAS) 0.5, SW1 (GAIN) LO và HI, thứ cấp tải 600 ohm
- Mốc mức của donor: nguồn +24 V; dòng tĩnh TR3 ~60 mA (groupdiy 6425), tức ~2.8 V trên R7 47 ohm

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| TR1-TR2-TR3 class A | H2 theo mức, cắt đỉnh lệch theo BIAS | THD @1 kHz, -30..0 dBu vào | card BC184C, 2N3055 | NOT AVAILABLE (không có số đo công bố) |
| LO1166 biến áp ra có khe hở | bass đầu dải, méo LF | FR 20 Hz-20 kHz | Lm, DCR, tỉ số, THD@LF | 1:1.673, ~15/~40 ohm, 1.22 H (groupdiy 6425); THD@LF không có |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Output amp BA283AM | TR1-TR3, LO1166 | có (donor = đích) | pin K (gain), RV1 (bias) | LO1166, BC184C |

Đã tìm: service manual 1073 (schematic, đấu dây); groupdiy 6425 (số LO1166); search_log.tsv
Thứ tự block: 1. GAIN switch pin K — đúng mạng R44+C5 của 1073

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| BC184C (TR1, TR2) | `spice thd`+`ear` đổi BC550C → BC547B: BỎ QUA (H2 -92.8 vs -94.7 dBc @ +6 dBu) | 1: datasheet BC184C không tìm; 3: BC550C (NPN nhỏ, nhóm hFE C) | BC550C, bậc 3, UNVERIFIED | đóng |
| LO1166 Lm 1.22 H | `spice ac`+`ear` 1.22 → 0.5 H: 0.041 dB BỎ QUA, pha 9.4° @20 Hz GHI | 1: không có datasheet; 5: groupdiy_6425 | 1.22 H, UNVERIFIED | đóng (tuyến tính) |
| LO1166 DCR 15/40 | +20%: 0.26 dB GHI | 5: groupdiy_6425 | 15/40 ohm, UNVERIFIED | mở |
| LO1166 rò (T1_K) | 0.9999 → 0.999: 3.99 dB @20 kHz SỬA | 1: không có; 5: cần đo Lleak | 0.9999 giả định, UNVERIFIED | mở, NOT AVAILABLE |
| LO1166 bão hòa lõi | không chạy được: không có số | 1: không có; 5: cần THD@20-50 Hz | lõi tuyến tính | mở, NOT AVAILABLE |
| 2N3055 | đổi 2N6488: FR 0.010 dB, H2 -82.3 vs -82.5 dBc @ +6 dBu: BỎ QUA | 1: ds_onsemi_2n3055, curve max 12.37% | card kit | đóng |

D2 2N3055 UNVERIFIED: dưới ngưỡng (`spice thd` + `spice ac` + `ear` đổi 2N3055 → 2N6488, SW1=HI, lệch lớn nhất 0.010 dB)
D2 BC550C UNVERIFIED: dưới ngưỡng (`spice thd` + `spice ac` + `ear` đổi BC550C → BC547B, lệch lớn nhất 0.004 dB)

## Block

### Plugin từ bridge (R1, không mod)

- Thay đổi: `dk bridge` cấu hình Norm/Boost (SW1), pot Bias (RV1), `--vfs-out 5.3`, 8x, `--linearize TR2` (giảm CPU).
- Lý do: giữ nguyên golden; RV1 0.36 cho ~59 mA ở TR3.
- Kết quả: `evidence/verify_cpp.txt`, `evidence/audit4b_boost_1k.txt`, `evidence/audit4b_boost_5k.txt`, `evidence/os_pick_20261216.txt`, `evidence/cpu_product.txt`, `evidence/pluginval.txt`.
- Trạng thái: CHƯA PASS. CPU 96k/192k trong `evidence/cpu_product.txt` vượt trần 25% (phép đo nhiễu: lần đo chẩn đoán /tmp/b5/diag cùng source ra 18.0-20.2%).
- Lệch đã biết: vào +10 dBu (khoảng 3 dB quá ngưỡng cắt, SW1=HI) bản `--linearize TR2` ra SỬA so với Oracle, null -38.8 dB; tới +8 dBu thì BỎ QUA, null tệ nhất -79.5 dB. Card đầy đủ (TR của BC550C) lệch Oracle 14.6 dB ở +10 dBu.

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| đủ phi tuyến, 8x | R1 | 31.50% @48k | os-pick stereo 0.5 FS | -125.6 dB @ 1 kHz +6 dBu |
| `--linearize TR2`, 8x | R1 | 18.40% @48k | os-pick stereo 0.5 FS | -92.4 dB @ 1 kHz +8 dBu |

## Trả lại từ DSP

- không có
