# V-STRIP X — PLAN v3 (2026-12-03) · CHỈ LÀ PLAN, CHƯA BUILD

> **SUPERSEDED 2026-12-10 bởi PLAN_VSTRIPX_v4_LOCK.md** (chain/controls). Mục 3–7 vẫn tham chiếu.

Thay PLAN v2 (MP573 → ColourStrip Palette). Ý tưởng Thang: **MP573 → MU524 (dynamics của TGL Levels, Fast/Slow/Auto) + SC HPF + band emphasis → MagFlux slot IN/POST** (MagFlux để sau, project khác). Research cộng đồng: Thang bỏ qua.
Nhãn: VERIFIED (có file/netlist) · THEORY (tính tay) · PROPOSAL · UNVERIFIED.


## v3.1 (2026-12-10, Thang: "thay magflux bằng ts500 luôn")
- Slot E = **VDLTS500 0.1.6** (kit `gear-mod-kit/VDLTS500_0_1_6`), thay MagFlux. Không còn chờ project khác.
- Sự thật từ source: RawBlock chạy 4x qua halfband, `kLatencySamples` (PDC 76), anchor +22 dBu (khớp X). bench 23/23, ctest 3/3 + pluginval SUCCESS (evidence 2026-12-07). VERIFIED (file).
- Hệ quả: TS500 **vi phạm hợp đồng vòng feedback** (latency 0, 2x) → colourMode chỉ còn **Off / Post**. IN (sat trong vòng detector) = PROPOSAL sau: chạy tail dyn ở 4x, gọi RawBlock TS500 từng mẫu không halfband; kill nếu bench TS500 23/23 fail ở cách gọi đó hoặc loop motorboat (head bump LF + Fast).
- FATSO Warmth: **bỏ block riêng**. TS500 pre-emphasis + clamp Lo/Mid/Hi đã bão hòa HF trước khi > +4 dB (DOSSIER ss-built-in-hooks) = cùng vai HF clamp. Thêm lại chỉ khi ABX TS500 Post vs Warmth proxy ≥ 12/16 nghe khác theo hướng muốn.
- Param slot: drive, speed, mode(Lo/Mid/Hi), eq, output của TS500 giữ ID gốc dưới prefix `ts_`. Gate: G-null TS500 trong X trùng bit VDLTS500 0.1.6 cùng input volts.
- Chain (cập nhật 2026-12-10 lần 2): MP573 → LA502/MU524 (SC HPF + Emph trong sideHook) → TS500 Post. **Bỏ TGL output driver**: tầng class A Q1/U13 + T2 của TS500 làm tầng ra của strip (chia sẻ tầng).
- **TS500 minimal build (Thang chốt):** một knob **Drive**. Đóng cứng: speed 15 ips, tape Sat ~ (Mid), Bias/EQ ~ (chỉ head bump), output P2 = 0 dB. Không có switch Off/Post (TS500 luôn trong chain).
  - HW/netlist: bỏ SW1/SW3/SW4 và nhánh DG412 không dùng; chỉ giữ HB1 (C24/C27 cut, C30/C33 boost); bỏ HB2 (C25/C28, C31/C34) và nhánh LP của 7.5". Netlist TS500_X = golden r2 cắt theo trạng thái 15"/Mid/EQ~, gmk check + audit.
  - DSP: 1 bảng clamp (mode 1), 1 head-bump (bumpVariant 2), 1 LP (lpVariant 0), referenceGain chỉ mode Mid; bỏ Fade modes/bumps/lps. Gate: trùng bit VDLTS500 0.1.6 ở speed=1, mode=1, eq=1, output 0 sau khi fade settle.
  - Hệ quả: mất output trim −24…+12 của TGL; makeup sau comp chỉ còn gain của dynamics/MU524 và Drive. Cal bước 5 (−18 dBFS ↔ 0 VU) đo lại qua T2 TS500. Meter "Output" lấy sau T2 TS500.

## 0. Kết luận
1. **Khả thi và rẻ hơn v2**: TGL Levels 1.2 đã là đúng khung "preamp → opto+vari-mu chung CV (VTRC-FUSE-R3 33e0be39) → output driver", có sẵn Fast/Slow/Auto (max-select hai nhánh RC), có sẵn **hook sidechain** (`sideHook`, Strip.h). X v3 = **fork TGL Levels, thay preamp MP566 bằng MP573, thay EQ-sidechain bằng SC filter mới, chèn slot MagFlux trước output driver.** VERIFIED (source TGL_Levels_1.2).
2. **Anchor đóng**: TGL Levels 0 dBFS = +22 dBu (Strip.h), MP573 SPICE đã theo dBu → giữ **+22 dBu**. Câu hỏi +22/+18 của v2 không còn.
3. **HPF đã có sẵn trong MU524**: C15 22n vào R18 470k ‖ R19 33k (SW2A) → **HPF 1 bậc ≈ 235 Hz** (THEORY từ netlist), tắt ≈ 15 Hz. "Add HPF" thực chất là thêm vị trí 90 Hz 2 bậc + emphasis, tái dùng block **G2 của ColourStrip** (det HPF 90 Hz 2 bậc + bell +6 dB @ 6 kHz, đã có netlist + DSP).
4. **Đánh giá ý 2 (Colour Hook IN/POST)**: chọn cách đọc **IN = trong vòng feedback** (MagFlux nằm giữa MU524 T2 và điểm lấy SC TP3, detector thấy cả audio đã màu), **POST = sau điểm lấy SC**. Bỏ biến thể "IN-SIDECHAIN thuần" của Gemini (màu chỉ vào detector, audio sạch): hài −30…−20 dBc chỉ đổi năng lượng detector < 0,5 dB → dưới ngưỡng nghe, tốn một nhánh mà không nghe ra (THEORY). IN-loop thì nghe được: comp giữ mức khi tăng drive màu.
5. **Rủi ro lớn nhất không ở HW mà ở DSP**: MagFlux IN nằm trong vòng feedback detector → không được có latency/oversampling riêng trong vòng (mục 5).
6. Bỏ khỏi X v3: ColourStrip Palette (CTX/SS VCA/15IPS/JFT), EQ VTRC (Thang chốt bỏ 2026-12-03), Low Cut 80/160 của MP566 (MP573 không có).

## 1. Chain và nguồn tái dùng
| # | Block | Nguồn tái dùng | Trạng thái |
|---|---|---|---|
| A | MP573 preamp (Mic/Line/DI, 6 nấc gain, trim, 300/1200 Ω) | MP573_R1.net b0908cc7, SPICE `vstripx/work/spice` | Netlist PASS; **DSP chưa có** (việc mới duy nhất lớn) |
| B | Interface A→C | — | PROPOSAL: nối thẳng transformer→transformer, không buffer (đúng rack 500) |
| C | Opto LA502 → vari-mu MU524, một CV chung, Fast/Slow/Auto, Compression, Link | VTRC-FUSE-R3 + TGL Levels `dynamics/*` | VERIFIED code, giữ nguyên bit |
| D | SC filter: HPF {Off, 90 Hz/12 dB, 235 Hz stock} × Emphasis {Off, 3 kHz, 6 kHz, +6 dB} | colour_strip.net G2 + ColourStrip `det.py`/core | Port block, chèn giữa C15 và U3A (SC_DRIVE) |
| E | MagFlux slot {OFF, IN, POST} | Stub identity tới khi MagFlux xong | PROPOSAL |
| F | Output driver + meter | TGL Levels `io/OutputDriver.h` | Giữ nguyên |

Thứ tự opto→vari giữ như R3 (đã khóa 2026-11-18).

## 2. Controls / parameters (plugin mới, ID mới; không đụng preset VTRC)
| Nhóm | Param | Dải / bước | Default | Nguồn |
|---|---|---|---|---|
| MP573 | source | Mic / Line / DI | Line | RLY1/RLY2 |
| | gain | 10…60, 6 nấc | 30 | SW4 |
| | trim | −10…+10 dB (P1A/P1B) | 0 | SPICE ±10,1 dB |
| | impedance | 300 / 1200 Ω (Mic) | 1200 | RLY3 |
| | phase | 0/180 | 0 | SW3 (ngoài netlist, DSP đảo dấu) |
| Dyn | opto, variTube | on/off | on/on | R3 |
| | compression | 0–100 | 0 | R3 (gain SC, vị trí P2) |
| | timing | Fast / Slow / Auto | Auto | R3 B5 |
| | stereoLink | on/off | on | R3 |
| SC | scHpf | Off / 90 / 235 | 235 (= stock HPF in) | mới |
| | scEmph | Off / 3k / 6k | Off | mới |
| Colour | colourMode | Off / In / Post | Off | mới |
| Out | output | −24…+12 dB | 0 | TGL |
| | meter | Pre / Compress / Output | Output | TGL (bỏ "EQ") |
Không thêm SC-listen, mix/blend, HOT (PROPOSAL; thêm sau nếu cần). Phantom không mô phỏng.

## 3. Calibration (thứ tự cố định, mỗi bước một mốc đo cô lập, không fit)
1. **MP573**: P2 → V(R47) = 3,000 V (SPICE x = 0,11162, I(Q6) 63,8 mA). Trim giữa → Line gain 30 = −0,16 dB @1 kHz. DONE (SPICE).
2. **Interface**: đo lại gain MP573 với tải thật = LA502 T1 (R1 12k ‖ nhánh R2 22k…) và khi opto OFF = MU524 IN (R1/R2 2k2 + P1 10k). THEORY: lệch so với tải proxy 24k khoảng −0,5…−1 dB → ghi số, không bù trừ khi > 0,5 dB (thì bù bằng mốc strip ở bước 5).
3. **MU524 / R3**: giữ trim donor: Bal TR1/TR2 (null CV feedthrough), TR4 Vref, TR3 Atn1, TR5 Atn2, TP6 −2 V = 3 dB GR, −3,6 V ≈ 6 dB; LED k = 0,2255 (UNVERIFIED, giữ). Không đổi.
4. **SC filter**: gate level-neutral: ở 1 kHz, mọi tổ hợp scHpf × scEmph đổi ngưỡng ≤ 0,1 dB so với stock HPF-in (bell 3k/6k phải đủ hẹp, Q ≈ 1). Ngưỡng tại 6 kHz với Emph 6k: +6 dB ±0,5.
5. **Strip**: −18 dBFS Line, gain 30, trim 0 → 0 VU (+4 dBu) ở Pre và Output, −18 dBFS out (mốc TGL `verify.py cal`).
6. **Colour slot**: OFF/IN/POST unity tại +4 dBu 1 kHz (±0,1 dB) khi drive MagFlux ở 0; ΔGR khi gạt IN↔POST ở nominal ≤ 0,5 dB. Mục này chờ MagFlux.

## 4. Lỗi HW: ngắn mạch / hở mạch / mức (mỗi dòng: hệ quả → cách bắt trong netlist/SPICE → DSP có cần mô phỏng không)
| Ca | Hệ quả | Bắt bằng | DSP |
|---|---|---|---|
| MP573 C27 (100u, cấp ra T2) rò/chập | DC vào sơ cấp T2 → bão hòa lõi, méo LF | SPICE .op với R rò 10k | Không (lỗi linh kiện) |
| MP573 tải hở (không cắm) | T2 + zobel C9/R25 peaking HF | SPICE AC RL = 1 MΩ | Không; DSP tải cố định |
| MP573 ra chập | Q6 class A, dòng giới hạn bởi R47 47R/1 W, nóng | SPICE .op RL = 1 Ω | Không |
| MP573 Line +29 dBu vào LA502/MU524 | MU524 ngoài vùng NAT (> +10 dBu ở IN 10) → vùng EXTRAPOLATED, GR 40–50 dB, clip U1.2 | SPICE + probe MU524 1.2.0 | **Có**: gate stress, NaN/finite |
| Phantom +48 khi Line/DI | MP573 RLY chặn; LA502/MU524 không thấy | Netlist RLY1 | Không |
| C15 (SC) hở | Không nén, fail-safe | gmk ac | Không |
| R42 hở (xả SLOW) | C36 không xả → AUTO max-select giữ GR vĩnh viễn | SPICE transient | Không, nhưng **DSP phải đảm bảo nhánh slow luôn xả** (test) |
| D10/D11 hoặc D2/D3 chập | Một nửa chỉnh lưu mất → GR theo cực tính, lệch L/R | SPICE | Không |
| JMP1 để 2-3 (cal) | CV = Vref cố định → GR đứng | Netlist ghi chú | Không |
| Bal TR1/TR2 lệch | CV thump vào audio khi Fast attack (vari-mu kinh điển) | SPICE CV step | **Có**: giữ model hiện có |
| SC filter mới: offset op-amp × x11 | Rect thấy DC → GR nền | SPICE .op, offset 1 mV → 11 mV (THEORY, nhỏ) | Không |
| SC filter: Emph +6 dB làm U3A ×11 clip sớm 6 dB | Trần SC hạ → ratio sụp khi HF lớn | SPICE: sine 6 kHz +22 dBu | **Có**: giữ clip U3A trong model |
| SC filter tự dao động (Sallen-Key Q cao, op-amp vào tải C) | Tiếng rít/GR bất thường | SPICE AC + pole check | Không (Q cố định ≤ 1) |
| MagFlux IN trong vòng feedback | Nếu slot có gain LF/cộng hưởng biến áp + Fast attack → motorboating LF | SPICE loop gain/phase quanh 5–50 Hz, SC HPF bật | **Có** (mục 5) |
| Relay/switch IN↔POST dưới tín hiệu | Click, bước DC qua biến áp | — | **Có**: crossfade 10–20 ms |
| Chuỗi biến áp nối tiếp (MP573 T1,T2 → LA502 T1 → MU524 T1,T2 → out) | Suy giảm 20 Hz/20 kHz cộng dồn | SPICE AC toàn chain | Gate FR mục 6 |

## 5. DSP: kiến trúc và rủi ro
- **Rate**: TGL chạy preamp 4x (2x khi ≥ 88,2 kHz), tail (dyn + output) 2x. MP573 đặt vào slot preamp 4x. SC filter chạy trong `sideHook` ở 2x (đã có).
- **MP573 DSP** (việc mới): SPICE cho thấy dưới clip MP573 tuyến tính dưới ngưỡng tai (H2 −96…−81 dBc tới +26 dBu) → model = mạng tuyến tính (IIR từ netlist: input RFI, T1, A1/A2 feedback, T2+zobel) + soft clip rail A1/A2 + lõi biến áp (tái dùng model lõi T1 của MU524). Ngân sách CPU ≤ MP566 hiện tại (MP566 là phần nặng nhất của TGL).
- **Vòng feedback + MagFlux IN**: hợp đồng giao tiếp cho project MagFlux: `prepare(rate)`, `reset()`, `double process(double volts)` từng mẫu ở 2x, **latency 0 trong vòng**, không FIR halfband riêng, không lookahead, không cấp phát/khóa. Nếu MagFlux cần OS cao hơn → chỉ cho phép ở POST (POST được có latency, cộng vào PDC). Đây là điều kiện tiên quyết để nhận MagFlux vào X.
- **Switch Off/In/Post**: crossfade 2 đường song song trong 10–20 ms rồi tắt đường cũ; reset state MagFlux khi vào lại.
- **An toàn**: finite guard trên CV và output vòng; denormal flush; idle path của TGL giữ nguyên; param smoothing theo hạ tầng TGL.
- **ID**: plugin ID/param ID mới, không kế thừa preset VTRC.
- **CPU mục tiêu** (PROPOSAL): TGL Levels 1.1.8 ≈ 10,5 % một core stereo 48 kHz (bits_cpu.log). X v3 không MagFlux ≤ 11 %; MagFlux ngân sách riêng.

## 6. Gate ghi trước (không nới để PASS)
- **G-null**: X v3 với scHpf = 235, scEmph = Off, colour Off, preamp bypass → dynamics trùng bit TGL Levels 1.2 (cùng input volts).
- **G-cal**: mục 3 bước 5 ±0,1 dB.
- **G-SC**: mục 3 bước 4.
- **G-FR**: toàn chain Line gain 30, 20 Hz…20 kHz so với SPICE ≤ 0,1 dB; tổng chain chỉ ghi nhận, không đặt đích.
- **G-stress**: +29 dBu vào MU524, mọi timing × link, 10 s → finite, không DC kẹt, GR nhả về < 0,1 dB trong 10 s sau khi tắt tín hiệu.
- **G-alias**: dùng lại gate alias TGL (OUTPUT +6/+12).
- **G-CPU**: mục 5.
- ABX ≥ 12/16 chỉ cho các thay đổi được cho là nghe được (Emph, Colour IN vs POST).

## 7. Phase (GMK 0 → 4b), thứ tự và ước lượng công
| Phase | Việc | Output | Công |
|---|---|---|---|
| 0 | DECISIONS_X v3, sync_map, fork TGL_Levels 1.2 → project X | DECISIONS, cây thư mục | nhỏ |
| 1 HW | Netlist VSTRIPX-R0 = MP573_R1 + VTRC-FUSE-R3 (sections) + interface; gmk check | .net + audit | nhỏ |
| 1b HW | Port SC filter G2 vào R3 giữa C15/U3A, 3-pos HPF + 3-pos Emph → R1; slot E dạng SWITCH + placeholder | .net R1 | trung bình |
| 2 | SPICE: interface load, SC filter AC/offset/clip, chain FR, ca lỗi mục 4 | REPORT | trung bình |
| 3 (4a) | MP573 DSP (mới), SC filter trong sideHook, slot stub + crossfade | source | **lớn nhất** |
| 4b | G-null, G-cal, G-SC, G-FR, G-stress, G-alias, CPU; build Windows | REPORT | trung bình |
| 5 | Nhận MagFlux theo hợp đồng mục 5 → G Colour | — | chờ project khác |

## 8. Câu hỏi mở (không chặn phase 0–2)
- Q1: ĐÃ CHỐT 2026-12-03: bỏ EQ VTRC.
- Q2: Emph 3k/6k +6 dB đủ chưa, hay muốn thêm 1k (vocal)?
- Q3: MagFlux có thể chạy 2x latency 0 không? (hỏi project MagFlux khi nó xong)
- Q4: Còn copy `vstripx/work/*` sang `V STRIP NAVY BLUE DSP` (máy BATROC).
