# SỔ VIỆC DUY NHẤT — Gear Mod Kit (`VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx`)
> **Cập nhật:** 2026-12-26 (Hướng 1 đã duyệt). **Giữ file này < 100 dòng.** Đích, luật, trạng thái, hàng đợi chỉ nằm ở đây; KHÔNG tự lập plan mới, không tạo file `.md`/plan khác. Luật nền và hướng đã loại: `docs/HANDOFF.md`.

## 1. Đích & Luật Cứng (Hướng 1 đã duyệt)
- **Đích duy nhất:** Một bộ kit trên **Full GitHub repo (`VSTRIPX_FINAL_ALL`) làm nguồn chính** giúp **một agent lạ** tự dựng bất kỳ gear analog mới nào từ netlist + internet công khai (S0 → S5 VST3 + `pluginval 10`) với **số chỗ phải làm tay tối thiểu**, 0 gate PASS giả, chất lượng ngang hãng (**NMR ≤ 0 dB + sàn méo dải trầm `<100 Hz`**), CPU thấp & phẳng nhất.
- **Đóng gói slim (Hướng 1):** **Bỏ trần 700 kB.** Giữ `MAX_ZIP = 5_000_000` (5 MB chống nhồi binary) + cấm đuôi binary (`.wav`, `.vst3`, `.so`, `.dll`, `.exe`, `.dylib`, `.a`).
- **LICENSE / AI-police / ABX (Hướng 1):** **Bỏ qua thủ tục LICENSE** (công cụ GPLv3 chỉ chạy out-of-process, không chép source). **0 AI-police hooks** (không thêm Stop hook, `Canny`/`nullius`, regex policing). **0 ABX 1 tai** (`gmk.py os-pick` quyết bằng NMR ≤ 0 dB + sàn méo `<100 Hz`).
- **Thước đo kit:** Số chỗ agent lạ phải làm tay (bài thi MP566 lần 1: `55` dòng `HANDWORK.md`, dừng ở S4 → mục tiêu thi lại: **đạt S5, `HANDWORK.md ≤ 10` dòng, 0 script vá tay**).
- **Cấm làm tay trên gear:** Đóng băng mọi việc sửa lẻ trên `gmk-gears` (gồm cả **CPU M-B `rude_tube`**, `MP573`, `TS500`, `V-STRIP X`) cho tới khi đạt **M3a**. Phép thử `"7749"`: thứ nhân lên theo số gear/người dùng thì để ngoài kit.
- **Không bao giờ đòi máy thật:** Theo thang nguồn 7 bậc trong `kit/AGENTS.md`. **Không refactor kiến trúc** khi chưa có lý do đo được.
- **Luật bằng chứng (Zero-Trust):** Mọi claim phải dán `git rev-parse HEAD` + output lệnh thật (`rc`) hoặc nguồn sơ cấp / `file:line`; chưa chạy thì ghi `ĐOÁN`. Ô chỉ được tick khi có lệnh + `rc`. Không tự code tự chấm (qua fresh-context verifier).
- **Kiểm nhanh:** Sửa docs: `test_slim_portable` + `manifest --check`. Sửa `.py` trong `kit/`: test riêng + 1 negative-control + `selftest --fast`. `selftest` đầy đủ chạy 1 lần khi gom xong.
- **Git & Rò rỉ:** PR nhỏ vào `feat/v1-kit-and-vstripx` (kit) và `main` (gears). **CẤM đụng `main`, PR #2, `gmk-gears` (đang đóng băng). CẤM raw-merge `wip/n7-average`** (commit `789ba06` còn `mp573_dk.h` trong lịch sử; chỉ trích patch sạch).

## 2. Trạng thái & Lộ trình Khóa Cứng (M1 → M2 → M3a → M3b → M4)
- **Đã merge vào `feat/v1-kit-and-vstripx` (`361d2d4`):** `kit#42`..`#59` (Phase 1 + N1–N6 + 2.2 + 2.3; full CI 3/3 PASS). **gears `main`:** `#23`–`#25`; `gmk-gears#26` đang ghim `KIT_REF` ở `8ca88f9`.
- **Phân vai (1 sổ duy nhất, không giẫm chân):**
  - **Build lane (Antigravity — Sole Builder/Fixer):** Vá patch theo TDD, chạy test + `manifest --check` + `selftest --fast`, push `wip/*` tới CI 3/3 xanh rồi **HARD STOP** (không tự merge).
  - **Supervisor & Fresh-Context Blind Auditor (Gemini):** Kiểm mù độc lập đúng SHA trước khi merge PR; **bỏ Claude khỏi active loop**.
- **Thứ tự khóa cứng:**
  - **M1 (HIỆN TẠI):** Xanh **PR #60** (`wip/friction-rooms`: vá dứt điểm 4 High + 5 Medium từ comment `#issuecomment-8087512882`, raw ledger `wip/exam-1176` `2f286ef4`) → Auditor chấm mù độc lập → Merge vào `feat/v1-kit-and-vstripx` → Dọn nhánh `wip/*` cũ đã thay thế. **Sau M1: đóng băng vá gate** (chỉ mở lại nếu M2 đụng lỗi tái hiện được).
  - **M2 (`wip/exam-1176`):** Hoàn tất 1176LN S2→S5 trên nền kit đã merge, kéo **`HANDWORK.md` từ `32` → `≤ 10` dòng**, 0 script vá tay, `check --release` PASS (hiện `7e100bb` FAIL (5): CPU 111%@15kHz > 95%, `T1_K`/`T2_K` PLACEHOLDER, 2N3707 PROXY).
  - **M3a (Họ Compressor + Thi mù SSL G-Bus):** Mở rộng `CURVE_TYPES` (`OPTO/VCA/OTA/OPAMP`) + `MOSFET` + nguồn vari-mu/opto → Thi mù nghiệm thu cuối **SSL G-Bus** (3.3, không đưa tài liệu).
  - **M3b (12 nâng cấp Full-Power):** (1) Cache (`ngspice`/C++/bridge), (2) Anti-403 + (3) **BATROC-GMK 5-Hop**, (4) Digitizer 3 tầng, (5) `VDL_DSP_Base_2_0_0`, (6) batch `ngspice`, (7) Capped-Step Newton / (8) Chebyshev / (9) Holters ADAA, (10) Headless CI (`DawDreamer`/`hph`/`bpts`/`pluginval 10`/`RTSan`/`visqol`/`auraloss`/`rtcheck`), (11) Open Vaults (`@ADI`/`Partuno`/`pcbparts-mcp`/`KiCad-Spice-Library`/`models_ugr.7z`/`circuit-codex`), (12) `gmk` full-repo packaging theo Hướng 1.
  - **M4 (Mở băng `gmk-gears`):** Cập nhật `KIT_REF` ở `gmk-gears#26`, tái tạo `FILES_SHA256.json` VDL, nối lại **CPU M-B `rude_tube`**, `MP573`, `TS500`, `V-STRIP X`.

## 3. Hàng đợi thực thi (Strict TDD)
### Chặng 1 — Vá kit (Phase 1)
- [x] **1.1–1.6d & Cửa ra chặng 1:** Đã merge `#51` (`71e5203`) + `#52` (`8ca88f9`); `selftest` Linux/Windows PASS; nền SAT có `reset()`, `dk regen`, `sources.py`, `gmk ac`, `os-pick`, op-amp `.lib`, `12AT7` `GG/XI/CG`, `bom-diff`, slim portable.

### Chặng 2 — Thi thật (Phase 3)
- [x] **3.1 Thi lại MP566 lượt A (24/12, `8ca88f9`): CHƯA ĐẠT.** Tới S5/`pluginval 10`, 30 dòng làm tay, `check --release` FAIL (4); 18 chỗ thiếu G1–G18 ở `exam_mp566_2/gaps.md`.
- [ ] **3.2 Bài thi 1176LN (M2):** `wip/exam-1176` `7e100bb` đạt S0–S3, `audit-4b`/`wrapper_check`/`pluginval 10`/`hph` PASS, nhưng `check --release` FAIL (5), `HANDWORK.md` 32 dòng (đích `≤ 10`).
- [ ] **3.3 Thi mù SSL G-Bus (M3a):** Nghiệm thu MỘT lần cuối cùng, không đưa tài liệu, sau khi xong `CURVE_TYPES` OPTO/VCA/OTA/OPAMP.

### Chặng 3 — Nâng cấp kit (Phase 2)
Mỗi mục N đi 4 bước: **đ** test đỏ, **x** xanh, **l** agent lạ làm lại, **2** gear thứ hai.

| # | Kit phải tự làm được | Nhánh, sha, đã tới đâu | Việc kế |
|---|---|---|---|
| N1 | Tìm nguồn theo linh kiện & họ mạch (G18) | Đã merge `361d2d4` (`wip/after-exam` `1fd26cd`): đ x | l; 2 = MP573 |
| N2 | Đồ thị vector trong PDF ra CSV (G7) | Đã merge `361d2d4` (`wip/part-pdf-curve` `be16ce9`): đ x | l |
| N3 | Đồ thị biến áp ra model (G12) | Đã merge `361d2d4` (`wip/part-xfmr-fr` `e9d79c4`): đ x | l |
| N4 | `os-pick`: phần phi tuyến sống mọi nấc (G6) | Đã merge `361d2d4` (`wip/part-ospick-vfs` `807ad01`) | l |
| N5 | Số hãng in thành dòng đích trước netlist (G2) | Đã merge `361d2d4` (77/77 số, 0 sai; 12/13 holdout) | l |
| N6 | Zener 5V1, node hở, `fit-physical`, `MODEL GAP` | Đã merge `361d2d4` (`dk` chưa có tụ phi tuyến `CJO` zener) | l; `bom-diff` |
| N7 | Méo số khi op-amp cắt cứng (G5), rung 15 kHz @ 96 kHz | `wip/n7-average` `d4e853c` (TR-BDF2 4x, mặc định TẮT). **CẤM raw-merge** (`mp573_dk.h` ở `789ba06`) | Patch sạch sau M2 nếu cần |
| N8 | CPU nhẹ & phẳng (2.1b) | `wip/part-cpu` `f159599` (KHÔNG gộp). `blockMul` & `_mm256_load_pd`+`__restrict__`: **ĐÃ ĐO & BỎ** (< 5%) | Đo `mask`+`g` sau M2 |

- [ ] **2.0 M1 — Xanh PR #60 (`wip/friction-rooms`):** Vá 4 High (`ospick._onset` advice-only, `make_slim.py` giữ 3 file `VDL_COMP_DSP_Base_1_0_4/tests/` + test `init --comp-base`/`dk bridge`, `superseded/` không khóa nhầm 3 ca gate, `check_sync` nhận rail `+24V`/`+15V`/`-15V`/`48V`/`VCC.A`) + 5 Medium (`sources fetch` archive→MOVED, luật mọi lớp ngoài `repo`/`project` BLOCKED, `NOT RUN` trong fence vẫn bị soát, `./evidence/probe_*.txt`, dòng cuối báo cáo `hph` bị cắt).
- [ ] **2.1a Rung 15 kHz @ 96 kHz (N7):** Mở, chờ trích patch sạch từ `wip/n7-average` sau M2.
- [ ] **2.1b SIMD floor (N8):** FTZ/DAZ (`ScopedNoDenormals`) đã có ở COMP & SAT; thêm `HWY_DYNAMIC_DISPATCH` 1 lần/block (hoặc `HWY_COMPILE_ONLY_STATIC`+`HWY_SKIP_NON_BEST_BASELINE` tránh `-mavx2` `#1460/#1570/#1707`), `Chowdhury-DSP/math_approx` (`BSD-3`: `exp/log/tanh/Wright-Omega`) + `lolremez` (`WTFPL`)/`Sollya` (`fpminimax`), `unevens/hiir` (`v1.30` polyphase IIR OS); đo bằng `llvm-mca-19`.
- [x] **2.2 `fit_curve.py` & `check_deck`:** HOÀN TẤT (`99/99` PASS `rc=0`).
- [x] **2.3 S5 Smoke `hph` 0.2.0:** `test_hph_validator` PASS (`rc=0`). Binary Linux; Windows/macOS: `NOT RUN`.

### Chặng 4 — Mở băng `gmk-gears` (M4)
*Điều kiện mở khóa:* Đạt **M2 + M3a + M3b**. Cập nhật `KIT_REF` ở `gmk-gears#26`, tái tạo `FILES_SHA256.json` VDL (11/11 lệch, 0 corrupt).

## 4. Kho backlog M3a–M4 (không làm trước M2)
- **M3a — Họ Compressor:** `CURVE_TYPES` (`gmk/core.py:519`) thêm `OPTO/VCA/OTA/OPAMP/MOSFET/VARI_MU`; `dk` thêm `MOSFET`; vari-mu (2 Koren song song cho H3 MU524); opto ngoài `VTL5C3` (`VTL5C2` Eichas-Zölzer 2016); lõi biến áp Chan + `Rpar` song song ngoài (eddy-current loss); diode đẳng nhiệt `I_S(T)`; thi mù **SSL G-Bus**.
- **M3b — 12 nâng cấp Full-Power:** Cache `~/.gmk_cache/` SHA-256 (`ngspice`/C++/bridge); `gmk/spice.py` `control_path()` guard (chặn `' " $ \` \ { } ~` & Windows non-ASCII trong `.control`); Anti-403 + `@Stagehand Api` (Cloudflare/GroupDIY) + **BATROC-GMK 5-Hop**; `.wav`/`.frd`/`.zma` parser (`scipy.signal`) + `gmk.py digitize` + `overlay.png` (`WebPlotDigitizer v5.5.1 cli.js`) + Welford online mean/var `.utd` & cột `Ig` uTracer6; `VDL_DSP_Base_2_0_0`; batch `ngspice`; Capped-Step Newton / Chebyshev / Holters ADAA; Headless CI (`DawDreamer` / `hph` / `bpts` / `pluginval 10` / `RTSan` / `visqol` / `auraloss` / `rtcheck`; **CẤM `Spotify pedalboard` cho test block-size `#535/#539`**); Open Vaults (`@ADI` 15,685 linh kiện / `Partuno` / `pcbparts-mcp` / `KiCad-Spice-Library` / `models_ugr.7z` / `circuit-codex`); `gmk` full-repo packaging theo Hướng 1.
- **M4 — Gear còn lại:** **`rude_tube`** (`TR_OUT_LM` 15→6 H, alias `P1_OD2`, CPU M-B `v2` AVX2 4-lane `5.8x–6.4x` null `-155.1 dB`, `v3` predictor, bảng `softplus^x`, FIR AVX); **MP573** (`os-pick` 2x/4x/8x `P1=1`, H2 dải giữa, `T1_SAT`); **TS500** (H3 TP3, 80 Hz, `T2`); **V-STRIP X** (CPU, gate riêng, H3 MU524).
- **Dài hạn:** Điện dung liên cực triode (#19), dòng lưới `12AU7` (#11), máy sạch Windows/macOS + DAW thật (#25), LLM khác Claude chạy trọn 1 gear (#13), trích 219 bài SoundSkulptor (#22/#28), tag `1.0` (#14), G5/G7/G14 mở rộng nếu M2/M3 đụng, VS1 segfault `pluginval` (cần backtrace từ `tools/run_crashcatch.sh`).
- **Loại trừ vĩnh viễn (CẤM đề xuất lại):** `SymPy`, `Eigen`, `lmfit`, `PySpice`, `Browserbase` (archived), `pulp`, `mcp-octopart`, `AI-police hooks`, ABX 1 tai, `Spotify pedalboard` (`#535/#539`).
