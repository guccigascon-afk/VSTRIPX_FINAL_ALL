# Gyraf GSSL (Rev #9/#11) → SSL 4000 G-Series Bus Compressor (R3) | Sổ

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
- emit: dsp/source/ssl_gbus_dk.h --in IN --out OUT --linearize U1A,U2A,U2B,U3A,U3B,U3C,U3D,U4A,U4B,U5A,U5B,U6A
- targets: targets.tsv
- dsp_src: dsp/source/*

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| R3 | `netlist/SSL_GBUS_R3.net` | 9f6930cb | 2026-12-28 | golden |

## Đích và cách đo (chốt một lần)

- Tham chiếu: `gyraf_ssl_sch` (Gyraf Audio `ssl.pdf` Rev #9 06-2013 schematic & Rev #11 01-2013 PCB overlay); THAT DN127 (`DBX202C` `-50 mV/dB`); SSL 4000 G-Bus published spec (20 Hz–20 kHz ±0.5 dB, Ratio 2:1 / 4:1 / 10:1, Attack 0.1–30 ms, Release 0.1–1.2 s / Auto).
- Sound brief: Nén bus stereo feedback kiểu SSL 4000 G-Bus "glue" (R3 rebuild): vòng hồi tiếp Sidechain VCA (`U_SC_VCA DBX202C` + `U6 TL071` I-to-V), bộ tách sóng true-RMS Blackmer 3-BJT (`Q1-Q3`, `U3 TL074`, `R_MIN=10MEG`) qua đệm `2.048x` (`U4A`), mạng tỷ số hồi tiếp thực (`U4B`: `820k/402k/100k` → độ dốc `0.48 / 0.75 / 0.90` tại `RV1=0.58`), đệm Threshold (`U5A TL072A`) và đệm `CV_ENV` release (`U5B TL072B` → chấm dứt tải `50k` kéo tụt release `4.5×`, đưa release cố định về `84 / 284 / 538 / 1026 ms`). Sạch và phẳng dưới ngưỡng (unity gain 20 Hz–20 kHz ±0.5 dB, THD ≤ 0.5%).
- Điều kiện: `RV1` (Threshold 50k LIN), `RV2` (Makeup 50k LIN), `SW_R2A/B` & `SW_R4A/B` (Ratio 2:1 / 4:1 / 10:1); Attack nấc panel `1 ms` (`R_ATK=8.2k`, `C_REL=0.47u`), Release nấc panel `0.1 s` (`R_REL=180k`, `C_REL=0.47u`, buffered bởi `U5B` → `tau63 ≈ 84 ms`). Auto Dual-RC (`SSL_GBUS_R3_AUTO.net`: `91k||0.47u + 750k||6.8u`, `tau_slow ≈ 4.88 s`).
- Mốc mức của donor: ±15V audio (`7815`/`7915`), ±12V sidechain (`78L12`/`79L12`); unity gain `15k/15k` qua `DBX202C` khi `EC=0 V`; `RV1=0.75, RV2=0` dưới ngưỡng ở `-20 dBu` (gain ≈ `0.0 dB`, THD ≤ `0.5%`); `RV1=0.58, RV2=0` trên ngưỡng cho đủ 3 tỷ số `2:1 / 4:1 / 10:1`.
- Lưu ý quá độ `0.1 ms` Attack (issue #62 `#issuecomment-8131596723`): Tại `R_ATK=220` (`0.1 ms`), hằng số nạp `R_ATK*C_REL = 0.103 ms` tiệm cận lọc `R_CV_SUM*C_CV_LP = 0.10 ms`, tạo quá độ thực ~17 dB trên `EC` (không dao động tự kích). Phải đo với cửa sổ `>= 80–100 ms` (`evidence/r3_timing_0p1ms_auto.txt`).

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| Main & SC VCA (`U_VCA`, `U_SC_VCA` `DBX202C`) | Luật nén feedback log tuyến tính `-50 mV/dB`, giữ sạch dưới ngưỡng | Gain vs `EC`, THD @ -20 dBu | `EC_MV=-50e-3`, `R_IN=15k`, `U6 TL071` I-to-V | THAT DN127 (`ds_that_dn127`), Gyraf `ssl.pdf` p.1 |
| Blackmer RMS (`Q1-Q3`, `U3 TL074`) | Cảm giác nén RMS chặt ("bus glue"), không bounce ở mức thấp | `V(CT)` vs mức `-24..+18 dBu`, `R_MIN=10MEG` | `2N3904`, `1N4148`, `TL074` DIP-14 | US3681618A, Gyraf `ssl.pdf` p.1 |
| Buffered Ratio & Timing (`U4`, `U5 TL072`, `SW1/3/4`) | Độ nảy transient (Attack/Release thật, không sụt tải) & độ dốc Ratio thực `2:1/4:1/10:1` | `tau63_atk`, `tau63_rel`, `gr_db` @ `0/+12/+18 dBu` | `U5A/U5B` followers, `820k/402k/100k`, `R_ATK/R_REL` | Gyraf `ssl.pdf` p.1–2 (`sources/scope.tsv`), issue #62 |
| Sidechain Topology Parity | Kiểm tra A/B stereo-link vs dual-mono trên R3 | A/B `SC_LINK` vs dual-mono | Thuần Blackmer RMS 3-BJT | `evidence/ab_sidechain_link.txt` |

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

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| `ssl_gbus_dk.h` (`6c3ce62f`, R3 unified Blackmer RMS + feedback VCA + `U5A/U5B/U6`) | R3 (`9f6930cb`) | 48k: `33.30%–36.66%` (1k), `86.01%` (15k); 96k: `34.95%–36.02%` (1k), `86.00%` (15k); 192k: `54.58%–66.73%` (1k), `135.49%` (15k) | `os-pick --cpu-only --dsp dsp` (`evidence/cpu_product.txt`) | `-220.29..-256.29 dB` (`verify-cpp --oracle-spice`: gain diff `0.0003 dB`) |

## Trả lại từ DSP

- 2026-12-28 · MAIN · Wave 4 R3 rebuild initiated.
