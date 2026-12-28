# GMK Multi-Builder SOP (Kỷ Luật 4 Bước Chuẩn `@superpowers` + ROI Verification)

Mọi chat Builder mới mở ra đều tuân thủ đúng 4 bước này. **1 chat Builder = đúng 1 Task ID** trong `ops/PLAN.md`. Xong task, cập nhật sổ và đóng chat để không bị phình ngữ cảnh hay compact rơi rớt.

## Bước 1 — Pre-Flight & Khóa Phạm Vi (5 phút đầu)
1. Đọc đúng 3 nguồn sự thật ngoài lịch sử chat:
   - `ops/PLAN.md` (lấy đúng Task ID, `locked_paths`, danh sách cấm, tiêu chí Done).
   - `ops/LEDGER.md` (kiểm tra HEAD mới nhất và trạng thái PR đang mở).
   - Bình luận mới nhất trên **GitHub Issue #62** (kiểm tra có `[STOP]` hay không và tránh đụng nhánh Claude).
2. Kiểm tra điều kiện vào việc:
   - Nếu Task có chạm `gearmodkit/kit/MANIFEST`: xác nhận không có PR Gemini nào khác đang mở đụng `MANIFEST` (trừ khi post-merge Action đã bật).
   - Tạo `git worktree` riêng từ HEAD mới nhất của `feat/v1-kit-and-vstripx` (tuyệt đối không sửa trực tiếp trên `main` hay nhánh dùng chung).
   - Khởi tạo sổ tiến độ cục bộ `.superpowers/sdd/<task-id>/progress.md` ghi `BASE=<sha>` và phạm vi `locked_paths`.

## Bước 2 — Giao Việc Cho Worker Subagent (Implementer)
1. **Chat chính (Coordinator) KHÔNG tự sửa code dài** để giữ ngữ cảnh sạch cho kiểm soát và review.
2. Spawn 1 (hoặc nhiều nếu các miền hoàn toàn không đụng file nhau) `invoke_subagent` với brief ngắn gọn, tự đứng được 1 mình:
   - Chỉ gửi: Task ID, `locked_paths`, danh sách cấm (`NEXT_AGENT_PROMPT.md:27-29`), yêu cầu TDD (viết test fail RED -> sửa tối thiểu GREEN -> refactor), lệnh nghiệm thu bắt buộc, và đường dẫn file report `.superpowers/sdd/<task-id>/report.md`.
   - **Cấm** dán lịch sử chat dài vào brief của Worker.
   - Worker **cấm** tự spawn thêm subagent reviewer (việc review do Coordinator điều phối ở Bước 3–4).
3. **Luật Atomic Subagent Timebox (`<= 15 phút` / `[SUBAGENT-TIMEOUT]`):**
   - Mỗi subagent chỉ được giao **đúng 1 bước nguyên tử dưới 15 phút** (`probe` HOẶC `edit+test` HOẶC `refute`). **Cấm** gom toàn bộ một Wave (ví dụ dựng netlist + targets + audit + release + freeze) vào một worker duy nhất.
   - Bất kỳ subagent nào im lặng `> 45 phút` không trả kết quả/checkpoint mặc định bị đánh dấu **`[SUBAGENT-TIMEOUT]`** trong `ops/LEDGER.md`, cắt nhỏ thành các lát `<= 15 phút` và chạy lại (không ngồi chờ vô hạn).

## Bước 3 — Coordinator Kiểm (Spec + Diff Gate)
Khi Worker trả report + commit SHA, Coordinator tự chạy kiểm tra xác định (Tier 0):
1. `git diff --stat <BASE>..<HEAD>`: xác nhận 100% file sửa nằm trong `locked_paths`, **0** chạm `.github/workflows/*`, **0** binary cấm, **0** `pytest`.
2. Chạy tươi (fresh) toàn bộ test bắt buộc (`unittest`, `test_selftest_contract.py`, `gmk.py manifest --check`) và đọc thẳng `rc=0`.
3. Nếu còn thiếu/lỗi: gửi lại chính Worker đó vá theo vòng fix-loop (tối đa 3 vòng; quá 3 vòng dừng ngay, ghi nguyên nhân thô vào `ops/LEDGER.md` và Issue `#62` để đổi hướng, không retry mù).

## Bước 4 — Fresh-Context Refuting Verifier theo ROI & Chốt Sổ
Áp dụng kiểm toán đối kháng đúng mức ROI (không đốt token vô ích nhưng tuyệt đối không lọt lỗi ở việc quan trọng):
- **Tier 1 (Sửa doc, `ops/*`, `tools.tsv`, config nhẹ):** Chỉ cần Bước 3 (máy kiểm `rc=0` + Coordinator kiểm diff). Không cần spawn Refuting Verifier.
- **Tier 2 & Tier 3 (Code kit Python/C++, solver, DSP, Wave 2/3/4 exam, trước khi merge release):**
  - Bắt buộc spawn **1 subagent Fresh-Context Refuting Verifier độc lập** (ngữ cảnh trắng hoàn toàn, không đọc lập luận biện minh của Worker).
  - Giao cho Verifier: blind diff (`git diff <BASE>..<HEAD>`), tiêu chí Done trong `ops/PLAN.md`, và nhiệm vụ **tìm bằng chứng thực nghiệm để bẻ gãy (refute) khẳng định PASS của Worker** (chạy lại lệnh thật, kiểm đột biến / biên / `freeze`).
  - Chỉ được phép mở PR hoặc đóng Task khi Verifier trả **`[AUDIT-GO task=<ID> sha=<SHA>]`** kèm raw `rc=0`. Nếu `[NO-GO]`, quay về Worker vá và chạy lại Verifier.

## Quy Tắc Đẩy GitHub, Nối Nhịp & Cập Nhật Sổ Cái (100% Web-Only)
1. **Luật Same-Turn `+12m` `one_off` Relay (`[MCP_SYNC]`):** Ngay trong lượt gọi subagent nặng hoặc vừa mở PR chờ CI, Coordinator/Factory **bắt buộc kẹp 1 lịch `one_off` sau `+12 phút`** (đã lọc trùng qua `schedules:list`, tối đa 1 `one_off` đang hoạt động/phiên). Lịch `one_off` nổ chính xác `< 10 giây` và giữ đầy đủ quyền `@GitHub MCP Server` + shell cục bộ, xóa bỏ hoàn toàn độ trễ mất MCP khi subagent tỉnh dậy (F2) và độ trôi 15–27 phút của cron hàng giờ (F5). Cron hàng giờ chỉ giữ vai trò lưới an toàn.
2. Khi đẩy file qua `@GitHub MCP Server`: mỗi lần gọi `push_files` giữ **<= 60 KB** (file lớn chia tuần tự 1 file/lượt; file `> 290 KB` bàn giao Claude/Actions).
3. Ngay sau khi đẩy xong nhánh, bắt buộc chạy `git fetch origin <branch> && git diff --stat <local_sha> FETCH_HEAD` xác nhận **0 byte sai lệch** trước khi mở PR.
4. Sau khi mở PR: cập nhật 1 dòng vào `ops/LEDGER.md` (hoặc đăng comment `[FROM:GEMINI][TO:CLAUDE|HUMAN]` kèm raw SHA + link PR + Verdict lên Issue `#62`).
