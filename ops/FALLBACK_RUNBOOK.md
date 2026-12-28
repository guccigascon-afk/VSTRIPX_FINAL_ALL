# GMK Operational Fallback Runbook & Zero-Trust Check (V Doan Company)

**Mục đích:** Sổ tay dự phòng chuẩn hóa cho mọi phiên điều hành (`VDoan GMK Board2b`, Control Tower, Builders) và người dùng — không để bất kỳ sự cố nền tảng hay CI nào làm treo tiến độ.

## 1. Kiến trúc 3 tầng sổ (Không bỏ sổ cũ)
1. **`gearmodkit/docs/*` + `gearmodkit/kit/*` (Giữ nguyên 100%):** Luật kỹ thuật, danh sách cấm (`NEXT_AGENT_PROMPT.md:27-29`), kho công cụ (`tools.tsv`, `TOOLS.md`, `MANIFEST`) dùng chung cho cả Claude và Gemini.
2. **`ops/*` (System of Record điều hành nhiều chat):** `PLAN.md`, `LEDGER.md`, `BUILDER_SOP.md`, `BUILDER_PROMPTS.md`, `FORENSIC_AUDIT_2026_12_28.md`, `FALLBACK_RUNBOOK.md` — tách ngoài `kit/MANIFEST` để không bao giờ gây conflict PR code.
3. **GitHub Issue #62 (`<!-- GMK_STATE_V1 -->`):** Bộ đàm đồng bộ trạng thái sống giữa các chat và Claude.

## 2. Vòng lặp Fill-the-Void 4 tầng (Tổng quát, không hardcode số PR cũ)
1. **Tầng 1 — Thông luồng ngay:** Vá TDD mọi PR Gemini đỏ CI (đọc nguyên văn log job lỗi); squash-merge ngay mọi PR Gemini đạt 3/3 CI GREEN + `clean` + `[AUDIT-GO]` (Tier 2/3).
2. **Tầng 2 — Bẻ lỗi xanh ảo:** Bất kỳ PR Tier 2/3 nào xanh CI nhưng chưa có Fresh-Context Refuting Verifier cho đúng HEAD SHA -> ép chạy phản biện độc lập trước khi merge.
3. **Tầng 3 — Rút việc từ `ops/PLAN.md` (`T1`–`T8`):** Khi 0 PR Gemini chạm `kit/MANIFEST` đang mở -> lấy ngay 1 lát cắt nhỏ độc lập chưa có owner (Nợ/Drift -> Core -> Arsenal), chạy đủ 4 bước `ops/BUILDER_SOP.md`.
4. **Tầng 4 — Continuous Hardening (khi bị chặn ngoài):** Chạy việc tạo bằng chứng thật không conflict (`mutmut` trên `kit/tools/*.py`, test sống 3–5 công cụ `UNTRIED` trong `tools.tsv` kèm `rc=0`, rà `ResourceWarning`/dead code) rồi ghi log thô lên Issue #62.

## 3. Ma trận 6 sự cố thực tế & Fallback

| Tình huống | Dấu hiệu | Fallback bắt buộc |
|---|---|---|
| **1. Chat/Builder treo >15 phút** | Không có commit/comment mới trên Issue #62 | Đánh thức chính chat đó kiểm tra tiến độ subagent + lệnh cuối + `rc`; không mở thêm chat trùng task. |
| **2. Subagent xong nhưng mất GitHub MCP (F2)** | Wakeup không thấy công cụ đẩy GitHub | Tự nối `one_off` `+2 phút` `[MCP_SYNC]` (nếu có quyền lịch) hoặc yêu cầu 1 tin gắn `@GitHub MCP Server` trong chính chat đó. |
| **3. CI đỏ hoặc CI xanh chưa kiểm toán** | Check-run `failure` hoặc thiếu `[AUDIT-GO]` | Đọc raw log job lỗi -> Worker TDD -> Fresh Refuting Verifier -> đẩy vá + xác minh `0 B` diff. |
| **4. Kẹt `MANIFEST` `dirty`, file `>290 KB`, `403 workflow`** | Lỗi MCP giới hạn dung lượng/quyền hoặc 2 PR đụng `MANIFEST` | Cấm retry mù; bàn giao đúng 1 comment `[FROM:GEMINI][TO:CLAUDE]` trên Issue #62 kèm raw SHA/patch, chuyển sang Tầng 4. |
| **5. Cron `[STALLED]` hoặc `[NEEDS-HUMAN]`** | Issue #62 có tag `[STALLED]` (`stall_count_internal >= 2`) hoặc `[NEEDS-HUMAN]` (`blocked_external_ticks >= 6`) | Đọc đúng 1 dòng nguyên nhân thô, xử lý điểm kẹt ngoài, reset bộ đếm trên Issue #62 và nối lại nhịp. |
| **6. Fix-loop `[NO-GO]` quá 3 vòng** | Verifier bác cùng 1 lỗi quá 3 lần | Dừng vá mù; tổng hợp nguyên nhân gốc về Board chính để đổi hướng kiến trúc hoặc xin chốt trade-off. |

## 4. Chuẩn kiểm duyệt 3 dòng (Zero-Trust)
Mọi báo cáo hoàn thành BẮT BUỘC đủ 3 yếu tố (thiếu 1 -> bác ngay):
1. **Raw SHA + Link PR / Comment Issue #62.**
2. **Lệnh chạy thật + `rc=0` + chỉ số đo gốc** (`manifest check: PASS`, `unittest`, `freeze`, CPU thực).
3. **`git diff --stat` = `0 B` sau khi push MCP** và **`[AUDIT-GO ...]` từ Fresh-Context Refuting Verifier** (cho Tier 2/3).
