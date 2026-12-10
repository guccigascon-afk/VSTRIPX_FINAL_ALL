# V-STRIP X — PLAN v4.1 LOCK (2026-12-10, Thang: "chốt lock in đi"; v4.1 = review Gustav)

Thay phần chain/controls của v3/v3.1. Phần còn hiệu lực của v3: calibration (mục 3), ca lỗi HW (mục 4), DSP an toàn/rate (mục 5), gate (mục 6), phase (mục 7).
Nhãn: VERIFIED (file/netlist/source) · THEORY · PROPOSAL.

## 1. Chain (LOCK)
`MP573 (Line) -> LA502 opto -> MU524 vari-mu [SC: HPF/Emph] -> TS500 (15"/Mid/EQ~) -> TGL output driver`

Nguyên tắc: mỗi donor đúng **một** knob tính cách, strip đúng **một** knob mức ra. Mọi thứ khác đóng cứng ở điểm "giữa"/stock, và linh kiện/code của nhánh không dùng thì bỏ khỏi netlist và DSP.

## 2. Controls (LOCK): 4 knob + 2 switch
| # | Control | Kiểu | Default | Ánh xạ | Nguồn |
|---|---|---|---|---|---|
| 1 | **Gain** (MP573) | knob −10…+10 dB liên tục | 0 (unity Line, −0,16 dB @1k) | trim P1A/P1B, **SW4 cố định 30** (v4.1) | VERIFIED SPICE ±10,1 dB |
| 2 | **Compress** (LA502+MU524) | knob | 0 | R3 compression (P2) | VERIFIED code TGL |
| 3 | **Drive** (TS500) | knob −15,07…+13,88 dB | giữa (0,5) | P1 network law | VERIFIED ModelData.h |
| 4 | **Output** (TGL output driver) | knob −24…+12 dB | 0 | OutputDriver | VERIFIED code TGL |
| S1 | **Timing** | Fast / Slow / Auto | Auto | R3 B5 | VERIFIED code |
| S2 | **SC** | Stock 235 / 90 / 90+6k | Stock | HPF + Emph G2 gộp 1 switch | PROPOSAL (G2 = PROXY Derr) |

## 3. Đóng cứng / bỏ (minimal build)
| Donor | Đóng cứng | Bỏ khỏi netlist + DSP |
|---|---|---|
| MP573 | Line (pad −26), SW4 = 30, phase 0 | RLY1/RLY2/RLY3 + nhánh Mic 300/1200 + DI, SW4 các nấc khác, SW3, phantom |
| LA502/MU524 | opto ON, vari ON, stereo link ON | switch opto/vari/link; nhánh EQ-sidechain TGL |
| SC | Emph chỉ 6 kHz +6 dB | Emph 3 kHz (Q2 đóng: bỏ 3k, không thêm 1k) |
| TS500 | 15 ips, Sat ~ (Mid), Bias/EQ ~ (head bump), output P2 = 0 dB | SW1/SW3/SW4, DG412 nhánh không dùng, HB2 (C25/C28, C31/C34), LP của 7.5", bảng clamp Lo/Hi, Fade modes/bumps/lps; TS500 output param |
| Strip | meter = Output | slot Off/IN/POST, crossfade slot, MagFlux, Warmth riêng, meter Pre/Compress |

## 4. Review v4.1 (lăng kính Gustav/GSSL 20th, 2026-12-10)
- **Đổi Gain từ SW4 6 nấc sang trim ±10 dB.** Ở −18 dBFS = +4 dBu, nấc 40 đẩy +14 dBu vào MU524, vượt vùng NAT (> +10 dBu, v3 mục 4). Nấc 50/60 là vùng stress, nấc 10/20 bypass tầng đầu. Vậy 10 dB/nấc quá thô để đặt mức vào comp. Trim ±10 dB chỉnh mịn; từ 0 tới +6 dB (+10 dBu danh định) nằm trong vùng NAT, +6…+10 dB là vùng EXTRAPOLATED giống nấc 40, giữ vì phần cứng cho phép và G-stress phủ (THEORY + SPICE).
- **Drive (TS500) + Output = cặp Drive/Trim của GSSL 20th** (VERIFIED mẫu, mod-canon). Drive kiêm makeup sau GR, giữ TS500 không "ngủ" khi nén sâu. Không phải rủi ro, không cần auto-gain.
- **Rủi ro đã xóa:** Gain 50/60 stress (tối đa còn +14 dBu danh định vào MU524 ở trim +10, thay vì +34), màu đổi theo nấc, PDC 76 (host bù, không phải rủi ro).
- **Rủi ro 1 ĐÓNG (SIM, reports/G3_thd_LINE30_*.csv):** MP573 Line SW4 30: 1 kHz H2 ≤ −81 dBc tới +26 dBu (trong suốt); 20 Hz H2 −79 dBc ở +20 dBu → −27 dBc ở +26 dBu (lõi T2/Q6 LF). Màu MP573 trong X = bão hòa LF biến áp khi đỉnh bass chạm ~+26 dBu, với trim +10 (+14 dBu danh định) đỉnh bass tới được → nửa trên knob Gain là "LF weight" có thật. A1/A2 rail clip không xảy ra ở SW4 30 → được bỏ khỏi model ở 4b nếu G-CPU cần. ABX còn lại chỉ để xác nhận, không còn là kill.
- **Rủi ro 2 ĐANG XỬ LÝ:** thread MP573 expose trim P1 realtime-safe + audit min/mid/max.
- **Pro review chung:** thứ tự comp → tape đúng thực hành: opto/vari attack chậm để lọt transient, TS500 bão hòa HF trước (> +4 dB) nên bắt chính các đỉnh đó (THEORY). Link cố định ON: đúng cho bus/stereo, vô hại cho mono.

## 5. Gate bổ sung cho LOCK
- **G-freeze-TS500**: TS500_X (đã cắt) trùng bit VDLTS500 0.1.6 ở speed=1, mode=1, eq=1, output 0, cùng input volts.
- **G-freeze-MP573**: MP573 trong X (Line cố định) FR/gain trùng mp573_render LINE (R2) ≤ 0,01 dB ở SW4 30, trim −10/0/+10.
- **G-SC** (v3 mục 3.4) chỉ cho 3 vị trí S2.
- **G-CPU**: ≤ TGL Levels 1.1.8 (≈10,5 %) + TS500 sau cắt (0,05 s/s trước cắt).

## 6. Việc tiếp: chỉ delta, KHÔNG làm lại
Đã có, tái dùng nguyên evidence: MP573 netlist R2 (lock, gmk check PASS) + DSP mp573_render + audit-4b 1 kHz PASS (thread "Hoàn tất MP573 và smoke test kit"); TS500 = VDLTS500 0.1.6; dynamics = TGL 1.2 / VTRC-FUSE-R3.
1. DECISIONS_X + sync_map trỏ tới netlist/DSP sẵn có; fork TGL 1.2.
2. Đóng cứng switch ở tầng param/DSP (MP573 Line, TS500 15"/Mid/EQ~), không cắt/rebuild netlist MP573 khi thread MP573 còn chạy audit. Bỏ linh kiện thừa khỏi netlist = bước sau, chỉ khi audit MP573 xong.
3. Việc mới thật: SC switch trong sideHook, ghép 3 khối, gate mục 5.
