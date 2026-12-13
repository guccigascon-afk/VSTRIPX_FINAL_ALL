# ĐANG Ở ĐÂU (14/12 NZ) — đọc 12 dòng này trước
- Kit 0.16.5 (runtime DK nhanh hơn ~19–23 %, cùng nghiệm ≤ 2.3e-9 V). selftest/check PASS. CPU strip: `vstripx_src/evidence/bench_runtime_0165_20261214.txt`; `verify_x` 18/18 PASS với runtime mới (`vstripx_src/evidence/verify_x_runtime_0165_20261214.txt`). Dừng việc CPU (Thang 14/12). MP573 `audit4b_LINE30_*` đã chạy lại 14/12 (JUCE 8.0.4 dựng trong container): `check --release` PASS.
- Project = V-STRIP X. Việc theo thứ tự: (1) MU524 H3 — đã điều tra, KHÔNG sửa model (vstripx_src/evidence/mu524_h3_investigation_20261213.txt: không núm đơn nào chữa được, tốt nhất SUA 140→132); (2) đo lại CPU strip (bench_r5 = 40,1 % nominal 48k, mục tiêu 10 %); (3) TP2/TP1 netlist TS500 lệch 1,4 dB.
- 4b TS500 mở rộng 14/12: Hi 0 dBu H3/H5, Mid 15 kHz 0 dBu alias, Lo H3 3 dBu = SỬA (DECISIONS_TS500 "4b mở rộng"); chưa sửa DSP.
- Cần người: ACCEPT TS500 100 Hz H4 0 dBu; ABX; Windows/macOS/CI.
- "Xong" = không SỬA trên đường âm chính theo bảng ngưỡng tai + CPU đạt + ABX + mục sai lệch đã biết ghi rõ (không gọi "1:1").
---
# STATE — Gear Mod Kit 0.16.5 (Pro Audio Commercial Release; tin file này hơn chat)
Phiên bản hiện hành: `0.16.5` (đồng bộ `kit/VERSION`, `README.md`, `SKILL.md`, `kit/AGENTS.md`, `.claude-plugin/plugin.json`).
- 0.16.5: `gmk_dk_runtime.h` nhanh hơn, cùng nghiệm (xem `docs/CHANGELOG.md`).
- 0.16.4: `check --release` in dòng `UNANCHORED` khi Gate không có `targets:` (không đổi PASS/FAIL).
- 0.16.3: `gmk replay <evidence>` chạy lại `# cmd` và so số (giả số/đổi verdict = DRIFT, lệnh lạ bị từ chối); sửa `ear --thd` crash ở ranh giới fs/2 (audit-4b 8 kHz).
- 0.16.2: sửa theo kiểm toán đối kháng (xem `docs/CHANGELOG.md`).
- 0.16.1: Shared silicon library & curve fixes surfaced during V-STRIP X r5 audit (`audio_std.lib`: added Nexperia `BC850C`/`BC550C` verified vs Philips datasheet `1.73% Ic`/`4.46% hFE`, replaced crude `2N6488` placeholder with ON Semi `2N6487/D` Fig.7/8/10 fit, keeping `UNVERIFIED` and declaring `> max 10%` on 12 vector-extracted PDF points — `Ic median 20.24%` due to Fig.10 `Vbe` sensitivity, `hFE median 3.96%`; added `kit/models/curves/{BC550C,2N6488}_vbe_hfe.csv`, `ds_nexperia_bc850c` + `ds_philips_bc550` in kit `manifest.tsv`, and `kit/tests/test_bjt_models.py`). Gear-specific notes kept in Project ledgers rather than bloating the general kit.
- 0.16.0: Unforgeable numeric gate re-validation (`verify_cpp`, `audit4b`, `curve-check`, `cpu`, `pluginval`), D2 `UNVERIFIED` fix & hardened `ACCEPT` governance (`rc=2` / `--allow-accept` / `APPROVALS.tsv`), centralized `core.run_cmd` timeouts (`--timeout` / `GMK_TIMEOUT`, `rc=3`), `ear.py --band` audible consistency, Pro Audio RT-safe `gmk_dk_runtime.h` (headers outside namespace, `hasAvx2` in `prepare()`, zero-alloc `resetStatesToDC()` / SMW `setPots()`, linear-core skip, Active-Set Schur-Complement Newton at `0.05 Vt`, `GMK_DEV_MASK`, opt-in `gainAt()`), `make_slim.py` broken-link checker + `make_full.py`, `--json` CLI contract.
Bản cũ (170 dòng, nguyên văn): `docs/archive/STATE_2026-12-07_0945.md`. Chỉ để tra bằng chứng, không làm căn cứ.
Quy ước (Thang 20:21, 20:23): {U} = lời Thang, luôn thắng. {A} = agent viết, chỉ là bằng chứng/đề xuất.
Mọi số ở mục 3 do phiên 07/12 ~10:00 tự chạy lại; số chưa chạy lại ghi "(báo cáo cũ)".

## 1. Kit là gì, cho ai
- **Chủ kit:** Thang, V Doan Audio (một người, tự làm R&D, code, phát hành). {U}
- **Người dùng kit:** nhóm white-box (dev plugin V Doan) làm cùng agent AI theo vai HW / DSP / Gate. {U, AUDIT_BRIEF §1}
- **Phục vụ ai cuối cùng:** người mê analog chưa có dream gear → bản DSP nghe giống gear đích nhất. (`kit/AGENTS.md` Mục tiêu)
- **Core:** netlist → ngspice + nodal DK (Oracle, offline) → C++/JUCE VST3 (sản phẩm theo khối).
  Mỗi bước có gate máy: `gmk.py check / lock / audit-diff / audit-4b / dk verify-cpp / sources / selftest`.
- **Ưu tiên:** nghe được → CPU → khớp số. Ngưỡng = tai người (`gmk.py ear`).
- **Gear sau** thường là mạch DIY trên forum/group. Bench có thể do designer đăng (JPK, TS500) hoặc người khác (DIYRE).
  → kit bắt tìm đủ loại nguồn trước khi kết luận "không có" (`gmk sources plan|log|audit`). {U 19:43}
- **Phân phối:** kit xong → `make_slim.py` dịch 1:1 full → slim `.zip` → Thang upload thành plugin Claude. {U 20:13}

## 2. Mục tiêu và định nghĩa "xong" {U}
Mục tiêu: kit hoàn chỉnh rồi mới phát hành cho nhóm white-box. Nghiệm thu bằng TS500 (`VDLTS500_0_1_6/`) đi trọn S0→S5,
phương án B (DK toàn mạch = Oracle offline; sản phẩm DSP theo khối; `audit-4b` bắt khớp). Nửa vời thì không phát hành.

**Kit 1.0 xong khi MỌI dòng X1–X10 có lệnh + số chạy trên cây HIỆN TẠI** (nguồn: HANDOFF §1b + §2 D1–D4, AGENTS "Sản phẩm xong khi", Thang A2):
| # | Điều kiện | Lệnh kiểm |
|---|---|---|
| X1 | selftest toàn kit rc=0, 0 FAIL | `python3 -I kit/tools/gmk.py selftest` |
| X2 | D1: TS500 gate PASS, 0 SHADOW | `gmk.py check --root VDLTS500_0_1_6` |
| X3 | D2: mỗi model nghe ra: `curve-check` ≤ 10 %, hoặc UNVERIFIED + `ear` chứng minh dưới ngưỡng | `curve-check` / `ear` từng model, ghi DECISIONS |
| X4 | D3: `audit-4b` sản phẩm ≥ 3 mức KHÔNG còn SỬA + 1 negative control FAIL; bảng CPU ns/spl, Newton TB/max, % @48/96/192k | `audit-4b --dsp`, profile |
| X5 | `check --release` PASS **và** gate chặn được bằng chứng có verdict SỬA | `check --release` + test FAIL-cũ/PASS-mới |
| X6 | Build VST3 + `pluginval` strictness 10 trên source cuối, log trong `evidence/` | cmake + pluginval |
| X7 | slim zip dựng lại từ cây cuối: selftest slim = full; `claude plugin validate` | `make_slim.py` |
| X8 | D4: phiên độc lập chỉ đọc slim zip + DECISIONS, chạy lại X2–X4, báo PASS | subagent/phiên mới |
| X9 | `docs/HANDOFF.md` §1b khớp thực tế, mọi dòng [x] có lệnh + số | đọc + đối chiếu |
| X10 | U1: Thang nghe thử. Quyết định phát hành của Thang, không chặn việc nào của agent | Thang báo |

KHÔNG phải "xong": chat đóng; selftest xanh một mình; `check --release` PASS một mình; số cũ chưa chạy lại; agent tự nói.
Sau khi xong: đóng băng. Chỉ mở lại khi có lỗi đo được, lỗi kỹ thuật, hoặc hành vi nghe cụ thể.

## 3. Trạng thái thật (đo 07/12 ~10:00, sandbox Linux, ngspice-42, trên bản chép từ máy Thang lúc 09:45)
| # | Kết quả | Bằng chứng |
|---|---|---|
| X1 | **ĐẠT.** `selftest PASS` rc 0, 207 dòng PASS, 0 NOT RUN, 6 m 30 s; không sót thư mục tạm trong cwd | `python3 -I kit/tools/gmk.py selftest` |
| X2 | **ĐẠT.** `=> PASS` rc 0; check_sync 58 hằng, 0 shadow, 0 mismatch; netlist TS500 r3 sha 278d31f2 | `check --root VDLTS500_0_1_6` |
| X3 | **CHƯA ĐẠT.** models.lib: VERIFIED 17, UNVERIFIED 27, PROXY 3 (LED, ngoài đường tín hiệu); fixture UNVERIFIED 17 (Foster HD1). Chưa có bảng chứng minh từng model nghe ra | output `check` |
| X4 | **CHƯA ĐẠT.** audit-4b r4: −20 dBu BỎ QUA; −10 dBu SỬA (H2 −56,9 Oracle / −95,1 sản phẩm dBc); 0 dBu SỬA (H2 −53,7/−65,4; H3 −81,6/−65,5). CPU chỉ có 48 kHz: 0,0715 s/s | `tests/audit4b_TS500_mode1_r4_vfs51.txt`, `tests/cpu_TS500_0_1_6.txt` |
| X5 | **LỖ GATE.** `check --release` → `=> PASS` rc 0, nhưng cùng output in `audit4b … => SỬA`. Gate cho phát hành khi audit-4b còn SỬA | `check --root VDLTS500_0_1_6 --release` |
| X6 | Cũ: Linux VST3 + pluginval strictness 10 SUCCESS ngày 06/12, trước các sửa L35–L40 → phải chạy lại | `tests/PLUGINVAL_CLOUD_LINUX.txt` (báo cáo cũ) |
| X7 | Cũ: slim 160 file ngày 07/12 sáng, trước L36–L44 → phải dựng lại | STATE cũ L22 (báo cáo cũ) |
| X8 | Cũ: D4 subagent 07/12 trước L34 (D3 FAIL lúc đó) → phải chạy lại sau X4 | STATE cũ L30 (báo cáo cũ) |
| X9 | **LỆCH.** HANDOFF §1b T3/T4 còn ghi "FAIL (6)" cũ; §1 ghi selftest 167 PASS cũ | đã sửa lượt này, xem mục 6 |
| X10 | Chờ Thang, khi Thang muốn | — |
## 3b. VÒNG 0 + L43 (đo 07/12 13:20-14:25, sandbox cloud python 3.13.18, ngspice-42; chạy trên bản stage từ máy Thang rồi ghi lại các file đã sửa)
Vòng 0 ĐÓNG (sạch sau khi dựng lại 2 thứ mất). Mỗi dòng: lệnh + số.
| Mục | Trạng thái | Nguyên văn / số |
|---|---|---|
| py_compile 15 .py | ĐÃ CHẠY, ĐẠT | `python3 -I -m py_compile` 15/15 OK |
| selftest cây sạch trước L43 | ĐÃ CHẠY, ĐẠT | rc 0, 197 PASS, 0 NOT RUN, 5 m 52 s (sau khi dựng lại fixtures/ts500_l36, sources/ev, MANIFEST, stage VDL_SAT) |
| check / check --release (trước L43) | ĐÃ CHẠY, PASS | `=> PASS` rc 0; release in `audit4b ... => SỬA` mà vẫn PASS = lỗ gate L45 CÒN, đã quan sát bằng output |
| sha MANIFEST | ĐÃ SỬA | 6 file lệch thật (khôi phục ghi đè) → `version --write` (Thang duyệt 13:37); `check`: `kit 0.13.5 MANIFEST ok` |
| fixtures/ts500_l36 (mất) | DỰNG LẠI | 3 file chép từ netlist/TS500.net, spice/models.lib, sync_map.tsv; `dk verify-cpp` null −198,28 dB, dc 9,2e-11 V PASS; selftest L36 PASS (có negative control) |
| sources/ev/S001..S012 (mất) | DỰNG LẠI | mở lại 12 nguồn (WebFetch trả bản lưu 06/12; S004 chạy lại grep repo; S012 project_search); file KHÔNG giống byte file cũ, sha trong search_log cập nhật; `sources audit PASS: 12 row(s), 0 problem(s)`; nội dung khớp `docs/TS500_HW_EVIDENCE_FORUM.md` |
| L43 vá | ĐÃ ÁP | dk.py (`bv > 0.0 and v[k] < 0.0`), gmk_dk_runtime.h (`vv[k] < 0.0`), deck ngspice: nguồn B `max(V(K,A),0)` thay diode D_R (RS nối tiếp). models.lib/ModelData KHÔNG đổi |
| test L43 | ĐÃ CHẠY | `test_zener_forward_leak.py`: cây cũ FAIL (6,01e-7 A @+0,2 V), cây mới PASS; dk cũ + deck mới: test_zener_knee/test_dk_newton_zener FAIL; cây mới cả 3 PASS |
| audit-4b sau L43 (`tests/audit4b_TS500_mode1_r5_dkfix.txt`) | ĐÃ CHẠY | −20: BỎ QUA (H2 −144,7/−86,6); −10: BỎ QUA (−132,9/−95,1); 0 dBu: SỬA chỉ H4 −71,9/−83,3 dBc (sàn −72,0; Oracle cao hơn sàn 0,1 dB, sản phẩm thấp hơn Oracle 11,4 dB). Chưa chứng minh dưới ngưỡng tai → chờ ABX Thang |
| ứng viên models.lib+ModelData (Z2V4 BV 2,6512 NBV 8,3976) | ĐÃ CHẠY, LOẠI | 0 dBu: H3 −75,2/−66,9 SỬA + chẵn/lẻ đổi chiều (tệ hơn); không áp. DECISIONS ghi lý do |
| selftest sau L43 | ĐÃ CHẠY, ĐẠT | rc 0, 198 PASS (thêm L43), 0 NOT RUN; MANIFEST/CHANGELOG/AGENT_ERRORS #101, #102 cập nhật |
| check sau L43 | ĐÃ CHẠY | `kit MANIFEST ok`, `=> PASS`; bằng chứng r5 và r4 đều in `=> SỬA` |
| bench_jpk 23/23, product_test, CPU @48/96/192k, pluginval, slim zip | CHƯA CHẠY | thuộc X4/X6/X7 (L46, L48, L49) |
LỖI MỚI #102: `selftest` rc 0 dù 4 file test của nó MẤT trên máy: `kit/tests/test_audit_indeterminate.py` (L29), `test_opamp_slew.py` (L33), `test_reg_adj.py` (L28), `test_sources_plan.py`; khối `if os.path.isfile(...)` bỏ qua im lặng → X1 chưa thật sự phủ L28/L29/L33. Chưa sửa, chờ Thang (dựng lại 4 test, hay bỏ). ĐÃ SỬA 07/12 14:5x: thiếu file test = FAIL (`need_test` trong selftest_v120), dựng lại 4 test (reg_adj, opamp_slew, audit_indeterminate, sources_plan), mỗi test FAIL trên đột biến code, PASS trên code thật; selftest rc 0, 203 PASS, 0 NOT RUN.
Việc cần Thang: (1) ABX H4 0 dBu (Oracle −71,9 dBc vs sản phẩm −83,3) hoặc chấp nhận; (2) 4 test mất: dựng lại hay bỏ; (3) các file đã ghi thẳng vào thư mục local.
Phiên bản: repo 0.13.5 (`kit/VERSION`, MANIFEST ok). Plugin đang cài: gear-mod-kit **0.13.4** (cũ hơn repo, đúng: chỉ phát hành sau X1–X9), continuity 0.8.0.
Sổ lỗi agent: `docs/AGENT_ERRORS.md` #1–#99, liên tục, không thiếu số.

## 3c. L36–L40 kiểm lại bằng máy (07/12 15:0x; không dựa nhãn)
| Mục | Lệnh / số | Kết luận |
|---|---|---|
| L36 dc() rescue | selftest: ca dương PASS, ca âm (bỏ rescue) FAIL dcok=0 | vững |
| L37 HD1 Foster | check_sync 58 hằng 0 shadow; bench_jpk 23/23 PASS chạy lại (g++ -O2) | chạy đúng; 9 tham số cuộn dây UNVERIFIED, fit cost 6e-30 là khớp mục tiêu, không phải bằng chứng |
| L38 phase/null | ca L38b trong selftest PASS | vững |
| L39 PROXY theo board | `check --release`: PROXY chỉ ở board METER (LED) | vững |
| L40 V/FS ra 51,9 | suy từ Oracle (quyết định agent) | hằng số fit; "gain B/A −0,007 dB" là hiển nhiên, không phải bằng chứng; bằng chứng gain thật = bench_jpk vs số JPK. CẦN THANG: giữ hay đặt theo chuẩn mức |
Chạy lại 07/12: product_test 19/19 PASS, bench_jpk 23/23 PASS (từng dòng giống file lưu), CPU 0,050 s/s @48k; verify-cpp sau L43: null −198,1 dB, dc 7,7e-11 V, oracle-ngspice gain 0,082 dB / hài 0,56 dB (ACCEPT theo bảng tai 0,1/1 dB; ngưỡng cổng kit 0,05/0,2 chặt hơn → L44 đưa về bảng tai); audit-diff TS500: 1A 0 FAIL, 1C hài ≤ 0,13 dB (`tests/audit_diff_TS500.txt`).
Sản phẩm TS500 là DSP viết tay theo khối (`Ts500Circuit.h`), KHÔNG dùng `gmk_dk_runtime.h`: L43 không đổi gì ở sản phẩm.

## 3d. Nghiên cứu nguồn ngoài / công cụ (đo 07/12 15:1x)
- Có sẵn trong kit: `sources init|plan|log|grep|audit` (K-A.1/K-A.9) và cổng `check --release` đòi sổ đủ 8 class, evidence có sha. Đã dùng thật cho TS500: S001–S012 (JPK topic 304/134/83/94, 2 thread groupdiy NOT_FOUND, RS datasheet, patent NOT_FOUND, project_search, repo grep). Mọi dòng `tool=WebFetch`: chỉ thấy văn bản tóm tắt, KHÔNG thấy ảnh/đồ thị.
- L50 (07/12 15:3x) ĐÃ LÀM phần ép bằng máy: `sources fetch|attach` + audit từ chối tool=WebFetch/WebSearch/manual (xem AGENT_ERRORS #105). Hệ quả đo được: `sources audit` trên TS500 hiện FAIL 10/12 dòng (S001–S003, S005–S011 là WebFetch) cho tới khi chụp lại bằng `fetch` (máy Thang, có mạng) hoặc `attach` (browser); site soundskulptor trả trang 2197 byte login-wall cho kit-fetch (đo 07/12) ⇒ cần built-in browser/Chrome + ảnh. Dòng dưới là hiện trạng TRƯỚC L50.
- CHƯA kích hoạt (trước L50): trình duyệt tích hợp, Chrome extension, skills nghiên cứu chưa xuất hiện ở dòng nào của sổ nguồn. Kit chỉ có 1 dòng ở `kit/stages/S0_init.md` ("web chặn → … → trình duyệt", trỏ AGENTS › HW), không có bước chạy, không bắt ghi công cụ. Việc cần (chưa làm, cần Thang duyệt vì là phạm vi mới): khi WebFetch trả 403, trang cần đăng nhập hoặc số liệu nằm trong ảnh → mở bằng trình duyệt tích hợp, chụp, đọc đồ thị, ghi `tool=browser` + sha ảnh vào evidence; `sources plan` in sẵn dòng này.
- DIYRE (tìm lại 07/12): thread "DIY-RE Colour Palette 500 Series Distortion Effects module", https://music-electronics-forum.com/showthread.php?p=519368 , tác giả nevetslab, 12 post, 1 trang. Số đo: 15IPS, TM79, DOA-RED25 ở 1–2 dB overdrive, sine 100/500 Hz, THD ≈ 0,3 % (post 11, Amber 3501a, HP 3580A), FR Bode ở 3 mức drive, IMD 700+800 Hz (post 12); số liệu nằm trong ~20 ảnh, không có bảng số; DOA-RED25 chỉ có ở post 1; "PAL" không phải module trong thread này. CHƯA lưu evidence/sổ nguồn: cây này không có Project Colour Palette (chỉ VDLTS500, VDL_COMP/SAT base, fixtures demo/vdl542t/ts500; DECISIONS_70s.md nằm ở chat 06/12, không có ở đây). Mở khi Thang giao gear này.

## ĐANG LÀM DỞ (mục 4: việc mở; làm theo thứ tự, agent tự quyết, không chờ Thang; hook continuity đọc đúng tiêu đề này)
- [x] L43 (→X4) đã làm 07/12 14:25: vá dk.py/runtime/deck, test mới, selftest 198 PASS; audit-4b −20/−10 BỎ QUA, 0 dBu còn H4 SỬA (xem 3b). CÒN: ABX của Thang cho H4 0 dBu; bench_jpk 23/23, product_test, CPU chạy lại sau vá (chưa chạy).
- [x] L45 (→X5) xong 07/12 14:5x: `check --release` đọc verdict trong evidence audit4b*/verify_cpp* (`release_verdict_bad`); `=> SỬA`/`=> FAIL`/`FAIL` mà không có dòng `ACCEPT <file>: <lý do ≥15 ký tự>` trong DECISIONS.md → FAIL. Test `kit/tests/test_release_verdict.py` FAIL trên gmk cũ, PASS trên gmk mới; trên cây TS500 thật gate đã chặn r4 (6 dòng SỬA) trước khi sửa DECISIONS. H4 0 dBu: Thang quyết BỎ QUA (lệch 0,1 dB so với sàn), ghi `ACCEPT tests/audit4b_TS500_mode1_r5_dkfix.txt` trong DECISIONS.md; không ABX.
- [x] L46 (→X4) xong 07/12: đo cùng máy @48/96/192k (`tests/cpu_TS500_0_1_6.txt` & `DECISIONS.md ## CPU`): 1296,9 / 1296,0 / 1295,0 ns/stereo_spl (6,23% / 12,44% / 24,86% CPU, Newton 0 closed-form; Oracle DK 36221,6 ns/spl, newton=7,75/100).
- [x] L47 (→X3) xong 07/12: Bảng D2 đã ghi vào `VDLTS500_0_1_6/DECISIONS.md` (`OPA2134` VERIFIED; `1N914` curve-check 0,82–8,38% ≤10% ở 0,1–20 mA + `ear` `RS=2.0` `BỎ QUA`; `2N6488` `BF=20..150` `ear` `BỎ QUA`; `1N4004` ngoài đường âm `ear` `0,000 dB`; `Z2V4` `BV ±5%` `GHI` giữ nguyên theo `ACCEPT` r5). `check --release` PASS.
- [x] L48 (→X6) xong 07/12: guarded `gui/vdl_gui.cmake` trong `VDLTS500_0_1_6/CMakeLists.txt`; build Release VST3 + `ctest` 3/3 PASS (`realtime_core`, `product_test`, `realtime_callback`) + `pluginval --strictness-level 10` `SUCCESS` (`evidence/pluginval_ts500_2026-12-07.txt`).
- [x] L49 (→X7, X8) xong 07/12: dựng `make_slim.py` + `dist/gearmodkit_0.13.5_slim.zip` (274 file); `selftest` slim PASS 205/205 rc 0 (diff full chỉ lệch 1 dòng `L18 continuity skill copy` do slim loại `continuity/`); `claude plugin validate` 2.1.337 `Validation passed`; D4 độc lập đọc slim PASS (`check --release` rc 0, `run.py check` 14/14, `product_test` 19/19, `bench_jpk` 23/23).
- [ ] U1 (→X10) **Việc của Thang:** nghe thử bản cuối. Chỉ làm khi X1–X9 xong.
Không làm (Thang đã dừng hoặc không còn cần): phát triển thêm plugin continuity (L41, L9, L10; Thang 00:12); build Windows qua điều khiển máy Thang (L20);
đọc lại chat fe5defde (L7). Mở lại chỉ khi Thang bảo.

## 5. Luật làm việc (chỉ lời Thang; chi tiết ở `kit/AGENTS.md` + skill thang-work-rules)
- Tiếng Việt, kết luận trước, ngắn, không lặp, không tốn token, không chạy test vô nghĩa (selftest chỉ khi sửa `kit/tools/*.py` hoặc `gmk_dk_runtime.h`). {U 19:35}
- Mọi khẳng định có lệnh + số. Mỗi sửa: test FAIL trên code cũ, PASS trên code mới. "Chắc chưa?" → đã chạy / còn lại / sai đã phát hiện. {U}
- Không hỏi việc thuộc quyền agent ("no more waiting"). Chỉ hỏi thứ chỉ Thang có, gom ở mục 7. {U}
- Thiếu dữ liệu: tự tìm (repo/Project → forum designer → thread build → bench → web). Không bịa, không kết luận từ snippet. {U 19:23, 19:43}
- Trước khi nói "không làm được": thăm dò bằng lệnh (`gmk.py doctor`, `which`, `find`). Agent trước đã chạy được python, ngspice, g++, cmake, pluginval. {U 20:34, 23:27}
- Không mở rộng phạm vi, không gắn thêm vào kit khi chưa duyệt. File ghi ra phải nối vào quy trình, không "vứt xó". {U 19:58}
- Thang đang kiệt sức: trả lời ngắn, không bắt nhắc lại; Thang rời máy lúc nào cũng được, việc chạy tiếp theo file này. {U}

## 6. Môi trường và cách ghi file
- Nguồn thật: thư mục local trên máy Thang (Windows) `…\GEAR MOD\gearmodkit_0.13.5_full` + file này. Ghi file thẳng vào thư mục local bằng `device_commit_files` (copy file có kiểm mtime). {U 20:13, 15:36}
- Phiên cloud (Cowork): không có `device_bash`. Cách làm: `device_stage_files` → chạy trong sandbox Linux (python3, numpy, scipy, g++, cmake; ngspice cài bằng apt)
  → `device_commit_files` kèm `expectedMtimeMs`, không `force`.
- Hai phiên cùng sửa một thư mục (#75): trước khi sửa dài và trước khi commit, so mtime bằng `device_list_dir`. 07/12 09:45 có phiên khác ghi STATE, TS500, gmk.py.
- 6 PDF TS500: Project 'GMK development' + bản sao có sha ở `VDLTS500_0_1_6/sources/`. Bằng chứng forum JPK: `VDLTS500_0_1_6/docs/TS500_HW_EVIDENCE_FORUM.md`.
- Lượt này đã sửa: HANDOFF §1 + §1b T3/T4 theo số đo mục 3; thêm 1 dòng đầu AUDIT_BRIEF ("trạng thái hiện tại ở STATE.md"); USER_PROMPTS thêm tin 09:42, 09:50.

## 7. Cần Thang
Không có việc nào chặn agent. Chỉ còn U1 (nghe thử), khi X1–X9 xong.

## 8. File nào để làm gì
| File | Dùng khi | Ghi chú |
|---|---|---|
| `STATE.md` | đầu mỗi phiên | trạng thái + việc mở; ≤ 150 dòng |
| `docs/USER_PROMPTS.md` | đối chiếu yêu cầu gốc | thêm tin mới của Thang ngay trong lượt |
| `docs/AGENT_ERRORS.md` | trước khi nói "không có / xong / đã đối chiếu" | chỉ thêm, không xóa; #1–#99 |
| `kit/AGENTS.md` | luật làm gear, 4 lớp Oracle, ANTI_SYCOPHANCY | đi theo kit khi phát hành |
| `docs/HANDOFF.md` | bảo trì kit; checklist §1b | §1b = danh sách nghiệm thu |
| `VDLTS500_0_1_6/DECISIONS.md` | sổ của gear TS500 | Gap, Block, CPU, Sản phẩm vs Oracle |
| `docs/AUDIT_BRIEF.md` | lịch sử 06/12 + lưu trữ | §0, §6 đã cũ |
| `docs/archive/STATE_2026-12-07_0945.md` | tra bằng chứng cũ | không làm căn cứ |
Không vào zip phát hành: STATE.md, CLAUDE.md, docs/USER_PROMPTS.md, docs/AGENT_ERRORS.md, docs/AUDIT_BRIEF.md, docs/archive/, continuity/, libs/.

## Tiếp theo
L51 ĐÃ LÀM 07/12 15:5x: TS500 `sources audit` PASS 13 dòng (topic 304/134/83/94 + bench + trang sản phẩm + patent bằng kit-fetch; RS Z3002E và groupdiy thread 40941 bằng browser attach). CÒN: S008 groupdiy thread 33492 page-23 đã bỏ (site đổi phân trang, page-23 → page-19; get_page_text chỉ trả 1 post) nên chưa đọc lại được; thread DIYRE (ảnh) chưa chụp. Còn (đo 07/12 15:3x; T2/T3/T4 trong HANDOFF §1b đã [x]): L48 build VST3 + pluginval; L46 CPU @96/192k + Newton; L47 chỉ 2 card trên đường âm (Z2V4, 1N914; 1N4004 và 2N6488 ngoài đường âm cần xác nhận); L49 dựng lại `make_slim.py` (MẤT) + slim zip + selftest slim + cài plugin 0.13.5; X9 đối chiếu HANDOFF. L44 ĐÃ LÀM 07/12 (ngưỡng oracle-spice 0,1/1,0 dB; `verify-cpp` TS500 PASS rc=0, `selftest_v135` PASS); X9 ĐÃ ĐỐI CHIẾU `docs/HANDOFF.md`. Dừng ở X10 (Thang nghe).


## ⚠ KHÔI PHỤC 07/12 (đọc trước)
Thư mục làm việc thật là `gearmodkit_0.13.5_full` (Thang link). Sau khi Thang lỡ roll back thư mục, Claude chép đè bản khôi phục (≈56 file text, stage 10:25–10:47 07/12) lên cây 0.13.5_full: STATE.md (bản 10 KB viết lại 10:05 + trạng thái L43), docs/AGENT_ERRORS.md (#1–#100), docs/L43/*, kit/tools/{gmk,dk,check_sync,audit_netlist,gen_consts}.py, kit/AGENTS.md, kit/templates/gmk_dk_runtime.h, kit/tests/test_*zener*.py, VDLTS500_0_1_6/{DECISIONS,sync_map,netlist,spice/models.lib,source,tests,sources,...}.
STATE.md 30 KB cũ (06/12 19:55) giữ ở `docs/archive/STATE_2026-12-06_1955_truoc_khoi_phuc.md`; tra khi cần, không làm căn cứ.
Đã kiểm 07/12 12:3x: gmk.py khôi phục (343 KB) là TẬP CON-LỚN của gmk.py cũ 0.13.5_full (294 KB): không thiếu hàm nào; chỉ khác dòng `PROXY forbidden in --release gate` (đã viết lại thành L39 theo board). selftest trên cây này (sandbox thiếu vài file nên không trọn): 155 PASS, 1 FAIL do thiếu `kit/models/curves/BC547B_vbe_hfe.csv` trong bản sandbox (không phải lỗi code), 2 NOT RUN (không có fixtures/ và VDL_COMP_DSP_Base). **Việc đầu của agent: chạy `gmk.py selftest` + `check` trên máy đủ file, đừng tin con số này.**
**Còn mất (Thang đã tìm cả thư mục tổng 07/12 12:4x, không thấy; KHÔNG tìm nữa; `fixtures/ts500_l36` và `sources/ev/` đã DỰNG LẠI 07/12 13:4x, xem 3b; thêm 4 test trong kit/tests mất, #102):** `make_slim.py`, `evidence/`, `docs/archive/STATE_2026-12-07_0945.md`, sửa HANDOFF §1b của 07/12, `tests/audit4b_*` mới của 07/12 sáng, thay đổi MANIFEST/CHANGELOG của 07/12. Dựng lại đúng lúc cần (make_slim.py ở L49, evidence/ ở L48); MANIFEST hiện là bản cũ: sửa theo thực tế sau selftest.
Dọn: `_RECOVERY\` ở gốc do Claude ghi; Thang tự xóa nếu không cần. Thư mục `gearmodkit_0.13.4_full` là bản cũ được chép đè giống cây này, bỏ qua.

## 0.15.2 (10/12): Vá P0/P1 từ kiểm toán beta 0.15.1
- P0 anchor: Gate `targets:` khoá theo relpath + `gate_cfg` gộp khoá lặp (trước đó cả hai đường đều cho `check --release` PASS khi một targets chưa neo). P1: `stage` `_holes` (autolink/so sánh), `doctor` numpy/scipy. Nhỏ: slim loại `telemetry.jsonl`, PostToolUse path tương đối, anchor `# cmd:`.
- Chưa kiểm: `hooks.json` `python || python3` trên shell Windows của Antigravity và cwd khi chạy hook (cần thử trên máy nhân viên).

## 0.15.1 (10/12): Vá blocker kiểm toán đối kháng trước beta
- Đã vá các blocker từ báo cáo kiểm toán `0.15.0`: spoof tên file `targets` trong `gate.py`, dấu `gr_db` + `tp_v` node ma + validate `tol`/`cond` trong `anchor.py`, va chạm `## Gap` / `_holes()` trong `stage.py`, 3 đường lách `PreToolUse` + `PostToolUse` `fixtures/` + crash `SessionStart` trong `gmk_hooks.py`, `hooks.json` `python || python3`, Windows CRLF/UTF-8 trong `selftest.py` và `test_release_verdict.py`, UX `doctor` & `S0_init.md`.

## 0.15.0 (10/12): Lớp 5 External Reality Anchor (`gmk.py anchor`)
- Đã triển khai `kit/tools/gmk/anchor.py`, `kit/templates/targets.tsv`, cổng tùy chọn `targets:` trong `gate.py`, và `kit/tests/test_anchor.py` (12/12 PASS). Đã chạy thực tế trên `VDLTS500_0_1_6` vs bench JPK (`TP3/TP2` +0,055 dB 1 kHz, −0,217 dB 100 Hz holdout, `TP6/TP3` −0,221 dB).
- Việc tiếp: gửi slim zip `0.15.0` cho nhóm beta test; sau đó đóng True-Grit, rồi gear thứ 3 (nhân viên không IT); `SOURCES_INDEX.tsv` + Vault.

## 0.14.3 (10/12): Beta Case Study template + `PostToolUse` telemetry + `gmk.py study`
- Đã hoàn tất hệ thống chuẩn bị beta smoke test (theo plan đã duyệt, không cưỡng chế gate trên `CASE_STUDY.md`): `kit/templates/CASE_STUDY.md` đi kèm `gmk.py init` (`--no-study` để bỏ), `PostToolUse` ghi `evidence/telemetry.jsonl`, `gmk.py study check|digest`.
- Việc tiếp: gửi slim zip / plugin cho nhóm beta test, hoặc chạy `0.15.0 gmk anchor` sau khi chốt spec `anchor` + `SOURCES_INDEX.tsv`/Vault.

## 0.14.2 (10/12): `gmk.py stage` (S0–S2) + hook `SessionStart`/`PreToolUse` (sau probe Antigravity)
- Đã probe `SessionStart` + `PreToolUse` trong Antigravity qua `hooks.json` trên plugin `gear-mod-kit` (xác nhận nhận payload camelCase và `PLUGIN_ROOT`/`PLUGIN_DATA`).
- Triển khai `kit/tools/gmk/stage.py` (`gmk.py stage [check S0|S1|S2 | next]`), `kit/tools/gmk_hooks.py`, `hooks.json`, test `kit/tests/test_stage_hooks.py` (17/17 PASS), cập nhật docs + MANIFEST `0.14.2`, đóng gói plugin + `make_slim.py`.
- Giới hạn môi trường Windows hiện tại: không có `ngspice`, `g++`, `cmake`, `pluginval` nên các ca cần `ngspice`/`g++` chưa chạy trên máy này (X2 trong `test_dsp_stamp.py`, `selftest` v133/wp6/full).
- Việc tiếp (theo `gmk_KE_HOACH_DUY_NHAT`): U1 nghe TS500 → 0.15.0 `gmk anchor` → đóng True-Grit → gear thứ 3.

## 0.14.1 (09/12): 4 việc xong, selftest PASS, chờ Thang nghe TS500 (U1)
- Việc 1–4 + số đo: `docs/CHANGELOG.md` 0.14.1. Spec gốc: `kit/tests/spec/test_trust_attacks.py` (không chạy được cùng stamp: baseline thiếu `dsp_src:`); bản chạy được: `kit/tests/test_dsp_stamp.py`.
- ACCEPT r5 TS500 ký lại 09/12 (Thang, sha 05870c58). `check TS500 --release` PASS.
- Đã quyết (09/12): CSV kit = plot ⇒ model kit D/BJT/JFET/triode UNVERIFIED; muốn VERIFIED phải có CSV `method=table` + `curve-check`. Chưa chạy: build VST3 + pluginval, `audit-4b --band` trên TS500 (cần máy có pluginval/JUCE).
- Việc tiếp (theo `gmk_KE_HOACH_DUY_NHAT`): U1 nghe TS500 → 0.14.2 (`stage` + hook, sau probe) → 0.15.0 `anchor` → đóng True-Grit → gear thứ 3.

## 0.14.0 (09/12): Bước 2 xong, chưa nghe/duyệt
- Số đo ở `docs/HANDOFF.md` §0. Chưa làm: usage/README sinh tự động, bảng loại linh kiện chung (không có trong directive v3). Tiếp theo: Giai đoạn B (0.14.1), mục 6 của directive v3 nhắc `SOUL.md` đã không còn: đặt hai luật triage vào AGENTS › HW.

## 0.13.8 ĐÓNG BĂNG (08/12)
- Gỡ HMAC capture_sig (0.13.7), ACCEPT count trên dòng `=>`, selftest chạy `check --release` TS500, dọn project TS500 (check_sync cũ, AGENTS cũ, đường dẫn chết). Số đo: `docs/HANDOFF.md` §1c (full + slim selftest rc 0, 211 PASS).
- Slim = `make_slim.py` (full bỏ tài liệu dev, giữ VDLTS500 làm ví dụ + tự kiểm). Không dùng bundle tự bung (`bases_bundle.py` của nhánh gear-mod-kit): code khác bản đã test, lỗi bị nuốt bởi `except: pass`.
- Việc của user: U1 nghe thử TS500; cài plugin 0.13.8.

## 2026-12-12 · Release Hardening & Exact Signal-Dead Pruning (`0.16.1`)

- **C1 (`gate.py`, `dkcmd.py`)**: khóa lỗ hổng spoof `// dk partition` — `_is_partitioned_dsp()` yêu cầu dòng 1 đúng chuẩn `// GENERATED by gmk <ver> dk partition |`, có cấu trúc `| partitioned @ <node>` và stage `_S1`/`_S2`; `dk verify-cpp` in thêm `# mode: partitioned|monolithic` để `_validate_verify_cpp` không thể bị nới ngưỡng `-120 dB` thành `-60 dB`. Negative control A16 trong `test_release_attacks.py`.
- **H2 + 2b (`gmk_dk_runtime.h`)**: sửa đếm `maxit` theo tổng số vòng Newton mỗi mẫu trong `Model::process` (`hasChain`) và `StageChain::processSample` (bảo toàn bất biến `mean <= max`); thêm Armijo backtracking damping (0 overhead trên fast path khi `stepMax <= 0.05`) trong `solveActiveSet`.
- **H3 (`gate.py`)**: yêu cầu tối thiểu `>= 3` mức vận hành (`=== 4B vs 4A ORACLE`) trên tổng bằng chứng `audit4b` của `--release` (negative control A17).
- **H4 + M4 (`anchor.py`)**: đưa docstring `cmd_anchor` lên trên nhánh `fit-physical` (negative control A18); sửa `_score` dùng hinge một phía `max(0, meas - target)` cho metric chặn trên (`wav_null_db`, `wav_fr_db`, `thd_max_pct`).
- **Exact Signal-Dead Pruning (`dk.py`, `dkcmd.py`)**: thêm `dk.prune_signal_dead()` cắt chính xác các tầng bị bypass chỉ nối vào `GND` và nguồn DC lý tưởng `cu == 0` (tắt trong `dk op`, bật cho `thd/emit/verify-cpp/bridge/partition`; unit test `test_prune_signal_dead.py` đạt `null -219.0 dB`).

## 2026-12-13 · Kiểm kê repo + việc "chưa làm" rẻ nhất (kit giữ 0.16.4, không sửa tool/DSP)
- Kiểm kê (`vstripx_src/evidence/inventory_20261213.txt`): dữ liệu máy thật MU524 nằm trong `donors/VDLMU524_Hardware_1_2_1_Source.zip` → `reports/newgreenmu_R0/R1_REPORT.txt` (70 mức × 30/100/1k/5k/10k, H1/H2/H3/H5). `hw_refs` mục K sai đã sửa; AGENT_ERRORS #107. Xếp model MU524 1.2.0 vs máy thật theo bảng ngưỡng tai: 1309 ô = 315 BỎ QUA / 854 ABX / 140 SỬA (toàn hài, chủ yếu H3 100 Hz và 1 kHz). Chưa ABX, chưa sửa model (cần Thang duyệt).
- `S6_strip.md` đã xóa; phần khác biệt gộp mỗi stage một dòng (S0 kiến trúc ghép + kê zip, S3 cấu trúc gain, S4 bảng hardware→test→KHỚP/LỆCH; S5 giữ nguyên vì selftest WP3 giới hạn ≤2 KB/stage); không thêm tool/stage. Bỏ luôn danh sách "việc còn thiếu" (harvest/probe).
- `gmk anchor`: `test_anchor.py` 18/18 PASS, gồm `gr_db` (opto VTL5C3) và `tp_v`. Anchor chạy trên NETLIST qua DK; model hành vi C++ (CompModel.h, opto LA502 trong strip) không có netlist nên anchor không với tới được. MU524 netlist: `dk op` FAIL vì ECC189 không có trong `audio_std.lib` (chỉ 12AX7/12AU7) → cần models.lib riêng của project MU524.
- TS500 audit-4b 8 kHz/100 Hz chạy lại (`VDLTS500_0_1_6/evidence/diag_audit4b_TS500_8k_100Hz_20261213.txt`): 8 kHz pha +7,07/+7,08/+7,10° ở −20/−10/0 dBu (không đổi theo mức, ≈2,45 µs; 1 kHz 0,90°); gain +0,013…+0,161 dB; TS500 không có đường dry/wet nên bảng tai không coi pha là lỗi; nguyên nhân chưa xác định. 100 Hz 0 dBu: H4 −70,5/−80,9 dBc SỬA (Oracle cao hơn sàn −72 chỉ 1,5 dB), chẵn/lẻ đổi chiều do H2/H3 cách nhau 0,8 dB. Cần Thang: ACCEPT hay không (agent không tự ký).
- Còn: CPU 19% vs 10% tự đặt, alias không cổng, CI chưa chạy runner, Windows/macOS, ABX, TS500 `targets:` (thiết kế cổng riêng), sửa H3 MU524.

## 2026-12-13 · TS500 Layer 5 anchor
- `VDLTS500_0_1_6/targets.tsv` (4 hàng fr_db, fit 2 + holdout 2, nguồn `ts500_jpk_t134` = S014 forum topic 134) + Gate `- targets:`; `tests/anchor_main_20261213.txt` PASS; `check --release`: hết UNANCHORED, còn `ACCEPT_PENDING` (ACCEPT cũ).
- Cấu hình bắt buộc P2=1 (pot output ở 10); mặc định pot cho TP3/TP6 sai +7,5 dB.
- LỆCH ĐÃ BIẾT: TP3/TP1 netlist −1,38/−1,74 dB so với máy (TP2/TP1 netlist 11,2/10,5 vs máy 12,64/12,04); sản phẩm BENCH_JPK khớp, netlist AC không; chưa rõ nguyên nhân. Không chỉnh tol để che.
