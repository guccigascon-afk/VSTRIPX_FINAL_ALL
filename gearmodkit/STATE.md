# STATE — Gear Mod Kit 0.16.31 (18/12/2026) — file kế hoạch DUY NHẤT; tin file này hơn chat
Bản cũ nguyên văn: `docs/archive/STATE_until_20261217.md`. Trạng thái: **kit chạy được, CHƯA hết cỡ ở cả tiếng lẫn CPU.** Plan dưới đã được kiểm bằng số; làm khi Thang giao.

## 0. BÀN GIAO (18/12, 00:40; LỊCH SỬ — agent mới đọc §0c trước, rồi mục này để biết bối cảnh)
**Đã xong:** việc 0 (không đạt, V0), việc 1 (tìm nguồn theo linh kiện), 2b trên bản thử (V2, V3). **Không đạt:** 2a, MP573 giữ Newton (V4), đừng học thêm mạng. **2c:** xong cho preamp 7T (0.16.28), JFET DI/opto qua bảng khối chưa làm. **Việc 3:** chạy một phần bằng AB528 (§8), chưa đóng. Kit chưa phát hành được, chưa tăng phiên bản.
**BƯỚC 0 — ĐÃ HOÀN TẤT AUDIT ĐỘC LẬP (18/12, commit gốc `d049138`, CI 10/10 xanh).** Đã điền đủ 39/39 dòng `AUDIT_LEDGER.tsv`: **30 ĐÚNG, 1 SAI** (A33 nhầm post ID `post-13591199` → đã sửa thành `post-13524047`), **2 ĐÚNG MỘT PHẦN** (A21 nguồn thứ cấp không ghi ≤ 50 Hz; A30 chỉ đo răng cưa tĩnh), **6 KHÔNG KIỂM ĐƯỢC** (A10 thiếu `torch`, A11 script không lưu, A14 PDF Woods ngoài repo, A17 raw log CI 403 nhưng Step 5–8 xanh, A19/A24 GroupDIY 403 Cloudflare — không cái nào cản bước tiếp). **Lỗi mới phát hiện trên Linux:** `Probe` (`VDL_COMP_DSP_Base_1_0_4`) dùng `g++` phát ra 10 symbol `STB_GNU_UNIQUE` (`u`), khiến `os-pick` nạp 2 vị trí núm (`P1=1` rồi `P1=0.5`) trong cùng tiến trình bị dính `cfg_MAIN`/`kDefault` của lần nạp đầu (+36,8 dB @ 12 800 Hz giả trên JFET DI).
**Kết luận 5 câu a–e (đã duyệt làm tiếp):**
   a. **KHÔNG đủ chặt ở trầm** (A15, A21, A22): ở cơ bản < 100 Hz bổ sung trần tuyệt đối **−60 dB (0,1 %)** cho mỗi hài sai số.
   b. **KHÔNG** (A06): đạt same-rate 96 kHz không đảm bảo đạt Oracle 16x (JFET DI `blk(2x)` +6 dBu: same-rate −26,0 dB nhưng so Oracle 16x là **+18,4 dB** FAIL; ở −0,8 dBu đạt −13,8 dB).
   c. **Đánh giá lại sau 0.e**: MP573 không hưởng từ 2c; JFET DI chỉ cần 2x ở 0 dBFS nên đo lại CPU thực tế sau 0.e rồi mới quyết độ ưu tiên 2c.
   d. **Cả hai cùng kéo**, nhưng bước 0.e hạ OS mọi gear (8x/4x → 2x) rẻ hơn đổi solver và sửa ngay bug `Probe` Linux là cấp bách nhất.
   e. **CÓ, quá chặt ở mức vào** (A26–A29): chốt V/FS trước khi chọn OS, `os-pick` neo mức theo dBFS (`0 dBFS` đỉnh cho chọn OS ở cả hai vị trí núm trên nhạc; giữ `+6 dBFS` cho `auto-linearize` và ổn định; giữ NMR ≤ 0 dB; tách lệch tuyến tính/pha với lưu ý L/R & dry/wet 35 µs theo A38).
**18/12 (0.16.28):** 2c cho preamp 7T XONG: `dk emit|bridge --table auto` (cổng NMR lúc emit), `os-pick` 2x: CPU 94,3 % -> 1,79 %, NMR -33,8 giữ nguyên; bảng cũ `tab.py` trượt ở +6 dBFS (thiếu train trầm), bản đúng ở `evidence/preamp7t_20261218/`. Chưa làm: JFET DI/opto đi qua `--table` (cần bảng theo khối `blk.cpp` / omega), pluginval + selftest đầy đủ (CI).
**Làm tiếp (cập nhật 18/12 sau PR #3–#6, khớp code):** 0a/0b (Probe STB_GNU_UNIQUE, os-pick 0.a/0.e, bass 41 Hz vào MUSIC) ĐÃ XONG ở 0.16.28–0.16.29, đừng làm lại. 2c preamp 7T ĐÃ XONG. Việc 3 đã chạy một phần bằng AB528 (§8), CHƯA đóng. Còn mở, thứ tự và lý do nằm ở `docs/HANDOFF.md` §0 "KIỂM LẠI CHAT 18/12" (đọc trước khi làm tiếp). Gợi ý chưa giao: tách dữ liệu từng gear khỏi kit lõi. AB528 chạy lại, GroupDIY, MP573 CPU: ĐÃ HOÃN theo ý Thang 18/12. HOÃN có chủ ý: JFET DI/opto qua bảng khối (CPU đã nhỏ 8,3 %/2,6 %). Selftest đầy đủ: CI là trọng tài, chỉ chạy tay khi phát hành.
**Chạy lại bản thử:** trong thư mục nháp, lệnh ghi ở đầu từng khối của `evidence/table_engine_20261217/results_blocks.txt`; `opto.py` cần `dk emit` mạch opto vào `./opto` trước; `nn2.py` cần `torch` bản CPU. Script của phép thử "mạng + Newton" và "độ nhạy điểm đầu" không lưu (hướng đã loại, số có ở khối (c)).
**Gọn mạch (A23):** bỏ tụ nhỏ khỏi netlist cho 0 % CPU. Giá nằm ở số cổng phi tuyến, oversampling và solver. Netlist golden giữ đủ để truy BOM; rút gọn là việc của vai DSP ở S4, có số.
**CI** commit `6360c99`: xanh cả hai lượt (gồm bản sửa cuối của `sources.py`).
**Đừng tin quá:** SOS chỉ "phù hợp" (V5); ns đo trên VM nhiễu 1,4–1,8 lần, phải chạy xen kẽ nhiều lượt; opto chưa đo độ phẳng kiểu xen kẽ.
**Woods 2019 đã đọc từ PDF gốc** (`mp573_gate/reports/woods2019_vtb1148_20261217.txt`): số cũ đúng (0,08–0,09 % ở 20 Hz +4 dBu), nhưng méo trễ từ TĂNG khi mức GIẢM (0,7 % ở −36 dBu), model lõi của kit làm ngược lại. NMR ≤ −18 dB nên chưa sửa; đây là gap đã biết. Cảnh báo: nghe mù với biến áp khác (LL1582, 0,2–0,4 %) người nghe CÓ phân biệt được ở bass, nên đừng coi NMR là chắc tuyệt đối ở trầm.

## 0b. ĐỢT SỬA 21/12 (từ bản wave2b của Gemini, 0.16.31) — đã gộp 4 nhóm sửa, mỗi lỗi có test RED→GREEN
Bỏ luật cũ "không thêm lệnh/stage mới": thêm khi nó phục vụ mục tiêu kit; vẫn không phình, vẫn không thêm file .md kế hoạch.
**Đã sửa:** hồi quy Probe `STB_GNU_UNIQUE` (wave2b đưa `make_shared` lại vào runtime); `freeze` TS500 NOT FROZEN do null ở đáy số học (≤ −120 dB coi là khớp); `spice` hỏng khi TEMP/đường dẫn có dấu cách; encoding UTF-8 ở 68 chỗ; bằng chứng UTF-16/BOM; `doctor` nói cách cài theo HĐH; 47 đầu vào bẩn của CLI ra MỘT dòng FAIL (không traceback/treo); gate: fence trick, `--allow-accept` in rõ "PASS KÈM n ACCEPT CHƯA DUYỆT", `check` không --release ghi rõ không phải phán quyết phát hành, bỏ miễn trừ `superseded`, pluginval bắt buộc khi có `juce_add_plugin`; test xanh giả (`reason=`) và nhánh `_validate_audit4b` nới có test.
**Còn mở (đã audit, chưa sửa):** pentode `VERIFIED` không đòi curve-check, `curve-check` không `--max-err` luôn PASS; gate không đối chiếu bảng block với netlist; `sources.py:48`/`stage.py:36` cùng lỗi fence; `freeze.py`/`tablegen.py`/`bridge_suite.py` còn cứng g++ ở vài đường; dọn kiến trúc B1–B9 (code chết, `tools/dk.py` trùng tên package `gmk.dk`, vòng import).
**Chưa chạy trên Windows thật:** phần Windows chỉ mô phỏng trên Linux; bước CI mới (đường dẫn dấu tiếng Việt + dấu cách) là phép thử thật đầu tiên.
**NỢ CÒN LẠI (21/12, thứ tự làm; mỗi mục xong khi có lệnh + số):**
- N1 selftest cuối rc=0 trên cây đã sửa (đang chạy), rồi CI Linux + Windows xanh (Thang bấm đẩy).
- N2 ĐÃ ĐO 21/12 (số vòng Newton + callgrind, tự chạy): rude_tube slowest/fastest 4,36 @48k (số cũ 2,76 sai), MP573 11,9; đích ≤ 1,10 KHÔNG đạt, `os-pick` FAIL, giữ Newton. Nguyên nhân đo được: bảng tầng S2 tràn 100% từ −10 dBFS (`--table-vin 0.8` quá hẹp) rồi rơi về Newton; S3 (đèn) Newton 1→7 vòng; cố định K vòng làm null −40 dB ở 0 dBFS (FAIL). Hướng đợt sau: `--table-vin` theo từng tầng (S2 rộng, S4 hẹp), gate S4 hiện FAIL ở vin lớn.
- N3 lỗi kit Gemini tự ghi còn lại: #5 `--help` rc≠0, #8 `spice op` thiếu `--print`, #10 PENTODE thiếu G3, #11 không có lệnh fit pentode, #13 audit-diff chấm hài tới −90 dBc (trái ngưỡng tai).
- N4 ma trận phủ theo LỚP LINH KIỆN (diode, zener, BJT, JFET, triode, pentode, op-amp, opto, VCA/OTA, biến áp): mỗi ô có model có nguồn, curve-check, dk = ngspice = C++, 1 negative control; ô trống thì `dk emit` phải từ chối nói rõ. Lập từ file trong repo, không từ trí nhớ. Đây là định nghĩa "đủ gear", không cần gear mới.
- N5 ĐÃ LÀM 21/12: freeze đã chặn C4 (sửa netlist+viết lại sha: DRIFT 1.4–6.3 dB) và C5 (bằng chứng gõ tay: từ chối file thiếu `# cmd`); `check --release` nay in dòng 'freeze CHƯA CHẠY' kèm file thiếu `# cmd` (rc và `=> PASS` giữ nguyên). GAP CÒN LẠI: C6 nguồn web tự tính body_sha không đóng được rẻ (người duyệt xem nguồn); mp573_gate NOT FROZEN vì reports/cpu_LINE30_linux.txt không có `# cmd` (file gốc đã thiếu; MP573 là mạch test).
- N6 phép thử agent-sạch: một agent chỉ có gói slim đi hết quy trình trên gear có sẵn (rude_tube), ghi ma sát; kết quả audit clean-room hôm nay là bản nháp của phép thử này.
- N7 project rude_tube (Gemini): thiếu nguồn raw, evidence cũ hơn DSP, DECISIONS lệch netlist. Làm sau N2–N4; không vứt.

## 0c. KẾ HOẠCH PHÁT HÀNH (21/12, thay danh sách N1–N7; mỗi mốc có cửa ra đo được, người chấm là lệnh, không phải lời)
- M-A KIT 1.0 (phát hành kit, không chờ từng gear): cửa ra = (1) selftest rc=0 [ĐẠT 21/12, 275 PASS] (2) CI Linux+Windows xanh [CHỜ: kết quả sau push bef5834, selftest 277 PASS rc=0] (3) ma trận phủ lớp linh kiện nằm trong tài liệu kit, ô trống FAIL rõ [ĐẠT: test_coverage_matrix] (4) một agent chỉ có gói slim đi hết netlist→bridge→CPU trên mạch mẫu [ĐẠT 21/12 trên ce_bjt, ~2,5 phút; VST3 build + pluginval 10 ĐẠT 21/12 trên máy này: JUCE 8.0.4 có sẵn /tmp/juce_mM, apt cài libasound2-dev libfreetype-dev libx11-dev..., pluginval tải từ github.com/Tracktion/pluginval releases (pluginval_Linux.zip); `run.py build` rc=0 ctest 3/3, pluginval --strictness-level 10 --validate-in-process --skip-gui-tests = SUCCESS rc=0 (headless, chưa DAW thật, chưa Windows)].
- M-B CPU PHẲNG (mục tiêu của bạn, CHƯA ĐẠT): cửa ra = mỗi gear có số slowest/fastest ≤1,10 HOẶC `os-pick` FAIL ghi số + lý do. Hiện: rude_tube 4,36, MP573 11,9. Việc đang làm: `--table-vin` theo tầng (đòn bẩy đã đo: S2 tràn bảng từ −10 dBFS). Kế tiếp nếu không đủ: bảng/mạng nhỏ cho tầng đèn S3. Backup: phát hành gear với CPU công bố bằng số thật (không nhãn "phẳng"), `os-pick` FAIL hiện trên gói.
- M-C rude_tube 1.0: cửa ra = `check --release` 0 FAIL. Hiện 18 FAIL; DSP: null −33…−58 dB ở +4 dBu (nguyên nhân đang phân lập); nguồn: 7/10 PDF lấy lại khớp sha, 3 không tái tạo được (Scribd, trang rác, PDF người in) → ghi manifest "không tái tạo được" nếu không có bản thay.
- PHÂN LOẠI VIỆC (21/12 14:45, đối chiếu với đích mục 1: netlist→VST3, tai không phân biệt, CPU thấp và phẳng):
  - ĐÁNG LÀM, theo thứ tự: (1) verify-cpp thêm null ở 5k và 15k (lỗ gate: hiện chỉ thử 1 kHz, T1_SEC-only qua 1k nhưng −33 dB ở 15k) (2) cắt tầng có nguồn phản kháng: mô hình Thevenin R+L/R+C hoặc tự gộp tầng khi check CUT FAIL (3) rude_tube null P1/TR_OD/P1_OD ≤ −60 sau (1)+(2), kOs 2 vs os-pick 4 (4) xem CI sau push bef5834 (5) VST3 + pluginval cho rude_tube (ce_bjt đã ĐẠT trên máy này, xem M-A (4)); Windows vẫn do CI.
  - KHÔNG CÒN MỤC "KHÔNG ĐÁNG LÀM" KHÔNG CÓ BẰNG CHỨNG (21/12 14:55, rút lại bản 14:45 vì không có nguồn): mỗi việc dưới đây xếp hàng, bỏ chỉ khi chứng minh được là không phục vụ đích mục 1.
    - PDF nguồn mất: ĐÃ LÀM xong (Chandler khớp sha; Red47 BOM + SOS lấy lại từ web, manifest ghi rõ không phải byte gốc) -> sources PASS 15 mục.
    - C6 web body_sha tự tính: lỗ gate (bằng chứng web tự giả được) -> đòn "phải FAIL" chưa có -> HÀNG 2.
    - mp573_gate cpu thiếu `# cmd`: bằng chứng không tái lập được (luật audit 6) -> chạy lại + ghi header, rẻ -> HÀNG 2.
    - MOSFET/relay/comparator không có model: SLAM FET Limiter nằm trong danh sách gear của dự án; "chưa gear nào cần" CHƯA kiểm -> kiểm danh sách gear trước, rồi quyết -> HÀNG 3.
    - Ma sát N6 (ac không có "=>", stage next, os-pick không có dòng tiến độ, doctor): ảnh hưởng thẳng nhân viên không biết C++ -> gom 1 đợt nhỏ -> HÀNG 3.
    - Không làm: thêm lệnh/giai đoạn mới (luật user); số đo hardware thật (luật user).
  - CÁCH CHẠY: mỗi sửa nhỏ chỉ chạy test riêng của nó + `manifest --check --verify-copies`; sửa chỉ tài liệu chỉ chạy manifest check; full `selftest` đúng 1 lần khi đóng một đợt (>=3 sửa công cụ hoặc trước khi push), không sửa cây khi nó đang chạy.
- GHI CHÚ BẰNG CHỨNG CPU: số 4,36 (rude_tube) và 11,95 (MP573) nằm trong rude_tube_proj_n2/evidence/n2/*.txt; tái lập bằng `br.sh VIN TAG` cùng thư mục; file .txt chưa có dòng `# cmd` (lỗ của chính tôi, luật audit 6) -> việc V0: chạy lại và ghi header.
- DANH SÁCH VIỆC CÒN LẠI (21/12 15:20; agent mới/đổi chat: đọc ĐÂY trước, chạy lại lệnh trước khi tin con số; xóa dòng khi có lệnh+rc chứng minh):
  - W1 Windows staff path: CI job "Netlist -> plugin (Windows, staff path)" FAIL, log `cl : Command line error D8018 : cannot create linker response file` tại path `...\Nguyễn Văn Ạ\GMK kit (bản 1)\p\dsp`; nguyên nhân CHỈ là giả thuyết (TEMP/path có dấu), không có Windows local -> vòng sửa/CI (`gh run list/view`, repo guccigascon-afk/vstripx_final_all, nhánh feat/v1-kit-and-vstripx).
  - C1 CI Linux selftest + V-STRIP X ubuntu: đang chạy lúc 15:15, đọc kết quả bằng `gh run list`.
  - V0 evidence CPU rude_tube_proj_n2/evidence/n2/*.txt thiếu `# cmd`; chạy lại bằng br.sh và ghi header.
  - V1 `dk verify-cpp --f 5000` và `--f 15000` trên cấu hình T1_SEC-only (số −57,3/−33,0 dB là lời agent CUT, chưa tái hiện); nếu đúng: thêm null đa tần vào verify-cpp + đòn phải FAIL.
  - V2 cắt tầng có nguồn phản kháng (Thevenin R+L/R+C hoặc tự gộp tầng khi check CUT FAIL).
  - R1 rude_tube `check --release` 13 FAIL: null P1 −58,01 / TR_OD −39,59 / P1_OD −33,5 dB, dc, curve EF86 52% + 6AS6 63%, kOs 2 vs os-pick 4, thiếu log pluginval 10 (pluginval chạy được local: tải github.com/Tracktion/pluginval, xem M-A(4)).
  - G1 C6 body_sha web tự tính. G2 mp573 cpu evidence thiếu `# cmd`.
  - K1 kiểm danh sách gear xem có cần MOSFET/relay/comparator. F1 ma sát N6 (ac không có "=>", stage next, os-pick tiến độ, doctor).
  - A1 AUDIT_REPORT.md (ngoài gói, /home/claude/out) cũ, cập nhật theo số hôm nay.
  - P1 mỗi lần đóng đợt: selftest 1 lần, rồi push không force feat/v1-kit-and-vstripx; rude project (ngoài repo) giao bằng `n7.patch`.
  - Giới hạn đã biết: không DAW thật, không Windows local, không nghe tai; M-B (CPU phẳng) chưa có lời giải, không hứa ngày.
- QUY TẮC KHÔNG BÁO "XONG": chỉ ghi ĐẠT khi có lệnh + rc trong cùng phiên; agent báo cáo không phải bằng chứng cho đến khi tôi chạy lại.

## 1. Đích (lời Thang 17/12)
Một kit, nhiều gear, không có máy thật. Sản phẩm ngang các hãng đầu ngành ở hai mặt:
1. **Tiếng:** giống hardware tới mức có bắt agent làm gì thêm cũng không giống hơn được nữa. Không có bench thì tìm bench trên mạng, bench của máy lân cận, hoặc suy luận có căn cứ. Cấm bỏ cuộc. Tự động hoá để agent và nhân viên ít việc nhất.
2. **CPU:** thấp nhất có thể, phẳng, không nhảy theo tiếng; giảm thêm một nấc là tai nghe ra.

## 2. "Hết cỡ" đo bằng gì (máy chấm, không chấm bằng lời)
**Tiếng.** Không có máy thật và **không bao giờ lấy số đo máy thật làm điều kiện phát hành** (Thang 08/12, 14/12). Mỗi khối trong Bản đồ linh hồn lấy dữ liệu từ bậc cao nhất có trên mạng: bench đúng máy → cùng model → clone → máy lân cận chung khối → capture công khai → datasheet + vật lý mạch → spec hãng. Không có bậc trên thì dùng bậc dưới và đi tiếp, ghi rõ đang đứng ở bậc nào.
Dừng tìm khi mọi dòng `sources plan` đã đóng (đã mở, không có, hoặc bị chặn cả ở browser) và hai vòng truy vấn liên tiếp không ra đầu mối mới.

**CPU.** Đạt khi: (1) chậm nhất / nhanh nhất ≤ 1,10 từ im lặng tới clip và 15 kHz; (2) NMR ≤ 0 dB ở mọi mức và mọi vị trí núm; (3) hạ riêng từng núm chi phí xuống một nấc (oversampling, số trục, độ mịn bảng, số linh kiện phi tuyến) thì nấc đó FAIL. (3) là bằng chứng "không giảm thêm được".

## 3. Hiện trạng (kiểm 17/12, có lệnh)
| # | Sự thật | Bằng chứng |
|---|---|---|
| S1 | PASS chứng minh khớp netlist, không chứng minh khớp máy thật; đây là giới hạn phải nói rõ, không phải lỗi gate | `kit/tools/gmk/gate.py:727` |
| S2 | Một lớp nguồn chỉ cần mở MỘT trang là qua. TS500 PASS trong khi `sources plan` còn 24/33 dòng TODO | `sources.py` `_sources_audit`; `gmk.py sources plan --root VDLTS500_0_1_6` |
| S3 | Số hoá đồ thị không cần tool mới: skill `pdf-reading` xuất trang PDF thành ảnh, agent đọc ảnh, ghi CSV, rồi `fit_curve.py` / `ear` có sẵn | `S0_init.md`, `S1` hiện không nhắc tới các skill này |
| S5 | Số hài máy thật CÓ trong kho nhưng không nằm trong `targets.tsv`: TS500 bypass H3 ≈ −60 dBc và SAT của 5 máy; MU524 capture 70 mức. TS500 neo 5 dòng đáp tuyến, MP573 neo 14 dòng DC | `VDLTS500_0_1_6/docs/TS500_HW_EVIDENCE_FORUM.md`; `donors/VDLMU524…zip` `reports/` |
| C1 | CPU nhảy theo tiếng: lõi preamp 7 transistor 756–10 417 ns/mẫu | `evidence/table_engine_20261217/results.txt` |
| C2 | Bản thử tra bảng: cùng mạch 118–133 ns, phẳng, dưới ngưỡng NMR, cả với tín hiệu lạ. JFET DI và 12AX7 cũng đạt | cùng file |
| C3 | MP573 cần khoảng 5 trục nên bảng trượt. Mạng nhỏ 48+32 nút, học từ solver của kit: 447–499 ns phẳng; đạt hết 10 tín hiệu ở +4 và +18 dBu; ở +24 dBu (clip sâu) đạt 4/5 tín hiệu nhạc, "solo" vượt +4 dB, sine và tín hiệu lạ vượt tới +13 dB | `evidence/table_engine_20261217/results_net.txt` |
| C4 | Mạng học ở một vị trí núm: đúng khi vặn P2 xuống 0,05, sai hẳn ở 0,5 và 0,9 (+18 dBu NMR +5…+34 dB), vì núm đẩy mạch vào vùng ngoài bài học | cùng file |
| C5 | Mạng KHÔNG thay bảng ở mọi mạch: preamp 18 cổng phân kỳ, JFET DI cỡ 16 nút vượt ngưỡng ở 6 tín hiệu lúc clip. Hai mạch này dùng bảng thì đạt | cùng file |
| C6 | Mạng chỉ phẳng chứ không nhẹ hơn ở mức thường: MP573 lúc yên Newton cũng chỉ 393–700 ns. Lợi là ca xấu nhất 2 650–2 980 → dưới 500 ns | cùng file |
| V0 | **Việc 0 KHÔNG ĐẠT (17/12, phiên độc lập).** Số cũ tái lập đúng từng dB và độ phẳng đúng (≤ 1,10), nhưng phần "đạt" của C2, C3 sai khi có trầm mạnh. Mạng MP573, sine 30 Hz: +18 dBu NMR +21, +24 dBu PHÂN KỲ (20 Hz cũng vậy); 41–120 Hz từ +20 dBu vượt +20. Bảng JFET DI, sine 30 Hz +6 dBu: +11. Bảng preamp, bass + snare +5,2 dBu: +21. Oracle 0 fails | `evidence/table_engine_20261217/results_attack.txt`, `attack.py` |
| V1 | Nguyên nhân ở bảng là vùng bảng thiếu trầm (mẫu chạm biên). Thêm 22/45/70 Hz vào bài học, chấm bằng tín hiệu khác: JFET DI +11 → −10; preamp +21 → −8, khung 43 ms xấu nhất còn +1 (N = 256). Với mạng thì chưa biết: chưa học lại. Trên mức học (+11/+12 dBu) bảng cũ vượt +1…+40 | chạy nháp, chưa vào repo |
| V2 | **Tách khối là lối ra.** JFET và BJT của JFET DI ghép nhau ≤ 0,0013 → mỗi linh kiện một bảng 2 chiều, quét 1 vòng. Chấm 13 tín hiệu ở 5 vị trí P1 × 2 mức (−6, +6) và 6 vị trí khác × 5 mức (−20…+6): NMR ≤ −4, khung 43 ms ≤ −2 (biên mỏng, ở sine 30 Hz +3 dBu), 109–119 ns. Lưới 128 trượt +7. Preamp cần N = 512. CHƯA kiểm: núm đang xoay, sample rate khác 96k, stereo | `results_blocks.txt`, `blktab.py`, `blk.cpp` |
| V3 | Opto có trí nhớ: rút gọn còn 1 biến, nghiệm là hàm omega Wright, thời gian không đổi: null ≤ −146 dB khi nén 17,6 dB, khoảng 140 ns (Newton 121–598) | `opto.py`, `opto.cpp` |
| V4 | MP573: hai lõi biến áp có K ≈ 0 → tính bằng công thức, mạng chỉ học 3 transistor (đúng 5 chiều). P2 = 0,12: đạt ở +4/+18 dBu cả trầm, trượt ở +24 (30 Hz +19). Có núm P2: nhạc trượt tới +10 ở +18. Đã thử 5 lượt học, có đối chứng đổi một thứ mỗi lần: mạng 64+48 vẫn +20 (cùng thời gian học, ít vòng lặp hơn); bỏ trọng số hạ tín hiệu to thì PHÂN KỲ lại ở 30 Hz. Mạng + 1–3 bước Newton không hãm: phân kỳ, cần điểm đầu đúng < 1 mV. → 2a KHÔNG ĐẠT, MP573 giữ Newton; mạng có thể phân kỳ tuỳ lượt học nên không đưa vào sản phẩm | `nn2.py`, `net2.cpp`, `results_blocks.txt` |
| V5 | MP573 so bench Sound on Sound: **phù hợp, KHÔNG phải bằng chứng khớp.** Bài báo không ghi tiêu chí THD, nấc gain, trim (DECISIONS 14/12 đã từ chối dùng làm neo vì lẽ đó). Với X tự chọn thì cặp 20/50 Hz khớp trong khoảng 2 dB (trim giữa X = 0,4 %, trim nhỏ nhất X = 0,2 %); +20 dBu ở 1 kHz chỉ khớp khi trim giữa, trim nhỏ nhất thì model còn 0,00 %. Máy được đo (2012) dùng BC184C, netlist là Rev 2.3 dùng BC550C | `mp573_gate/reports/bench_SOS_vs_model_20261217.txt` |
| T1 | Tìm theo tên LINH KIỆN ra số méo thật, tìm theo tên máy thì không. "Carnhill VTB1148 THD" ra ngay luận văn Woods (THD+N theo tần số và mức) [T, trang chặn bot] và blog ruffrecords [M]. **Sửa 17/12 tối:** số 0,03 % / 0,16 % của ruffrecords là **VTB2291**, không phải VTB1148, không dùng làm đích cho MP573. Kho MP573 đã trích Woods từ 10/12 nhưng chỉ lấy DCR và đáp tuyến, bỏ phần méo | `mp573_gate/sources/manifest.tsv` S015 |

## 4. Các hãng làm gì (17/12)
Mức nguồn: [M] đã mở trang, [T] chỉ đọc trích đoạn từ máy tìm kiếm vì trang chặn tool; agent mới mở lại bằng browser trước khi dựa vào.
| Hãng | Cách làm | Dùng cho kit |
|---|---|---|
| Cytomic (The Glue, The Scream) | MNA + quasi-Newton, gộp sẵn phần tuyến tính [M, cytomic.com/faq/decisions]. Tác giả nhận Newton làm CPU tăng theo tần số và ratio, rồi chuyển sang solver CPU cố định [T, KVR p=6952988, t=235734 trang 207]. The Scream bản thường dùng bảng tính trước cho tầng vào/ra, tính lại khi đổi trị số [T, KVR t=477873 trang 95] | cùng xuất phát điểm, cùng bệnh, lối ra giống C2 |
| Universal Audio | % DSP cố định mỗi instance, bản chi tiết nặng hơn bản cũ nhiều lần [M, help.uaudio.com 215262223]; thuật toán không công bố | đích "phẳng" |
| Softube | chia schematic thành khối, tối ưu tay từng khối, chấm bằng nghe [M, Sound on Sound 2019] | chia khối |
| Brainworx | chỉ oversample đoạn cần, tính cho ca xấu nhất [T, Gearspace t=1020707 trang 278] | oversample theo khối |
| Waves | cần schematic, đo và nghe lặp nhiều vòng, rồi tối ưu code [T, Sound on Sound "How industry experts do it"] | vòng đo → sửa |
| Neural DSP, NAM | học từ máy thật, không cần mạch [T] | capture công khai làm nguồn dữ liệu |

Nghiên cứu: decomposition + bảng của Holters/Zölzer và Mačák (hsu-hh.de), mạng nhỏ thay solver (DAFx20in22 #13), ADAA bằng bảng (DAFx25 #30).

**Nguồn đo tìm thấy ngay trong lượt này** (chứng minh mạng còn nhiều): JLM Audio, méo 20 Hz của Neve 10468 và 5 biến áp thay thế, có số [M, jlmaudio.com/Neve transformer info]; luận văn Moore (Huddersfield) đo 1176, LA-2A, Fairchild 670, dbx165A [chặn bot, mở bằng browser]; bài đo 6 máy LA-2A [T]; ms-tas.com đo Neve 1081, Fairchild bằng APx515 [T]; Gearspace t=1106998 trang 6, đồ thị méo 3 module Colour của Bart HRK [T]; dataset SSL bus comp, DAFx25 và arXiv 2606.18573 [T]; tone3000 có nhiều capture Neve 1073, LA-2A [T].

Bẫy của capture neural: ESR 0,0001 nghĩa là năng lượng sai lệch chỉ thấp hơn tín hiệu khoảng 40 dB, nên hài yếu hơn khoảng −40 dBc từ capture không tin được. Dùng cho đáp tuyến, đường nén, hài mạnh. Đọc điều khoản của từng capture trước khi dùng.

## 4b. KIỂM LẠI MỤC 4 BẰNG NGUỒN ĐÃ MỞ ĐỌC (21/12) — thắng mục 4 khi lệch
- XÁC NHẬN: Cytomic MNA + quasi-Newton, gộp sẵn phần tuyến tính (cytomic.com/faq/decisions). Holters/Zölzer: tách hệ phi tuyến giảm O(N²)→O(N) mỗi vòng Newton, NHƯNG chỉ tách chính xác, không qua đường hồi tiếp toàn cục. Mačák/DAFx-12: bảng tra nhiều chiều nổ bộ nhớ (bảng 4D/7D gốc 53 GB mỗi bảng). Yeh/Abel/Smith 2010: K-method giải bằng Newton hoặc bảng N-D tính trước. pluginval mức 1–10, mức 5 là mức thấp nhất được công nhận, exit code 0/1 cho CI (mức 10 là chọn lựa của kit, không phải chuẩn ngành).
- SỬA: Simper 2017 chỉ là kế hoạch (solver CPU cố định "PDK" xuất hiện ở The Scream 2018; không suy ra "Newton cố định số vòng"); The Scream bảng tính trước chỉ ở bản non-HD. UAD: % DSP cố định là DSP SHARC dành sẵn, không chứng minh CPU native phẳng. Softube: engine tự sinh C từ mô hình rời rạc rồi tối ưu tay theo NỀN TẢNG, và chính họ nói chưa có cách để máy chấm độ khác biệt nghe được. Brainworx: oversample cao chỉ ở phần mạch quan trọng (≥176 kHz), "ca xấu nhất" là lý do trên DSP dành sẵn. Waves: lặp đo-nghe nhiều vòng, schematic "rất có ích" (không bắt buộc), fit nhiều phép đo để suy giá trị linh kiện kể cả ký sinh.
- KHÔNG CÓ NGUỒN CÔNG KHAI: hãng lớn dùng null test, ABX hay ngưỡng nghe định lượng. Đó là lựa chọn riêng của kit (tai máy chấm trong ear.py), không được viết là "chuẩn ngành". Chi phí mô phỏng mạch tăng theo lập phương số node (Wave Arts/Gardner, SOS 2010).
- Ý nghĩa cho M-B: hướng giảm CPU phẳng có nền khoa học thật (bảng tra có giới hạn chiều, tách hệ, oversample theo khối), nhưng KHÔNG có hãng nào công bố đã đạt "CPU phẳng native"; mục tiêu ≤1,10 là mục tiêu của kit, phải tự chứng minh bằng số.

## 5. PLAN (17/12 16 giờ, dựa trên số ở mục 3; đúng thứ tự)
> [21/12 15:15] MỤC NÀY LÀ LỊCH SỬ. Nếu mâu thuẫn với §0c thì §0c thắng; §0c là kế hoạch duy nhất còn hiệu lực. Không thêm việc mới vào đây.
**Luật cứng:** Không bước nào cần Thang đo, nghe, build. Không tăng phiên bản, không nói "đóng băng" trước khi việc 3 đạt. Bước nào trượt điều kiện dừng thì báo số và dừng, không đắp thêm.

**Việc 0. Kiểm lại người trước (≤ 30 phút).** Trong thư mục nháp: `python3 -B <evidence>/table_engine_20261217/tab.py preamp 2 3 256`, `tab.py jfetdi 2 4 512`, `net_eval.py 0.12039 0.5`. Số phải khớp `results.txt`, `results_net.txt` (NMR ±1 dB; ns tuỳ máy, chỉ xét độ phẳng). Thêm ít nhất 2 tín hiệu tự nghĩ ra để tìm chỗ sai. Lệch thì dừng, báo.

**Việc 1. Tiếng: kit tự tìm theo linh kiện. ĐẠT 17/12 tối** (a: `sources plan` TS500 hết dòng rác; b: truy vấn kit sinh cho VTB1847 và VTB1148 ra Woods + ruffrecords; c: đã so, kết quả ở V5 chỉ là "phù hợp"; số Woods đã đọc từ PDF gốc; `test_sources_plan.py` FAIL trên bản cũ; selftest rc 0, 254 PASS, chạy trước lần sửa tên hãng cuối cùng trong `_src_parts`; lô 2c chạy lại).
- Sửa `_src_plan` trong `sources.py`: truy vấn sinh từ từng linh kiện trong Bản đồ linh hồn (biến áp, transistor, đèn, lõi, opto) kèm "THD / distortion / measurement", và máy khác dùng chung linh kiện đó. Bỏ rác: mã sổ (S009), tên test point (TP2), link JUCE/GitHub, tên máy khác tìm như datasheet.
- S0/S1: trang chặn thì mở bằng browser; đồ thị thì dùng skill `pdf-reading` xuất ảnh, đọc ra CSV, đưa vào `targets.tsv` hoặc `fit_curve.py`. Nguồn đã có trong manifest phải lấy hết loại số, không chỉ số đang cần (lỗi #127, T1).
- Xong khi: (a) plan TS500 không còn dòng rác; (b) plan MP573 tự dẫn tới Woods và ruffrecords; (c) méo biến áp ra của MP573 được so với hai nguồn đó, có số, lệch nghe ra thì sửa netlist/model theo quy trình sẵn có. Không gate nào đòi phải có bench.

**Việc 2. CPU phẳng.** 2b ĐẠT trên nháp (V2, V3), 2a chưa đạt (V4), **việc kế tiếp: 2c** với bảng theo khối + omega. Điều kiện chấm mọi lõi từ nay gồm thêm trầm 20–120 Hz, không phân kỳ, mức vào tối đa của plugin, khung 43 ms (`attack.py`).
- Bộ chọn: ≤ 2 trục dùng bảng; nhiều hơn dùng mạng; cả hai trượt thì `os-pick` ghi FAIL và giữ Newton, nói rõ là không phẳng.
- 2a. MP573 trên nháp: cho mạng học cả dải núm P2 (thêm núm làm đầu vào) và mức clip. Đạt khi 5 tín hiệu nhạc NMR ≤ 0 ở +4/+18/+24 dBu tại P2 = 0,05/0,12/0,5/0,9, chậm nhất/nhanh nhất ≤ 1,10. Ngân sách: tối đa 3 lượt học. Trượt thì báo số, MP573 giữ Newton, đi tiếp 2b.
- 2b. JFET DI bằng bảng có thêm trục núm P1, cùng điều kiện. Một compressor có trạng thái nhớ (opto trong `fixtures/bridge_suite`).
- 2c. Đưa vào kit: `dk emit` sinh bảng/mạng thay lời giải trong plugin. Newton vẫn ở lại vì Oracle cần nó; chỉ xoá được các đường tắt CPU cũ của sản phẩm. Cần `torch` lúc tạo plugin cho mạch dùng mạng (không cần lúc chạy); hệ số phải học riêng cho từng sample rate nội bộ.
- Xong khi `os-pick` cho thấy hạ thêm một nấc là FAIL, và `audit-4b`, `verify-cpp`, pluginval PASS. Selftest đầy đủ một lần cho cả lô.

**Việc 3. Một gear mới đi trọn vòng** bằng gói slim, do phiên độc lập làm, không mở source kit. Xong khi có VST3 đạt mục 2. Chỉ khi đó mới lên phiên bản và gọi là đạt.

### Rủi ro đã biết
- Trang chặn tool (KVR, Gearspace, Huddersfield): mở bằng browser. Built-in browser phải bật ở tin đầu của chat mới; giữa chat không thêm được.
- Bảng phụ thuộc sample rate và núm nối vào khối phi tuyến: dựng ở `prepare()`, 0,01–0,5 s với mạch ≤ 2 trục. Mạng mất khoảng 25 phút học mỗi mạch trên 2 nhân.
- Ngang UAD về CPU là đích, hiện không có số so trực tiếp.
- Số CPU ở đây là lõi DSP trên VM, không so trực tiếp với 10 % của UAD. Chấm bằng độ phẳng và điều kiện (3).

### Việc treo, không chen vào plan
MP573: 2 dòng ACCEPT chờ Thang; nặng ở host 192k; `TR=800us` trong `mp573_gate/spice/models.lib`. B5: thiếu `search_log`. AB528 đang làm ở phiên khác. Project phụ: `docs/SECONDARY_PROJECTS.md`.

## 6. Luật làm việc (lời Thang)
- Kit đã gọi đóng băng ở 0.13.8 và 0.16.23, cả hai lần đều phải mở lại.
- Tiếng Việt, kết luận trước, ngắn. Việc đã làm kèm lệnh + số. Trước và sau mỗi việc tự hỏi: chắc chưa, tự kiểm chưa, có đáng không.
- Phương pháp: đọc nguồn đầy đủ, cân phương án, rồi mới đề xuất. Không đổi hướng giữa chừng khi chưa có số mới.
- TS500 (`VDLTS500_0_1_6`) đóng băng: chỉ kiểm, không sửa. `vstripx_src`: chỉ đồng bộ runtime; sửa khác phải hỏi. MP573 là mạch thử.
- Không có máy thật, không đòi đo máy thật, không biến nó thành gate. Skill có sẵn thì dùng, không viết lại thành tool. Không cổng nghe bằng một tai người; dùng ngưỡng tâm âm học.
- Không viết lại sha/bằng chứng bằng tay. Agent không ký ACCEPT.
- Không chạy lại test vô ích; không sửa thứ đang chạy tốt; không thêm file `.md` kế hoạch mới.

## 7. File nào để làm gì
| File | Dùng khi |
|---|---|
| `STATE.md` | đầu phiên: đích, hiện trạng, plan |
| `kit/AGENTS.md`, `kit/stages/` | luật và từng bước làm một gear |
| `docs/HANDOFF.md` | cách sửa/phát hành kit; §0 = bàn giao 18/12 (đọc trước khi làm tiếp) |
| `docs/AGENT_ERRORS.md` | trước khi nói "không có" hoặc "xong" |
| `docs/USER_PROMPTS.md` | lời gốc của Thang |
| `docs/CHANGELOG.md` | lịch sử phiên bản |
| `refs/soundskulptor/` | kho số Sound Skulptor; danh mục kho nguồn khác: `docs/archive/HET_CO_HANDOFF_20261214.md` mục 2 |
| `evidence/table_engine_20261217/` | bản thử tra bảng, chạy lại được |

## 8. KẾ HOẠCH GEAR MỚI: AB528 qua gói slim (18/12, phiên "Chạy gear mới bằng bộ slim"; Thang giao, tự chọn, không chờ duyệt)
> [21/12 15:15] MỤC NÀY LÀ LỊCH SỬ. Nếu mâu thuẫn với §0c thì §0c thắng; §0c là kế hoạch duy nhất còn hiệu lực. Không thêm việc mới vào đây.
**Chọn: AB528 (Sound Skulptor, class A mic pre, 2 biến áp, ghép trực tiếp).** Lý do: trúng nhiều đích nhất (bảng dưới), nguồn công khai đủ (schematic Rev 1.4, partslist, assembly, ảnh DC JPK, trang hãng, datasheet UTM2545/UTM3523), đã có S0–S4 chạy bằng slim 0.16.27 nên so lặp lại được. **Backup:** V-STRIP 1 (MU524 + EQP5 Pre/Post), rồi V-STRIP 4 (CP5176 + BA283). Bỏ khỏi vòng này vì: cần dựng netlist từ đầu, đích ít lớp khó mới.
**(a) AB528 làm dở (đọc từ DECISIONS + evidence trong zip, kit 0.16.25 rồi 0.16.27):** 0.16.25 `verify-cpp` dcok=0 (nút chỉ nối linh kiện phi tuyến, cond(K)≈1e11) -> 0.16.27 sửa: G4 null −160,7 dB; 18 config 17/18 PASS (Z6k_G1 −105,7 dB FAIL, chưa tìm nguyên nhân). os-pick chỉ 1 config (G4/1200, P1=1, −50/−30 dBu, V/FS ra 32 dBu): 2x + `--linearize LD1`, NMR −12,9 dB; Oracle rớt mẫu ở −25/−15 dBu (chưa giải). audit-4b chỉ G4 1k/5k. CPU 12,5 % (nhỏ) tới 36 % (clip) @96k stereo, 192k 25–58 %: KHÔNG phẳng, trên trần 25 % của gate. anchor FAIL 3/16 (D, J lệch 0,11/0,15 V; 5 Hz +2,5 dB = gap T2). `check --release` FAIL 11 mục (emit, tên file audit4b*, evidence chưa dẫn, UNVERIFIED chưa nêu, CPU). Quan sát kit 0.16.27: `dk bridge --set P1=1` vẫn ra kDefault 0,5 (regex pot0 đòi `}};`). Dùng được: netlist R1 (sha 0359b6fa, bom-diff + wire-diff PASS), sync_map, models.lib, targets, evidence; phải làm lại trên 0.16.29: mọi số DSP (runtime đã đổi).
**(b) Bảng đích (Thang 18/12: một mũi tên, càng nhiều đích càng tốt). ✓ = trúng, ~ = trúng một phần:**
| Đích | AB528 | V-STRIP 1 | V-STRIP 4 |
|---|---|---|---|
| Test slim như agent fresh, so lặp lại với lượt kit 0.16.27 | ✓ (có số cũ) | ~ | ~ |
| Persona modmaster, hook ít xâm lấn (biến áp thay, OUTPUT pot ép T1, Z/pad) | ✓ | ✓ | ✓ |
| Sản phẩm mới | ✓ | ✓ | ✓ |
| Ghép trực tiếp (Q3→Q4, đã làm kit vấp 0.16.25) | ✓ | ✗ | ~ |
| Biến áp vào và ra, gap méo trầm vs Woods | ✓ (2 cái) | ✓ | ✓ |
| BJT class A, V/FS và mức vận hành đúng chuẩn (clip +27,6 dBu) | ✓ | ✗ | ~ |
| Đo bán kính phổ ghép chéo để quyết bảng theo khối | ✓ | ~ | ✓ (JFET) |
| FASTPATH/LU/os-pick/trần OS qua gate như sản phẩm cũ | ✓ | ✓ | ✓ |
| `check --release` trọn vòng cho gear ghép trực tiếp | ✓ | ~ | ~ |
| Tái dùng khối có sẵn (runtime DK, lõi biến áp `core on`, MP573 BA283 để so) | ✓ | ✓ (MU524) | ✓ |
| Dữ liệu cho tài liệu kit (CASE_STUDY, AGENT_ERRORS) | ✓ | ✓ | ✓ |
| Nguồn công khai đủ ngay, không dựng netlist từ đầu | ✓ | ✗ | ✗ |
**(c) Bước, tiêu chí, rủi ro (thứ tự cứng; trượt thì báo số và dừng, không đắp thêm):**
1. Nhập `ab528_gate/` (bỏ `.bak`, telemetry, PDF trùng). Đạt: `gmk.py check --root ab528_gate` chạy, báo đúng các FAIL đã biết. Rủi ro: hash cũ lệch runtime.
2. Replay bằng gói slim 0.16.29 giải nén riêng, chỉ đọc tài liệu trong gói; ghi mọi chỗ vấp/mơ hồ/phụ thuộc agent vào `ab528_gate/CASE_STUDY.md`. Đạt: 18 config verify-cpp tái lập số kit27 (null, gain ±0,05 dB); Z6k_G1 tìm ra nguyên nhân hoặc ghi rõ. Giới hạn nói thẳng: tôi không phải agent hoàn toàn fresh (đọc STATE, memory); bù bằng cách chỉ dùng nội dung gói slim khi làm và so với lượt agent khác (kit27).
3. Tiếng (nguồn trước, không dùng proxy khi còn đường tìm): UTM2545/UTM3523 và biến áp tương đương (Woods, JLM, datasheet hãng), t519/t498 gốc, ON datasheet 2N6491/BC560C, relay AZ850; đóng hoặc ghi rõ G-T2 (5 Hz +2,5 dB), DC D/J; Oracle rớt mẫu mức nóng; calibrate V/FS ra theo clip +27,6 dBu và mức mic thực tế. Đạt: mỗi gap có bậc nguồn + số, hoặc NOT AVAILABLE có lý do; không bịa `*_SAT`.
4. Modmaster crazy work: 3–5 PROPOSAL xếp bằng `ac --sens`/`ear` (không bằng cảm tính), chỉ làm bậc thấp nhất nghe ra. Kill: không móc nào vượt ngưỡng tai có nguồn thì giao bản trung thành, ghi lý do.
5. CPU: os-pick mọi config ở mức vận hành, `rho_blocks` cho khối ghép trực tiếp (bảng khối CHỈ khi ρ nhỏ, như MP573 loại), FASTPATH/LU tái dùng, trần OS qua gate, bench stereo 96k. Mục tiêu một chữ số %/instance; "hết cỡ" = mỗi đòn bẩy có số hoặc bằng chứng loại. Rủi ro: 14 cổng phi tuyến giống MP573 nên có thể không xuống được; khi đó báo số thật.
6. Build VST3 + pluginval 10, audit-4b nhiều config/tần số/mức, `check --release`, CI Linux xanh, PR vào `feat/v1-kit-and-vstripx`. Sửa kit chỉ khi lỗi kit thật: test FAIL trước/PASS sau, VERSION + manifest.
**Kết quả 18/12 (kit 0.16.31, chi tiết `ab528_gate/DECISIONS.md`, bằng chứng `ab528_gate/evidence/`):** replay bằng gói slim tái lập kết quả của agent khác (17/18 config verify-cpp ở −50 dBu, 18/18 ở −40 dBu); tìm và sửa 2 lỗi kit thật (pot mặc định của config có GMIN-shift; re-emit release chỉ đọc 60 dòng header). VST3 Linux + pluginval 10 SUCCESS. `check --release` AB528 còn FAIL thật: 4 card PROXY (onsemi/Nexperia bị chặn host trong phiên), anchor 3/16 (D, J, 5 Hz = gap T2), audit-diff Q2_COLL 1,7 mV. CPU 17…60 % stereo @96k (VM), đòn bẩy đã loại bằng số: FASTPATH/tol, OS 1x, bảng khối (ρ GS 20 > 1), linearize thêm. Modmaster: hài BJT ≤ −63 dBc mọi móc, chỉ C10 (LF) nghe được; lõi biến áp UTM NOT AVAILABLE. CI chạy `check --root ab528_gate` (không release).

## 9. BÀN GIAO CUỐI 18/12 (agent mới chỉ đọc git: đọc mục này sau §0)
> [21/12 15:15] MỤC NÀY LÀ LỊCH SỬ. Nếu mâu thuẫn với §0c thì §0c thắng; §0c là kế hoạch duy nhất còn hiệu lực. Không thêm việc mới vào đây.
**Đã làm (đều có CI xanh, đã merge vào `feat/v1-kit-and-vstripx`):** 0.16.28 bảng cổng preamp 7T (CPU 94,3 -> 1,8 %); 0.16.29 tín hiệu bass vào os-pick; 0.16.30 stereo dùng chung bảng; 0.16.31 AB528 (`ab528_gate/`, 18 config) + 2 sửa kit (pot mặc định gear GMIN-shift; re-emit `check --release` đọc cả header) + CI chạy `check --root ab528_gate`.
**Phép thử agent-độc-lập: mới đạt MỘT PHẦN.** Replay AB528 bằng gói slim ra đúng kết quả của agent kit 0.16.27 (verify-cpp 17/18 ở -50 dBu, 18/18 ở -40), nhưng agent chạy đã đọc STATE/memory trước nên KHÔNG phải ngữ cảnh sạch. Phép thử sạch vẫn chưa làm (cần gear mới, agent không đọc STATE).
**AB528 CHƯA phát hành:** 4 model PROXY (2N6491, BC560C, LED, Z5V1: onsemi.com/assets.nexperia.com bị proxy chặn), lõi biến áp UTM2545/3523 không có dữ liệu B-H/THD, anchor 3/16, audit-diff Q2_COLL 1,7 mV, chưa Windows/macOS/DAW/ABX. CPU stereo @96k 17-60 % (không một chữ số); đã loại bằng số: FASTPATH/tol, OS 1x, bảng khối (rho 4-24), linearize thêm. MP573 vẫn ~92 % (Newton), không đụng.
**Nợ kit (chưa sửa):** `dk bridge --config` bỏ qua `--set` toàn cục (phải thêm P1=1 vào từng config); một `--level` chung cho 18 config gain làm Z6k_G1 FAIL ở -50 (dùng -40); nhãn os-pick "kept nonlinear (heard)" liệt kê D5 gây hiểu nhầm; slim doc chưa có hướng dẫn chọn V/FS theo gear; README cần `apt-get update` trước ngspice; `compiler.py` của SAT và TS500 chưa vá STB_GNU_UNIQUE; X8 TS500 chưa đóng; gap méo biến áp trầm vs Woods (NMR <= -18 dB). Bẫy CI: tên bước YAML không được chứa ": ".
**GroupDIY: dossier CHƯA đọc hết.** Đã đọc một phần (Calrec PQ 1061, Portico, BA-6A); chưa đọc: Calrec PQ 10, Neve Portico Pre, DIY DUAL GE, [BUILD] The F, DB54, GSSL add-on, TG1 Zener, PYE, SB4000, STA Level. Dossier: `refs/groupdiy_dossier_20261218.md` (chỉ lấy ý tưởng chung). curl tới groupdiy bị chặn; browser pane đọc được bằng JS fetch + DOMParser.
**Hoãn:** JFET DI/opto qua bảng khối (CPU đã nhỏ); MP573 chỉ còn tối ưu Newton hoặc giảm bậc state khi có số SPICE.
**Xoá được (Thang xoá tay, API 403):** nhánh `fix/ospick-bass-signal-0.16.29`, `fix/tblshare-rt-0.16.30`, `feat/preamp7t-port-table`, `feat/ab528-gear`.
**Việc tiếp theo do Thang chọn.** Không tự chạy lại AB528/GroupDIY/MP573.
