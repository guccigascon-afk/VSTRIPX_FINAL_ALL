# HANDOFF — Gear Mod Kit 0.16.31 (bảo trì kit + bàn giao giữa agent)

> 21/12: `VDLTS500_0_1_6/`, `mp573_gate/` và `vstripx_src/` (và các project gear khác) đã chuyển sang repo private `guccigascon-afk/gmk-gears`; repo kit hiện chứa **0 gear thật** (test kit dùng fixture tổng hợp `fixtures/handwritten_ref/`). Đường dẫn gear dưới đây trỏ vào `gmk-gears`, không còn trong repo kit.

> Luật làm gear ở `kit/AGENTS.md`; đích, hiện trạng, plan ở `STATE.md`. File này nói cách bảo trì/phát hành kit, và §0 là bàn giao cuối 18/12 (Claude -> agent sau, chỉ đọc git). Bản cũ: `docs/archive/HANDOFF_until_20261217.md`.

## 0. BÀN GIAO 21/12 cho LLM khác (Thang dừng dự án ở đây). Kiểm lại trên HEAD lúc 17:30 UTC; mọi số phải chạy lại trước khi tin
**Kết luận một câu:** kit có CI xanh và gate chạy được (runtime `gmk_dk_runtime.h` sha8 `f58b3ff7`), nhưng CHƯA phát hành được thứ gì: TS500 qua `check --release` (`rc=0`, không cần `--allow-accept`) nhưng CHƯA đóng băng/chưa hết cỡ theo Thang; MP573 `rc=2 ACCEPT_PENDING`; `rude_tube_proj_src` `rc=1` (18 FAIL sau đồng bộ runtime `895b639d`→`37340a63`: 13 nền + 5 STALE dự kiến chờ RG; kit nay `f58b3ff7` chờ đồng bộ); CPU phẳng (M-B) không đạt được với Newton thích nghi (sàn `~3,0–4,3x`, đã giao `L2_SYM5 + L3A_KMT`); VS1 crash chưa rõ gốc; selftest đầy đủ chưa chạy trên HEAD.

Repo: kit `guccigascon-afk/VSTRIPX_FINAL_ALL` nhánh `feat/v1-kit-and-vstripx` (đo ở 5d2c999 + docs; `main` d6085a1 cũ, không đụng). Gear: repo private `guccigascon-afk/gmk-gears` `main` 02f8e69 (CI gears checkout kit nhánh trên về `gearmodkit/`). Kế hoạch duy nhất: `STATE.md` §0c, luật §0e. File này không thay STATE.
**Đích** (Thang 17/12, `docs/archive/STATE_until_20261221.md:125-128`): một kit, nhiều gear, không có máy thật; tiếng giống hardware tới mức agent làm thêm cũng không giống hơn; CPU thấp nhất, phẳng.

**Chạy lại (bố cục như CI gears: thư mục chứa `gearmodkit/` của kit + các thư mục của gmk-gears; cần ngspice, g++, numpy, scipy). `G="python3 -I gearmodkit/kit/tools/gmk.py"`**
| Mục | Kết quả đo 21/12 | Lệnh |
|---|---|---|
| CI kit 5d2c999 | ĐẠT: run 50855968088 success 3/3 (selftest --fast Linux, Windows staff path, TS500 VST3 Windows) | `gh api repos/guccigascon-afk/VSTRIPX_FINAL_ALL/actions/runs/50855968088/jobs` |
| CI gears 9ffbc41 | ĐẠT: run 50860260868 `completed/success` 3/3 (ASAN/UBSAN 33m32s bình thường); run 50855980154 (02f8e69) bị huỷ do push đè | `gh api repos/guccigascon-afk/gmk-gears/actions/runs/50860260868/jobs` |
| selftest --fast | ĐẠT local rc=0 (bỏ 21 test nặng) | `$G selftest --fast` |
| selftest ĐẦY ĐỦ | CHƯA KIỂM trên HEAD (CI chưa từng chạy `workflow_dispatch`; số 275/277 PASS là local bef5834) | `$G selftest` hoặc workflow_dispatch |
| TS500 | `check --release` rc=0 PASS. Nhưng CHƯA hết cỡ: audit-4b Mid +12 null −38,2, Lo +12 −37,1 dB, 15 kHz pha +6,88°; `--vfs-out 62.326` là số fit. KHÔNG đóng băng (Thang) | `$G check --root gearmodkit/VDLTS500_0_1_6 --release` |
| MP573 | `--release` rc=2 ACCEPT_PENDING (2 ACCEPT S002-S004 chờ NGƯỜI ký); chỉ PASS với `--allow-accept`. CPU ~92 %/11,9x, không phẳng | `$G check --root mp573_gate --release` |
| rude_tube_proj_src | `check` rc=0 (1 ACCEPT chưa ký); `--release` rc=1 **13 FAIL** nền (18 FAIL sau đồng bộ runtime `895b639d`→`37340a63`: 13 nền + 5 STALE dự kiến chờ RG): null P1/TR_OD/P1_OD −58,0/−39,6/−33,5 dB, dc, oracle ngspice abort ở −20 dBu, kOs 2 < os-pick 4, thiếu log pluginval. V3 "ĐẠT null" trong STATE là ở mức kit/partition; gói rude_tube trong repo CHƯA sinh lại (việc RG) nên evidence vẫn là số cũ | `$G check --root rude_tube_proj_src --release` |
| AB528 | `check` (không release) rc=0; CHƯA phát hành (anchor 3/16, 4 PROXY, CPU >25 %); hoãn từ 18/12 | `$G check --root parked/ab528_gate` |
| F10 (gate attack cần mp573_gate) | ĐẠT 26/26 | `python3 -I gearmodkit/kit/tests/test_audit_fixes.py gearmodkit/kit/tools/gmk.py` |
| K1b EF86 | Fixture thật (ace7679), test m2 PASS. Model EF86 UNVERIFIED: max 52,12 %, chỉ qua với `--max-err 60` | `python3 -I gearmodkit/kit/tests/test_m2_curve_pentode.py gearmodkit/kit/tools/gmk.py` |
| VS1 | CHƯA RÕ GỐC: SIGSEGV sau "Fuzz parameters" (test cuối, lúc huỷ plugin) ở d51b2bb và gears run 50792046766 lần 1. Local không tái hiện (seed 0x45466db 3/3 PASS, Release 0/39, ASan+UBSan 12/12). Từ 02f8e69 pluginval Linux chạy dưới gdb, lần crash sau có backtrace | `gmk-gears/tools/run_crashcatch.sh` |
| M-B CPU phẳng | KHÔNG ĐẠT với Newton thích nghi (sàn `~3,0–4,3x`, đích ≤ 1,10; Task 16 loại `L1_CACHE`/`L3B_BROYDEN`/`L3B_CHORD`/`SKIPJ1`/`nldecompose`). **Đã giao Wave 2**: `L3A_KMT` (`3ad66cc`, runtime `f58b3ff7`, MP573 `-2,6..-14,5%`) + `L2_SYM5` (`e5c3c09`, `RUDETUBE_R5.net` S3 `nv 7→5`, đỉnh `-28,8..-29,7%`) | STATE §0c dòng M-B |
| Lỗi audit mở | **D1, D2, D4, D5 ĐÃ ĐÓNG (Wave 1 PRs, `0 Critical / 0 High`)** — `gmk-auditor`: `PASS WITH CONCERNS (0 Critical, 0 High, 2 Medium)`. Còn lại: (1) Medium `legacy --outdir=source/../other` không thoát khỏi Project (chuẩn hóa bởi `posixpath.normpath`); (2) Medium regex `accepted` tại `freeze.py:200` (phòng thủ sâu sau `check --release`); M3 (`dk/cli.py --models` pre-check đã FAIL `rc=1`). Backlog DSP phụ: `tblProcess()` đóng băng OPTO `p[10]` khi tín hiệu suy giảm vào lại trong hộp bảng | STATE §0c |
| Khác | Không DAW thật, không macOS, không nghe/ABX. Tài liệu bên thứ ba còn trong lịch sử repo kit public (chờ Thang quyết rewrite). "F11 fail py3.13" = thiếu scipy | |

**Đã làm xong có bằng chứng (đừng làm lại):** L-REPO (PR #10 c1ab640); STATE chỉ còn §0c/§0e; ST1 `selftest --fast` CI 190 s (run 50755764139); TS-X8 gốc chính = cấu hình P1 sai + guard pot (PR #11 5d2c999); ydc fix (f4029e0); gmk-gears PR #1 (02f8e69): F10 trên CI, `parked/ab528_gate` + `parked/vstripx` khôi phục byte-exact, pluginval dưới gdb; Wave 1 đóng D1/D2/D4/D5 (kit `claude/audit-d1-d2-d4-d5`: `b86b8c5`, `3b3a998`, `7a8a6ad`, `026f84e`, `0624936`, `bfec041`, `df03f73`, runtime `gmk_dk_runtime.h` `20641ceb`→`37340a63`; gears `claude/gears-d1-d2-d5` `bd8359d`, CI `50860260868` 3/3 xanh); Wave 2 (`claude/kit-wave2-speedups`): `anchor` `signal_path` fix (`25a0a45`, gỡ chặn TS500 C54/C64, 5/5 PASS), `L3A_KMT` (`3ad66cc`, runtime `37340a63`→`f58b3ff7`), `L2_SYM5` (`e5c3c09`, `nv 7→5`).

**Luật (Thang):** ĐẠT = lệnh + rc cùng phiên; không hỏi người dùng việc kỹ thuật, tự quyết theo §0e và ghi STATE; TDD (đo FAIL trước rồi sửa); kit push chỉ `feat/v1-kit-and-vstripx` (hoặc PR vào đó), không force, không rewrite history; gmk-gears qua PR; không tạo file .md kế hoạch mới; không lấy số đo máy thật làm điều kiện; không đóng băng cái chưa hết cỡ; ACCEPT chỉ người ký; ít token, kết luận trước, tiếng Việt.

**Bẫy:** (a) `test_audit_fixes.py` cần `sys.argv[1]` = gmk.py, cần numpy+scipy; F10 chỉ chạy khi `mp573_gate` nằm cạnh `gearmodkit/`. (b) CI kit bỏ lượt PR cùng repo; `feat/**` chạy `--fast`; selftest đầy đủ chỉ main/`workflow_dispatch`; sửa chỉ docs không chạy CI. (c) CI gears có concurrency cancel-in-progress. (d) Runner có lúc shutdown giữa bước ASAN (50770316002 lần 1): chạy lại một lần trước khi kết luận. (e) Báo cáo/memory của agent trước từng sai ("CI gears xanh", "EF86 CSV không có ở đâu", "V3 ĐẠT" hiểu thành rude_tube đạt): đối chiếu file:dòng/run id. (f) Việc dài chạy `setsid nohup`; tiến trình nền chết khi lượt kết thúc.

## 1a. Trạng thái 16/12 (kit 0.16.27; CHƯA xác nhận lại ở 0.16.31: chạy lại `check`/`selftest` trước khi phát hành, xem STATE §0) — thay cho mọi số cũ hơn ở dưới
| Mục | Kết quả | Lệnh |
|---|---|---|
| selftest full / slim | rc 0 cả hai: full 252 PASS, slim 251 PASS, không bỏ mục nào; slim 360 file, 0 file nội bộ | `gmk.py selftest` |
| TS500 | PASS; `=> FROZEN` (verify-cpp 4 dòng, 4b 82 dòng khớp, CPU 5,4/12,3/13,9 %), chạy ở code page cp1252 | `check --release` (không cờ), `freeze` |
| MP573 | 5 bằng chứng đo lại trên runtime `9d04784f`; release chỉ còn 2 dòng ACCEPT chờ người | `check --root mp573_gate --release` |
| B5 (`VDL_JFETDI`) | không linearize: NMR 8x −13,9 dB, 4x +0,7 dB (so Oracle 16x, nhạc), CPU 13,7–25,1 %, pluginval 10 SUCCESS | `evidence/b5_jfetdi_20261216/` |
| Tiêu chí tai | bảng `AGENTS.md` (hài theo `n²/4`, Shorter 1950) + NMR đơn giản hoá của `os-pick` (Schroeder/Terhardt, không phải PEAQ đầy đủ) | `ear.py`, `ospick.py` |

## 1a-cũ. Trạng thái 15/12 (kit 0.16.9) — thay cho mọi số cũ hơn ở dưới
| Mục | Kết quả | Bằng chứng / lệnh |
|---|---|---|
| TS500 `check --release` (không cờ) | PASS, không còn dòng ACCEPT | `gmk.py check --release` trong `VDLTS500_0_1_6/` |
| TS500 4b | Mid, Lo không SỬA; Hi không SỬA ở −20…0 dBu; Hi 6 dBu null −41 dB | `VDLTS500_0_1_6/tests/diag_4b_current_{Lo,Hi}_20261215.txt`, audit4b r10 |
| VST3 Linux + ctest + pluginval 10 | PASS (PDC 77, 71 ở ≥176,4k) | `VDLTS500_0_1_6/evidence/pluginval_ts500_2026-12-15.txt` |
| Alias | giữ OS 4x, quyết định có số | `VDLTS500_0_1_6/tests/probe_nmr.py` |
| Gói slim | `make_slim.py` PASS; `claude plugin validate` PASS | |
| Còn mở | phiên độc lập (D4) trên cây 0.16.9; Windows/macOS; DAW; nghe; người không biết C++ chạy thử | |

Các PASS trên chứng minh sản phẩm khớp netlist. Khớp máy thật: xem `STATE.md` mục 3 (S1, S2, S5).

## 2. Phát hành một bản kit
1. Đồng bộ `gmk_dk_runtime.h` sang đủ 4 bản: `vstripx_src/source/mp573`, `mp573_gate/dsp/MP573DK/Source`, `mp573_gate/dsp/source`, `rude_tube_proj_src/dsp/source`.
2. Runtime đổi thì đo lại bằng chứng MP573 và B5, rồi mới selftest.
3. Cập nhật CHANGELOG, STATE, phiên bản (mục 4), `gmk.py manifest --update`.
4. `gmk.py selftest` bản full và bản slim giải nén, mỗi bản một lần. Push, đợi CI Linux + Windows của đúng commit đó.
5. `python3 make_slim.py` ra gói cho nhân viên.

## 4. Quy tắc cho người sửa kit
- Sửa tool: đổi version ở `kit/VERSION`, `README.md`, `SKILL.md`, `.claude-plugin/plugin.json`, `kit/AGENTS.md`, `docs/HANDOFF.md` → chạy `gmk.py selftest` → chạy `gmk.py version --write` cập nhật `kit/MANIFEST`.
- Mỗi lỗi tái hiện được phải kèm test hồi quy trong `selftest`.
