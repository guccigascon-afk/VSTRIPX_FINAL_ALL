# HANDOFF V-STRIP X | 2026-12-03 (Thang: "save session, chuẩn bị hết token")

Netlist: MP573_R1 b0908cc7 (golden, audit PASS 105 row/62 net). DSP: chưa có. Gate đầy đủ `gmk.py check`: NOT RUN (chưa có reports/dsp; sổ là DECISIONS_MP573.md).

## Đã làm (GĐ0–GĐ1)
- Plan v2 (PLAN_VSTRIPX_v2.md): X = MP573 -> Palette(CTX -> SS VCA 2181 + G2 Derr det -> 15IPS -> JFT). Tự chốt thay Thang: bỏ S1, relay K1, FA38/Toneloc/Mojo; Blend, FATSO clamp để sau.
- MP573 golden đọc từ schematic-04 (ảnh 300 dpi): netlist/MP573_R1.net. 76/76 trị số R/C/Q khớp partslist-04; T2 theo Carnhill 1:1.7 (partslist SS ghi 1:1.5).
- SPICE (ngspice 42, deck sinh từ netlist: spice/mp573_spice.py; model Cordell, 2N6488 = proxy MJE15032C): P2 x=0,11162 -> 3,000 V trên R47 (63,8 mA). Gain/FR/THD xem DECISIONS_MP573.md Block 1.

## Việc tiếp theo (thứ tự)
1. Thang chốt mức neo Palette: +22 dBu (StripEngine) hay +18 (Colour Strip 4) (gap G5).
2. Ghép mức MP573 -> THAT1256 (Zout T2 vs Zin), tính tay + `gmk.py ac`.
3. Tạo project X: copy ColourStrip 0.5.3 (netlist G4b 8a73ebaa) + board MP573; Gate; check_sync.
4. DSP MP573 oracle (Class-A BJT + 2 biến áp); mốc: spice/*.py. 4b: CPU.

## Lưu ý
- G3 (Lm/leakage/lõi T1, T2): phần tuyến tính ĐÓNG 2026-12-03, xem DECISIONS Block 2; fixture ở sync_map cột 5 (spice/mp573_spice.py còn FIX cũ, dùng `gmk spice` thay).
- Cloud: apt ngspice đã cài trong phiên này (cài lại nếu container mới). Không tải được onsemi/Nexperia/Central (403).
- Chưa chạy: SW4 so manual toàn bộ vị trí, mode 300 Ω, THD ở gain 60 (clip A1 ≈ +15 dBu).
