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
- emit: dsp/source/ssl_gbus_dk.h --in IN --out OUT --linearize U1A,U2A,U2B,U3A,U3B,U3C,U3D,U4A,U4B
- targets: targets.tsv
- dsp_src: dsp/source/*

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| R1 | `netlist/SSL_GBUS_R1.net` | 6a351217 | 2026-12-27 | golden |
| R2 | `netlist/SSL_GBUS_R2.net` | 26d96694 | 2026-12-27 | R1 |

## Đích và cách đo (chốt một lần)

- Tham chiếu: `gyraf_ssl_sch` (Gyraf Audio `ssl.pdf` Rev #9 06-2013 schematic & Rev #11 01-2013 PCB overlay); THAT DN127 (`DBX202C` `-50 mV/dB`); SSL 4000 G-Bus published spec (20 Hz–20 kHz ±0.5 dB, Ratio 2:1 / 4:1 / 10:1, Attack 0.1–30 ms, Release 0.1–1.2 s / Auto).
- Sound brief: Nén bus stereo feed-forward kiểu SSL 4000 G-Bus "glue", sạch và phẳng ở chế độ dưới ngưỡng (unity gain 20 Hz–20 kHz ±0.5 dB, THD < 0.5%). Detector true-RMS Blackmer 3-BJT (`R_MIN=10MEG`) qua đệm `2.048x` (`6.1 mV/dB`) lái VCA `DBX202C` (`-50 mV/dB`) cho đường cong nén chặt, đều dải và mạch sidechain thuần Blackmer RMS thống nhất 1:1 giữa ngspice và C++ (bỏ `--stereo-link SC_LINK` vì bộ dò peak 2ms/50ms trùng lặp gây lệch tới 10.9 dB tại +10 dBu — xem `evidence/ab_sidechain_link.txt`).
- Điều kiện: `RV1` (Threshold 50k LIN), `RV2` (Makeup 50k LIN), `SW_R2A/B` & `SW_R4A/B` (Ratio 2:1 / 4:1 / 10:1); Attack nấc panel `1 ms` (`R_ATK=8.2k`, RC lý thuyết `R_ATK*C_REL=3.854 ms`), Release nấc panel `0.1 s` (`R_REL=180k`, `C_REL=0.47u`, chịu tải song song từ mạch tổng CV `R_CV_SUM=1k + (100k||100k) = 51k` nên `R_eff≈39.7k`, `τ_rel≈18.7 ms`). Các nấc Attack/Release còn lại của `SW3`/`SW4` giải mã đầy đủ trong `sources/scope.tsv`.
- Mốc mức của donor: ±15V audio (`7815`/`7915`), ±12V sidechain (`78L12`/`79L12`); unity gain `15k/15k` qua `DBX202C` khi `EC=0 V`; `RV1=0.75, RV2=0` là mốc chuẩn sạch ở im lặng và `-20 dBu` (`v(v_thr)=1.0175V > v(v_sc_6p1)=1.0155V`, `v(ec)≈-0.0001V`, gain `≈0.0 dB`; ở `RV1=0.65` đã bị nén nhẹ `-1.6 dB` ngay tại `-20 dBu` do bias `R_MIN=10MEG`).

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| Main VCA (`DBX202C`) | Luật nén log tuyến tính `-50 mV/dB`, giữ sạch dưới ngưỡng | Gain vs `EC`, THD @ -20..+10 dBu | `EC_MV=-50e-3`, `R_IN`, `I_MAX` | THAT DN127 (`ds_that_dn127`), Gyraf `ssl.pdf` p.1 |
| Blackmer RMS (`Q1-Q3`, `U3 TL074`) | Cảm giác nén RMS chặt ("bus glue"), không bounce ở mức thấp | `V(CT)` vs mức `-30..+10 dBu`, `R_MIN=10MEG` | `2N3904`, `1N4148`, `TL074` DIP-14 | US3681618A, Gyraf `ssl.pdf` p.1 |
| Sidechain Timing & Ratio (`U4`, `SW1/3/4`) | Độ nảy transient (Attack/Release) và độ dốc Ratio 2:1/4:1/10:1 | `tau63_atk`, `tau63_rel`, `gr_ss` @ 0/+10 dBu | `SW1`/`SW3`/`SW4` R/C từ PCB/SCH | Gyraf `ssl.pdf` p.1–2 (`sources/scope.tsv`) |
| Sidechain Topology Parity (Dual-Mono Blackmer RMS) | Không trùng lặp detector giữa SPICE và C++ | A/B null/divergence `SC_LINK=0` vs `--stereo-link` (`evidence/ab_sidechain_link.txt`) | Thuần Blackmer RMS 3-BJT, mở AVX2/SSE2 stereo SIMD | `evidence/ab_sidechain_link.txt` |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Input/Output (`U1 NE5534`, `U2 NE5532`) | Đầy đủ trên `ssl.pdf` p.1 | Khớp 1:1 tầng đơn kênh | `IN`, `OUT` | không |
| Main VCA (`DBX202C`) | `ssl.pdf` p.1 (`DBX202`) | Dùng `.MODEL DBX202C` trong `audio_std.lib` | `U_VCA`, `EC` | không |
| Sidechain RMS (`B_BLACKMER_RMS`) | `ssl.pdf` dùng `THAT2181` + `TL074` | Dựng rời 3-BJT `2N3904` (`R_MIN=10MEG`) + `2.048x` không `.subckt` theo đề Wave 4 | `U3` (`TL074` `OPAMP4`), `U4A` | không |
| Attack/Release/Ratio (`SW3`/`SW4`/`SW1`) | `ssl.pdf` p.1–2 đủ trị số | Ratio 2:1/4:1/10:1 đưa vào `--config`; Attack 1ms / Release 0.1s làm mặc định, các nấc phụ ghi `sources/scope.tsv` | `SW_R2A/B`, `SW_R4A/B`, `R_ATK`, `R_REL` | không |

Đã tìm: Gyraf `ssl.pdf` Rev #9/#11 (`gyraf.dk`), SSL 4000 G-Bus spec (`solidstatelogic.com`), THAT DN127 (`thatcorp.com`), TI `TL074` datasheet (`ti.com`), David Blackmer patent `US3681618A` (`patents.google.com`). Chi tiết đủ 8 lớp ở `sources/search_log.tsv`.
Thứ tự block: 1. `MAIN` (toàn mạch audio + sidechain Blackmer RMS + ratio/timing, không còn cổng `SC_LINK` thừa) — mạch phẳng không `.subckt`, kiểm trọn vẹn 1 khối.

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| `DBX202C` (`EC_MV=-50e-3`) | `spice ac --sens 20%` + `ear` BỎ QUA dưới ngưỡng; `spice gr` kiểm nén | 1: THAT DN127 → `-50 mV/dB` | `audio_std.lib` (`UNVERIFIED src=ds_that_dn127`) | đóng |
| `TL074`/`TL072`/`NE5534`/`NE5532` | `spice ac --sens 20%`: BỎ QUA (phẳng 20 Hz–20 kHz) | 1: TI datasheets → `A0`, `GBW`, `SR` | `audio_std.lib` (`UNVERIFIED`) | đóng |
| `2N3904` / `1N4148` | `spice gr` + `ear` BỎ QUA dưới ngưỡng; hội tụ `-30..+10 dBu` | 1: Onsemi/Vishay SPICE models | `audio_std.lib` (`UNVERIFIED`) | đóng |

## Block

### R2 · MAIN — PASS (netlist R2 26d96694, từ R1)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| R_LINK | 1 → — | removed | Bỏ cổng SC_LINK thừa để bỏ bộ dò peak 2ms/50ms trùng lặp với Blackmer RMS, thống nhất ngspice/C++ (`evidence/ab_sidechain_link.txt`) |
| R_LINK_SUM | 100k → — | removed | Bỏ điện trở cộng SC_LINK thừa không có trên Gyraf `ssl.pdf` p.1; mở AVX2/SSE2 SIMD (`evidence/ab_sidechain_link.txt`) |

- Kết quả: `bom-diff` PASS (92 BOM / 66 netlist / 0 mismatches / 26 ignored), `lvs` PASS (`evidence/netgen.txt`), `audit-diff` PASS (`evidence/audit_diff.txt`: DC OP `<= 0.0003 mV`, FR `0.00001 dB`, THD `-20 dBu = -0.182 dB`), `anchor` PASS (`evidence/anchor_main.txt`: 12/12 holdout rows `M1-M4, C1-C6, T1-T2`, `fails=0`), `verify-cpp --oracle-spice` PASS (`evidence/verify_cpp.txt`: null `-158.65..-168.22 dB`, ngspice diff `0.0003 dB`), `cpu_product` (`evidence/cpu_product.txt`), `os-pick` (`evidence/os_pick.txt`), `audit-4b` (`evidence/audit4b.txt, evidence/audit4b_pots.txt`), `wrapper` PASS (`evidence/wrapper.txt`: `PLUGIN = ENGINE to the last bit`, `rc 0`, `alloc=0 free=0` với JUCE 8.0.12 + PR #66 `ScopedNoDenormals`), `pluginval --strictness-level 10 --vst3validator` SUCCESS (`evidence/pluginval.txt`: Steinberg `vst3validator` 47/47 PASS sau khi sửa `dsp/source/PluginProcessor.h (`getProgramName`)` trả `"Default"`), **`gmk.py check --release` => PASS**.
- Phương án đã bỏ: (1) `dk partition --cut U1_OUT,U2A_OUT` (cut-check lệch 2.7 dB > -60 dB); (2) chuyển `C_SC_LP` sang `HWR->U3A_M` (tăng gấp đôi Newton 6.4->11.9, CPU 235% @ 192k); (3) thêm `R_SC_PRE=10k+C_SC_PRE=1n` ngoài schematic (làm xấu 48k từ 53% lên 83%).

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| `ssl_gbus_dk.h` (`73835cdc`, R1 `--stereo-link SC_LINK`, `hasEc=true` scalar) | R1 (`6a351217`) | 48k: `31.7%` (1k), `71.3%` (15k); 96k: `71.3%` (15k); 192k: `149.21%` (15k) | `os-pick --cpu-only --dsp dsp` (stereo, `g++ -O2`) | `-158.65..-168.22 dB` (nhưng C++ lệch ngspice tới `10.9 dB` tại `+10 dBu` do detector trùng lặp) |
| `ssl_gbus_dk.h` (`2292d7e5`, R2 unified Blackmer RMS, AVX2/SSE2 SIMD) | R2 (`26d96694`) | 48k: `21.66%–23.62%` (1k), `54.31%` (15k); 96k: `22.06%–23.95%` (1k), `54.27%` (15k); 192k: `35.66%–41.34%` (1k), **`114.74%`** (15k, WARN-only theo `validators.py:425,448`) | `os-pick --cpu-only --dsp dsp` (`evidence/cpu_product.txt`) + `dsp/run.py check` (`daw_stress_44k: 22.6%`) | `-158.65..-168.22 dB` (`verify-cpp --oracle-spice`: ngspice gain diff `0.0003 dB`, max harm diff `0.27 dB`) |

## Stereo-Link Deviation & Root Cause (Status: `DEVIATED / blocked-on-kit-fix`)

> **Minh bạch tuyệt đối:** Bản R2 (`netlist/SSL_GBUS_R2.net`, `sha256 26d96694`) **chưa đáp ứng** yêu cầu `--stereo-link` của `[DISPATCH wave=W4]` và chạy ở chế độ dual-mono thuần Blackmer RMS (`hasEc=false`). Quyết định này được ghi nhận công khai là **`blocked-on-kit-fix`** do lỗi xung đột topology trong `kit` (`dk/bridge.py` + `CompModel.h`):

1. **Nguyên nhân gốc (`dk/bridge.py` + `CompModel.h`):** Khi gọi `dk bridge --stereo-link SC_LINK`, kit tự động chèn thêm một bộ dò peak `SidechainDetector` cứng (Attack `2 ms` / Release `50 ms`) trên `0.5*(L+R)` bơm trực tiếp vào nút `SC_LINK`, **trùng lặp** với mạch detector true-RMS Blackmer 3-BJT (`Q1-Q3`, `U3 TL074`) vốn đã nằm trong `SSL_GBUS_R1.net`, trong khi ở ngspice `R_LINK = 1Ω` nối `SC_LINK` xuống đất (`0V`). Đồng thời cờ `hasEc=true` vô hiệu hóa đường AVX2/SSE2 stereo SIMD (`gmk_dk_runtime.h:1969`), đẩy CPU `15 kHz @ 192 kHz` từ `114.74%` lên `149.21%` (+35% CPU).
2. **Bằng chứng A/B thực đo (`evidence/ab_sidechain_link.txt`, R4, `RV1=0.65`, `1 kHz`, `fs_solve=96 kHz`):**
   - `WITH_SC_LINK_DUP` (`--stereo-link SC_LINK`): `sym -20 dBu: -2.231 dB` | `sym 0 dBu: -7.325 dB` | `sym +10 dBu: -18.072 dB` | `asym +10/-20 dBu: L=-10.495 dB, R=-9.332 dB (|L-R|=1.163 dB)`.
   - `PURE_BLACKMER_RMS` (`SC_LINK` removed, khớp ngspice 100%): `sym -20 dBu: -2.263 dB` | `sym 0 dBu: -5.421 dB` | `sym +10 dBu: -7.166 dB` | `asym +10/-20 dBu: L=-7.166 dB, R=-2.263 dB (|L-R|=4.903 dB)`.
   - **Sai lệch:** Bộ dò peak trùng lặp làm nén quá mức thêm **10.906 dB** tại `+10 dBu` (`-18.072` vs `-7.166 dB`), phá vỡ hoàn toàn đặc tuyến Blackmer RMS và làm C++ lệch ngspice.
3. **Kiểm chứng thực đo sau PR #65 (`--stereo-link SC_LINK --stereo-link-det none`):**
   - Trên `SSL_GBUS_R1.net` (`R_LINK=1Ω`, `R_LINK_SUM=100k` nối `SC_LINK -> EC`): `CompModel.h` bơm trực tiếp tín hiệu audio AC `xSc = 0.5*(L+R)` vào nút điều khiển DC `EC`, gây méo điều biên nghiêm trọng trong `audit-4b`: tại `0 dBu` `H2 = -40.3 dBc` (Oracle `-98.1 dBc`), `Null = -37.4 dB FAIL`; tại `+12 dBu` `H2 = -28.4 dBc` (Oracle `-97.5 dBc`), `Null = -25.4 dB FAIL`.
   - Trên `SSL_GBUS_R2.net` (không có nút `SC_LINK`): `setup.py` gắn `bEc` vào chỉ số `51` (`V:in`), nhân đôi biên độ đầu vào (`Gain B/A = +6.005 dB FAIL`).
   - Do đó bản R2 giữ chế độ dual-mono thuần Blackmer RMS (đạt toàn bộ gate `gmk.py check --release => PASS`), và giữ minh bạch trạng thái chưa bật `--stereo-link` cho tới khi có cơ chế cấp cổng sidechain audio riêng trong cả Oracle 4a lẫn `CompModel`.
4. **Kit Bug #2 (`callback_rt.cpp` subnormal `i=0`) & `vst3validator` — ĐÃ GIẢI QUYẾT HOÀN TOÀN:** Sau khi đồng bộ PR #66 (`95345e4`), clone JUCE 8.0.12 vào `/tmp/ext/JUCE`, build Steinberg VST3 SDK 3.8.1 `validator` vào `/tmp/ext/vst3sdk/build/bin/Release/validator`, và sửa `dsp/source/PluginProcessor.h` (`getProgramName` trả `"Default"` thay `{}`): `wrapper_check.py` đạt **`PASS (rc 0)`**, `vst3validator` đạt **47/47 PASS**, `pluginval --strictness-level 10 --vst3validator` đạt **`SUCCESS`**, và **`gmk.py check --release` đạt `=> PASS`**.

## Trả lại từ DSP

- 2026-12-27 · MAIN · Chưa có sai lệch phải trả lại netlist.
