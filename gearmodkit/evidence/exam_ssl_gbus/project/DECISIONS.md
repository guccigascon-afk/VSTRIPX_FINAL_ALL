# Gyraf GSSL (Rev #9/#11) → SSL 4000 G-Series Bus Compressor (R4) | Sổ

Sổ duy nhất của Project. Bảng Netlist và mục Block do `gmk.py lock` ghi; phần còn lại viết một lần, sửa khi đổi.

## Gate

- board: MAIN
- map: sync_map.tsv
- lib: spice/models.lib
- sources: sources/manifest.tsv
- schematic: gyraf_ssl_sch
- mod: none
- family: SSL 4000 G-Series Bus Compressor, Gyraf Audio GSSL
- bom_args: sources/BOM.csv --ignore-file sources/scope.tsv
- op_args: NONE Gyraf ssl.pdf Rev #9/#11 does not print DC test-point voltages (only +/-15V audio and +/-12V sidechain rails, verified in sync_map.tsv)
- dsp: dsp/source/ssl_gbus_dk.h@MAIN
- emit: dsp/source/ssl_gbus_dk.h --in IN --out OUT --linearize U1A,U2A,U2B,U3A,U3B,U3C,U3D,U4A,U4B,U5A,U5B,U6A,U7A,U7B
- targets: targets.tsv
- dsp_src: dsp/source/*

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| R3 | `netlist/SSL_GBUS_R3.net` | 9f6930cb | 2026-12-28 | golden |
| R4 | `netlist/SSL_GBUS_R4.net` | 5c077e03 | 2026-12-28 | R3 |

## Đích và cách đo (chốt một lần)

- Tham chiếu: `gyraf_ssl_sch` (Gyraf Audio `ssl.pdf` Rev #9 06-2013 schematic & Rev #11 01-2013 PCB overlay); THAT DN127 (`DBX202C` `-50 mV/dB`); SSL 4000 G-Bus published spec (20 Hz–20 kHz ±0.5 dB, Ratio 2:1 / 4:1 / 10:1, Attack 0.1–30 ms, Release 0.1–1.2 s / Auto).
- Sound brief: Nén bus stereo feedback kiểu SSL 4000 G-Bus "glue" (R3 rebuild): vòng hồi tiếp Sidechain VCA (`U_SC_VCA DBX202C` + `U6 TL071` I-to-V), bộ tách sóng true-RMS Blackmer 3-BJT (`Q1-Q3`, `U3 TL074`, `R_MIN=10MEG`) qua đệm `2.048x` (`U4A`), mạng tỷ số hồi tiếp thực (`U4B`: `820k/402k/100k` → độ dốc `0.48 / 0.75 / 0.90` tại `RV1=0.164`), đệm Threshold (`U5A TL072A`) và đệm `CV_ENV` release (`U5B TL072B` → chấm dứt tải `50k` kéo tụt release `4.5×`, release đo được ở `evidence/timing_r4.txt`). Sạch và phẳng dưới ngưỡng (unity gain 20 Hz–20 kHz ±0.5 dB, THD ≤ 0.5%).
- Điều kiện: `RV1` (Threshold 50k LIN, 0..1 = -20..+20 dBu), `RV2` (Makeup 50k LIN, 0..1 = 0..+20 dB), `SW_R2A/B` & `SW_R4A/B` (Ratio 2:1 / 4:1 / 10:1); Attack nấc panel `1 ms` (`R_ATK=8.2k`, `C_REL=0.47u`), Release nấc panel `0.1 s` (`R_REL=180k`, `C_REL=0.47u`, buffered bởi `U5B` → `tau63 ≈ 82 ms`). Auto Dual-RC (`SSL_GBUS_R4_AUTO.net`: `91k||0.47u + 750k||6.8u`).
- Mốc mức của donor: ±15V audio (`7815`/`7915`), ±12V sidechain (`78L12`/`79L12`); unity gain `15k/15k` qua `DBX202C` khi `EC=0 V`; `RV1=0.75, RV2=0` dưới ngưỡng ở `-20 dBu` (gain ≈ `0.0 dB`, THD ≤ `0.5%`); `RV1=0.164, RV2=0` trên ngưỡng cho đủ 3 tỷ số `2:1 / 4:1 / 10:1`.
- Thời gian ở các nấc vẽ trên `ssl.pdf` p.1 (Attack 820R/2K7/8K2/27K, Release 180K/270K/1M2, Auto): `evidence/timing_r4.txt`. Attack nhanh có quá độ vọt quá mức rồi về trong khoảng 160 ms, có sẵn từ R3.

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| Main & SC VCA (`U_VCA`, `U_SC_VCA` `DBX202C`) | Luật nén feedback log tuyến tính `-50 mV/dB`, giữ sạch dưới ngưỡng | Gain vs `EC`, THD @ -20 dBu | `EC_MV=-50e-3`, `R_IN=15k`, `U6 TL071` I-to-V | THAT DN127 (`ds_that_dn127`), Gyraf `ssl.pdf` p.1 |
| Blackmer RMS (`Q1-Q3`, `U3 TL074`) | Cảm giác nén RMS chặt ("bus glue"), không bounce ở mức thấp | `V(CT)` vs mức `-24..+18 dBu`, `R_MIN=10MEG` | `2N3904`, `1N4148`, `TL074` DIP-14 | US3681618A, Gyraf `ssl.pdf` p.1 |
| Buffered Ratio & Timing (`U4`, `U5 TL072`, `SW1/3/4`) | Độ nảy transient (Attack/Release thật, không sụt tải) & độ dốc Ratio thực `2:1/4:1/10:1` | `tau63_atk`, `tau63_rel`, `gr_db` @ `0/+12/+18 dBu` | `U5A/U5B` followers, `820k/402k/100k`, `R_ATK/R_REL` | Gyraf `ssl.pdf` p.1–2 (`sources/scope.tsv`), issue #62 |
| Sidechain Topology | Mono kép, không có nút `SC_LINK` | - | Thuần Blackmer RMS 3-BJT | không |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Input/Output (`U1 NE5534`, `U2 NE5532`) | Đầy đủ trên `ssl.pdf` p.1 | Khớp 1:1 tầng đơn kênh | `IN`, `OUT` | không |
| Main & SC VCA (`U_VCA`, `U_SC_VCA` `DBX202C`) | `ssl.pdf` p.1 (`DBX202`) | Dùng `.MODEL DBX202C` trong `audio_std.lib` + `U6 TL071` | `U_VCA`, `U_SC_VCA`, `EC` | không |
| Sidechain RMS (`B_BLACKMER_RMS`) | `ssl.pdf` dùng `THAT2181` + `TL074` | Dựng rời 3-BJT `2N3904` (`R_MIN=10MEG`) + `2.048x` không `.subckt` | `U3` (`TL074`), `U4A` | không |
| Buffered Threshold/Release (`U5 TL072`) | `U5A` đệm `V_THR`, `U5B` đệm `CV_ENV` | Khắc phục sụt tải `50k` ở R2 | `V_THR_BUF`, `CV_ENV_BUF` | không |
| Attack/Release/Ratio (`SW3`/`SW4`/`SW1`) | `ssl.pdf` p.1–2 đủ trị số | Ratio `2:1/4:1/10:1` (`820k/402k/100k`); Attack `0.1–30 ms` & Release `0.1–1.2 s` / Auto Dual-RC | `SW_R2A/B`, `SW_R4A/B`, `R_ATK`, `R_REL` | không |

Đã tìm: Gyraf `ssl.pdf` Rev #9/#11 (`gyraf.dk`), SSL 4000 G-Bus spec (`solidstatelogic.com`), THAT DN127 (`thatcorp.com`), TI `TL074`/`TL072`/`TL071` datasheets (`ti.com`), David Blackmer patent `US3681618A` (`patents.google.com`). Chi tiết ở `sources/search_log.tsv`.
Thứ tự block: 1. `MAIN` (toàn mạch audio + feedback sidechain VCA + Blackmer RMS + buffered ratio/timing) — mạch phẳng không `.subckt`.

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| `DBX202C` (`EC_MV=-50e-3`) | `spice ac --sens 20%` + `ear` BỎ QUA dưới ngưỡng; `spice gr` kiểm nén | 1: THAT DN127 → `-50 mV/dB` | `audio_std.lib` (`UNVERIFIED src=ds_that_dn127`) | đóng |
| `TL074`/`TL072`/`TL071`/`NE5534`/`NE5532` | `spice ac --sens 20%`: BỎ QUA (phẳng 20 Hz–20 kHz) | 1: TI datasheets → `A0`, `GBW`, `SR` | `audio_std.lib` (`UNVERIFIED`) | đóng |
| `2N3904` / `1N4148` | `spice gr` + `ear` BỎ QUA dưới ngưỡng; hội tụ `-24..+18 dBu` | 1: Onsemi/Vishay SPICE models | `audio_std.lib` (`UNVERIFIED`) | đóng |

## Block

### R3 · MAIN — PASS (netlist R3 9f6930cb, golden)

- Kết quả: `bom-diff` PASS (99 BOM refs / 73 netlist instances / 0 mismatches / ignored=26), `lvs` PASS (`evidence/netgen.txt`: Circuits match uniquely), `audit-mutate` PASS (20/20), `audit-diff` PASS (`evidence/audit_diff.txt`: DC OP `<= 0.0029 mV`, FR `0.00000 dB`, THD `dGain <= 0.0010 dB / max dH <= 0.020 dBc`), `anchor` PASS (`evidence/anchor_main.txt`: 12/12 holdout rows `M1-M4, C1-C6, T1-T2`, `fails=0`), `verify-cpp --oracle-spice` PASS (`evidence/verify_cpp.txt`: null `-220.29..-256.29 dB`, ngspice gain diff `0.0003 dB`, max harm diff `0.00 dB`), `cpu_product` (`evidence/cpu_product.txt`, seal `4e1381a1e8e03eb0`), `audit-4b` PASS (`evidence/audit4b.txt`: 3 configs × 2 freqs × 3 levels, negative control rejected), `audit-4b pots` PASS (`evidence/audit4b_pots.txt`: `RV1=1, RV2=1`), `wrapper` PASS (`evidence/wrapper.txt`: `PLUGIN = ENGINE to the last bit`, `alloc=0 free=0`, `DAW TORTURE: clean`), `pluginval --strictness-level 10 --skip-gui-tests` SUCCESS (`evidence/pluginval.txt`), `ab_sidechain_link` (`evidence/ab_sidechain_link.txt`: dual-mono, no `SC_LINK`), `r3_timing_0p1ms_auto` (`evidence/r3_timing_0p1ms_auto.txt`: `0.1 ms` attack 120 ms window settled `16.71 dB` at 80/100/115 ms; fixed releases `84.3/283.6/545.0/1073.5 ms`; Auto Dual-RC `tau_slow=4.10 s` at coarse `2e-2` max step).

- Các file bằng chứng R3 nói trên nằm ở commit `3a86eee`; bản hiện tại trong `evidence/` là của R4.

### R4 · MAIN — PASS (netlist R4 5c077e03, từ R3)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| C_CV_FB | — → 100p | added | ssl.pdf p.1, tụ hồi tiếp 100P tầng CV TO VCA'S |
| C_SCV_FB | — → 100p | added | ssl.pdf p.1, 100P tầng CV TO SC.CTRL |
| C_SCV_LP | — → 100n | added | ssl.pdf p.1, 100n ở CV TO SC.CTRL |
| D3 | 1N4148 → 1N4148 | A: CV_RAW→CV_NEG; K: CV_POS→CV_RAW | đảo chiều như điốt "C" ở ssl.pdf p.1: đường bao đi âm |
| RV1 | 50k → 50k | LO: 0V→N_THR_LO | chân dưới về N_THR_LO để hết hành trình là -20 tới +20 dB (ssl.pdf p.2) |
| RV2 | 50k → 50k | HI: N_MK_LO→V12P | MAKEUP nối +12V xuống đất như ssl.pdf p.1 |
| R_ATK | 8.2k → 8.2k | 1: CV_POS→CV_NEG | theo D3 đảo chiều |
| R_CV_FB | — → 100k | added | ssl.pdf p.1, 100K tầng CV TO VCA'S |
| R_CV_IN | — → 100k | added | ssl.pdf p.1, 120K* (ghi chú: 100K cho DBX2150) |
| R_CV_OUT | — → 100 | added | ssl.pdf p.1, 100R |
| R_CV_SUM | 1k → — | removed | bỏ: 1k giữ chặt EC nên Makeup chỉ đổi 0,135 dB |
| R_EC_GND | 100k → — | removed | bỏ: không có trên sơ đồ |
| R_MK_SUM | 100k → 1.2MEG | 2: EC→U7A_M | +12V x 100k/1.2M = 1,0 V = 20 dB như mặt máy; 620K trên sơ đồ cho 38,7 dB ở -50 mV/dB |
| R_MK_TOP | 550k → — | removed | bỏ: núm nối thẳng +12V |
| R_RAT_M | 10k → 10k | 1: V_THR_BUF→V_SC_6P1 | đổi hai đầu vào U4B để đường bao đi âm |
| R_RAT_P | 10k → 10k | 1: V_SC_6P1→V_THR_BUF | đổi hai đầu vào U4B để đường bao đi âm |
| R_SCV_FB | — → 100k | added | sơ đồ 56K; 100k để hai VCA cùng độ dốc, giữ tỉ số nén của R3 |
| R_SCV_IN | — → 100k | added | ssl.pdf p.1, 100K |
| R_SCV_OUT | — → 100 | added | ssl.pdf p.1, 100R |
| R_THR_BOT | — → 221k | added | nâng chân dưới lên trên mức nghỉ 1,016 V của V_SC_6P1 |
| R_THR_TOP | 250k → 2.1MEG | — | đầu trên của núm ở mức ngưỡng +20 dBu (1,37 V) |
| U7 | — → TL072 | added | ssl.pdf p.1, TL072 hai tầng cộng CV |
| U_SC_VCA | DBX202C → DBX202C | ECP: EC→EC_SC | ssl.pdf p.1: VCA sidechain nhận CV TO SC.CTRL, không nhận Makeup |

- Hai lỗi của R3 đã sửa: Makeup chỉ đổi 0,135 dB (nay 0, +10, +20 dB ở RV2 = 0, 0,5, 1); Threshold dưới nửa hành trình làm tắt tiếng dù không có tín hiệu (nay -20 tới +20 dBu, `EC` gần 0 khi không có tín hiệu). Nguồn: `ssl.pdf` p.1-2 và trang của Gyraf (`sources/search_log.tsv` S002: makeup cộng vào CV của VCA chính, threshold vào sidechain, "0 to 20dB", "-20 to +20dBm").
- Lỗi thứ ba, ở DSP: R3 tuyến tính hoá `U4B` tại núm RV1=0.75, nơi op-amp này bão hoà khi không có tín hiệu, nên độ lợi gần 0 và plugin R3 không nén ở 4:1 và 10:1 (audit-4b, 4:1, RV1=0.58, +10 dBu: +16,4 dB so với mạch). R4 tuyến tính hoá `U4B` tại điểm nghỉ chưa bão hoà: config R10 lấy RV1=0.0 (`CV_RAW` = 8,44 V), R2 và R4 lấy RV1=0.25. Để `U4B` phi tuyến thì đúng như nhau nhưng 15 kHz tốn 95 % CPU thay vì 75 %.
- Khác sơ đồ, có chủ ý: Threshold vào `U4B` thay vì qua 220K vào `U7B` (bộ dò R3 là loga nên dịch ngưỡng tương đương); `R_MK_SUM` 1.2M thay 620K để đúng 20 dB trên mặt máy; công tắc bypass "E" và đồng hồ không dựng.
- Kết quả: `bom-diff` PASS, `lvs` PASS (`evidence/netgen.txt`, bản đọc lần hai do người kiểm độc lập dựng), `audit-mutate` 20/20 (`evidence/audit_mutate.txt`), `evidence/audit_diff.txt`, `evidence/anchor_main.txt` (19/19), `evidence/verify_cpp.txt`, `evidence/audit4b.txt`, `evidence/audit4b_pots.txt` (RV1=0, RV2=1), `evidence/wrapper.txt`, `evidence/pluginval.txt`, `evidence/cpu_product.txt`, `evidence/timing_r4.txt`.
- Giới hạn: 0 dBFS = 1 V (-0,8 dBu) như R3, nên nửa trên của Threshold chỉ có tác dụng khi tăng Drive.
- Giới hạn: tầng ra `U1`, `U2` tuyến tính trong DSP nên không cắt đỉnh như mạch khi ngõ ra vượt khoảng +20 dBu. Ở 4:1, RV1=1, RV2=1, độ lợi mạch / DSP: vào 0 dBu 19,77 / 19,77 dB, +3 dBu 19,18 / 19,50 dB, +6 dBu 17,07 / 18,39 dB. Chỉ gặp khi Drive và Makeup cùng cao.
- Giới hạn: `U4B` tuyến tính nên không chạm ray, chỉ ảnh hưởng ở 10:1 (2:1 và 4:1 khớp ngspice trong 0,004 dB). Độ nén ổn định lệch không quá 0,033 dB ở 1 kHz, tới 0,40 dB ở 5-6 kHz ngay trên ngưỡng (6 kHz, RV1=0.75, +14 dBu: mạch -2,99, DSP -2,60 dB). Lúc attack lệch tới 0,8 dB và khoảng 0,5 dB trong 10 ms khi cú đánh vượt ngưỡng 34 dB; ở +22 dBu, RV1=0, ms đầu lệch khoảng 2 dB (so với bản `U4B` phi tuyến). Người kiểm độc lập đo bằng `spice gr` và `spice thd`.
- Biên nghe của `os-pick` ở 2x: 2:1 -12,3 dB, 4:1 -12,2 dB, 10:1 chỉ còn -1,0 dB (đo ở RV1=0.0, mức nén nặng nhất; ngưỡng đạt là 0 dB).
- Giới hạn CPU: xem bảng CPU. Sin 15 kHz ở 192k vượt một nhân (122 %); Threshold thấp hơn mặc định ở 4:1 tốn thêm.
- Phương án đã bỏ: Makeup vào chân ECN của VCA (không có trên sơ đồ); tuyến tính hoá `U4B` tại điểm nghỉ bão hoà (không nén); 0 dBFS = +18 dBu (thử nhanh, không giữ file: Makeup hết cỡ làm tầng ra quá tải).

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| `ssl_gbus_dk.h` (`6c3ce62f`, R3 unified Blackmer RMS + feedback VCA + `U5A/U5B/U6`) | R3 (`9f6930cb`) | 48k: `33.30%–36.66%` (1k), `86.01%` (15k); 96k: `34.95%–36.02%` (1k), `86.00%` (15k); 192k: `54.58%–66.73%` (1k), `135.49%` (15k) | `os-pick --cpu-only --dsp dsp` (`evidence/cpu_product.txt`) | `-220.29..-256.29 dB` (`verify-cpp --oracle-spice`: gain diff `0.0003 dB`) |
| `ssl_gbus_dk.h` (`11d34527`, R4, `U4B` tuyến tính tại điểm nghỉ chưa bão hoà) | R4 (`5c077e03`) | 48k: `32.02%–35.26%` (1k), `75.00%` (15k); 96k: `32.70%–35.46%` (1k), `75.56%` (15k); 192k: `50.63%–61.92%` (1k), `122.47%` (15k) | `os-pick --cpu-only --dsp dsp` (`evidence/cpu_product.txt`), config mặc định R2, RV1=0.25 | `-145.29..-149.22 dB` (`verify-cpp --oracle-spice`: gain diff `0.0006 dB`) |

## Trả lại từ DSP

- 2026-12-28 · MAIN · Wave 4 R3 rebuild initiated.
- 2026-12-28 · MAIN · R4: `U4B` chỉ được tuyến tính hoá tại điểm nghỉ chưa bão hoà (config R10 phải để RV1=0.0).
