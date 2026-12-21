# HANDOFF — Gear Mod Kit 0.16.31 (bảo trì kit + bàn giao giữa agent)

> 21/12: `mp573_gate/` và `vstripx_src/` (và các project gear khác) đã chuyển sang repo private `guccigascon-afk/gmk-gears`; đường dẫn dưới đây trỏ vào đó, không còn trong repo kit.

> Luật làm gear ở `kit/AGENTS.md`; đích, hiện trạng, plan ở `STATE.md`. File này nói cách bảo trì/phát hành kit, và §0 là bàn giao cuối 18/12 (Claude -> agent sau, chỉ đọc git). Bản cũ: `docs/archive/HANDOFF_until_20261217.md`.

## 0. BÀN GIAO 21/12 cho LLM khác (đọc trước; số nào cũng chạy lại trước khi tin)
Kit: `guccigascon-afk/VSTRIPX_FINAL_ALL` nhánh `feat/v1-kit-and-vstripx` (HEAD 5d2c999 lúc viết; `main` d6085a1 cũ, KHÔNG đụng). Gear: repo private `guccigascon-afk/gmk-gears` nhánh `main` (02f8e69); CI gears tự checkout kit nhánh trên về `gearmodkit/`. Kế hoạch DUY NHẤT: `STATE.md` §0c + luật §0e; file này chỉ trỏ, không thay STATE.

**Đích** (lời Thang 17/12, `docs/archive/STATE_until_20261221.md:125-128`): một kit, nhiều gear, không có máy thật; tiếng giống hardware tới mức agent làm thêm cũng không giống hơn; CPU thấp nhất, phẳng.

**Danh sách việc Thang giao (prompt tiếp quản 21/12, thứ tự chỉ đổi khi có số đo) và trạng thái:**
| # | Việc | Trạng thái | Bằng chứng |
|---|---|---|---|
| 1 | CI xanh; VS1 (segfault pluginval s10 V-STRIP X ubuntu) | CI kit xanh tới 9134c88 (run 50843078696); gears xanh (run 50847397829). **VS1 CHƯA rõ gốc, vẫn xảy ra**: run gears 50792046766 lần 1 (7d6f012) SIGSEGV ngay sau "Fuzz parameters" = test cuối, tức lúc huỷ plugin. Local: seed 0x45466db 3/3 PASS, Release 0/39, VST3 ASan+UBSan 12/12 sạch. Từ 02f8e69 pluginval Linux chạy dưới gdb (`gmk-gears/tools/run_crashcatch.sh`): lần crash sau có backtrace mọi thread trong log CI | gmk-gears PR #1 |
| 2 | K1b fixture EF86 thật | XONG ace7679 (Philips/Valvo 216 điểm). curve-check max 52,12 % / median 2,60 %: chỉ PASS với `--max-err 60`, model EF86 vẫn UNVERIFIED | `fixtures/ef86_curve/` |
| 3 | TS-X8 (TS500 méo mức cao, 15 kHz) | Gốc chính = cấu hình audit sai P1 (sản phẩm 0,525886, Oracle 0,5); sửa + guard pot (PR #11, 5d2c999). CÒN: Mid/Lo +12 dBu null −38,2/−37,1 dB, 15 kHz pha +6,88°; `--vfs-out 62.326` vẫn là số fit. TS500 KHÔNG đóng băng (Thang 21/12) | STATE dòng TS-X8; `VDLTS500_0_1_6/tests/x8_20261221/`; `/mnt/project-files/gmk/x8_20261221/FINDINGS.md` (ngoài repo) |
| 4 | ST1 đo `selftest --fast` | XONG: CI 190 s (run 50755764139) | STATE |
| 5 | L-REPO | XONG (PR #10 c1ab640); gmk-gears `parked/ab528_gate` (kit 0dd650a), `parked/vstripx` (kit 24cc523) khôi phục byte-exact, không vứt gì | `gmk-gears/parked/README.md` |
| 6 | Dọn STATE | XONG (§0c + §0e; lịch sử `docs/archive/`) | |
| 7 | **Việc chính: V3 + M-B** | V3 ĐẠT null không bảng (45dcb29, ydc f4029e0). **M-B CHƯA ĐẠT**: rude_tube 4,46x/4,13x (bản giao), MP573 11,9x, đích ≤ 1,10; hướng đã loại bằng số ghi trong STATE. Lỗi mở từ audit (STATE 2061329): D1 High evidence verify-cpp MP573 không kiểm header đang ship; D2 High 6 bản runtime rude_tube trong gmk-gears chưa có sửa ydc, CI chỉ cmp 3 bản mp573; D4 Medium ydc phụ thuộc tín hiệu khi vặn núm; D5 Medium audit4b MP573 `--product` trỏ /tmp | STATE dòng V3/M-B |

**Nợ bằng chứng còn lại:** selftest ĐẦY ĐỦ chưa chạy trên HEAD (CI chưa từng có `workflow_dispatch`; chạy đúng 1 lần trước tag 1.0). rude_tube_proj_src `check --release` 13 FAIL (đo 21/12 trước V3). AB528 hoãn (4 PROXY, anchor 3/16, số đo trên kit 0.16.31 cũ). "F11 fail trên py3.13" là thiếu scipy, không phải lỗi python.

**Luật (Thang):** ĐẠT = lệnh + rc cùng phiên; không hỏi người dùng việc kỹ thuật, tự quyết theo §0e và ghi STATE; TDD (phép đo FAIL trước rồi sửa); kit push chỉ `feat/v1-kit-and-vstripx` hoặc PR vào đó, không force, không rewrite history; gmk-gears qua PR; không tạo file .md kế hoạch mới; không số đo máy thật làm điều kiện; không đóng băng cái chưa hết cỡ; ít token, kết luận trước, tiếng Việt.

**Bẫy đã gặp:** (a) chạy `test_audit_fixes.py` cần `sys.argv[1]` = đường dẫn gmk.py và numpy+scipy; F10 chỉ chạy khi `mp573_gate` nằm cạnh `gearmodkit/` (CI gears có bước riêng, FAIL nếu SKIPPED). (b) CI kit bỏ lượt PR cùng repo, `feat/**` chạy `--fast`; selftest đầy đủ chỉ main/`workflow_dispatch`. (c) CI gears có concurrency cancel-in-progress: push đè huỷ run đang chạy. (d) Runner có lúc shutdown giữa bước ASAN (50770316002 lần 1): chạy lại một lần trước khi kết luận. (e) Memory/báo cáo của agent trước từng ghi sai ("CI gears xanh", "EF86 CSV không có ở đâu"): đối chiếu file:dòng/run id trước khi tin. (f) Tiến trình nền chết khi lượt kết thúc: việc dài chạy `setsid nohup`.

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
1. Đồng bộ `gmk_dk_runtime.h` sang `vstripx_src/source/mp573`, `mp573_gate/dsp/MP573DK/Source`, `mp573_gate/dsp/source`.
2. Runtime đổi thì đo lại bằng chứng MP573 và B5, rồi mới selftest.
3. Cập nhật CHANGELOG, STATE, phiên bản (mục 4), `gmk.py manifest --update`.
4. `gmk.py selftest` bản full và bản slim giải nén, mỗi bản một lần. Push, đợi CI Linux + Windows của đúng commit đó.
5. `python3 make_slim.py` ra gói cho nhân viên.

## 4. Quy tắc cho người sửa kit
- Sửa tool: đổi version ở `kit/VERSION`, `README.md`, `SKILL.md`, `.claude-plugin/plugin.json`, `kit/AGENTS.md`, `docs/HANDOFF.md` → chạy `gmk.py selftest` → chạy `gmk.py version --write` cập nhật `kit/MANIFEST`.
- Mỗi lỗi tái hiện được phải kèm test hồi quy trong `selftest`.
