# TS500 (donor = đích) | Quyết định — VDLTS500

## Gate

- board: MAIN
- map: sync_map.tsv
- lib: spice/models.lib
- sources: sources/manifest.tsv
- targets: targets.tsv
- dsp: source/ModelData.h+sync_map.tsv@MAIN
- dsp_src: source/*

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| TS500 golden r2 | `../fixtures/ts500_r2/TS500.net` | 1331c01e | 2026-12-01 | golden (Project, sha text Project; DSP khớp: VDLTS500 0.1.4 `ModelData.h`: PASS 36 hằng, `--board MAIN`; bản chép nguyên = `../fixtures/ts500_r2/TS500.net`) |
| TS500 r3 HD1 Foster | `../fixtures/ts500_r3/TS500.net` | 278d31f2 | 2026-12-06 | TS500 golden r2 |
| TS500 r4 T2 ratio | `netlist/TS500.net` | 0cf0dfe4 | 2026-12-14 | TS500 r3 HD1 Foster |

Bản mới nhất ở dòng cuối. Agent đọc dòng này đầu mỗi phiên.

## Đích và cách đo (chốt 2026-12-01)

- Tham chiếu: số đo phần cứng thật trên forum Sound Skulptor (JPK + 4 builder), `docs/TS500_HW_EVIDENCE_FORUM.md`. Bảng test chính thức topic 83 ưu tiên; 10 kHz kém tin (DMM).
- Sound brief: (1) xanh: tròn, ấm, gần trong suốt, LF bump theo tốc độ; (2) vàng: nén mềm, đỉnh HF tròn trước (pre-emphasis vào bão hòa), bass dày; (3) đỏ: méo lẻ của clamp/U3b, Mid lệch nửa sóng; (4) OUTPUT cao + DRIVE cao: class A cắt nửa âm (H2); (5) Lo/Mid/Hi khác nhau bằng headroom, không bằng EQ.
- Điều kiện: XLR in, hai pot ở 10 trừ khi ghi khác; DRIVE tái lập bằng TP1 đo được (JPK 1.4 VAC @ 0.4 VAC in).
- Dung sai: tỷ số TP ±0.5 dB; bảng LF ±1 dB sau offset chung, offset tuyệt đối ±1 dB; 10 kHz ±1 dB.
- Ngưỡng: tai người (bảng AGENTS.md).
- Mốc mức của donor: setup guide TP2 6.5 VAC = 3 dB dưới clip (13 V pk); 0 dBFS = +22 dBu.

## Gap

| Gap | Ảnh hưởng | Cần gì để đóng | Proxy đang dùng |
|---|---|---|---|
| HD1 bão hòa lõi trên TP2 6 VAC | HD1, mức đỏ | Sweep TP3/TP2 theo mức ở 100 Hz trên một máy | tanh `kCoreSatH` 2.725 [target-fit, UNVERIFIED, tắt được] |
| HD1 Rayleigh/hysteresis mức rất thấp ("expander", topic 329) | HD1, đuôi reverb | TP3/TP2 ở TP2 0.1–1 VAC | tắt (η = 0; dữ liệu cho η ≤ ~0.10) |
| HD1 giá trị chưa có trong netlist | HD1 | HW ghi Rdc/L vào netlist | `kHeadC` 0.5099 trong DSP |
| T1: OEP Z3002 [I: ảnh board, MU524 parts list, DCR 2.2k] — ĐÓNG 0.1.6 | I/O | — | Z3002E datasheet: DCR 2k1/2k2, 61.2 H, THD 1% @ +20 dBu (giả định 20 Hz) |
| T2 part (không khớp A262A2E, VTB1847, CMOQ-2S) | class A LF | Số part | DCR 5.2/23 Ω cho tải class A; lõi lý tưởng (kéo từ ~0 Ω) |
| Tải sau T2 | class A ngưỡng âm | Thiết bị của người dùng | 10 kΩ |
| Z2V4 đường cong | SAT Mid/Hi | Datasheet/đo | đường cong điển hình; kiểm gián tiếp qua tỷ số SAT (PASS) |

## Block

### HD1 + U2b — PASS (netlist TS500 golden r2)

- Thay đổi: "U2b nghịch đảo đúng coil, tỷ số 1" → tỷ số c: ρ(s) = c·Zf∞·Y(s). `kHeadC` 0.5099 (fit trên JPK TP3/TP2 1 kHz). Suy ra HD1: Rdc ≈ 1.1 Ω, 7.4 mH @100 Hz → 3.6 mH @1 kHz.
- Lõi: tanh `kCoreSatH` 2.725, fit bình phương nhỏ nhất trên tilt Christoph + SAT Mid/Lo, Hi/Lo (5 máy). Hàm cost phẳng khi Hs > 1.7: dữ liệu chỉ nói HD1 gần tuyến tính ở TP2 2–6 VAC.
- Kết quả: `tests/bench_jpk.cpp` 23/23 gate PASS (đếm lại 2026-12-01; số "18" trước đó là đếm sai). Held-out: Christoph 1 kHz −0.01 dB; bảng LF offset tuyệt đối −0.54 dB (0.1.2: +6.06); 10 kHz ≤ 0.27 dB (0.1.2: +5.8).
- Phương án đã bỏ: Rayleigh 0.24 (0.1.2: sai dấu với dữ liệu, held-out FAIL 1.0 dB); tanh 1.11 (0.1.3: fit trên một điểm, cost 0.21 vs 0.126, SAT trôi 0.38 dB).

### Class A output — PASS (dịch schematic, không fit)

- Q1/U13: sink 1.25/39 = 32 mA → nửa âm TP7 cắt ở −Iq·(5.2 + (23 + R43∥10k)/4) = −7.64 V; nửa dương +13.5 V [I]. P2 (OUTPUT) trước tầng này: `output` ≤ 0 dB = P2, > 0 dB = gain số sau model.
- Kết quả: DRIVE max, OUTPUT 0 dB: H2 xuất hiện từ −30 dBFS (−48.6 dB); OUTPUT −12 dB: H2 −84 dB. JPK 1 kHz row (TP7 6.9 V pk, tải DMM) không chạm ngưỡng 8.4 V.

### T1 input transformer — PASS (0.1.6)

- DCR divider 2k1+2k2 vào R1+R2: −3.1 dB trước DRIVE. Model ≤0.1.5 nóng hơn máy thật 3 dB. Bằng chứng: DRIVE cần cho TP1 JPK = 5.06× vs network max 4.94× (trước: 3.54×, lệch −2.9 dB không giải thích).
- Lõi: i = φ/L + aφ³, a = 0.752 fit THD 1% @ +20 dBu 20 Hz, nguồn/tải 10k. TS500 (nguồn 50 Ω): 40 Hz +12 dBu 0.03%, 20 Hz +20 dBu 1.4%.

### Sản phẩm vs Oracle 0.1.6 (S5, L34/L35, 2026-12-07) — SỬA, chưa đạt

- audit-4b `--dsp .` mode=1 ở −20/−10/0 dBu: null −9,7 dB [lịch sử: các file đo cũ không còn trong bản phát hành; kết quả hiện hành `tests/audit4b_TS500_mode1_r5_dkfix.txt`]. Nguyên nhân đo được (`tests/L34_PHASE_ANALYSIS.txt`): lệch pha 18,2° ở 1 kHz do HD1 của Oracle (RL cố định) khác sản phẩm/JPK (TP3/TP2 phẳng −6,94 dB); cấu hình DG412 của Oracle phải là `U6=1001,U7=1100,U8=1100` cho speed=1 eq=1.
- HD1 Foster KHÓA (netlist TS500 r3, sha 278d31f2; L37, `tests/L37_FOSTER_FIT.txt`) + V/FS ngõ ra = 51,9 (L40; = 34,30 dB, suy từ Oracle, quyết định của agent, không phải của user; V/FS vào 13,790838 V trong `source/ModelData.h`): `tests/audit4b_TS500_mode1_r4_vfs51.txt` gain B/A −0,007 / +0,001 / −0,002 dB ở −20/−10/0 dBu (BỎ QUA < 0,1 dB); pha +0,90° (BỎ QUA < 5°). −20 dBu: PASS (null −36,1 dB được miễn vì chỉ lệch pha 0,9°, dư sau bù −65,3 dB). −10 dBu: H2 −56,9 (Oracle) / −95,1 (sản phẩm) dBc, trên ngưỡng −60 ⇒ SỬA; 0 dBu: H2 −53,7/−65,4 và H3 −81,6/−65,5 ⇒ SỬA. Việc kế: L43 (H2/H3 sản phẩm vs Oracle).
- `dk verify-cpp --oracle-spice` (kit sau L36): `tests/verify_cpp_TS500.txt` null −198,28 dB (PASS ≤ −120), dc 9,2e-11 V, alias@15k −68,6 dBc; oracle ngspice lệch gain 0,0826 dB và hài 0,21 dB (cổng kit 0,05/0,2 dB FAIL; dưới ngưỡng tai 0,1 dB gain; nguyên nhân L44). `dcok=0` cũ đã sửa (L36).
- CPU: `tests/cpu_TS500_0_1_6.txt` 0,0715 s/s (product_test 19 PASS / 0 FAIL).
- check_sync (Gate `dsp:`): 58 hằng, 0 shadow, 0 mismatch (`tests/CHECK_SYNC.txt`, chạy lại 2026-12-08 bằng kit check_sync).

### TS500 r3 HD1 Foster · HD1 HEAD_COIL — PASS (netlist TS500 r3 HD1 Foster 278d31f2, HD1 Foster UNVERIFIED, ACCEPT r5)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| MAIN.HD1 | UNMARKED → — | removed | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.LHS1 | — → 0.0018038 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.LHS2 | — → 0.00093454 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.LHS3 | — → 0.0010462 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.LHS4 | — → 0.0035797 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHD0 | — → 1.043 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHS1 | — → 13.355 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHS2 | — → 23.684 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHS3 | — → 83.026 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHS4 | — → 7.9019 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |

- Kết quả: audit-4b so với Đích (Oracle), SAU L43 (dk.py/runtime/deck: dòng breakdown zener chỉ chiều ngược; models.lib giữ nguyên): `tests/audit4b_TS500_mode1_r5_dkfix.txt` gain −0,03 dB, pha 0,9° BỎ QUA, −20 và −10 dBu BỎ QUA (Oracle H2 −144,7 / −132,9 dBc), 0 dBu SỬA còn đúng một hàng: H4 Oracle −71,9 / sản phẩm −83,3 dBc (sàn tham chiếu −72,0; Oracle chỉ cao hơn sàn 0,1 dB, sản phẩm thấp hơn Oracle 11,4 dB) — đã ACCEPT r5 bên dưới; bản trước L43: bản r4 (trước L43, SỬA, đã thay bằng r5) (−10 và 0 dBu SỬA do H2/H3); `tests/verify_cpp_TS500.txt` null −198,28 dB; CPU `tests/cpu_TS500_0_1_6.txt` 0,0715 s/s (đo trên golden r2; header net-tracked r3 đồng nhất). Cuộn không đo ⇒ UNVERIFIED.
- audit-diff (S3, dk vs ngspice, 07/12 sau L43): `tests/audit_diff_TS500.txt` 1A không FAIL (2 nút bộ chỉnh lưu VU = INDETERMINATE, ca L29), 1B bỏ qua (phần tử phi tuyến trên đường tín hiệu), 1C gain lệch 0,000 dB, hài lệch tối đa 0,13 dB (hàng solver, ngưỡng 0,2) và 0,56 dB (hàng model, ngưỡng 1,0).
- Negative control (`tests/negctrl_4b_TS500.txt`): `audit-4b --dsp . --vfs-out 25.95` ở −10 dBu → `Gain -6.054 dB => SỬA` (`FAIL audit-4b`), xác nhận cổng bắt sai mức đầu ra.
- Anchor (Layer 5, 13/12, `targets.tsv`, nguồn forum JPK/Christoph topic 134, DMM VAC, lệch giữa các máy ≤10%): `tests/anchor_main_20261213.txt` → PASS fit 2 + holdout 2 (TP3/TP2 1 kHz +0,055 dB, 100 Hz −0,217 dB; TP3/TP6 +0,221 dB; TP3/TP2 máy Christoph +0,035 dB). LỆCH ĐÃ BIẾT, không đưa vào hàng: TP3/TP1 netlist AC +4,33/+3,67 dB vs máy +5,71/+5,41 (−1,38/−1,74 dB) do TP2/TP1 (netlist 11,2/10,5 dB vs máy 12,64/12,04; sản phẩm `tests/BENCH_JPK.txt` 12,76/12,10 PASS), không phụ thuộc P1, nguyên nhân chưa xác định.
- 15/12: dòng ACCEPT cho audit4b r5 (H4 ở 0 dBu, Thang quyết bỏ qua ngày 07/12) được gỡ theo đồng ý của Thang ngày 15/12: r5 đã bị audit4b r10 thay (không còn SỬA), nên không còn mục nào cần duyệt.
- Phương án đã bỏ (L43): đổi card Z2V4 (BV 2,6512 NBV 8,3976) + hằng kD914/kZf trong source cho khớp nhau (patch thử nghiệm L43 trong bản lưu trữ nội bộ): audit-4b 0 dBu chạy lại 07/12 = SỬA H3 (Oracle −75,2 / sản phẩm −66,9 dBc) và chẵn/lẻ đổi chiều, tệ hơn vá dk.py một mình; còn đổi baseline Oracle bằng số khớp với hằng sản phẩm (vòng tròn). Không áp.
- Phương án đã bỏ: giữ HD1 R+L cố định (lệch pha 18,2° @1 kHz, null −9,7 dB, L34); tự thêm H2 cho sản phẩm trước khi biết nguồn H2 của Oracle (L43, tránh "bù" số không nghe ra).
- 4b mở rộng 14/12 (mọi mode, 15 kHz, THD theo mức) — **SỬA, chưa đạt, chưa sửa DSP**:
  - Bằng chứng + lệnh: `tests/diag_4b_modes_alias_20261214.txt`. Trước đây audit-4b TS500 chỉ chạy mode Mid ở 1 kHz (−20/−10/0 dBu). Oracle = ngspice (DK khớp ≤0,1 dB ở H3/H5 mode Mid/Hi).
  - Lo 1 kHz −20/−10/0: BỎ QUA. Hi 1 kHz: −20/−10 BỎ QUA; **0 dBu SỬA**: H3 Oracle −46,9 / sản phẩm −56,2; H5 −67,1 / −91,8 dBc; null sau bù gain+pha −50,4 dB.
  - THD theo mức (0/3/6 dBu, 36 ô H2–H5): BỎ QUA 17 / ABX 5 / SỬA 14. Hi: H3 sản phẩm sạch hơn 6–9 dB ở 0–6 dBu. Mid: H2 sạch hơn 8,1/7,7 dB và H4 10,8/6,9 dB ở 3/6 dBu (H4 0 dBu = ACCEPT cũ). Lo: H3 sản phẩm −61,1 vs Oracle −103,9 dBc ở 3 dBu (sản phẩm bẩn hơn 43 dB, trên sàn −67); vùng hard-clip 6 dBu sản phẩm mềm hơn Oracle.
  - **15 kHz Mid 0 dBu: audit-4b SỬA** (spur alias sản phẩm −67,4 dBc @3 kHz so với Oracle −82,1; ngưỡng −80). −20/−10 dBu BỎ QUA. Chênh pha 15 kHz +12,8° = trễ cố định ≈2,4 µs (0,9° @1 kHz, 7,1° @8 kHz): ≈0,115 mẫu @48 kHz, TS500 không có đường dry/wet nên là GHI, chưa nghe.
  - Nguyên nhân Hi/Mid (đo 14/12, `tests/diag_zener_string_20261214.txt`): chuỗi zener của sản phẩm cứng hơn card Z2V4 ≈ +0,36 V (10 µA–0,3 mA). Sản phẩm theo hằng đã fit số đo 5 máy thật (SAT Hi/Lo −2,38 vs máy −2,50 dB); ép sản phẩm theo card cho Hi/Lo −3,33 dB = FAIL bench_jpk. Vậy lệch 4b ở Hi/Mid chủ yếu do card UNVERIFIED (BV 2,2), không phải lỗi sản phẩm; hướng đúng là fit card bằng tỷ số SAT máy thật (HW, cần ACCEPT), chưa làm. Lo (đường cong rail) chưa tìm nguyên nhân.

### TS500 r4 T2 ratio · T2 output transformer + card D1/D2 — PASS (netlist TS500 r4 T2 ratio 0cf0dfe4, từ TS500 r3 HD1 Foster)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| MAIN.T2 | 1:2 → 1:1 | — | T2 tỉ số mỗi cuộn: schematic Rev 1.4 p3 (P song song, S nối tiếp) + partslist 04 tổng 1:2; JPK XLR/TP7 1.88; tests/probe_t2_ratio_20261214.txt |

- Kết quả so Đích (forum): `tests/probe_r4_table.txt` XLR/TP7 1,916 (máy 1,878; r3 3,616); 1 kHz +0,35 dB (r3 +5,87); 40/60/80 Hz −0,63…−0,16 dB (một máy, DMM 2 chữ số, JPK: các máy lệch nhau tới 10 % ≈ 0,8 dB: không phân xử được phần > 0,5 dB); 10 kHz +1,11…+1,51 dB (JPK: meter đo 10 kHz thấp).
- Sản phẩm C++ KHÔNG đổi: ModelData/RawBlocks của sản phẩm đã dùng 1:2 TỔNG từ trước; chỉ netlist/Oracle sai.
- **Card D1/D2 `Z2V4` đổi (models.lib, netlist không đổi)**: cũ = 1N5221B (2,4 V ở 20 mA, BV 2,2) → Oracle SAT Hi/Lo −3,34 dB, ngoài cả 5 máy (−2,18…−2,80). Mới = BZX55C2V4 (2,4 V ở 5 mA; đạt đủ giới hạn datasheet, BOM chỉ ghi "zener 2.4V") → −2,39 dB (máy −2,50; sản phẩm −2,38). Mid/Lo −1,93 → −1,73 (máy −1,94): xấu đi 0,20 dB, trong tol 0,5. `tests/zener_sat_20261214.txt` (`tests/probe_zener_sat.py`). Trị đường cong giữa các điểm datasheet = hiệu chỉnh theo máy (cùng hằng sản phẩm), UNVERIFIED. Sản phẩm C++ không đổi.
- 4b mọi mode 0/3/6 dBu `tests/diag_4b_modes_zener_20261214.txt` (so card cũ `tests/diag_4b_modes_r4_20261214.txt`): Hi: hết SỬA méo, lệch H3 9,3 → 3,3 dB. Mid: H2 lệch 8 → 1,5 dB, H4 11 → 2,5 dB; **H3 nay SỬA** (sản phẩm cao hơn 6–7 dB; 0 dBu −72,8/−65,5). Lo: không đổi (H3 3/6 dBu SỬA, không qua zener; chưa rõ nguyên nhân). 15 kHz alias −67,4 dBc không đổi. Đổi card 1N914 sang trị của sản phẩm: H3 Mid đổi ≤1,3 dB, không phải nguyên nhân.
- Oracle: `tests/verify_cpp_TS500.txt` null −209,43 dB, ngspice gain lệch 0,0006 dB; `tests/audit_diff_TS500.txt` (solver max 0,020 dB, chạy `--per 60`: mặc định 15 chu kỳ ngắn hơn τ 47 ms nên FAIL giả 1,11 dB). Anchor: `tests/anchor_main_r5.txt` PASS fit 2 + holdout 3. CPU: `tests/cpu_TS500_0_1_6.txt`.
- V/FS ngõ ra 27,61 (trước r4: 51,9; không nằm trong plugin). audit-4b r7 (lưu `tests/superseded/`, trước khi tắt lớp fit; Mid 1 kHz): gain +0,002/+0,003/−0,004 dB, pha 0,48°; −20/−10 dBu BỎ QUA; 0 dBu còn một SỬA: H3 Oracle −72,8 / sản phẩm −65,5 dBc (r6: H4). CHỜ Thang ký ACCEPT (agent không ký).
- Negative control `tests/negctrl_4b_TS500.txt`: V/FS 51,9 → gain +5,49 dB SỬA.
- Hàng 2026-12-14 'T2 NGUYÊN NHÂN' ở mục Trả lại từ DSP: ĐÃ XỬ LÝ bằng r4. `tests/probe_t2_*`, `probe_sweep_*` đọc fixture r3 (trạng thái trước sửa).

- **14/12 · `kHd1CoreFit` true → false** (đổi âm có chủ đích). Gốc của Mid H3: tanh target-fit không có trong netlist. `bench_jpk` tắt lớp: PASS, Mid/Lo −1,71 → −1,74 (máy −1,94), Hi/Lo −2,38 → −2,43 (máy −2,50), TP3/TP2 1 kHz −6,94 → −6,84 (máy −6,94, tol 0,5), tilt Christoph +0,05 → 0,00 (máy +0,29). Không có số đo THD máy thật để giữ lớp. Giả thuyết DC trên C6: đã thử, H3 không đổi, loại.
  `tests/audit4b_TS500_mode1_r12_p1fix.txt` (21/12, P1=0,525886 = vị trí sản phẩm ở DRIVE 0 dB, `--vfs-out 62.326`: Mid 1 kHz −20/−10/0/6 dBu không SỬA, +6 dBu H2..H5 BỎ QUA; r11 P1=0,5 chuyển `tests/superseded/`), `tests/negctrl_4b_TS500.txt`.
- **14/12 · Host ≥176,4 kHz chạy 2x thay 4x** (`tests/probe_os2x.txt`): latency 76 → 70 samples; gain lệch ≤0,02 dB, H3 ≤0,1 dB; CPU 192k 15 → 7,9 %; 44,1–96k trùng bit. Đổi lại: alias xấu nhất của Mid (15 kHz −6 dBFS) −73,5 → −57,6 dB @176,4k, −78,6 → −62,4 @192k (vẫn tốt hơn 48k: −37…−49). Gốc: nhánh Mid tính đường cong tĩnh không ADAA (file RawBlocks, lời gọi stage[1]->f(P)).
- **14/12 · Mid ADAA** (`tests/probe_midadaa.txt`): bảng clamp Mid tính bằng ADAA2 (trước: tính thẳng), bù droop, Lo/Hi đệm 2 mẫu; PDC 76 → 77 (71 ở ≥176,4k). Alias 48k giảm 16–23 dB (15 kHz −6 dBFS: −37 → −53; DRIVE max: −16 → −35); so Oracle 15 kHz spur −67,4 → −110,9 dBc. FR lệch ≤0,06 dB, phase sau trừ PDC không đổi. CPU 48k 3,8 → 4,7 %.
  Còn mở: alias ở DRIVE max khoảng −35…−38 dB cả 3 mode (rail U1a/U1b/bump không ADAA); Hi 6 dBu null −41,1 dB (ngưỡng −60). Chi tiết: `tests/diag_4b_nofit_*.txt`.

## Thứ tự block còn lại

1. ~~Nghe thử A/B → chốt lớp target-fit HD1~~ **CHỐT 2026-12-01: `kHd1CoreFit=true` (bật).** Lý do: goal = giống máy thật; lớp fit theo số đo máy thật, tắt thì SAT Mid/Lo, Hi/Lo lệch khỏi dữ liệu. Không cần tai để quyết. Việc còn lại của người dùng: nghe kiểm, báo nếu nghe ra lỗi (chỉ khi đó mới đổi). **THAY 14/12: `kHd1CoreFit=false`** (lý do 01/12 không còn: với card BZX55C2V4, tắt lớp fit vẫn khớp SAT; xem block r4).
2. 4b CPU: tanh, HeadError (8 nhánh R-L/R-C), class A.
3. T1/T2 — bị chặn bởi gap part.

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| 0.1.2 | golden r2 | 0.0501 s/s | wall time stereo 48 kHz, g++ -O2, container cũ | — |
| 0.1.3 | golden r2 | 0.0591 s/s | như trên | — |
| 0.1.4 | golden r2 | 0.0587 s/s | min 3 lần, harness bench tạm Mid EQ- | oracle |
| 0.1.5 | golden r2 | 0.0480 s/s | như trên | trùng bit 54/54 tổ hợp; switch ≤ −32 dB |
| 0.1.6 | golden r2 | 0.0486 s/s | `tests/PRODUCT_TEST.txt`, container cũ | âm thanh đổi có chủ đích (T1) |
| 0.1.6 | golden r2 | 0.0715 s/s | `tests/cpu_TS500_0_1_6.txt`, min 3, sandbox 2,1 GHz (chậm hơn container cũ; header net-tracked 0.0715 vs cũ 0.0736) | audit-4b SỬA: null −9,7 dB (Oracle HD1 RL cố định, xem 'Trả lại từ DSP' 2026-12-07); −36,1 dB với HD1 Foster (chẩn đoán) |
| 0.1.6 (D3 48k) | TS500 r3 | 1043,6 ns/stereo_spl · 5,01% (0,0501 s/s) | `tests/cpu_TS500_0_1_6.txt` (`tests/cpu_bench.cpp`, stereo 5 s, min 3, g++ -O2, chạy lại 09/12 cho dsp stamp; số cũ 07/12: 1296,9 ns, `tests/pre_0.14.1/`); Newton: 0 (closed-form); Oracle DK: 19896,0 ns/spl, newton=5,04/100 (`tests/verify_cpp_TS500.txt`, chạy lại 09/12) | audit-4b r5 (`tests/audit4b_TS500_mode1_r5_dkfix.txt`): −20/−10 BỎ QUA, 0 dBu H4 `ACCEPT` |
| 0.1.6 (D3 96k) | TS500 r3 | 1054,8 ns/stereo_spl · 10,13% (0,1013 s/s) | cùng máy, g++ -O2, min 3; Newton: 0 (closed-form) | — |
| 0.1.6 (D3 192k) | TS500 r3 | 1086,2 ns/stereo_spl · 20,86% (0,2086 s/s) | cùng máy, g++ -O2, min 3; Newton: 0 (closed-form) | — |

## Trả lại từ DSP

- 2026-12-01 · HD1 (gốc) · Netlist ghi `HD1 HEAD_COIL UNMARKED`; số đo forum cho Rdc ≈ 1.1 Ω, L ≈ 7.4 mH @100 Hz / 3.6 mH @1 kHz (lõi sắt tổn hao dòng xoáy, mạng nghịch đảo U2b với c = 0.51). Đề nghị HW ghi giá trị này vào netlist.
- 2026-12-07 · HD1 (L34) · Oracle dùng `HD1 HEAD_COIL` R 1,1 Ω + L 7,4 mH cố định: TP3/TP2 = −1,43 dB, +22,5° ở 1 kHz, JPK đo −6,94 dB phẳng (`tests/BENCH_JPK.txt`; sản phẩm khớp). Mạng Foster suy từ U2b (R0 1,043 Ω; R‖L: 13,355 Ω/1,8038 mH, 23,684 Ω/0,93454 mH, 83,026 Ω/1,0462 mH, 7,9019 Ω/3,5797 mH) khớp đúng ρ(s), Leff 7,08 mH @100 Hz và 3,36 mH @1 kHz (khớp 7,4/3,6 từ JPK) và đưa null audit-4b −9,7 → −36,1 dB (`tests/L34_PHASE_ANALYSIS.txt`; bản netlist thử nghiệm trước khi khóa đã thay bởi netlist r3). Đề nghị HW thay `HD1 HEAD_COIL` trong netlist bằng mạng này và khóa bản mới.
- 2026-12-01 · T2 · Netlist nối S1/S2 nối tiếp; DCR đo out 23 Ω + tỷ số 1.88 gợi ý thứ cấp song song hoặc part khác. Cần HW kiểm lại.
- 2026-12-14 · T2 (số đo) · Bảng test chính thức SS (forum t83 m377, 15 ô, 40/60/80 Hz, 1 kHz, 10 kHz) vs `spice ac` ngõ XLR (SAT left, pots 10): netlist đã khóa (S1+S2 nối tiếp) lệch +4,9…+5,4 dB (LF), +5,9 (1 kHz), +6,6…+7,0 (10 kHz); bản chẩn đoán S1‖S2 (không khóa) lệch −0,5…0 dB (LF), +0,5 (1 kHz), +1,3…+1,6 (10 kHz, JPK nói meter đo 10 kHz thấp). Hình dạng theo speed/BIAS (U6/U7/U8, bump, LP) khớp ≤ 0,2 dB tương đối. Cùng chiều với tỷ số 1,88 TP7→XLR (4,9→9,2 V). Một đơn vị, DMM 2 chữ số: ĐỀ NGHỊ HW xem lại nối S1/S2; nếu đúng thì V/FS ngõ ra của sản phẩm (suy từ Oracle) cao ~5,7 dB. Chưa sửa gì. `tests/probe_sweep_20261214.txt`.
- 2026-12-14 · T2 (NGUYÊN NHÂN TÌM RA, chưa sửa; Thang giao quyền sửa cho agent kế tiếp 14/12): schematic Rev 1.4 trang 3/3 = hai cuộn sơ cấp song song (TP7-0V), hai cuộn thứ cấp nối tiếp, R43 1k; partslist 04 ghi T2 'Ratio 1:2' (tổng). Netlist ghi `T2 XFMR 1:2` cho cặp cuộn nên bộ giải hiểu 1:2 mỗi cuộn, thứ cấp nối tiếp ra 1:4: `tests/probe_t2_ratio_20261214.txt` (lệnh `python3 -I tests/probe_t2_ratio_20261214.py`): XLR/TP7 = 3,616 (phần cứng JPK 1,88); 1 kHz SAT left XLR 18,08 V vs bảng hãng 9,2 V (+5,87 dB). Với ratio 1:1 (chẩn đoán, bản tạm, netlist khóa không đổi): XLR/TP7 = 1,916; 1 kHz SAT L/C/R +0,35/+0,66/+1,02 dB; 60 Hz 7,5/15/30 ips −0,63/−0,42/−0,48 dB (6 ô, trước +4,9…+6,5 dB). TP7 5,00 V vs JPK 4,9 V không đổi (mạch trước T2 đúng). Giả thuyết S1‖S2 (dòng 01/12 và dòng 14/12 phía trên) BỊ THAY THẾ: dây đúng, sai ở tỉ số cuộn. Hệ quả nếu đổi netlist: mức ra XLR −6,0 dB, V/FS ra thấp hơn ~5,7 dB; cần Thang duyệt, rồi sửa netlist + lock + sinh lại DK/DSP + 4b. KHÔNG đổi gì trong phiên này. ĐO THÊM 14/12 (`tests/probe_t2_thd_20261214.{py,txt}`, `spice thd` 1 kHz, SAT left): KHÔNG chỉ là mức. In −10 dBu: T2 khóa H2 −15,8 dBc, TP7 10,18 dBu; 1:1 H2 −88,4 dBc, TP7 11,94 dBu. In 0 dBu: TP7 15,65 vs 20,26 dBu (nén 4,6 dB), H2/H3 −13,6/−13,8 vs −22,6/−19,0 dBc. Nguyên nhân: tải phản xạ lên T2_DRIVE 62 Ω (1:4) thay vì 250 Ω (1:2) làm tầng ra nén/méo; AC tín hiệu nhỏ không thấy (tilt LF/MF giống hệt, chênh 0,98/1,08/1,50 dB cả hai). Liên hệ với các mục SỬA của 4b (Hi 0 dBu H3/H5, Lo H3) CHƯA kiểm.
- 2026-12-14 · TP1..TP7 (config anchor) · Với SAT left (SW1a/b=LO), P1=P2=1, BIAS right (U6=0000), netlist khớp JPK t134 tuyệt đối TP1/2/3/6/7 trong −0,17…+0,18 dB, TP2/TP1 12,80 vs 12,64. FAIL TP2/TP1, TP3/TP1 ghi 13/12 là do anchor chạy SAT mặc định (MID, −1,58 dB) chứ không phải lỗi model. `targets.tsv` chưa đổi (chờ duyệt). t246 m1247 TP7 4,8 V mâu thuẫn chính nó (TP6×2 = 2,6 V), có thể chép từ t134: UNVERIFIED.

## Verify lại 2026-12-01 (0.1.6, chạy từ đầu)

- bench_jpk 23/23 gate PASS, 0 fail, số liệu trùng file lưu. product_test 19 PASS / 0 FAIL, CPU 0.0509 s/s (lần chạy 2026-12-01, không lưu file; số lưu: `tests/PRODUCT_TEST.txt` 0.0486 s/s). check.py 14 PASS (RT audit, bypass PDC 76). check_sync PASS 36 hằng (netlist r2; với r3 hiện hành: PASS 58, `tests/CHECK_SYNC.txt`).
- Giới hạn: `netlist/TS500.net` trong source là bản chép từ text Project trả về; sha 1331c01e là sha của bản chép đó, chưa so byte với blob gốc.
- Build VST3 Linux + pluginval strictness 10: SUCCESS rc 0 (`evidence/pluginval_ts500_2026-12-07.txt`). Windows/MSVC và DAW: phiên cloud không có công cụ (`evidence/probe_2026-12-07.txt`), build Windows do phiên local (L20); nghe thử = U1 của user.

## Ghi chú 2026-12-01

- Thử Rayleigh η 0.05 (0.1.7): bench 0 fail nhưng CPU +9%; user không yêu cầu → đã revert, bản hiện hành = 0.1.6 (η = 0).
- 2026-12-07 · Phiên bản: `VERSION` = 1.0.0 trùng số của base `VDL_SAT_DSP_Base_1_0_0` (thư mục gốc kit); phiên bản DSP TS500 = 0.1.6 (START_HERE.md, bảng CPU). Hai số thuộc hai hệ khác nhau, không phải lệch.
## Bảng D2 — Models trong `TS500.net` (đường tín hiệu & ngoài đường âm, 2026-12-07)

| Model | Ref / Board | Trạng thái | Kiểm chứng (`curve-check` / `spice thd` + `ear` ở −10, 0 dBu) | Kết luận |
|---|---|---|---|---|
| `OPA2134` | U1–U5, U9–U12 (MAIN); U14 (METER) | VERIFIED (`ds_ti_sbos058b`) | `SR=19.9 V/us`, `THD=4.7e-5%` | Đạt (VERIFIED) |
| `1N914` | D3 (MAIN, kẹp bão hòa); D8–D9 (bias); D4–D5 (METER) | UNVERIFIED (`ds_vishay_1n4148`) | `curve-check` (`1N4148_if_vf.csv`): 0,82%–8,38% (≤ 10% PASS, median 2,28%) ở 0,1–20 mA; chỉ >10% ở 50–500 mA ngoài vùng làm việc; `ear` khi đổi `RS` 1,155→2,0 Ω: `=> BỎ QUA` (0 dBu H2/H3 lệch 0,0 dB) | Đạt (`ear` dưới ngưỡng) |
| `Z2V4` | D1, D2 (MAIN, kẹp bão hòa) | UNVERIFIED (`ds_vishay_bzx55`) | BZX55C2V4 (14/12): `BV=2,35 V, IBV=5 mA, NBV=8,4`, đạt giới hạn datasheet, đường cong hiệu chỉnh theo SAT 5 máy; `ear` khi đổi `BV` ±5% (2,09 / 2,31 V): −10 dBu `BỎ QUA`, 0 dBu `=> GHI` (H2..H4 lệch 1,6–2,2 dB); sản phẩm `Ts500Circuit.h` với card này: `audit-4b` r7 `=> SỬA` (Mid H3) | Card mới giữ; `check --release` FAIL (H3 7,30 > 6 dB) |
| `2N6488` | Q1 (MAIN, emitter follower trong vòng hồi tiếp U12) | UNVERIFIED (`onsemi_2n6488_2n6487d`) | `ear` quét toàn dải `hFE` datasheet (`BF=20` và `BF=150` vs `60`): `=> BỎ QUA` (0 dBu gain/H2/H3/H4 lệch 0,0 dB) | Đạt (`ear` dưới ngưỡng) |
| `1N4004` | D6, D7 (MAIN, kẹp nguồn `0V→V+`, `V-→0V`) | UNVERIFIED (`ds_onsemi_1n4001`) | Ngoài đường tín hiệu (phân cực ngược ±15 V); `ear` khi đổi `IS` `5,2e-9→1e-6`: `=> BỎ QUA` (lệch 0,000 dB) | Ngoài đường âm |
| `GRN`, `RED`, `YEL` | LED1–LED10 (METER) | PROXY (`ts500_bom_led`) | Ngoài đường tín hiệu (board `METER`), `check --release` cho phép | Ngoài đường âm |

- 14/12 (kit 0.16.6): (trước khi tắt lớp fit) `check --release` FAIL 2 dòng; "numeric H3 diff 7.30 dB > 6.0 dB" là chặn cứng, `ACCEPT` chỉ gỡ dòng verdict, không gỡ dòng này. TS500 chưa release được; điều tra Mid H3 tạm dừng theo yêu cầu (16:47). **(Hết hiệu lực từ 15/12: `check --release` PASS; trạng thái phát hành hiện tại xem START_HERE.md.)**
- 15/12: VST3 Linux build + `ctest` 3/3 + pluginval strictness 10 SUCCESS; latency processor báo 77 (71 ở ≥176,4k): `evidence/pluginval_ts500_2026-12-15.txt`. Không phủ: Windows/MSVC, DAW, nghe.
- 15/12: alias còn lại có nghe được không (tests/probe_nmr.py → tests/probe_nmr.txt; NMR = alias so với ngưỡng che, mô hình xấp xỉ, không phải nghe thử; 0 dBFS = +22 dBu = 90/100 dB SPL). Host 48k: tín hiệu giống nhạc NMR ≤ +1,9 dB ở DRIVE giữa và ở DRIVE max tới −12 dBFS (≤ +0,1); chỉ DRIVE max + −6 dBFS (+16 dBu) + nguồn sáng 2,6 kHz vượt rõ (+7,5 / +17,5 dB). Sine đơn/đôi ≥ 5 kHz ở DRIVE max: tới +40 / +50 dB, tức nghe được theo mô hình (DRIVE giữa: tới +22 / +32 dB ở 15 kHz). Host 96k: mọi sine sạch (không còn alias trên −20 dB SPL), tín hiệu giống nhạc ≤ +2,0 dB. QUYẾT: giữ 4x ở 44,1/48k. Sửa triệt để cần 8x (CPU 48k ước tính ~4,7 → ~9,7 %, đổi PDC, làm lại bằng chứng); ADAA riêng U1 không đủ (bỏ hẳn clip U1, Mid 2,6 kHz vẫn +7,6 dB). Cách dùng khi đẩy cực đại nguồn sáng: session 88,2/96k. Xét lại nếu người nghe thật báo nghe thấy.
- 15/12: chạy lại 4b trên DSP hiện tại cho Lo và Hi (tests/diag_4b_current_Lo_20261215.txt, tests/diag_4b_current_Hi_20261215.txt): Lo −20/−10/0/6 dBu BỎ QUA; Hi −20…0 dBu không SỬA, 6 dBu SỬA null −41 dB (gain −0,06 dB, H3 lệch ~2 dB = GHI). Mid: audit4b r10. (ACCEPT r5 đã gỡ cùng ngày, xem mục trên.)

### 2026-12-15 · Tầng ra class-A (audit-4b lệch ở mức nóng)
- Lỗi: giới hạn tĩnh +13,5 / −7,64 V kẹp một phía; Oracle DK và ngspice cho thấy swing dương chỉ tới +10,3 V (sụt trên R41) và phía âm được dòng từ hóa T2 đỡ. Sản phẩm sinh H2 giả ở +10…+12 dBu (cả 3 mode).
- Sửa: `RawBlocks.h` dùng +10,3 V, âm = (Iq + i_m)·Z, knee 0,97; T2 L = 10 H cùng PLACEHOLDER với Oracle (UNVERIFIED). Small-signal không đổi. CPU 48k 4,70 → 4,88 %.
- Đo sai trước đó: Oracle P2=0,5 và không tải 10k. Cấu hình đúng: P2=1, `--load OUT_HOT,OUT_COLD=10k`, `--vfs-out 58.14`.
- Kết quả: `tests/audit4b_TS500_mode1_r11_classA.txt` (Mid 1 kHz −20/−10/0/6 dBu, không SỬA); quét 3 mode `tests/diag_4b_sweep_20261215.txt`.
- Còn lệch (biết, chưa sửa): null −23 dB ở 40 Hz là lệch pha LF; Hi ≥ +6 dBu null −41…−38 dB (card Z2V4 UNVERIFIED); ở +10/+12 dBu còn vài hài lệch vài dB; 15 kHz lệch pha ~6,6°.
- Evidence r10 (audit-4b cũ) chuyển sang thư mục superseded.

### 2026-12-21 · TS-X8: méo mức cao là sai vị trí P1 trong cấu hình audit, không phải model
- Đo: sản phẩm ở DRIVE 0 dB có U1a gain 1,0 = P1 0,525886 (`drivePositionFromDb(0)`); Oracle chạy P1=0,5 (gain 0,9328, −0,604 dB). TP1 ở Lo +12 dBu (probe trong thread, không có file trong repo): sản phẩm 3,018 V, Oracle 2,825 V. `--vfs-out 58.14` (fit tay theo gain) che lệch ở mức nhỏ, lộ ra thành "méo" ở +6…+12 dBu. Host 96k so 48k ở +6/+12 cả 3 mode: null lệch ≤ 0,7 dB, hài ≤ 0,1 dB: không phải OS.
- Sửa cấu hình: P1=0,525886, `--vfs-out 62.326` (= 58,14 · 10^(0,6039/20)). Trước (P1=0,5): `tests/x8_20261221/*.txt`; sau: `tests/x8_20261221/p1fix/*.txt`. Hi −20…+12 hết SỬA; Mid và Lo hết SỬA tới +6 dBu (Mid +6 H2..H5 GHI -> BỎ QUA, `tests/audit4b_TS500_mode1_r12_p1fix.txt` rc 0). Còn SỬA: Mid +12 null −38,2 dB (sau bù −43,3), Lo +12 −37,1 dB (sau bù −39,8); 15 kHz 0 dBu pha +6,88°, dư sau bù −30,3 dB (bản P1=0,5: −32 dB, phổ dư < 100 Hz = quá độ LF lúc khởi động).
- Chặn tái phát: `tests/pots_probe.cpp` khai vị trí pot của sản phẩm theo control; kit `audit-4b --dsp` FAIL khi `--set` lệch > 1e-3; `check --release` FAIL khi evidence audit-4b thiếu dòng `pots:` (`kit/tests/test_audit4b_pot_probe.py`). `--vfs-out 62.326` = 58,14 (fit theo gain, DECISIONS mục 15/12) dời 0,604 dB: vẫn là số fit, chưa suy ra từ mạch.
- Pha tuyến tính (+0,47°/kHz, không phải méo) tách theo TP ở 10 kHz: XFMR K mặc định 0,99999 (PLACEHOLDER) 1,82°; GBW op-amp Oracle 10 MHz generic, datasheet OPA2134 8 MHz (https://www.ti.com/lit/ds/symlink/opa2134.pdf) 1,09°; C54/C64 47p tầng U12 (netlist; sản phẩm dùng x2 phẳng) ~1,09°; HD1 0,32°; bilinear 4x 0,4°. Z3002E: 20 Hz–20 kHz ±0,2 dB, pha 3,5° @20 kHz với tải 10k (https://carnhill.co.uk/wp-content/uploads/2019/07/Z3002E.pdf), không có leakage/K. T2: part không công bố.
- C54/C64 vào sản phẩm đã làm + test (pha 15 kHz 6,88 -> 5,48°, 1 kHz 0,48 -> 0,38°, CPU 48k 5,26 %) nhưng chưa đưa vào: đổi source làm `anchor_main_r5.txt` STALE và lệnh anchor hiện FAIL ở guard kit 0.16.21 ("T01 fr_db ... Q1 OPEN"). Chờ sửa guard hoặc chuyển targets sang `out_dbu`.
