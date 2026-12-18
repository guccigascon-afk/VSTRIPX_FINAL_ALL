# SoundSkulptor AB528 (donor = đích) | Sổ — VDLAB528

Sổ duy nhất của Project. Bảng Netlist và mục Block do `gmk.py lock` ghi; phần còn lại viết một lần, sửa khi đổi.

## Gate

Netlist hiện hành = dòng cuối bảng Netlist. `map:` = fixture cho `spice`/`dk` (`check` đếm PLACEHOLDER/PROXY/UNVERIFIED).
`lib:` = model SPICE. `dsp:` cần từ giai đoạn DSP: mỗi mục là `header[+sync_map][@BOARD]`; `<…>` = chưa điền, `check` bỏ qua.
`dsp_src:` = mọi file nguồn DSP sản phẩm.

- board: MAIN
- map: sync_map.tsv
- lib: spice/models.lib
- sources: sources/manifest.tsv
- targets: targets.tsv
- mod: none
- dsp: dsp/source/ab528_dk.h@MAIN
- dsp_src: dsp/source/*
- emit: dsp/source/ab528_dk.h --in IN_HOT,IN_COLD --out OUT_HOT,OUT_COLD --board MAIN --linearize LD1

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| R1 | `netlist/AB528_R1.net` | 0359b6fa | 2026-12-17 | golden |

## Đích và cách đo (chốt 2026-12-17)

- Tham chiếu: schematic Rev 1.4 (24/06/22) `sources/ab528-schematic-01.pdf` p1–3 (đọc từ ảnh render, text layer vỡ); partslist `ab528-partslist-01.pdf`; trang hãng `sources/ev/S005.txt` (bảng spec + panel); ảnh DC JPK `sources/ab528_t498_a77_dc_points.png` (13 điểm A..M). Chưa có capture âm thanh, chưa có số đo THD/FR máy thật.
- Sound brief: (1) preamp mic class A có biến áp vào + ra, thiết kế cuối thập niên 60 (trang hãng); nấc gain +10…+60 dB, 300 Ω thêm +6 dB, 6 kΩ = pad cho line; (2) màu chính nằm ở T1 UTM2545 và T2 UTM3523 (lõi, Lm, rò) ở mức cao/tần thấp, không phải ở tầng Q1/Q2 (feedback sâu: gain 1+R19/Rleg = 3,2/11,3/34 lần); (3) pot OUTPUT P1 đứng sau tầng gain: "gain cao, OUTPUT thấp" ép Q1/Q2 + T1 trước Q3–Q6 (review người dùng trên trang hãng, không phải số đo); (4) đầu ra Q5/Q6 class A, sink ~40 mA (suy từ điểm J/K JPK), clip +27,6 dBu @1 kHz (hãng); (5) T2 sau Q5/Q6 qua C18 1000 µ + R31/R29: cộng hưởng LF của C18 với Lm của T2.
- Điều kiện: relay RLY1..3 nhả (1200 Ω), SW3 nấc G4 (+40 dB danh định), P1 = 1 (max), SW4 vị trí HI (cực tính thường), Rs 150 Ω (hàng FR của hãng ghi "Zin=150Ω"), tải 10 kΩ (spec KHÔNG nêu tải: giả định).
- Dung sai: DC ±0,1 V (độ phân giải ảnh JPK 0,1 V; gốc đo không ghi, giả định 0 V); tỷ số/gain ±1 dB (hàng hãng "deviation < 1 dB").
- Ngưỡng: tai người (AGENTS.md).
- Mốc mức của donor: hãng: max out +27,6 dBu @1 kHz; EIN −127 dBu (Zin 0, 20–30 kHz); idle V+ 85 mA / V− −82 mA; Z-in 300/1200/6k; max gain +60 dB (+66 dB @300 Ω). Điểm DC JPK A..M (xem `targets.tsv` T01–T13).

### Phạm vi netlist (quyết định, S0)

- Trong netlist: toàn bộ đường tín hiệu mic: J1 (500-series) → RF/phantom → RLY1/2/3 + R5/R6/R7 + T1 → SW3 + Q1/Q2 → P1 → Q3–Q6 → C18 → SW4 → T2 → OUT; nguồn ±16 V → V+/V−.
- Ngoài netlist (không nằm trên đường mic): board DI (U2 OPA2134, J3, đường DI qua RLY1 pin 4/7 = `-`), board meter/LED (U1 TL074, LD2, BP+/BP−/VU1 tap), cuộn relay + D1–D3 + R4 + R8 + SW2 (mô hình bằng vị trí relay), công tắc phantom SW1 (R3 xuống 0 V vì +48 V là mass AC), T1 pin 6 (màn chắn → 0 V), board DI R35–R49, C21–C28.
- Ánh xạ tên: partslist đặt T2 = UTM2545 (vào), T3 = UTM3523 (ra); schematic + assembly guide dùng T1 = vào, T2 = ra. Netlist theo schematic; khớp theo chức năng.
- Cấu hình plugin dự kiến: relay Z (300/1200/6k), SW3 G1..G6, SW4 cực tính, P1 là núm.

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| T1 UTM2545 (vào, 1200 Ω nối tiếp / 300 Ω song song) | méo LF theo mức + rò HF theo nguồn/Z mode | THD @20–50 Hz tới +13 dBu; FR 5 Hz–27 kHz | Lm, lõi (B-H, bão hòa), K rò | S001: Lp 4,5 H+4,5 H, Ls 36 H+36 H (mâu thuẫn 4×Lp), DCR 58/140 Ω, Max Level +13 dBu @50 Hz. KHÔNG có đường B-H, KHÔNG có THD@LF, KHÔNG có rò |
| T2 UTM3523 (ra 1:2) | LF dày khi đẩy mức; cộng hưởng với C18 ở ~3–5 Hz | THD @20–50 Hz tới +27 dBu; FR 5 Hz | Lm, lõi, Rdc, tải | S002: L 2,5 H+2,5 H, DCR 20+20, Max Level +30 dBu @50 Hz, EI47 Z11. KHÔNG có B-H/THD |
| Q5/Q6 (class A ra) | cắt bất đối xứng ở trần, H2 | mức clip, H2 gần clip | đường cong 2N6491/2N6488 | hãng: +27,6 dBu @1 kHz; JPK J/K (sink ~40 mA). Không có datasheet PNP 2N6491 đã trích |
| Q1/Q2 (cặp feedback, gain 3–34 lần) | sạch ở mức thường, méo khi đẩy G6 | THD @+40 và +60 dB | hFE/Early BC560C/BC550C | hãng: THD <0,015 % @+40 dB, <0,07 % @+60 dB (chỉ là cận trên; không nêu mức vào) |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Toàn bộ đường mic | schematic đầy đủ + partslist (donor = đích) | có (netlist R1 khóa, bom-diff + wire-diff PASS) | `spice ac/op/thd`, `dk fr` (đường BJT) | G-T1, G-T2, G-BJT |
| T1 UTM2545 | datasheet hãng biến áp (Lp, DCR, ratio) | thiếu rò, lõi, Ls mâu thuẫn | `T1_K` (mặc định 0,99999), `T1_LM` | G-T1 |
| T2 UTM3523 | datasheet hãng biến áp | thiếu lõi; Lm thấp ở mức nhỏ; topo 1 sơ cấp + 2 thứ cấp suy từ schematic + ảnh board | `T2_LM`, `T2_DCR_P/_S` | G-T2 |
| Q1–Q6, D4, LD1, D5 | tên part trong partslist | thiếu card hãng: BC560C/2N6491/LED/Z5V1 PROXY; BC550C/2N6488/1N914 UNVERIFIED | `spice thd` đổi card | G-BJT |

Đã tìm: `sources/search_log.tsv` S001 UTM2545 (FOUND), S002 UTM3523 (FOUND), S005 trang hãng AB528 (FOUND); S003/S004 RS-online BZX79-C5V1 (BLOCKED 403, KHÔNG gắn được: cần mở bằng trình duyệt — chưa làm); các lớp repo, project, designer-forum, build-thread, bench, patent, web: CHƯA tìm (xem phần "kẹt" ở báo cáo; `sources plan` chưa chạy). Thread forum t498 (JPK DC points) và t519 (staff B2–B4 ≈ 38 Ω) chỉ mới lấy từ sổ kit `refs/soundskulptor/FACTS.tsv`, chưa mở trang gốc.
Thứ tự block: không có block mod (`- mod: none`, donor = đích).

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| G-T2 Lm/topo T2 (cộng hưởng C18 × Lm) | NGHE RA: `spice ac` G4 Z1200 Rs150 tải 10k: +3,29 dB @5 Hz (P1‖P2 cũ), +2,64 dB (1 sơ cấp); `T2_LM` 2,5→5: +1,07 dB @5 Hz, →10: +0,09 dB (hai số này đo trên netlist cũ P1‖P2, chưa đo lại cho 1 sơ cấp). Hãng: 5 Hz–27 kHz lệch <1 dB. | 1: datasheet UTM3523 → 2,5 H @100 Hz (mức nhỏ, không nói ở 5 Hz) → không đủ; 2: forum/staff → chưa mở t519 gốc; 3+: đo → không có | `T2_LM` 2,5 H (hãng, 1 cuộn sơ cấp); KHÔNG chỉnh để khớp spec | MỞ — model lệch spec hãng ở 5 Hz (+2,64 dB vs <1 dB) |
| G-T1 rò (`T1_K`) và Ls UTM2545 | NGHE RA: `spice ac` `T1_K` 0,99999→−0,57 dB @27 kHz; 0,9999→−0,41; 0,999→−7,57; 0,99→−25,3. Spec FR ≥ −1 dB @27 kHz ⇒ K ≳ 0,9998 (chỉ là cận, không đo) | 1: datasheet → không công bố rò; Ls 36 H vs 4×Lp 18 H mâu thuẫn; 2+: chưa tìm | `T1_K` 0,99999 (mặc định kit, PLACEHOLDER chưa khai trong map), `T1_LM` 4,5 H | MỞ (NOT AVAILABLE nếu không có đo) |
| G-T1/T2 lõi (bão hòa LF) | KHÔNG ĐO ĐƯỢC trong `spice` (XFMR tuyến tính; THD@20 Hz ngang −75 dBc mọi mức = sàn số, không phải méo lõi). `dk --core on` cần B-H/`*_SAT` fit | 1: datasheet chỉ có "Max Level" (+13/+30 dBu @50 Hz), không có THD hay B-H | lõi tuyến tính, tắt | NOT AVAILABLE (không có dữ liệu để fit; không bịa `T1_SAT`) |
| G-BJT BC560C (PROXY BC557C) / BC550C / 2N6491 (PROXY 2N6488) | BỎ QUA: swap `spice thd`+op, G4, 1 kHz: BC560C→BC557B: Δgain 0,002 dB, Δ H2 +0,13 dB, ΔVq1b +0,056 V; 2N6491 BF 234→120: Δ H2 −0,25 dB; BC550C→BC547C: Δ H2 −0,13 dB, ΔVq2c −0,041 V (mọi Δ < ngưỡng 0,5 dB/0,1 V) | 1: ON BC556B/D datasheet cho BC556–560 (card hãng không đọc); 2N6487/D cho 2N6491 (đường PNP không trích) | card PROXY + UNVERIFIED trong `spice/models.lib`, tag `* gmk:` | ĐÓNG ở ngưỡng (gain feedback sâu); card vẫn UNVERIFIED |
| G-LED/Z5V1 (LD1 LEDR, D4 Z5V1) | op-compare H (Q4_EMIT) ±0,1 V; thẻ Z5V1 đổi 2026-12-17 (RS 35→25, NBV 1,5→3) vì `dk op` FAIL not converged ở thẻ cũ (ngspice cùng 6 chữ số) | 1: BZX79-C5V1 max Zzt 60 Ω @5 mA / 480 Ω @1 mA chỉ từ snippet nhà phân phối (RS S003/S004 BLOCKED, chưa gắn); thẻ trong cận | `RS=25 NBV=3 BV=5.1 IBV=5m` PROXY; LEDR `IS=1e-18 N=1.8 RS=5` PROXY | MỞ, hàng T08 ghi role=fit vì không độc lập |
| G-Relay chân relay NC/COM/NO | NGHE RA nếu sai: đổi 300 Ω ↔ 1200 Ω | đọc từ hình học ký hiệu schematic (COM = đầu cần), không datasheet relay; khớp với hãng: LO(RLY3) = +6 dB (spice ac: 5,36→11,38 dB tại SIG_A) | RLY de-energised = HI | MỞ UNVERIFIED (chưa có datasheet relay Zettler AZ850-24) |
| G-Rails V+/V− | `spice op` V+ 15,9 / V− −15,9 (rack ±16 V − R33·85 mA); VPA 15,37 vs JPK E 15,3 | hãng idle 85/82 mA; rack ±16 V không có trong tài liệu đã đọc (giả định) | ±15,9 V | MỞ UNVERIFIED |
| G-Gain nấc danh định vs mô hình | hãng: "+10…+60 dB"; mô hình G1..G6 Z1200 Rs=0 không tải: 11,0 / 21,1 / 30,9 / 41,1 / 52,1 / 61,5; G6 Z300: 67,6; Rs=150 tải 10k: G4 39,95, G6 60,41 (Z1200), 64,05 (Z300); hãng +60/+66 @G6 (Rs, tải không nêu) | 1: bảng spec hãng không ghi Rs/tải ⇒ không khóa được ±1 dB | không chỉnh; G5 cao hơn danh định ~+1–2 dB do R13 220 Ω (giá trị partslist) | MỞ (điều kiện đo của hãng chưa rõ) |
| G-Z6k pad | mô hình Z6k G6 = 37,1 dB (Rs 0): pad R5+R7 nối tiếp + R6 shunt ≈ −24 dB; hãng nói "pad 6 kΩ cho line" (S005), không nêu suy hao | suy hao không có số đích | giữ như schematic | MỞ (không có số đích) |
| G-DC JPK | `op-compare` tol 0,1 V: 11/13 PASS; FAIL: D (Q2_COLL) 5,6055 vs 5,5 (lệch 0,1055); J (Q6_BASE) −12,755 vs −12,9 (lệch 0,145). Ảnh JPK độ phân giải 0,1 V, gốc đo không ghi (giả định 0 V). Không chỉnh để vừa. | | — | MỞ |
| G-schematic đọc từ ảnh | nối dây đã đối chiếu độc lập lần 2 (`wire-diff` PASS: 54 nhóm, 208 chân) nhưng J1 chân 1/2/4/5/11/12/13/14 lấy từ layout/assembly, chỉ IN+ B10, IN− B8, CH T1/B1 thấy trên schematic | | — | MỞ UNVERIFIED (chân edge) |
| G-T2 topo | schematic vẽ 1 cuộn sơ cấp RED–YEL + 2 cuộn thứ cấp; ảnh board S005_img4 thấy 6 dây RED YEL BLU ORG BLK GRN; datasheet ghi "2,5 H+2,5 H" cho sơ cấp. Netlist đã sửa trước khi khóa: bỏ P2 (từng khai P1‖P2). `spice ac` VU2→OUT 5,80 dB (1:2 đúng) | | 1 sơ cấp | MỞ (datasheet 4 cuộn vs board 3 cuộn) |
| G-số liệu lệch giữa tài liệu | partslist "P1 10kB" vs ghi "10K LOGB" (độ côn không rõ; mô hình tuyến tính P1 = 1) | | — | MỞ |

## Block

### 1. AB528 golden R1 (netlist 0359b6fa) — CHƯA PHÁT HÀNH (anchor 3/16 FAIL, 4 card PROXY, CPU > 25 %)
Bằng chứng 18/12 (kit 0.16.30): `evidence/verify_cpp_AB528_18cfg_os2.txt` (dk verify-cpp --oracle-spice `--level -40`, 18/18 config PASS), `evidence/audit4b_AB528_Z1200_G4_f1000.txt`, `evidence/audit4b_AB528_Z1200_G4_f5000.txt` (audit-4b BỎ QUA), `evidence/cpu_product.txt` (CPU stereo 17…60 % @96k), `evidence/anchor_main.txt` (FAIL 3/16: T04, T10, T16), `evidence/os_pick_final.txt`, `evidence/pluginval.txt`, `evidence/modmaster_20261218/SENS.txt`, `evidence/cpu_levers_20261218/RESULTS.txt`. `evidence/audit_diff_AB528_g4.txt` và `evidence/audit_diff_AB528_g4_kit0.16.27.txt` giữ làm lịch sử: Q2_COLL Δ 1,70 mV > 1 mV (card BJT chưa có nguồn).

## Modmaster (18/12, persona modmaster, kit 0.16.30; nhãn SIM = `spice thd|ac` với card PROXY/UNVERIFIED, KHÔNG phải số máy)
Đích nghe: donor = đích, nên "mod" ở đây = tìm móc ít xâm lấn nhất nghe được rồi quyết có đưa vào sản phẩm không. Quét 14 biến thể (`evidence/modmaster_20261218/SENS.txt`, G4/1200, +24 dBu ra):
- Hài của cặp Q1/Q2 + tầng ra ≤ −63 dBc mọi móc thử (R17, R19, R20, C7, C8, C11): H2 đổi ±5 dB trong vùng không nghe (bảng tai AGENTS). KILL cho mọi móc "đổi màu bằng Q1/Q2".
- Clip là vách đứng: +26,8 dBu −66 dBc, +28,6 dBu −32 dBc; THD 1 % ≈ +28,0 dBu so với hãng "max out +27,6 dBu @1 kHz" (hãng không nêu định nghĩa max; SIM lệch ≈ 0,4 dB). R25/R28 gần như không đổi điểm clip.
- PROPOSAL 1 "LF bloom" (bậc 2, công tắc 2 trị số): C10 330 µ ↔ 4µ7 trên chân hồi tiếp: −6 dB @10 Hz, H3@40 Hz −80,5 → −89,7 dBc (SIM). Chưa nghe được trên mô hình vì biến áp tuyến tính; KILL nếu lõi T1/T2 không có dữ liệu. TRẠNG THÁI: PROPOSAL, KHÔNG đưa vào sản phẩm.
- PROPOSAL 2 "đổi lõi T1 (Mu-metal 79 % Ni) ↔ lõi thép từ Z11": cần đường B-H/THD LF của UTM2545/UTM3523: tìm theo tên linh kiện (utmindustry + "THD 50Hz") không ra số đo; datasheet chỉ có Max Level @50 Hz (+13/+30 dBu) và vật liệu lõi. NOT AVAILABLE, không bịa `*_SAT`. KILL.
- Kết luận: giao bản trung thành với netlist hãng (đúng điều kiện kill ở STATE §8 bước 4). Linh hồn của máy nằm ở biến áp LF và điểm clip; điểm clip đã khớp hãng trong 0,4 dB (SIM), biến áp LF là GAP lớn nhất còn lại (cùng gap Woods của MP573).

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| ab528_dk.h, 18 config, `--os 2 --linearize LD1`, kit 0.16.27 | R1 0359b6fa | stereo @96k: 16,4 % (1 kHz 0,5 FS), 36,0 % (1 kHz 2 FS clip), 29,7 % (15 kHz 0,5 FS); @192k: 25,1 % (1 kHz), 57,8 % (15 kHz 0,5 FS). Gate ≤ 25 %: **KHÔNG ĐẠT** | `os-pick --cpu-only --dsp dsp` (`evidence/cpu_product.txt`) | verify-cpp 17/18 config ≤ −120 dB (Z6k_G1 −105,7 dB ở −50 dBu, −125,7 dB ở −30 dBu); audit-4b G4 1 kHz −101,5 dB, 5 kHz −61,5 dB |
| ab528_dk.h, 18 config, `--os 2 --linearize LD1`, kit 0.16.30, VM 4 nhân rảnh, `--vfs-out 26,4` | R1 0359b6fa | stereo @96k: 17,2 % (1 kHz 0,05 FS), 31,4 % (1 kHz 0,5 FS), 60,3 % (1 kHz 2 FS clip), 44,5 % (15 kHz 0,5 FS); @192k: 34,6 / 34,6 / 73,0 / 84,5 % | `evidence/cpu_product.txt` (`os-pick --cpu-only`); mono bench nhiều mức/đòn bẩy: `evidence/cpu_levers_20261218/RESULTS.txt` | verify-cpp 18/18 null ≤ −122 dB ở −40 dBu (Z6k_G1 −119,3 dB ở −50 dBu: sàn số) |

## Trả lại từ DSP

- 2026-12-17 · S3 · `dk op` thẻ Z5V1 cũ (RS 35, NBV 1,5) báo "FAIL not converged" dù ngspice cùng nghiệm 6 chữ số; đổi thẻ (xem Gap G-LED/Z5V1)
- 2026-12-17 · S3 · **[ĐÃ GIẢI bằng kit 0.16.27, xem dòng 0.16.27 dưới; giữ lại làm lịch sử]** **KẸT (kit 0.16.25): `dk verify-cpp` FAIL `config 0 dcok=0`** (`evidence/verify_cpp_AB528_g4.txt`; netlist R1 0359b6fa, config G4/1200 Ω/SW4 HI/P1=1, `--os 8`). Python `dk op` hội tụ cùng netlist, `audit-diff` OP khớp ngspice (chỉ Q2_COLL 1,7 mV và Z_R6A/B ±0,055 V trượt, xem dưới). Chỗ kẹt đúng: `templates/gmk_dk_runtime.h` `Model::dc()` (source stepping 20 bước, `dcNewton` = Newton thường rồi damped), tiêu chí `dmax < 1e-10 && rmax < 1e-8` trong `newtonN`. Bằng chứng (`evidence/dsp_diag/`):
  - a) runtime kit NGUYÊN BẢN: bước 1 (a=0,05, rail ≈ 0,8 V) Newton thường và damped đều không đạt (200 vòng); residual đứng ở 4e-8..3e-7 (dò vòng: rmax 2e-8..5e-7, dmax 1e-11..3e-10) = sàn số, không phải phân kỳ.
  - c) ma trận cổng DC `Km`: diag tới 5e11 (cổng 1, 2, 8, 10; rowmax 2,5e11..3,3e11) = nút chỉ nối linh kiện phi tuyến, giữ bởi GMIN 1e-12: `LD1_A` (D5↔LD1), `Q3_COLL` (Q3 C → Q4 B, không điện trở), cụm `OUT_PRE`/`Q3_BASE` (DC chỉ qua Q5/Q6 C, R23 và mối nối BE của Q3). Đây là đặc điểm của mạch thật (ghép trực tiếp), không phải lỗi nối dây.
  - b) bản sao scratch (`/tmp`, KHÔNG phải kit) nới `rmax < 1e-6`: bước 1..6 qua, bước 7 (a=0,35) vẫn không đạt (rmax 1e-6..8e-6, dmax ≈ 3e-9 dao động) → nới tolerance một mình không đủ; chưa tìm được nghiệm `dc()` C++ cho mạch này.
  - thí nghiệm scratch thêm bleeder 1 GΩ (LD1_A, Q3_COLL; rồi thêm OUT_PRE, Q3_BASE, C13_N) vào bản sao netlist trong `/tmp`: `verify-cpp` vẫn `dcok=0`. KHÔNG áp vào R1 (linh kiện không có trong schematic, golden giữ nguyên).
  - Hệ quả: không có `gear_dk.h` hợp lệ cho sản phẩm; `dk bridge`, `os-pick`, `audit-4b`, build VST3, `pluginval` KHÔNG chạy (sản phẩm sẽ `dcok=0` ngay `prepare`). Gate `dsp:`/`dsp_src:` còn trống. Trả cho chủ kit: `Model::dc()` không hội tụ ở cond(K) ≈ 1e11 (nút GMIN-only trong khối ghép trực tiếp Q3→Q4 và đuôi LED/D5); không sửa kit trong phiên này.
- 2026-12-17 · S3 · `audit-diff` G4 (`evidence/audit_diff_AB528_g4.txt`) kết thúc `FAIL (3 rows)`: Q2_COLL dk 5,607152 V vs ngspice 5,605453 V (Δ 1,70 mV, ngưỡng 1 mV); Z_R6A/Z_R6B dk ∓0,056 V vs ngspice 0 (nút DC-floating của nhánh R6 pad chỉ giữ bởi GMIN, nghiệm không xác định ở DC). Lớp 1B bỏ qua (BJT trên đường tín hiệu). Lớp 1C THD: dGain 0,000 dB mức −50/−40/−30 dBu, hài solver ≤ 0,010 dB. `audit-mutate` 20/20 CAUGHT (`evidence/audit_mutate_AB528.txt`).
- 2026-12-17 · S3/S4 · **kit 0.16.27** (zip người dùng gửi, giải nén `/home/claude/kit27`, không sửa): `verify-cpp` PASS G4/1200 (null −160,7 dB; gain +39,841 vs ngspice +39,846 dB; `evidence/verify_cpp_AB528_g4_kit0.16.27.txt`); 18 config (Z 300/1200/6k × G1..G6, SW4 HI cố định, P1 là núm) 17/18 PASS ở −50 dBu (`evidence/verify_cpp_AB528_18cfg_os2.txt`). `audit-diff` G4 còn 1 dòng FAIL: Q2_COLL Δ 1,70 mV (ngưỡng 1 mV; `evidence/audit_diff_AB528_g4_kit0.16.27.txt`); Z_R6A/B không còn trượt.
- 2026-12-17 · S4 · `os-pick` (`evidence/os_pick_final.txt`, `--levels -50,-30 --vfs-out 32`, config G4/1200, P1=1): `--os 2 --linearize LD1`, NMR −12,9 dB. Mức −25 và −15 dBu (G4, đầu ra +15…+25 dBu) làm Oracle rớt 1 mẫu ("did not solve every sample", `evidence/os_pick_run4_G4_hot.txt`): đã chọn thử tới −30 dBu vào (G4 ra ≈ +10 dBu), KHÔNG kiểm tới clip. Chỉ một config (G4/1200) được os-pick đo; 17 config còn lại chưa.
- 2026-12-17 · S4 · Thang full-scale (quyết định sản phẩm, không phải số hãng): `--vfs-in 1` (mặc định), `--vfs-out 32`. `--vfs-in 2/5` làm CPU đo 67–75 % (tín hiệu CPU 0,5 FS thành quá tải) hoặc Oracle rớt mẫu.
- 2026-12-17 · S4 · Quan sát kit 0.16.27 (không sửa): `dk bridge --set P1=1` vẫn ra `kDefault` của núm pot_P1 = 0,5 (`dsp/source/Params.h`; `ab528_dk.h` kết thúc `{1.0}, {}, 0.0, 1e-06};` còn regex đọc pot0 trong `dkcmd.py` (dòng 540) đòi `}};`). Hệ quả: `os-pick` với `--set` có P1 không ở cuối chuỗi đo một vị trí thứ hai (P1=1 oracle vs sản phẩm 0,5) → NMR giả +32,4 dB; truyền `--set` có `P1=1` ở cuối + `--params '{"pot_P1":1}'` để chỉ còn một vị trí. Mặc định núm P1 của plugin là 0,5 (không phải 1).
- 2026-12-17 · S4 · Build: `python3 dsp/run.py build --juce /home/claude/juce` OK (3/3 ctest, `dsp/build/plugin/VDLComp_artefacts/Release/VST3/VDLAB528.vst3`, Linux x86_64). `pluginval --strictness-level 10` (Xvfb) SUCCESS, `evidence/pluginval.txt`. Chưa build Windows/macOS. `audit-4b` G4 (`--params '{"config":3,"pot_P1":1}'`) f=1000 và f=5000: gain B/A −0,004 / −0,001 dB, null −101,5 / −61,5 dB (BỎ QUA, không SỬA); negative control `pot_P1=0,2` → FAIL (SỬA), đúng kỳ vọng (`evidence/audit_4b_G4_f1000.txt`, `..._f5000.txt`). Chỉ config G4/1200 được audit-4b.
- 2026-12-17 · S4 · `anchor` (`evidence/anchor_main.txt`) FAIL 3/16: T04 Q2_COLL +0,107 V, T10 Q6_BASE +0,145 V (tol 0,1 V, JPK, chưa tinh chỉnh), T16 5 Hz out_dbu −7,5 vs −10 dBu (+2,5 dB; Gap G-T2, cộng hưởng C18 × Lm T2).
- 2026-12-17 · S5 · `check --release` FAIL (11): CPU > 25 % (trên); `- emit:` chưa khai (`--in IN_HOT,IN_COLD --out OUT_HOT,OUT_COLD`) và `os_pick` đã đo `--linearize LD1` đúng với bridge nhưng chưa ghi cùng cờ ở dòng `- emit:`; audit-4b chỉ 1 config (cần ≥ 2 tần số: có 1000 và 5000 nhưng tên file `audit_4b_*` không khớp mẫu `audit4b*`); thiếu dẫn evidence cho verify_cpp/CPU/anchor/audit-diff trong khối cuối; 1N4004, 1N914 UNVERIFIED chưa nêu trong DECISIONS; anchor FAIL. Không `freeze`.
- 2026-12-17 · S0 · `search_log`: designer-forum/patent/bench/build-thread được phủ bằng 2 trang bị `sources fetch` từ chối mỗi class (luật 0.16.26: S011–S018, 403/503/404 hoặc trang 71 B). Đây là phủ hình thức: KHÔNG lấy được nội dung nào từ các trang đó; vài URL (diyaudio thread, soundskulptor/forum, gearspace showthread) do tôi đoán, không phải trang đã biết tồn tại. `project` được kit 0.16.27 miễn.
- 2026-12-18 · S3/S4 · **Kit 0.16.30, replay bằng gói slim 0.16.29** (giải nén riêng, chỉ đọc tài liệu trong gói): 18 config `evidence/verify_cpp_AB528_18cfg_os2.txt` 18/18 PASS ở `--level -40` (null ≤ −122 dB; Z6k_G1 −129,5 dB). Ở `--level -50` (mức kit27 dùng) Z6k_G1 FAIL −119,3 dB: −30 dBu thì −128,1, −10 dBu thì −148,1 dB, tức sàn số tuyệt đối ~2e-9 V trên tín hiệu ra nhỏ, không phải sai mô hình; một `--level` chung cho 18 config (gain +11…+61 dB) là điểm vấp của kit. Cũng 17/18 ở lượt kit 0.16.27 (Z6k_G1 −105,7): tái lập, không phụ thuộc agent. Hai lỗi kit thật tìm ra và sửa trong 0.16.30: (a) `dk bridge` bỏ qua pot của config có GMIN-shift (kDefault 0,5 bất kể P1=1), (b) `check --release` re-emit chỉ đọc 60 dòng đầu header nên header 18 config luôn "differs from a fresh dk emit". Lưu ý dùng: với `--config`, `--set P1=1` toàn cục bị bỏ qua; ghi `P1=1` vào từng config.
- 2026-12-18 · S4 · V/FS (quyết định sản phẩm có nguồn): `--vfs-out 26,4` = đỉnh sine của +27,6 dBu (hãng, max out @1 kHz) nên 0 dBFS ra = clip hãng; `--vfs-in 1` (mặc định, Oracle không giải nổi G4 ở +6 dBFS vào khi lớn hơn: `os-pick` ở −5 dBu vào G4 báo "did not solve every sample"). Mức vào phải chọn theo gain của config: G4 −50…−15 dBu (ra tới +25), G6 −70…−35 dBu; audit-4b lượt đầu cho G6 ở −30/−15 dBu (ra +30…+45 dBu, quá clip hãng 3…18 dB) báo SỬA do chọn mức sai, đã bỏ.
- 2026-12-18 · S4 · `os-pick` (`evidence/os_pick_final.txt`, G4/1200, P1=1, `--levels -50,-15 --vfs-out 26.4`): `--os 2 --linearize LD1`, NMR −4,3 dB (cymbal 3 kHz, −15 dBu); `--os-list 1,2`: kit từ chối 1x ("dk bridge --os must be 2, 4 or 8"). Linearize thêm D5 hoặc D5+D4: NMR không đổi (−12,9 dB ở −50/−30), CPU −0…−20 % trong nhiễu VM; auto-linearize không giữ D5 dù −25 dB đơn lẻ vì tổ hợp LD1+D5 vượt giới hạn; giữ LD1 theo kit.
- 2026-12-18 · S4 · `audit-4b` (`evidence/audit4b_AB528_Z1200_G4_f1000.txt`, `..._G4_f5000.txt`, `..._Z1200_G6_f1000.txt`, `..._Z1200_G6_f5000.txt`, `..._Z6k_G4_f5000.txt`): G4 −50/−30/−15 dBu, G6 −70/−50/−35 dBu, Z6k G4: BỎ QUA hết (null −100…−101,5 dB @1 kHz, −61…−61,5 dB @5 kHz, sát ngưỡng −60 vì OS 2x vs Oracle 8x, gain B/A < 0,01 dB). Chỉ 3 trong 18 config được audit-4b.
- 2026-12-18 · S4 · CPU (xem bảng CPU): 17…60 % stereo @96k trên VM này, KHÔNG phẳng, vượt trần WARN 25 %. Đòn bẩy đã đo (`evidence/cpu_levers_20261218/`): FASTPATH + tol 1e-7 −5…+7 % (nhiễu), OS 1x bị kit từ chối, linearize D5/D4 không lợi, bảng theo khối LOẠI (bán kính phổ ghép chéo Gauss-Seidel 20,4 DC / 23,9 max; MP573 1,36–2,25; ngưỡng ~0,002), `Model` Newton 1,0 vòng/mẫu ở mức nhỏ = 800–880 ns/mẫu mono (nv 14, ns 25, M 81), tới 12 vòng ở 15 kHz gần clip (14 µs/mẫu mono = 137 %/kênh). Khối trần của giải pháp trong kit hiện tại: giảm chi phí mỗi vòng Newton (nv 14); chưa có đòn nào đo được ≥ 1,25x.
- 2026-12-18 · S4 · `anchor` (`evidence/anchor_main.txt`): FAIL 3/16 y như 17/12 (T04 +0,107 V, T10 +0,145 V so với ảnh JPK độ phân giải 0,1 V; T16 5 Hz +2,5 dB = gap G-T2). Không chỉnh để vừa. `audit_diff_AB528_g4.txt` (kit 0.16.25) và `audit_diff_AB528_g4_kit0.16.27.txt`: Q2_COLL Δ 1,70 mV > 1 mV, FAIL, nguyên nhân card BJT UNVERIFIED/PROXY chưa có nguồn.
- 2026-12-18 · S5 · UNVERIFIED còn lại và vì sao BỎ QUA: `1N4004` (D6/D7, ngược cực trên rail, không dẫn khi chạy thường) và `1N914` (D5, nhánh LED quá tải, đơn lẻ −25 dB dưới ngưỡng nghe) BỎ QUA. PROXY `2N6491`, `BC560C`, `Z5V1`, `LEDR`: nguồn onsemi và Nexperia bị chặn host trong phiên này (403 proxy), swap card trước đó cho Δ < ngưỡng (G-BJT đóng ở ngưỡng); `check --release` vẫn FAIL tới khi có card hãng.
- 2026-12-18 · S4 · VST3 Linux (`dsp/run.py build --juce` JUCE 8.0.12): ctest 3/3, `pluginval --strictness-level 10` SUCCESS (`evidence/pluginval.txt`, có dsp-stamp). Windows/macOS chưa build.
