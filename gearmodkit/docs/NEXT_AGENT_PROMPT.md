# SỔ VIỆC DUY NHẤT — Gear Mod Kit (`VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx`)
> **Cập nhật:** 2026-12-29 (v0.16.32, nền `7d4eed81` sau PR `#83`–`#102`). **Giữ file này < 85 dòng.** Sổ vận hành sống: `ops/PLAN.md`, `ops/LEDGER.md`, `ops/BUILDER_SOP.md`, bus GitHub **Issue #62** (`<!-- GMK_STATE_V1 -->`). Luật nền & hướng đã loại: `docs/HANDOFF.md`.

## 1. Đích & Luật Cứng (Hướng 1 đã duyệt)
- **Đích duy nhất:** Một công xưởng white-box analog modeling + Arsenal trên **Full GitHub repo (`VSTRIPX_FINAL_ALL`)** giúp một agent lạ dựng bất kỳ gear analog mới nào (S0 → S5 VST3 + `pluginval 10`) với số chỗ làm tay tối thiểu (`HANDWORK.md ≤ 10`), 0 gate PASS giả, chất lượng ngang hãng (**NMR ≤ 0 dB** + sàn méo `<100 Hz`), CPU thấp & phẳng nhất (báo `worst / 1 kHz`, chỉ giữ cầu chì `CPU_FAIL = 95%`, không dùng trần `CPU_WARN = 25%`).
- **Đóng gói slim:** `MAX_ZIP = 5_000_000` (5 MB), cấm tuyệt đối binary (`.wav`, `.vst3`, `.so`, `.dll`, `.exe`, `.dylib`, `.a`). GPLv3/AGPLv3 chỉ chạy out-of-process. `0` AI-police hooks, `0` ABX 1 tai, chỉ stdlib `unittest` (`0` `pytest`).
- **Đóng băng `gmk-gears` (`75a4f62`):** Không sửa lẻ trên `gmk-gears` (gồm `rude_tube`, `MP573`, `TS500`, `V-STRIP X`) tới khi mở khóa **T8** (W2 + W3 + W4-R4 đều `[AUDIT-GO]`).
- **Luật bằng chứng (Zero-Trust):** Mọi claim phải kèm raw SHA, URL hoặc output lệnh thật (`rc=0`), đối chiếu F7 `0 B` diff trước khi mở PR. Code kit/DSP/exam bắt buộc qua **Fresh-Context Refuting Verifier `[AUDIT-GO]`**.
- **Vùng cấm tuyệt đối:** Không chạm `main` (`d6085a12`), PR `#2`, `wip/n7-average` (`789ba06`), PR `#69` (cấm raw-merge), `gmk-gears` (`75a4f62`), `.github/workflows/*` (MCP `403`).

## 2. Trạng thái & Phân vai (HEAD `7d4eed81`, v0.16.32)
- **Đã merge vào `feat/v1-kit-and-vstripx`:** `T1` (`#85`, `#86` Gate CPU 95% + fail-closed `all_bo_qua`), `T2` (`#83` `op-solve`, `#84` per-config OS), `T3` (`#91` block solver + AVX2 11/13–16 ports, `#96` R&D evidence, `#100` post-merge `MANIFEST` Action), `T5` (`#95` SSL 4000 G-Bus R3), `T7a` (`#92` `FILES_SHA256.json`, `#93`/`#97`/`#101` đóng bare `open()` + `test_no_unclosed_files.py`), `#98` (`dk bridge` knob report + `os-pick` estimator), `T7b-EC3` (`#102` Profile $\chi^2$ CI + 41 tests trong `fit_curve.py`).
- **Phân vai hiện hành (100% Web-Only qua Issue #62):**
  - **Board2b (Control Tower / Merge Gate):** Kiểm toán đối kháng độc lập, theo dõi CI 3/3 GREEN, squash-merge PR và đồng bộ `ops/PLAN.md` + `ops/LEDGER.md`.
  - **Factory (T6 Arsenal + T7 Core/Debt/Docs):** Thi công lát cắt độc lập theo `ops/BUILDER_SOP.md` (`locked_paths` → TDD → Tier-0 → Fresh Verifier `[AUDIT-GO]` → PR sạch, không tự merge).
  - **Claude (Runtime / Wave Exams):** Phụ trách `T4` (1176LN W2, PR `#71`), `T5` follow-up (SSL G-Bus R4, PR `#103`), và các file `> 290 KB` (`gmk_dk_runtime.h`, `.github/workflows/*`).
- **LEASE:** `kit/MANIFEST` đã có post-merge Action (`#100`); vẫn giữ tối đa 1 PR Factory mở cùng lúc chạm `MANIFEST` để tránh xung đột.

## 3. Hàng đợi T1–T8 (Chi tiết đầy đủ tại `ops/PLAN.md`)
- [x] **T1–T3 (Chặng 1 — DONE):** `#83`–`#86`, `#91`, `#96`, `#100` đã merge, 3/3 CI GREEN. (Chờ dọn đóng các PR parked `#67`, `#69`, `#78`.)
- [ ] **T4 — Wave 2 1176LN (`PR #71`, `wip/exam-1176`):** `[NO-GO wave=W2]` — chờ `fastExp` minimax + `Q8` phi tuyến, dựng lại evidence + `gmk.py freeze` + `[AUDIT-GO wave=W2]`.
- [ ] **T5 — Wave 4 SSL 4000 G-Bus (`PR #95` merged, `PR #103` `SSL_GBUS_R4` in CI):** Sửa `RV1`/`RV2` (`Makeup 0..+20 dB`, `Threshold -20..+20 dBu`), re-seal & `freeze` trên runtime `#91`.
- [ ] **T6 — Arsenal Catch-up (0 tool cấm):** Đã kiểm 6 commercial `LICENSE` (`#8142074643`) + 3 lô `UNTRIED` trong `tools.tsv` (`#8142868384`, `#8147799903`, `#8152422605`). Còn lại: `refs/soundskulptor` (`89 TODO + 28 SKIMMED`) và các lô `UNTRIED` còn lại.
- [ ] **T7 — Kit Core, Debt & Docs:** Đã xong `T7a-1..4` (`#92`, `#93`, `#97`, `#101`), `T7b-EC3` (`#102`), và xác minh đã có sẵn trên HEAD: `EF86_curves.csv` (210 điểm), numeric `MODEL GAP` (`gap_unwritten`), `sources fetch patent`, `#121 --load`, `CURVE_TYPES`. Còn lại: đồng bộ skill `user:gear-mod-kit`, các ca R&D Carbon còn lại (`fastExp`, `nv=12`, Vari-Mu remote-cutoff, Chan hysteresis, V-STRIP X shared resampler).
- [ ] **T8 — Mở băng `gmk-gears` (`75a4f62`) & CPU M-B (LOCKED):** Chỉ mở khi `T4` (`#71`) + `T5` (`#103`) đều đạt `[AUDIT-GO]`. Nối lại `rude_tube` (`v2`/`v3`, `TR_OUT_LM`), `MP573`, `TS500`, `V-STRIP X`.

## 4. Loại trừ vĩnh viễn (CẤM đề xuất lại)
- **Tools/thư viện cấm:** `Spotify pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP` (archived), `aliasingMeasurement`, `apify--rag-web-browser`, `pcbparts-mcp` cho bóng cổ, `SymPy`, `jafit`, `lcapy`, `PHSI`, `KiCad-Spice-Library` (không nhúng core), `wdf_compiler`, `LiveSPICE`, tự viết `fit_pentode`.
- **Thuật toán/tối ưu đã bác bỏ:** `Capped-Step Newton`, `math_approx` trong `double`, `Holters ADAA`/`PolyADAA`/`theta`, `gemvAvx2` aligned `_mm256_load_pd`, `HWY_RESTRICT`, `blockMul` toàn engine, `04b_inner_steps.h` trên 1176LN, `Q7` linearize trên 1176LN, `loss='soft_l1'` default, `wrdata -i(VC) -i(VB)`, bỏ `ospick.py:264-270` ép `pot=1`, `.gitattributes merge=union`, `AI-police hooks`, ABX 1 tai.
