# GMK Live Ledger & Postmortem Lessons

**Cập nhật:** 2026-12-28 19:52 NZDT  
**HEAD `feat/v1-kit-and-vstripx`:** `9c8745a3` (18 PR đã merge ngày 28/12)  
**Kiến trúc vận hành đã xác minh:** Tách vai cứng **Board2b (Thanh tra + Merge Gatekeeper `:00`/`:30`)** vs **Factory (Xưởng thi công T6/T7 `:15` + Same-Turn `+12m` `one_off` Relay)** vs **Claude (Core Runtime / Workflows)**. 0 đụng hàng, 4 PR liên tiếp (`#86`, `#83`, `#92`, `#84`) merge sạch trong ~2 giờ.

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
| #88 | `docs/ops-system-of-record` | Merged `d201dbf9` | 6 file `ops/` System of Record + Forensic Audit |
| #89 | `fix/heavy-tests` | Merged `80cc5e2c` | Repair two files that CI skips |
| #87 | `fix/scan-point-proof` | Merged `45d5e7a9` | No decimal point seen is not no decimal point |
| #90 | `ops/LEDGER.md` & `ops/PLAN.md` sync | Merged `1afe099c` | Đồng bộ sổ vận hành |
| #86 | `feat/gate-cpu-and-all-bo-qua-v2` | Merged `3b04ac52` | Fix `S4_dsp_product.md` `<= 2048 B` (`1959 B`), 3/3 CI GREEN |
| #83 | `feat/op-solve` | Merged `b96ffe4a` | 3/3 CI GREEN + `clean` |
| #92 | `fix/t7a-vdl-files-sha256` (Factory Vòng 1 — T7a-1) | Merged `80c80c16` | 3/3 CI GREEN + Fresh Verifier `[AUDIT-GO]` |
| #84 | `feat/os-per-config` (Claude) | Merged `9c8745a3` | Per-config OS (`1176LN` R4/R20/OFF `2x` `12.9–32.9%`), 3/3 CI GREEN |

## 2. Bảng trạng thái sống các PR đang mở & Task T1–T8
| Task | PR / Nhánh | Head SHA | CI thực tế | Mergeable | Owner | Verdict / Bước kế |
|---|---|---|---|---|---|---|
| **T3 (Runtime)** | **PR #91** (`feat/block-solver`) | `f360db39` | **3/3 CI GREEN** (`hph`, Win, `selftest`) | `dirty` (lệch `MANIFEST` sau `#84`) | Claude | Rebase `MANIFEST` lên `9c8745a3` -> Board2b squash-merge ngay (SSL 15 kHz CPU `80.7% -> 40.0%`). |
| **T3 (Infra — `[PRIORITY-1]`)** | Post-merge `MANIFEST` GitHub Action | Chưa mở | — | — | Claude | Yêu cầu triển khai ngay sau PR `#91` để dứt điểm nút cổ chai tuần tự `kit/MANIFEST`. |
| **T7a-2** | `fix/t7a-resource-warning-unclosed-files` | `b8606a3c` (local `[AUDIT-GO]`) | Chờ push + CI | Đang thu hoạch | Factory | Factory đang chạy nhịp `:15` để rebase `MANIFEST`, đẩy PR và nối sang Nhánh B. |
| **T4 (Wave 2)** | **PR #71** (`wip/exam-1176`) | `53413bd5` | `[NO-GO wave=W2]` | `dirty` | Chờ sau `#91` | Probe độc lập chứng minh block-solver không giảm CPU 1176LN; dùng `#84` (`2x` cho R4/R20/OFF) + `os-pick --linearize` (`Q8`) hoặc thuật toán Newton mới cho `ALL (8x)`. |
| **T5 (Wave 4)** | `feat/wave4-ssl-gbus-r3` (thay PR #67) | `[SUBAGENT-TIMEOUT]` | — | Dọn zombie | Factory / Builder mới | Worker monolithic W4 im lặng `> 3h` đã chốt `[SUBAGENT-TIMEOUT]`. Tách sẵn thành **3 lát nguyên tử `<= 15 phút`** chạy sau khi PR `#91` merge: (1) `targets.tsv` + attack `0.1 ms` probe; (2) `SC_LINK` + `audit-diff`/`audit-4b`; (3) `check --release` + `freeze`. |
| **T6 / T7b** | Arsenal Catch-up & Kit Core (`Profile χ² CI`, `Hypothesis`, `CURVE_TYPES`) | Backlog | — | — | Factory | Kéo tuần tự theo `ops/PLAN.md` sau `T7a-2`. |
| **Parked** | **PR #78** (`2bc9c6ef`), **PR #69** (`58bd3d66`), **PR #67** (`4a198da8`) | — | Parked / Reject | — | — | Giữ nguyên tham khảo, không raw-merge. |
| **Bảo vệ** | **PR #2** (`feat/v1-kit-and-vstripx` -> `main`) | `9c8745a3` | Cấm chạm | Protected | — | Tuyệt đối không merge/đóng. |

## 3. Bài học vận hành & Bẫy nền tảng đã xác minh (Cấm lặp lại)
1. **F1 — `send_message` tước quyền subagent:** Không bao giờ dùng `send_message` gọi chat khác để chạy subagent; mọi phản hồi kỹ thuật đi qua Issue `#62`.
2. **F2 — Subagent wakeup mất `@GitHub MCP Server`/shell:** Khắc phục tận gốc bằng **Luật Same-Turn `+12m` `one_off` Relay** (kẹp `one_off` `+12 phút` ngay trong lượt gọi subagent/mở PR để thu hoạch bằng full MCP+shell).
3. **F3 — Đụng hàng `MANIFEST` gây bão `dirty`:** Tối đa **1 PR Gemini chạm `kit/MANIFEST` mở cùng lúc**; tách file vận hành vào `ops/` (0 CI, merge ngay); dứt điểm tận gốc bằng **post-merge `MANIFEST` GitHub Action** (Claude `[PRIORITY-1]`).
4. **F4 — Trần kích thước & quyền MCP:** File `<= 60 KB`/lần `push_files`; file `> 290 KB` (`gmk_dk_runtime.h`) và `.github/workflows/*` (`403 workflow`) bàn giao Claude.
5. **F5 — Cron hàng giờ trôi 15–27 phút, `one_off` nổ chuẩn `< 10 giây`:** Cron `:00`/`:15`/`:30` chỉ là lưới an toàn; mọi mốc nối nhịp gấp dùng `one_off` (đã lọc trùng). Không gọi `update_time_based` lên lịch đang chạy ổn (gây reset timer).
6. **F6 — Chống mất trí nhớ sau compaction:** Mọi Task, SHA, Verdict ghi vào `ops/LEDGER.md` + Issue `#62` (`<!-- GMK_STATE_V1 -->`).
7. **F7 — Luật bằng chứng thô:** Mọi kết luận PASS/merged/diff phải kèm raw SHA, URL, `rc=0`, và `git diff --stat <local_sha> FETCH_HEAD` = `0 B`.
8. **F8 — Bẫy `push_files` lên nhánh PR đã xóa:** Luôn gọi `create_branch(from_branch="feat/v1-kit-and-vstripx")` trước khi push file mới.
9. **F9 — Luật Atomic Subagent Timebox (`<= 15 phút` / `[SUBAGENT-TIMEOUT]`):** Cấm thả worker monolithic chạy nhiều giờ (như `Builder W4` treo `> 3h`). Mỗi subagent chỉ chạy 1 bước nguyên tử `<= 15 phút`; im lặng `> 45 phút` mặc định đánh `[SUBAGENT-TIMEOUT]` và cắt lát chạy lại.
