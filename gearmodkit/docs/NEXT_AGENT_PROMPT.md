# SỔ VIỆC (nguồn duy nhất cho: đích, việc đang làm, việc còn lại)

> **BÀN GIAO 23/12:** bản sổ mới nhất nằm ở nhánh `docs/ledger-2312n`, cùng file này (`git fetch origin docs/ledger-2312n && git show FETCH_HEAD:gearmodkit/docs/NEXT_AGENT_PROMPT.md`). Đọc THẺ NỐI VIỆC ở đó. Xóa dòng này khi nhánh đó đã merge.

> Tự nạp vào mỗi phiên và sau mỗi lần compact qua `CLAUDE.md` ở gốc repo. Giữ dưới 100 dòng. Chi tiết và số đo ở file được trỏ tới, không chép lại đây.

## 1. Đích (mọi việc phải phục vụ một trong ba)
- **Đ1 Kit 1.0:** một kit, nhiều gear; người không biết C++ và agent LLM bất kỳ cài được, dùng được; máy chặn làm ẩu.
- **Đ2 Gear giống máy thật** tới mức làm thêm cũng không giống hơn, chỉ bằng số liệu có nguồn. **KHÔNG có máy thật; cấm đòi đo máy thật hoặc viện cớ đó (Thang 08/12, 12/12, 14/12, 17/12, 23/12).** Thiếu số thì đào theo thang ở `kit/AGENTS.md`. Thứ tự: `rude_tube` → TS500 → MP573.
- **Đ3 CPU thấp nhất và phẳng nhất có thể**, in số đo thật.

## 2. Cách làm (chống quên, chống lẫn)
1. Mở phiên hoặc vừa compact: đọc file này, chạy `git fetch` và xem PR mở, rồi làm dòng trên cùng còn mở.
2. Thang gửi yêu cầu hoặc tài liệu: thêm NGAY một dòng vào §4 trước khi làm; lời gốc vào `USER_PROMPTS.md`; tài liệu ghi sha256 và phần chưa lấy.
3. Nói "sẽ làm" thì phải có dòng ở §4. Không có dòng thì không được nói.
4. Việc vặt, dò log, đo tool: subagent. Agent chính quyết định, duyệt, merge. Kết quả subagent chép vào sổ trước khi làm việc khác.
5. KHÔNG tự viết tool khi đã có sẵn. Tra `kit/TOOLS.md`, rồi tìm hết các kho, ghi truy vấn đã chạy. Muốn viết phải có bằng chứng tool có sẵn không làm được.
6. Yêu cầu hiểu theo nghĩa rộng nhất hợp lý; nếu thu hẹp phạm vi phải nói ra, không lặng lẽ cắt.
7. Xong = lệnh + rc + commit ghi ở cột cuối, rồi chuyển dòng xuống §5. Hết lượt thì commit sổ.

## 3. Luật không thương lượng (Thang)
- **Strict TDD:** viết test FAIL (RED) trước → sửa tối thiểu → PASS (GREEN) → verify. Không nới ngưỡng để qua.
- **ĐẠT = lệnh + `rc` trong cùng phiên.** Không tin lời agent trước nếu chưa chạy lại.
- **Nhánh & PR:** Kit chỉ PR vào `feat/v1-kit-and-vstripx`; `gmk-gears` qua PR vào `main`. Không force-push, không rewrite history. **Thang duyệt sẵn (23/12): push, mở PR và merge PR trong 2 repo này khi test/CI đạt, KHÔNG dừng lại hỏi.** Kit merge trước, gears ngay sau rồi chạy lại CI gears. CI kit `skipped` trên PR cùng repo, chạy thật sau merge: phải xem kết quả đó.
- **Không đóng băng** thứ chưa hết cỡ. **`ACCEPT` chỉ người ký** (`--approvals FILE` ngoài Project), agent không tự ký. MP573 S002–S004: Thang ĐÃ ACCEPT 23/12, không hỏi lại.
- **Không tạo file `.md` kế hoạch mới:** sửa tại chỗ `STATE.md`, `HANDOFF.md`, file này.
- Trả lời tiếng Việt, ngắn gọn, kết luận trước, không hỏi việc kỹ thuật nhỏ.

## 4. Việc mở (làm từ trên xuống)
**KẾ HOẠCH THEO MỐC (Thang 23/12: "phải tính đường lui khi hết token"). Xong mốc trên mới mở mốc dưới. Mốc xong = đã merge, dùng được, kể cả khi không ai làm tiếp.**

| Mốc | Xong khi (đủ cả, có lệnh + rc) | Việc |
|---|---|---|
| **M1 `rude_tube` trọn vẹn** | a) DSP từ R7 khớp ngspice, `audit-4b` đạt; b) trầm 20–200 Hz giải thích được, số đoán ghi rõ dải sai; c) Thang nghe WAV; d) CPU giảm mà null so với bản khóa ≤ −100 dB; e) VST3 + pluginval 10; f) `check` rc=0; g) PR gears merge, CI xanh | #8 → #23 |
| **M2 Kit gọn** | `feat/kit-diet`: xóa lệnh thừa, bước tay thành hướng dẫn S0/S1, 3 gear cho verdict như trước, selftest đầy đủ xanh, merge | #30, #33 |
| **M3 TS500** | Bản vẽ và trị số đã soát, chỗ fit tay có nguồn hoặc ghi dải sai, rồi như M1 | #32, #9 |
| **M4 MP573, V-STRIP X** | Đo và giảm CPU, rồi như M1 | #10, #20 |
| **M5 Kit 1.0** | Máy sạch và LLM khác chạy được một gear | #25, #13, #14 |

**NỐI VIỆC Ở CHAT MỚI (chỉ cần một câu, không prompt lại từ đầu):** "Đọc `gearmodkit/docs/NEXT_AGENT_PROMPT.md` ở nhánh `feat/v1-kit-and-vstripx` của `guccigascon-afk/VSTRIPX_FINAL_ALL`, làm tiếp THẺ NỐI VIỆC." PHẢI nói tên nhánh: nhánh mặc định `main` không có `CLAUDE.md` nên chat mở trên `main` không tự nạp sổ này. Agent nhận việc: `git fetch` cả hai repo, xem PR mở, làm dòng trên cùng chưa xong của THẺ. Repo giữ public nên Actions không tốn phút.

**ĐƯỜNG LUI (hết hạn mức có thể đến bất cứ lúc nào, không báo trước):**
1. Tối đa **2 subagent nặng**, một gear mở. Không mở mũi mới khi mũi cũ chưa merge hoặc chưa cất.
2. Chia việc thành bước nhỏ; mỗi bước xong là commit + push. Kết quả nằm trong scratchpad = CHƯA có: chép vào gears `docs/evidence_*` rồi mới tính.
3. Nhánh chính luôn dùng được: việc dở chỉ nằm trên nhánh riêng, có dòng trong THẺ NỐI VIỆC.
4. Nối lại: đọc THẺ NỐI VIỆC, chạy lệnh ghi ở đó. KHÔNG khảo sát lại mục "Đã chốt".
5. Không hạ chuẩn để kịp hạn mức: chưa đạt thì ghi "chưa đạt, còn X", cất và dừng ở đó.

**THẺ NỐI VIỆC (23/12 22:00 UTC; Thang: MỘT VIỆC MỘT, ƯU TIÊN BỘ KIT; làm từ trên xuống; sửa mỗi khi một bước xong):**
| Thứ tự | Việc | Đang ở đâu | Bước kế |
|---|---|---|---|
| 1 | Kit: thang đào số liệu 17/12 + kho tool (#46) | kit `feat/kit-arsenal` (đã gộp `fix/source-ladder`) | Selftest đầy đủ (`workflow_dispatch`) xanh thì merge |
| 2 | Thử kit bằng việc thật: trầm `rude_tube` (#8e) | Chưa sửa. Bằng chứng: gears `docs/family-search`, `checkpoint/family/xs1100_lm.txt` | `TR_OUT_LM` 15 → 6 H, sinh lại DSP, gửi WAV trước/sau |
| 3 | MP573: `T2_SAT`, `VBBE`, CPU, 15 kHz (#34b, #10, #20) | gears `feat/mp573-t2-cpu`, đang làm | Làm nốt phần dở, PR, rồi cất |
| 4 | Đề xuất V5.1 (#48) | Đã duyệt, CHƯA làm | Sau 1–3, theo thứ tự ở #48 |

Xong: gears#21 merge `a9a721a`, CI 4/4. Nhánh chỉ có tài liệu, chưa merge: gears `docs/tool-coverage` (bảng phủ, đề xuất), `docs/family-search` (số liệu theo họ mạch).

**Mọi nghiên cứu 23/12 (uTracer, `libs.zip`, tool, skill/MCP, model sẵn, CPU, soát bản vẽ):** gears `docs/evidence_2026-12-23/INDEX.tsv` ghi cái gì nằm đâu, đã dùng vào đâu. Tool dùng hằng ngày: `kit/TOOLS.md`. File PDF/ZIP gốc KHÔNG đưa lên repo public (bản quyền), chỉ ghi sha256; Thang giữ bản gốc.

**Đã chốt, không tra lại:** không có model làm sẵn của 3 gear; không tool nào đọc ảnh schematic ra netlist dùng được; WebPlotDigitizer cho số hóa, `netgen` cho so netlist; card EF86/E88CC của ta khớp hơn Reefman; biến áp ra `rude_tube` là 1:1; CPU phẳng tuyệt đối là bất khả thi. Kit đóng băng tính năng: chỉ sửa lỗi chặn gear đang làm. Null với ngspice không chứng minh giống máy thật vì hai bên chung card.

**Bảng việc chi tiết** (thứ tự theo mốc ở trên):

| # | Việc | Đích | Trạng thái, bước kế |
|---|---|---|---|
| 48 | **Đề xuất V5.1 (Gemini, Thang DUYỆT 23/12, "chưa làm vội, thêm vào list")**, sha256 `4e0ccac0…`, bản lưu + từng mục: gears `docs/tool-coverage`, `checkpoint/proposal/` (dòng `V5.1:`) | Đ1 Đ2 | CHƯA LÀM. Thứ tự: (a) `reset()` nền SAT (#42); (b) CI Windows `rude_tube` (#8f); (c) `NBV` cho `ngfit2`, rồi thay fit cũ (#35); (d) S0 tìm nhiều bước theo linh kiện, tương đương, kho sơ cấp, luận văn (#47), không thêm hook; (e) so với capture TONE3000 (#31); (f) còn lại. Đã thử rồi: `jafit` không hội tụ. Link trong đề xuất phần lớn là link tìm Google, phải mở trang gốc trước khi dùng. `auraloss`/`visqol` so hai file: mốc lấy từ capture công khai |
| 30 | **GIẢM CÂN KIT** bằng tool có sẵn cho S0-S5 (không phải nén zip); GIỮ lõi DSP | Đ1 | Khảo sát xong 2 vòng (gears `docs/evidence_2026-12-23/reuse_*.txt`). Con số "300 dòng thay được" KHÔNG đứng vững: 0 dòng đã chứng minh, ~60 dòng code chết. Ảnh schematic → netlist: 5 tool chạy thử, không cái nào ra netlist dùng được. Hướng còn lại: xóa lệnh mà `rude_tube`, MP573, TS500 đều không dùng, làm sau khi `rude_tube` xong |
| 3 | XONG: đo 5 tool số hóa, 3 tool fit đèn | Đ1 Đ2 | WebPlotDigitizer thắng rõ (0,17/2,6 %; 4 skill khác tối đa 695–942 %). Bản quét Philips dày chạy được: xoay, ngưỡng, opening 5 px, tự khai trục (0,45/3,5 %). Reefman (safe-tube-model-fit) trung vị 1,16 % so với Koren 2,48 % nhưng tối đa 35,2 % so với 26,0 %: GIỮ Koren. Chép vào `kit/TOOLS.md` ở #7 |
| 4 | XONG: rà `libs.zip` (sha256 `2bb03dff…`, 26 file, gửi lại 23/12) | Đ2 | `circuit-codex` RÀ XONG: không có 6AS6, E88CC, không có số liệu biến áp ngõ ra; sinh ra #15, #16. PDF RÀ XONG: sinh ra #17, #18, #19; không có gì cho TS500 (biến áp OEP), EF86, 6AS6, E88CC. `uTracer` xem #11 |
| 5 | XONG: soát 71 yêu cầu cũ: 44 xong, 5 bị thay, 19 dở, 2 chưa làm, 1 không rõ | tất cả | Việc sót thành #20–#27 |
| 8 | `rude_tube` netlist R7 (`e8b168e`), DSP trên bộ giải hội tụ: ĐÃ MERGE gears#17 `b4ce782`, CI 4/4 xanh. `verify-cpp` 52/52, 0 mẫu hỏng ở 104 điểm, `audit-4b` 39/39 lượt rc 0 | Đ2 | **MERGE, CHƯA KHÓA.** Còn: (a) alias `P1_OD2` −39,5 dBc ở 8x (16x −48,3; 32x −61,1); (b) 4 điểm phân vùng ở +6 dBu trượt (tệ nhất −55,5 so ngưỡng −60 dB), chưa đo lại; (c) `audit-diff` FAIL 4 dòng; (d) `os-pick` của `P1_OD2`; (e) trầm: `TR_OUT_LM` đang 15 H, nguồn trong `sync_map` và đồ thị hãng đều ra khoảng 6 H (3–9), đỉnh sẽ từ 45 lên ~69 Hz; (f) CI chưa dựng bản Windows; (g) S008 chưa nghe. Bỏ bớt: PK1–4 kèm Overdrive/Squish/Pad, LPF ngoài TR, DI, bypass |
| 32 | SOÁT XONG bản vẽ MP573 (Sch 2.3 + PCB 2.3) và TS500 (Sch 1.4 + PCB 1.5): đúng bản sản xuất cuối, R/C không bị đổi, `netgen` khớp bản đọc độc lập | Đ2 | Báo cáo gears `main`, `docs/evidence_2026-12-23/checkpoint/srcaudit/report.md`. Chỗ còn sai chuyển sang #9, #34 |
| 35 | **ĐANG CHẠY.** Bảng phủ: gears `docs/tool-coverage`, `checkpoint/replace/coverage.tsv`: 7 dòng đã hết, 4 đã chốt từ trước, 12 còn mở (23/12 12:05). Chốt: Highway cho toán SIMD, `ngfit2` cho fit diode/zener/BJT/JFET (635 → 457 dòng), SKiDL thêm cho ERC, giữ `gmk dk` (không có bộ sinh C++ nào giấy phép thoáng mà có đèn + biến áp). Tool ngoài ĐÃ CHẠY THỬ (gears `main`, `docs/evidence_2026-12-23/checkpoint/replace/report.md`): scipy + ngspice thay phần diode/zener/BJT/JFET của `fit_curve` (bớt ~135 dòng; **fit zener của kit lệch tới 51,5 % trên dữ liệu ngspice, bản ngoài 0,01 %**, có thể liên quan zener TS500 ở #9); SKiDL bắt 2 lỗi netlist kit sót (thêm); `hph` đo plugin (thêm). KHÔNG thay: triode, `sources.py`, `anchor.py` | Đ1 Đ2 | M2. Kế: chạy selftest với `work/ngfit2.py` trên bản sao. Chưa tới: BOM/op compare, `gen_consts`, `check_sync`, KiCad ERC, `study.py`, mẫu build, đọc các skill trong danh sách rút gọn |
| 38 | Đề xuất tool của Thang (23/12, gears `docs/tool-coverage`, `checkpoint/proposal/`): dùng làm danh sách ứng viên cho bảng phủ #35. NHẬN để thử: `pcbparts-mcp` (S0), `universal-netlist` ERC (S1), test kín mô phỏng→nhiễu→fit→so lại + gộp điểm ngspice (S2), `jafit`, `safe-tube-model-fit`. KHÔNG LÀM: tự viết bộ số hóa đồ thị (P1), vì WebPlotDigitizer đã đạt 0,18 %; `pluginval` trong CI (P4) đã có | Đ1 | Chạy thử trong #35, không mở kế hoạch riêng P0–P4 |
| 39 | Đề xuất vòng 2 của Thang (cùng thư mục `checkpoint/proposal/`). THỬ: DawDreamer + RTSan (sai khác khi đổi block, 1 `free()` trong `process()`), OpenMagnetics/`pyjam` cho biến áp, `lcapy`, Hypothesis, fit EF86 theo cả gain tầng. ĐÃ THỬ, KHÔNG LỢI: SymPy cse (77,2 so với 76,4 ns), Eigen giải ma trận nhỏ (chậm 13 lần), `lmfit` (cùng nghiệm với kit), `pedalkernel`/Melange (GPL) | Đ1 Đ2 | Trong #35 |
| 40 | Trả lời TỪNG mục của hai đề xuất: `checkpoint/proposal/proposal_items.tsv` (thử / để sau / không, kèm lý do). Trước đó 37 tên không có dòng ghi nào | Đ1 | #35 cập nhật kết quả vào bảng này |
| 41 | Thang (23/12): "skip nghe thử, merge". Miễn bước nghe cho `rude_tube`; merge khi CI xanh. KHÔNG phải chữ ký ACCEPT tiếng: S008 vẫn ghi "chưa nghe" | Đ2 | gears#14 (R7, ảnh chụp `550b225`), kit `feat/kit-diet` sau selftest đầy đủ |
| 42 | Trạng thái sót lại qua dừng/phát: `rude_tube` + nền COMP (kit#33), TS500 (gears#19), V-STRIP X sót dòng từ hóa T2, lệch tới 0,056 FS (gears#20; câu "V-STRIP X không dính" ghi trước đó là SAI, chỉ đọc code chưa chạy thử) | Đ2 | Đã merge cả hai. Còn: nền SAT của kit chưa có `reset()` |
| 43 | Đề xuất v2.2: điều kiện "chỉ dùng cá nhân" CHƯA đúng với hiện trạng: hai repo public, không có file giấy phép, CI gears đăng VST3 tải được. Không chép code GPL vào repo khi còn vậy; chạy hoặc import tool GPL vẫn được. Trả lời từng mục ở `proposal_items.tsv` | Đ1 | CHỐT: giữ public vì hạn mức Actions; không hỏi lại |
| 44 | Đề xuất V4 (Gemini, Thang chuyển 23/12): đã trả lời từng mục ở `proposal_items.tsv` (dòng `V4:`). NHẬN: 1:1,7; Canny thử ở M2; Chan + bảng Sowter xem ở M3. BÁC: Capped-Step, đánh dấu `yes` hàng loạt (V4 tự mang ứng viên mới nên chưa đủ 2 vòng trống), câu "HART không tồn tại" (đã chạy thật) V4.2 (23/12): nhận sàn 5 V; đóng `wdf_compiler`, `math_approx`, PolyADAA, ADAA trạng thái; `CubicAdaa.h` của TS500 đã dùng double | Đ1 Đ2 | Xong phần trả lời. Mở: hai repo public chưa có `LICENSE`, Thang chọn |
| 46 | **KHO TOOL NẰM TRONG KIT: ĐÃ LÀM**, nhánh `feat/kit-arsenal`, chờ merge. `kit/tools.tsv` 303 tool: USE 15, OPTION 38, UNTRIED 146, NO 104 (gmk.py tools). Theo khâu: S1 44, S2 75, S3 64, S4 51, S5 14, mọi khâu 55. Tra: `gmk.py tools <việc>`; thang tìm web ở `kit/TOOLS.md`. `sources fetch` có thêm bước trình duyệt (Playwright, không bắt buộc) cho trang chạy JavaScript; trang từ chối thì dừng, không vượt | Đ1 | Còn 146 tool chưa thử. Thử tiếp, hay nhất trước (lợi ích là ĐOÁN cho tới khi đo): (1) `llvm-mca`: CPU, tìm chỗ nghẽn trong vòng giải stereo; (2) NeuralAmpModelerCore + capture 1073 clone ở TONE3000: tiếng, so MP573 với máy thật họ hàng; (3) JAmodel (Octave) + `magnet-curve-digitizer`: tiếng, lõi biến áp và méo dải trầm; (4) `ctrack` hoặc Tracy: CPU, thời gian từng khối trong plugin đang chạy; (5) `netlistsvg`: bớt làm tay, vẽ netlist ra hình để soát với bản vẽ; (6) ABX (jaakkopasanen): tiếng, thử nghe có p-value; (7) `Tube_Sources`: bớt tìm tay, mục lục datasheet đèn; (8) `mull`: bớt soát tay, cấy lỗi C++ xem test có bắt; (9) Canny: bớt soát tay, chặn agent báo xong khi thiếu bằng chứng; (10) SearXNG + `ddgs` + `yt-dlp` trên máy ở nhà: tìm web và lấy phụ đề không cần tài khoản |
| 47 | Tìm số liệu theo HỌ mạch, không theo tên máy (xem AGENT_ERRORS #167): 1073/BA283/BA184, VTB1847 và hàng thay thế; mạch 6AS6 + EF86/M8100; đầu từ/tape sim biến áp | Đ2 | Đang làm; truy vấn + kết quả ghi ở gears `docs/evidence_2026-12-23/family_search.tsv`. Đưa cách tìm này vào `sources plan` của kit (#46) |
| 45 | Thang (23/12): lo thiếu data, internet bị bỏ qua; KHÔNG làm lại từ đầu. Cách làm: chỉ tìm đúng số còn thiếu của gear đang mở, có số thì sửa đúng chỗ đó | Đ2 | Vòng 1 (23/12): (a) CÓ: V(BR)EBO đo thật họ BC107/BC846B 8,2–8,3 V (cr4.globalspec.com/thread/72501, đọc qua trích đoạn, trang chặn máy đọc), BJT nhỏ khác 8,7 V (element14 2017) và 7,2 V (PMC10648019) → `VBBE` BC550C 6 → 8,2 V, giao nhánh `feat/mp573-t2-cpu`; 2N6488 chưa có số. (b) CHƯA CÓ qua vòng này: THD trầm của MP573/VTB1847, H3 của TS500 ở TP3; bộ dry/wet ToneTwist không có gear nào của ta |
| 36 | V-STRIP X câm ~0,6 s sau xung +24 dBFS. **ĐÃ SỬA, chờ merge** (kit#38 + gears `feat/mp573-be-breakdown`): thêm đánh thủng ngược B-E (`VBBE`, `NBBE`, `IBBE`, mặc định tắt). Hồi sau +24 dBFS: 620 → 160 ms, bằng ngspice; mức −20 dBFS trùng từng bit, 0/+6 dBFS null −149 dB (1 kHz, 50 Hz, noise) | Đ2 | Merge kit#38 TRƯỚC (selftest đầy đủ run 51429291857 phải xanh), rồi PR gears. `VBBE` = 6 V là ĐOÁN (5 V: 135 ms, 9 V: 235 ms), chốt bằng đo linh kiện thật. Giá: CPU stereo 5 kHz +6..+24 dBFS tăng 6–17 %, mức thường không đổi. 15 kHz từ −1 dBFS trở lên: DSP cũ vốn đã hỗn loạn (đổi đầu vào 1e-9 cũng lệch −8,7 dB), xem #20 |
| 33 | Bước còn LÀM TAY ở `rude_tube` phải thành bước của kit: (a) chọn bản vẽ và liệt kê file nguồn trước khi dựng, (b) đọc ảnh thành netlist 2 lần độc lập + `netgen`, (c) chọn card đèn. Kit đã KHÔNG chặn được lỗi dùng sai bản vẽ | Đ1 | Ghi vào hướng dẫn S0/S1 bằng tool có sẵn (`netgen`), không viết tool mới; làm cùng #30 ngay sau khi DSP R7 xong. #30 kèm danh sách lệnh `gmk` mà `rude_tube` thật sự dùng |
| 31 | Đồ LÀM SẴN: đã tìm. Không ai công bố model hoàn chỉnh của Rude Tube, TS500, MP573. Card EF86/E88CC đo sẵn (Reefman) khớp datasheet kém hơn card của ta. 6AS6: không có model đo thật; dùng lại bản fit Raytheon (đang so trong R7) | Đ2 | Capture máy thật họ hàng để ĐỐI CHIẾU (TONE3000, tải thử chưa): Culture Vulture Super 15, Chandler REDD.47, PreQ-73. Dùng khi khóa tiếng. Tìm chưa kỹ: 2N6488, OEP, Sowter, IR, cặp dry/wet |
| 9 | TS500, gears#19 (`feat/ts500-m3`): `reset()` SỬA (12/12 ca trùng từng bit). HD1 GIỮ TẮT: mọi luật lõi đã thử đều làm xấu ít nhất 1/7 dòng số đo máy thật. Zener GIỮ card: khớp 5 máy tốt hơn card theo datasheet (Hi lệch TB −0,02 so +0,24..+0,43 dB). `--vfs-out` suy từ mạch 62,2956 (số fit cũ che 0,004 dB) | Đ2 | Còn, đào tiếp theo thang nguồn: (a) H3 ở TP3, 50 Hz và 1 kHz, −20/−8/+4 dBu (quyết HD1; tìm ở mạch đầu từ/tape sim cùng khối); (b) phổ bypass từ forum H3 −60 dBc, netlist −103: nghi thiếu méo biến áp/tầng ra; (c) 80 Hz thấp hơn 2 máy thật 0,5–0,8 dB, nghi coil, sửa phải đổi netlist; (d) mã `T2` không tìm được, điện cảm rò chưa biết (1 mH = −1,1 dB ở 20 kHz) |
| 34 | MP573: (a) **CHỐT `T2` 1:1,7** (Thang chuyển lời 23/12; netlist đã dùng sẵn; Carnhill Design Guide tr.3 ghi đúng VTB1847). DCR giữ số đo 8:8/21:21, không đổi về 6:6:20:20 danh định. Bằng chứng ngược còn ghi: BOM 1:1,5, Zout đo 66 Ω so với model 75 Ω; (b) `T2_SAT` đặt theo trần spec 1073: 20 Hz +20 dBu H2 −43 so với −83 dBc; (c) `T1_SAT`, LM, K chưa có nguồn trực tiếp; (d) DECISIONS ghi S002–S004 đều có số T1, thật ra chỉ S004 có, cho Marinair 10468 | Đ2 | M4 |
| 10 | MP573: đo CPU bằng `os-pick --cpu-only --dsp dsp` | Đ3 | Chưa làm |
| 11 | Dòng lưới `12AU7`: fit từ Vg +5/+10 V, manual uTracer tr. 51 ghi sai số có thể cỡ 1 V | Đ2 | Chưa tính ảnh hưởng |
| 12 | Tài liệu lệch: gears `HANDOFF.md` dòng 10/12, gears `docs/NEXT_AGENT_PROMPT.md` cũ, `DECISIONS_X` dòng `e9ad4ad8`, kit `HANDOFF.md` §0 còn số runtime cũ | Đ1 | Chưa làm; gộp vào PR gears kế tiếp |
| 13 | Cho một LLM khác (không phải Claude) làm trọn một gear mẫu bằng kit slim | Đ1 | Chưa làm: container không có tài khoản Codex/Gemini |
| 16 | Dùng `ab763`, `jtm45`, `6g3`, `5f6a` của circuit-codex làm test neo điện áp DC (netlist + điện áp in, dung sai ±20 %, CC-BY-SA) | Đ2 | Chưa làm; kit chưa dùng mạch nào để kiểm |
| 19 | `NE5532`/`NE5534` chạy SR mặc định 10 V/µs, datasheet TI trong `libs.zip`: 5 và 6 (theo điều kiện đo): ghi `SR=`; điện dung liên cực của triode; test biến áp bằng số Lundahl | Đ2 | SR cùng nhánh #17; phần còn lại chưa làm |
| 20 | V-STRIP X: CPU ~40 %, chưa có gate riêng, alias chưa chặn, hài MU524 chưa chấm | Đ2 Đ3 | Trước đây không nằm trong plan nào. Xếp sau #9 |
| 21 | Nguồn: đã chạy đủ 18/18 dòng cho cả MP573 và `rude_tube` | Đ2 | Kết quả + trích dẫn: gears nhánh `feat/rude-tube-tube-cards`, `*/sources/search_results_2026-12-23.tsv` (dòng `extra` gồm cả TS500). Dùng vào #8: dòng lưới 6922EH đo thật, gm g3 của 6AS6. Còn: đổi `search_plan.tsv` khỏi TODO bằng `sources log`; đưa Zout 66 Ω, EIN −126,5 dBu, max in +20/+17/+3 dBu vào `targets.tsv` MP573. KHÔNG TÌM THẤY: THD theo mức của MP573, THD bằng số của Rude Tube, mã biến áp T2 của TS500 |
| 22 | 219 bài SoundSkulptor chưa trích, chưa gắn vào node mạch | Đ2 | Chưa làm; giao subagent |
| 23 | CPU `rude_tube` cả plugin, stereo, % một nhân, trước → sau: triode 1 kHz −18 dBFS 89 → 20; triode 15 kHz 0 dBFS 195 → 55; `P1_OD2` 15 kHz 0 dBFS 216 → 59 | Đ3 | ĐÃ MERGE (gears#17). Còn: máy của Thang, máy không AVX2, NEON thật (mới giả lập 2 điểm); V-STRIP X |
| 37 | **SỬA XONG (kit#33 `277cbc1`, selftest đầy đủ run 51359054804 xanh):** 0 mẫu hỏng ở 104 điểm. Nguyên nhân: `gmk/dk/bridge.py:195` bật `setRtMode(true)`, chặn Newton 16 + cứu 12 + 4×8 bước; hết lượt thì lặp lại điện áp mẫu trước. `verify-cpp` không bật chế độ này nên không thấy (**lỗ hổng kiểm**). ngspice xác nhận nghiệm hội tụ đúng hơn (lệch 0,7 V so với 6,2 V). MP573, V-STRIP X có hàm nhưng không bật: không dính lỗi này | Đ1 Đ2 | M1. Bỏ hẳn chặn thì hết lỗi nhưng có mẫu cần 338 vòng (vọt CPU); nhân v2 ở #23 đạt 0 lỗi, tối đa 24 vòng. Quyết sau dòng solver/SIMD của #35. Kèm test: `verify-cpp` phải chạy đúng chế độ plugin dùng |
| 24 | Tiêu chí "hết cỡ" chỉ còn trong archive; chưa gear nào được chấm theo nó | Đ2 | Đưa lại vào `kit/AGENTS.md`, chấm TS500 đầu tiên |
| 25 | Cài kit trên máy sạch như một nhân viên (Windows; macOS chưa kiểm); chạy thử trong DAW thật | Đ1 | Chưa làm |
| 26 | Bỏ chữ ABX còn sót (`kit/README.md`, `ear.py`, skill gmk-dsp) theo yêu cầu cũ | Đ1 | Chưa làm |
| 27 | Skill `dsp-master` Thang nhắc: không thấy trong 2 repo | ? | Tìm trong prompt gốc rồi quyết |
| 28 | Dọn file nặng (phần phụ của #30): gói slim 569 kB. Repo vẫn 5,1 MB, `refs/soundskulptor` 729 kB (nén) không tool nào đọc | Đ1 | Chưa làm; trích xong #22 rồi mới bỏ khỏi kit |
| 29 | Phần thừa: script tự viết `digitize_e88cc_pC.py` ở gears trùng việc với WebPlotDigitizer | Đ1 | Bỏ khi #8 số hóa lại xong; giữ CSV |
| 14 | Tag Kit 1.0 | Đ1 | Sau #1, #2, #7, #17, #18 và selftest đầy đủ xanh trên HEAD |

**Chờ tín hiệu, không tự làm:** VS1 segfault pluginval (cần backtrace từ `run_crashcatch.sh`); rewrite lịch sử PDF trên repo public (Thang chưa quyết).

## 5. Xong gần đây (bằng chứng)
- 23/12 gears#13 merge `f40f485`, CI 4/4 xanh: toàn bộ nghiên cứu 23/12 + `INDEX.tsv` trên `main`.
- 23/12 gears#12 merge `198372b`, CI 4/4 xanh (Linux + Windows): 4 bản runtime = `2abb3d79`; DK MP573 bit-identical, CPU cùng máy 6,44 → 6,46 %.
- 23/12 kit#26 (gồm #25) merge `25a2514`, selftest đầy đủ run 51252899535 xanh Linux + Windows: card EF86, 12AX7 (kém hơn card cũ ở nguồn 300 V: 1,23 so với 0,51 dB), VTL5C3, SR NE5532/34; đều UNVERIFIED trừ SR.
- 23/12 kit#23 merge `b4e7b19c` (selftest đầy đủ run 51224208665), kit#24 merge `10391537` (run 51224640854): xanh Linux + Windows, cây sau merge trùng cây đã test.
- 23/12 gears#11 merge `fd7a3dc`, CI 4/4 xanh. kit#22 merge `0ccded0e`, selftest đầy đủ run 51214033433 xanh Linux + Windows.
- 23/12 2 PDF uTracer: rà hết, xem `AGENT_ERRORS.md` #157.
- MP573 S002–S004: Thang đã ACCEPT. Runner gears: repo public, không còn giới hạn phút.
- CPU phẳng tuyệt đối (≤ 1,10x) bất khả thi với Newton thích nghi (sàn 3,0–4,3x): không lặp lại hướng cũ (`STATE.md` §0c).

## 6. Bẫy
- Sửa file trong `kit/`: `gmk.py manifest --update` trước khi chạy gate.
- `gmk freeze` MP573 quá 400 s. `audit-4b` MP573 đọc WAV tĩnh: phải render lại mới kiểm được runtime mới.
- PR kit cùng repo: check `skipped` không phải PASS; selftest đầy đủ phải chạy `workflow_dispatch`.
- `check --release` MP573 không cờ vẫn rc=2 (`ACCEPT_SRC` không được `--approvals` khớp): dùng `--allow-accept` như CI.
