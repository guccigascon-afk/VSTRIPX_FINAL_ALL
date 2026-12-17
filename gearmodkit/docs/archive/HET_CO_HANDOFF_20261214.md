# HẾT CỠ — bàn giao cho agent sau (14/12/2026)

Vào bằng `START_HERE.md` (gốc repo); prompt giao việc: `docs/PROMPT_AGENT_HET_CO.md`. Trạng thái 14/12: **CHƯA hết cỡ**: QUEUE: MP573, MU524, LA502, LA502T, TS500 đã đọc đủ (xem cột status); các board còn lại (CP4500, CP5176, CP554, MP566, EQP501, EQ573, AB528, MC624…) còn SKIMMED/TODO. MU524 có bảng 13 điểm t347 m1907 (SS100) chờ anchor qua DK/tube (`refs/soundskulptor/QUEUE_staff_numeric_posts.tsv`), 20/22 unit chưa anchored (`COVERAGE.tsv`).
Đọc cùng: `STATE.md`, `kit/AGENTS.md`, `docs/AUDIT_BRIEF.md`, `docs/AGENT_ERRORS.md` (#107, #108), `docs/USER_PROMPTS.md`.

## 0. Ràng buộc từ Thang (không bàn lại)
- **KHÔNG có máy thật.** Không bao giờ đề nghị "đo máy thật". Dữ liệu "máy thật" chỉ là: bench của builder/staff trên forum, tài liệu hãng, capture MU524 của chính Thang.
- **"Hết cỡ" = tự đào hết nguồn có thể, tự so với netlist, báo số.** Không kết bằng danh sách "chưa làm / chưa đọc / mới chỉ…". Việc chưa làm được phải nói rõ vì sao (tool/nguồn chặn) và đã thử gì.
- Không hỏi lại khi đã có hướng: quyết và làm. Không liệt kê option. Không "xong/khớp" thiếu lệnh + số. "Chắc chưa?" = chạy lại lệnh.
- Thang đã giao toàn quyền kỹ thuật (14/12): KHÔNG có việc nào chờ Thang, không hỏi lại.
- Mục tiêu: (1) BỘ KIT dùng được cho nhân sự white-box không biết C++, mọi dòng/.py/gate/test có giá trị đúng tinh thần GMK, mọi "xong" có lệnh + số; (2) "hết cỡ" trên unit sản phẩm (TS500, MP573, MU524, TrueGrit) là phương tiện: neo netlist bằng số công khai để kiểm chứng kit và sửa lỗi kit/netlist. Việc không phục vụ (1) hoặc (2) thì bỏ.
- Đổi baseline được phép khi có evidence máy/schematic + số trước/sau (ghi DECISIONS). Không PR mới, không merge (PR #2 giữ OPEN). Không commit `*/evidence/telemetry.jsonl`. Agent không ký ACCEPT (chữ ký người, không chặn việc của agent).
- Không tắt TLS, không giả danh/vượt chặn. groupdiy 403 từ shell: dùng Claude in Chrome (Chrome thật của Thang).
- Trước khi viết "không có dữ liệu": kiểm kê mục 2 (lỗi #108).

## 1. Đã làm (có lệnh + số, đã push, nhánh `feat/v1-kit-and-vstripx`)
| Unit | So với | Kết quả | Evidence |
|---|---|---|---|
| TS500 | JPK t134 TP1..TP7 (0,4 VAC, SAT left, BIAS right, pots 10) | TP1 −0,17, TP2 −0,01, TP3 +0,04, TP6 0,00, TP7 +0,18 dB; `anchor` PASS fit=2 holdout=3 | `VDLTS500_0_1_6/tests/probe_sweep_20261214.{py,txt}`, `tests/anchor_main_20261214.txt`, `targets.tsv` |
| TS500 | Bảng hãng t83 m377 (speed/BIAS) | hình dạng ≤0,2 dB; tuyệt đối lệch +4,9…+7,0 dB, nguyên nhân = ratio T2 (mục 5); giả thuyết S1‖S2 đã bị bác | `DECISIONS.md` (Trả lại từ DSP), `tests/probe_t2_ratio_20261214.txt` |
| TS500 | JPK t246 | TP7 −3,9 dB nhưng 4,8 V tự mâu thuẫn (copy t134?) | cùng file sweep, UNVERIFIED |
| MP573 | JPK t5 m5 DC A..L (REV2.2) | `anchor` PASS fit=1 holdout=13 fails=0 (14 hàng, T13/T14 = VPM/VP; K = dây vàng A2_OUT 22,15 vs 22,3 V) | `mp573_gate/targets.tsv`, `reports/anchor_MP573_20261214.txt` |
| MP573 | JPK t5 m5 AC (0,5 VAC) | T1 pin7 +0,15, TP1 +0,33, dây vàng +0,30 dB | `reports/probe_t5_ac_20261214.txt` |
| MU524 | SS t352 m1950 | T1 pin2-5/7-10 = −7,63 dB vs netlist 2:1 = −6,02 → lệch −1,6 dB | `refs/soundskulptor/probe_mu524_t1_20261214.txt`, FACTS SS045 |

## 2. Kho nguồn (kiểm kê trước khi nói "không có")
- `gearmodkit/refs/soundskulptor/FACTS.tsv` (100 dòng SS001–SS100, 11 cột, mỗi dòng có URL gốc), `images/` (ảnh post, `mp573_t5_a75.jpg` = ảnh board điểm A..L), IMAGES.tsv (sha).
- `gearmodkit/VDLTS500_0_1_6/docs/TS500_HW_EVIDENCE_FORUM.md`: bảng test, TP trace (cả máy Christoph), SAT L/C/R 5 máy, bypass H3 ≈ −60 dBc, T2 out/TP7 = 1,88, fit `kCoreSatH`.
- `donors/VDLMU524_Hardware_1_2_1_Source.zip` → `VDLMU524_Hardware/reports/newgreenmu_R0|R1.wav_ch1_REPORT.txt` = capture MU524 thật của Thang (UR22 mkII, 70 sweep, H1/H2/H3/H5; R0 comp, R1 limit), `session.txt`; `netlist/mu524.net` (MU524-G0 9faf3753), `DECISIONS.md`, `HANDOFF_MU524.md`.
- `mp573_gate/`: `sources/manifest.tsv` + `sources/ev/*` (S001.., `mp573_jpk_t5_m5.txt`), `docs/DECISIONS_MP573.md`, `reports/gain_12pos_vs_manual_20261214.txt` (gain MP573 theo vị trí switch), `reports/anchor_trial_MP573_20261214.txt`.
- Ngoài repo (có thể mất, tải lại được): forum SMF `soundskulptor.com` (curl được; `posts.json` 3442 post trong `/tmp/ss_raw/`), `skdocs/*.pdf`, product pages.
- groupdiy (Chrome thật): thread 33492 đã đọc hết (quảng cáo); 38353 (STS, 83 post) và 40941 (quad TS500, 41 post) tải về, đọc một phần; 40529 (MP573), 53081 (CP5176), 72027 (tape harmonics ~3 %) mới thấy tiêu đề/snippet.
- Số THD/hài máy Sound Skulptor trên mạng: **chưa tìm thấy bảng nào (KHÔNG có nghĩa là không tồn tại).** Đã quét: 162 post TS500, manual, product pages, groupdiy 33492, WebSearch chung (14/12 chạy lại 2 truy vấn: chỉ ra trang đo lường chung, không có gì về SS). Dữ liệu TS500 trong `TS500_HW_EVIDENCE_FORUM.md` chính là số công khai lấy từ forum SS, nên các unit khác có thể có ở chỗ chưa đào: groupdiy 38353/40941/40529/53081 (đọc đủ + ảnh), post của người dùng (Dolbah, PACO, egelmett…) trong posts.json, gearspace, reddit, YouTube/Facebook mô tả bản build, diyaudio, forum không phải tiếng Anh. WebSearch không đủ: dùng Chrome vào trang cụ thể. Chỉ có hiện tại: manual STS "chủ yếu hài 3", CP5176 "Distortion mode ≈ 3 % hài 2", TS500 bypass H3 ≈ −60 dBc (builder), capture MU524 của Thang.

## 3. Phương pháp (lặp lại cho mọi unit)
1. Lấy điểm test của hãng/staff (TP, điện áp DC, tỉ số VAC, bảng gain) kèm URL post + cấu hình công tắc/pot nêu trong post.
2. Dựng cấu hình trong netlist. `--set`: SWITCH HI/MID/LO (MID=open), POT/TRIMMER = phân số x. DG412 mask 4 chữ số theo cặp pin (2,3)(6,7)(10,11)(14,15), 1 = đóng.
3. AC: **`gmk.py spice ac`** (ngspice, có Q/J/D/XFMR thật), KHÔNG dùng `gmk ac`/`anchor fr_db` qua transistor hoặc biến áp (Q/J/D/V để hở, XFMR lý tưởng, tube hở). Cú pháp: `spice ac <net> --models <lib> --map <sync_map> --gnd <nodes> --in A,B --out C[,D] --board B --set K=V,.. --f 1000 [--rs R]`; in dòng 1 kHz rồi CSV; gain = dB so với input vi sai; nội suy log-f.
4. DC: `anchor` với metric `tp_v` (cond `node=<NODE>`) chạy DK op. Mỗi `targets.tsv` phải có ≥1 hàng `holdout`; khai `- targets: targets.tsv` trong Gate.
5. Lưu script + kết quả `.txt` tái chạy được (`python3 -I`), DECISIONS/FACTS dòng có ngày, `gmk check --root .` PASS, commit + push.
6. Độ phân giải máy: DMM 2 chữ số ≈ ±0,2 dB; sai khác đơn vị ±10 % (0,8 dB); 10 kHz do đồng hồ → bỏ. Ngưỡng tai trong kit: 0,1 dB. Chỉ coi là phát hiện khi vượt độ phân giải.

## 4. Việc tiếp theo (agent sau tự làm, theo thứ tự giá trị)
0. ~~TS500 T2 ratio~~ XONG 14/12 (netlist r4, `VDLTS500_0_1_6/DECISIONS.md` block r4; DSP không cần sinh lại; 4b SỬA còn lại không do T2).
1. **MU524**: lõi là mô hình hành vi C++ (`source/CompModel.h`, đã fit capture R0/R1), KHÔNG phải netlist-DK, nên điểm TP của mạch gốc (bảng 13 điểm SS100 t347 m1907, GR SS072, SS045 TP3) chỉ so được nếu thêm lớp so sánh (probe `tools/block_probe.cpp` hoặc mô phỏng tube riêng). Cân nhắc giá trị trước khi làm: model đã khớp capture thật ≤0,34–0,47 dB. Điểm đã có: SS072 (TP6 −2 V → −3 dB @ 4,25 VAC; TP6 −3,6 V → −6 dB @ 3,00 VAC; OUT 6,0 VAC JMP1 off; B+ 45–48 V; heater), SS045 TP3 1,8 VAC (±20 %), SS046 (1,5 VAC → > 15 dB GR). Ghi chú: input level của SS045 không nêu → chỉ so tỉ lệ. Đối chiếu bổ sung với capture R0/R1 (đã fit alpha_eff 1.2.1).
2. **MP573 thêm cấu hình**: `reports/gain_12pos_vs_manual_20261214.txt` đã có gain từng vị trí (vd MIC40 +37,625 dB); tìm điểm số máy khác (SS001, SS002, các post trả lời builder) cho vị trí gain/Z/pad khác, thêm hàng `targets.tsv` — chỉ khi có số nguồn.
3. **Đọc ảnh trong post** (đồ thị, ảnh scope/DMM) cho TS500/MP573/MU524/CP554/LA502: ảnh đã tải ở `refs/soundskulptor/images/`, các post chưa tải ảnh thì lấy bằng curl từ SMF; `attach=14` t85 trả 404 (đã ghi).
3b. **Ảnh imgur trong post người dùng** (WebFetch bị chặn site, không vòng; mở bằng Claude in Chrome): MP573 t339 m1879 (PACO, 6 ảnh: sine 1 kHz −18 dB, chế độ Line vs tăng output transformer, JPK trả lời "bình thường nếu còn xa bão hòa" m1881); ảnh REW/Smaart ở MU524 t467 m2679 (DaftFader), t426 m2388 (egelmett, chênh 13 dB quanh 10 kHz), MP573 t7408 m10982. Danh sách ảnh: lấy từ cột `images` của `posts.json`.
4. **groupdiy qua Chrome**: đọc đủ 38353, 40941, 40529 (MP573), 53081 (CP5176). Mẹo: `fetch` cùng origin trong `javascript_tool`, selector XenForo `article.message .bbWrapper`; output bị cắt ~1000 ký tự và hỏng quanh `{ [` → bỏ `[]{}"`, trả từng mảnh nhỏ. Có ảnh/đính kèm thì tải bằng fetch trong trang.
5. **SS-forum**: đã quét bằng regex ra 265 post staff có số (QUEUE). Còn lại: post không phải staff (Dolbah, PACO… người dùng đo) và post staff <2 token số: quét thêm bằng từ khóa (measured, TP, VAC, THD, harmonic); thêm vào FACTS (UNVERIFIED) với URL gốc.
6. **Netlist cho unit khác: KHÔNG làm mặc định (đã rút lại 14/12).** Netlist chỉ có nghĩa khi Thang định làm plugin từ unit đó; dựng cho 19 unit không ai yêu cầu là việc vô nghĩa (luật "không chữa lợn lành, không đuổi theo thứ vô nghĩa"). Unit đang có sản phẩm/donor thật: TS500, MP573 (V-STRIP X), MU524 (VDLMU524 Hardware, donor Retro Doublewide II), TrueGrit (`TrueGrit_R4_S5_fixed.zip` trong Project). Với các unit này "hết cỡ" = lấp khoảng trống **linh hồn/độ chính xác** của chúng (mục 4.1, 4.2, 4.3, 4.4 + TrueGrit). Unit khác: chỉ gom số vào FACTS/QUEUE (rẻ) để khi Thang chọn donor mới thì dữ liệu đã sẵn; dựng netlist khi Thang nêu tên unit.
6b. **Hàng đợi 219 post staff** `refs/soundskulptor/QUEUE_staff_numeric_posts.tsv`: đọc từng post, trích số vào FACTS, đặt cột status. Mẫu đã thấy trong MP573: DCR vào/ra XLR (48 Ω / 42 Ω), DCR cuộn T2, LED đỏ ≈ +24 dBu (3 dB dưới clip), điểm J/K, TP2 = −9 V so 0V.
7. **Nghe/ABX, 4b**: việc của người. Agent chỉ chuẩn bị `abx make`.

## 5. Phát hiện mở
- **TS500 T2 ratio (tìm ra 14/12; VIỆC ĐẦU TIÊN CỦA BẠN, đã được giao quyền sửa):** schematic = sơ cấp song song, thứ cấp nối tiếp (đúng dây), nhưng netlist `T2 XFMR 1:2` làm bộ giải hiểu theo từng cuộn, tổng 1:4 (XLR/TP7 = 3,62; phần cứng 1,88). Với 1:1 chẩn đoán, 6 ô bảng hãng t83 lệch ≤1,0 dB (trước +4,9…+6,5 dB). Evidence `VDLTS500_0_1_6/tests/probe_t2_ratio_20261214.{py,txt}`, DECISIONS (Trả lại từ DSP). Chưa đổi netlist. Làm: sửa ratio 1:1 mỗi cuộn, `lock`, sinh lại DK/DSP, 4b, ghi số trước/sau (XLR −6 dB, méo tầng ra giảm: `tests/probe_t2_thd_20261214.txt`), kiểm lại các mục SỬA của 4b có đổi không. `T2_LM` = 10 H là placeholder.
- T2 THD (14/12): `VDLTS500_0_1_6/tests/probe_t2_thd_20261214.txt` — T2 khóa (1:4 hiệu dụng) làm TP7 nén 1,75 dB ở −10 dBu và 4,6 dB ở 0 dBu, H2 −15,8 dBc ở −10 dBu (1:1: −88,4). Không chỉ lệch mức: ảnh hưởng méo. Chưa kiểm liên hệ với danh sách SỬA của 4b.
- TS500 4b SỬA: Hi 0 dBu H3/H5, Mid 15 kHz alias, Lo H3 3 dBu (trong DECISIONS).
- MU524 T1 ratio −1,6 dB so với "2:1" (chưa xác minh, 1 post).
- MP573: ánh xạ chữ→node theo vai trò linh kiện, chưa xác minh từng linh kiện; TP1=A1_OUT, dây vàng=A2_OUT là giả định.

## 6. Bẫy đã dính
- #108: nói "không có số hardware" sau khi chỉ tìm SS-forum TS500; bỏ qua `TS500_HW_EVIDENCE_FORUM.md` và MU524 `reports/`.
- #107 (họ lỗi): kết luận từ một phần dữ liệu.
- Config anchor TS500 cũ sai (SAT mặc định MID, U6=1001, P1 mặc định); "mask 1100 sai cho 15 ips" là kết luận sai, mask đúng.
- Đề nghị "đo máy thật" nhiều lần dù Thang đã nói không có máy.
- Kết thúc bằng câu hỏi quyết định ("lại hỏi").
- Nói repo có CP554/CP5176 netlist (không có; chỉ TS500, MP573, MU524, V-STRIP X).

## 7. Mẫu báo cáo cuối phiên
Đầu câu: kết luận một dòng. Sau đó bảng `unit | nguồn (URL/post) | lệnh | số model vs số máy | PASS/lệch`. Dưới: "không làm được" chỉ ghi kèm lý do kỹ thuật + đã thử gì. Không nhắc máy thật, không hỏi lại.

## 8. Vượt 403 (quy trình hợp lệ, đã dùng được)
- Cấm: tắt TLS (`--ignore-certificate-errors`, `curl -k`), giả danh, mirror/cache lách chặn. Đã bị chặn một lần; không thử lại.
- soundskulptor.com: curl trực tiếp được (UA trình duyệt thường).
- groupdiy.com: 403 từ shell. Dùng **Claude in Chrome** (Chrome thật của Thang): nạp tool bằng MỘT lần ToolSearch `select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__javascript_tool,mcp__claude-in-chrome__get_page_text,mcp__claude-in-chrome__read_page,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__tabs_close_mcp` → `tabs_context_mcp` → mở tab mới → `navigate` thread → `javascript_tool` chạy `fetch(url)` cùng origin các trang `/page-N`, đọc `article.message .bbWrapper`, trả từng mảnh ≤ ~900 ký tự (bỏ `[]{}"`). Ảnh: `fetch` blob trong trang rồi đọc bằng ảnh chụp/`get_page_text`.
- Nếu extension không kết nối: nói rõ, dùng browser khác theo thứ tự session cho phép (built-in, cloud browser), không dừng. Nếu mọi browser đều không có: ghi `BLOCKED:<lý do>` vào queue/COVERAGE, làm tiếp phần khác.
- Chặn khác (PDF 404, guest không thấy ảnh): thang 403 ở `kit/AGENTS.md` dòng 73 (retry → Wayback → distributor → browser → …), ghi mỗi lần thử vào `sources/search_log`.

## 9. Việc của TrueGrit
`TrueGrit_R4_S5_fixed.zip` chỉ có trong Project claude.ai (không có trong repo, COVERAGE ghi 3 dòng FACTS, 1 post queue). Agent: `project_read` lấy zip, giải vào thư mục sạch (python `-I`), đọc README/DECISIONS của nó, rồi áp mục 3.

## 10. Kết quả quét post người dùng (14/12)
Regex THD/harmonic/dBc/FFT/REW + số trong post không phải JPK: 33 post, 14 chứa từ khóa méo. Không có bảng THD/hài nào dùng được; chỉ có TS500 t85 m400/m423 (bypass H3 ≈ −60 dBc, đã ở SS084) và ảnh phổ nằm ở imgur (mục 4.3b).

## 11. CHƯA LÀM — danh sách đầy đủ (14/12/2026, tick khi xong kèm lệnh + số)
Dữ liệu đã có, chưa so với netlist:
- [x] MP573 DCR: T2 7,6|6,4 / 21 Ω vs sync_map 8/21; XLR 48 / 42 Ω = 24+24 / 21+21 → khớp (FACTS SS087, SS088).
- [x] MP573 clip: model LINE30 1 kHz H3 −83 dBc ở +27,7, −35 dBc ở +28,7 dBu vs máy "≈ +27" (`mp573_gate/reports/clip_LINE30_1k_20261214.txt`); không sửa (điều kiện máy không nêu). LED không mô hình.
- [ ] MP573: thêm cấu hình gain/Z/pad khác vào `targets.tsv` (hiện chỉ MIC40, trim min); TP1=`A1_OUT` và dây vàng=`A2_OUT` chưa xác minh từng linh kiện; chữ C→`VPM` là ứng viên.
- [x] TS500: DCR 5,2/23 Ω = sync_map 10,4‖10,4 / 11,5+11,5; T2 ratio sửa (netlist r4); MP573 T1/T2 đúng tỉ số mỗi cuộn; MU524 T1 2:1 chưa rõ per-winding, T2 UNVERIFIED (model MU524 là hành vi, không dùng tỉ số này).
- [ ] MU524: bảng 13 điểm SS100 (t347 m1907), SS072 GR, SS045 TP3 — cần lớp so sánh với `CompModel.h` (mô hình hành vi), cân nhắc giá trị; T1 ratio −1,6 dB chưa xác minh.
- [ ] LA502/LA502T/CP4500/CP554/CP5176...: số trong FACTS chưa có netlist, chỉ dựng khi Thang nêu tên unit làm donor.
Dữ liệu chưa đọc:
- [ ] QUEUE: 28 SKIMMED + 89 TODO (CP4500 28, CP5176 14, CP554 12, MP566 14, EQP501 10, AB528 9, MC624 7, EQ573 6, MP512 5…); post staff có <2 token số và post người dùng (Dolbah, PACO, egelmett…) ngoài 33 post đã quét.
- [ ] Ảnh imgur/attachment trong post (mục 4.3b), ảnh EQ573/EQ573-II 404 khi khách, `attach=14` t85 404.
- [x] groupdiy 38353, 40941, 40529, 53081 đọc qua Chrome 14/12 (lọc bài có số + danh sách ảnh: ảnh build), 72027 (tape thật, không phải kit): không có số đo THD/level của máy SS.
- [ ] Ngoài SS/groupdiy: gearspace, reddit, YouTube/Facebook mô tả bản build, diyaudio, forum tiếng khác; thử cả tên sản phẩm + "THD", "harmonics", "scope".
- [ ] TrueGrit (`TrueGrit_R4_S5_fixed.zip` chỉ ở Project): chưa mở, chưa có số bench.
Kiểm thử/kit (việc của agent, không đổi tool thì không cần bump):
- [x] `gmk selftest` kit 0.16.7 (14/12 tối): **selftest PASS**, rc 0; TS500 `check --release --allow-accept` PASS.
- [ ] `vstripx_src` không có Gate (`gmk check` FAIL "no netlist" là đúng như thiết kế).
- [ ] TS500 4b SỬA còn lại (sau card BZX55C2V4, `tests/diag_4b_modes_zener_20261214.txt`): Mid H3 0/3/6 dBu (sản phẩm cao hơn 6–7 dB), Lo H3 3/6 dBu (không do đầu gối rail, không qua zener), alias 15 kHz −67,4 dBc. Chưa xác định nguyên nhân.
Việc của người (agent KHÔNG làm): ABX/nghe; build Windows/macOS/CI; ký ACCEPT (`APPROVALS.tsv`); quyết định merge PR #2 (hiện: không merge, chờ người khác kiểm).

## 12. Cập nhật 15/12 (thắng các dòng mục 11 khi khác)
- TS500 4b: Mid H3, Lo H3, alias 15 kHz Mid đã xử lý; còn Hi 6 dBu null −41 dB.
- MP573 vs thông số hãng: FR, THD, input impedance trong spec (`mp573_gate/reports/spec_vs_netlist_20261215.txt`). Không phủ: EIN, DI, 40–50 kHz.
- Forum TS500/MP573/MU524 crawl lại 15/12: bài có từ khóa đo đã lọc; ảnh tải được (ibb, attachment) là phổ nhạc/ảnh board/báo lỗi, không có số THD/FR dùng được. imgur và gearspace bị công cụ đọc web từ chối, postimg bị chặn từ shell: không lách. Chưa đọc: ảnh imgur MP573 t339 m1879, t228 m1199.
- TrueGrit zip: không có trong repo lẫn Project.

