# Project phụ (TS500, V-STRIP X, MP573, TrueGrit): CHƯA xong, đang xếp sau kit

> 21/12: `mp573_gate/` và `vstripx_src/` (và các project gear khác) đã chuyển sang repo private `guccigascon-afk/gmk-gears`; đường dẫn dưới đây trỏ vào đó, không còn trong repo kit.

Không phải bỏ. Kit làm trước vì mọi project phụ dùng chung nó; project phụ làm tiếp khi kit đạt, hoặc khi một thay đổi của kit làm chúng hỏng (CI / `check --release` đỏ). Việc còn mở của từng project nằm trong các mục lịch sử bên dưới (nguyên văn, không xóa) và sẽ được auditor tổng liệt kê lại.

# ĐANG Ở ĐÂU (15/12 NZ) — đọc mục này trước; các dòng 14/12 bên dưới là lịch sử
> 18/12 (0.16.29): mục "ĐANG Ở ĐÂU (15/12)" dưới đây là lịch sử; chưa thấy ghi X8 đã đóng. Trạng thái hiện tại: `docs/NEXT_AGENT_PROMPT.md` §4 và `HANDOFF.md` của repo `gmk-gears`.
- **X8 (15/12, agent độc lập chỉ đọc slim): X3 và X4 FAIL, chưa phát hành.** (1) 4b chỉ sạch tới +6 dBu: +12 dBu SỬA cả 3 mode; 40 Hz +10 dBu và null 15 kHz 0 dBu SỬA. (2) Audit đặt Oracle P2=0,5 trong khi sản phẩm P2=1, `--vfs-out 27.61` che chênh lệch; P2=1 + vfs-out 55.22: Lo 0 dBu gain −0,45 dB, Mid +12 dBu vẫn SỬA, Lo +12 dBu DK Oracle hỏng (ngspice H2 −27,9/H3 −29,5, sản phẩm −21,9/−24,2). (3) Z2V4 mode Hi ±5 % = GHI. (4) Gói slim còn PDF/schematic/ảnh bên thứ ba, ghi chú nội bộ, không LICENSE.
- Kit 0.16.9. X1 selftest PASS (full và slim), X2 check PASS, X6 VST3 Linux + pluginval 10 (DSP không đổi từ lần chạy), X7 make_slim + selftest slim + claude plugin validate PASS.
- X4 TS500: 4b Mid, Lo không SỬA; Hi không SỬA ở −20…0 dBu, 6 dBu SỬA null −41 dB.
- X5: TS500 `check --release` không cờ PASS (dòng ACCEPT r5 gỡ 15/12, Thang đồng ý).
- 15/12 đã đào thêm: MP573 đạt spec hãng FR/THD/Zin; forum không cho số đo mới; imgur/gearspace không đọc được (không lách).
- Còn mở: X8 phiên độc lập; Windows build, DAW, nghe (người); TrueGrit không có zip trong repo lẫn Project; ảnh imgur MP573 t339 m1879/t228 m1199 (cần người mở).

# ĐANG Ở ĐÂU (14/12 NZ) — đọc 12 dòng này trước
- Kit 0.16.5 (runtime DK nhanh hơn ~19–23 %, cùng nghiệm ≤ 2.3e-9 V). selftest/check PASS. CPU strip: `vstripx_src/evidence/bench_runtime_0165_20261214.txt`; `verify_x` 18/18 PASS với runtime mới (`vstripx_src/evidence/verify_x_runtime_0165_20261214.txt`). Dừng việc CPU (Thang 14/12). MP573 `audit4b_LINE30_*` đã chạy lại 14/12 (JUCE 8.0.4 dựng trong container): `check --release` PASS.
- Project = V-STRIP X. Việc theo thứ tự: (1) MU524 H3 — đã điều tra, KHÔNG sửa model (vstripx_src/evidence/mu524_h3_investigation_20261213.txt: không núm đơn nào chữa được, tốt nhất SUA 140→132); (2) đo lại CPU strip (bench_r5 = 40,1 % nominal 48k, mục tiêu 10 %); (3) TP2/TP1 netlist TS500 lệch 1,4 dB.
- 4b TS500 mở rộng 14/12: Hi 0 dBu H3/H5, Mid 15 kHz 0 dBu alias, Lo H3 3 dBu = SỬA (DECISIONS_TS500 "4b mở rộng"); chưa sửa DSP.
- Cần người: ACCEPT TS500 100 Hz H4 0 dBu; `ear.py` + `os-pick` NMR ≤ 0 dB + `pluginval --strictness-level 10`; Windows/macOS/CI.
- 14/12 đã thử và KHÔNG làm (có số, `mp573_gate/docs/DECISIONS_MP573.md`): vá active-set `solveActiveSet` (bug thật nhưng MP573 NV=8: −2…−23 % CPU, không cùng nghiệm, test vẫn FAIL); neo MP573 bằng `targets.tsv` (`anchor fr_db` dùng `gmk ac` sai với Q/biến áp; số SOS thiếu điều kiện) → MP573 giữ UNANCHORED.
- 14/12 tài liệu donor Sound Skulptor: `refs/soundskulptor/` (FACTS 82 dòng (gồm điểm hiệu chỉnh chính thức từ setup guide) có URL gốc, SPECS, URLS 258 PDF + 573 topic forum, ảnh DC-point của staff). Mọi dòng UNVERIFIED; chưa map node→netlist (việc kế: MP573 A..L, TS500 TP1..7, CP554 A..G làm anchor tp_v).
- 14/12 TS500 netlist r4 (T2 XFMR tỉ số MỖI cuộn 1:1 = 1:2 tổng) đã khóa: XLR/TP7 1,916 (máy 1,878), 1 kHz +0,35 dB (trước +5,87); DK vs ngspice gain 0,0006 dB; sản phẩm C++ không đổi; V/FS ra audit 27,61. 4b SỬA Hi/Lo/Mid/15 kHz không do T2. `VDLTS500_0_1_6/DECISIONS.md` block r4. CHỜ Thang: ACCEPT audit4b r6 (H4 0 dBu, cùng số đã ACCEPT ở r5).
- 14/12 TS500 card `Z2V4` → BZX55C2V4: Oracle SAT Hi/Lo −3,34 → −2,39 dB (máy −2,50); 4b Hi hết SỬA méo, Mid còn H3 6–7 dB, Lo H3 và alias 15 kHz không đổi. ACCEPT chờ Thang nay là `audit4b_TS500_mode1_r7_zener.txt` (H3 0 dBu), thay r6.
- 14/12 TS500 vs số đo thật (`VDLTS500_0_1_6/tests/probe_sweep_20261214.txt`): TP1..7 JPK t134 khớp ±0,2 dB khi SAT left+pots 10 (FAIL TP2/TP1 cũ = config anchor sai, không phải model); bảng test chính thức t83: speed/BIAS khớp ≤0,2 dB tương đối, nhưng XLR lệch +5 dB với T2 nối tiếp, khớp nếu S1‖S2 → cần HW xem T2 (chưa sửa; targets.tsv chưa đổi, chờ duyệt).
- "Xong" = không SỬA trên đường âm chính theo `ear.py` + `os-pick` NMR ≤ 0 dB + `pluginval --strictness-level 10` + CPU đạt + mục sai lệch đã biết ghi rõ (không gọi "1:1").
---
