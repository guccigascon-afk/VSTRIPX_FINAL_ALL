# SỔ VIỆC DUY NHẤT — Gear Mod Kit (`VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx`)
> **Cập nhật:** 2026-12-29 (v0.16.32, nền `4416e2ef`, **100% NO-CLAUDE**). **Giữ file này < 85 dòng.** Sổ vận hành sống: `ops/PLAN.md`, `ops/LEDGER.md`, `ops/BUILDER_SOP.md`, bus GitHub **Issue #62** (`<!-- GMK_STATE_V1 -->`). Luật nền & hướng đã loại: `docs/HANDOFF.md`.

## 1. Đích & Luật Cứng (Hướng 1 đã duyệt)
- **Đích duy nhất:** Công xưởng white-box analog modeling + Arsenal trên **Full GitHub repo (`VSTRIPX_FINAL_ALL`)** giúp agent bất kỳ dựng gear analog mới (S0 → S5 VST3 + `pluginval 10`) với số chỗ làm tay tối thiểu (`HANDWORK.md ≤ 10`), 0 gate PASS giả, chất lượng ngang hãng (**NMR ≤ 0 dB** + sàn méo `<100 Hz`), CPU thấp & phẳng nhất (báo `worst / 1 kHz`, chỉ giữ cầu chì `CPU_FAIL = 95%`, bỏ `CPU_WARN = 25%`).
- **Đóng gói slim:** `MAX_ZIP = 5_000_000` (5 MB), cấm tuyệt đối binary (`.wav`, `.vst3`, `.so`, `.dll`, `.exe`, `.dylib`, `.a`). GPLv3/AGPLv3 chỉ chạy out-of-process. `0` AI-police hooks, `0` ABX 1 tai, chỉ stdlib `unittest` (`0` `pytest`).
- **Đóng băng `gmk-gears` (`75a4f62`):** Không sửa lẻ trên `gmk-gears` (`rude_tube`, `MP573`, `TS500`, `V-STRIP X`) tới khi mở khóa **T8** (W2 + W3 + W4-R4 đều `[AUDIT-GO]`).
- **Luật bằng chứng (Zero-Trust):** Mọi claim phải kèm raw SHA, URL hoặc output lệnh thật (`rc=0`), đối chiếu SHA-256 / `0 B` diff sau khi push. Code kit/DSP/exam bắt buộc qua **Fresh-Context Refuting Verifier `[AUDIT-GO]`**.
- **Vùng cấm tuyệt đối:** Không chạm `main` (`d6085a12`), PR `#2`, `wip/n7-average` (`789ba06`), PR `#69` (cấm raw-merge), `gmk-gears` (`75a4f62`), `.github/workflows/*` qua MCP (`403`).

## 2. Trạng thái & Phân vai (HEAD `4416e2ef`, v0.16.32 — 100% NO-CLAUDE)
- **Đã merge vào `feat/v1-kit-and-vstripx`:** `T1` (`#85`, `#86`), `T2` (`#83`, `#84`), `T3` (`#91`, `#96`, `#100` `manifest.yml` tự build lại `gmk_dk_runtime.h` + `MANIFEST`), `T5` (`#95`, `#103` `SSL_GBUS_R4` `82431a1d` 3/3 GREEN), `T7a` (`#92`, `#93`, `#97`, `#101`, `#104`), `#98`, `T7b` (`#102`, `#106` `vdlmu524_2koren`).
- **Phân vai hiện hành (100% Web-Only qua Issue #62 — Claude OFF, 0 chờ Claude):**
  - **Board2b (Control Tower / Merge Gate):** Kiểm toán đối kháng độc lập, theo dõi CI 3/3 GREEN, squash-merge PR và đồng bộ `ops/PLAN.md` + `ops/LEDGER.md`.
  - **Factory Swarm (T4 Prep + T6 Arsenal + T7 Core/Debt/Docs):** Rút 2–3 lát cắt `locked_paths` rời nhau mỗi nhịp (`TDD` → `Tier-0` → Fresh Verifier `[AUDIT-GO]` → PR sạch). File `<= 100 KB` (`tools.tsv` `68 KB`, `USER_PROMPTS.md` `51.8 KB`) đẩy bằng `create_or_update_file` + đối chiếu SHA-256; file `> 100 KB` (`AGENT_ERRORS.md` `105.8 KB`, `selftest.py` `141.4 KB`) tách/rotate hoặc upload Web UI / Stagehand `setInputFiles` (25 MiB).
- **MANIFEST & Runtime Action:** `.github/workflows/manifest.yml` (`#100`) tự sinh `gmk_dk_runtime.h` (`305.9 KB`) + `MANIFEST` sau merge; **đã gỡ khóa serial 1-slot `MANIFEST`**.

## 3. Hàng đợi T1–T8 (Chi tiết tại `ops/PLAN.md`)
- [x] **T1–T3 (DONE):** `#83`–`#86`, `#91`, `#96`, `#100` merged 3/3 CI GREEN. PR `#67`, `#69`, `#78` đã ĐÓNG.
- [ ] **T4 — Wave 2 1176LN (BLOCKER DUY NHẤT tới `T8`):** `EC1` (`ce5811dd`) + `EC5` (`01a09d3c`, `[AUDIT-GO]`) sẵn sàng. Factory `S10` dựng `rd/carbon-1176-w2-ready` tích hợp `01a09d3c` + vá 3 dòng `resetStatesToDC()` (`02_model_core.h:201-216`) + `Q8` phi tuyến + `gmk.py freeze` tới `[AUDIT-GO]`.
- [x] **T5 — Wave 4 SSL 4000 G-Bus (DONE):** `PR #103` (`SSL_GBUS_R4`, `82431a1d`, CI `52339534516` 3/3 GREEN).
- [ ] **T6 — Arsenal Catch-up (`S7`, `S9`):** `S7` sửa `tools.tsv` (`68.3 KB`: đổi `PHSI` `L147` `MIT->NO`, cập nhật `:65` ở `L114/L115/L188/L255`, sửa đủ 9 dòng lệch cột Batch-1 `USE`, gộp Batch 5); `S9` chạy Batch 6 + `EC6` (`LA-2A`/`EQP-1A`).
- [ ] **T7 — Kit Debt & Docs (`S6a`, `S6b`, `S7`, `S8`):** `S6a` đẩy `EC7` (`164a9fe1`); `S6b` harvest `EC4` (`rd/carbon-vstrix-os` @ `21eb4a2e`, đã push `[AUDIT-GO]`); `S7` nối `USER_PROMPTS.md` (`51.8 KB`) + rotate/nối `AGENT_ERRORS.md` (`105.8 KB`, `#182+`); `S8` vá 16 `open()` + `README.md:7` (`87->100`) + `32 TODO` trong `refs/soundskulptor/`.
- [ ] **T8 — Mở băng `gmk-gears` (`75a4f62`) (LOCKED):** Mở ngay sau khi `T4` đạt `[AUDIT-GO]`.

## 4. Loại trừ vĩnh viễn (CẤM đề xuất lại)
- **Tools/thư viện cấm:** `Spotify pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` (bóng cổ), `SymPy`, `jafit`, `lcapy`, `PHSI`, `KiCad-Spice-Library` (core), `wdf_compiler`, `LiveSPICE`, tự viết `fit_pentode`.
- **Thuật toán đã bác bỏ:** `Capped-Step Newton`, `math_approx` trong `double`, `Holters ADAA`/`PolyADAA`/`theta`, `gemvAvx2` aligned `_mm256_load_pd`, `HWY_RESTRICT`, `blockMul` toàn engine, `04b_inner_steps.h` trên 1176LN, `Q7` linearize trên 1176LN, `loss='soft_l1'` default, `wrdata -i(VC) -i(VB)`, bỏ `ospick.py:264-270` ép `pot=1`, `.gitattributes merge=union`, `AI-police hooks`, ABX 1 tai.
