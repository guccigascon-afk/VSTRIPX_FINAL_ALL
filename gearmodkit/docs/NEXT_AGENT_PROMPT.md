# SỔ VIỆC DUY NHẤT — Gear Mod Kit (`VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx`)
> **Cập nhật:** 2026-12-27 (PR #68 `fix/kit-hardening-preflight`, sau #63 `483927f`, #64 `48b3d76`, #65 `f8dc27e`, #66 `95345e4`). **Giữ file này < 100 dòng.** Đích, luật, trạng thái, hàng đợi chỉ nằm ở đây; KHÔNG tự lập plan mới, không tạo file `.md`/plan khác. Luật nền và hướng đã loại: `docs/HANDOFF.md`.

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
- **Đã merge vào `feat/v1-kit-and-vstripx` (`95345e4`):** `kit#42`..`#59` (`361d2d4`), PR `#60` (`bacf10c0`, M1), PR `#61` (`93ad284`, M2 kit), PR `#63` (`483927f`), PR `#64` (`48b3d76`), PR `#65` (`f8dc27e`, `--stereo-link-det`), PR `#66` (`95345e4`, `ScopedNoDenormals`). **PR hiện tại:** `#68` (`fix/kit-hardening-preflight`). **gears `main`:** `#23`–`#25`; `gmk-gears#26` ghim `KIT_REF` ở `8ca88f9`.
- **Phân vai (1 sổ duy nhất, không giẫm chân):**
  - **Build lane (Antigravity — Sole Builder/Fixer):** Vá patch theo TDD, chạy test + `manifest --check` + `selftest --fast`, push `wip/*` tới CI 3/3 xanh rồi **HARD STOP** (không tự merge).
  - **Supervisor & Fresh-Context Blind Auditor (Gemini):** Kiểm mù độc lập đúng SHA trước khi merge PR; **bỏ Claude khỏi active loop**.
- **LEASE:** Khóa 3 file nóng (`MANIFEST`, `gmk_dk_runtime.h`, `selftest.py`) — đúng 1 chủ sở hữu tại 1 thời điểm.
- **Thứ tự khóa cứng:**
  - **M1 (XONG):** **PR #60** đã merge (`bacf10c0` vào `feat/v1-kit-and-vstripx`). **Đóng băng vá gate** (chỉ mở lại nếu đụng lỗi tái hiện được).
  - **M2 (Kit XONG — PR #61 `93ad284`):** Đóng nốt CI Step 11, gỡ `gmk_hooks.py`, `M2-RUNCHECK-CPU`, `M2-SPICE-GUARD`, `tools.tsv`. Bài thi 1176LN (`wip/exam-1176`) chạy song song S2→S5.
  - **M3a / M3b / Hardening (PR #63–#68):** Đã merge `#63` (`483927f`), `#64` (`48b3d76`), `#65` (`f8dc27e`), `#66` (`95345e4`); **PR `#68` (`fix/kit-hardening-preflight`)** siết `audit-4b` `BỎ QUA`, `os-pick` timeout+checkpoint, `doctor` pre-flight, `digitize` timeout, `cache` `base_dir`. Tiếp: thi mù **SSL G-Bus** (3.3).
  - **M3b (KẾ):** Nâng cấp Full-Power — danh sách chi tiết duy nhất tại **§4**.
  - **M4 (Mở băng `gmk-gears`):** Cập nhật `KIT_REF` ở `gmk-gears#26`, tái tạo `FILES_SHA256.json` VDL, nối lại **CPU M-B `rude_tube`**, `MP573`, `TS500`, `V-STRIP X`.

## 3. Hàng đợi thực thi (Strict TDD)
### Chặng 1 — Vá kit (Phase 1)
- [x] **1.1–1.6d & Cửa ra chặng 1:** Đã merge `#51` (`71e5203`) + `#52` (`8ca88f9`); `selftest` Linux/Windows PASS; nền SAT có `reset()`, `dk regen`, `sources.py`, `gmk ac`, `os-pick`, op-amp `.lib`, `12AT7` `GG/XI/CG`, `bom-diff`, slim portable.

### Chặng 2 — Thi thật (Phase 3)
- [x] **3.1 Thi lại MP566 lượt A (24/12, `8ca88f9`): CHƯA ĐẠT.** Tới S5/`pluginval 10`, 30 dòng làm tay, `check --release` FAIL (4); 18 chỗ thiếu G1–G18 ở `exam_mp566_2/gaps.md`.
- [ ] **3.2 Bài thi 1176LN (M2):** `wip/exam-1176` `7e100bb` đạt S0–S3, `audit-4b`/`wrapper_check`/`pluginval 10`/`hph` PASS, `HANDWORK.md` 32 dòng (đích `≤ 10`). 27/12: PR #71, thẻ `2N3707` National Process 07, giữ Q8 hằng; nấc ALL có ngoại lệ Thang ký (vượt 2,0 dB ở 0,7 dB mức vào trên cùng). 28/12, `b654889`: ALL 8x, năm nấc kia 2x, CPU 15 kHz ALL 87,6 %, R4 38 % @ 192k; `check --release --approvals` rc=0; thay bản `53413bd` bị `[NO-GO wave=W2]`, chờ kiểm toán lại. Sau khi PR #68 merge: `getProgramName` của hai bản nền COMP và SAT trả tên rỗng, vst3validator báo ERROR; đổi thành `"Default"` như project 1176.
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
| N7 | Méo số khi op-amp cắt cứng (G5), rung 15 kHz @ 96 kHz | `04b_inner_steps.h` đã ở `93ad284`; nối cờ trên `wip/m3a-kit`. **CẤM raw-merge** `wip/n7-average` (`mp573_dk.h` ở `789ba06`) | Kiểm định `s=1,2,4` (`s=8` lẻ) |
| N8 | CPU nhẹ & phẳng (2.1b) | `wip/part-cpu` `f159599` (KHÔNG gộp) | Đo `mask`+`g` sau M2 |

- [x] **2.0 M1 — Xanh PR #60 (`bacf10c0`):** Đã merge vào `feat/v1-kit-and-vstripx` (vá 4 High + 5 Medium từ `wip/friction-rooms`; xác minh bởi `git log`).
- [ ] **2.1a Rung 15 kHz @ 96 kHz (N7):** Đang nối cờ CLI/bridge `--inner-steps` trên `wip/m3a-kit` (`04b_inner_steps.h` đã ở `93ad284`; cấm raw-merge `wip/n7-average`).
- [ ] **2.1b SIMD floor (N8):** FTZ/DAZ (`ScopedNoDenormals`) đã có ở COMP & SAT; thêm `HWY_DYNAMIC_DISPATCH` 1 lần/block (hoặc `HWY_COMPILE_ONLY_STATIC`+`HWY_SKIP_NON_BEST_BASELINE` tránh `-mavx2` `#1460/#1570/#1707`), `lolremez` (`WTFPL`)/`Sollya` (`fpminimax`), `unevens/hiir` (`v1.30` polyphase IIR OS); đo bằng `llvm-mca-19`.
- [x] **2.2 `fit_curve.py` & `check_deck`:** HOÀN TẤT (`99/99` PASS `rc=0`).
- [x] **2.3 S5 Smoke `hph` 0.2.0:** `test_hph_validator` PASS (`rc=0`). Binary Linux; Windows/macOS: `NOT RUN`.

### Chặng 4 — Mở băng `gmk-gears` (M4)
*Điều kiện mở khóa:* Đạt **M2 + M3a + M3b**. Cập nhật `KIT_REF` ở `gmk-gears#26`, tái tạo `FILES_SHA256.json` VDL (11/11 lệch, 0 corrupt).

## 4. Kho backlog M3a–M4 (chi tiết duy nhất)
- **M3a — Họ Compressor:** `CURVE_TYPES` (`gmk/core.py:537`) thêm `OPTO/VCA/OTA/NMOS/PMOS`; `dk` thêm `MOSFET` (`kind==11`); `OPAMP4` (`TL074` DIP-14); vari-mu guard; `VTL5C2` dual-tau (`p[14]`/`U_CELL2`); Chan `RPAR`; diode đẳng nhiệt `I_S(T)` (cấm đè `VT` toàn cục); `--inner-steps` & `--stereo-link`; 9 file CC0 `circuit-codex` (`d447cecaf`, 12 subckt); `fit_curve.py` (VCA/OTA, zener `<3.3V` `DF+DR`, dedup); thi mù **SSL G-Bus**.
- **M3b — Nâng cấp Full-Power:** Cache `~/.gmk_cache/` SHA-256 (`ngspice`/C++/bridge); Anti-403 + `@Stagehand Api` (Cloudflare/GroupDIY) + **BATROC-GMK 5-Hop**; `.wav`/`.frd`/`.zma` parser (`scipy.signal`) + `gmk.py digitize` + `overlay.png` (`WebPlotDigitizer v5.5.1 cli.js`) + Welford online mean/var `.utd` & cột `Ig` uTracer6; `VDL_DSP_Base_2_0_0`; batch `ngspice`; Chebyshev; Headless CI (`DawDreamer`/`hph`/`bpts`/`pluginval 10`/`RTSan`/`rtcheck`); Open Vaults (`@ADI` 15,685 linh kiện / `Partuno` / `models_ugr.7z` / `circuit-codex`); `gmk` full-repo packaging theo Hướng 1.
- **M4 — Gear còn lại:** **`rude_tube`** (`TR_OUT_LM` 15→6 H, alias `P1_OD2`, CPU M-B `v2` AVX2 4-lane `5.8x–6.4x` null `-155.1 dB`, `v3` predictor, bảng `softplus^x`, FIR AVX); **MP573** (`os-pick` 2x/4x/8x `P1=1`, H2 dải giữa, `T1_SAT`); **TS500** (H3 TP3, 80 Hz, `T2`); **V-STRIP X** (CPU, gate riêng, H3 MU524).
- **Dài hạn:** Điện dung liên cực triode (#19), dòng lưới `12AU7` (#11), máy sạch Windows/macOS + DAW thật (#25), LLM khác Claude chạy trọn 1 gear (#13), trích 219 bài SoundSkulptor (#22/#28), tag `1.0` (#14), G5/G7/G14 mở rộng nếu M2/M3 đụng, VS1 segfault `pluginval` (cần backtrace từ `tools/run_crashcatch.sh`).
- **Loại trừ vĩnh viễn (CẤM đề xuất lại):** `Capped-Step Newton`; `math_approx` trong `double`; `Holters ADAA`/`PolyADAA`/`theta` damping; `auraloss`/`visqol` làm oracle độc lập; `pcbparts-mcp` đèn cổ & copy `KiCad-Spice-Library`; nhóm tool/opt đo thua (`gemvAvx2` aligned, `HWY_RESTRICT`, `blockMul`, `Spotify pedalboard` `#535/#539`, `SymPy`, `Eigen`, `lmfit`, `jafit`, `optuna`, `lcapy`, `wdf_compiler`, `PHSI`, tự viết `fit_pentode`); `PySpice`, `Browserbase` (archived), `pulp`, `mcp-octopart`, `AI-police hooks`, ABX 1 tai.
