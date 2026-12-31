# GMK Operational Fallback Runbook & Zero-Trust Check (V Doan Company)

**Mục đích:** Sổ tay dự phòng chuẩn hóa cho mọi phiên điều hành (`VDoan GMK Board2b`, Control Tower, Factory Swarm) và người dùng — không để bất kỳ sự cố nền tảng hay CI nào làm treo tiến độ. **(Chế độ 100% NO-CLAUDE.)**

## 1. Kiến trúc 3 tầng sổ (Không bỏ sổ cũ)
1. **`gearmodkit/docs/*` + `gearmodkit/kit/*` (Giữ nguyên 100%):** Luật kỹ thuật, danh sách cấm (`NEXT_AGENT_PROMPT.md:15-18`), kho công cụ (`tools.tsv`, `TOOLS.md`, `MANIFEST`) dùng chung cho mọi agent trong công xưởng.
2. **`ops/*` (System of Record điều hành nhiều chat):** `PLAN.md`, `LEDGER.md`, `BUILDER_SOP.md`, `BUILDER_PROMPTS.md`, `FORENSIC_AUDIT_2026_12_28.md`, `FALLBACK_RUNBOOK.md` — tách ngoài `kit/MANIFEST` để không bao giờ gây conflict PR code.
3. **GitHub Issue #226 (`<!-- GMK_STATE_V1 -->`, prev: `#62` CLOSED):** Bộ đàm đồng bộ trạng thái sống giữa Board 4a, Factory-1/2 và Support-AG.

## 2. Vòng lặp Fill-the-Void 4 tầng (Tổng quát, không hardcode số PR cũ)
1. **Tầng 1 — Thông luồng ngay:** Vá TDD mọi PR đỏ CI (đọc nguyên văn log job lỗi); squash-merge ngay mọi PR đạt 3/3 CI GREEN + `clean` + `[AUDIT-GO]` (Tier 2/3).
2. **Tầng 2 — Bẻ lỗi xanh ảo:** Bất kỳ PR Tier 2/3 nào xanh CI nhưng chưa có Fresh-Context Refuting Verifier cho đúng HEAD SHA -> ép chạy phản biện độc lập trước khi merge.
3. **Tầng 3 — Rút việc từ `ops/PLAN.md` (`T1`–`T8`):** Rút song song 2–3 lát cắt độc lập có `locked_paths` rời nhau chưa có owner (Harvest -> Nợ/Drift -> Core -> Arsenal), chạy đủ 4 bước `ops/BUILDER_SOP.md`.
4. **Tầng 4 — Continuous Hardening (khi bị chặn ngoài):** Chạy việc tạo bằng chứng thật không conflict (stdlib `unittest` trên `kit/tools/*.py`, test sống 3–5 công cụ `UNTRIED` trong `tools.tsv` kèm `rc=0`, rà `ResourceWarning`/dead code) rồi ghi log thô lên Issue #226.

## 3. Ma trận 6 sự cố thực tế & Fallback

| Tình huống | Dấu hiệu | Fallback bắt buộc |
|---|---|---|
| **1. Chat/Builder treo >15 phút** | Không có commit/comment mới trên Issue #226 | Đánh thức chính chat đó kiểm tra tiến độ subagent + lệnh cuối + `rc`; không mở thêm chat trùng task. |
| **2. Subagent xong nhưng mất GitHub MCP (F2)** | Wakeup không thấy công cụ đẩy GitHub | Tự nối `one_off` `+2 phút` `[MCP_SYNC]` (nếu có quyền lịch) hoặc yêu cầu 1 tin gắn `@GitHub MCP Server` trong chính chat đó. |
| **3. CI đỏ hoặc CI xanh chưa kiểm toán** | Check-run `failure` hoặc thiếu `[AUDIT-GO]` | Đọc raw log job lỗi -> Worker TDD -> Fresh Refuting Verifier -> đẩy vá + xác minh `0 B` diff. |
| **4. File `>100 KB`, `gmk_dk_runtime.h` (`305.9 KB`), hoặc `403 workflow`** | Lỗi MCP payload limit / thiếu scope `workflow` | **Cấm viện cớ / cấm chờ Claude:** (a) `gmk_dk_runtime.h` chỉ sửa `dk_rt/*.h` (`< 98 KB`) để `.github/workflows/manifest.yml` tự build lại; (b) file `> 100 KB` tách/rotate nhỏ hơn `80 KB` hoặc upload qua GitHub Web UI / Stagehand `setInputFiles` (25 MiB); (c) workflow sửa trực tiếp trên GitHub Web UI. |
| **5. Cron `[STALLED]` hoặc `[NEEDS-HUMAN]`** | Issue #226 có tag `[STALLED]` (`stall_count_internal >= 2`) hoặc `[NEEDS-HUMAN]` (`blocked_external_ticks >= 6`) | Đọc đúng 1 dòng nguyên nhân thô, xử lý điểm kẹt ngoài, reset bộ đếm trên Issue #226 và nối lại nhịp. |
| **6. Fix-loop `[NO-GO]` quá 3 vòng** | Verifier bác cùng 1 lỗi quá 3 lần | Dừng vá mù; tổng hợp nguyên nhân gốc về Board chính để đổi hướng kiến trúc hoặc xin chốt trade-off. |

## 4. Chuẩn kiểm duyệt 3 dòng (Zero-Trust)
Mọi báo cáo hoàn thành BẮT BUỘC đủ 3 yếu tố (thiếu 1 -> bác ngay):
1. **Raw SHA + Link PR / Comment Issue #226.**
2. **Lệnh chạy thật + `rc=0` + chỉ số đo gốc** (`manifest check: PASS`, `unittest`, `freeze`, CPU thực).
3. **SHA-256 / `git diff --stat` = `0 B` sau khi push MCP** và **`[AUDIT-GO ...]` từ Fresh-Context Refuting Verifier** (cho Tier 2/3).

## 5. Bài học vận hành & Bẫy nền tảng đã xác minh (Cấm lặp lại)
1. **F1 — `send_message` tước quyền subagent:** Không bao giờ dùng `send_message` gọi chat khác để chạy subagent; mỗi chat tự chạy hoặc tự đặt lịch trong chính phiên của nó.
2. **F2 — Subagent wakeup mất `@GitHub MCP Server`:** Sau khi subagent xong, nếu cần đẩy GitHub mà mất MCP, nối 1 `one_off` `+2 phút` (hoặc nhờ user tag `@GitHub MCP Server`).
3. **F3 — Đụng hàng `MANIFEST` gây bão `dirty`:** Đã có `.github/workflows/manifest.yml` tự tái sinh `MANIFEST` + `gmk_dk_runtime.h` sau merge (PR `#100`); giữ các file vận hành trong `ops/` (ngoài `kit/MANIFEST`) để 0 bao giờ conflict.
4. **F4 — Trần kích thước & quyền MCP:** File `> 290 KB` (`gmk_dk_runtime.h` = 305.9 KB) không đẩy qua MCP `push_files` (chỉ sửa `dk_rt/*.h` để `.github/workflows/manifest.yml` auto-bundle; file `> 100 KB` tách `< 80 KB`, Antigravity local `git push`, hoặc GitHub Web UI / Stagehand); `.github/workflows/*` luôn bị `403 workflow` trên MCP.
5. **F5 — Lịch cron hàng giờ hay trượt nhịp, `one_off` nổ chuẩn:** Cron `:00/:15/:45` đã trượt nhịp đồng loạt lúc 11:45–12:15 và 15:00 NZDT. Không mở nhiều cron song song; chỉ giữ 1 Control Tower (`Quản Lý 2`), còn việc nặng chạy trực tiếp qua Builder Chat + subagent song song.
6. **F6 — Chống mất trí nhớ sau compaction:** Không bao giờ lưu plan/trạng thái chỉ trong lịch sử chat. Mọi Task, SHA, Verdict phải cập nhật vào `ops/LEDGER.md` + Issue `#226` (`<!-- GMK_STATE_V1 -->`).
7. **F7 — Luật bằng chứng thô:** Mọi kết luận PASS/merged/diff phải trích raw SHA, URL, hoặc `rc=0` của chính lượt chạy đó; luôn chạy `git diff --stat <local_sha> FETCH_HEAD` xác nhận `0 B` sau khi push MCP (đã bắt sống 1 ký tự lệch `MANIFEST` trên PR `#86` nhờ luật này).
