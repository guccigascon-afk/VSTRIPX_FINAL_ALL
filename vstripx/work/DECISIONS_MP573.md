# MP573 → V-STRIP X front | Quyết định (GĐ1 xong, GĐ2 gần xong, G3 đóng phần tuyến tính 2026-12-03)

> **SUPERSEDED** (bản 2026-12-03, chỉ tới G3). Sổ MP573 hiện hành: `x/r3/DECISIONS_MP573.md` (có MP573_R2, 4a/4b, r3). Giữ vì có lịch sử G1–G3.

## Gate

- netlist: netlist/MP573_R1.net
- golden: netlist/MP573_R1.net
- reports:
- board: MP573
- dsp:

## Netlist (nguồn duy nhất)

| Tên | sha256 (8) | Ngày | Thay đổi | DSP khớp (check_sync) |
|---|---|---|---|---|
| MP573_R1 | b0908cc7 | 2026-12-03 | golden: đường tín hiệu + bias (xem header file). Audit PASS 105 row/62 net. 76/76 trị số R/C/Q khớp partslist-04 (script); T1/T2 theo Carnhill (T2 1:1.7, partslist SS ghi 1:1.5, theo hãng) | chưa có DSP |


## Quyết định tự chốt (Thang: "tự duyệt", tiêu chí minimal mod/build/netlist/CPU)

1. X = `MP573 -> Palette (CTX -> SS VCA 2181 + G2 Derr det -> 15IPS -> JFT)`. Bỏ S1 (chèn giữa tầng), bỏ relay K1, bỏ FA38/Toneloc/Mojo (CPU), Blend và FATSO clamp để sau (ngoài phạm vi minimal).
2. Xây trên ColourStrip 0.5.3 (netlist G4b 8a73ebaa): thêm board MP573, không đổi trị số Palette.
3. Sound brief v1 mục 7, bỏ dòng 4 (HF clamp).

## Đích và cách đo

- Tham chiếu: Sound Skulptor MP573 schematic Rev 2.3, partslist PCB 2.3, setup guide 2.1 (bias 3,0 V trên R47; V+ 24,0 V), user manual 2.1 (gain 10–60 dB, trim ±10 dB, Imp +6/−26 dB). Capture máy thật: NOT AVAILABLE.
- Điều kiện: LINE (pad −26 dB) ở mọi lần đo nếu không ghi khác; trim giữa; RLY3 1200 Ω; 48V off; phase normal.
- Mức neo Palette: 0 dBFS = +22 dBu (StripEngine, chốt 2026-11-23) hoặc +18 dBu (STRIP_PLAN Colour Strip 4); hai project lệch nhau → hỏi Thang một lần khi ghép (gap G5).

## Gap

| Gap | Ảnh hưởng | Cần gì để đóng | Proxy đang dùng |
|---|---|---|---|
| G1 2N6488 card hãng | H2/H3 Q6, bias | card onsemi/Central (không tải được: 403/binary) | Cordell MJE15032C; ALT BD139C: lệch bias 1,6 mV |
| G2 BC550C card | Q1–Q5 | card Nexperia BC850C (không lấy được) | Cordell BC550C (cùng file đã dùng ở FA38) |
| G3 Lm, leakage, lõi T1/T2 | FR 10–30 Hz, headroom LF của tầng class A, méo lõi | ĐÓNG phần tuyến tính (Block 2). Lõi: T1 có đích fit + kiểm; T2 chỉ có cận trên | T1: số đo 10468 (bậc 3). T2: FIT bậc 4, NHẠY (Block 2) |
| G4 ánh xạ tiếp điểm RLY3 (300/1200) | mode 300 Ω | đọc ảnh chưa chắc | UNVERIFIED-ảnh, chỉ mode 1200/LINE được dùng |
| G5 mức neo dBFS Palette | ghép | Thang chọn +18 hay +22 | — |
| G6 chiều CW P1 (trim) | trim | UNVERIFIED | giả định CW = tăng gain |
| G7 SW3 phase, SW1 phantom, DI, VU, PSU | ngoài đường | — | cố ý bỏ khỏi netlist |

## Block

### 1. MP573 golden — PASS (MP573_R1)
- Kết quả: audit PASS; trị số khớp partslist; .op với P2 x=0,11162 → V(R47)=3,000 V, I(Q6)=63,8 mA (setup guide: ≈65 mA, 3,0 V). Gain 1 kHz LINE, trim giữa, SW4: 30→−0,16 dB, 20→−10,25, 40→+9,84, 50→+19,12, 60→+29,40 (manual: 10…60 dB − 26 dB LINE, tức −16…+34; số đo thấp hơn 4 dB ở 60 dB do A1: ghi nhận, chưa so được thêm). FR 30 Hz: −0,04 dB, 10 kHz −0,13, 20 kHz −0,31, 40 kHz −0,78 (dưới ngưỡng tai trong dải nghe).
- THD (1 kHz, gain 30, vi sai ra): H2 −96,5 dBc @0 dBu, −87,6 @+20, −80,8 @+26; clip cứng ở +30 dBu (H3 −24 dBc). Gain 60 clip ở A1 khi ngõ ra A1 ≳ +15 dBu.
- NOT RUN: so với manual ở mọi vị trí SW4, mode 300 Ω, NOT AVAILABLE: capture thật.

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

## Thứ tự block còn lại

1. Ghép mức MP573 → Palette (G5) và Zin vào THAT1256.
2. DSP MP573 (oracle), mốc: FR/THD ở `reports/G3_*` + SPICE THD ở `spice/`; lõi T1/T2 theo Block 2.
3. 4b: rút gọn; CPU.
