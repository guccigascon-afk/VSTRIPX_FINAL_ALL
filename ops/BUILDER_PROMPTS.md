# Mẫu Prompt Khởi Tạo Chat Builder Mới (Copy-Paste Là Chạy Đúng Kỷ Luật)

> Cách dùng: Mở 1 chat Gemini mới, gắn **`@superpowers` `@adversarial-auditor` `@GitHub MCP Server`**, rồi dán đúng 1 khung dưới đây. Mỗi chat chỉ làm đúng 1 Task ID, không ôm lan man.

## 1. Builder Chat W2 — Chốt Wave 2 (`S10` 1176LN -> `[AUDIT-GO wave=W2]`)
> **Trạng thái hiện tại:** `S10` đang được chạy trực tiếp trên Antigravity; giữ nguyên mẫu bên dưới làm tham chiếu, không mở thêm chat Gemini trùng lặp.
```text
@superpowers @adversarial-auditor @GitHub MCP Server
Bạn là **Builder Chat W2** phụ trách duy nhất **Task T4 (`S10`)** trong `guccigascon-afk/VSTRIPX_FINAL_ALL` (nhánh dev: `feat/v1-kit-and-vstripx`, bus điều phối: Issue #226).

1. Pre-flight bắt buộc:
   - Đọc `ops/PLAN.md`, `ops/LEDGER.md`, `ops/BUILDER_SOP.md` và comment mới nhất trên Issue #226.
   - Tạo `git worktree` riêng cho nhánh cô lập `rd/carbon-1176-w2-ready` từ `rd/carbon-1176-hf-all` (`01a09d3c`).
2. Thi công chuẩn 4 bước `@superpowers`:
   - Spawn **Worker Subagent** tích hợp `01a09d3c` + vá 3 dòng `resetStatesToDC()` (`dk_rt/02_model_core.h:201-216`) + khôi phục `Q8` phi tuyến + chạy `gmk.py check --release` và `gmk.py freeze` ra `rc=0`.
   - Bạn (Coordinator) kiểm diff sạch (`0` binary cấm, `0` `pytest`, `0` chạm `main`/`gmk-gears`/`.github/workflows/*` qua MCP; không đẩy `gmk_dk_runtime.h` vì `manifest.yml` tự build lại sau merge).
   - Spawn **Fresh-Context Refuting Verifier** độc lập (blind diff, chạy lại lệnh thật) để xuất phán quyết `[AUDIT-GO wave=W2 sha=<SHA>]` hoặc `[NO-GO]` kèm raw log.
3. Chốt sổ:
   - Đối chiếu SHA-256 / `0 B` diff sau khi push MCP (`<= 60 KB` `push_files` hoặc `<= 100 KB` `create_or_update_file`), đăng phán quyết `[AUDIT-GO wave=W2 ...]` kèm raw SHA + `rc=0` lên Issue #226 và báo ngắn gọn tiếng Việt cho tôi.
```

## 2. Builder Chat W4 — Dựng Sạch Wave 4 (`SSL_GBUS_R3/R4` — ĐÃ DONE PR `#103`)
```text
@superpowers @adversarial-auditor @GitHub MCP Server
Bạn là **Builder Chat W4** phụ trách duy nhất **Task T5** trong `guccigascon-afk/VSTRIPX_FINAL_ALL` (nhánh dev: `feat/v1-kit-and-vstripx`, bus điều phối: Issue #226).

1. Pre-flight bắt buộc:
   - Đọc `ops/PLAN.md`, `ops/LEDGER.md`, `ops/BUILDER_SOP.md` và Issue #226.
   - Tạo `git worktree` riêng từ HEAD mới nhất của `feat/v1-kit-and-vstripx`.
2. Thi công chuẩn 4 bước `@superpowers`:
   - Spawn **Worker Subagent** dựng hoàn chỉnh bài thi Wave 4 SSL G-Bus: tầng đệm op-amp + vòng sidechain VCA, đo attack `0.1 ms` với cửa sổ `>= 80–100 ms`, dựng `targets.tsv` thật + `SC_LINK`, chạy đủ `audit-diff`, `audit-4b`, `gmk.py check --release`, `gmk.py freeze` ra `rc=0`.
   - CẤM tuyệt đối các tool bị cấm (`NEXT_AGENT_PROMPT.md:26-28`), `0` binary cấm, `0` `pytest`, không chạm `gmk-gears` hay `.github/workflows/*` qua MCP.
   - Spawn **Fresh-Context Refuting Verifier** độc lập (blind diff + chạy lại lệnh thật) để xuất phán quyết `[AUDIT-GO wave=W4 sha=<SHA>]`.
3. Chốt sổ:
   - Đẩy nhánh sạch (`<= 60 KB` `push_files` hoặc `<= 100 KB` `create_or_update_file` + SHA-256 check), mở PR vào `feat/v1-kit-and-vstripx`, đăng `[AUDIT-GO wave=W4]` lên Issue #226 và báo ngắn gọn tiếng Việt.
```

## 3. Builder Chat Arsenal & Debt — Khôi Phục Research 23–29/12 (`T6` hoặc `T7`)
```text
@superpowers @adversarial-auditor @GitHub MCP Server
Bạn là **Builder Chat Kit/Arsenal** phụ trách **Task T6** (hoặc **T7**, chọn 1 task chưa có PR mở trong `ops/LEDGER.md`) trên `guccigascon-afk/VSTRIPX_FINAL_ALL` (nhánh dev: `feat/v1-kit-and-vstripx`, Issue #226).

1. Pre-flight bắt buộc:
   - Đọc `ops/PLAN.md`, `ops/LEDGER.md`, `ops/BUILDER_SOP.md` và Issue #226.
   - Tạo `git worktree` riêng từ HEAD mới nhất của `feat/v1-kit-and-vstripx`.
2. Thi công chuẩn 4 bước `@superpowers`:
   - Tuân thủ danh sách cấm vĩnh viễn (`NEXT_AGENT_PROMPT.md:26-28`: cấm `pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`, `PHSI`...).
   - Spawn **Worker Subagent** làm theo TDD (RED -> GREEN -> REFACTOR), chỉ dùng stdlib `unittest` (`0` `pytest`).
   - Coordinator chạy full `unittest` + `test_selftest_contract.py` + `gmk.py manifest --check` (`rc=0`).
   - Spawn **Fresh-Context Refuting Verifier** độc lập để kiểm đột biến/biên và chốt `[AUDIT-GO]`.
3. Chốt sổ:
   - Đẩy nhánh sạch (`<= 60 KB` `push_files`, `<= 100 KB` `create_or_update_file` + SHA-256 check; file `> 100 KB` tách/rotate hoặc upload Web UI / Stagehand `setInputFiles`), mở PR vào `feat/v1-kit-and-vstripx`, cập nhật Issue #226 và báo ngắn gọn tiếng Việt.
```
