# Case Study — Sound Skulptor MP573 (donor) → preamp kiểu 1073 cho V-STRIP X

> Beta kit 0.15.2 chạy trên project đang dở (golden + 2 block + DSP 4a/4b làm bằng kit 0.8–0.10). Không chép bảng số của `DECISIONS_MP573.md`.

## 0. Phiên & Môi trường
- Tester / Vai: Claude (agent) cho Thang, full (HW migrate → DSP audit), 2026-12-10.
- Môi trường (`gmk.py doctor`, `evidence/probe_2026-12-10.txt`): Windows 11, python 3.12.10 + numpy/scipy OK; ngspice, g++, cmake, pluginval MISSING theo doctor. Thực tế máy có MSVC 18 + cmake trong Visual Studio + JUCE ở `C:\JUCE`, doctor không thấy. Trong phiên đã cài ngspice 47 (`%USERPROFILE%\tools\ngspice47`, dùng bản console `ngspice_con` đổi tên), pluginval (`%USERPROFILE%\tools\pluginval`), g++ 16.2 WinLibs (winget); chạy kit qua junction `C:\vsx` (không dấu cách) + `python -X utf8`.
- Mục tiêu 1 câu: preamp MP573 (Neve 1073-style) làm khối A của V-STRIP X; đạt = gate PASS, 4b vs oracle dưới ngưỡng tai ở ≥ 3 mức + aliasing 15 kHz, CPU đo, VST3 + pluginval.

## S0 — Khởi tạo & Bản đồ linh hồn
- **Tư duy chọn hướng:** donor MP573 đã chốt từ Plan v2/v3 (schematic + partslist + setup guide đầy đủ, topology 1073). Không chọn lại.
- **Nguồn tìm & kẹt:** 4 PDF Sound Skulptor + Cordell-Models.txt có sẵn trên máy, `sources add` chạy trơn (5 mục, PASS). Card hãng 2N6488/BC550C vẫn 403 từ phiên trước; không thử lại.
- **Suýt sót / Ma sát kit:** (1) Project cũ không có `sources/manifest.tsv`, Sound brief, Bản đồ linh hồn → `stage` FAIL S0 dù project đã ở S3; không có lệnh migrate cho project 0.8–0.10. (2) `sources add` ghi đường dẫn tương đối ra ngoài Project (`../../SoundSkulptor…`): bản copy cloud `/mnt/project-files/vstripx` sẽ FAIL sha. (3) `.lib` cũ không có nhãn `* gmk:` → phải gắn tay rồi `dk match` lại; nhãn mới làm đổi sha `models_dk.lib` (7a3656f4 → 4a7b9c6a) nên header DSP cũ thành STALE dù tham số trùng 100 %. (4) `stage`/`study` không tìm `docs/DECISIONS_*.md` nếu thiếu `--decisions`; `study` không có `--decisions`, chỉ tìm `CASE_STUDY.md` ở root. (5) `python3 -I` trong AGENTS/README chạy không được trên Windows (alias Store, rc 9009). (6) Telemetry 0 sự kiện: `hooks.json` khớp tên tool `write_file|edit_file|run_command` (không phải Write/Edit/PowerShell của Claude Code) và gọi `kit/tools/gmk_hooks.py` theo đường dẫn tương đối → hook không chạy, `study digest` không có dữ liệu để đối chiếu Top 3. (7) `study digest` không nhận `--decisions` → báo `DECISIONS=False | netlist=unlocked` sai với project để sổ ở `docs/`.
- **Tự tin (1–5) & Còn hở:** 4. Sound brief viết lại từ số SPICE + spec, chưa có capture thật.
- **Chốt S0:** `gmk.py stage check S0` PASS; sources 5 mục (mp573_sch f54ed274, mp573_parts cd8d2459, mp573_setup 97296be5, mp573_manual a60c9269, cordell efe0150b).

## S1 — Golden Netlist & Gap Triage
- **Độ khớp schematic ↔ netlist:** golden MP573_R1 b0908cc7 từ phiên trước (76/76 trị số). Không chạy lại bom-diff (partslist là PDF, chưa có BOM.csv).
- **Tư duy triage Gap:** G3 (Lm/lõi) đã đi thang 6 bậc tới bậc 4 (fit theo spec hãng). G1/G2 card BJT: proxy Cordell, chưa chứng minh dưới ngưỡng tai bằng `spice thd` proxy-vs-ALT ở clip (chỉ bias lệch 1,6 mV).
- **Bất ngờ phần cứng:** T2 lõi target-fit thấy DC flux −0,0426 V·s ở `.op` (63,8 mA qua sơ cấp) — đúng vật lý lõi gapped, nhưng nghĩa là T2_SAT đang làm việc lệch tâm.
- **Suýt sót / Ma sát kit:** `gmk check` FAIL "file changed after lock" vì `## Gate netlist:` vẫn trỏ R1 trong khi bảng Netlist đã có R2: `lock` thêm hàng nhưng không cập nhật dòng Gate, và Gate thắng File của hàng cuối (`gate.py:110`). Thông báo lỗi nói "changed after lock" chứ không nói "Gate trỏ netlist cũ" → dễ hiểu nhầm là netlist bị sửa.
- **Kiểm thêm phiên này (có ngspice):** `spice thd` LINE60 1 kHz: sạch tới +26,4 dBu ra, gối clip giữa +26,4 và +28,4 dBu; gain MIC30 28,75 dB, MIC60 58,55 dB (LINE thấp hơn pad −26 dB của manual ~4,2 dB, ghi GHI). `audit-diff` LINE30 (OP ≤ 0,163 mV, THD dGain 0, dH ≤ 0,14) và LINE60 PASS; `audit_mutate` 20/20 CAUGHT. Web S010 (500-series wiki): "output stage… Class A with 70mA" vs `.op` 63,8 mA và setup guide ≈65 mA → khớp trong dung sai bias P2.
- **Ma sát kit thêm:** (a) `.include` trong deck kit không đặt ngoặc kép → path có dấu cách (`DSP Proj in prog`) làm ngspice FAIL; phải tạo junction. (b) Kit in ký tự Unicode ra console cp1252 → UnicodeEncodeError, selftest lần 1 hơn 12 FAIL giả; cần `-X utf8`. (c) `audit-diff` LINE30 FAIL giả ở node G60 cô lập (chỉ nối công tắc hở). (d) Gói ngspice Windows: `ngspice.exe` là bản GUI, kit cần bản console.
- **Tự tin (1–5) & Còn hở:** 4. Mode 300 Ω (G4) UNVERIFIED (Line cố định ở v4, không ảnh hưởng đích).
- **Chốt S1:** `stage check S1` PASS, netlist MP573_R2 42b27d1c.

## S2 — Vòng Block Mod
- **Móc mạch & Phương án bỏ:** không mod (golden donor = đích). Block R2 là sửa lỗi netlist (chiều rheostat P1B) do DSP 4a bắt được khi dựng bảng trim; trả về HW đúng luồng "DSP không sửa netlist".
- **Nhịp đo tai (`ear`):** trim R1 ±2,4 dB vs manual ±10 dB = SỬA → R2 −10,13…+10,26 dB.
- **Suýt sót / Ma sát kit:** S2 PASS chỉ cần block cuối có file bằng chứng; không kiểm Block 1 còn NOT RUN.
- **Tự tin (1–5) & Còn hở:** 4.
- **Chốt S2:** `stage check S2` PASS, `reports/trim_R2_LINE30_1k.csv`.

## S3 — Oracle DSP (`4a`)
- **Chênh lệch Mạch vs Oracle:** 4a làm ở kit 0.10 (zip). Chạy lại `ear` FR 4a vs SPICE LINE30 bằng kit 0.15.2: 0,401 dB @20 kHz (GHI), trong khi sổ zip ghi 0,09 dB: con số trong sổ sai so file bằng chứng; gate không bắt vì chỉ kiểm file tồn tại + verdict, không kiểm số chép vào sổ. Sau khi cài toolchain: `audit-diff` PASS (trừ FAIL giả G60), `audit-mutate` 20/20, `verify-cpp` null −161,7 dB, alias@15k −87,7 dBc; `--oracle-spice` chỉ PASS khi bỏ `--load/--rs` vì nhánh oracle-spice bỏ qua hai cờ này (lỗi kit, đã đối chứng 3 lần chạy: `reports/verify_cpp_LINE30*.txt`).
- **Newton / Hội tụ / Pinout:** 0 Newton fail mọi lần render (1x, 2x, 15 kHz +20 dBu, P1 max). Oracle DK Python `.op` hội tụ; lõi T2 có DC flux −0,0426 V·s.
- **Suýt sót / Ma sát kit:** (1) Header `dk emit` không ghi `--rs`/`--load` đã dùng → `audit-4b` lần đầu chạy không tải, ra lệch gain −0,256 dB "GHI" giả; phải đọc `mp573_trim.h` mới đoán ra rs 150 / 24k. (2) `gmk_dk_runtime.h` của product đã bị sửa tay (fast-path 4b), kit 0.15.2 không có fast-path → `dk emit` lại sẽ ghi đè mất tối ưu 25x mà không cảnh báo. (3) `ac` ở kit cũ coi biến áp lý tưởng (phải dựng deck SPICE); kit 0.15.2 đã có `ac --map` cho biến áp ghép (đã sửa).
- **Tự tin (1–5) & Còn hở:** 4. Oracle DK đã đối chứng ngspice (`audit-diff`) và C++ (`verify-cpp`); runtime kit chưa fast-path: 41 % CPU @96k so với product.
- **Chốt S3:** `check` với `dsp:` FAIL STALE (header kit 0.10 không có stamp `// gmk dk inputs`) → đóng khi emit lại từ MP573_X.

## S4 — Sản phẩm DSP & Tối ưu CPU (`4b`)
- **Ngân sách & Cắt gì:** zip chốt 1x 48 kHz lat 0 + fast-path tuyến tính (2,00 % nominal trên Linux). Máy BATROC: 1x 2,95 %/15,1 % (nominal/+20 dBu), 2x 6,2 %/28,4 %. Fast-path ăn nhiều CPU nhất và `audit-4b` cho BỎ QUA ở 1 kHz mọi mức.
- **Chất lượng & Độ phủ:** bản zip "4b hoàn tất" chỉ có 2 mức (nominal/hot) bằng `ear`, không 15 kHz. `audit-4b` kit mới ở 15 kHz +20 dBu bắt alias thật 18 kHz −60,3 dBc ở 1x → quay lại 2x khi host dưới 88,2 kHz (−90,5 dBc). Đây là lỗi thật duy nhất gate tìm ra ở 4b. P1 min/mid/max PASS. Glide P1 có zipper −35 dB → sửa còn −52 dB. pluginval strictness 10 SUCCESS trên Windows với VST3 2x (`--validate-in-process --skip-gui-tests`, `reports/pluginval_strict10_mp573_win_2x.log`).
- **Suýt sót / Ma sát kit:** (1) **Lỗi kit:** `ear --thd` (`ear.py` `harmonics()`) fit bình phương tối thiểu cả bậc hài có h·f0 > fs/2: ở 15 kHz/48 kHz, H7 (105 kHz) và H9 (135 kHz) gập cùng về 9 kHz, H8 về Nyquist → cột trùng nhau, biên độ vô nghĩa (oracle sạch cũng ra H8 −36 dBc) → `audit-4b` báo SỬA ở mọi bài 15 kHz @48 kHz, kể cả khi FFT sạch tới −90 dBc. Gate alias 15 kHz mà AGENTS yêu cầu vì thế không thể PASS ở 48 kHz. Đề xuất: bỏ bậc h·f0 ≥ fs/2 khỏi fit, và thêm số đo spur không hài (max bin ngoài hài) cho bài alias. (2) `audit-4b` không có cờ test glide/automation param. (3) Oracle Python 8x chậm: 5 mức 1 kHz > 10 phút.
- **Tự tin (1–5) & Còn hở:** 4 cho 1 kHz/50 Hz/P1; 3 cho alias (đo bằng FFT riêng, không bằng gate kit); glide ngưỡng −50 dB là THEORY.
- **Chốt S4:** `reports/audit4b_*.txt`, `reports/spur_15k_1x_vs_2x.txt`, `reports/glide_P1_0_to_max.txt`; CPU trong sổ.

## S5 — Release Gate & Tai người nghe
- **Gate bắt được gì:** `check` thường: Gate trỏ netlist cũ (FAIL, đã sửa), header thiếu stamp (STALE, chờ emit MP573_X). `check --release` chạy: 9 FAIL ban đầu (PROXY 2N6488_ALT không dùng, STALE header, thiếu `dsp_src:`, block cuối thiếu trích verify_cpp/audit4b/cpu, search_log thiếu 7 lớp). Search log đã làm đủ 8 lớp, 10 dòng, `sources audit` PASS (S005 onsemi PDF và S007 FPO BLOCKED, bù bằng S006 Don Audio và S008 Google Patents qua built-in browser).
- **Ma sát kit ở sources (nặng):** (1) `sources plan/audit/_src_accept` chỉ đọc `root/DECISIONS.md` + `root/sync_map.tsv`, lấy tên gear từ tên thư mục → project để sổ ở `docs/` phải dựng thư mục staging. (2) Từ khóa plan quá rộng (`LINE`, `google`, `patents`, `transformer`) → trang kết quả không liên quan vẫn bị ép FOUND + `--quote`; không có cách ghi "mở rồi, không liên quan". (3) Đếm avatar/emoji/ảnh chết 32x32 của forum là "content image" → buộc `--shot` hoặc `ACCEPT_SRC` cho cả 3 dòng GroupDIY. (4) Fetch PDF datasheet ra 0 B (nhị phân), built-in browser hiện PDF nhưng không trích text → lớp datasheet chỉ đi được bằng trang HTML phân phối.
- **Sau khi trích bằng chứng vào block cuối (2026-12-10):** `check --release` FAIL 16, chia 3 loại. (A) Chặn thật, không sửa được ở thread này: PROXY 2N6488 trên board (datasheet onsemi BLOCKED, chỉ có card Cordell); header `mp573_dk.h` STALE (chờ `dk emit` từ MP573_X). (B) Lỗi kit: `dsp-stamp`, `audit-4b`, `verify-cpp` tìm `DECISIONS*.md` ở cwd → mọi file bằng chứng ghi `# dsp stamp: none (FAIL no DECISIONS*.md in .)`, rồi gate coi chính dòng đó là verdict FAIL và đòi `ACCEPT`; `sources audit` trong `check` FAIL ảnh GroupDIY dù đã có `ACCEPT_SRC` trong sổ (chỉ đọc sổ ở gốc). (C) Cần chạy lại sau emit: audit-4b/verify-cpp phải có stamp `# dsp sha256` → làm sau MP573_X, chạy bây giờ sẽ mất hiệu lực ngay. `selftest` (kit 0.15.2, chạy từ `C:\vsx` + UTF-8): PASS toàn bộ.
- **Tai người (U1):** NOT RUN (Thang chưa nghe bản 2x trên DAW).
- **Chốt S5:** chưa; chờ MP573_X + emit lại + quyết định PROXY 2N6488 (Thang duyệt hoặc có datasheet).

## Tổng kết Beta & Đề xuất sửa Kit (điền cuối phiên)
- **Top 3 ma sát nặng nhất (đối chiếu `gmk.py study digest`):** 1) `ear --thd` sai khi bậc hài vượt Nyquist → gate alias 15 kHz không dùng được ở 48 kHz. 2) Không có đường migrate project 0.8–0.10 → 0.15 (sources, nhãn model, stamp header, Sound brief) và thông báo FAIL không chỉ ra nguyên nhân (Gate trỏ netlist cũ báo "changed after lock"). 3) Windows: path có dấu cách (`.include` không ngoặc kép), console cp1252, doctor không thấy MSVC/cmake/JUCE, `python3 -I` không chạy, ngspice GUI vs console; cộng `sources` hardcode `root/DECISIONS.md`.
- **Top 3 chỗ suýt sai/sót nếu không có gate/template:** 1) Bản 1x "4b hoàn tất" có alias −60 dBc ở 15 kHz, chỉ `audit-4b` có độ phủ 15 kHz mới lộ. 2) Số "0,09 dB" chép sai vào sổ (file nói 0,401). 3) Emit lại sẽ xóa fast-path sửa tay trong runtime mà không ai báo.
- **Phản hồi người test (3 câu):** (1) Khởi động: được, nhưng migrate project cũ tốn ~10 lệnh tay. (2) Tin bản DSP ở 1 kHz/50 Hz/P1; chưa tin gate alias của kit cho tới khi sửa `ear --thd`. (3) Sửa đúng 1 thứ: `harmonics()` bỏ bậc trên Nyquist + đo spur không hài.
---

# Case Study — Ghép strip V-STRIP X 0.1.0 (MP573 → LA502 + MU524 [SC] → TS500 → TGL output driver)

## 0. Phiên & Môi trường
- Tester / Vai: Claude (cloud), full (DSP + Gate), 2026-12-09/10.
- Môi trường (`gmk.py doctor`): Ubuntu 24.04, python 3.13, ngspice OK, g++ 13.3, cmake 3.28, JUCE 8.0.12, pluginval 1.0.4, Steinberg validator (vst3sdk build). Tự cài hết trên cloud.
- Mục tiêu 1 câu: lắp plan v4.1 LOCK từ donor canonical, mỗi khối chứng minh bằng donor, strip qua gate + VST3 host check.

## S0 — Khởi tạo & Bản đồ linh hồn
- **Tư duy chọn hướng:** fork TGL Levels 1.3.3 (khung PDC 76, R3 shell, output driver), rồi thay từng khối bằng canonical mới nhất thay vì tin code trong TGL.
- **Nguồn tìm & kẹt:** đọc kit trước (VDLTS500_0_1_6 có sẵn trong kit); PC folder chỉ cho MU524 1.2.1, LA502T, colourstrip1.
- **Suýt sót / Ma sát kit:** kit không có loại Project "strip ghép": không có sổ phiên bản donor + sha từng file, không có gate null theo khối. Phải tự viết `same_files.py` + gate ablation.
- **Tự tin & Còn hở:** 3/5. LA502 không có DSP canonical riêng (netlist R3 không nằm trong gói TGL).
- **Chốt S0:** `tests/same_files.py` PASS 19/19.

## S1 — Golden Netlist & Gap Triage
- Không áp dụng (không có netlist riêng; mỗi khối giữ netlist của donor). Gap mở: LA502 canonical.

## S2 — Vòng Block Mod
- **Móc mạch & Phương án bỏ:** SC = G2 ColourStrip (HPF 90 Hz SK + bell Wien K = 2) + vị trí Stock = MU524 SW2A HPF in (C15, R18‖R19, 234,7 Hz).
- **Suýt sai:** bản nháp đầu có bell tự chế Q 1,4 (chỉnh để qua gate sc-level ≤ 0,1 dB của chính mình) và thiếu vị trí Stock mà plan ghi rõ. Phát hiện khi đối chiếu `colour_strip.net`. Bell G2 thật +0,37 dB ở 1 kHz → sửa gate theo đáp tuyến, không theo số tự đặt.
- **Chốt S2:** `sc_check` PASS (sai số số hóa ≤ 0,0008 dB so với det.py), sc-level/hpf/emph PASS.

## S3 — Oracle DSP (`4a`)
- Không chạy lại: dùng oracle/4b của từng donor. Đổi duy nhất ở MU524: cell TGL là dòng ECC189 đã bị loại (trần GR ~13 dB) → cell canonical 1.2.1, `cal_mu` TP6 2/3,6/8 V → 2,958/6,000/20,000 dB.

## S4 — Sản phẩm DSP & Tối ưu CPU (`4b`)
- **Ngân sách & Cắt gì:** CPU 48 k: 16 % nominal, ≤ 26 % tới đỉnh +20 dBu vào MP573; 77 % (96 k: 131 %) chỉ khi đỉnh ~+28 dBu, quá điểm clip MP573. TGL 1.3.3 = 9,4 %. Phần nặng là MP573 Newton vùng clip (runtime/fast path y hệt MP573DK).
- **Gate bắt được gì (thật):** 1) gate alias so donor ban đầu sai (donor chạy DRIVE 0 dB, X mặc định −0,604 dB): đọc +2,8 dB dù không có lỗi. Thay bằng ablation (`VSX_ABLATE_*`): TS500 trong strip = donor ±0,003 dB. 2) Ablation lộ 2 bug thật: ở host ≥ 88,2 kHz TS500 chạy 2x thay vì 4x như donor (sửa: cặp B riêng quanh TS500, PDC vẫn 76); và `downA.process(drive2x(y[0]), drive2x(y[1]))` gọi 2 hàm có state làm tham số (thứ tự không xác định, GCC chạy y[1] trước). **Bug thứ hai có sẵn trong TGL 1.3.3 Strip.h:216.** 3) Steinberg validator bắt program không tên (TGL cũng vậy).
- **Chất lượng & Độ phủ:** verify_x 18/18 PASS, ctest 3/3, validator 47/47, pluginval strict 10 SUCCESS (wrapper `--vst3validator` của pluginval 1.0.4 đưa đường dẫn .so nên validator mới từ chối; chạy validator trực tiếp thì PASS).
- **Tự tin & Còn hở:** 3/5. Chưa nghe trên DAW, chưa ABX, chưa build Windows.

## S5 — Release Gate & Tai người nghe
- `check --release` không áp dụng được cho strip (không có netlist ledger). Chờ: MP573 emit lại `mp573_dk.h` (2N6488 Rev.16, P2 0,11287) → X kéo bản mới, chạy lại `same_files`, verify_x, CPU. Tai người: chưa.

## Tổng kết Beta & Đề xuất sửa Kit (phiên strip)
- **Top 3 ma sát:** 1) Kit không có template/gate cho strip ghép nhiều donor (sổ phiên bản donor, byte-identity, null từng khối). 2) Không có công cụ ablation/so donor cùng tín hiệu vào: so donor bằng sine thô cho kết luận sai. 3) `doctor` chỉ dò pluginval trên PATH, không biết validator Steinberg; wrapper pluginval ↔ validator mới không tương thích trên Linux.
- **Top 3 suýt sai:** 1) Bell SC tự chế được "tune" để qua gate tự đặt. 2) TS500 chạy sai tỉ lệ OS ở 96 k mà gate 44,1/48 k không thấy. 3) Bug thứ tự tham số trong TGL 1.3.3 chỉ lộ khi so khối với donor ở 96 k.
- **Đề xuất:** thêm `gmk.py strip` (sổ donor + sha, gate identity theo khối bằng macro ablation), và lint "hai lời gọi có state trong một biểu thức" vào `audit-4b`.

---

# Case Study — V-STRIP X r3 (verify lại từ src zip + truy offset + fast-path lõi), 2026-12-10

## 0. Phiên & Môi trường
- Tester / Vai: Claude (cloud), DSP + Gate. Thang vắng (autopilot, tự chốt theo minimal).
- Môi trường: Ubuntu, python 3.13 (phải gỡ `python3-scipy` apt, scipy pip, vì `-I` dùng numpy 2 với scipy apt hỏng), ngspice apt, JUCE 8.0.12, pluginval 1.0.4, vst3sdk validator (cần thêm `libgtkmm-3.0-dev`, `libxcb-*` cho cấu hình vst3sdk).
- Mục tiêu: chạy lại mọi gate r2 từ zip, giải thích −0,25 dB + null 50 Hz −59,9 trước freeze.

## S4 — Sản phẩm DSP (`4b`)
- **Chạy lại r2 (không tin số cũ):** ctest 3/3, verify_x 16 PASS số trùng từng chữ số, validator 47/47, pluginval s10 SUCCESS. same_files: chỉ TS500 + MP573 (7/7); 15 file TGL/MU524 NOT RUN (donor chỉ có trên PC).
- **Offset −0,25 dB:** không phải DSP. audit-4b chạy không `--rs/--load` trong khi header emit có rs 150/24k. Có tải: 0,000 dB. Kit: `audit-4b -h` không liệt kê hai cờ; header emit không ghi rs/load (đã báo thread kit, 0.15.3 sẽ stamp).
- **Lỗi thật gate cũ bỏ lọt:** fast-path port tay tuyến tính hóa cả lõi T1/T2 → xóa H2 lõi LF (−55,6 dBc @20 Hz +4 dBu). Null 50 Hz +20 −59,9 chính là triệu chứng (Newton chỉ chạy một phần chu kỳ). Độ phủ cũ (1 kHz ×5 + 50 Hz +20 + 15 kHz) không có 20–30 Hz ở mức nominal. audit-4b kit bắt được ngay khi thêm 30 Hz +14 (FAIL SỬA): gate tốt, độ phủ mặc định thiếu.
- **Sửa:** lõi giải chính xác trong fast-path (Newton 2×2), BJT vẫn tuyến tính có guard. Null LF −91…−108 dB, CPU X nominal +5 điểm (22,8 % @48k). Phương án rẻ hơn (siết guard) bị loại vì CPU ×2,5 khi đẩy mức.
- **Tự tin:** 4/5 cho MP573 trong X (oracle đủ 20 Hz–15 kHz, 3–5 mức). Lõi target-fit UNVERIFIED (không có capture).

## Tổng kết & Đề xuất sửa Kit (phiên r3)
1. `audit-4b`: khi netlist có lõi (XFMR SAT) thì độ phủ mặc định phải có 20/30 Hz ở mức nominal và +10 dB, không chỉ 50 Hz +20. Lỗi tuyến tính hóa lõi chỉ lộ ở LF mức vừa.
2. `audit-4b -h` liệt kê `--rs/--load`; `dk emit` stamp rs/load vào header và audit-4b từ chối khi lệch (kit 0.15.3 đang làm).
3. Nếu kit đưa fast-path vào `dk emit`: không tuyến tính hóa cổng lõi; giải lõi chính xác trong nhánh tuyến tính (công thức trong `x/r3/MP573X/Source/gmk_dk_runtime.h`, `buildLinear` + `solveCores`).
4. Cloud setup: python `-I` + scipy apt gãy với numpy 2 → `doctor` nên kiểm import scipy dưới `-I`.

---

## Đối chiếu đề xuất ↔ Gear Mod Kit 0.15.3 (đóng gói audit 2026-12-10)
Nguồn: `gmk/CHANGELOG_0.15.3.md`. Chỉ ghi trạng thái, không đo lại.
| Đề xuất (phiên) | 0.15.3 |
|---|---|
| `ear --thd` bậc > Nyquist (MP573) | SỬA (F1) |
| Không có đường migrate 0.8–0.10 (MP573) | CHƯA (tính năng, cần Thang) |
| `doctor` không thấy MSVC/JUCE (MP573) | SỬA (F6a) |
| `dk emit` bỏ fast-path (MP573) | MỘT PHẦN: runtime có fast-path opt-in, chỉ BJT; bản lõi chính xác r3b CHƯA port (F4) |
| Template/gate strip nhiều donor, `gmk.py strip` (strip) | CHƯA |
| Lint "hai lời gọi có state trong một biểu thức" (strip) | CHƯA |
| `doctor` biết validator Steinberg (strip) | CHƯA |
| audit-4b độ phủ 20/30 Hz khi có lõi (r3) | CHƯA tự động; chỉ ghi trong `-h` |
| audit-4b `-h` liệt kê `--rs/--load`, emit stamp, từ chối lệch (r3) | SỬA (F2) |
| `doctor` kiểm scipy dưới `-I` (r3) | CHƯA |
