# Prompt khởi động & Bàn giao tổng cho Team Claude Dev — 23/12/2026

> **Nguồn chuẩn duy nhất (Single Source of Truth):** Bạn chỉ cần nhắc Claude đọc file này (`VSTRIPX_FINAL_ALL` nhánh `feat/v1-kit-and-vstripx`, đường dẫn `gearmodkit/docs/NEXT_AGENT_PROMPT.md`). Mọi số liệu trong file phải được chạy lệnh xác nhận lại trước khi tin; nếu lệch với repo, báo lệch theo output thật.

## 1. Trạng thái Repo (23/12/2026)
- **Kit (public):** `guccigascon-afk/VSTRIPX_FINAL_ALL`, nhánh làm việc `feat/v1-kit-and-vstripx` (HEAD `306dafec` sau PR #19). **KHÔNG đụng `main` (`d6085a12`).**
- **Gear (private):** `guccigascon-afk/gmk-gears`, nhánh `main` (`0b6aeeab` sau PR #9 4/4 CI xanh), PR #10 (nhánh `admin` → `main`) đồng bộ runtime `e9ad4ad8` + 5 báo cáo MP573. 8 nhánh cũ đã xóa sạch.
- **Runtime chuẩn:** `gmk_dk_runtime.h` SHA-256 `13e7168f4741` (P0 23/12; trước đó `e9ad4ad8b9b5`) (5/5 bản khớp byte: 1 bản kit + 4 bản vendored trên `gmk-gears`).

## 2. Đã xong & Đã kiểm chứng (KHÔNG làm lại)
- **PR #19 (`306dafec`):** `#ifndef GMK_DK_RUNTIME_H` + header `0.16.31`; `commitCh` chống NaN latch từng kênh trong `Model::processStereo()` (AVX2 `nv==0`/`nv>0` & SSE2/NEON); `check_sync.py:305` chặn smuggling `// gmk:off`; `validators.py:394,398` chặn CPU `0.0%`; xóa 13 dòng dead code `commands.py`; thêm `timeout=300` cho 6 `subprocess.run` trong `ospick.py`.
- **Đã PASS:** `116/116` `py_compile`, `bundle_runtime --check`, `manifest --check --verify-copies --min-copies 4`, `test_stereo_simd` (5/5 lớp linh kiện + ASan/UBSan `-Werror` trên `mp573_dk.h`), `test_release_verdict` (`K7/K8/S1`), `test_audit_fixes` (26/26 kèm F10), `selftest --fast`.
- **M-B CPU phẳng `≤ 1,10x`:** đã chứng minh bất khả thi bằng toán học với Newton thích nghi (sàn `~3,0–4,3x`). Đã giao `L3A_KMT` + `L2_SYM5`; không lặp lại hướng cũ.

## 3. Đọc bắt buộc trước khi làm (theo thứ tự)
1. `gearmodkit/docs/HANDOFF.md` (§0 — bảng ĐẠT/CHƯA ĐẠT và mục Bẫy).
2. `gearmodkit/STATE.md` (§0c và §0e).
3. `gearmodkit/kit/AGENTS.md` (luật làm gear, bảng ngưỡng tai).
4. `gmk-gears/HANDOFF.md` và `gmk-gears/parked/README.md`.
*(Bỏ qua bản cũ trùng tên `gmk-gears/docs/NEXT_AGENT_PROMPT.md` commit `cdcaa86`.)*

## 4. Luật không thương lượng (Thang)
- **Strict TDD:** viết test FAIL (RED) trước → sửa tối thiểu → PASS (GREEN) → verify. Không nới ngưỡng để qua.
- **ĐẠT = lệnh + `rc` trong cùng phiên.** Không tin lời agent trước nếu chưa chạy lại.
- **Nhánh & PR:** Kit chỉ PR vào `feat/v1-kit-and-vstripx`; `gmk-gears` qua PR vào `main`. Không force-push, không rewrite history. **Thang duyệt sẵn (23/12): push, mở PR và merge PR trong 2 repo này khi test/CI đạt, KHÔNG dừng lại hỏi.** Kit merge trước, gears ngay sau rồi chạy lại CI gears. CI kit `skipped` trên PR cùng repo, chạy thật sau merge: phải xem kết quả đó.
- **Không đóng băng** thứ chưa hết cỡ. **`ACCEPT` chỉ người ký** (`--approvals FILE` ngoài Project), agent không tự ký. MP573 S002–S004: Thang ĐÃ ACCEPT 23/12, không hỏi lại.
- **Không tạo file `.md` kế hoạch mới:** sửa tại chỗ `STATE.md`, `HANDOFF.md`, file này.
- Trả lời tiếng Việt, ngắn gọn, kết luận trước, không hỏi việc kỹ thuật nhỏ.

## 5. Thứ tự việc cần làm (từ đợt kiểm toán 3 nhóm 23/12)

### P0 — ĐÃ SỬA 23/12 (runtime `13e7168f4741`; số liệu + test: `STATE.md`, mục PHIÊN 23/12 P0)
Bảng OPTO/HYST, NaN latch ở `nv == 0` scalar và đường bảng, 3 lỗi `freeze.py`. Chạy lại: `test_dk_state_guard.py`, `test_freeze_accept_rc.py`, `test_d4_rt_pot_ydc.py`, `test_freeze.py`.

**Trạng thái 23/12:** kit PR #21 ĐÃ MERGE (`835bd84`). gears PR #11 (`chore/sync-runtime-13e7168f`): CI lần đầu đỏ chỉ ở bước so runtime vì kit chưa merge; chạy lại, xanh thì merge. Việc kế: P1 trên nhánh kit `fix/p1-audit`. P1 sửa runtime thì phải đồng bộ lại 4 bản gears + 5 báo cáo MP573 một lần ở cuối, không làm từng mục.
Bẫy đã gặp: sửa file trong kit phải `gmk.py manifest --update` trước khi chạy test gate; `gmk freeze` MP573 chạy quá 400 s; `audit-4b` MP573 đọc WAV tĩnh nên phải render lại mới kiểm được runtime mới.

### P1 — ĐÃ SỬA 23/12 (nhánh kit `fix/p1-audit`, runtime `2f9d2655c51f`; chi tiết: `STATE.md`, PHIÊN 23/12)
Còn lại của P1: đồng bộ runtime này sang 4 bản gears + 5 báo cáo MP573 (sau khi PR kit merge).

### P2 — Cửa ra Kit 1.0 & Hoàn thiện Gear thật (dùng tool, không làm chay)
1. Chạy `gmk.py selftest` **ĐẦY ĐỦ** (gồm 21 file `HEAVY_TESTS`) 1 lần qua `workflow_dispatch` trên HEAD mới trước khi tag 1.0.
   **ĐANG LÀM (23/12):** kit nhánh `feat/tube-grid-pentode-fit` (worktree `/home/user/kit-tube`): PENTODE nhận GG/XI/CG, WARN khi `ISG` làm lệch DC lưới, lệnh `fit_curve.py pentode`. Gears nhánh `feat/rude-tube-tube-cards`: dữ liệu + số đo ở cuối `DECISIONS.md`. Thứ tự: merge gears#11 → kit#22 → 2 task kit → đổi 3 thẻ đèn (GG/XI/CG, EF86 fit chung, 6AS6 chỉ Raytheon, E88CC Philips) → sinh lại DSP + bằng chứng rude_tube cùng lượt đồng bộ runtime.
   Repo `gmk-gears` đã PUBLIC từ 23/12: Actions không còn giới hạn phút.
2. **`rude_tube_proj_src`:** (số EF86 52,12 % dưới đây là bằng chứng cũ, số đúng 25,99 %) chạy `fit_curve.py` cho **EF86** (hiện `max 52,12%`) và **6AS6** (`63%`) từ CSV số hóa thay cho `--max-err 60`; trích vector cho **E88CC** (`spice/models.lib:258` đang đọc mắt 26 điểm); sinh lại `rudetube_dk.h` (RG) trên runtime mới hướng tới `0 FAIL`.
3. **`VDLTS500_0_1_6` (TS500):** xử lý Mid/Lo +12 dBu null (`−38,2`/`−37,1 dB`), pha 15 kHz, `K` biến áp placeholder, bỏ fit tay `--vfs-out 62.326` bằng số suy từ mạch.
4. **`mp573_gate`:** thay đo CPU `cpu_bench.cpp` lẻ bằng chuẩn S4 `os-pick --cpu-only --dsp dsp`.

### P3 — Chờ tín hiệu / Quyết định của Thang (không tự làm)
- **VS1** (pluginval Linux segfault ngắt quãng): chỉ sửa khi `gmk-gears/tools/run_crashcatch.sh` bắt được backtrace thật trên CI.
- 2 `ACCEPT` MP573 (S002–S004): XONG, Thang accept 23/12. `check --release` không cờ vẫn `rc=2` vì `--approvals` chỉ khớp dòng `ACCEPT <file> sha256=`, không khớp `ACCEPT_SRC`; dùng `--allow-accept` như CI. Đây là giới hạn tool, không phải việc chờ Thang.
- Rewrite lịch sử PDF cũ trên repo public `VSTRIPX_FINAL_ALL`: Thang chưa quyết; không tự làm, không hỏi lại mỗi lượt.
