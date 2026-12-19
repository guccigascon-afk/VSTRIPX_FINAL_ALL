# MP573 → V-STRIP X front | Quyết định (GĐ1 xong, GĐ2 gần xong, G3 đóng phần tuyến tính 2026-12-03)

## Gate

- netlist: netlist/MP573_R2.net
- golden: netlist/MP573_R1.net
- reports:
- board: MP573
- lib: spice/models.lib
- map: docs/sync_map.tsv
- sources: sources/manifest.tsv
- dsp: dsp/source/mp573_dk.h
- dsp_src: dsp/source/*
- emit: dsp/source/mp573_dk.h --in IN_P,IN_N --out OUT_P,OUT_N
- targets: targets.tsv

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| MP573_R1 | `netlist/MP573_R1.net` | b0908cc7 | 2026-12-03 | golden |
| MP573_R2 | `netlist/MP573_R2.net` | 42b27d1c | 2026-12-04 | MP573_R1 |

- MP573_R1 (golden): đường tín hiệu + bias (xem header file). Audit PASS 105 row/62 net. 76/76 trị số R/C/Q khớp partslist-04 (script); T1/T2 theo Carnhill (T2 1:1.7, partslist SS ghi 1:1.5, theo hãng).


## Quyết định tự chốt (Thang: "tự duyệt", tiêu chí minimal mod/build/netlist/CPU)

1. X = `MP573 -> Palette (CTX -> SS VCA 2181 + G2 Derr det -> 15IPS -> JFT)`. Bỏ S1 (chèn giữa tầng), bỏ relay K1, bỏ FA38/Toneloc/Mojo (CPU), Blend và FATSO clamp để sau (ngoài phạm vi minimal).
2. Xây trên ColourStrip 0.5.3 (netlist G4b 8a73ebaa): thêm board MP573, không đổi trị số Palette.
3. Sound brief v1 mục 7, bỏ dòng 4 (HF clamp).

## Đích và cách đo

- Tham chiếu: Sound Skulptor MP573 schematic Rev 2.3, partslist PCB 2.3, setup guide 2.1 (bias 3,0 V trên R47; V+ 24,0 V), user manual 2.1 (gain 10–60 dB, trim ±10 dB, Imp +6/−26 dB). Capture máy thật: NOT AVAILABLE.
- Điều kiện: LINE (pad −26 dB) ở mọi lần đo nếu không ghi khác; trim giữa; RLY3 1200 Ω; 48V off; phase normal.
- Mức neo Palette: 0 dBFS = +22 dBu (StripEngine, chốt 2026-11-23) hoặc +18 dBu (STRIP_PLAN Colour Strip 4); hai project lệch nhau → hỏi Thang một lần khi ghép (gap G5). ĐÓNG theo PLAN v3 §0.2: X v3 fork TGL Levels, 0 dBFS = +22 dBu.
- Sound brief: (1) preamp kiểu 1073 sạch ở mức thường: H2 ≤ −80 dBc tới +26 dBu ra (LINE30); (2) màu nằm ở LF: biến áp T1 bão hòa ở MIC10/20 mức cao, T2 + Q6 class A cắt LF khi nóng (@20 Hz THD > 1 % từ +24 dBu); (3) "LF bloom" nhẹ: bướu ≈ +0,3 dB @20 Hz, HF −0,3…−0,4 dB @20 kHz; (4) clip cứng ở +30 dBu (LINE30) và ở A1 khi gain 60; (5) trim ±10 dB đơn điệu, đổi gain/source không click (crossfade).

## Bản đồ linh hồn

| Khối | Sinh tiếng gì | Đo bằng | Dữ liệu cần | Trạng thái |
|---|---|---|---|---|
| T1 VTB9045 (≈ Marinair 10468) | méo LF theo mức ở MIC thấp gain, FR LF | `spice thd` 20 Hz + lõi target-fit T1_SAT | tỉ số, DCR, Lm, leakage, THD@20 Hz | Lm/K số đo DIY bậc 3; lõi FIT theo JLM 0,5 %@+7 (Block 2) |
| T2 VTB1847 + Q6 class A (63,8 mA) | clip LF bất đối xứng, H3 ≥ H2 nhẹ, bướu LF với C29 | `spice thd` 20/50 Hz, `ac` | Lm T2 có DC, K, cận THD 50 Hz | Lm FIT bậc 4 (0,33 H/nửa), lõi = cận trên 0,07 % (Block 2) |
| A1/A2 (BC550C discrete) | clip ở gain 60 khi A1 ≳ +15 dBu | `spice thd` gain 60 | card BC550C | proxy Cordell UNVERIFIED; THD gain 60 chưa làm (công cụ có sẵn: evidence/probe_2026-12-10.txt) |
| Pad/RFI/zobel, mạng gain SW4 | FR, gain từng nấc (không phải linh hồn) | `ac` | trị số partslist | khớp 76/76 |

## Gap

| Gap | Ảnh hưởng | Cần gì để đóng | Proxy đang dùng |
|---|---|---|---|
| G1 2N6488 card hãng | H2/H3 Q6, bias | card onsemi/Central (không tải được: 403/binary) | Cordell MJE15032C; ALT BD139C: lệch bias 1,6 mV |
| G2 BC550C card | Q1–Q5 | hãng Nexperia `BC850C` (`S017`, Ext `42/2018`) + Philips `BC549; BC550` datasheet (`S021`: `Ic` 1,73 %, `hFE` 4,46 % @2mA/5V, `evidence/curve_BC550C.txt`) | ĐÃ THAY thế Cordell 2011 (`167 % Ic err`, `VAF=162`); còn `TR=800 µs` ở clip cực hạn `LINE60 0 dBu` chưa có trong DK |
| G3 Lm, leakage, lõi T1/T2 | FR 10–30 Hz, headroom LF của tầng class A, méo lõi | ĐÓNG phần tuyến tính (Block 2). Lõi: T1 có đích fit + kiểm; T2 chỉ có cận trên | T1: số đo 10468 (bậc 3). T2: FIT bậc 4, NHẠY (Block 2) |
| G4 ánh xạ tiếp điểm RLY3 (300/1200) | mode 300 Ω | đọc ảnh chưa chắc | UNVERIFIED-ảnh, chỉ mode 1200/LINE được dùng |
| G5 mức neo dBFS Palette | ghép | Thang chọn +18 hay +22 | — |
| G6 chiều CW P1 (trim) | trim | UNVERIFIED | giả định CW = tăng gain |
| G7 SW3 phase, SW1 phantom, DI, VU, PSU | ngoài đường | — | cố ý bỏ khỏi netlist |

## Block

### 1. MP573 golden — PASS (MP573_R1)
- Kết quả: audit PASS; trị số khớp partslist; .op với P2 x=0,11162 → V(R47)=3,000 V, I(Q6)=63,8 mA (setup guide: ≈65 mA, 3,0 V). Gain 1 kHz LINE, trim giữa, SW4: 30→−0,16 dB, 20→−10,25, 40→+9,84, 50→+19,12, 60→+29,40 (manual: 10…60 dB − 26 dB LINE, tức −16…+34; số đo thấp hơn 4 dB ở 60 dB do A1: ghi nhận, chưa so được thêm). FR 30 Hz: −0,04 dB, 10 kHz −0,13, 20 kHz −0,31, 40 kHz −0,78 (dưới ngưỡng tai trong dải nghe).
- THD (1 kHz, gain 30, vi sai ra): H2 −96,5 dBc @0 dBu, −87,6 @+20, −80,8 @+26; clip cứng ở +30 dBu (H3 −24 dBc). Gain 60 clip ở A1 khi ngõ ra A1 ≳ +15 dBu.
- Chưa làm (công cụ có sẵn, evidence/probe_2026-12-10.txt): so với manual ở mọi vị trí SW4, mode 300 Ω. NOT AVAILABLE: capture thật.
- 2026-12-10 (MP573_R2, ngspice 47 Windows, `gmk spice thd`, tải 24k): LINE60 1 kHz gain 29,40 dB, H2 −91,7 dBc @−0,6 dBu ra … −78,1 @+26,4 dBu ra; gối clip giữa +26,4 và +28,4 dBu ra (H2…H7 nhảy lên −58…−53 dBc @+28,4; H3 −28,9 @+29,0) (`reports/thd_LINE60_1k.csv`, `reports/thd_LINE60_1k_hot.csv`). Tức là gain 60 vẫn clip ở tầng ra gần như gain 30 (+30 dBu); dòng "A1 ≳ +15 dBu" ở trên là mức tại ngõ ra A1, chưa đo lại node này. MIC 1 kHz (Rs 0, tải 24k): MIC30 28,75 dB, MIC60 58,55 dB (manual 30/60: −1,3/−1,4 dB). LINE thấp hơn "danh định −26 dB" của manual ≈ 4,2 dB ở mọi nấc (pad 4k7/470/4k7 không tải = −26,4 dB, cộng tải của sơ cấp T1): GHI, không phải lỗi netlist (manual ghi số danh định, không ghi điều kiện đo); X v4 hiệu chỉnh mức ở bước strip (−18 dBFS → 0 VU) nên không chặn.
- 2026-12-10 `audit-diff` (dk vs ngspice): LINE30 OP lệch tối đa 0,163 mV (≤ 1 mV), THD −10…+20 dBu dGain 0,000 dB, dH ≤ 0,04 (solver)/0,14 dB (model) (`reports/audit_diff_LINE30.txt`); LINE60 −30…−5 dBu dGain ≤ 0,001 dB, dH ≤ 0,08 dB, PASS (`reports/audit_diff_LINE60.txt`). LINE30 báo FAIL do một nút G60 chỉ nối hai công tắc hở (một solver bỏ nút trống): lỗi kit, không phải lệch model.

### 2. G3 lõi T1/T2 — fixture tuyến tính + đích lõi (netlist không đổi, MP573_R1 b0908cc7)
- Phạm vi: chỉ fixture `sync_map.tsv` (cột 5) và đích cho lớp target-fit DSP. Không đổi netlist nên không lock. FR: deck sinh bằng `gmk spice deck`, chỉ thay dòng analysis bằng `.ac` (gmk ac coi XFMR lý tưởng, không thấy Lm). THD: `gmk spice thd`.
- Dây chuyền (SOUL §3b):
  - bậc 1 datasheet: Carnhill Design Guide 1e chỉ có tỉ số + DCR (đã dùng); trang Carnhill ở Audio Maintenance, Don Audio: không có Lm, leakage, THD.
  - bậc 3 T1: VTB9045 = bản Carnhill của Neve/Marinair 10468 (GroupDIY t.58307; DCR CJ đo 23,7/24,0 và 139,5/136 Ω khớp Carnhill 24/130 Ω trong 3 %). CJ đo 10468 (GroupDIY t.13601, LCR 1 kHz): mỗi nửa sơ cấp 9,46/9,55 H, sơ cấp nối tiếp 32 H, thứ cấp 125,6 H, leakage 6,00 mH (sơ cấp đủ, thứ cấp chập), C sơ–thứ ≈ 110 pF, thứ–thứ 142 pF, cộng hưởng 125 kHz, bão hòa sine 2,68 Vrms. JLM Audio: 10468 THD @20 Hz 0,5 % @ +7 và 1 % @ +9 "dBM" (đo trong module 1073, nguồn 50/200 Ω).
  - bậc 3 T2: VTB1847 = output gapped cho tầng class A kiểu 1073 (Don Audio), tỉ số 1:1,7 ≈ LO1166 (215:600 Ω). Kraft-Werk 1166VT (repro LO1166, 1:2,1, EI57 gapped) ghi Lp 180 mH (không ghi DC/mức đo). Marinair LO1166 datasheet: link idoc.pub chết; GroupDIY LO1166 threads: không có số đo.
  - bậc 4 (số của máy chứa part): Sound Skulptor MP573: FR 10 Hz–50 kHz (−1 dB) @ gain 40, Zs 150 Ω; THD 1 kHz gain 40 dưới 0,008 %; max +27 dBu @1 kHz. AMS Neve 1073/1073SPX: THD dưới 0,07 % 50 Hz–10 kHz @ +20 dBu ra 600 Ω; 1073SPX ±0,25 dB 20 Hz–20 kHz. SOS 1073LB: ±0,5 dB 20 Hz–20 kHz, −3 dB ≈ 8 Hz/40 kHz full gain, "very subtle LF bloom" ở gain thấp, H3 hơi lớn hơn H2, THD dưới 0,07 % @ +20 dBu.
  - bậc 5 số đo VTB9045/VTB1847 thật: không tìm thấy. GroupDIY t.52339, Gearspace 1432800, prosoundweb: chặn bot, chưa đọc.
- Fixture chốt (sync_map.tsv, kit: L cuộn = REF_LM·(vòng/a)², K chung mọi cặp cuộn):
  - T1_LM 9,5 H/nửa, T1_K 0,99991: số đo 10468 (bậc 3, UNVERIFIED). Lm T1 ÷2: BỎ QUA. C cuộn thứ 142 pF: BỎ QUA ở LINE30, GHI 0,12 dB @20 kHz ở MIC40 → không thêm vào netlist (ghi nhận).
  - T2_LM 0,33 H/nửa (1,31 H tổng), T2_K 0,9999: FIT bậc 4 = giá trị nhỏ nhất cho FR MIC40 nằm trong ±1 dB từ 10 Hz–50 kHz (spec hãng MP573), đồng thời ±0,5 dB 20 Hz–20 kHz (1073LB). −1 dB HF 48 kHz ≈ spec 50 kHz. K 0,9995: GHI 0,11 dB @20 kHz.
  - Kiểm độc lập T2_LM bằng tầng class A (spice thd, LINE30): dòng từ hóa T2 đi qua Q6 (63,8 mA) → Q6 cắt ở LF. THD @50 Hz +20 dBu: 0,045 H → 20,8 %; 0,1 → 0,022 %; 0,33 → 0,002 % (spec 1073 dưới 0,07 %). → Lp 180 mH của 1166VT mâu thuẫn với spec (đo không DC hoặc khác thiết kế): loại; T2_LM ≥ 0,1 H/nửa là bắt buộc.
- Kết quả FR (fixture mới, so 1 kHz): LINE30 10 Hz +0,92, 20 Hz +0,30, 20 kHz −0,38, 50 kHz −1,43 dB; MIC40 10 Hz +0,99, 20 Hz +0,32, 20 kHz −0,30, 50 kHz −1,17. Bướu LF ≈ 10–15 Hz = cộng hưởng Lm T2 với C29 330 µF (C29×10 thì mất bướu). So fixture cũ (10 H/10 H): ear GHI 0,25 dB @20 Hz.
- NHẠY (ghi một lần, không đuổi): T2_LM trong dải bằng chứng 0,1…1,5 H/nửa đổi FR 20 Hz +0,3…+1,1 dB (0,045 → ear SỬA 0,70 dB; 1,5 → GHI 0,21 dB) và đổi mức clip LF của Q6: @20 Hz THD trên 1 % từ +24 dBu (0,33), +20 dBu (0,2), +26 dBu (0,6); @50 Hz sạch tới +26 dBu với 0,33. Bench nâng lên VERIFIED: LCR sơ cấp VTB1847 có 64 mA DC ở 20–50 Hz.
- Lõi (lớp target-fit DSP, một tham số mỗi biến áp, AGENTS › Fit):
  - T1: FIT điểm 20 Hz +7 dBu → 0,5 %, KIỂM điểm 20 Hz +9 dBu → 1 % (mức ở sơ cấp T1, reports/G3_T1core_20Hz_target.csv; bậc 3, UNVERIFIED; "dBM" đọc là dBu). Vùng chạm tới (spice AC, ngõ ra +27 dBu): sơ cấp T1 −2,3 dBu ở LINE/MIC ≥ 30, +7,7 ở MIC20, +17,4 ở MIC10 @20 Hz → lõi T1 chỉ nghe ra ở MIC10/20 mức cao; LINE thấp hơn điểm fit ≥ 9 dB (THEORY: với độ dốc 2 điểm JLM ≈ V³, THD ≈ 0,02 % ở +27 dBu ra; nếu thấp mức là Rayleigh thì tới 0,17 %: DSP kiểm lại bằng chính model đã fit).
  - T2: không có điểm THD@LF của VTB1847/LO1166, chỉ cận trên: THD @50 Hz +20 dBu ra ≤ 0,07 % (reports/G3_T2core_50Hz_bound.csv, AMS 1073, bậc 3); đặc tính kiểm: H3 ≥ H2 nhẹ (SOS 1073LB). Lớp mạch đã cho 0,002 % ở điểm này → tham số lõi T2 bị chặn trên bởi cận đó; mặc định = cận trên (màu tối đa cho phép), UNVERIFIED. Lõi gapped mang 63,8 mA DC.
- Cho DSP: Lm T2 phải nằm trong tầng class A (dòng từ hóa qua Q6), không tách thành bộ lọc sau, vì nó quyết định clip LF.
- Bằng chứng: reports/G3_fr_LINE30.csv, reports/G3_fr_MIC40.csv, reports/ear_G3_LINE30_old.txt, reports/ear_G3_LINE30_T2lo.txt, reports/ear_G3_LINE30_T2hi.txt, reports/ear_G3_MIC40_T1C.txt, reports/ear_G3_MIC40_T2k.txt, reports/G3_thd_LINE30_20Hz.csv, reports/G3_thd_LINE30_1000Hz.csv, reports/G3_thd_T2LM_0.045_50Hz.csv, reports/G3_thd_T2LM_0.1_50Hz.csv, reports/G3_thd_T2LM_0.33_50Hz.csv, reports/G3_thd_T2LM_0.33_20Hz.csv, reports/G3_T1core_20Hz_target.csv, reports/G3_T2core_50Hz_bound.csv.
- Kết quả: THEORY + FIT bậc 4 (không có capture máy thật). Phần tuyến tính G3 đóng; lõi chuyển sang DSP 4a với đích trên.
- Phương án đã bỏ: Lp 180 mH (1166VT) vì vi phạm spec THD 50 Hz; Lm 20 H placeholder; mô phỏng lõi phi tuyến trong SPICE (kit: SPICE giữ biến áp tuyến tính).

### MP573_R2 · Trim P1 (chiều rheostat P1B) — PASS so manual, làm tròn (netlist MP573_R2 42b27d1c, từ MP573_R1)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| P1B | 1k → 1k | 1: P1B_T→—; 2: GND→—; HI: —→P1B_T; LO: —→GND; W: —→GND | R1 mô hình rheostat = x·1k, trái với chính ghi chú R1 "wiper nối đầu dưới (GND)": wiper nối LO thì điện trở là đoạn HI = (1−x)·1k. Cùng trục x với P1A (pot đôi một trục) |

- Kết quả: trim LINE30 1 kHz, trục P1 từ 0→1: −10,13 … +10,26 dB quanh giữa, đơn điệu (`reports/trim_R2_LINE30_1k.csv`). Manual: ±10 dB (số làm tròn): lệch 0,13/0,26 dB ở hai đầu. R1 chỉ cho −2,26 … +2,39 dB (lệch quá cột Sửa so manual: lỗi netlist, phát hiện ở DSP 4a khi dựng bảng trim). Gap G6 (chiều CW) còn UNVERIFIED: giả định CW = x tăng = gain tăng.
- Phương án đã bỏ: giữ R1 và đảo trục P1B trong DSP (DSP không sửa netlist; vá ở DSP làm lệch mọi tool khác).
- Bằng chứng DSP trên MP573_R2 (chi tiết ở mục DSP 4a/4b): `reports/verify_cpp_LINE30_noload.txt`, `reports/audit4b_LINE30_1k_2x.txt`, `reports/audit4b_LINE30_15k_2x.txt`, `reports/cpu_LINE30_linux.txt`, `reports/pluginval_strict10_mp573_win_2x.log`.
- Nguồn (S0, 2026-12-10): `sources/search_log.tsv` 10 dòng đủ 8 lớp, `sources audit` PASS khi chạy ở thư mục staging có sổ đặt ở gốc (kit chỉ đọc sổ ở gốc root, không đọc docs/). S005 (onsemi 2N6488 PDF) và S007 (FPO) BLOCKED. S010: "output stage… Class A with 70mA" khớp `.op` 63,8 mA trong dung sai P2.
- ACCEPT_SRC S002, S003: GroupDIY page images opened in the built-in browser 2026-12-10, all are avatars/emoji/dead 32x32 placeholders, no circuit data
- ACCEPT_SRC S004: GroupDIY 10468 thread images opened in the built-in browser 2026-12-10, avatars/emoji/dead placeholders only, the measurements are in the text
- (2026-12-10, đóng audit) Hai dòng ACCEPT_SRC trên là chấp nhận nguồn dạng text cho S002–S004: ảnh trên trang không chứa số liệu mạch, số đo T1 nằm trong text đã lưu ở `sources/ev/S002.txt`, `sources/ev/S003.txt`, `sources/ev/S004.txt`. Thang (2026-12-10): "không việc gì cần tôi cả", không cần duyệt riêng. Gate tính ACCEPT là thông báo, không phải FAIL.
- Bằng chứng anchor (14/12): `reports/anchor_MP573_20261214.txt` (PASS fit=1 holdout=13 fails=0; điểm DC JPK topic 5 msg 5 + t7359 m10615 vs DK op).

## Thứ tự block còn lại

1. (PLAN v4.1) Thread "Chốt chain" cắt netlist MP573_X (Line, SW4 30, knob = P1); DSP phải `dk emit` lại từ MP573_X.
2. Khi emit lại: giữ fast-path 4b (xem DSP bên dưới), OS 2x khi host < 88,2 kHz, glide P1 32 mẫu.

## DSP 4a/4b (MP573_R2 42b27d1c) · sản phẩm `dsp/MP573DK` (từ MP573DK_plugin_updated.zip 2026-12-04)

- Lịch sử (zip, kit 0.10, Linux): 4a emit `mp573_dk.h` (target-fit) + `mp573_circuit_dk.h` (--core off), param targetFit; 4b: tái dùng LU (null −176,6 dB), 1x 48 kHz lat 0 (null −66,2 dB), fast-path tuyến tính khi `dvNorm < 0.35` trong `gmk_dk_runtime.h` (sửa tay); CPU 2,00 %/8,79 % (nominal/+20 dBu, Linux); pluginval strictness 10 SUCCESS (`reports/pluginval_strict10_mp573.log`). Sổ zip ghi "ear 4a GHI 0,09 dB @20k": SAI, file `reports/ear_4a_LINE30.txt` ghi 0,401 dB @20 kHz (GHI), chạy lại kit 0.15.2 ra đúng 0,401.
- Kiểm lại 2026-12-10 bằng kit 0.15.2 `audit-4b` (oracle DK 8x, `--rs 150 --load OUT_P,OUT_N=24k` = điều kiện emit; LINE30, P1 0,5, targetFit on), product = `mp573_render` build MSVC trên máy BATROC:
  - 1x (bản zip): 1 kHz −10/0/+10/+20/+26 dBu null −111…−83 dB PASS, THD BỎ QUA (`reports/audit4b_LINE30_1k_1x.txt`, không tải: gain −0,256 dB là do thiếu `--load`; có tải −0,005 dB `reports/audit4b_LINE30_1k_1x_load.txt`); 50 Hz +20 dBu null −63,1 PASS (`reports/audit4b_LINE30_50Hz_1x.txt`). **15 kHz +20 dBu: alias thật 18 kHz −60,3 dBc** (H2 gập, `reports/spur_15k_1x_vs_2x.txt`) → 1x bị loại.
  - Sửa (DSP, không đổi netlist): `Engine.h` OS 2x khi host < 88,2 kHz (lat 49 mẫu @48k, báo PDC). 15 kHz +20 dBu: spur tệ nhất −90,5 dBc, null −87,5 dB PASS (`reports/audit4b_LINE30_15k_2x.txt`); 1 kHz 0/+20 null −111,1/−86,2 PASS (`reports/audit4b_LINE30_1k_2x.txt`). Verdict "SỬA H7–H9" trong file 15 kHz là lỗi đo của `ear --thd` (bậc hài vượt Nyquist, xem CASE_STUDY), không phải tín hiệu: FFT không có gì trên −90 dBc.
  - P1 (knob Gain v4.1) min/mid/max @ 0/+10 dBu: null −119/−113, −111/−101, −99/−86 dB PASS (`reports/audit4b_P1min_2x.txt`, `reports/audit4b_P1mid_2x.txt`, `reports/audit4b_P1max_2x.txt`).
  - P1 realtime: không cấp phát (setPots dùng buffer có sẵn, đọc code). Glide cũ (bước 0,01 mỗi 256 mẫu) cho xung HF −35,4 dB so rms khi vặn 0 → +10 dB; sửa thành 0,00125 mỗi 32 mẫu (cùng tốc độ 0,27 s cả hành trình): −52,1 dB, sau glide trùng bản cố định −156 dB (`reports/glide_P1_0_to_max.txt`). Ngưỡng −50 dB là THEORY (bị che bởi đổi mức 20 dB), chưa ABX.
  - CPU máy BATROC (MSVC, mono, 48 kHz, LINE30): 1x 2,95 %/15,1 % (nominal/+20 dBu); 2x 6,2 %/28,4 %; 15 kHz +20 dBu 2x 54,9 %. Lệch so Linux zip vì khác máy/compiler. Đo lại máy rảnh, 3 lần: 2x @48k 6,3 %/29,2–29,9 %, 96k (1x nội) 6,4 %/31,8 % (`reports/cpu_LINE30_win.txt`). +20 dBu liên tục là trường hợp xấu (Newton chạy mỗi mẫu, fast-path tắt).
  - `dk verify-cpp` (kit 0.15.2, g++ 16.2 -Werror, LINE30, 48 kHz ×2): C++ vs DK Python null −161,7 dB, alias@15k −87,7 dBc, CPU runtime kit (không fast-path) 4306 ns/mẫu = 41 % @96k; `--oracle-spice` gain −0,140 vs −0,141 dB PASS (`reports/verify_cpp_LINE30_noload.txt`). Có `--load 24k`/`--rs 150` thì oracle ngspice vẫn ra −0,141 (bỏ qua hai cờ này) → FAIL giả 0,25 dB (`reports/verify_cpp_LINE30.txt`, `reports/verify_cpp_LINE30_rs0.txt`): lỗi kit.
  - VST3 bản 2x (MSVC, JUCE C:\JUCE) + pluginval (Tracktion, Windows) `--strictness-level 10 --validate-in-process --skip-gui-tests`: SUCCESS (`reports/pluginval_strict10_mp573_win_2x.log`).
  - `gmk check` với `dsp:` = FAIL STALE (header kit 0.10 không có stamp `// gmk dk inputs`): đóng khi emit lại từ MP573_X. Kit runtime 0.15.2 KHÔNG có fast-path → emit lại sẽ xóa tối ưu 4b nếu không port lại.

- **2026-12-10 · X r3 (cloud, kit 0.15.2) · offset −0,25 dB + fast-path lõi.**
  - Offset −0,25 dB product/oracle (audit-4b X r2) = lệnh audit thiếu điều kiện emit. `dk thd` 1 kHz 0 dBu: không tải −0,138 dB, `--rs 150 --load OUT_P,OUT_N=24k` −0,390 dB; product −0,389. audit-4b 50 Hz +20 có tải: gain −0,000 dB (không tải −0,251) (`x/r3/evidence/audit4b_50_load_vs_noload.txt`). `audit-4b -h` không liệt kê `--load/--rs` dù nhận: lỗi tài liệu kit. Không phải lỗi DSP.
  - **Lỗi thật (DSP, không đổi netlist):** fast-path port tay (dvNorm < 0,35, lõi chia LS) tuyến tính hóa luôn lõi T1/T2 → mất H2 lõi LF: runtime kit 20 Hz +4 dBu H2 −55,6 dBc, fast-path −170; null program bass +4 dBu RMS −53 dB, 30 Hz +14 dBu −54 dB. Audit trước chỉ có 1 kHz + 50 Hz +20 (ở đó Newton chạy) nên lọt. Negative control: audit-4b r2 30 Hz +14 dBu = FAIL SỬA (null −49,8, H2 −57,2/−89,1) (`audit4b_r2neg_30.txt`). Lỗi này cũng có trong MP573DK độc lập (cùng runtime).
  - Sửa r3b (`gmk_dk_runtime.h` 9d37f681): trong fast-path lõi giải chính xác (Newton ncore×ncore trên cổng lõi, BJT tuyến tính quanh DC; v = vLin − M x, M = (I+Km Ji0)^-1 Km[:,lõi]); guard chỉ còn mối nối BJT. Phương án loại: siết guard lõi 0,05 LS (đúng, null −72 dB program, nhưng CPU X 48k gain+10 22 → 54 %, 96k 63 → 149 %).
  - audit-4b r3b (oracle DK 8x, có tải, P1 0,5, product 96 kHz): 1 kHz −10/0/10/20/26 dBu null −119,1/−115,3/−105,4/−89,5/−96,6; 20 Hz 4/10/20 −100,5/−94,9/−91,5; 30 Hz 4/14 −107,1/−97,6; 15 kHz 14/20 −107,8/−89,7; 50 Hz 4/16/20/26 −114,1/−101,1/−99,3/−102,6 (r2: 50 Hz +20 −59,9 thô). Gain ≤ 0,001 dB, THD mọi bậc BỎ QUA. So runtime kit (`nt` sine + program): LF −94…−108 dB, program −6/+4/+10/+16 dBu −100,8/−90,7/−79,8/−76,0 dB, 0 Newton fail.
  - CPU (ns/mẫu @96k mono, Xeon cloud): nominal 1 kHz 517 (r2 371, kit 3593); program +4 dBu 562 (r2 363, kit 4837). X stereo 48k nominal 22,8 % (r2 17,8 %).
  - Ghi chú đích: lõi target-fit cho H2 −43,6 dBc @20 Hz +20 dBu (oracle DK), khác SPICE G3 −79 dBc (deck SPICE không có lõi bão hòa). PLAN v4.1 "20 Hz H2 −79 dBc @+20" là số SPICE không lõi; màu LF thực trong X đến từ lõi T1/T2 UNVERIFIED (T2 chỉ chặn trên 0,07 % @50 Hz +20).

## Trả lại từ DSP

- 2026-12-04 · DSP 4a (bảng trim) · trim R1 chỉ ±2,4 dB so manual ±10 dB → HW sửa chiều P1B, lock MP573_R2 (đóng).

- 2026-12-10 · Q6 2N6488: card PROXY Cordell thay bằng fit datasheet onsemi 2N6487/D Rev.16 (S013, chéo S014; Fig.8/10 số hóa tay spice/2N6488_onsemi_fig8_fig10.csv, UNVERIFIED plot-read, chưa có curve-check máy thật), bỏ 2N6488_ALT; P2 trim lại 0,11287 (3,000 V R47). Đổi card BỎ QUA dưới ngưỡng tai mọi bài (gain ≤ 0,009 dB, clip LINE60 trùng): reports/q6_card_swap.txt. DSP emit từ MP573_X phải dùng P2=0.11287.
- 2026-12-10 · Q1–Q5 BC550C & T2 VTB1847/VTB1148 & SOS bench (nâng cấp từ nguồn chính hãng/lab trên internet):
  - `BC550C`: thay card proxy Cordell 2011 (`+167,36 %` sai số Ic @2mA/5V, `VAF=162`) bằng model chính hãng **Nexperia `BC850C`** (`S017`, Ext `42/2018`, `2026-03-10`; khớp datasheet **Philips `BC549; BC550` 1999** `S021`: `Ic` `1,73 %`, `hFE` `4,46 %` @2mA/5V -> **`VERIFIED`**, `evidence/curve_BC550C.txt`). Ở `LINE30` sạch khác biệt BỎ QUA (`Δgain 0,009 dB`, `ΔH <= 0,7 dB`), nhưng ở `LINE60 0 dBu` clip (+29,2 dBu) Nexperia `VAF=66,64` cho H2 giàu hơn `+14,4 dB` (`-38,8` vs `-53,2 dBc`) và phơi bày giới hạn thật của solver DK khi thiếu `TR=800 µs` ở bão hòa C-B cực hạn (`audit-diff LINE60 -30..-5 dBu` PASS `<= 0,16 dBc`).
  - `T2 Carnhill VTB1847/VTB1148` & `P2_x`: nâng cấp `T2_DCR` từ số `"approximate"` của Carnhill (`6:6 / 20:20 Ω`, `S016`) lên số đo phòng lab **Louis Woods (2019)** Table 3 `VTB1148` (`8:8 / 21:21 Ω`, `S015`) khớp đo thực tế hai bo `VTB1847` (`8,2+6,9 / 21,9+21,8 Ω`, `S019`), `P2_x = 0,12039` (`A2_E6 = 3,000001 V`, `I(Q6) = 63,83 mA`). Woods Fig. 28–29 (`0,00 dBr @20 kHz`, `-10° @20 Hz`) bác bỏ việc dùng trực tiếp số đọc LCR 20 Hz `14 mH` ở HF (làm rớt `-10,6 dB @20 kHz`), củng cố `T2_K = 0,9999` và **SOS review (`S018`)** (`THD 0,008% @1kHz +40dB`, `clip +30 dBu`).
  - Emit lại `mp573_dk.h` (`e94bc347`) + hiệu chuẩn `Strip.h kMp573LineUp = 1.0631` (`+0.532 dB`): `verify-cpp --oracle-spice` PASS (`gain -0.534 vs -0.534 dB`, diff `0.0003 dB`, null `-151.97 dB`), `audit-4b` 1 kHz/15 kHz PASS (null `-89,5..-109,6 dB`), `verify_x.py` 16/16 PASS (`cal -18.003 dBFS`), `pluginval` s10 `SUCCESS`, `bench` 48 kHz mono `12,43 %` (`reports/cpu_LINE30_linux.txt`).

- **2026-12-10 · Phase 2 · Phân vùng mạch MP573 tại `A1_E3` (`gmk dk partition`) + NEON/StageChain runtime (`gmk_dk_runtime.h` `3dbb451e`, `mp573_dk.h` `a3cc45da`):**
  - Kiểm chứng lõi `T1` tại `20 Hz +20 dBu`: bỏ `T1_SAT` làm null rớt còn `-57.44 dB` (tệ hơn `-60 dB`) → Stage 1 bắt buộc giữ `T1:CORE` (`nv=1`), tuyến tính hóa `Q1–Q3` quanh điểm DC (`M=48, ns=20, nv=1`).
  - Điểm cắt `A1_E3` (0 vòng phản hồi toàn cục, `Z_out = 0.527 + 0.015j Ω`, `rs2 = 0.527 Ω`, `v1_dc = 12.5682 V`), giữ nguyên `C22/R39/SW4C30/P1A/P1B/A2/Q4-Q6/T2` trong Stage 2 (`M=40, ns=15, nv=7`, giảm từ monolithic `M=92, ns=35, nv=14`).
  - Oracle vs monolithic (`96 kHz, +20 dBu`, `P1 ∈ {0.0, 0.5, 1.0}`, `50 Hz / 1 kHz / 15 kHz`): null `-69.71 .. -95.11 dB` (PASS `<= -60 dB`).
  - `dk verify-cpp --oracle-spice` PASS (`reports/verify_cpp_LINE30_noload.txt`: `null -97.43 dB`, `dc 5.0e-5 V`, `gain -0.534 vs -0.534 dB`, diff `0.0003 dB`, `alias@15k -88.4 dBc`); `audit-4b` 1 kHz +4 dBu & 15 kHz +20 dBu PASS (`BỎ QUA`, `reports/audit4b_LINE30_1k_2x.txt`, `reports/audit4b_LINE30_15k_2x.txt`).
  - CPU Linux x86_64 (`reports/cpu_LINE30_linux.txt`): MP573-only stereo `48 kHz` giảm từ `22.140%` (r5) xuống **`8.173%`** (`2.71x` nhanh hơn), `96 kHz` giảm từ `23.106%` xuống **`8.592%`** (`2.69x` nhanh hơn); toàn bộ V-STRIP X stereo `48 kHz` giảm từ `40.118%` xuống **`20.083%`**. Đồng bộ byte-for-byte cả 3 thư mục (`mp573_gate/dsp/source/`, `mp573_gate/dsp/MP573DK/Source/`, `vstripx_src/source/mp573/`).

- **2026-12-12 · Chuyển V-STRIP X front từ `LINE30` sang `MIC10` (`RLY2=LO`, `SW4=10`, bỏ pad −26 dB để biến áp T1 + tầng Class-A Q6/T2 hoạt động thật, không đổi netlist `MP573_R2.net` `42b27d1c`):**
  - `gmk dk emit` `cfg_MIC10` (`mp573_dk.h` `5eb1c5f4`), đo lại bảng trim P1 `MIC10` (`reports/trim_R2_MIC10_1k.csv`, `mp573_trim.h` `33a50951`, dải `−10,09 … +10,18 dB`), đồng bộ 3 thư mục (`mp573_gate/dsp/source/`, `mp573_gate/dsp/MP573DK/Source/`, `vstripx_src/source/mp573/`), cân lại `Strip.h kMp573LineUp = 0.400442` (`−7.949 dB`).
  - `dk verify-cpp --oracle-spice`: `null −174.44 dB` (`PASS <= −120 dB`), `dc 2.5e-8 V`, `oracle ngspice +7.949 vs +7.949 dB` (`diff 0.0003 dB`), `alias@15k −89.8 dBc`; `audit-4b` 1 kHz `+4 dBu` (`−103.5 dB`) & 15 kHz `+10 dBu` (`−91.4 dB`) đều `=> BỎ QUA`; CPU MP573-only stereo `9.35% @ 48k / 9.49% @ 96k`, V-STRIP X stereo `18.22% @ 48k`; `verify_x.py` 18/18 PASS.

- **2026-12-12 · Final Release Audit & Exact Signal-Dead Pruning (`mp573_dk.h` `dc8fd130`, `gmk_dk_runtime.h` `88c3afed`):**
  - **Root cause CPU `MIC10`**: ở cấu hình `MIC10` (`SW4?10=HI`), tầng `A1` (`Q1–Q3`, `BA283NV`) bị bypass hoàn toàn bởi `SW4` và chỉ nối với nguồn DC lý tưởng `VP` (24,0 V) + `GND` (xác nhận trên trang chính thức Sound Skulptor MP573: tầng đầu bị ngắt ở hai nấc gain thấp nhất 10/20 dB). Bổ sung `dk.prune_signal_dead()` trong `gearmodkit` tự động cắt chính xác mọi tầng chỉ nối `VP`/`GND` (không xấp xỉ, `null -219 dB` trên unit test), giảm `cfg_MIC10` từ `M=92, ns=35, nv=14` xuống **`M=61, ns=24, nv=8`** (`Q4–Q6` + lõi `T1, T2`).
  - **Kiểm chứng phần cứng (đọc toàn văn nguồn gốc)**: tải trực tiếp model SPICE chính hãng **ON Semiconductor `2N6488.SP3` / `2N6488.LIB`** (Dec 17, 2003, MODPEX, từ `onsemi.com/products/.../2n6488`) và kiểm chéo với 12 điểm vector datasheet `2N6487/D` Rev.16 (`fit_curve.py verify`): bản `2N6488.SP3` của hãng tối ưu cho vùng switching 4–5 A nên sai số vùng 0,01–0,2 A rất lớn (`max_rel_err 846,27%`, `hFE max 83,78%`), trong khi card fit datasheet hiện hành (`spice/models.lib`) khớp tốt hơn nhiều (`max_rel_err 71,56%`, `hFE max 10,82%`, `median 3,96%`). Chạy `dk thd` `MIC10` 1 kHz `4/14/18/20 dBu` chênh lệch `H2/H3` giữa hai card hoàn toàn dưới ngưỡng tai (`< -76 dBc`, `BỎ QUA`) -> giữ nguyên card fit datasheet hiện hành. Đối chiếu toàn văn luận văn **Louis Woods (2019)** (Table 3, pp. 53–54, 71, 82–84, 90–91, 136–141) xác nhận các thông số `VTB1148` (`1+1:1.7+1.7`, DCR `8/21 Ω`, FR `0 dBr @20 kHz`, `-10° @20 Hz`) đã đồng bộ chính xác trong `docs/sync_map.tsv`.
  - **Bằng chứng sau re-emit & dọn file rác** (đã xóa `dsp/MP573_X_reemit.zip` và `docs/HANDOFF_VSTRIPX.md`):
    - `reports/verify_cpp_LINE30_noload.txt`: `# mode: monolithic`, `null -170.36 dB` (`PASS <= -120 dB`), `dc 1.1e-08 V`, `nl=8 state=24 newton=2.90/4`, `CPU 1647.7 ns/spl (31.64% @ 192k, 3.2x RT)`, `oracle ngspice +7.949 vs +7.949 dB (diff 0.0003 dB)` PASS.
    - `reports/audit4b_LINE30_1k_2x.txt` (3 mức `4 / 14 / 18 dBu` @ 1 kHz, 2x OS vs Oracle 8x): null `-122.7 / -122.4 / -122.4 dB`, gain `-0.001 dB`, mọi bậc hài & spur `=> BỎ QUA`; `reports/audit4b_LINE30_15k_2x.txt` (`15 kHz @ 10 dBu`): null `-93.0 dB`, spur `-146.2 dBc` `=> BỎ QUA`.
    - `reports/cpu_LINE30_linux.txt`: MP573-only stereo `8.72% @ 48k / 8.49% @ 96k` (nominal), `+14 dBu: 40.16%` (từ `66.65%`, `-39.8%`), `+20 dBu: 65.54%` (từ `111.02%`, `-41.0%`).
  - **CPU runtime 14/12 (kit 0.16.5, `gmk_dk_runtime.h` `88c3afed` -> `78c54df5`, cùng nghiệm, không đổi thuật toán/ngưỡng Newton):** reciprocal tính sẵn cho BJT, chuỗi Taylor cho lõi bão hòa nhỏ-tín-hiệu, `refreshJ`/`luSolve` dùng con trỏ + `invd`, fast path unroll `ncore==2`. MP573-only stereo, min of 5 xen kẽ cũ/mới: 48 kHz level 0/+12/+20 `6.67->5.15 / 24.53->19.82 / 48.11->39.01 %`; 96 kHz `6.96->5.41 / 26.51->21.43 %` (`reports/cpu_LINE30_linux.txt`, `../../vstripx_src/evidence/bench_runtime_0165_20261214.txt`). `dk verify-cpp --oracle-spice` làm lại: `null -165.19 dB` (`PASS <= -120 dB`), `dc 2.1e-08 V`, `gain +7.949 vs +7.949 dB`, `alias@15k -89.5 dBc` (`reports/verify_cpp_LINE30_noload.txt`). Lệch so với `88c3afed` ≤ 2.3e-9 V (16 ca, scratch); strip render null `-155 .. -170 dB` (program 0/+12, sine 1k).
  - **audit-4b làm lại 14/12** (JUCE 8.0.4 dựng `mp573_render` trong container, product 96 kHz vs Oracle 8x, cùng điều kiện emit): 1 kHz `4/14/18 dBu` null `-122.7/-122.4/-122.3 dB`, 15 kHz `10 dBu` null `-93.0 dB`, mọi bậc hài/spur `=> BỎ QUA` (số khớp bản 12/12 trước đổi runtime) (`reports/audit4b_LINE30_1k_2x.txt`, `reports/audit4b_LINE30_15k_2x.txt`); `check --release` PASS. Đã thử và bỏ vì sai nghiệm hoặc không lợi: thoát Newton theo tốc độ hội tụ, bỏ refreshJ ở it==1, predictor bậc 2, thoát solveCores sớm (cho −28 V thay vì −24,29 V ở hot_glide). Program +20 dB (input clip, ~50 V) null cũ/mới `-57.9 dB` nhưng cả hai so với bản dung sai chặt `-53 / -51 dB`: vùng quá tải phi vật lý, nhạy dung sai ở bản cũ.
  - **Adaptive rate (1x khi tín hiệu nhỏ, 2x khi lớn) — BỎ, lập luận chưa đo đúng điểm làm việc:** Strip đã dùng 1x từ host ≥ 88,2 kHz (`kTwoXFrom`). Ở host 48 kHz, 1x (48 kHz) và 2x (96 kHz) cùng một mạch qua song tuyến tính cho đáp ứng khác nhau ở HF (`dk fr` `reports/rate_1x_vs_2x_fr_20261214.txt`: chênh pha 5,5° ở 12,1 kHz và 29° ở 20 kHz, ngưỡng tai 5°). Lưu ý: lệnh `dk fr` đó không có `--rs/--load` và cho độ lợi −71 dB, không phải điểm làm việc MIC10 (+7,949 dB), nên chỉ dùng được như bằng chứng HƯỚNG (méo tần số do song tuyến), không phải số tuyệt đối của sản phẩm. Chuyển rate theo mức còn gây nhảy FR/trạng thái; không làm.
  - **Độ lợi cả 12 vị trí (14/12, `reports/gain_12pos_vs_manual_20261214.txt`):** DK C++ vs ngspice lệch ≤ `0,0010 dB` ở mọi vị trí MIC/LINE 10…60 (`gain +7,949 … +57,304 dB` MIC, `-20,256 … +29,013 dB` LINE). Vs manual (danh nghĩa): LINE−MIC = `-28,2 dB` thay vì `-26`: giải thích bậc một bằng pad 470 Ω tải bởi 1200 Ω (`-29,2 dB` tính tay, +0,9 dB từ nguồn 150 Ω), tức theo sơ đồ, không phải lỗi model. MIC lệch `-2,05…-3,10 dB` so với danh nghĩa: 1,02 dB do nguồn 150 Ω/1200 Ω, phần còn lại CHƯA giải thích; bước 40→50 `9,28 dB`, 50→60 `10,40 dB` (danh nghĩa 10). Không có số đo máy thật nên không kết luận đúng/sai; không đổi DSP.
- 14/12 (CPU, active-set): bug in `solveActiveSet` confirmed by reading code (BE ports flagged by the BC-forward test `vdc+d>0.3`, template lines 1089/1212; reported from another chat with nv=14). Re-measured here (NV=8): B4 patch gives -23/-14/-6/-4/-2 % CPU at sin1k -12/-9/-6/-3/0 dBFS, -4..-6 % on program, but not the same solution (null -78..-96 dB vs 0.16.5, max 71 mV at prog +20) and the regression test still fails (73 % vs 5 % limit) because na=6 of nv=8. NOT applied; runtime stays 78c54df5. Revisit only for a larger-nv gear. Numbers: `vstripx_src/evidence/activeset_B4_eval_20261214.txt`.
- 14/12 (anchor, đề xuất "neo MP573 bằng targets.tsv" — thử, KHÔNG làm): `gmk anchor` thử trên MIC40 (`reports/anchor_trial_MP573_20261214.txt`). (1) `fr_db` dùng `gmk ac` (Q để hở, XFMR lý tưởng) → 10 Hz vs 1 kHz ra −89,7 dB, sai hoàn toàn (spice/DK ≈ +1 dB): không neo được FR MP573 qua `anchor`. (2) Số máy có điều kiện đủ để kiểm: không có — SOS (S018, đọc lại 14/12): THD 0,008 % KHÔNG ghi mức/tần số/gain; BW ±1 dB 10 Hz…>40 kHz "kể cả gain max" KHÔNG ghi Zs; max in +20/+17/+3 dBu không ghi tiêu chí méo; LED +27 dBu ngõ ra; trang KHÔNG ghi "clip +30 dBu" như ghi chú S018 trong manifest (cần xem lại ghi chú). (3) `out_dbu` chạy được (độ lợi), nhưng manual chỉ cho danh nghĩa không dung sai; mô hình lệch −2,05…−3,10 dB nên hàng có tol ≥ 3,5 dB chỉ bắt lỗi ≥ 3,5 dB và sẽ đổi trạng thái sang ANCHORED trong khi chưa neo gì đáng kể. Quyết định: giữ UNANCHORED, không thêm `targets:`; nhãn đúng hơn số hàng giả. Lỗ hổng kit: `anchor fr_db` không từ chối khi đường tín hiệu có phần tử phi tuyến/biến áp (cần duyệt nếu muốn sửa).
- 14/12 (anchor MP573 NEO ĐƯỢC — thay dòng "thử, KHÔNG làm" ở trên cho điểm DC): JPK topic 5 msg 5 (REV2.2, ±10 %, ref TP2, không tín hiệu) 12 điểm A..L vs DK op, MIC40 trim min, P2=0.11162: `reports/anchor_MP573_20261214.txt` PASS fit=1 (L) holdout=11 fails=0; sai lệch ≤0.21 V. K = dây vàng T2 (JPK t7359 m10615: vàng +22.3 V, cam/đỏ ≈23 V, nâu +24 V) ánh xạ A2_OUT (22.15 V), thêm hàng T13/T14: PASS fit=1 holdout=13 fails=0. Chữ C→VPM là ứng viên, các chữ còn lại theo vai trò linh kiện, mức component CHƯA xác minh. AC trace cùng post (pin7/TP1/dây vàng) lệch ≤0.33 dB qua `spice ac` (`reports/probe_t5_ac_20261214.txt`); TP1=A1_OUT và dây vàng=A2_OUT là giả định. Không đổi DSP.

- 14/12 (số Sound Skulptor SS087–SS089, staff forum): DCR T1/T2 khớp netlist/sync_map. Clip: máy 'khoảng +27 dBu' (LED đỏ +24), model LINE30 1 kHz bắt đầu clip giữa +27,7 và +28,7 dBu (`reports/clip_LINE30_1k_20261214.txt`), lệch ~1,5 dB; điều kiện máy không nêu, mức này cao hơn 0 dBFS (+22 dBu) → không sửa.

- 2026-12-15 · MP573DK standalone crash: `mp573_dk.h` chỉ còn 1 config fit (MIC10) nhưng `Engine::configIndex` cộng 12 khi Target Fit bật (mặc định) → đọc ngoài `models` (SIGBUS, ASan). Sửa: chỉ dùng fit khi index tồn tại, còn lại dùng config circuit. Không đổi số của MIC10 fit (audit-4b chạy lại: 1 kHz -122,7/-122,4/-122,3 dB, 15 kHz -93,0 dB). Hạn chế còn lại: Target Fit chỉ có tác dụng ở Mic 10 dB. Tên file `*LINE30*` trong reports là tên cũ; cấu hình đo là MIC10.
- 2026-12-15 · Kit 0.16.10: anti-windup nút pole op-amp trong runtime; MP573 bằng chứng chạy lại, số trùng bản 14/12.
- 2026-12-15 · Kit 0.16.15: runtime DK dừng Newton theo ước lượng sai số (`GMK_DK_STEP_TOL` 1e-7 V). MP573 bằng chứng chạy lại: 4b 1 kHz −122,7/−122,4/−122,3 dB, 15 kHz −93,0 dB (trùng bản trước), verify-cpp PASS; CPU +12/+20 dB giảm 14–24 % (`reports/cpu_LINE30_linux.txt`).
- 2026-12-16 · Kit 0.16.16: runtime thêm dòng lưới triode (MP573 không có đèn); bằng chứng chạy lại, số trùng bản 15/12.
- 2026-12-16 · Kit 0.16.17: runtime thêm bước cứu Newton (chỉ chạy khi không hội tụ); bằng chứng chạy lại.
- 2026-12-16 · Kit 0.16.19: ước lượng sai số Newton sửa cho đèn; vòng lặp biết trước cỡ ma trận; bằng chứng chạy lại, null 4b không đổi, CPU 15 kHz +10 dBu xem cpu_LINE30_linux.txt.
- 2026-12-16 · Kit 0.16.24: runtime đổi (stereo SIMD, LU mở vòng). Đo lại cả 5 bằng chứng: 4b 1 kHz, 15 kHz `BỎ QUA`, verify-cpp null −138 dB, anchor 14/14, CPU +20 dB 37,7 → 29,6 % (`reports/cpu_LINE30_linux.txt`).
- 2026-12-16 · Kit 0.16.25: runtime `339cae4d` (điểm khởi đầu Newton từ LU cũ, cùng nghiệm). Đo lại cả 5 bằng chứng: 4b 1 kHz, 15 kHz `BỎ QUA`, anchor 14/14, CPU +20 dB 48k 38,3 → 25,7 %, 96k 43,0 → 24,4 % (`reports/cpu_LINE30_linux.txt`).
- 2026-12-17 · Kit 0.16.26: runtime `25fe12ac`; MP573 ra giống từng bit, CPU như cũ. Đo lại cả 5 bằng chứng để khớp dấu DSP.
- 2026-12-17 · Kit 0.16.27: runtime `9d04784f` (thêm bản tối ưu cho cỡ mạch khác; MP573 không đổi). Đo lại 5 bằng chứng để khớp dấu DSP.
- 2026-12-18 · Kit 0.16.28: runtime `50d69647` (bảng cổng cho mạch cố định; MP573 có pot sống nên không dùng bảng, vẫn Newton). Đo lại cả 5 bằng chứng: anchor PASS, verify-cpp null −157,50 dB (như cũ), 4b 1 kHz −122,7/−122,4/−122,3 dB và 15 kHz −93,0 dB (trùng từng số bản 0.16.27), CPU xem `reports/cpu_LINE30_linux.txt` (+12 dB kém hơn 1,8 điểm, chưa rõ có phải nhiễu VM).
