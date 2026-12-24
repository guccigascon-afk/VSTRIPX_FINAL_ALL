# SỔ VIỆC DUY NHẤT — Gear Mod Kit (`VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx`)
> **Cập nhật:** 2026-12-24 (sau khi merge `kit#42`, `gears#23`, `gears#24`). **Giữ file này < 100 dòng.** `STATE.md` và `HANDOFF.md` là lịch sử; KHÔNG tự lập plan mới.

## 1. Đích & Luật Cứng (từ `USER_PROMPTS.md` & `STATE.md` §0e)
- **Đích duy nhất:** Một bộ kit mỏng (`slim kit`) giúp **một agent lạ** tự dựng bất kỳ gear analog mới nào từ netlist + internet công khai (S0 → S5 VST3 + `pluginval 10`) với **số chỗ phải làm tay tối thiểu**, 0 gate PASS giả, chất lượng ngang hãng (**NMR ≤ 0 dB + sàn méo dải trầm `<100 Hz`**), CPU thấp & phẳng nhất.
- **Thước đo kit:** Số chỗ agent lạ phải làm tay (bài thi MP566 lần 1: `55` dòng `HANDWORK.md`, dừng ở S4 → mục tiêu thi lại lần 2: **đạt S5, ≤ 10 dòng, 0 script vá tay**).
- **Cấm làm tay trên gear:** Đóng băng mọi việc sửa lẻ trên `gmk-gears` (`rude_tube` 6 H, `MP573` mid-H2) cho tới khi **Phase 3 (Thi lại MP566)** đạt. Phép thử `"7749"`: sửa gì phải cộng hưởng cho mọi gear tương lai.
- **Không bao giờ đòi máy thật:** Theo thang nguồn 7 bậc trong `kit/AGENTS.md` (đã merge ở `kit#42`).
- **Zero AI-police bloat:** Không thêm Stop hook, `Canny`/`nullius`, hay regex policing.
- **Luật bằng chứng:** Mọi claim phải dán output lệnh thật (`rc`) hoặc `file:line`; chưa chạy thì ghi `ĐOÁN`. Mỗi PR nhỏ chỉ chạy test riêng + 1 negative-control test + `selftest --fast`; `selftest` đầy đủ để CI chạy. Không đụng `main`.

## 2. Trạng thái GitHub đã xác minh (2026-12-24)
- **Đã merge:** `kit#42` (`feat/kit-arsenal`, 303 tools + thang nguồn 17/12), `kit#43`, `gears#23` (MP573 `VBBE`/T2/`1e-5`), `gears#24` (`docs/exam-mp566`, 55 dòng `HANDWORK.md`).
- **Nhánh WIP đang mở:** `feat/kit-no-handwork` (`bfa82008`) — `(a) ngfit2+NBV`, `(b) VBBE warn`, `(d) THD msg` đã có code; `(e)` SAT base `callback_rt.cpp` đang **RED (`rc 5`)**; `(c) dk regen` dừng giữa chừng chưa chạy hết `test_dk_regen.py`.

## 3. Hàng đợi thực thi (Strict TDD — 1 Micro-PR / 1 phiên Claude)
### Phase 1 — Khóa WIP & Diệt lỗi False-PASS từ bài thi MP566/MP573
- [ ] **1.1 (PR #A — `feat/kit-no-handwork`):** Vá `VDL_SAT_DSP_Base_1_0_0` thiếu `AudioProcessor::reset()` (`DspCore.h` thêm `lastSr_` + `reset()`; `PluginProcessor.h/.cpp` thêm `void reset() override`). Xác nhận `callback_rt.cpp` RED `rc 5` → GREEN `rc 0` (0 alloc) + `selftest --fast`. *(Lưu ý: `kit/MANIFEST` không theo dõi `VDL_SAT_DSP_Base_1_0_0`.)*
- [ ] **1.2 (PR #B — `feat/kit-no-handwork`):** Chạy trọn `test_dk_regen.py` (kể cả case `bridge` & 10-tone `_measure()`), kiểm `FLAGS` ở `regen.py:7`, xác nhận `selftest --fast` rc 0, bỏ nhãn WIP & mở PR.
- [ ] **1.3 (PR #C — `sources.py`):** Bỏ auto-spoof Chrome UA khi 403 (`sources.py:367,492`); HTTP 200 `<1500` ký tự ghi `NO_TEXT` thay vì `BLOCKED`; `--quote` trượt thì lưu tạm vào `sources/ev/_pending/`; `sources grep` loại trừ `manifest.tsv`/`fetch_ledger.tsv`/`search_log.tsv`; `_html_text` giữ link `.pdf`.
- [ ] **1.4 (PR #D — `ac.py`):** `gmk ac` từ chối (`rc 2`) khi có `TRIODE`/`DIODE`/`BJT`/`JFET` nằm trên đường tín hiệu `--in -> --out` trừ khi truyền `--allow-open`.
- [ ] **1.5 (PR #E — `ospick.py`):** In rõ `(sig_idx, level, sample_idx, failed_count)` khi Oracle fail; cấm in `PASS` trước khi Oracle fail; tôn trọng pot đã `--set`; sửa cờ `--dbfs=-18`; cảnh báo/thang mức cho preamp gain cao (`>20 dB`) và in rõ `V/FS`.
- [ ] **1.6a (PR #F — `core.py`):** Registry op-amp mở rộng qua `.lib`/cờ CLI để `LT1206` chạy mà không sửa `core.py:103-105`.
- [ ] **1.6b (PR #G — `audio_std.lib`):** Bổ sung card `12AT7/ECC81` có `GG/XI/CG` (dẫn nguồn datasheet) chống runaway `Vgk +67 V`.
- [ ] **1.6c (PR #H — `s1_check.py`):** `bom-diff` in `| ignored=N` ngay trên dòng `PASS` + ghi rõ schema CSV trong `-h`.
- [ ] **1.6d (PR #I — Docs kit):** Ghi rõ đơn vị `T_SAT` (`V·s`), ghi `--comp-base` bắt buộc cho mọi loại gear khi dùng `dk bridge`, thêm tìm kiếm 4-hop theo họ mạch ở `S0_init.md` với URL gốc sạch (0 redirect `google.com/search`).

### Phase 2 — Nâng cấp lõi Kit (chỉ làm sau khi Phase 1 xanh)
- [ ] **2.1a (PR #J — Solver 96 kHz):** Vá ringing/chaos 15 kHz @ 96 kHz (`gmk_dk_runtime.h:274`, `MP573 3b-f`) bằng damping tùy chọn (`default theta=0.5` bit-identical) + test RED 96 kHz + `manifest --check --verify-copies`.
- [ ] **2.1b (PR #K — SIMD floor):** Thêm `ScopedNoDenormals` (FTZ/DAZ) và đánh giá minimax `Exp/Tanh/Log` (~−100 dB) trên `gmk_dk_runtime.h` đo bằng `llvm-mca-19` (`V2.1:L48-60`, `AGENT_ERRORS #165`).
- [ ] **2.2 (PR #L — `fit_curve.py` & `check_deck`):** Batch `wrdata` + `loss='soft_l1'` + parser `.utd` dấu phẩy châu Âu + `sanitize_tube_subckt` (`V1:L132`); thêm lint `check_deck` bắt lệch chân & bẫy `1M` = milli (`V1:L133`).
- [ ] **2.3 (PR #M — S5 Smoke):** Gắn `hph v0.2.0` (prebuilt Linux MIT, verify `SHA256SUMS.txt`) song song `pluginval 10`.

### Phase 3 — Cổng nghiệm thu: Thi lại MP566 (Clean-Room Stranger Agent)
- [ ] Agent lạ chỉ dùng slim kit mới chạy MP566 S0 → S5: đạt VST3 + `pluginval 10` + `hph`, 0 false-PASS, NMR ≤ 0 dB + đạt sàn trầm `<100 Hz`, làm tay giảm từ `55` → `≤ 10` dòng, 0 script vá tay.
- [ ] **Chỉ sau khi Phase 3 ĐẠT:** quay lại hoàn thiện `gmk-gears` (`rude_tube` 6 H, `MP573` mid-H2) bằng kit mới, rồi mở Phase 4 (Arsenal ngoài: `@ADI` CSV exporter, `WebPlotDigitizer v5.5.1 cli.js`, `visqol-jax`, `TONE3000`/`NAM`).
