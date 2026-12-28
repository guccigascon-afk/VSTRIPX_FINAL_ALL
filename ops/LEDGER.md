# GMK Live Ledger & Postmortem Lessons

**Cập nhật:** 2026-12-28 17:10 NZDT  
**HEAD `feat/v1-kit-and-vstripx`:** `45d5e7a` (13 PR đã merge ngày 28/12)  
**Skill đã vá hôm nay:** `user:gmk-autopilot` nâng lên **v2.2** (vá bug `hooks/hooks/` và `--target` -> `--root`; 14/14 self-test `rc=0`).  
**Control Tower cron (`Điều phối GMK Control Tower`):** Đã nâng cấp lên vòng lặp 4-tier Fill-the-Void tổng quát (0 hardcode số PR; PR thuần `ops/*.md` có `check_runs = 0` không phải chờ CI ảo).

## 1. PR đã xả xong hôm nay (28/12)
| PR | Nhánh | Merged SHA / Trạng thái | Ghi chú |
|---|---|---|---|
| #73 | `fix/ci-audit4b-level` | Merged `26931edd` | `ci.yml` `--levels "0"` |
| #72 | `fix/kit-hardening-no-workflow-v2` | Merged `d6d80e27` | Đã đóng PR #68 cũ |
| #74 | `fix/dk-node-solve` | Merged `5b7fbd9e` | Solver `-139 dB` |
| #75 | `fix/bridge-mode-after-knob` | Merged `4ec83044` | Fix spike `6.3x` |
| #77 | `feat/daw-torture-gate` | Merged `16e82894` | DAW torture gate |
| #81 | `fix/vdl-default-program-name-rebased` | Merged `d91f53f1` | Đã đóng PR #80 cũ (`"Default"`) |
| #82 | fix GR meter stale `11.7 dB` | Merged `8bf28d4d` | `restGainDirty_ = true` |
| #76 | `fix/gate-evidence-origin` | Merged `7f94f6ec` | `#131/#136/#70` |
| #79 | `feat/scan-curve-fit` | Merged `d0fade79` | `scan_curve.py` + `fit_curve.py` |
| #85 | `fix/arsenal-sync-and-bans-v2` | Merged `4414274` | Bundle B: `tools.tsv`/`TOOLS.md` + danh sách cấm |
| #88 | `docs/ops-system-of-record` | Merged `d201dbf` | 6 file `ops/` System of Record + Forensic Audit |
| #89 | Tests repair | Merged `80cc5e2` | Repair two files that CI skips |
| #87 | Scan reader fix | Merged `45d5e7a` | No decimal point seen is not no decimal point (rest of #79) |

## 2. Bảng trạng thái sống các PR đang mở & Task T1–T8
| Task | PR / Nhánh | Head SHA | CI thực tế | Mergeable | Owner | Verdict / Bước kế |
|---|---|---|---|---|---|---|
| **T1a** | **PR #85** (`fix/arsenal-sync-and-bans-v2`) | `4414274` | **3/3 CI GREEN** | **MERGED** | — | Đã merge vào `feat/v1-kit-and-vstripx` |
| **T1b** | **PR #86** (`feat/gate-cpu-and-all-bo-qua-v2`) | `7a51773f` | Windows PASS, Linux `hph` PASS, **`selftest` FAIL Step 11** (`job/161451478863`) | `unstable` | Control Tower / Builder | **Root cause đã xác minh (`rc=1`):** `WP3 S4_dsp_product.md (<=2KB, 5 sections): FAIL sz=2187` (vượt `139 B` so với trần `<= 2048 B`). Cắt gọn `gearmodkit/kit/stages/S4_dsp_product.md` <= `2048 B` + `gmk.py manifest --update` |
| **T2a** | **PR #83** (`feat/op-solve`) | `68a77d42` | **3/3 CI GREEN** | `dirty` (lệch `MANIFEST`) | Claude / Rebase | Rebase sau T1b -> merge |
| **T2b** | **PR #84** (`feat/os-per-config`, 1176LN CPU `51% -> 20%`) | `47387f1c` | **3/3 CI GREEN** | `dirty` (lệch `MANIFEST`) | Claude / Rebase | Rebase sau T1b -> merge |
| **T3** | **PR #78** (`feat/p21b-cpu-flat`) + **PR #69** (`rd/deep-solver-soul-fuzz`) | `2bc9c6ef` / `58bd3d66` | `#78`: 2/3 GREEN, `selftest` FAIL (kẹt `gmk_dk_runtime.h` 294 KB); `#69`: 3/3 GREEN | PARKED / Cấm raw-merge | Claude | Gộp C++ P1–P3 + `#69` 2A/2B/2D + post-merge `MANIFEST` Action |
| **T4** | **PR #71** (`wip/exam-1176`, Wave 2) | `53413bd5` | **3/3 CI GREEN** | `dirty` | **Builder W2** | Đang chạy Fresh Refuting Verifier + sửa CPU 6 nấc + `freeze` -> `[AUDIT-GO wave=W2]` |
| **T5** | **PR #67** (`wip/exam-ssl-gbus`, Wave 4) | `4a198da8` | `[AUDIT-REJECT]` | Thay mới | **Builder W4** | Đang dựng `SSL_GBUS_R3.net` (`feat/wave4-ssl-gbus-r3`) từ `#8131596723` -> `[AUDIT-GO wave=W4]` |
| **T6** | Arsenal S0/S2/S5 catch-up | Chưa mở | — | — | **Builder Arsenal** | Chờ mở Builder Chat sau T1b |
| **T7** | Kit Core (`χ²`, `Hypothesis`, `CURVE_TYPES`, `FILES_SHA256.json`, Forensic Audit debt) | Chưa mở | — | — | **Builder Core** | Chờ mở Builder Chat sau T2 |
| **Bảo vệ** | **PR #2** (`feat/v1-kit-and-vstripx` -> `main`) | `45d5e7a` | Cấm chạm | Protected | — | Tuyệt đối không merge/đóng |

## 3. Bài học vận hành & Bẫy nền tảng đã xác minh hôm nay (Cấm lặp lại)
1. **F1 — `send_message` tước quyền subagent:** Không bao giờ dùng `send_message` gọi chat khác để chạy subagent; mỗi chat tự chạy hoặc tự đặt lịch trong chính phiên của nó.
2. **F2 — Subagent wakeup mất `@GitHub MCP Server`:** Sau khi subagent xong, nếu cần đẩy GitHub mà mất MCP, nối 1 `one_off` `+2 phút` (hoặc nhờ user tag `@GitHub MCP Server`).
3. **F3 — Đụng hàng `MANIFEST` gây bão `dirty`:** Tối đa **1 PR chạm `kit/MANIFEST` mở cùng lúc**; tách các file vận hành vào `ops/` (không nằm trong `MANIFEST`) để 0 bao giờ conflict. PR thuần `ops/*.md` có `check_runs = 0` (`ci.yml` không chạy trên `ops/`), không chờ CI ảo.
4. **F4 — Trần kích thước & quyền MCP:** File `> 290 KB` (`gmk_dk_runtime.h` = 294.7 KB) không đẩy qua MCP `push_files` (chia nhỏ <= 60 KB/lần đẩy cho file thường; file >290 KB bàn giao Claude hoặc Actions auto-bundle); `.github/workflows/*` luôn bị `403 workflow` trên MCP.
5. **F5 — Lịch cron hàng giờ hay trượt nhịp, `one_off` nổ chuẩn:** Cron `:00/:15/:45` đã trượt nhịp đồng loạt lúc 11:45–12:15 và 15:00 NZDT. Không mở nhiều cron song song; chỉ giữ 1 Control Tower (`Quản Lý 2`), còn việc nặng chạy trực tiếp qua Builder Chat + subagent song song.
6. **F6 — Chống mất trí nhớ sau compaction:** Không bao giờ lưu plan/trạng thái chỉ trong lịch sử chat. Mọi Task, SHA, Verdict phải cập nhật vào `ops/LEDGER.md` + Issue `#62` (`<!-- GMK_STATE_V1 -->`).
7. **F7 — Luật bằng chứng thô:** Mọi kết luận PASS/merged/diff phải trích raw SHA, URL, hoặc `rc=0` của chính lượt chạy đó; luôn chạy `git diff --stat <local_sha> FETCH_HEAD` xác nhận `0 B` sau khi push MCP (đã bắt sống 1 ký tự lệch `MANIFEST` trên PR `#86` nhờ luật này).
8. **F8 — Bẫy `push_files` lên nhánh PR đã merge & xóa:** Nếu nhánh PR đã bị xóa sau khi merge (ví dụ `docs/ops-system-of-record` sau `#88`), `push_files` sẽ tự tạo lại nhánh mới từ nhánh mặc định `main` (`d6085a1`, lệch gốc với `feat/v1-kit-and-vstripx`, ví dụ commit rác `09a7e969`). Luôn gọi `create_branch(from_branch="feat/v1-kit-and-vstripx")` trước khi push file mới.
