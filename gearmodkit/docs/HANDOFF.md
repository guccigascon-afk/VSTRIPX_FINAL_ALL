# HANDOFF — Gear Mod Kit 0.16.31 (bảo trì kit + bàn giao giữa agent)

> 21/12: `VDLTS500_0_1_6/`, `mp573_gate/` và `vstripx_src/` (và các project gear khác) đã chuyển sang repo private `guccigascon-afk/gmk-gears`; repo kit hiện chứa **0 gear thật** (test kit dùng fixture tổng hợp `fixtures/handwritten_ref/`). Đường dẫn gear dưới đây trỏ vào `gmk-gears`, không còn trong repo kit.

> Luật làm gear ở `kit/AGENTS.md`; **đích, hiện trạng và kế hoạch DUY NHẤT ở `docs/NEXT_AGENT_PROMPT.md`** (`STATE.md` và §0 dưới đây chỉ là lịch sử). File này nói cách bảo trì/phát hành kit, và §0 là bàn giao trực tiếp cho team Claude dev (mọi số phải chạy lại trước khi tin). Bản cũ: `docs/archive/HANDOFF_until_20261217.md`.

## 0. BÀN GIAO 23/12 cho team Claude dev (sau PR #19 kit `306dafec` & PR #9/#10 `gmk-gears`)
**Kết luận một câu:** kit đã khóa các lỗ hổng chính ở PR #19 (runtime `gmk_dk_runtime.h` SHA-256 `e9ad4ad8`, stereo NaN guard, `check_sync gmk:off`, CPU `0.0%`, xóa dead code, timeout `ospick`), nhưng **CHƯA GO-1.0 / CHƯA FREEZE**: 1 Critical + 3 High (P0) đã sửa 23/12 trên runtime `13e7168f` (xem `STATE.md`), còn P1 ở `docs/NEXT_AGENT_PROMPT.md`, `selftest` đầy đủ chưa chạy trên HEAD, TS500 chưa hết cỡ, MP573 `rc=2 ACCEPT_PENDING`, `rude_tube_proj_src` `rc=1` (**6 FAIL**), CPU phẳng (M-B) bất khả thi với Newton thích nghi (sàn `~3,0–4,3x`).

- **Repo kit (public):** `guccigascon-afk/VSTRIPX_FINAL_ALL`, nhánh `feat/v1-kit-and-vstripx` (`306dafec`, sau PR #19; `main` `d6085a12` cũ, **KHÔNG đụng**).
- **Repo gear (private):** `guccigascon-afk/gmk-gears`, nhánh `main` (`0b6aeeab` sau PR #9 4/4 CI xanh + PR #10 đồng bộ runtime `e9ad4ad8` và 5 báo cáo MP573; 8 nhánh cũ đã xóa). CI gears checkout kit nhánh trên về `gearmodkit/`.
- **Đích** (Thang 17/12, `docs/archive/STATE_until_20261221.md:125-128`): một kit, nhiều gear, không có máy thật; tiếng giống hardware tới mức agent làm thêm cũng không giống hơn; CPU thấp nhất, phẳng.

**Chạy lại (bố cục như CI gears: thư mục chứa `gearmodkit/` của kit + các thư mục của `gmk-gears`; cần `ngspice`, `g++`, `numpy`, `scipy`). `G="python3 -I gearmodkit/kit/tools/gmk.py"`**
| Mục | Kết quả đo 23/12 | Lệnh |
|---|---|---|
| Runtime & Manifest | PASS: `gmk_dk_runtime.h` SHA-256 `13e7168f4741` (5/5 bản khớp), 79 entries | `python3 -I gearmodkit/kit/tools/bundle_runtime.py --check && $G manifest --check` |
| `selftest --fast` | ĐẠT local `rc=0` (bỏ 21 test nặng) | `$G selftest --fast` |
| `selftest` ĐẦY ĐỦ | CHƯA CHẠY trên HEAD `306dafec` (cần chạy 1 lần qua `workflow_dispatch` trước khi tag 1.0) | `$G selftest` hoặc `workflow_dispatch` |
| `test_stereo_simd` + ASan/UBSan | PASS 5/5 lớp linh kiện (AVX2+FMA & SSE2) + harness ASan/UBSan `-Werror` trên `mp573_dk.h` (`0` leak/UB/NaN latch, prime-block `maxDiff=0`) | `python3 -I gearmodkit/kit/tests/test_stereo_simd.py` |
| `test_release_verdict` + `test_audit_fixes` (F10) | PASS (`K7/K8/S1` RED→GREEN; 26/26 F10) | `python3 -I gearmodkit/kit/tests/test_release_verdict.py gearmodkit/kit/tools/gmk.py` |
| TS500 (`VDLTS500_0_1_6`) | `check --release` `rc=0` PASS. CHƯA hết cỡ: Mid/Lo +12 dBu null `−38,2`/`−37,1 dB`, 15 kHz pha `+6,88°`, `K` biến áp placeholder, `--vfs-out 62.326` fit tay. KHÔNG đóng băng | `$G check --root VDLTS500_0_1_6 --release` |
| MP573 (`mp573_gate`) | `--release` `rc=2 ACCEPT_PENDING` (2 ACCEPT S002–S004 chờ NGƯỜI ký); `--allow-accept` PASS (0 FAIL, 5 báo cáo chạy lại trên `13e7168f`, `cpu_LINE30_linux.txt` `6.78% @ 48k` (runtime cũ cùng máy: 6,55–7,69%, tức không đổi) nhưng là `cpu_bench.cpp` lẻ chưa theo chuẩn S4 `os-pick`) | `$G check --root mp573_gate --release` |
| `rude_tube_proj_src` | `--release` `rc=1` **6 FAIL** (4 `STALE` `→13e7168f` + `last block status` + `bridge FAIL`). Chưa sinh lại gói RG; EF86 (`max 52,12%`) và 6AS6 (`63%`) cần `fit_curve.py`; E88CC (`spice/models.lib:258`) đang đọc mắt 26 điểm | `$G check --root rude_tube_proj_src --release` |
| AB528 | `check` (không release) `rc=0`; hoãn từ 18/12 | `$G check --root parked/ab528_gate` |
| VS1 | CHƯA RÕ GỐC: SIGSEGV ngắt quãng sau "Fuzz parameters". Pluginval Linux chạy dưới `gdb` (`gmk-gears/tools/run_crashcatch.sh`) để bắt backtrace lần sau | `gmk-gears/tools/run_crashcatch.sh` |
| M-B CPU phẳng | BẤT KHẢ THI với Newton thích nghi (sàn `~3,0–4,3x`, đích `≤ 1,10`). Đã giao Wave 2: `L3A_KMT` + `L2_SYM5` (`nv 7→5`). Không lặp hướng cũ | `STATE.md` §0c |
| Lỗi audit còn mở (P1) | P0 (1 Critical + 3 High) ĐÃ SỬA 23/12. Còn P1 (Medium + doc drift) tại `docs/NEXT_AGENT_PROMPT.md` | `docs/NEXT_AGENT_PROMPT.md` |
| Khác | Không DAW thật, không macOS, không nghe/ABX. PDF bên thứ ba còn trong lịch sử git repo public (chờ Thang quyết rewrite) | |

**Đã làm xong có bằng chứng (đừng làm lại):** L-REPO (PR #10 `c1ab640`); ST1 `selftest --fast` CI 190 s; TS-X8 gốc P1 + guard pot; ydc fix (`f4029e0`); Wave 1 D1/D2/D4/D5; Wave 2 `anchor signal_path` + `L3A_KMT` + `L2_SYM5`; PR #18 P1 LTI; PR #19 (`306dafec`) stereo NaN guard + `check_sync gmk:off` + CPU `0.0%` + dead code `commands.py` + `ospick.py` timeout; `gmk-gears` PR #9 (`0b6aeeab`, 4/4 CI xanh) + PR #10 đồng bộ `e9ad4ad8` + xóa 8 nhánh cũ.

**Luật (Thang):** ĐẠT = lệnh + `rc` cùng phiên; không hỏi người dùng việc kỹ thuật nhỏ, tự quyết theo `STATE.md` §0e; strict TDD (RED trước → sửa → GREEN); kit chỉ PR vào `feat/v1-kit-and-vstripx`, không force, không rewrite history; `gmk-gears` qua PR vào `main`; không tạo file `.md` kế hoạch mới; không lấy số đo máy thật làm điều kiện; không đóng băng cái chưa hết cỡ; `ACCEPT` chỉ người ký; tiếng Việt, ngắn gọn, kết luận trước.

**Bẫy:** (a) `test_audit_fixes.py` cần `sys.argv[1]` = `gmk.py`, cần `numpy`+`scipy`; F10 chỉ chạy khi `mp573_gate` nằm cạnh `gearmodkit/`. (b) CI kit bỏ lượt PR cùng repo (dấu `⊘ skipped`, chỉ chạy thật sau khi merge vào `feat/v1-kit-and-vstripx`); `feat/**` chạy `--fast`; selftest đầy đủ chỉ `main`/`workflow_dispatch`; sửa chỉ docs không chạy CI. (c) CI gears có `cancel-in-progress: true`. (d) Runner có lúc shutdown giữa bước ASAN: rerun 1 lần trước khi kết luận. (e) Bỏ qua bản cũ trùng tên `gmk-gears/docs/NEXT_AGENT_PROMPT.md` (`cdcaa86`). (f) Việc dài chạy `setsid nohup`.

## 2. Phát hành một bản kit
1. Đồng bộ `gmk_dk_runtime.h` sang đủ 4 bản: `vstripx_src/source/mp573`, `mp573_gate/dsp/MP573DK/Source`, `mp573_gate/dsp/source`, `rude_tube_proj_src/dsp/source`.
2. Runtime đổi thì đo lại 5 bằng chứng MP573, rồi mới selftest.
3. Cập nhật CHANGELOG, STATE, phiên bản (mục 4), `gmk.py manifest --update`.
4. `gmk.py selftest` bản full một lần (gồm `test_slim_portable.py`: dựng gói slim, giải nén, chạy `check`). Push, đợi CI Linux + Windows của đúng commit đó.
5. `python3 make_slim.py` ra gói cho nhân viên.

## 4. Quy tắc cho người sửa kit
- Sửa tool: đổi version ở `kit/VERSION`, `README.md`, `SKILL.md`, `.claude-plugin/plugin.json`, `kit/AGENTS.md`, `docs/HANDOFF.md`, `STATE.md` → chạy `gmk.py selftest` → chạy `gmk.py version --write` cập nhật `kit/MANIFEST`.
- Mỗi lỗi tái hiện được phải kèm test hồi quy trong `selftest`.
