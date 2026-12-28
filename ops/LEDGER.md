# GMK Live Ledger & Postmortem Lessons

**Cập nhật:** 2026-12-28 15:50 NZDT  
**HEAD `feat/v1-kit-and-vstripx`:** `d0fade79494fa3ec9fe6ff56df41fea6dadbd2d7`  
**Skill đã vá hôm nay:** `user:gmk-autopilot` nâng lên **v2.2** (vá bug `hooks/hooks/` và `--target` -> `--root`; 14/14 self-test `rc=0`).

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

## 2. Bảng trạng thái sống các PR đang mở & Task T1–T8
| Task | PR / Nhánh | Head SHA | CI thực tế (15:50 NZDT) | Mergeable | Owner | Verdict / Bước kế |
|---|---|---|---|---|---|---|
| **T1a** | **PR #85** (`fix/arsenal-sync-and-bans-v2`) | `a52eef64` | Windows PASS, Linux `hph` PASS, `selftest` `in_progress` (`job/161448407446`) | `unstable` (đợi `selftest`) | Control Tower | 0 B diff vs `330c85db`; merge ngay khi 3/3 GREEN |
| **T1b** | **PR #86** (`feat/gate-cpu-and-all-bo-qua-v2`) | `7a51773f` | Windows PASS, Linux `hph` PASS, **`selftest` FAIL Step 11** (`job/161451478863`) | `unstable` (cần vá `selftest`) | Control Tower / Builder | Đọc log Step 11 `Run fast gmk.py selftest` và vá trên nhánh `#86` trước khi merge |
| **T2a** | **PR #83** (`feat/op-solve`) | `68a77d42` | **3/3 CI GREEN** | `dirty` (lệch `MANIFEST` sau `#79`) | Claude / Rebase | Rebase sau T1 -> merge |
| **T2b** | **PR #84** (`feat/os-per-config`, 1176LN CPU `51% -> 20%`) | `47387f1c` | **3/3 CI GREEN** | `dirty` (lệch `MANIFEST` sau `#79`) | Claude / Rebase | Rebase sau T1 -> merge |
| **T3** | **PR #78** (`feat/p21b-cpu-flat`) + **PR #69** (`rd/deep-solver-soul-fuzz`) | `2bc9c6ef` / `58bd3d66` | `#78`: 2/3 GREEN, `selftest` FAIL (kẹt `gmk_dk_runtime.h` 294 KB); `#69`: 3/3 GREEN | PARKED / Cấm raw-merge | Claude | Gộp C++ P1–P3 + `#69` 2A/2B/2D + post-merge `MANIFEST` Action |
| **T4** | **PR #71** (`wip/exam-1176`, Wave 2) | `53413bd5` | **3/3 CI GREEN** | `dirty` | **Builder W2** | Chờ Fresh Refuting Verifier + sửa CPU 6 nấc + `freeze` -> `[AUDIT-GO wave=W2]` |
| **T5** | **PR #67** (`wip/exam-ssl-gbus`, Wave 4) | `4a198da8` | `[AUDIT-REJECT]` | Thay mới | **Builder W4** | Dựng `SSL_GBUS_R3.net` từ `#8131596723` -> `[AUDIT-GO wave=W4]` |
| **T6** | Arsenal S0/S2/S5 catch-up | Chưa mở | — | — | **Builder Arsenal** | Chờ mở Builder Chat sau T1 |
| **T7** | Kit Core (`χ²`, `Hypothesis`, `CURVE_TYPES`, `FILES_SHA256.json`, Forensic Audit debt) | Chưa mở | — | — | **Builder Core** | Chờ mở Builder Chat sau T2 |
| **Bảo vệ** | **PR #2** (`feat/v1-kit-and-vstripx` -> `main`) | `d0fade79` | Cấm chạm | Protected | — | Tuyệt đối không merge/đóng |

## 3. Bài học vận hành & Bẫy nền tảng đã xác minh hôm nay (Cấm lặp lại)
1. **F1 — `send_message` tước quyền subagent:** Không bao giờ dùng `send_message` gọi chat khác để chạy subagent; mỗi chat tự chạy hoặc tự đặt lịch trong chính phiên của nó.
2. **F2 — Subagent wakeup mất `@GitHub MCP Server`:** Sau khi subagent xong, nếu cần đẩy GitHub mà mất MCP, nối 1 `one_off` `+2 phút` (hoặc nhờ user tag `@GitHub MCP Server`).
3. **F3 — Đụng hàng `MANIFEST` gây bão `dirty`:** Tối đa **1 PR chạm `kit/MANIFEST` mở cùng lúc**; tách các file vận hành vào `ops/` (không nằm trong `MANIFEST`) để 0 bao giờ conflict.
4. **F4 — Trần kích thước & quyền MCP:** File `> 290 KB` (`gmk_dk_runtime.h` = 294.7 KB) không đẩy qua MCP `push_files` (chia nhỏ <= 60 KB/lần đẩy cho file thường; file >290 KB bàn giao Claude hoặc Actions auto-bundle); `.github/workflows/*` luôn bị `403 workflow` trên MCP.
5. **F5 — Lịch cron hàng giờ hay trượt nhịp, `one_off` nổ chuẩn:** Cron `:00/:15/:45` đã trượt nhịp đồng loạt lúc 11:45–12:15 và 15:00 NZDT. Không mở nhiều cron song song; chỉ giữ 1 Control Tower (`Quản Lý 2`), còn việc nặng chạy trực tiếp qua Builder Chat + subagent song song.
6. **F6 — Chống mất trí nhớ sau compaction:** Không bao giờ lưu plan/trạng thái chỉ trong lịch sử chat. Mọi Task, SHA, Verdict phải cập nhật vào `ops/LEDGER.md` + Issue `#62` (`<!-- GMK_STATE_V1 -->`).
7. **F7 — Luật bằng chứng thô:** Mọi kết luận PASS/merged/diff phải trích raw SHA, URL, hoặc `rc=0` của chính lượt chạy đó; luôn chạy `git diff --stat <local_sha> FETCH_HEAD` xác nhận `0 B` sau khi push MCP (đã bắt sống 1 ký tự lệch `MANIFEST` trên PR `#86` nhờ luật này).
