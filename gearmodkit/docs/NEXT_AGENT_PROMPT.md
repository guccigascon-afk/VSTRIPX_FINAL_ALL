# SỔ VIỆC DUY NHẤT — Gear Mod Kit (`VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx`)
> **Cập nhật:** 2026-12-26 (khóa v5.3). **Giữ file này < 100 dòng.** Đích, luật, trạng thái, hàng đợi chỉ nằm ở đây; KHÔNG tự lập plan mới, không tạo file plan khác. Luật nền và hướng đã loại: `docs/HANDOFF.md`.

## 1. Đích & Luật Cứng (từ `USER_PROMPTS.md`)
- **Đích duy nhất:** Một bộ kit mỏng (`slim kit < 700,000 B`) giúp **một agent lạ** tự dựng bất kỳ gear analog mới nào từ netlist + internet công khai (S0 → S5 VST3 + `pluginval 10`) với **số chỗ phải làm tay tối thiểu**, 0 gate PASS giả, chất lượng ngang hãng (**NMR ≤ 0 dB + sàn méo dải trầm `<100 Hz`**), CPU thấp & phẳng nhất.
- **Thước đo kit:** Số chỗ agent lạ phải làm tay (bài thi MP566 lần 1: `55` dòng `HANDWORK.md`, dừng ở S4 → mục tiêu thi lại: **đạt S5, ≤ 10 dòng, 0 script vá tay**).
- **Cấm làm tay trên gear:** Đóng băng mọi việc sửa lẻ trên `gmk-gears` (gồm cả **CPU M-B `rude_tube`**, `MP573`, `TS500`, `V-STRIP X`) cho tới khi **Chặng 2/3 (Bài thi thật)** đạt (danh sách ở §4). Phép thử `"7749"`: thứ nhân lên theo số gear/người dùng thì để ngoài kit.
- **Không bao giờ đòi máy thật:** Theo thang nguồn 7 bậc trong `kit/AGENTS.md`. **Zero AI-police bloat:** Không thêm Stop hook, `Canny`/`nullius`, hay regex policing. **Không refactor kiến trúc** khi chưa có lý do đo được.
- **Luật bằng chứng (Zero-Trust):** Mọi claim phải dán output lệnh thật (`rc`) hoặc nguồn sơ cấp / `file:line`; chưa chạy thì ghi `ĐOÁN`. Ô chỉ được tick khi có lệnh + `rc`. Không tin bất kỳ agent nào (kể cả Gemini hay Claude) nếu thiếu bằng chứng chạy lại độc lập.
- **Không ngồi chờ CI / full selftest:** Sửa docs: `test_slim_portable` + `manifest --check`. Sửa `.py` trong `kit/`: test riêng + 1 negative-control + `selftest --fast`. `selftest` đầy đủ chạy 1 lần khi gom xong.
- **Git & Rò rỉ:** PR nhỏ vào `feat/v1-kit-and-vstripx` (kit) và `main` (gears). Không đụng `main` của kit (`PR #2`), không force, không rewrite history. **CẤM raw-merge `wip/n7-average`** (commit `789ba06` còn file private `mp573_dk.h` trong lịch sử; chỉ lấy bằng patch/squash sạch).

## 2. Trạng thái & Phân vai Chốt (2026-12-26 — Chống sa lầy)
- **Đã merge vào `feat/v1-kit-and-vstripx` (`361d2d4`):** `kit#42`..`#59` (Phase 1 + N1–N6 + 2.2 + 2.3; full CI 3/3 PASS). **gears `main`:** `#23`–`#25`; `gmk-gears#26` đang ghim `KIT_REF` ở `8ca88f9`.
- **Phân vai rõ ràng (1 sổ duy nhất, không giẫm chân):**
  - **Gemini (VM Sandbox + Auditor độc lập):** Xây/vá patch theo TDD, chạy Fresh Refuting Verifier (`rc` + SHA-256), khóa sổ việc này và đồng bộ skill `gear-mod-kit`.
  - **Claude Code on the Web (`Sonnet 5.6 Medium`, Cloud):** Chạy bài thi thật (`exam-1176` / 3.3), áp patch/merge PR & dọn nhánh trên GitHub theo đúng thứ tự M1→M4 dưới đây.
- **Lộ trình khóa cứng M1 → M4 (LUẬT DỪNG VÁ GATE):**
  - **M1 (NGAY BÂY GIỜ):** Đẩy `kit_pr60_to_v5_3_final.patch` lên `PR #60` (`wip/friction-rooms`) → Merge `PR #60` vào `feat/v1-kit-and-vstripx` → Dọn 14 nhánh `wip/*` cũ đã thay thế (`fix-F1/F2`, `friction-A1..A4`, `after-exam`, `part-clip-alias`, `part-xfmr-fr`, `part-specs`, `part-pdf-curve`, `kit-upgrade-1`, `phase2-2-fit-and-check-deck`). **SAU M1: ĐÓNG BĂNG VÁ GATE** (chỉ mở lại nếu bài thi thật ở M2 đụng lỗi tái hiện được).
  - **M2 (BÀI THI THẬT):** Chạy dứt điểm `wip/exam-1176` (1176LN S2→S5) trên nền kit `v5.3` để chốt thước đo thực tế (≤ 10 dòng làm tay, 0 script vá tay); giải quyết N7 nếu bài thi đụng alias.
  - **M3 (LỖ HỔNG HỌ COMPRESSOR & NGHIỆM THU 3.3):** Mở rộng `CURVE_TYPES` (`OPTO/VCA/OTA/OPAMP`) + `MOSFET` + nguồn vari-mu/opto → Nghiệm thu cuối **3.3** trên 1 con compressor thật không đưa tài liệu.
  - **M4 (QUAY LẠI GEAR & ARSENAL V5.1):** Mở băng `gmk-gears` (nối lại **CPU M-B `rude_tube`**, `MP573`, `TS500`, `V-STRIP X`, cập nhật `KIT_REF` PR #26) + tích hợp **Arsenal V5.1 ngoài kit** (`@ADI`, `WebPlotDigitizer CLI`, `pedalboard`, `visqol-jax`, `TONE3000/NAM`).

## 3. Hàng đợi thực thi (Strict TDD)
### Chặng 1 — Vá kit (Phase 1)
- [x] **1.1–1.6d & Cửa ra chặng 1:** Đã merge `#51` (`71e5203`) + `#52` (`8ca88f9`); `selftest` Linux/Windows PASS; nền SAT có `reset()`, `dk regen`, `sources.py`, `gmk ac`, `os-pick`, op-amp `.lib`, `12AT7` `GG/XI/CG`, `bom-diff`, docs slim.

### Chặng 2 — Thi thật (Phase 3)
- [x] **3.1 Thi lại MP566 lượt A (24/12, `8ca88f9`): CHƯA ĐẠT.** Tới S5/`pluginval 10`, 30 dòng làm tay, `check --release` FAIL (4); 18 chỗ thiếu G1–G18 ở `exam_mp566_2/gaps.md`.
- [ ] **3.2 Bài thi thật trên `v5.3` (M2):** `exam_mp566_final` (25/12) dừng ở S4 với 5 dòng làm tay (LOW/MID mất phi tuyến) — KHÔNG thi lại MP566; chuyển thẳng sang hoàn tất **`wip/exam-1176`** (1176LN S1/S2/`audit-diff` đã PASS, đang ở `os-pick` → đẩy tới S5 + `pluginval 10`).
- [ ] **3.3 Nghiệm thu MỘT lần, cuối cùng (M3):** 1 gear nén khác loại, không đưa tài liệu, sau khi xong M3 (họ compressor).

### Chặng 3 — Nâng cấp kit (Phase 2)
**Trạng thái 26/12 (`v5.3` Fresh Refuting Verifier: `GO`):** Trên nền `PR #60` (`3b2ca48`), gói `kit_pr60_to_v5_3_final.patch` (`154,063 B`, 37 file, `0` hunk `MANIFEST`, `0` file private) + `gearmodkit_v5_3_slim.zip` (`689,643/700,000 B`, **dư `10,357 B`**) đạt `manifest --check` PASS (`102` full / `93` slim), `g++ -std=c++17 -Wall -Wextra -Werror` `rc=0`, và `16/16` suite bảo mật/hồi quy + `test_freeze.py` (`555.97s`) PASS `rc=0`.
Còn mở nhỏ: `fit_triode` bỏ cả bản fit khi profile từ chối; đường `taskkill` của `gmk.py run` trên Windows (`NOT RUN`); `test_tube_grid_current.py:151` bắt nhầm chuỗi `WARN tube kernel off` khi thiếu cache Highway (lỗi có sẵn trên `3b2ca48`).
Mỗi mục N đi 4 bước: **đ** test đỏ, **x** xanh, **l** agent lạ làm lại, **2** gear thứ hai.

| # | Kit phải tự làm được | Nhánh, sha, đã tới đâu | Việc kế |
|---|---|---|---|
| N1 | Tìm nguồn theo linh kiện & họ mạch (G18) | Đã merge trunk `361d2d4` (từ `wip/after-exam` `1fd26cd`): đ x | l; 2 = MP573 |
| N2 | Đồ thị vector trong PDF ra CSV (G7) | Đã merge trunk `361d2d4` (từ `wip/part-pdf-curve` `be16ce9`): đ x | l |
| N3 | Đồ thị biến áp ra model (G12) | Đã merge trunk `361d2d4` (từ `wip/part-xfmr-fr` `e9d79c4`): đ x | l |
| N4 | `os-pick`: phần phi tuyến sống mọi nấc (G6) | Đã merge trunk `361d2d4` (`wip/part-ospick-vfs` `807ad01` còn 1 diff cần soi) | l |
| N5 | Số hãng in thành dòng đích trước netlist (G2) | Đã merge trunk `361d2d4` (77/77 số, 0 sai; 12/13 holdout) | l |
| N6 | Zener 5V1, node hở, `fit-physical`, `MODEL GAP` | Đã merge trunk `361d2d4` (`dk` chưa có tụ phi tuyến `CJO` zener) | l; `bom-diff` |
| N7 | Méo số khi op-amp cắt cứng (G5), rung 15 kHz @ 96 kHz | `wip/n7-average` `d4e853c` (3 bước TR-BDF2 4x: 5/5 đạt, mặc định TẮT) + `v5.3` vá UAF `leaf.clear()`. **CẤM raw-merge** (`mp573_dk.h` ở `789ba06`) | Patch sạch sau M2 nếu cần |
| N8 | CPU nhẹ & phẳng (2.1b) | `wip/part-cpu` `f159599` (bản thử, KHÔNG gộp). `blockMul` & `_mm256_load_pd`+`__restrict__`: **ĐÃ ĐO & BỎ** (`llvm-mca` 513=513, `-3.29%..+2.00%` < 5%, SIGSEGV 16B) | Đo `mask`+`g` sau M2 |

- [ ] **2.0 Chỗ vướng từ bài thi (G1–G18) & Hardening (`v5.3` GO):** Đã vá xong toàn bộ trong PR #60 + `v5.3`: F1–F5, B3a/B5a/B5b, `freeze --decisions`, `wip/friction-A4` (`GMK_TIMEOUT`), G14 (`OPA2134` cảnh báo fallback), `audit-4b` (cảnh báo kẹp ±16), `chưa chạy ear`, `check_deck` `ngbehavior`, CommonMark fence, symlink/NFC guard, `s1_check`/`ospick`. **Còn lại (hoãn tới M2/M3 — không sa lầy vá trước bài thi):**
  - G5 (ADAA op-amp cắt cứng), G14 (op-amp hồi tiếp dòng `LT1206`, card `OPA2604`/`LM4562S`), G7 (`12AT7` đo thật lệch 11%), `discrete_preamp` 48 kHz +24 dBu mất 49 mẫu, `bom-diff` tự liệt kê `--ignore-file`.
  - Audit mù (12/27 ca phải-FAIL riêng & giả mạo cố ý `pluginval.txt`/`render_wav.cpp` ở `audit_2512/`): chỉ mở nếu M2/M3 đụng.
- [ ] **2.1a Rung 15 kHz @ 96 kHz (N7):** Mở, chờ trích patch sạch từ `wip/n7-average` sau M2.
- [ ] **2.1b SIMD floor (N8):** FTZ/DAZ (`ScopedNoDenormals`) đã có ở COMP & SAT; `_mm256_load_pd`+`__restrict__` **ĐÃ BỎ**; còn đo minimax `Exp/Tanh/Log` bằng `llvm-mca-19` (< 5% thì bỏ).
- [x] **2.2 `fit_curve.py` & `check_deck`:** **HOÀN TẤT 100% (`99/99` PASS `rc=0`)** — `.utd`, `--ia-min`, `sanitize`, `check_deck` (lệch chân, bẫy `1M`, `ngbehavior`), `profile_chi2_ci` (`DELTA_CHI2_95_1DOF=3.841`), đọc `Compatibility modes` ngspice, và `Hypothesis` cho `closedloop.py`.
- [x] **2.3 S5 Smoke `hph` 0.2.0:** `test_hph_validator` PASS (`rc=0` sau cập nhật B5b). Binary Linux; Windows/macOS: `NOT RUN`.

### Chặng 4 — Quay lại gear & Arsenal ngoài (M4 — Sau khi đạt 3.3)
*Điều kiện mở khóa:* Đạt **M2 + M3 (3.3)**. Khi mở khóa: cập nhật `KIT_REF` ở `gmk-gears#26`, tạo lại `FILES_SHA256.json` của VDL (11/11 file lệch đã xác nhận 0 corrupt, `run.py check` PASS 5/5 COMP + 14/14 SAT).

## 4. Kho backlog M3–M4 (không làm trước M2, ghi để không rơi rớt)
Chi tiết: `git show 745046e:gearmodkit/docs/NEXT_AGENT_PROMPT.md` và `gmk-gears` `docs/evidence_2026-12-23/checkpoint/`.
- **M3 — Lỗ hổng họ Compressor (mở rộng model):** `CURVE_TYPES` (`gmk/core.py:331`) thêm `OPTO/VCA/OTA/OPAMP`, `dk` thêm `MOSFET`; vari-mu (`items:69,79` hoặc 2 Koren song song cho H3 MU524); opto ngoài `VTL5C3` (`VTL5C2` Eichas-Zölzer 2016, `items:71,80` — kiểm license trước); lõi biến áp Chan (`items:53`).
- **M4 — `rude_tube` & CPU M-B (#8):** `TR_OUT_LM` 15→6 H (`feat/rude-tube-out-lm`), alias `P1_OD2`, `check --release`. **CPU M-B đang pause, nối lại ngay khi khóa tiếng:** `v2` AVX2 4-lane (`5.8x–6.4x`, null `-155.1 dB`), `v3` predictor, bảng 1-D `softplus^x`, FIR AVX (`checkpoint/cpu/report.md`).
- **M4 — Gear còn lại:** **MP573** (`os-pick` 2x/4x/8x `P1=1` 0 dBFS, H2 dải giữa, `T1_SAT`); **TS500** (H3 TP3, 80 Hz, `T2`); **V-STRIP X** (CPU, gate riêng, H3 MU524 cao 17–21 dB).
- **M4 — Arsenal ngoài V5.1 (để ngoài slim kit):** `@ADI Datasheet Intelligence` (15,685 linh kiện), `Partuno`, `KiCad-Spice-Library`, `Zubax/jafit`, `WebPlotDigitizer v5.5.1 cli.js`, `Spotify pedalboard` (GPL-3: chỉ chạy, không chép), `bpts`, `visqol-jax`, `TONE3000/NAM`, `ExtractModel V4`, `netlistsvg`, `mull`/`mutmut`, `reaper-harness` (Windows), `rtcheck`/`sccache`.
- **Kit dài hạn & Chờ Thang quyết:** `circuit-codex` (#16), điện dung liên cực triode (#19), dòng lưới `12AU7` (#11), máy sạch Windows/macOS + DAW thật (#25), LLM khác Claude chạy trọn 1 gear (#13), trích 219 bài SoundSkulptor (#22/#28), tag `1.0` (#14). **Chờ Thang quyết:** `LICENSE` 2 repo public (#44); viết lại lịch sử git bỏ PDF bên thứ ba; VS1 segfault `pluginval` (cần backtrace từ `tools/run_crashcatch.sh`).
