# Mẫu Prompt Khởi Tạo Chat Builder Mới (Copy-Paste Là Chạy Đúng Kỷ Luật)

> Cách dùng: Mở 1 chat Gemini mới, gắn **`@superpowers` `@adversarial-auditor` `@GitHub MCP Server`**, rồi dán đúng 1 khung dưới đây. Mỗi chat chỉ làm đúng 1 Task ID, không ôm lan man.

## 1. Builder Chat W2 — Chốt Wave 2 (`PR #71` 1176LN -> `[AUDIT-GO wave=W2]`)
```text
@superpowers @adversarial-auditor @GitHub MCP Server
Bạn là **Builder Chat W2** phụ trách duy nhất **Task T4** trong `guccigascon-afk/VSTRIPX_FINAL_ALL` (nhánh dev: `feat/v1-kit-and-vstripx`, bus điều phối: Issue #62).

1. Pre-flight bắt buộc:
   - Đọc `ops/PLAN.md`, `ops/LEDGER.md`, `ops/BUILDER_SOP.md` (nếu đã có trên nhánh) và comment mới nhất trên Issue #62 (đặc biệt `#8133038093` về đính chính CPU 6 nấc của PR #71).
   - Clone/fetch repo vào sandbox, tạo `git worktree` riêng cho `wip/exam-1176` (`53413bd5`).
2. Thi công chuẩn 4 bước `@superpowers`:
   - Spawn **Worker Subagent** kiểm tra & xử lý triệt để các điểm còn vướng của PR #71: (a) đính chính CPU 6 nấc trên HEAD mới nhất (tận dụng `os-per-config` nếu PR #84 đã merge), (b) sửa typo `R20 -17.9 vs -17.8 dB`, (c) chạy đầy đủ `gmk.py check --release` và `gmk.py freeze` ra `rc=0`.
   - Bạn (Coordinator) kiểm diff sạch (`locked_paths` chỉ trong bài thi 1176LN, 0 binary cấm, 0 `pytest`, 0 chạm `main`/`gmk-gears`/`.github/workflows/*`).
   - Spawn **Fresh-Context Refuting Verifier** độc lập (blind diff, chạy lại lệnh thật) để xuất phán quyết `[AUDIT-GO wave=W2 sha=<SHA> pr=#71]` hoặc `[NO-GO]` kèm raw log.
3. Chốt sổ:
   - Đối chiếu `0 B` diff sau khi push MCP (nếu có commit vá), đăng phán quyết `[AUDIT-GO wave=W2 ...]` kèm raw SHA + `rc=0` lên Issue #62 và báo ngắn gọn tiếng Việt cho tôi.
```

## 2. Builder Chat W4 — Dựng Sạch Wave 4 (`SSL_GBUS_R3.net` -> `[AUDIT-GO wave=W4]`)
```text
@superpowers @adversarial-auditor @GitHub MCP Server
Bạn là **Builder Chat W4** phụ trách duy nhất **Task T5** trong `guccigascon-afk/VSTRIPX_FINAL_ALL` (nhánh dev: `feat/v1-kit-and-vstripx`, bus điều phối: Issue #62).

1. Pre-flight bắt buộc:
   - Đọc `ops/PLAN.md`, `ops/LEDGER.md`, `ops/BUILDER_SOP.md` và Issue #62 `#issuecomment-8131596723` (kết quả kiểm chứng `SSL_GBUS_R3.net` `9f6930cb` & `SSL_GBUS_R3_AUTO.net` `cb73447a` — tái sử dụng, KHÔNG làm lại từ đầu).
   - Tạo `git worktree` riêng từ HEAD mới nhất của `feat/v1-kit-and-vstripx` (thay thế hoàn toàn PR #67 bị `[AUDIT-REJECT]`).
2. Thi công chuẩn 4 bước `@superpowers`:
   - Spawn **Worker Subagent** dựng hoàn chỉnh bài thi Wave 4 SSL G-Bus: tầng đệm op-amp + vòng sidechain VCA, đo attack `0.1 ms` với cửa sổ `>= 80–100 ms`, dựng `targets.tsv` thật + `SC_LINK`, chạy đủ `audit-diff`, `audit-4b`, `gmk.py check --release`, `gmk.py freeze` ra `rc=0`.
   - CẤM tuyệt đối các tool bị cấm (`pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `aliasingMeasurement`), `0` binary cấm, `0` `pytest`, không chạm `gmk-gears` hay `.github/workflows/*`.
   - Spawn **Fresh-Context Refuting Verifier** độc lập (blind diff + chạy lại lệnh thật) để xuất phán quyết `[AUDIT-GO wave=W4 sha=<SHA>]`.
3. Chốt sổ:
   - Đẩy nhánh sạch (<= 60 KB/lượt `push_files`), kiểm `git diff --stat` = `0 B`, mở PR vào `feat/v1-kit-and-vstripx`, đăng `[AUDIT-GO wave=W4]` lên Issue #62 và báo ngắn gọn tiếng Việt.
```

## 3. Builder Chat Arsenal & Debt — Khôi Phục Research 23–28/12 (`T6` hoặc `T7`)
```text
@superpowers @adversarial-auditor @GitHub MCP Server
Bạn là **Builder Chat Kit/Arsenal** phụ trách **Task T6** (hoặc **T7**, chọn 1 task chưa có PR mở trong `ops/LEDGER.md`) trên `guccigascon-afk/VSTRIPX_FINAL_ALL` (nhánh dev: `feat/v1-kit-and-vstripx`, Issue #62).

1. Pre-flight bắt buộc:
   - Đọc `ops/PLAN.md`, `ops/LEDGER.md`, `ops/BUILDER_SOP.md` và Issue #62.
   - Xác nhận không có PR Gemini nào khác đang mở chạm `gearmodkit/kit/MANIFEST` (trừ khi post-merge Action đã bật).
   - Tạo `git worktree` riêng từ HEAD mới nhất của `feat/v1-kit-and-vstripx`.
2. Thi công chuẩn 4 bước `@superpowers`:
   - Tuân thủ danh sách cấm vĩnh viễn (`NEXT_AGENT_PROMPT.md:27-29`: cấm `pedalboard`, `Eigen`, `lmfit`, `optuna`, `auraloss`, `visqol`, `Browserbase MCP`, `aliasingMeasurement`).
   - Spawn **Worker Subagent** làm theo TDD (RED -> GREEN -> REFACTOR), chỉ dùng stdlib `unittest` (`0` `pytest`), cập nhật `gmk.py manifest --update` nếu đụng `kit/`.
   - Coordinator chạy full `unittest` + `test_selftest_contract.py` + `gmk.py manifest --check` (`rc=0`).
   - Spawn **Fresh-Context Refuting Verifier** độc lập để kiểm đột biến/biên và chốt `[AUDIT-GO]`.
3. Chốt sổ:
   - Đẩy nhánh sạch (<= 60 KB/lượt `push_files`), xác minh `0 B` diff, mở PR vào `feat/v1-kit-and-vstripx`, cập nhật Issue #62 và báo ngắn gọn tiếng Việt.
```
