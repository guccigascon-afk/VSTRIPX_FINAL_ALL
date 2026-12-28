# SỔ VIỆC DUY NHẤT — Gear Mod Kit (`VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx`)
> **Cập nhật:** 2026-12-29 (v0.16.32, nền `4416e2ef`, **100% NO-CLAUDE**). **Giữ file này < 85 dòng.** Sổ vận hành sống: `ops/PLAN.md`, `ops/LEDGER.md`, `ops/BUILDER_SOP.md`, bus GitHub **Issue #62** (`<!-- GMK_STATE_V1 -->`). Luật nền & hướng đã loại: `docs/HANDOFF.md`.

## 1. Đích & Luật Cứng (Hướng 1 đã duyệt)
- **Đích duy nhất:** Công xưởng white-box analog modeling + Arsenal trên **Full GitHub repo (`VSTRIPX_FINAL_ALL`)** giúp agent bất kỳ dựng gear analog mới (S0 → S5 VST3 + `pluginval 10`) với số chỗ làm tay tối thiểu (`HANDWORK.md ≤ 10`), 0 gate PASS giả, chất lượng ngang hãng (**NMR ≤ 0 dB** + sàn méo `<100 Hz`), CPU thấp & phẳng nhất (báo `worst / 1 kHz`, chỉ giữ cầu chì `CPU_FAIL = 95%`, bỏ `CPU_WARN = 25%`).
- **Đóng gói slim:** `MAX_ZIP = 5_000_000` (5 MB), cấm tuyệt đối binary (`.wav`, `.vst3`, `.so`, `.dll`, `.exe`, `.dylib`, `.a`). GPLv3/AGPLv3 chỉ chạy out-of-process. `0` AI-police hooks, `0` ABX 1 tai, chỉ stdlib `unittest` (`0` `pytest`).
- **Đóng băng `gmk-gears` (`75a4f62`):** Không sửa lẻ trên `gmk-gears` (`rude_tube`, `MP573`, `TS500`, `V-STRIP X`) tới khi mở khóa **T8** (W2 + W3 + W4-R4 đều `[AUDIT-GO]`).
- **Luật bằng chứng (Zero-Trust):** Mọi claim phải kèm raw SHA, URL hoặc output lệnh thật (`rc=0`), đối chiếu F7 `0 B` diff trước khi mở PR. Code kit/DSP/exam bắt buộc qua **Fresh-Context Refuting Verifier `[AUDIT-GO]`**.
- **Vùng cấm tuyệt đối:** Không chạm `main` (`d6085a12`), PR `#2`, `wip/n7-average` (`789ba06`), PR `#69` (cấm raw-merge), `gmk-gears` (`75a4f62`), `.github/workflows/*` (MCP `403`), `gmk_dk_runtime.h` (`> 290 KB`).

## 2. Trạng thái & Phân vai (HEAD `4416e2ef`, v0.16.32 — 100% NO-CLAUDE)
- **Đã merge vào `feat/v1-kit-and-vstripx`:** `T1` (`#85`, `#86`), `T2` (`#83`, `#84`), `T3` (`#91`, `#96`, `#100` `MANIFEST` Action), `T5` (`#95`, `#103` `SSL_GBUS_R4` `82431a1d` 3/3 GREEN), `T7a` (`#92`, `#93`, `#97`, `#101`, `#104`), `#98` (`dk bridge` + `os-pick`), `T7b` (`#102` Profile $\chi^2$ CI, `#106` `vdlmu524_2koren` `42694764`).
- **Phân vai hiện hành (100% Web-Only qua Issue #62 — Claude OFF, 0 chờ Claude):**
  - **Board2b (Control Tower / Merge Gate):** Kiểm toán đối kháng độc lập, theo dõi CI 3/3 GREEN, squash-merge PR và đồng bộ `ops/PLAN.md` + `ops/LEDGER.md`.
  - **Factory Swarm (T4 Prep + T6 Arsenal + T7 Core/Debt/Docs):** Rút 2–3 lát cắt `locked_paths` rời nhau mỗi nhịp theo `ops/BUILDER_SOP.md` (`TDD` → `Tier-0` → Fresh Verifier `[AUDIT-GO]` → PR sạch, không tự merge). File `60–100 KB` (`tools.tsv`, `AGENT_ERRORS.md`) đẩy thẳng bằng `create_or_update_file` (`F7_DIFF_BYTES=0`).
- **MANIFEST Action:** `.github/workflows/manifest.yml` (`#100`) tự cập nhật sau merge; **đã gỡ khóa serial 1-slot `MANIFEST`**.

## 3. Hàng đợi T1–T8 (Chi tiết tại `ops/PLAN.md`)
- [x] **T1–T3 (DONE):** `#83`–`#86`, `#91`, `#96`, `#100` merged 3/3 CI GREEN. PR `#67`, `#69`, `#78` đã ĐÓNG.
- [ ] **T4 — Wave 2 1176LN (BLOCKER DUY NHẤT tới `T8`):** `EC1` (`ce5811dd`) + `EC5` (`01a09d3c`, `[AUDIT-GO]`, `-14.91%..-24.59%` HF/ALL-mode) sẵn sàng. Factory `S10` dựng nhánh `rd/carbon-1176-w2-ready` tích hợp `01a09d3c` + vá 3 dòng `resetStatesToDC()` (`02_model_core.h:201-216`) + khôi phục `Q8` phi tuyến + `bundle_runtime.py` + `gmk.py freeze` tới `[AUDIT-GO]`.
- [x] **T5 — Wave 4 SSL 4000 G-Bus (DONE):** `PR #103` (`SSL_GBUS_R4`, `82431a1d`, CI `52339534516` 3/3 GREEN).
- [ ] **T6 — Arsenal Catch-up (`S7`, `S9`):** `S7` đẩy `tools.tsv` (`71 KB` single-file MCP) xóa 4 tool cấm + sửa đủ 9 dòng lệch cột Batch-1 `USE` + gộp Batch 5; `S9` chạy Batch 6 `UNTRIED` + `EC6` (`LA-2A`/`EQP-1A` S0–S2).
- [ ] **T7 — Kit Debt & Docs (`S6`, `S7`, `S8`):** `S6` đẩy `EC7` (`164a9fe1`); `S7` nối `USER_PROMPTS.md` (`51 KB`) + `AGENT_ERRORS.md` `#182+`; `S8` vá 16 `open()` + `README.md:7` (`87->100`) + `32 TODO` trong `refs/soundskulptor/`. (`EC4` `rd_vstrix_shared_os/` đang nằm local ở chat `EC4`, cần 1 lệnh push của chủ sở hữu.)
- [ ] **T8 — Mở băng `gmk-gears` (`75a4f62`) (LOCKED):** Mở ngay sau khi `T4` đạt `[AUDIT-GO]`.

## 4. Loại trừ vĩnh viễn (CẤM đề xuất lại)
- **Tools/thư viện cấm:** `Spotify pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` (bóng cổ), `SymPy`, `jafit`, `lcapy`, `PHSI`, `KiCad-Spice-Library` (core), `wdf_compiler`, `LiveSPICE`, tự viết `fit_pentode`.
- **Thuật toán đã bác bỏ:** `Capped-Step Newton`, `math_approx` trong `double`, `Holters ADAA`/`PolyADAA`/`theta`, `gemvAvx2` aligned `_mm256_load_pd`, `HWY_RESTRICT`, `blockMul` toàn engine, `04b_inner_steps.h` trên 1176LN, `Q7` linearize trên 1176LN, `loss='soft_l1'` default, `wrdata -i(VC) -i(VB)`, bỏ `ospick.py:264-270` ép `pot=1`, `.gitattributes merge=union`, `AI-police hooks`, ABX 1 tai.
