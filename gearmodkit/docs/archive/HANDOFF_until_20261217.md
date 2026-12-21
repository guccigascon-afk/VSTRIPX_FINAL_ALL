# HANDOFF — Gear Mod Kit 0.16.27 (chỉ dành cho bảo trì/phát triển bộ kit)

> Luật làm gear (`HW`, `DSP`, `Gate`, 4 lớp Oracle, `ANTI_SYCOPHANCY`) nằm duy nhất ở `kit/AGENTS.md` — không lặp lại ở đây. Người dùng bộ kit để làm gear mới bắt đầu từ `SKILL.md` → `kit/AGENTS.md` → `skills/gmk-*/SKILL.md`.

## 0. Số đo 0.14.0 (09/12, chạy trên bản copy cuối; ngspice-42, g++ 13)
| Mục | Kết quả |
|---|---|
| `gmk.py selftest` (đầy đủ) | rc 0, `selftest PASS`, 224 PASS, 4 m 28 s (lần trước trên cùng nội dung tool: 4 m 34 s) |
| `gmk.py selftest --fast` | rc 0, 142 PASS, 25,9 s |
| `check --root VDLTS500_0_1_6 --release` | `=> PASS (1 ACCEPT chờ người duyệt)` |
| CLI 0.13.8 (zip 1B_1C_1D1E) vs 0.14.0: `ac` ×2, `check fixtures/demo`, `check TS500 --release` | giống từng byte, trừ chuỗi phiên bản |
| `wc -w SKILL.md kit/AGENTS.md kit/stages/*.md` | 3 478 (trước: 4 833) |
| `wc -l kit/tools/gmk.py` / `kit/tools/gmk/*.py` / `kit/tools/extra/*.py` | 79 / 4 593 / 551 |
| Slim (`make_slim.py`) | 243 file, 2 724 050 B; không có SOUL.md, HANDOFF.md |
Selftest đầy đủ chạy trước 3 sửa chỉ-tài-liệu cuối (README gốc, HANDOFF, một dòng S4); sau đó `selftest --fast` (142 PASS) và `check --release` chạy lại. Slim giải nén: `check --root VDLTS500_0_1_6 --release` `=> PASS (1 ACCEPT chờ người duyệt)`, `selftest --fast` rc 0 (23,7 s). Chưa chạy trong lượt này: build VST3, `pluginval`, `selftest` đầy đủ trên slim. `kit/SOUL.md` đã gộp §1/§3 vào AGENTS và xoá; bản cũ ở `docs/archive/SOUL_0.13.8.md`, `docs/archive/AGENTS_0.13.8.md` (chỉ bản full).

## 1. Hiện trạng kiểm chứng nặng (số 0.13.8, xem §0 cho 0.14.0; ngspice-42, g++ 13 -std=c++17)
- `python3 -I kit/tools/gmk.py selftest`: **PASS** — xem §1c (số đo 08/12 trên bản full và trên slim giải nén). Chỉ chạy lại khi sửa `kit/tools/*.py`, `kit/tests/*` hoặc `gmk_dk_runtime.h`.
- `python3 -I kit/tools/gmk.py check --root VDLTS500_0_1_6 --release`: **PASS** `=> PASS (1 ACCEPT chờ người duyệt)` (ACCEPT audit4b r5 H4 0 dBu, Thang 07/12). Selftest chạy lệnh này.
- `python3 -I kit/tests/test_release_attacks.py kit/tools/gmk.py`: `PASS (16/16 attacks caught)`.
- `python3 -I kit/tools/gmk.py check --root fixtures/demo`: **PASS** (`MANIFEST ok`, `145 constants checked, 0 shadow, 0 mismatch`).
- `python3 -I kit/tools/gmk.py sources check --root kit/tools`: **PASS** (`35 entries`, `42/42` model trong `audio_std.lib` sạch lỗi provenance).
- `python3 -I VDL_COMP_DSP_Base_1_0_4/run.py check`: **PASS** (`5/5`, `FILES_SHA256.json` đồng bộ).
- `VDL_COMP_DSP_Base_1_0_4/tests/diagnostics_check.py`: **PASS** (`rc=0`; cần `/tmp` có quyền `exec`).

## 1c. Số đo đóng băng 0.13.8 (08/12, sandbox Linux, ngspice-42, g++ 13)
| Lệnh | Bản full | Slim giải nén (`make_slim.py`, 231 file, 2,72 MB zip) |
|---|---|---|
| `gmk.py selftest` | rc 0, 211 PASS, 0 NOT RUN, 6 m 21 s | rc 0, 211 PASS, 0 NOT RUN |
| `check --root VDLTS500_0_1_6 --release` | `=> PASS (1 ACCEPT chờ người duyệt)` | giống |
| `test_release_attacks.py` | 16/16 caught | 16/16 caught |
| `check --root fixtures/demo` | `=> PASS` | `=> PASS` |
Slim = full bỏ tài liệu dev (STATE, CLAUDE, CHANGELOG, AGENT_ERRORS, AUDIT_BRIEF, USER_PROMPTS, docs/L43, evidence/, make_slim.py); mọi file chung trùng byte (`diff -rq` sạch). Không có code riêng cho slim.

## 1a. Trạng thái 16/12 (kit 0.16.27) — thay cho mọi số cũ hơn ở dưới
| Mục | Kết quả | Lệnh |
|---|---|---|
| selftest full / slim | rc 0 cả hai: full 252 PASS, slim 251 PASS, 0 NOT RUN; slim 360 file, 0 file nội bộ | `gmk.py selftest` |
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

## 1b. Checklist phát hành 1.0 — nghiệm thu bằng TS500 (`VDLTS500_0_1_6/`), phương án B
Trạng thái nằm ở đây, không ở chat: session mới đọc bảng này, làm mục `[ ]` đầu tiên, đánh `[x]` kèm bằng chứng.
Phương án B: DK toàn mạch = Oracle offline (không cần realtime); sản phẩm = DSP theo khối (như TS500), `audit-4b` bắt khớp Oracle.

| # | Việc | Xong khi (lệnh kiểm) | |
|---|---|---|---|
| K4 | `verify-cpp`/`audit-4b` FAIL rõ khi `--out` câm (switch MUTE, đo 1 chân ngõ vi sai) thay vì in null vô nghĩa | selftest có ca câm → FAIL "no signal" | [x] cũ in `null 0.00 dB`, mới `FAIL no signal`; selftest K4 |
| K5 | `alias@15k` không chia cho cơ bản 15 kHz đã bị mạch lọc mất | selftest mạch LP → alias so với mức ra | [x] clipper+LP: cũ −65.3, mới −89.1 dBc re 1k out; selftest K5 (selftest PASS 169) |
| K3 | C++ vs Python TS500 −101 dB (cond 2e12): tìm nguyên nhân, sửa hoặc gate theo độ khó giải | `dk verify-cpp` TS500 PASS hoặc tiêu chí có căn cứ | [x] lệch = DC 3.2 µV cố định (làm tròn LU, cond 1e11; nút thả nổi không phải nguyên nhân: tie 1 GΩ vẫn −102 dB); tín hiệu −131 dB. verify-cpp tách null tín hiệu (≤ −120 dB) và dc (≤ 1e-4 V): TS500 `--set SW1=MID,SW2=HI,SW3=MID,SW4=MID --in IN_HOT,IN_COLD --out OUT_HOT,OUT_COLD --load ..=10k` → −130.9 dB, dc 3.5e-6 PASS. Hồi quy: selftest K3 (`fixtures/ts500_r2`, LED PROXY, −10 dBu: −123 dB, FAIL trên 9c6153b^ và trên d51be86..HEAD cũ); sàn dư Newton C++ 1e-8 (Z2V4 NBV làm 1e-9 không đạt, 2026-12-06) |
| K1 | SAT base (`VDL_SAT_DSP_Base_1_0_0/`) qua `audit-4b --dsp` | selftest K1 | [x] renderer `tests/render_wav.cpp` + `compiler.py` của base, `measurement=1`, trễ = `vdl::kLatencySamples` (76) đọc từ source, `--vfs-in/--vfs-out` (V/FS; bridge 1/1). Demo −20 dBu null −141 dB PASS, Output +1 dB SỬA. selftest PASS 170 |
| K6 | `spice thd`/`gr` FAIL khi ngspice abort ("Timestep too small") thay vì in số dở | selftest K6 | [x] cũ rc 0 gain −85 dB; mới FAIL (99dc84b); selftest toàn kit 173 PASS (1567af3) |
| T1 | TS500 HW: `Z2V4`, `1N4004` vào `spice/models.lib` có tag; HD1 `_L/_R` (sync_map) theo DECISIONS | `check` PASS, `dk op` hội tụ | [x] 2026-12-06 `VDLTS500_0_1_6/`: `spice/models.lib` (= audio_std + LED GRN/YEL/RED tag PROXY src=ts500_bom_led: BOM chỉ ghi "High efficiency … LED", số part NOT AVAILABLE), `sync_map.tsv` (V+/V− ±15, HD1_L 7.4e-3, HD1_R 1.1 UNVERIFIED), `sources/` (BOM + sha), Gate trong DECISIONS. `gmk.py check --root VDLTS500_0_1_6` `=> PASS`; `dk op` (SW1=MID,SW2=HI,SW3=MID,SW4=MID) `op converged`, cond(G) 2.25e+12. LED thay thẻ (IS 1e-18 N 1 RS 2) → DC 7 node (TP1, M_LEVEL, OUT…) trùng mọi chữ số (chỉ DC; chưa so THD) |
| T2 | TS500 S3: `audit-diff` dk vs ngspice; Oracle DK toàn mạch offline | `audit-diff` PASS | [x] 07/12 `tests/audit_diff_TS500.txt`: 1A 0 FAIL (2 nút INDETERMINATE), 1C gain 0,000 dB, hài ≤ 0,13 dB; 1B bỏ qua (phi tuyến) | |
| T3 | TS500 S4: `audit-4b --dsp` sản phẩm 0.1.6 vs Oracle ≥ 3 mức + negative control; lệch → ghi lý do (target-fit) hoặc sửa | audit-4b PASS/ghi | [x] 07/12 `tests/audit4b_TS500_mode1_r5_dkfix.txt`: −20/−10 BỎ QUA, 0 dBu H4 lệch 0,1 dB so với sàn, Thang bỏ qua (ACCEPT trong DECISIONS); đã đủ bảng CPU D3 @48/96/192 kHz (`tests/cpu_TS500_0_1_6.txt`: 1296,9/1296,0/1295,0 ns/stereo_spl, 6,23%/12,44%/24,86% CPU, Newton 0; L46); `verify-cpp --oracle-spice` PASS theo ngưỡng bảng tai 0,1/1,0 dB (L44); Bảng D2 trong `DECISIONS.md` (L47); negative control `tests/negctrl_4b_TS500.txt` (`--vfs-out 25.95` → `Gain -6.054 dB => FAIL`) |
| T4 | `check --release` TS500 PASS; TS500 thành fixture golden chạy trong selftest | selftest PASS | [x] 08/12 (0.13.8) `check --release` TS500 `=> PASS (1 ACCEPT chờ người duyệt)`, chạy trong selftest (bản 0.13.7 FAIL ở S013 vì capture_sig); gate chặn evidence SỬA/FAIL trừ ACCEPT (L45, `test_release_verdict.py`); TS500 r2 + l36 chạy trong selftest |
| U1 | Build VST3 + pluginval + kiểm ngưỡng tâm âm học | CI Windows + `ear.py`/`os-pick` NMR | [x] 16/12 (0.16.23): Windows CI `ts500-windows` + `bridge-windows` đều `pluginval` s10 SUCCESS (`#239`); slim 360 file `selftest` rc 0 (252 PASS); bỏ cổng nghe 1 tai người theo chỉ thị Thang 16/12, chốt bằng ngưỡng tâm âm học khoa học (`ear.py` + `os-pick` NMR ≤ 0 dB) |

## 2. Định nghĩa "xong" cho một gear thật (v1.0)
Chỉ gọi v1.0 khi **một gear thật** qua `S0→S5` và đủ bốn điều:
- **D1** `gmk.py check --root <Project>` → `=> PASS`, 0 `SHADOW`.
- **D2** Mỗi model nghe ra mà gear dùng: `curve-check` lệch ≤ 10% ở vùng làm việc, hoặc ghi `UNVERIFIED` + chứng minh dưới ngưỡng bằng `ear`.
- **D3** 4b: bảng CPU gear thật (`ns/spl`, vòng Newton TB/tối đa, % CPU @48/96/192k, trong ngân sách người dùng chốt) + `audit-4b` trên **bản sản phẩm thật** ≥ 3 mức PASS + một negative control FAIL.
- **D4** Một thread riêng chỉ đọc file, chạy lại D1–D3 từ zip + `DECISIONS.md`.

## 3. Việc bảo trì kit còn mở
| # | Việc & Hiện trạng | Xong khi |
|---|---|---|
| 1 | **Baseline CPU gear cỡ thật (`ts500_r2`):** chạy `dk verify-cpp` + profile trên `ts500_r2` để có số liệu thực tế thay vì chỉ mạch thử nhỏ. | Có bảng CPU trong `DECISIONS.md` |
| 2 | **Một gear thật trọn vòng `S0→S5` (WP7):** áp bộ kit lên một Project gear hoàn chỉnh (đủ D1–D4, build VST3 + `pluginval`). | Đạt D1–D4 |
| 3 | **Các model `UNVERIFIED` còn lại trong `audio_std.lib`:** `9/9` BJT (`curve-check --max-err 10` cả `Ic` & `hFE`), `VTL5C3` (`R_MIN`) và `2N5461` đã xử lý; các con `UNVERIFIED` khác (`1N4148`, `1N5817`, `BAT54`, `2N4416`, `2N5114`, `2N5484`) chỉ cần PDF/refit khi gear thật dùng tới. | Theo nhu cầu gear |
| 4 | **Nối điều khiển plugin ↔ mạch (S4):** bridge đã có pot đúng vị trí `--set` (`setPot`; reset giải lại DC theo pot), `grDb()` = suy giảm gain theo mức, mức 1.0 FS = 1 V; `audit-4b --dsp` kiểm sản phẩm qua `Engine`. `Block`/`Params.h` của VDL base vẫn là 8 tham số comp demo: `ModelTargets` (threshold…knee) không tác dụng lên mạch cho tới khi S4 ánh xạ knob → `setPot`. | Gear comp/preamp đầu tiên qua S4 |

## 4. Quy tắc cho người sửa kit
- Sửa tool: đổi version ở `kit/VERSION`, `README.md`, `SKILL.md`, `.claude-plugin/plugin.json`, `kit/AGENTS.md`, `docs/HANDOFF.md` → chạy `gmk.py selftest` → chạy `gmk.py version --write` cập nhật `kit/MANIFEST`.
- Mỗi lỗi tái hiện được phải kèm test hồi quy trong `selftest`.


<!-- moved from docs/HANDOFF.md §0 on 21/12 -->
## 0. KIỂM LẠI CHAT 18/12 (bàn giao cho agent sau; đọc trước khi làm tiếp)
Thang dừng dùng Claude, agent sau chỉ đọc git (không có memory của Claude). Nhánh: `feat/v1-kit-and-vstripx` = kit 0.16.31 (PR #3–#6 merge, CI xanh). PR #2 (nhánh này -> `main`) còn mở; `main` = `d6085a1`, cũ 147 commit, KHÔNG đụng.

**Việc chính theo STATE §1:** một kit tổng quát cho nhiều gear, không làm tay từng gear. Gợi ý CHƯA kiểm, không phải việc đã giao: tách dữ liệu từng gear (`*_gate`, `evidence`) khỏi kit lõi để gear mới không làm kit phình thêm (hiện `find`: 2 thư mục `*_gate` ở gốc, 113 thư mục tổng; con số "~176" Thang nói chơi). Không refactor khi Thang chưa giao. Trước khi chọn việc, đọc `docs/USER_PROMPTS.md` và STATE §6.

**Đã hoãn theo ý Thang (18/12), đừng tự khởi động lại:** chạy lại AB528 từ đầu bằng agent mới tinh; đọc nốt GroupDIY (dossier `gearmodkit/refs/groupdiy_dossier_20261218.md` chỉ đọc một phần: chưa đọc Calrec PQ 10, Neve Portico, DIY DUAL GE, [BUILD] The F, DB54, GSSL add-on, TG1 Zener, PYE, SB4000, STA Level); MP573 CPU (~92 %, Newton).

**Sự thật đã kiểm, giữ nguyên:**
1. Phép thử agent độc lập mới đạt MỘT PHẦN: agent AB528 đã đọc STATE + memory (không phải agent mới tinh), đo trên VM nhiễu 1,4-1,8x. "Tái lập giữa hai agent" là báo quá tay.
2. Chưa hết cỡ: MP573 ~92 % CPU; AB528 17-60 % CPU stereo 96k, CHƯA release (4 PROXY, lõi biến áp UTM2545/3523 không có dữ liệu, anchor 3/16, audit_diff 1,7 mV). Thiếu Windows/macOS/DAW/ABX (pluginval chỉ Linux). Woods/X8 TS500 chưa đóng (méo biến áp trầm đi ngược Woods, NMR ≤ -18 dB). A28-A30 chưa làm. SPICE card thiếu (BC560C/2N6491/Z5V1/LED) cần proxy cho phép onsemi.com + assets.nexperia.com, hoặc Thang tự tải. groupdiy.com bị proxy chặn qua curl, browser pane của app đọc được.
3. Nợ kit: `--config` bỏ qua `--set` toàn cục (thêm P1=1 vào từng config); thiếu hướng dẫn chọn V/FS trong tài liệu slim (một `--level` cho 18 gain config làm Z6k_G1 FAIL ở -50, dùng -40); nhãn "kept nonlinear (heard)" của os-pick gây hiểu nhầm; `compiler.py` của SAT và TS500 chưa vá STB_GNU_UNIQUE (không có block_probe nên rủi ro thấp); YAML tên bước CI không được chứa ": ".
4. Nhánh merge rồi, xoá được (proxy chặn xoá từ phiên Claude): `fix/ospick-bass-signal-0.16.29`, `fix/tblshare-rt-0.16.30`, `feat/preamp7t-port-table`.
5. Cách Thang làm việc: quyết và làm, không hỏi lại; CI xanh thì tự merge vào `feat/v1-kit-and-vstripx`, không xin duyệt; kết luận trước, ngắn, tiếng Việt, không nịnh; ít thread, ít token; không chạy lại full selftest khi CI xanh; không đề xuất đo máy thật.
6. Claude đã sai, đừng lặp: giả thuyết MP573 "clean" do -0,8 dBu (đã rút); đẩy việc Chrome sang máy Thang dù Thang cấm động vào máy; chồng chỉ thị lên thread Thang vừa thêm; tự chấm "hết cỡ" khi chưa đạt; mỗi gear làm xong lại để kit phình thêm.

