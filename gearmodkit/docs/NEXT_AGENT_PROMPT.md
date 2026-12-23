# SỔ VIỆC (nguồn duy nhất cho: đích, việc đang làm, việc còn lại)

> Tự nạp vào mỗi phiên và sau mỗi lần compact qua `CLAUDE.md` ở gốc repo. Giữ dưới 100 dòng. Chi tiết và số đo ở file được trỏ tới, không chép lại đây.

## 1. Đích (mọi việc phải phục vụ một trong ba)
- **Đ1 Kit 1.0:** một kit, nhiều gear; người không biết C++ và agent LLM bất kỳ cài được, dùng được; máy chặn làm ẩu.
- **Đ2 Gear giống máy thật** tới mức làm thêm cũng không giống hơn, chỉ bằng số liệu có nguồn. Thứ tự: `rude_tube` → TS500 → MP573.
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

**Đang chạy đúng hai mũi (không đổi mốc):** (1) sửa bộ giải + CPU cho `rude_tube` (M1), được mở khóa vì dòng SIMD/bộ giải đã tìm hết; (2) chạy nốt 12 dòng còn mở của bảng phủ. KHÔNG đưa code tự viết mới vào kit khi dòng tương ứng của bảng phủ chưa ghi "đã hết". KHÔNG lập plan mới; chỉ sửa bảng này.

**NỐI Ở BẤT KỲ ĐÂU (23/12, Thang sắp hết quota; Cowork, Project, LLM khác đều được vì hai repo public):**
1. `git clone` hai repo `guccigascon-afk/VSTRIPX_FINAL_ALL` (nhánh `feat/v1-kit-and-vstripx`) và `guccigascon-afk/gmk-gears`; đọc sổ này.
2. Bộ giải: kit nhánh `fix/solver-converge`, đọc `gearmodkit/docs/wip_solver/NEXT.md` nếu có. Làm nốt bước đang dở.
3. Merge khi xanh: gears#14; kit `feat/kit-diet` (lượt Actions `51330739741`, selftest đầy đủ) thì mở PR vào `feat/v1-kit-and-vstripx`. Nếu nhánh bộ giải merge sau: chỉ `MANIFEST` xung đột, chạy `gmk.py manifest --update`.
4. Tìm tool: gears nhánh `docs/tool-coverage`, làm tiếp dòng `queued` trong `proposal_items.tsv`.
Giới hạn Actions: repo public thì không tốn phút, GIỮ public. Khi phải private: chạy gate ngay trong container bằng các lệnh của `.github/workflows/ci.yml` (Linux), chỉ dùng Actions cho Windows trước khi merge.

**ĐƯỜNG LUI (hết hạn mức có thể đến bất cứ lúc nào, không báo trước):**
1. Tối đa **2 subagent nặng**, một gear mở. Không mở mũi mới khi mũi cũ chưa merge hoặc chưa cất.
2. Chia việc thành bước nhỏ; mỗi bước xong là commit + push. Kết quả nằm trong scratchpad = CHƯA có: chép vào gears `docs/evidence_*` rồi mới tính.
3. Nhánh chính luôn dùng được: việc dở chỉ nằm trên nhánh riêng, có dòng trong THẺ NỐI VIỆC.
4. Nối lại: đọc THẺ NỐI VIỆC, chạy lệnh ghi ở đó. KHÔNG khảo sát lại mục "Đã chốt".
5. Không hạ chuẩn để kịp hạn mức: chưa đạt thì ghi "chưa đạt, còn X", cất và dừng ở đó.

**THẺ NỐI VIỆC (sửa mỗi khi một bước xong):**
| Nhánh | Đang ở đâu | Lệnh / bước kế |
|---|---|---|
| gears `feat/rude-tube-tube-cards` | Kit#33 đã merge. DSP mới + đồng bộ runtime `1fd93046` ở [gears#17](https://github.com/guccigascon-afk/gmk-gears/pull/17) | CI 4/4 xanh thì merge. Còn hở: alias `P1_OD2` −39,5 dBc ở 8x; phân vùng +6 dBu, `audit-diff`, `os-pick` chưa chạy lại; chưa nghe (S008) |
| kit `feat/kit-diet-2` | Kit gọn đã merge (kit#33). Nhánh này: bỏ `make_full.py` (dùng `git archive`), code chết, fixture trùng, thêm luật chọn bản vẽ; `selftest --fast` đạt | Selftest đầy đủ xanh thì PR + merge. Còn của M2: thay fit zener/diode/BJT/JFET bằng `ngfit2` (#35). GIỮ `make_slim.py` (có kiểm link + version) và `sources log/grep/attach/fetch`, `spice gr` |
| CPU `rude_tube` (thử ngoài repo) | v2 chạy tốt, số ở #23; đã lưu gears `main` `docs/evidence_2026-12-23/checkpoint/` | CẤT, mở lại khi tiếng khóa: đếm lệnh v3, đo thời gian xen kẽ |
| Soát MP573/TS500 | XONG, báo cáo ở gears `main` `docs/evidence_2026-12-23/checkpoint/` | Dùng ở M3 (#9), M4 (#34) |

**Mọi nghiên cứu 23/12 (uTracer, `libs.zip`, tool, skill/MCP, model sẵn, CPU, soát bản vẽ):** gears `docs/evidence_2026-12-23/INDEX.tsv` ghi cái gì nằm đâu, đã dùng vào đâu. Tool dùng hằng ngày: `kit/TOOLS.md`. File PDF/ZIP gốc KHÔNG đưa lên repo public (bản quyền), chỉ ghi sha256; Thang giữ bản gốc.

**Đã chốt, không tra lại:** không có model làm sẵn của 3 gear; không tool nào đọc ảnh schematic ra netlist dùng được; WebPlotDigitizer cho số hóa, `netgen` cho so netlist; card EF86/E88CC của ta khớp hơn Reefman; biến áp ra `rude_tube` là 1:1; CPU phẳng tuyệt đối là bất khả thi. Kit đóng băng tính năng: chỉ sửa lỗi chặn gear đang làm. Null với ngspice không chứng minh giống máy thật vì hai bên chung card.

**Bảng việc chi tiết** (thứ tự theo mốc ở trên):

| # | Việc | Đích | Trạng thái, bước kế |
|---|---|---|---|
| 30 | **GIẢM CÂN KIT** bằng tool có sẵn cho S0-S5 (không phải nén zip); GIỮ lõi DSP | Đ1 | Khảo sát xong 2 vòng (gears `docs/evidence_2026-12-23/reuse_*.txt`). Con số "300 dòng thay được" KHÔNG đứng vững: 0 dòng đã chứng minh, ~60 dòng code chết. Ảnh schematic → netlist: 5 tool chạy thử, không cái nào ra netlist dùng được. Hướng còn lại: xóa lệnh mà `rude_tube`, MP573, TS500 đều không dùng, làm sau khi `rude_tube` xong |
| 3 | XONG: đo 5 tool số hóa, 3 tool fit đèn | Đ1 Đ2 | WebPlotDigitizer thắng rõ (0,17/2,6 %; 4 skill khác tối đa 695–942 %). Bản quét Philips dày chạy được: xoay, ngưỡng, opening 5 px, tự khai trục (0,45/3,5 %). Reefman (safe-tube-model-fit) trung vị 1,16 % so với Koren 2,48 % nhưng tối đa 35,2 % so với 26,0 %: GIỮ Koren. Chép vào `kit/TOOLS.md` ở #7 |
| 4 | XONG: rà `libs.zip` (sha256 `2bb03dff…`, 26 file, gửi lại 23/12) | Đ2 | `circuit-codex` RÀ XONG: không có 6AS6, E88CC, không có số liệu biến áp ngõ ra; sinh ra #15, #16. PDF RÀ XONG: sinh ra #17, #18, #19; không có gì cho TS500 (biến áp OEP), EF86, 6AS6, E88CC. `uTracer` xem #11 |
| 5 | XONG: soát 71 yêu cầu cũ: 44 xong, 5 bị thay, 19 dở, 2 chưa làm, 1 không rõ | tất cả | Việc sót thành #20–#27 |
| 8 | `rude_tube` TIẾNG, netlist R7 (`e8b168e`), DSP `550b225` (gears `feat/rude-tube-tube-cards`): so ngspice 1 kHz −30..+6 dBu gain lệch ≤ 0,011 dB, hài ≤ 2 dB; VST3 + pluginval 10 đạt | Đ2 | **CHƯA KHÓA.** Còn: (a) #37; (b) `verify-cpp` 58/65, 3 null `TR_LPF` trượt; (c) `audit-4b` 32/39, 7 trượt đều Overdrive +6 dBu, 5 cái chạy lại với bản sửa thì đạt; (d) alias `P1_OD2` vượt ngưỡng 31 dB ở 8x, không mức oversampling nào đạt; (e) `audit-diff` 3 tiếp điểm hở; (f) trầm: `TR_OUT_LM` 15 H (ĐOÁN) cộng hưởng với C15: +5,3 dB ở 45 Hz, −13 dB ở 20 Hz; DSP bằng ngspice trong 0,04 dB. Bỏ bớt: PK1–4 kèm Overdrive/Squish/Pad, LPF ngoài TR, DI, bypass |
| 32 | SOÁT XONG bản vẽ MP573 (Sch 2.3 + PCB 2.3) và TS500 (Sch 1.4 + PCB 1.5): đúng bản sản xuất cuối, R/C không bị đổi, `netgen` khớp bản đọc độc lập | Đ2 | Báo cáo gears `main`, `docs/evidence_2026-12-23/checkpoint/srcaudit/report.md`. Chỗ còn sai chuyển sang #9, #34 |
| 35 | **ĐANG CHẠY.** Bảng phủ: gears `docs/tool-coverage`, `checkpoint/replace/coverage.tsv`: 7 dòng đã hết, 4 đã chốt từ trước, 12 còn mở (23/12 12:05). Chốt: Highway cho toán SIMD, `ngfit2` cho fit diode/zener/BJT/JFET (635 → 457 dòng), SKiDL thêm cho ERC, giữ `gmk dk` (không có bộ sinh C++ nào giấy phép thoáng mà có đèn + biến áp). Tool ngoài ĐÃ CHẠY THỬ (gears `main`, `docs/evidence_2026-12-23/checkpoint/replace/report.md`): scipy + ngspice thay phần diode/zener/BJT/JFET của `fit_curve` (bớt ~135 dòng; **fit zener của kit lệch tới 51,5 % trên dữ liệu ngspice, bản ngoài 0,01 %**, có thể liên quan zener TS500 ở #9); SKiDL bắt 2 lỗi netlist kit sót (thêm); `hph` đo plugin (thêm). KHÔNG thay: triode, `sources.py`, `anchor.py` | Đ1 Đ2 | M2. Kế: chạy selftest với `work/ngfit2.py` trên bản sao. Chưa tới: BOM/op compare, `gen_consts`, `check_sync`, KiCad ERC, `study.py`, mẫu build, đọc các skill trong danh sách rút gọn |
| 38 | Đề xuất tool của Thang (23/12, gears `docs/tool-coverage`, `checkpoint/proposal/`): dùng làm danh sách ứng viên cho bảng phủ #35. NHẬN để thử: `pcbparts-mcp` (S0), `universal-netlist` ERC (S1), test kín mô phỏng→nhiễu→fit→so lại + gộp điểm ngspice (S2), `jafit`, `safe-tube-model-fit`. KHÔNG LÀM: tự viết bộ số hóa đồ thị (P1), vì WebPlotDigitizer đã đạt 0,18 %; `pluginval` trong CI (P4) đã có | Đ1 | Chạy thử trong #35, không mở kế hoạch riêng P0–P4 |
| 39 | Đề xuất vòng 2 của Thang (cùng thư mục `checkpoint/proposal/`). THỬ: DawDreamer + RTSan (sai khác khi đổi block, 1 `free()` trong `process()`), OpenMagnetics/`pyjam` cho biến áp, `lcapy`, Hypothesis, fit EF86 theo cả gain tầng. ĐÃ THỬ, KHÔNG LỢI: SymPy cse (77,2 so với 76,4 ns), Eigen giải ma trận nhỏ (chậm 13 lần), `lmfit` (cùng nghiệm với kit), `pedalkernel`/Melange (GPL) | Đ1 Đ2 | Trong #35 |
| 40 | Trả lời TỪNG mục của hai đề xuất: `checkpoint/proposal/proposal_items.tsv` (thử / để sau / không, kèm lý do). Trước đó 37 tên không có dòng ghi nào | Đ1 | #35 cập nhật kết quả vào bảng này |
| 41 | Thang (23/12): "skip nghe thử, merge". Miễn bước nghe cho `rude_tube`; merge khi CI xanh. KHÔNG phải chữ ký ACCEPT tiếng: S008 vẫn ghi "chưa nghe" | Đ2 | gears#14 (R7, ảnh chụp `550b225`), kit `feat/kit-diet` sau selftest đầy đủ |
| 42 | **LỖI PLUGIN THẬT:** trạng thái sót lại qua dừng/phát (tìm bằng DawDreamer; `replace/blocksize_verdict.txt`). Nghi vấn "đổi block khác tiếng" đã LOẠI: lệch ≤ 1,2e-7 | Đ2 | `rude_tube` + nền COMP: SỬA (kit#33 `277cbc1`, gears#17). V-STRIP X có `reset()`, không dính. CÒN: TS500 và nền SAT chưa có `reset()`, làm đầu M3 |
| 43 | Đề xuất v2.2: điều kiện "chỉ dùng cá nhân" CHƯA đúng với hiện trạng: hai repo public, không có file giấy phép, CI gears đăng VST3 tải được. Không chép code GPL vào repo khi còn vậy; chạy hoặc import tool GPL vẫn được. Trả lời từng mục ở `proposal_items.tsv` | Đ1 | CHỐT: giữ public vì hạn mức Actions; không hỏi lại |
| 44 | Đề xuất V4 (Gemini, Thang chuyển 23/12): đã trả lời từng mục ở `proposal_items.tsv` (dòng `V4:`). NHẬN: 1:1,7; Canny thử ở M2; Chan + bảng Sowter xem ở M3. BÁC: Capped-Step, đánh dấu `yes` hàng loạt (V4 tự mang ứng viên mới nên chưa đủ 2 vòng trống), câu "HART không tồn tại" (đã chạy thật) V4.2 (23/12): nhận sàn 5 V; đóng `wdf_compiler`, `math_approx`, PolyADAA, ADAA trạng thái; `CubicAdaa.h` của TS500 đã dùng double | Đ1 Đ2 | Xong phần trả lời. Mở: hai repo public chưa có `LICENSE`, Thang chọn |
| 36 | V-STRIP X câm ~0,6 s sau xung +24 dBFS (+46 dBu), rồi tự hồi. **RÕ NGUYÊN NHÂN:** khối MP573, tụ C24 nạp −13,3 V khóa Q4; 0 mẫu giải hỏng, ngspice cùng netlist cũng câm, nên KHÔNG phải Newton (bác Capped-Step của V4). Model thiếu đánh thủng ngược B-E: thêm vào ngspice thì hồi sau 170–350 ms | Đ2 | Việc đầu của M4, TDD: test đỏ = hồi trong 171 ms so ngspice có đánh thủng; datasheet onsemi chỉ cho mức chịu tối đa 5 V (BC550, 2N6488) = SÀN, điện áp đánh thủng thật chưa có nguồn; chạy độ nhạy 5/6/9 V, ghi UNVERIFIED; đo lại CPU. Số liệu: gears `docs/evidence_2026-12-23/checkpoint/vsx_recovery/` |
| 33 | Bước còn LÀM TAY ở `rude_tube` phải thành bước của kit: (a) chọn bản vẽ và liệt kê file nguồn trước khi dựng, (b) đọc ảnh thành netlist 2 lần độc lập + `netgen`, (c) chọn card đèn. Kit đã KHÔNG chặn được lỗi dùng sai bản vẽ | Đ1 | Ghi vào hướng dẫn S0/S1 bằng tool có sẵn (`netgen`), không viết tool mới; làm cùng #30 ngay sau khi DSP R7 xong. #30 kèm danh sách lệnh `gmk` mà `rude_tube` thật sự dùng |
| 31 | Đồ LÀM SẴN: đã tìm. Không ai công bố model hoàn chỉnh của Rude Tube, TS500, MP573. Card EF86/E88CC đo sẵn (Reefman) khớp datasheet kém hơn card của ta. 6AS6: không có model đo thật; dùng lại bản fit Raytheon (đang so trong R7) | Đ2 | Capture máy thật họ hàng để ĐỐI CHIẾU (TONE3000, tải thử chưa): Culture Vulture Super 15, Chandler REDD.47, PreQ-73. Dùng khi khóa tiếng. Tìm chưa kỹ: 2N6488, OEP, Sowter, IR, cặp dry/wet |
| 9 | TS500: (a) **bão hòa lõi HD1 đang TẮT**, một phần để khớp netlist tuyến tính; manual tả H3 trầm mức thấp: 50 Hz +4 dBu H3 −92 so với −57 dBc; (b) zener fit từ 5 con, H3 lệch tới 5 dB; (c) `T2` LM 10 H, K tạm; `--vfs-out 62.326` fit gain nên che sai gain tuyệt đối; (d) null +12 dBu −38 dB, pha 15 kHz | Đ2 | M3. Kế: bật lại HD1 theo manual, tìm datasheet OEP |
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
| 23 | Hiện tại cả plugin stereo: 80–90 % một nhân ở 1 kHz, ~172 % ở 15 kHz −6 dBFS (load 2,4–2,7): CHƯA dùng được. CPU: nhân giải mới (AVX2, giải 2 đèn x 2 kênh cùng lúc) cho `rude_tube`: **ít hơn 5,8–6,4 lần số lệnh máy**, null −155 dB so với nghiệm hội tụ, H2–H5 không đổi (3/13 cấu hình). Thời gian thật mới có của bản v1: 2,4–3,0 lần | Đ3 | CẤT, mở khi tiếng khóa. Bản vá + lệnh dựng: gears `main`, `docs/evidence_2026-12-23/checkpoint/cpu/`. Còn: thời gian thật v2, 10 cấu hình, xoay núm, mono, NaN/denormal, MSVC, máy không AVX2. V-STRIP X 40 % và máy của Thang: sau |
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
