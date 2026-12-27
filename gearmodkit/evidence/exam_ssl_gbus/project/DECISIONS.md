# Gyraf GSSL (Rev #9/#11) → SSL 4000 G-Series Bus Compressor | Sổ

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
- emit: dsp/source/ssl_gbus_dk.h --in IN --out OUT --linearize U1*,U2*,U3*,U4* --stereo-link SC_LINK
- targets: targets.tsv
- dsp_src: dsp/source/*

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| R1 | `netlist/SSL_GBUS_R1.net` | 6a351217 | 2026-12-27 | golden |

## Đích và cách đo (chốt một lần)

- Tham chiếu: `gyraf_ssl_sch` (Gyraf Audio `ssl.pdf` Rev #9 06-2013 schematic & Rev #11 01-2013 PCB overlay); THAT DN127 (`DBX202C` `-50 mV/dB`); SSL 4000 G-Bus published spec (20 Hz–20 kHz ±0.5 dB, Ratio 2:1 / 4:1 / 10:1, Attack 0.1–30 ms, Release 0.1–1.2 s / Auto).
- Sound brief: Nén bus stereo feed-forward kiểu SSL 4000 G-Bus "glue", sạch và phẳng ở chế độ dưới ngưỡng (unity gain 20 Hz–20 kHz ±0.5 dB, THD < 0.5%). Detector true-RMS Blackmer 3-BJT (`R_MIN=10MEG`) qua đệm `2.048x` (`6.1 mV/dB`) lái VCA `DBX202C` (`-50 mV/dB`) cho đường cong nén chặt, đều dải và liên kết stereo L/R (`--stereo-link`).
- Điều kiện: `RV1` (Threshold 50k LIN), `RV2` (Makeup 50k LIN), `SW_R2A/B` & `SW_R4A/B` (Ratio 2:1 / 4:1 / 10:1); Attack `1 ms` (`R_ATK=8.2k`), Release `0.1 s` (`R_REL=180k`, `C_REL=0.47u`). Các nấc Attack/Release còn lại của `SW3`/`SW4` giải mã đầy đủ trong `sources/scope.tsv`.
- Mốc mức của donor: ±15V audio (`7815`/`7915`), ±12V sidechain (`78L12`/`79L12`); unity gain `15k/15k` qua `DBX202C` khi `EC=0 V`; `RV1=0.65, RV2=0` là ngưỡng sạch ở `-20 dBu`.

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| Main VCA (`DBX202C`) | Luật nén log tuyến tính `-50 mV/dB`, giữ sạch dưới ngưỡng | Gain vs `EC`, THD @ -20..+10 dBu | `EC_MV=-50e-3`, `R_IN`, `I_MAX` | THAT DN127 (`ds_that_dn127`), Gyraf `ssl.pdf` p.1 |
| Blackmer RMS (`Q1-Q3`, `U3 TL074`) | Cảm giác nén RMS chặt ("bus glue"), không bounce ở mức thấp | `V(CT)` vs mức `-30..+10 dBu`, `R_MIN=10MEG` | `2N3904`, `1N4148`, `TL074` DIP-14 | US3681618A, Gyraf `ssl.pdf` p.1 |
| Sidechain Timing & Ratio (`U4`, `SW1/3/4`) | Độ nảy transient (Attack/Release) và độ dốc Ratio 2:1/4:1/10:1 | `tau63_atk`, `tau63_rel`, `gr_ss` @ 0/+10 dBu | `SW1`/`SW3`/`SW4` R/C từ PCB/SCH | Gyraf `ssl.pdf` p.1–2 (`sources/scope.tsv`) |
| Stereo Link (`SC_LINK`, `GMK_DK_BRIDGE_SC`) | Giữ ổn định ảnh stereo khi L/R lệch mức | L/R gain tracking dưới `0.5*(L+R)` | `--stereo-link SC_LINK` + `PluginProcessor.cpp` | Kit Wave 3 `483927f` |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Input/Output (`U1 NE5534`, `U2 NE5532`) | Đầy đủ trên `ssl.pdf` p.1 | Khớp 1:1 tầng đơn kênh | `IN`, `OUT` | không |
| Main VCA (`DBX202C`) | `ssl.pdf` p.1 (`DBX202`) | Dùng `.MODEL DBX202C` trong `audio_std.lib` | `U_VCA`, `EC` | không |
| Sidechain RMS (`B_BLACKMER_RMS`) | `ssl.pdf` dùng `THAT2181` + `TL074` | Dựng rời 3-BJT `2N3904` (`R_MIN=10MEG`) + `2.048x` không `.subckt` theo đề Wave 4 | `U3` (`TL074` `OPAMP4`), `U4A` | không |
| Attack/Release/Ratio (`SW3`/`SW4`/`SW1`) | `ssl.pdf` p.1–2 đủ trị số | Ratio 2:1/4:1/10:1 đưa vào `--config`; Attack 1ms / Release 0.1s làm mặc định, các nấc phụ ghi `sources/scope.tsv` | `SW_R2A/B`, `SW_R4A/B`, `R_ATK`, `R_REL` | không |

Đã tìm: Gyraf `ssl.pdf` Rev #9/#11 (`gyraf.dk`), SSL 4000 G-Bus spec (`solidstatelogic.com`), THAT DN127 (`thatcorp.com`), TI `TL074` datasheet (`ti.com`), David Blackmer patent `US3681618A` (`patents.google.com`). Chi tiết đủ 8 lớp ở `sources/search_log.tsv`.
Thứ tự block: 1. `MAIN` (toàn mạch audio + sidechain Blackmer RMS + ratio/timing + stereo-link port) — mạch phẳng không `.subckt`, kiểm trọn vẹn 1 khối.

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| `DBX202C` (`EC_MV=-50e-3`) | `spice ac --sens 20%` + `ear` BỎ QUA dưới ngưỡng; `spice gr` kiểm nén | 1: THAT DN127 → `-50 mV/dB` | `audio_std.lib` (`UNVERIFIED src=ds_that_dn127`) | đóng |
| `TL074`/`TL072`/`NE5534`/`NE5532` | `spice ac --sens 20%`: BỎ QUA (phẳng 20 Hz–20 kHz) | 1: TI datasheets → `A0`, `GBW`, `SR` | `audio_std.lib` (`UNVERIFIED`) | đóng |
| `2N3904` / `1N4148` | `spice gr` + `ear` BỎ QUA dưới ngưỡng; hội tụ `-30..+10 dBu` | 1: Onsemi/Vishay SPICE models | `audio_std.lib` (`UNVERIFIED`) | đóng |

## Block

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|

## Trả lại từ DSP

- 2026-12-27 · MAIN · Chưa có sai lệch phải trả lại netlist.
