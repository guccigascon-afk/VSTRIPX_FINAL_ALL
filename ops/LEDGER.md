# GMK Live Ledger & Postmortem Lessons

**Cập nhật:** 2026-12-28 23:51 NZDT  
**HEAD `feat/v1-kit-and-vstripx`:** `3a86eee79b24eeb85dffb76bdc58e4d45db45068` (27 PR đã merge ngày 28/12)  
**Kiến trúc vận hành đã xác minh:** Tách vai cứng **Board2b (Thanh tra + Merge Gatekeeper `:00`/`:30`)** vs **Factory (Xưởng thi công T6/T7 `:15` + Same-Turn `+12m` `one_off` Relay)** vs **Claude (Core Runtime / Workflows / W2)**. 0 đụng hàng, `manifest_slot: FREE`.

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
| #92 | `fix/t7a-vdl-files-sha256` (Factory — T7a-1) | Merged `80c80c16` | 3/3 CI GREEN + Fresh Verifier `[AUDIT-GO]` |
| #84 | `feat/os-per-config` (Claude) | Merged `9c8745a3` | Per-config OS (`1176LN` R4/R20/OFF `2x` `12.9–32.9%`), 3/3 CI GREEN |
| #94 | `docs/ops-root-cause-fixes` (Board2b) | Merged `e036c63b` | `BUILDER_SOP.md` (`+12m` `one_off` Relay + 15m Atomic Timebox) & `LEDGER.md` (`0` diff `MANIFEST`) |
| #93 | `fix/t7a-resource-warning-unclosed-files` (Factory — T7a-2) | Merged `0d03716b` | Đóng 17 `open()` trần trong `spice.py`/`dk_engine.py`/`audit.py`/`fit_curve.py`, 3/3 CI GREEN |
| #91 | `feat/block-solver` (Claude — T3 Runtime) | Merged `f1b80c22` | Block solver + AVX2 11/13–16 ports (SSL G-Bus 15 kHz CPU `80.7% -> 40.3%`, `-143 dB` null; 1176LN 4:1 2x `29.0% -> 29.6%`, `-173 dB` null), 3/3 CI GREEN |
| #95 | `feat/wave4-ssl-gbus-r3` (Builder W4 — T5) | Merged `fb52a5cc` | Wave 4 SSL 4000 G-Bus R3 rebuild (`28` file UTF-8, `[AUDIT-GO wave=W4]`, thay PR `#67`), 3/3 CI GREEN — còn follow-up `Makeup`/re-seal |
| #96 | `feat/rd-evidence` (Claude — T3 2B & 2D) | Merged `2b4e4922` | 6 file `gearmodkit/evidence/rd_deep_solver/` (`core_bounds`, `h3_two_terms`, `resample_chain`; `0` diff `MANIFEST`), 3/3 CI GREEN |
| #97 | `fix/t7a-core-runtime-unclosed-files` (Factory — T7a-3) | Merged `cd85a4c9` | Đóng 17 `open()` trần trong 8 module core `gmk/` (`test_no_unclosed_files.py` 13/13 OK), F7 `0 B`, Fresh Verifier `[AUDIT-GO]`, 3/3 CI GREEN |
| #98 | `feat/kit-ux-knobs` (Claude — `#176`) | Merged `3a86eee7` | `dk bridge` knob report + `os-pick` runtime estimator (`test_knob_report.py` 17 tests, `test_ospick_estimate.py` 3 tests), 3/3 CI GREEN; bắt sống lỗi `Makeup` `0.1 dB` / `Threshold @ 0 = -86.9 dB` trên SSL R3 |

## 2. Bảng trạng thái sống các PR đang mở & Task T1–T8
| Task | PR / Nhánh | Head SHA | CI thực tế | Mergeable | Owner | Verdict / Bước kế |
|---|---|---|---|---|---|---|
| **T1** | **PR #85** & **PR #86** | `4414274` / `3b04ac52` | **3/3 CI GREEN** | **DONE** | — | Hoàn tất 100% (Bundle A + B merged) |
| **T2** | **PR #83** & **PR #84** | `b96ffe4a` / `9c8745a3` | **3/3 CI GREEN** | **DONE** | — | Hoàn tất 100% (`op --solve` + `os-per-config` merged) |
| **T3** | **PR #91** (`f1b80c22`) & **PR #96** (`2b4e4922`) **MERGED**; còn post-merge `MANIFEST` Action | `3a86eee7` | **3/3 CI GREEN** | ~85% DONE | Claude | Còn `[PRIORITY-1]` post-merge `MANIFEST` GitHub Action (`.github/workflows/*`) + đóng PR `#78` & `#69` (và `#67`) |
| **T4 (Wave 2)** | **PR #71** (`wip/exam-1176`) | `e5ac98de` | **3/3 CI GREEN** (`run 52271953327`) | ACTIVE WIP (Cấm merge) | Claude W2 | Đã merge `#84` + `#91` (ALL @ 8x, 5 mode khác @ 2x), nhưng DSP evidence đang stale (`check --release FAIL (11)`). Chờ commit dựng lại evidence + `gmk.py freeze` + `[AUDIT-GO wave=W2]` |
| **T5 (Wave 4)** | **PR #95** (`feat/wave4-ssl-gbus-r3`) **MERGED** (`fb52a5cc`) | `fb52a5cc` | **3/3 CI GREEN** | MERGED + 2 Follow-up | Factory / Claude | **Chặn `T8` tới khi xong 2 điểm:** (1) Sửa netlist SSL R3: `Makeup` chỉ đổi `0.1 dB` toàn hành trình (BOM `0..+20 dB`) và `Threshold @ 0 = -86.9 dB` (phát hiện bởi `#98`); (2) Re-seal evidence + `gmk.py freeze` trên runtime `#91` (`f1b80c22`) |
| **T6** | Arsenal S0–S5 Catch-up & `refs/soundskulptor` | Backlog | — | — | Factory | Quét các nhóm tool `UNTRIED`, xử lý `refs/soundskulptor` (`89 TODO + 28 SKIMMED`), kiểm `LICENSE` gốc 6 repo |
| **T7** | `T7a-1` (`#92`), `T7a-2` (`#93`), `T7a-3` (`#97`) **DONE**; còn `T7a`/`T7b`/`T7c` | `3a86eee7` | — | IN PROGRESS | Factory / Carbon | Còn: `T7a` bugs (`sources fetch patent`, numeric `MODEL GAP`, `AGENT_ERRORS` gates, `EF86_curves.csv`, `6AS6` chân 7, Schur 32–64); `T7b` core (`Profile χ² CI`, `Hypothesis`, `CURVE_TYPES`, Vari-Mu remote-cutoff, Chan, MOSFET `dk` + 4 bài R&D Carbon cloud); `T7c` đồng bộ docs/skill (`USER_PROMPTS.md`, `NEXT_AGENT_PROMPT.md`, `VERSION`, `user:gear-mod-kit`) |
| **T8** | Mở băng `gmk-gears` (`75a4f62`) & CPU M-B | Locked | — | LOCKED | Toàn đội | Chỉ mở sau khi `T4` (`#71`) + `T5` follow-up (`Makeup`/re-seal) đều đạt `[AUDIT-GO]` |
| **Parked** | **PR #78** (`2bc9c6ef`), **PR #69** (`58bd3d66`), **PR #67** (`4a198da8`) | — | Parked / Reject | — | — | `#67` đã bị thay bởi `#95`; giữ `#78`/`#69` tham khảo tới khi Claude đóng sau T3, tuyệt đối không raw-merge |
| **Bảo vệ** | **PR #2** (`feat/v1-kit-and-vstripx` -> `main`) | `3a86eee7` | Cấm chạm | Protected | — | Tuyệt đối không merge/đóng |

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
