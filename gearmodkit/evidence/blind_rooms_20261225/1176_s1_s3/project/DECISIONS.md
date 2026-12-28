# UREI 1176LN Rev D → 1176LN | Sổ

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
- schematic: mnats_revd_volts, ua_manual_2002, urei_r10743
- family: Universal Audio 1108, UREI 1176
- bom_args: sources/BOM.csv --ignore-file sources/scope.tsv --allow "T1:1.5811:1=UTC O-12,T2:20:1=UA-5002"
- op_args: sources/tp.tsv --models spice/models.lib --map sources/tp_map.tsv --set SW9=HI,SW20A=HI,SW20B=HI
- dsp: dsp/source/ua1176_dk.h@MAIN
- emit: dsp/source/ua1176_dk.h --in IN --out OUT --linearize CR1,Q14,Q2,Q3,Q5,Q8,Q9
- targets: targets.tsv
- dsp_src: dsp/source/*

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| R1 | `netlist/UA1176LN_R1.net` | 6f7082dd | 2026-12-25 | golden |
| R2 | `netlist/UA1176LN_R2.net` | c4d3933d | 2026-12-25 | R1 |
| R3 | `netlist/UA1176LN_R3.net` | c8fc8f5e | 2026-12-25 | R2 |
| R4 | `netlist/UA1176LN_R4.net` | 1c722ce2 | 2026-12-26 | R3 |
| R5 | `netlist/UA1176LN_R5.net` | cc9d6aad | 2026-12-26 | R4 |

## Đích và cách đo (chốt một lần)

- Tham chiếu: sổ tay Universal Audio 1176LN 2002, trang 1 (`sources/ua1176ln_2002.pdf`, trang PDF 6): gain 45 dB ± 1, đáp tuyến ± 1 dB 20 Hz đến 20 kHz, ra +22 dBm với THD không quá 0,5 %, attack 20 đến 800 µs, release 50 ms đến 1,1 s; ngưỡng từng nấc: sổ tay UREI SN 7652+ trang 2 (`sources/urei1176ln_sn7652.pdf`, trang PDF 5). Revision dựng: Rev D (Rev C/D/E cùng mạch theo sổ tay UA 2002 trang 9).
- Sound brief: limiter FET hồi tiếp ngưỡng cố định; núm Input đẩy tín hiệu qua ngưỡng nên quyết định lượng nén.
  1. Attack cực nhanh (20 đến 800 µs): bắt đỉnh trống và phụ âm ngay trong một chu kỳ.
  2. Release 50 ms đến 1,1 s: đặt nhanh thì nghe "pump", đặt chậm thì mượt.
  3. Bốn nấc 4:1, 8:1, 12:1, 20:1 đổi cả tỉ số lẫn ngưỡng; bấm cả bốn nấc làm méo tăng mạnh và lệch bias.
  4. Tắt nén (Attack ở OFF) máy vẫn cho "màu": tầng ra class A 2N3053 và biến áp ra có cuộn hồi tiếp.
  5. Mạch LN giữ FET ở vùng tuyến tính: nén sâu mà méo hài thấp; méo tần số thấp tăng khi release nhanh.
- Điều kiện: nguồn vào 0 Ω nối thẳng, tải ra 600 Ω; đo tĩnh với Input và Output vặn hết (R1A=0, R1B=1, R23=1), tắt nén (SW9=LO); 0 dBm = 0,775 V
- Mốc mức của donor: hiệu chỉnh Q bias (R59) để đầu ra giảm 1 dB, sổ tay UA 2002 trang 5 và UREI SN 7652+ trang 20; điện áp DC điển hình của một máy đã hiệu chỉnh: `sources/mnats_revD_volts.pdf` trang 1

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| Q1 2N5457 (FET chia áp) + mạch LN (C28, R6/C3, R7/C6, R86) | nén cực nhanh, hài bậc 2 và 3 khi nén sâu | H2/H3 @1 kHz theo dB nén 0 đến 20 | ID(VGS), VGS(off), rDS | onsemi 2N5457/D trang 3 Fig. 3 (đường VGS(off) = -1,2 V) |
| Mạch điều khiển Q7 đến Q10, CR2/CR3, C22, R55, R56 | attack, release, tỉ số, ngưỡng, all-button | GR theo mức vào mỗi nấc; attack 20 đến 800 µs; release 50 đến 1100 ms | ngưỡng từng nấc, VF của FDH333 | UREI SN 7652+ trang 2 (bảng ngưỡng), UA 2002 trang 1 |
| Tầng ra class A Q4, Q5, Q6 2N3053 | bão hòa lệch đáy và đỉnh, hài bậc 2 | THD @1 kHz tới +22 dBm | IC(VBE), hFE của 2N3053 | UA 2002 trang 1: +22 dBm, THD không quá 0,5 %; RCA File 432 Fig. 7, 9 |
| T2 UA-5002 (biến áp ra, cuộn hồi tiếp 20:1, cuộn emitter) | độ dày tiếng trầm, méo LF, độ mở tiếng cao | đáp tuyến 20 Hz đến 20 kHz ± 1 dB, THD @50 Hz | tỉ số, Lm, DCR, mức bão hòa | UA 2002 trang 1 (± 1 dB); số cuộn dây: bản sao (Kraftwerk 5002-A, UTM3502), không có số của UA |
| T1 UTC O-12 (biến áp vào, dùng ngược 500:200) | hụt trầm nhẹ, méo LF khi vào to | đáp tuyến 30 Hz đến 20 kHz ± 1 dB, tối đa +8 dBm | tỉ số, Lm, DCR | catalogue UTC, dòng O-12 |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Đường tín hiệu Rev D (T1, Q1, Q2 đến Q6, Q14, T2) | đúng mạch đó, bản vẽ mnats_revd_volts đối chiếu R-10743 | không: đích là chính máy này | R59 (Q bias), R86 (distortion trim) | biến áp T1, T2; thẻ Q1 |
| Mạch điều khiển (Q7 đến Q10, CR2, CR3, R55, R56, S4) | đúng mạch đó | không | R55, R56, S4 | thẻ FDH333, 2N3707 |
| Mạch đo GR, nguồn, đồng hồ | có trên bản vẽ | bỏ: không nằm trên đường tiếng (`sources/scope.tsv`) | cổng V30, VM10 | không |

Đã tìm: `sources/search_log.tsv` (17 dòng, 8 lớp, `sources audit` PASS): sổ tay UA 2002 và 2009, UREI SN 7652+, R-10743, bộ mnats Rev D, trang hiệu chỉnh Hairball, số đo masonaudio, bài gỡ UA-5002 của Delatsch, catalogue UTC 1962-3.
Thứ tự block: 1. hiệu chỉnh R59, R86 và hFE của Q5 (R2) — máy thật nào cũng phải chỉnh hai núm này trước khi đo

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| Q1 2N5457, VGS(off) từng con | `spice ac --sens 20%`: 12,7 dB khi để nguyên R59; quy trình chỉnh R59 (giảm đúng 1 dB) khử phần này | 6: datasheet onsemi trang 4 Fig. 3 → đường mẫu -1,2 V | VTO -1,2516 (bậc 6), R59 = 506 ohm | mở: đường GR theo điều khiển phụ thuộc con FET, không có số đo của con thật |
| T1 O-12 (`T1_K`): Lm, DCR, rò | `spice ac --sens 20%`: `T1_K` và Lm dưới BỎ QUA (< 0,1 dB), DCR 0,12 dB: GHI | 1: catalogue UTC 1962-3 trang 19 → 30–20000 Hz ± 1 dB, 12 ohm; bảng UTC (bunkerofdoom) → 45 ohm; Sowter 1260 (`sowter_1260_specs`, `sowter_1260_plot`: Lp=9 H, DCR=91 ohm, L_leak=1,1170 mH, 26 điểm AP) | Lm 3,1 H, 12/45 ohm, `T1_K` UNVERIFIED 0,99993794 | đóng ở 1 kHz và đáp tuyến (`T1_K` UNVERIFIED: BỎ QUA); bão hòa lõi: mở |
| T2 UA-5002 (`T2_K`): Lm, DCR, rò, tỉ số cuộn emitter | `spice ac --sens 20%`: `T2_K` (từ BOUND 0,9999 tới 0,9995), Lm 0,091 dB, DCR 0,098 dB đều BỎ QUA (< 0,1 dB) | 3: đã mở tìm đồ thị ở Kraftwerk 5002K (`kraft-werk.tech/catalog-page/5002k-600-600`, 600:600, Lp≈2,3 H @100 Hz, DCR 54/54 ohm, CRGO M6 EI-57, phẳng 20 Hz–20 kHz), Kraftwerk 5002-A (`S004`), UTM3502; 2: Delatsch (`S002`) → 20:1, không nguồn nào in đồ thị AP/rò | Lm 2,3 H, 35 ohm, 20:1, `T2_K` BOUND 0,9999 | đóng ở đáp tuyến (`T2_K` BOUND: `ac --sens` BỎ QUA); bão hòa lõi T2_SAT: mở, không nguồn nào in V·s hay THD ở 50 Hz |
| `2N3707` (Q2, Q3, Q7–Q10) và `2N3707_LOW` (Q5) | `spice ac --sens 20%`: IS, BF, VAF ± 20 % của `2N3707` và `2N3707_LOW` đều BỎ QUA (< 0,1 dB); `op-compare` 22/22 PASS (`WHTBLK +2,1178 V`, `Q5B +3,3728 V`) | 6: databook National 1982 (`ds_nsc_1982_index` tr. 1-11 ghi `2N3707` là Process 07; `ds_nsc_p07` tr. 8-11 có đường cong hFE, VBE); R-10743 ghi chú 1 (`Q5` hFE < 250, Q7–Q10 từ 250) | `2N3707` khớp đường cong Process 07 (hFE 298 ở 0,1 mA, lệch tối đa 3,5 %), VBE -43 mV cho máy ấm; `2N3707_LOW` (`Bf=200`) | MỞ: linh kiện điển hình, chưa đo con thật. Thang chọn 27/12 dùng thẻ này và ký ngoại lệ riêng nấc ALL của os-pick (+2,0 dB, trần 0 dB). Đã bỏ: thẻ PROXY từ BC546B (ALL -0,4 dB nhưng bị cổng chặn), thẻ `Bf=535,1` (hFE thật khoảng 177 đến 200, ALL +6,5 dB) |
| 2N3053 nóng (Q6 1,4 W) | BF, IS, VAF ± 20 %: BỎ QUA | 6: RCA File 432 Fig. 7, 9, đường 125 °C, số hóa bằng WebPlotDigitizer | thẻ 125 °C, lệch tối đa 14,7 % | đóng: D2 2N3053 UNVERIFIED: dưới ngưỡng (`spice ac --sens 20%`, < 0,1 dB) |
| 1N914 (CR1) | đổi sang MBR0520L: `ear` không có dòng nào trên Bỏ qua | 6: Vishay | thẻ của kit | đóng: D2 1N914 UNVERIFIED: dưới ngưỡng (`spice thd` + `ear`, results/swap_swap_cr1.csv) |
| FDH333 (CR2, CR3) | đổi sang 1N4148: ngưỡng nén dời, GR sâu thêm 1,0 dB, `ear` SỬA | 6: MMBD1501 Fig. 3, 4 (Process 1M), không có đường cong của chính FDH333 | thẻ khớp lệch tối đa 22 % | mở: D2 FDH333 UNVERIFIED: NGHE RA (`spice gr`, `spice thd` + `ear`, results/swap_swap_fdh.csv) |
| 2N5457 (Q1) | xem dòng Q1 đầu bảng | 6: onsemi Fig. 3 | thẻ mẫu -1,2 V, `curve-check` trung vị 3,10 % | mở: D2 2N5457 UNVERIFIED: NGHE RA (`spice ac --sens 20%`, VTO 12,7 dB trước khi chỉnh R59) |
| 2N3391 | BF, IS, VAF ± 20 %: BỎ QUA | 6: PN100A Fig. 1, 4 | hFE 414 (khớp Q4C, trong 250 đến 500) | đóng: D2 2N3391 UNVERIFIED: dưới ngưỡng (`spice ac --sens 20%`, < 0,1 dB) |
| Ngưỡng từng nấc của Rev D | chưa đo được: hãng chỉ in cho SN 7652+ (đầu vào op-amp) | 4: UREI SN 7652+ trang 2 | chưa dùng làm đích | mở |
| Nấc ALL ở 0,7 dB mức vào trên cùng (đỉnh -0,7 đến 0 dBFS, tức -19,7 đến -19 dBu) | có thể: NMR +2,0 dB @ 9391 Hz với bass và snare ở 85 dB SPL giả định; từ -0,7 dBFS trở xuống NMR -15,1 dB | 6: để Q8 sống thì -10,0 dB (đo với thẻ `Bf=535,1`) nhưng CPU 151,84 %; trên runtime 28/12 Q8 sống ở 8x còn 104 đến 106 % (vẫn vượt trần), ở 4x thì os-pick trượt +2,9 dB @ 3043 Hz do alias | giữ hằng Q8; `evidence/os_pick_UA1176LN_R5_IN_OUT_0d25c84e.txt` đo tới -0,7 dBFS đạt, `evidence/os_pick_ALL_top_0dBFS_over.txt` đo tới 0 dBFS trượt | Thang ký ngoại lệ riêng cho nấc ALL 27/12; mở lại khi runtime nhẹ hơn |
| Nấc ALL mở hết núm, sin 1 kHz, từ khoảng -1,5 dBFS trở lên: null của `audit-4b` vượt ngưỡng -60 dB | theo os-pick chỉ nghe được ở 0,7 dB trên cùng (dòng trên) | cùng nguyên nhân hằng Q8: -19 dBu -55,9 dB, -19,7 dBu -56,1 dB, -20,2 dBu -56,8 dB (trượt); -20,7 dBu -61,9 dB, -24 dBu -77,2 dB (đạt); Q8 sống ở -19 dBu -60,9 dB (đạt), H2 lệch 0,5 dB về 0,2 dB | giữ hằng Q8; `evidence/audit4b_pots_ALL.txt` chỉ đo tới -20,7 dBu; núm giữa thang ở -4 dBu (15 dB trên 0 dBFS) cũng trượt -56,7 dB | chưa nằm trong ngoại lệ đã ký, báo Thang 28/12 |
| CPU của bản 8x: 15 kHz ở 0,5 FS vượt 95 % một nhân | có: máy yếu sẽ rè | M2 runtime (`dsp/source/gmk_dk_runtime.h` `367904a8`, `nl=12` SIMD 12-port) hạ CPU 8x xuống 78,30 % @ 48k / 81,05 % @ 192k ≤ 95 %; thử đổi Q5→Q7 bị `os-pick` bác ở nấc ALL (+9,3 dB NMR), nên giữ `--linearize CR1,Q14,Q2,Q3,Q5,Q8,Q9` | ALL 8x, năm nấc kia 2x (`--os-config`), Q5 và Q8 hằng | 27/12: bản Q5, Q8 hằng với thẻ `2N3707` National đo 81,88 % ở 15 kHz @ 48k, 83,74 % @ 192k; bỏ Q8 khỏi danh sách thì 151,84 %, vượt trần 95 % |
| Nhả hai chặng: giữ nén 1 s thì nhả 0,55 đến 3,3 s, giữ 0,1 s thì từ 87 ms; hãng in 50 ms đến 1,1 s | có | 1: sổ tay không in độ dài xung thử; C9 .22u nạp qua R6 + R7 4,4M | theo mạch | mở: ĐOÁN là điều kiện đo của hãng khác |
| Bão hòa lõi T1 (bản sao Ko12: +8 dBm cho 2 % ở 30 Hz) | chưa đo; T1 làm việc dưới -19 dBu khi Input hết cỡ | 3: Kraftwerk Ko12, `sources/search_log.tsv` | không mô hình | mở |

## Block

### R2 · hiệu chỉnh hai trimmer và chọn hFE của Q5 — PASS (netlist R2 c4d3933d, từ R1)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| Q5 | 2N3707 → 2N3707_LOW | — | R-10743 ghi chú 1: Q5 và Q6 ghép hFE thấp với cao; Bf=200 (< 250 theo R-10743 ghi chú 1; TI/Central Semi hFE 100–400; 22/22 op-compare PASS, WHTBLK +2,1178 V) |
| R59 | 2k → 2k@506 | — | Q bias: vặn tới khi đầu ra giảm 1 dB (UREI SN 7652+ trang 20, PDF 23; UA 2002 trang 5); mô hình giảm 0,9 dB |
| R86 | 100 → 100@30 | — | BOM ghi DISTORTION TRIM; 500 Hz, -30 dBu, vặn tới méo nhỏ nhất (sources/ev/S022.txt, trang hiệu chỉnh Hairball): H2 thấp nhất ở 30 ohm |

- Kết quả: `evidence/anchor_main.txt` PASS 4/4: THD 0,077 % ở +22 dBm (đích không quá 0,5 %), gain 44,3 dB (đích 45 ± 1), 20 Hz và 20 kHz trong ± 1 dB. Trước/sau: `evidence/ear_R2_cal.txt` (nghe ra: gain giảm 0,93 dB, H3 ở +22 dBm); điểm DC 22/22 (`op_args`)
- Phương án đã bỏ: để R86 giữa hành trình (THD 0,598 %, anchor FAIL); thẻ 2N3053 ở 25 °C (điểm DC Q5B, Q6B, WHTBLK lệch)

### R3 · núm Input: R1A và R1B quay cùng một trục — PASS (netlist R3 c8fc8f5e, từ R2)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| R1A | 600 → 600 | 1: IN→—; 2: T1P→—; HI: —→T1P; LO: —→IN; W: —→IN | kit đọc R1A, R1B là một núm đôi quay cùng chiều; trên bản vẽ (UA 2002 Fig. 2) R1A giảm khi R1B tăng. Nối R1A như biến trở 3 chân để đổi chiều; mạch điện không đổi |

- Kết quả: đáp tuyến trùng R2 tới 0,001 dB ở ba vị trí núm, 20 Hz, 1 kHz, 20 kHz (`evidence/r3_same_as_r2.txt`)
- Phương án đã bỏ: đặt tên khác cho R1B (thành hai núm rời, sai máy thật)

### R4 · chiều núm Attack — PASS (netlist R4 1c722ce2, từ R3)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| R55 | 25k → 25k | HI: DET→GRC; LO: GRC→DET | trên máy vặn theo chiều kim đồng hồ là nhanh hơn (sổ tay UA 2009, mục Attack; quy trình UREI trang 20: CCW = OFF); đổi hai đầu biến trở để vị trí 1 = nhanh nhất, mạch điện không đổi |

- Kết quả: GR và attack trùng R3 ở hai vị trí đối xứng (`evidence/r4_same_as_r3.txt`)
- Phương án đã bỏ: để nguyên và đổi tên núm (dễ nhầm khi dùng)

### R5 · núm Input Atten, còn 8 phần tử núm sống — PASS (netlist R5 cc9d6aad, từ R4)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| R1A | 600 → 600 | 1: —→IN; 2: —→T1P; HI: T1P→—; LO: IN→—; W: IN→— | trả R1A về đúng hai chân như bản vẽ và đảo R1B. Runtime chỉ nhận 8 phần tử núm sống (`dsp/source/gmk_dk_runtime.h` dòng 912, 2681); R4 có 9 nên cả bốn núm của plugin đứng im. Núm nay tính theo độ suy giảm: 0 = vào hết cỡ, 1 = tắt |
| R1B | 600 → 600 | 1: T1M→—; 2: 0V→—; HI: —→T1M; LO: —→0V; W: —→0V | trả R1A về đúng hai chân như bản vẽ và đảo R1B. Runtime chỉ nhận 8 phần tử núm sống (`dsp/source/gmk_dk_runtime.h` dòng 912, 2681); R4 có 9 nên cả bốn núm của plugin đứng im. Núm nay tính theo độ suy giảm: 0 = vào hết cỡ, 1 = tắt |

- Kết quả: đáp tuyến trùng R4 ở ba vị trí đối xứng (`evidence/r5_same_as_r4.txt`); núm đổi gain plugin 29,12 thành 44,27 dB (`work/logs`, probe_gain2)
- Bằng chứng DSP: `evidence/audit_diff.txt`, `evidence/verify_cpp.txt`, `evidence/anchor_main.txt`, `evidence/os_pick_UA1176LN_R5_IN_OUT_OFF-R12-R20-R4-R8_2c6f6767.txt`, `evidence/os_pick_UA1176LN_R5_IN_OUT_0d25c84e.txt`, `evidence/os_pick_ALL_top_0dBFS_over.txt`, `evidence/audit4b.txt`, `evidence/audit4b_pots.txt`, `evidence/audit4b_ALL_1k.txt`, `evidence/audit4b_ALL_5k.txt`, `evidence/audit4b_pots_R12.txt`, `evidence/audit4b_pots_ALL.txt`, `evidence/cpu_product.txt`, `evidence/wrapper.txt`, `evidence/pluginval.txt`, `evidence/hph.txt`
- ACCEPT evidence/os_pick_ALL_top_0dBFS_over.txt sha256=228e5f8a78282b001a6cba1ee00c658bcf602da153b1d95cbdaa1768396b916c: nấc ALL ở mức đỉnh -19 dBu vượt ngưỡng nghe 2,0 dB ở 9391 Hz (tín hiệu bass và snare); năm nấc kia đạt. Thang chọn trên thẻ quyết định 27/12
- Trạng thái M2 (`93ad284`): runtime `dsp/source/gmk_dk_runtime.h` (`367904a8`) hạ CPU 8x `nl=12` xuống 78,30 % @ 48k / 81,05 % @ 192k (≤ 95 %) và `wrapper_check.py` xác nhận `JUCE callback alloc=0 free=0`. Lưu ý: bản thử `--linearize CR1,Q14,Q2,Q3,Q7,Q8,Q9` bị `os-pick` bác ở nấc ALL (+9,3 dB NMR), nên giữ `--linearize CR1,Q14,Q2,Q3,Q5,Q8,Q9`. Runtime 28/12: `e95fa308` (bộ giải khối, tinh chỉnh nghiệm nút); nấc ALL chạy 8x, năm nấc kia 2x (`--os-config R4=2,R8=2,R12=2,R20=2,OFF=2`)
- Phương án đã bỏ: giữ R4 (núm chết)

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| 8x đủ mạch (trước tối ưu) | R5 | 122 đến 329 % một kênh (bản R3) | `dk verify-cpp` CPU, 1 kHz, `work/logs/25132345_vcpp_try.log` | -142 dB trở xuống so với Python DK |
| 4x, hằng CR1 Q14 Q2 Q3 Q5 Q8 Q9 | R5 | stereo 29 / 36 / 64 / 80 % @ 48k (0,05 FS / 0,5 FS / clip / 15 kHz) | `os-pick --cpu-only` | os-pick: nấc ALL NMR +4,0 dB, trượt; năm nấc kia đạt |
| 8x, bộ hằng cũ (Q5 hằng, trước M2) | R5 | stereo 58 / 61 / 83 / 125 % @ 48k | `os-pick --cpu-only` (trước M2) | os-pick sáu nấc đạt, xấu nhất ALL -0,4 dB |
| 8x, M2 runtime, hằng CR1 Q14 Q2 Q3 Q7 Q8 Q9 (đã loại) | R5 | stereo 41,5 / 42,0 / 51,5 / 78,3 % @ 48k (81,05 % @ 192k) | `os-pick --cpu-only --dsp dsp`, `evidence/cpu_product.txt` | verify-cpp -131,2 đến -159,2 dB; **os-pick nấc ALL NMR +9,3 dB, trượt (loại, quay về hằng Q5)** |
| 8x, thẻ `2N3707` mới, bỏ Q8 khỏi hằng (đã loại 27/12) | R5 | 15 kHz 151,84 % @ 48k | `os-pick --cpu-only --dsp dsp` | nấc ALL NMR -10,0 dB, đạt; CPU trượt |
| 8x, thẻ `2N3707` cũ, hằng CR1 Q14 Q2 Q3 Q5 Q8 Q9 (đã thay 27/12) | R5 | 44 / 45 / 55 / 82 % @ 48k (15 kHz 84,22 % @ 192k) | `os-pick --cpu-only --dsp dsp`, `evidence/cpu_product.txt` | nấc ALL NMR -0,4 dB, đạt |
| 8x, thẻ `2N3707` National Process 07, hằng CR1 Q14 Q2 Q3 Q5 Q8 Q9 (đã thay 28/12) | R5 | 44 / 45 / 54 / 82 % @ 48k (15 kHz 83,74 % @ 192k) | `os-pick --cpu-only --dsp dsp`, `evidence/cpu_product.txt` | năm nấc -17,8 đến -32,4 dB, đạt; nấc ALL NMR +2,0 dB, ngoại lệ đã ký |
| ALL 8x, năm nấc kia 2x, cùng bộ hằng, runtime `e95fa308` (28/12, bản hiện hành) | R5 | 15 kHz: R4 20,13 % @ 48k, 38,33 % @ 192k; ALL 86,19 % @ 48k, 87,60 % @ 192k. Ngoài điểm đo của cổng, sin từ 10 kHz ở gần hoặc trên 0 dBFS đưa ALL lên 95 đến 124 % @ 48k | `os-pick --cpu-only --dsp dsp`, `evidence/cpu_product.txt` | os-pick 2x: R4 -3,5, R8 -3,8, R12 -6,9, R20 -2,6, OFF -2,3 dB, đạt; ALL 8x như dòng trên |
| như trên nhưng Q8 sống (thử 28/12, loại) | R5 | nấc ALL 15 kHz 104,38 % @ 48k, 105,86 % @ 192k | như trên | null ALL ở -19 dBu -60,9 dB, đạt; CPU trượt |
| 8x, thêm hằng Q10 | R5 | 49 / 50 / 65 / 95 % @ 48k | như trên | nấc ALL NMR +2,4 dB, trượt |
| 8x, thêm hằng Q7 Q10 | R5 | 35 / 36 / 46 / 73 % @ 48k | như trên | nấc ALL NMR +5,3 dB, trượt |

## Trả lại từ DSP

- 2026-12-26 · Input · bốn núm plugin đứng im vì 9 phần tử núm sống, giới hạn runtime là 8 → R5
- 2026-12-25 · Attack · núm quay ngược chiều máy thật → R4
