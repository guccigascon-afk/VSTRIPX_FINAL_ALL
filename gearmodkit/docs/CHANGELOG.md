# CHANGELOG (đã tách khỏi HANDOFF; chi tiết 0.10–0.13.5)

> Lưu ý 0.13.1: mọi chỗ ghi "31/31 VERIFIED" bên dưới nghĩa là đạt spec datasheet tại điểm đo, không phải khớp đường cong (xem `HANDOFF.md` §2).

## Chưa phát hành — vá theo bài thi MP566 25/12 (dừng ở S4)
- **27/12:** DK runtime tinh chỉnh nghiệm nút một lần bằng phần dư double-double: `dk verify-cpp` 1176LN từ -112 dB lên -139 dB. Hash `gmk_dk_runtime.h` đổi, bằng chứng DSP cũ phải tạo lại. `test_node_solve_precision`.
- Runtime DK: mạch từ 6 cổng phi tuyến trở lên mà tín hiệu chỉ đi một chiều giữa các nhóm cổng thì giải từng nhóm (`03b_port_blocks.h`); tắt bằng `-DGMK_DK_PORT_BLOCKS=0`. Ngưỡng dừng của VCA tính cả phần bão hòa. Bộ giải 11 và 13 tới 16 cổng, và tính gộp diode/BJT/JFET cả khi mạch có linh kiện không gộp được. `test_port_blocks`, `test_port_simd`.
- `dk bridge --os-config NAME=2,..`: mỗi nấc công tắc một mức oversampling, chung một độ trễ. 1176LN chỉ nấc ALL cần 8x: năm nấc kia khớp từng bit bản 2x, stereo 48 kHz từ 51 % còn 18-21 % (1 kHz, 0,5 FS), ALL giữ 61 %. `os-pick --config` in dòng `os-pick per config:`, cổng so từng nấc với os-pick, `freeze` đo lại, `cpu_product.txt` có thêm nấc nặng nhất. Không dùng chung với `--table`, `--cut`, `--inner-steps`, `--stereo-link`. `test_bridge_os_config`.
- `dk bridge` in mỗi núm một dòng: mức ra ở 0, 0.5, 1 tại 100 Hz, 1 kHz, 10 kHz, và vặn lên thì to hơn, nhỏ hơn, bớt treble, attack nhanh hơn, nhả nhanh hơn. Núm không đổi gì ở mức nhỏ thì thử thêm một tiếng 1 kHz ở 0 dBFS rồi -40 dBFS. Trên bài thi SSL R3 dòng này cho thấy ngay núm Makeup (BOM ghi 0 tới +20 dB) chỉ đổi 0,1 dB. `--knob-report off` để tắt. `test_knob_report`.
- `os-pick` đo 0,25 s nhạc trên chính mạch và máy đó rồi in trước thời gian cần (ít nhất tới nhiều nhất); nhiều nấc thì sau mỗi nấc in còn bao lâu. Ra stderr, file bằng chứng không đổi. `test_ospick_estimate`.
- **28/12, bớt việc tay (#176):** `dk op --solve P2:TP4=3.0` tự tìm vị trí trimmer cho đúng điện áp in trên sơ đồ, in luôn `--set` và giá trị khóa `10k@<ohm>`; trimmer không ai chỉnh thì có WARN (trước đây lặng lẽ đứng ở 0.5); `--timeout` tới được mọi lượt `gmk` chạy bên trong `audit-diff`. `test_op_solve`.
- `dk bridge`: đổi chế độ sau khi vặn một núm có ảnh hưởng thiên áp thì model mới khởi động từ điểm nghỉ của núm cũ, tụ liên lạc xả ra ngõ ra (đỉnh 6,3 lần toàn thang khi đầu vào im lặng). Nay `enterConfig` giải lại điểm nghỉ. `test_fuzz_bridge` (kèm bộ fuzz host độc hại).
- **26/12, after the re-audit of `3b2ca48` (NO-GO, 3 High) and the 1176LN exam:** (1) more than 8 pot elements: `setPotsRt` put the old value back without a word, every gate passed with dead knobs; the runtime now keeps 32 live and `dk emit`/`dk partition` refuse more (`test_d4_rt_pot_ydc.py`, 10 elements: 0.0108991824 stayed, now 0.00114715412 = fresh build). (2) `superseded/`: a first `hph_check.py` run that timed out, was cut or could not count heap calls no longer blocks a clean rerun; a pluginval FAILED in the same file as a passing hph report blocks again. (3) `sources fetch`: a page that sends on to another page is not logged as that page, the new URL is named.
- `anchor`: dòng `out_dbu` kèm `at=out` bị từ chối (tự so mức với chính nó, luôn PASS). `anchor specs` không đoán p-p, "10 dB below", dải trị, cân bằng kênh: nêu ra là chưa đọc. `test_anchor`, `test_anchor_specs`.
- `sources attach`: trang bị chuyển sang địa chỉ khác thì không ghi là đã mở; file trong thư mục phải tự nêu URL. `s1_check.py lvs` từ chối hai bản đều do `read2` sinh ra hoặc bản `INCOMPLETE`. `test_sources_connector`, `test_read2`.
- `check --release` đọc cả `superseded/`: pluginval, hph, wrapper FAIL trên đúng plugin đang phát hành thì chặn; os-pick FAIL trên netlist đang khóa thì in ra, không chặn. `test_hph_validator`.
- `sources fetch --plan`: trang không có từ khóa của chỗ thiếu thì ghi `NOT_FOUND`, dù trích dẫn đúng; `--quote` ngắn hơn 20 ký tự thì FAIL. `test_sources_fetch`, `test_s0_s1_hardening`.
- `freeze --decisions X` dùng đúng sổ X khi dự án có hai sổ; `1MEG` đọc được; R, C, L trị không đọc được thì FAIL; tải Highway thử lại 3 lần. `test_freeze_two_decisions`, `test_s0_s1_hardening`.
- [phòng] `sources add` nhận đường dẫn tính từ `--root` hoặc từ thư mục đang đứng; không thấy thì FAIL nêu cả hai chỗ đã tìm. `test_sources_connector path`.
- [phòng] `gmk.py init --gear "1176LN"`: tên trên máy vào tựa sổ, `sources plan` và `anchor specs` tìm theo tên đó chứ không theo tên plugin; sổ có sẵn thì chỉ cảnh báo. `test_sources_connector gear`.
- [phòng] Từ khoá nguồn khớp cả khi trang viết có dấu cách hoặc gạch nối (`VTB9045` = `VTB 9045`); `to 220 V` không phải `TO220`. `test_sources_connector keyword`.
- [phòng] `sources plan` không còn lấy link đăng nhập, chia sẻ, tìm kiếm, quảng cáo trong trang đã lưu làm việc phải mở; trang đã `attach` tính là xong. `test_sources_connector leads`.
- [phòng] `sources attach <lớp> FILE|THƯ_MỤC...` đọc thẳng JSON của Firecrawl, TinyFish, Bright Data, Parallel, Apify: tự lấy URL, chữ, nhiều trang một lệnh, mỗi trang một `--quote`; đoạn trích, kết quả tìm kiếm, HTTP lỗi, trang đăng nhập, JSON hỏng vẫn FAIL. `test_sources_connector connector`.
- [phòng] `sources attach` nhận PDF (hoặc thư mục PDF): tự rút chữ, giữ file ở `sources/docs/`, ghi manifest kèm trang có câu trích; bản vẽ, bản quét không có chữ thì giữ file nhưng không ghi là đã mở (rc 2); PDF trắng, hỏng vẫn FAIL. Trước đây byte thô của PDF được nhận là chữ. `test_sources_connector pdf`.
- [phòng] `sources fetch` bị mạng của chính máy này chặn: in sẵn lệnh connector cho đúng URL (PDF: lấy file gốc; trang: lấy chữ) và lệnh `sources attach` kèm `--quote`, `--plan` đã gõ. `test_sources_connector blocked`.
- [phòng] `sources attach`: kết quả connector tự báo hỏng (`success: false`, `error`, mã HTTP dạng số hoặc chữ, `status` lạ) ở tầng nào cũng FAIL dù có chữ đi kèm; trang tốt bên cạnh vẫn ghi; đọc được JSON thật của Apify web-fetch. `test_sources_connector failed`.
- [phòng] `sources add` không còn lặng lẽ thay file và sha256 của một id đã có: FAIL, nêu sha cũ; thay thật thì `--new-version "<lý do>"`, sha cũ và lý do ở lại trong dòng. `test_sources_connector version`.
- [phòng] `sources add --url U` giữ địa chỉ trong ghi chú (manifest cũ vẫn đọc được); `sources check` nêu từng file mất kèm URL và lệnh; `sources refetch [id [FILE]]` tải lại, chỉ nhận đúng sha256 đã ghi, bản khác thì báo và để riêng. `test_sources_connector handover`.
- [phòng] Một luật cho sổ nguồn trống và sổ đã ghi: thiếu lớp nguồn chỉ `--release` mới chặn, S0/S1/`check` nêu tên lớp còn thiếu; bằng chứng sai thì FAIL ngay. `test_friction_gates coverage`.
- [phòng] `op-compare` không có `tol_v`, `--tol`, `--rel`: dùng luật `tp_v` của `anchor` (0,1 V hoặc 5 %, lấy số lớn), in luật ra. `test_friction_gates tolerance`.
- [phòng] `bom-diff`: linh kiện có trong netlist mà danh sách hãng không có thì in sẵn dòng cần thêm vào `BOM.csv`. `test_friction_gates scope`.
- [phòng] `spice op`, `dk op`: in tên và công suất của transistor, diode từ 0,1 W trở lên (khoảng +20 °C ở vỏ TO-92, 200 °C/W theo datasheet onsemi) vì card đo ở 25-27 °C. `test_friction_gates heat`.
- `sources add` tự chép file ngoài project vào `sources/`; trùng tên khác nội dung thì từ chối. `test_exam_rows`.
- `sources plan` tìm theo từng linh kiện trong `sources/BOM.csv` (biến áp: bản của hãng và bản cũ ở nhà phân phối; đèn; op-amp) và theo họ mạch: Gate `- family:` hoặc `# <donor> → <máy>`. `stage check S1` nêu tên biến áp, đèn chưa ai mở datasheet. `test_sources_plan`.
- `gmk.py anchor specs`: số hãng in (đáp tuyến, méo, gain, mức vào/ra) thành dòng `targets.tsv`; `stage check S0` nêu số chưa có dòng, bỏ thì ghi `# skip ...: lý do`. `test_anchor_specs`.
- `anchor`: dòng `out_dbu` có `ref_f=<Hz>` = đáp tuyến so với tần số đó, chạy được qua transistor; cond `at=out` = mức hãng in ở ngõ ra, mạch không tới mức đó thì FAIL. `test_anchor`.
- `anchor specs` viết đáp tuyến bằng `out_dbu;ref_f=1000` ở -60 dBu (hết `fr_db` bị từ chối với transistor), mức ra bằng `at=out`; `stage check S0` nhận đúng dạng đó. `test_anchor_specs`.
- `anchor specs`: hai tài liệu cùng máy in khác nhau thì in `CONFLICT` kèm hai nguồn, dòng chờ chọn là `# CHOOSE M..`; `> 0.5%` đối `less than 0.5%` thì lấy bản đọc được, có ghi. Mức in ở ô xuống dòng được đọc. `test_anchor_specs`.
- `anchor specs`: PDF không có lớp chữ được nêu tên, số trang và lệnh kế (rc 1, S0 cũng đòi); `--ocr` đọc bằng tesseract, dòng ra là `# OCR M..` chờ so với trang. `test_anchor_specs`.
- `anchor specs`: số trong bài forum, bài review chỉ được nêu, không thành dòng; phép cộng thì lấy số sau `=`. `test_anchor_specs`.
- `anchor specs`: bảng đo của hãng (`Output voltage (VAC)`, `TP1 = 1.4 VAC`, `Test Point | VDC`) thành `out_dbu`, `tp_v` kèm điều kiện; số của người đọc, thiếu mức vào, chữ dính nhau thì bỏ và đếm. `test_anchor_specs`.
- `anchor specs`: tên máy khớp cả khi tài liệu viết gạch nối hay cách (`LA-2A`), không khớp khi nằm trong từ hay số khác. `test_anchor_specs`.
- `;set=<núm, công tắc>` hỏi ở `stage check S1` (tên dòng, tên linh kiện trong netlist), không hỏi ở S0. `test_anchor_specs`.
- `tools/extra/pdf_curve.py`: đọc nét vector trong PDF ra CSV, không cần trình duyệt. `test_pdf_curve`.
- Card `Z5V1` (Motorola DL150, UNVERIFIED: một `NBV` không theo hết gối, dòng lệch tới 78 %). `test_card_z5v1`.
- `spice`: zener bị tách diode giữ `CJO/VJ/M/TT` của card, thiếu thì 10 pF; hai zener đối đầu hết kẹt `Timestep too small`. `test_exam_rows`.
- `audit-diff` bỏ qua node chỉ chạm công tắc hở và đầu nối, in rõ tên; node mất số trong deck vẫn FAIL. `test_exam_rows`.
- `anchor fit-physical` chỉ đo dòng `fit` ở mỗi bước, in tiến độ. `test_exam_rows`.
- `gmk.py lock`, `gmk.py sources`: cờ thiếu trị số thì FAIL, không traceback. `GMK_FETCH_UA` đổi user agent; khác mặc định thì ghi `ua=` vào bằng chứng. `bundle_runtime.py --check --root DIR` so bản chép, bỏ qua CRLF. `op-compare` của cửa tự nhận `lib:`, `map:`. `test_pr_b_fixes`.
- Số `MODEL GAP` làm tròn nửa lên: 1.25 dB ghi 1.3, sổ cũ ghi 1.2 phải sửa. `test_pr_b_fixes`.
- `fit_curve.py`: khoảng tin cậy 95 % theo profile chi² (`check_profile`, bắt buộc có `sigma`; bắt đầu từ cực tiểu của chính chi² đó). `test_fit_curve_profile_ci`.
- ngspice chạy ở `ngbehavior` lạ thì FAIL trước khi chạy, cả trong `fit_curve.py`. `test_spice_ngbehavior`.
- `check`, `freeze`: `--cờ=giá_trị` đọc như `--cờ giá_trị` (trước đây bị bỏ qua mà không báo). `test_freeze_stop`.
- Mỗi `MODEL GAP` mới phải có số của chính nó trong sổ; dòng cũ không che được. `test_exam_rows`.
- `audit-4b` so với Oracle 16x (trước 8x): project cũ phải chạy lại `audit-4b` (dòng `# cmd` của từng file), không thì `freeze` báo DRIFT. `test_n7_oracle_os`.
- `freeze` nhận `--decisions F`; `gmk.py run --decisions F` nay đóng băng đúng sổ đó. `test_freeze_stop`, `test_gmk_run`.
- `scope.tsv`: `R1 R2 lý do` (cách bằng dấu trắng) là FAIL, in sẵn dòng đúng `R1,R2 lý do`; trước đây R2 lẫn vào lý do mà không báo. `test_s1_check`.
- `bom-diff`: các dòng `SW4<cực><nấc>` (`SW4b60 SWITCH 4x6`) là một SW4 của BOM, hết phải liệt kê vào `--ignore`; nhiều cực hoặc nấc hơn BOM ghi thì FAIL. `test_s1_check`.
- `bom-parse`: dòng thứ hai là đồ cơ khí (`Q6 heatsink 13 K/W`, đế, ốc) không còn thành "two values", in ghi chú; chân test `TP*` ghi số lượng theo số ref, số in khác vẫn được nêu. `test_bom_parse`.
- `s1_check.py read2`: đọc bản vẽ lần 2 từ nét vector của PDF ra netlist cho `lvs`; chỗ không đọc được (ảnh quét, trang không có chấm nối, chân không số, hình lạ) là dòng `EYE`, rc 1, kèm dòng nháp để điền bằng mắt. `test_read2`.
- `lvs` coi `C_BP` là `C`, `D` là `DIODE`: hai tên của một ký hiệu trên bản vẽ. `test_read2`.
- README chỉ đúng chỗ netlist mẫu `fixtures/ts500_r2/TS500.net` (gói slim có sẵn, ở thư mục gốc cạnh `kit/`) và có dòng mẫu cho công tắc xoay.

## 0.16.31 (25/12) — nâng cấp sau bài thi MP566 lượt A: bớt làm tay, bịt PASS giả
Chưa có số dòng làm tay mới: phải đợi lượt thi cuối. Test nêu tên nằm trong `kit/tests/`.

**Gear cũ sẽ FAIL cho tới khi làm lại (cố ý; dòng FAIL in sẵn lệnh):**
- Gate cần `- schematic: <id>`, nguồn khai bằng `sources add ID FILE --page P --drawing`. Không có bản vẽ: `- schematic: NONE <lý do>`, đi được S2–S4, không `--release`.
- `audit-4b`: 3 mức khác nhau, ít nhất 1 mức có hài so được (trừ mạch tuyến tính), mọi pot đo ở hai chỗ, đủ mọi nấc công tắc; `--band` hẹp hơn mặc định không tính.
- `os-pick`: file trượt ở bất kỳ đâu trong project đều chặn, tới khi sửa, `ACCEPT` hoặc dời vào `superseded/`; `--nmr-limit` nới lỏng không tính.
- `extra/wrapper_check.py`: plugin phải bằng `Engine` từng bit. Log pluginval cần dòng `gmk.py dsp-stamp --vst3`.
- Năm bằng chứng của S1/S3 thiếu cái nào thì cửa nêu tên cái đó: Gate `- bom_args:` (bảng trị số chép từ bản vẽ), `- op_args:` (điểm DC), `evidence/netgen*.txt` (`s1_check.py lvs`: hai lần đọc bản vẽ), `evidence/audit_diff*.txt`; `audit-mutate` cửa tự chạy. `op_args`, `netgen` nhận `NONE <lý do>`, in ra chứ không im. `test_s1_evidence`.
- `wrapper.txt` làm lại một lần: `callback_rt` nay vặn Drive, Output, Mix, Bypass của `Engine` ra khỏi mặc định và so với đúng tên núm (`tests/knob_check.h`, chép vào `dsp/tests/`). `test_wrapper_gate`.
- `os-pick` đo cả pot có tên trong `--set` ở vị trí 1, mọi mức: chạy lại `os-pick` cho gear có pot. `test_ospick_config`.
- `audit-diff` so đáp tuyến qua transistor, đèn, diode (trước đây bỏ qua); file cũ ghi `LAYER 1B SKIPPED` phải chạy lại; lệch hài do bước tính của ngspice không còn là FAIL; `ACCEPT` đã duyệt có tác dụng. `test_audit_diff_truth`.
- DSP phải sinh từ đúng `lib:` và `map:` của Gate; header nêu file khác thì FAIL. `test_bridge_gate`.
- `freeze` chạy lại cả `anchor`, `curve-check`, `wrapper`; ACCEPT chưa người duyệt: `FROZEN WITH n UNAPPROVED ACCEPT`, rc 2.
- Đo lại gear dùng card `NE5532`, `NE5534`, `TL072`, `LM4562` (cực op-amp nay theo card; `TL072`, `LM4562` thêm `SR` 20 V/us) và `12AT7`/`ECC81` (fit lại theo số in của Philips).

**Bỏ việc làm tay:**
- `spice ac --sens TOL%` cho mạch đèn, transistor; `spice ac|os-pick|audit-4b --config`; `audit-4b --f 1000,5000 --neg` trong một lệnh và một file.
- `s1_check.py bom-parse` đọc parts list PDF/TXT/CSV; `bom-diff --ignore-file scope.tsv`; `anchor A.net B.net ..` xếp hạng nhiều netlist.
- `dk fit --xfmr T1 --spec "1% 0dBu 30Hz rs=600 rl=10k"` ra dòng `T1_SAT` để dán.
- `os-pick` in cặp `--vfs-in/--vfs-out` cho preamp gain cao và mức cao nhất còn đạt khi mọi OS đều trượt.
- `dk verify-cpp` tự lấy header đang giao; `freeze` dừng sớm khi `check --release` FAIL; `curve-check --root`.
- `doctor` in lệnh clone JUCE, gói apt, `highway fetch`; thiếu numpy/scipy: một dòng FAIL. `dk op` in áp mọi node. `sources -h`, `anchor -h` đủ cờ.
- 21 card op-amp mới (`LT1206`, `OPA134`...) có trang datasheet. `fit_curve.py` đọc uTracer `.utd`, `--ia-min`, `sanitize`, `--loss soft_l1` (mặc định vẫn `linear`); `check_deck.py` soát deck tải về.
- `sources fetch` bị mạng của máy chặn: dừng, chỉ sang connector web rồi `sources attach`.

**Sửa số sai:**
- `dk`, `gmk ac`, `dk fr|ir`, `anchor`: A0/GBW từng op-amp theo card (trước là hằng 1e6/10 MHz). `audit-diff` lớp 1B so FR thật (trước luôn SKIPPED).
- Newton với op-amp nhanh: giới hạn bước ở nút cực và tính lại độ dốc khi qua mức chống windup. Mạch không có op-amp giữ nguyên từng bit; `ts500_l36` lệch bản cũ −116 dB ở 96 kHz, −10 dBu (bản cũ mất tới 142 mẫu, bản mới 0). Newton kẹt thì in tên linh kiện.
- `spice ac` dải hẹp không treo nữa; mỗi tiến trình ngspice trần 4096 MB (`GMK_MEM_MB`).
- `bridge_suite.py` dựng mỗi mạch với full scale đủ cao: cả 5 mạch mẫu PASS.

**Cửa phát hành (audit mù trên bản cũ: 2 Critical, 9 High):** đọc mọi file được trích, `check_sync` 0 hằng số không còn là PASS, `spice op` báo lỗi khi ngspice hỏng, `hph` 0.2.0 đọc con số. Phần cố ý giả mạo chưa làm.

**Đầu vào nay bị từ chối:** `--f 20:20k:48` (chữ k), `--sens 20` thiếu `%`, quá 5000 điểm, `--load` với node không có, card op-amp có `A0`/`GBW` ≤ 0.

Gói slim: bỏ `templates/dk_rt/` (nguồn của bản gộp).

## 0.16.31 (24/12) — Phase 1 (PR #46, #47, #51)
- `gmk ac` từ chối đèn, diode, BJT, JFET nằm trên đường `--in` → `--out`, trừ khi có `--allow-open`.
- `sources`: không giả User-Agent trình duyệt khi bị 403; trang mở được mà ít chữ ghi `NO_TEXT`; câu trích trượt thì trang được cất ở `_pending`; `sources grep` bỏ qua sổ của chính kit.
- `os-pick`: Oracle hỏng thì in đúng tín hiệu, mức, mẫu; giữ pot đã `--set`; nhận `--flag=val`; cảnh báo gain đỉnh > 20 dB.
- Card `12AT7`/`ECC81` có dòng lưới (nguồn: luận án Dempwolf, ghi trong `audio_std.lib`). Op-amp ngoài danh sách sẵn dùng được qua `.lib` hoặc cờ. `bom-diff` in số dòng bị bỏ qua.
- Nền SAT: `reset()` đưa engine về trạng thái sạch.

## 0.16.31 (23/12) — việc làm tay ở từng gear đưa vào kit
- `fit_curve.py` diode, zener, BJT, JFET: ngspice làm mô hình linh kiện, thay bốn bộ giải tự viết. Zener fit thêm `NBV`. Sai lệch lớn nhất so với sự thật (nhiễu 1,5 %, 5 lần): zener 5,1 V 63,8 % → 1,16 %, zener mềm 2,4 V 1720 % → 1,45 %; các loại khác như cũ. Cần cài ngspice.
- BJT thiếu `VBBE` mà tiếp giáp B-E bị đẩy ngược quá 5 V: WARN nêu tên transistor, số vôn, khóa cần thêm và nguồn số (`dk thd`, `audit-4b`, `dk emit`, `dk partition`, `dk bridge`, `os-pick`). Lúc sinh DSP kit tự thử +6 dBFS, pot như `--set` và pot = 1. `dk emit` thiếu `--vfs-in`: NOTE theo giả định 0 dBFS = +24 dBu.
- `audit-4b`: hài to và bằng nhau ở hai bên = `THD ... PASS` kèm trị số hài to nhất; trước đây in "mức quá nhỏ để kết luận". Mọi hài dưới ngưỡng nghe: vẫn là chưa kết luận.
- Lệnh mới `dk regen <dsp>`: sinh lại DSP từ header của chính nó sau khi đổi trị số, in khác biệt trước/sau. Header sinh ra có thêm dòng `// gmk dk args`.

## 0.16.31 (23/12) — BJT đánh thủng ngược B-E (runtime `471d7de0`)
- Khóa card mới, tùy chọn: `VBBE` (V, mặc định 0 = tắt), `NBBE` (1), `IBBE` (1e-6 A), tên theo VBIC. Dòng base thêm `-IBBE·exp(-(vbe+VBBE)/(NBBE·Vt))`, không thêm ẩn. Không có `VBBE`: header sinh ra và đầu ra giống từng bit bản cũ (TS500, MP573, rude tube; mono, stereo; có và không AVX2).
- `gmk spice` thêm diode B-E cho transistor có `VBBE` (ngspice bỏ qua khóa này). Diode nằm ngoài RB, RE: chỉ gần đúng khi tiếp giáp B-C cũng dẫn (MP573 burst +24 dBFS: 175 ms, đặt ở tiếp giáp trong 160 ms = bộ giải DK).
- Test `test_bjt_be_breakdown.py` (nhóm chậm, `selftest --fast` bỏ qua).

## 0.16.31 (23/12) — kit gọn + bộ giải luôn hội tụ
- Bộ giải: plugin sinh ra không còn chặn số vòng Newton rồi lặp lại điện áp mẫu trước (`test_rt_mode_converges.py`). Nhân đèn stereo viết bằng google/highway; tải header bằng `gmk.py highway fetch`, thiếu thì dùng bộ giải scalar. COMP base xóa trạng thái khi khởi động lại.
- Xóa lệnh `abx`, `capability-audit`, `replay`, `import-cir`, `wire-diff` (so netlist dùng netgen, đọc dòng `Result:`), `make_full.py` (dùng `git archive -o kit_full.zip HEAD gearmodkit`), fixture `ts500_r3` (trùng `ts500_l36`).
- `AGENTS.md` HW: luật chọn bản vẽ gốc.

## 0.16.31 (23/12) — gói slim thành một thư mục Agent Skill cài được vào nhiều agent
- `make_slim.py`: zip có đúng một thư mục `gear-mod-kit/`, bỏ refs/test/log/handoff. `kit/TOOLS.md` chỉ agent tới tool số hóa đồ thị.
- `fit_curve.py` / `curve-check`: CSV `method=plot` thiếu `tool=` (hoặc đọc bằng mắt) bị từ chối.
- Sửa: `description` của `SKILL.md` gốc không bọc nháy (có `: `) làm skills CLI 1.12.2 bỏ qua skill; `test_slim_portable.py` kiểm mọi `SKILL.md`.
- `test_dsp_stamp.py` ca X2d ghi thêm `tool=` (dữ liệu tổng hợp) để vẫn kiểm: dữ liệu đồ thị không bao giờ thành VERIFIED.
- Cài bằng `npx skills add` và `gemini skills install`: đo ở mức file + gate, chưa chạy LLM (bảng trong `README.md`).

## 0.16.31 (23/12) — P0 sau kiểm toán 3 nhóm (runtime `13e7168f4741`)
- Runtime: tầng OPTO / CORE có HYST không dùng bảng cổng nữa; NaN/Inf không còn vào trạng thái ở `nv == 0` scalar và đường bảng (mono, stereo); mẫu lỗi được đếm trong `samples`. Test `test_dk_state_guard.py`; `test_d4_rt_pot_ydc.py` đổi đặc tả ca `opto_tbl`.
- `freeze`: ACCEPT sai sha / trong fence / lý do ngắn / block cũ không còn được tính; `returncode` và `stderr` của lệnh chạy lại được đọc; bằng chứng CPU thiếu `# dsp sha256` = FAIL. Test `test_freeze_accept_rc.py`.

## 0.16.31 (21/12) — đợt 2: N3/N4/N5/B1/CUT/P1 (sau đợt 1 bên dưới)
- `gmk.py <lệnh> --help|-h` in usage, rc 0, không chạy lệnh (trừ `dk <mode> --help`). `spice op` thiếu `--print` in các node có tên.
- Ma trận phủ theo lớp linh kiện (test_coverage_matrix): loại part khác loại `.model`, lõi triode/pentode thiếu khoá, `dk emit` không `--config`, audit-4b bỏ part không hỗ trợ, VERIFIED không có kênh curve, MOSFET chỉ spice, op-amp không có card: từ FAIL/WARN một dòng thay vì chạy ngầm.
- audit-diff giữ sàn −90 dBc (độ phân giải so dk với ngspice, không phải ngưỡng nghe).

## 0.16.31 (21/12) — đợt 1: sửa sau audit wave2b
- Sửa: hồi quy Probe `STB_GNU_UNIQUE` (`make_shared` -> `shared_ptr(new)` trong dk_rt; đầu ra bit-identical); `freeze` coi null ≤ −120 dB là khớp (sàn số học); `spice` chạy được khi TEMP/đường dẫn có dấu cách; 68 chỗ thiếu `encoding='utf-8'`; bằng chứng UTF-16/BOM đọc đúng; `doctor` chỉ cách cài theo HĐH; 47 đầu vào bẩn của CLI -> một dòng FAIL (trần 5000 điểm `--f`, 64 mức `--levels`).
- Gate: fence trick (một bộ phân tích fence dùng chung, fail-closed); `--allow-accept` in `PASS KÈM n ACCEPT CHƯA DUYỆT`; `check` không --release ghi rõ không phải phán quyết phát hành; bỏ miễn trừ `superseded`; pluginval bắt buộc khi có `juce_add_plugin`; PENTODE VERIFIED cần curve-check; `curve-check` mặc định max và median ≤ 10 %; bảng block DECISIONS lệch netlist = FAIL; `sources audit` đọc fence như gate.
- Test: spec `test_trust_attacks.py` đổi (thêm `reason=`, sửa ca X2 từng xanh giả vì models.lib bị cắt rỗng): sha mới khác 3af69bac. Test mới: cli_bad_input, gate_integrity, win_* (5), freeze_null_floor, fence_parity, m2_curve_pentode, m2_block_table. `test_v0153` F4a sửa đường dẫn `.gmk_bak/` (lỗi có sẵn từ wave2b).
- Dọn: xoá `pot_group`, `encode_config`, `sync_runtime_header`, `study.STAGES`; `tools/dk.py` -> `tools/dk_engine.py`; `_cap_audit` xuống core (phá vòng admin<->gate); docstring `extra/*.py`.
- Đo lại evidence MP573 trên runtime ceb723af (null 15 kHz −99.4 -> −95.3 dB; CPU đo bằng phương pháp khác, xem `# note:` trong file).
- Giới hạn: phần Windows chỉ mô phỏng trên Linux; `tablegen --table` chưa dùng được với chỉ MSVC.

## 0.16.31 (wave2b, bổ sung: thay đổi hành vi đã có trong cây nhưng chưa được ghi; so với nhánh cũ bằng diff, 21/12)
- `dk bridge` (C++ sinh ra trong `dk/bridge.py`): thêm `--os-max {2,4,8}` (>= `--os`) và `setOversampling(os)` đổi OS lúc chạy (`kOs`, `kOsMax`); `fadeStep_` 0,025 s -> 0,012 s; `potCoeff_` đổi từ `1-exp(-8/(0,010 fs))` sang `1-exp(-1/(0,015 fs))` (núm chậm hơn, mượt hơn); chuyển config crossfade bằng sin/cos (giữ công suất) thay vì tuyến tính; bỏ `updateRestGain()` (độ lợi nghỉ chỉ đọc từ cache `restGainCache_` dựng ở `prepare`); `setPots(..., false)` -> `setPotsRt(...)` trên đường audio.
- `dk partition` (`dk/partition.py`): bước đo đỉnh tín hiệu pot lấy thêm `pk_lo` (so với `pk_hi`, lấy lớn hơn); trần đỉnh `max(4 pk_n, 10 vin) <= 30` -> `max(10 pk_n, 15 vin) <= 50`.
- `dk emit`, `dk partition`, `dk bridge` (`bridge_controls`): khi `gmk_dk_runtime.h` trong outdir bị sửa tay, bản đó được lưu vào `<outdir>/.gmk_bak/` rồi mới ghi đè (kèm cảnh báo WARN), không còn mất âm thầm.
- `check --release` / `_validate_audit4b` **NỚI**: không còn đòi >= 2 dòng hài (`n_h >= 2`) nếu bằng chứng có >= 2 dòng `H.. > fs/2` và >= 1 dòng `Spur không hài (alias)`. CHƯA có test riêng cho nhánh nới này (ghi để khỏi tưởng đã được bảo vệ).
- `_bridge_gate`: đọc `kOs` từ mọi `CompModel.h` của sản phẩm; khác nhau -> FAIL `inconsistent kOs across CompModel.h files`; bỏ qua thư mục `superseded` và `fixtures` khi tìm `CompModel.h`.
- `manifest --verify-copies`: kiểm cả 3 bản `gmk_dk_runtime.h` vendored (mp573_gate/, vstripx_src/) trùng với `templates/gmk_dk_runtime.h`.
- `dk`: có `--help`/`-h`; `--table-vin` dùng sai chỗ (không phải emit/partition, hoặc thiếu `--table`) in cảnh báo WARN thay vì bị bỏ qua im lặng.
- Cấu trúc: `tools/gmk/dkcmd.py` tách thành package `tools/gmk/dk/` (bridge, cli, common, emit, partition, setup); `tools/gmk/gate.py` tách thành `tools/gmk/gate/` (approvals, bridge_gate, commands, validators). Runtime C++ nay là các mảnh `templates/dk_rt/*.h` (NGUỒN) + `tools/bundle_runtime.py` sinh `templates/gmk_dk_runtime.h` (`--check`, `--sync` ra 3 bản vendored). Không sửa tay bản gộp.
- Sửa trong bản bổ sung này: (a) hồi quy `STB_GNU_UNIQUE` của probe: `std::make_shared<TblCacheEntry>` (sinh `_Sp_make_shared_tag`) -> `std::shared_ptr<TblCacheEntry>(new ...)` ở `dk_rt/03_model_table.h`, chỉ chạy ở `prepare()` (ngoài đường audio); `test_probe_isolation` xanh lại; (b) `gmk freeze`: null ở đáy số học (<= -120 dB) coi là khớp số lưu (trước đó -209 vs -190 dB bị DRIFT "19,3 > 0,5" trên TS500), null lệch thật vẫn bị bắt (`test_freeze_null_floor.py`); build lại cpu bằng `core.build_cpp` (g++/clang++/Visual Studio) thay vì cứng `g++`, luôn build C++17 và bỏ cờ `-std` của lệnh lưu.

## 0.16.31 (18/12, pot mặc định của sản phẩm bridge đúng với config đã calibrate)
- `dk bridge`: `bridge_controls` đọc pot mặc định bằng regex chỉ biết `{pot0}};`; config có GMIN-shift (gear ghép trực tiếp, vd AB528) kết thúc `{pot0}, {}, 0.0, gshift};` nên mọi núm lặng lẽ mặc định 0,5 bất kể `--set P1=1` (AB528: lệch -6 dB ngay khi mở). Sửa regex. Test: `test_bridge_pot_default.py` (FAIL 2/3 trước, PASS 3/3 sau).
- `check --release` (re-emit của header `dk emit`, `gate.py`): chỉ đọc 60 dòng đầu của header nên chỉ thấy 4-5 config đầu; sản phẩm 18 config (AB528, 11 dòng/config) re-emit ra header 4 config và luôn báo "differs from a fresh dk emit". Sửa: `_emit_cfgs` đọc cả header. Test: `test_emit_cfg_scan.py`. Tái hiện trên AB528: `check --release` FAIL "differs ... line 65" trước, hết dòng đó sau.

## 0.16.30 (18/12, kiểm toán 0.16.29: stereo dùng chung bảng)
- `dk bridge`: kênh phải đọc bảng cổng của kênh trái (`tblShare`, trước đó không ai đặt: dựng bảng hai lần, `prepare` ~1,3 s/kênh và 2 × 6,3 MB cho preamp 7T). `CompModel` không còn copy được (con trỏ sang kênh trái sẽ treo). Runtime không đổi, bằng chứng MP573 giữ nguyên.
- `test_dk_table.py`: thêm kiểm bridge stereo: kênh phải dùng bảng kênh trái (FAIL trên bản cũ: `share 1 1 0 0`), 0 cấp phát heap trong `processFrame` đường bảng, đầu ra hữu hạn.
- Audit 18/12 (ghi để khỏi đo lại): preamp 7T bảng, pluginval s10 SUCCESS (Linux), audit-4b 0 dBu PASS; ở +5 dBu 1 kHz audit-4b SỬA H4/H8 ở 2x, y hệt bản không bảng (do OS 2x vs Oracle 8x, không do bảng).

## 0.16.29 (18/12, luật trần bass 0.a thật sự chạy)
- `os-pick`: thêm tín hiệu `bass note 41 Hz + snare` (41/82/123 Hz + dải 200-5000 Hz) vào MUSIC. Trước đó trần −60 dB cho hài ở cơ bản < 100 Hz chỉ có unit test, không tín hiệu nào của MUSIC chiếm ≥ 10 % công suất ở một vạch < 100 Hz (audit 18/12). Test: `test_ospick_rules.py` (FAIL trên bản cũ, PASS mới).
- Đo lại 18/12 với tín hiệu mới: JFET DI 2x PASS (−13,4 dB), opto 2x PASS, preamp 7T `--table auto` 2x PASS (−33,8 dB, 1,80 %). MP573 chưa đo lại. Bảng tablegen dùng chung MUSIC nên cũng gate thêm tín hiệu này (preamp 7T vẫn qua).

## 0.16.28 (18/12, bảng cổng thay Newton cho preamp 7T)
- **`dk emit|bridge --table K,R,N|auto [--table-fs ..]`** (`tools/gmk/tablegen.py`, `Model::tblSetup/tblProcess` trong `gmk_dk_runtime.h`): bảng k trục thay Newton, tra bậc 3 theo thời gian không đổi. Mỗi tốc độ giải một bảng; **cổng ngay lúc emit** so với Newton trên 22 tín hiệu ở +6 và -3 dBFS (NMR <= -6 dB, khung 43 ms <= -3 dB), rate nào trượt thì không có bảng và runtime giữ Newton. Config có núm sống không có bảng. `os-pick --table` đo sản phẩm dùng bảng.
- Preamp 7T 2x stereo 48k (os-pick, cùng NMR -33,8 dB vs Oracle 16x): CPU 94,3 % -> 1,79 %. Lõi 77-79 ns phẳng so với Newton 559-729 ns (tín hiệu nhẹ; tới 10 us khi clip). `evidence/preamp7t_20261218/`.
- Bảng cũ trong `evidence/table_engine_20261217` (tab.py) KHÔNG đạt ở +6 dBFS: thiếu train trầm, bass + snare +21 dB; sửa bằng LF22/45/70 + độ dài train theo fs (`tablegen.train_signals`).
- Sửa 2 lỗi audit: `test_probe_isolation` ép `CXX=g++`; `os-pick --dbfs/--input-gain/--levels/--nmr-limit` sai định dạng ra một dòng FAIL, không traceback.

## 0.16.27 (17/12, CPU nhẹ hết mức tai cho phép)
- **`os-pick` tự tìm linh kiện không ai nghe ra là phi tuyến** (nguồn dòng, diode bias...) và đưa chúng ra khỏi bộ giải. So trực tiếp với mạch đầy đủ ở cùng OS, 5 tín hiệu, mọi mức trong `--levels` và +6 dBFS vào plugin, mọi vị trí pot; chỉ giữ khi mọi ca dưới ngưỡng che, nên clip vẫn còn. In ra `--os N --linearize ...` để chép cho `dk bridge`. `--no-auto` để tắt.
- Preamp 7 transistor, 2x, stereo 48k (0,5 FS / clip / 15 kHz): 74 / 81 / 52 % -> 20 / 23 / 20 %; null so mạch đầy đủ -121 dB ở -20 dBu, -62 dB khi đang clip. MP573 và JFET DI: linh kiện nào cũng nghe ra, không bỏ được.
- Gate: sản phẩm nặng hơn kết quả `os-pick` (OS cao hơn, hoặc không dùng `--linearize` nó in) là FAIL.
- Bộ giải có bản tối ưu thêm cho 7, 9, 10, 12 cổng phi tuyến.

## 0.16.26 (17/12, lượt dùng thật đầu tiên bởi phiên khác: AB528 kẹt ở S3)
- **C++ `dcok=0` trên preamp rời ghép trực tiếp: sửa gốc.** Nút chỉ chạm transistor/diode (Q3→Q4, LED bias, tải nguồn dòng) làm điện trở cổng tới 1e11 ohm, double không đủ chữ số. Nay khi điện trở cổng ở DC > 1e9 ohm, 1 µS qua mỗi mối nối được chuyển từ linh kiện sang ma trận tuyến tính (i = S·v + i'): cùng phương trình, không thêm linh kiện, netlist giữ nguyên. Áp cho cả Python lẫn C++. Mạch không có nút như vậy: ra giống từng bit bản 0.16.25 (5 mạch, 48–384 kHz).
- Dò điểm DC: bước nâng nguồn giữa chừng không hội tụ không còn bị tính là hỏng, điểm ở đủ nguồn quyết định; trượt thì thử lại 200 bước.
- `audit-diff`: ngspice `op` chạy `reltol 1e-7` (trước 1e-4 = 1,6 mV trên rail 16 V, lớn hơn ngưỡng 1 mV); nút chỉ có tụ được nêu tên, không so. Ngưỡng 1 mV không đổi.
- `search_log`: bỏ lớp `project` khỏi phần bắt buộc; lớp bị chặn ở 2 trang khác nhau do chính `sources fetch` ghi thì coi như đã đi tìm.
- **Trần CPU 25 % không còn là FAIL** (theo yêu cầu "không có ngưỡng, nhẹ hết cỡ"): trên 25 % báo WARN kèm cách làm nhẹ, FAIL chỉ khi trên 95 % ở host tới 96k (không chạy nổi realtime) hoặc thiếu phép đo.
- CPU mạch lớn (từ 9 cổng phi tuyến): LU dùng AVX2, nhẹ hơn khoảng 25 %. Vẫn nặng khi ép clip: preamp 7 transistor 2x.
- Mạch mẫu và test: `fixtures/bridge_suite/discrete_preamp.net`, `kit/tests/test_direct_coupled.py`. AB528 gốc CHƯA chạy lại ở đây (netlist nằm ở phiên khác).

## 0.16.25 (16/12, CPU: nhẹ nhất mà nhạc còn che hết sai lệch)
- **`os-pick` chọn OS theo từng mạch, chạy TRƯỚC `dk bridge`** (khoảng 30-60 giây, trước 3-8 phút; Oracle là lõi C++ giải mạch đủ ở 16x). Chấm 5 tín hiệu giống nhạc (3 tông, saw lead, cymbal, full mix, solo nốt cao 3,1 kHz); dừng ở mức đầu tiên đạt. Lệch gain < 0,1 dB và pha < 5° không tính là nhiễu (MP573 2x 15 kHz: +5,4 dB -> bỏ ra). Pot = 1 luôn được đo thêm ở mức thấp nhất của `--levels`. Đổi tiêu chí: sine đơn 5 kHz và 9+11 kHz ở mức quá tải chỉ còn chấm khi thêm `--strict`.
- Kết quả mạch mẫu (-6/+6 dBu): 12AX7 2x; BJT, biến áp+lõi 4x; JFET 8x; MP573 (+4/+18 dBu) 2x. Trước: 8x cho tất cả.
- Runtime: điểm khởi đầu của mỗi mẫu dùng LU cũ + thay đổi nguồn khi ngoại suy không đủ chính xác. Cùng nghiệm (<= -137 dB trên 6 mạch, 48-384 kHz; riêng MP573 ở 36 V, giải 48 kHz: -28 dB, tốc độ này kit không dùng). Vòng Newton còn khoảng một nửa trên tín hiệu rộng băng. MP573 trong strip, +20 dB: 38,3 -> 25,7 % (48k), 43,0 -> 24,4 % (96k).
- `dk bridge`: `--os 2` ở host 88,2k trở lên và `--os 4` ở 176,4k trở lên giải một lần mỗi mẫu host (trước: hai lần), latency không đổi. MP573 2x: 96k -22..-31 %, 192k -22..-47 %.
- `os-pick --cpu-only` từ chối DSP demo (bridge hỏng thì từng báo "0,5 %"). `audit-4b` nói rõ khi chỉ trượt vì alias của sine đơn. Ngưỡng gate không đổi.

## 0.16.24 (16/12, kiểm toán đối kháng 0.16.23)
- **Gate:** `audit-4b --linearize` và `os-pick --linearize` đơn giản hoá cả Oracle, nên sai lệch tự triệt tiêu. JFET DI của B5 lượt 3 (`--linearize Q1`), P1=1, +6 dBu: in null -76 dB, thật -24 dB, NMR +20,3 dB (nghe ra); release vẫn PASS. Nay `audit-4b` từ chối cờ đó; `os-pick` chỉ linearize sản phẩm, đo thêm mọi pot ở 1; release đòi os-pick có cùng `--linearize` với dòng `emit:`.
- Runtime: LU cỡ 3-8 mở vòng sẵn (cùng phép tính, cùng thứ tự; trùng từng bit trên 7 mạch). Mạch 2 transistor, sine 15 kHz: CPU khoảng 30 -> 24 %, nên không cần linearize để qua trần 25 %.
- `VDL_COMP_DSP_Base`: nối lại bus side-chain ngoài thì xoá mẫu cũ trong bộ lọc (0.16.23 bỏ qua bộ lọc khi bus ngắt, tiếng cũ làm nén giật ở block đầu).
- `run.py build`: `--parallel` có số job theo số nhân (0.16.23 để trống = `make -j` không giới hạn, hết RAM ở máy 8 GB).
- `freeze`, `replay`: đọc output UTF-8 rõ ràng (code page Windows cp1252: luôn NOT FROZEN). `freeze` vào S5 và README.
- `check --release` in số dòng nằm giữa "bỏ qua" và "sửa" (trước im lặng).
- `VDL_SAT_DSP_Base/run.py check|build` chạy được từ thư mục bất kỳ. MP573: đo lại 5 bằng chứng trên runtime mới (CI đỏ ở 0.16.23 vì chép runtime sau khi chạy selftest).

## 0.16.23 (16/12)
- Runtime: giải hai kênh một lượt (`processStereo`, AVX2+FMA / SSE2 / NEON), `expCutoff`, LU cỡ 1-2 viết sẵn. `dk bridge` dùng đường stereo. Windows: mọi file tạm của `spice`/`dk` ghi UTF-8. Test `test_stereo_simd.py`.

## 0.16.22 (16/12)
- Lệnh `freeze`; `audit-4b`, `dk verify-cpp` tự ghi `# cmd`; release đòi dòng `oracle ngspice` và đủ Null/Gain/hài mỗi mức; CPU sản phẩm đo thêm mức clip và 15 kHz; quét `audit_diff*` chưa trích. Test `test_freeze.py`, `test_lu_reuse.py`, `test_refusals.py`.

## 0.16.21 (16/12, B5 lượt 2)
- Runtime DK giữ LU của Jacobian qua nhiều mẫu, sửa bằng một bước refinement tự đo sai số, trượt thì tính lại như cũ (backoff 1-16 mẫu). BA284 (3 BJT, 8x): CPU stereo 28-29 % -> 21-23,5 %; output lệch runtime cũ <= -141 dB (20 điểm, 50 Hz-15 kHz, 0,5-200 mV). KHÔNG nhanh hơn khi overdrive. Chưa có test riêng trong selftest cho đường này.
- `anchor` metric `fr_db` từ chối khi tín hiệu đi qua transistor/đèn (trước: ra -52 dB thay vì 18). Docs: `verify-cpp --level`, `dsp-stamp` trước pluginval, `- mod: none`.

## 0.16.20 (16/12, những gì B5 vấp; test: `kit/tests/test_bridge_gate.py`)
- Card `BC550C`, `BC850C`: bỏ `TR=800us` của vendor. Transistor tín hiệu nhỏ không có thời gian tích trữ cỡ đó (2N3904: 250 ns); nó làm ngspice mất 14,6 dB ở BA283 +10 dBu khi clip. DK không dùng `TR` nên âm thanh plugin không đổi.
- `audit-diff` in verdict cuối: `PASS` / `FAIL` / `MODEL GAP` (solver khớp, card có tham số DK không mô hình; liệt kê tên). Ngưỡng và exit code không đổi. `stage next` không đi tiếp khi FAIL; `MODEL GAP` phải ghi vào DECISIONS.md, release kiểm file được trích.
- CPU sản phẩm: đo thời gian CPU của tiến trình (Windows: đồng hồ thường), 20 vòng xen kẽ các mức. Trước: cùng plugin dao động 17-39 % nên gate FAIL oan. Đo riêng: `os-pick --cpu-only --dsp dsp` (khoảng 15 giây, không đụng file os-pick).
- `ac --sens` từ chối khi transistor/đèn mang tín hiệu (trước: vẫn chấm SỬA trên mạch đã bỏ transistor). `spice op` thiếu `--print` thì nói rõ. `sources plan` không còn tìm bằng chữ verdict (QUA, GHI, H2).

## 0.16.19 (16/12, B4: những gì B2 vấp)
- CPU runtime DK: ước lượng sai số tính đúng độ cong của anode (yếu hơn lưới μ lần), bỏ tính dòng lưới khi lưới âm sâu, vòng Newton/LU biết trước cỡ ma trận. Plugin AB763 (2 đèn, 3 núm, stereo 48k): 35,3 → 22,6 % một nhân.
- `dk bridge`: `--vfs-in/--vfs-out` (V ứng 1.0 FS; `audit-4b`, `os-pick` tự đọc lại), `--names "P1=Volume"`, pot đuôi A/C có hành trình log/antilog ở núm host (giá trị tham số không đổi).
- `dsp/run.py check`: ngưỡng so lặp lại theo đỉnh tín hiệu (trước 1e-6 tuyệt đối, ngõ ra 19 V báo FAIL giả), in lý do khi FAIL.
- `os-pick --dsp dsp`: đo CPU stereo của plugin ở 48/96/192k, ghi `evidence/cpu_product.txt` kèm dấu DSP.
- Gate product từ bridge đòi thêm CPU stereo và log pluginval 10 SUCCESS (trước: bỏ qua pluginval hoặc đo một kênh mono vẫn PASS); nhận bundle `.vst3` là thư mục.
- `stage next` chỉ lệnh kế tiếp cho S3–S5. Docs: 8 lớp nguồn ở S0, trần CPU ở S4. `sources plan` chỉ đúng lệnh `fetch`/`attach`. `import-cir`: pentode đọc đúng, số chân lạ thì FAIL, dòng bỏ qua có WARN. Thêm netlist đèn mẫu `fixtures/bridge_suite/triode_12ax7.net`.

## 0.16.18 (16/12, B3)
- Windows: kit dùng Visual Studio trước, rồi mới clang/g++, ở mọi lệnh (`run.py check`, `audit-4b`, `os-pick`, `dk verify-cpp`). Trước: `verify-cpp` chỉ nhận g++/clang++, nên máy chỉ có Visual Studio không qua được `check --release`.
- Project ở ổ khác với thư mục tạm (D: và C:): `dk verify-cpp` hết crash. Đường dẫn có dấu cách: `check_sync` trước đây bỏ qua im lặng việc kiểm models/map, nay kiểm.
- `gmk_dk_runtime.h` biên dịch được bằng clang trên Windows (trước: 20 lỗi `requires target feature 'avx'`; `dsp/run.py check` chọn clang nếu có trong PATH). CI có job Windows đi từ netlist tới pluginval.

## 0.16.17 (16/12, B1)
- `dk verify-cpp` đếm Newton fail cả ở lần chạy 15 kHz (trước chỉ 1 kHz). TS500 toàn mạch, runtime 0.16.14: 11480/16384 mẫu không hội tụ mà vẫn PASS; nay FAIL.
- C++ và Oracle Python có bước cứu cuối khi Newton thường và Newton damped đều hỏng: đi từ nghiệm mẫu trước theo 4 rồi 32 nấc. Trước đó cả hai cho số sai (tới 1,1 V) ở 3–4 mẫu đầu của sine 15 kHz bật từ im lặng; nay khớp nhau 1,8e-7 V. Mẫu phải cứu tốn thời gian hơn bình thường, mạch lớn cần đo riêng.

## 0.16.16 (16/12, dòng lưới đèn; test: `kit/tests/test_tube_grid.py`)
- Triode có dòng lưới: `GG`, `XI`, `CG` trong `.MODEL … TRIODE`, `Ig = GG·(ln(1+exp(CG·Vgk))/CG)^XI` (Dempwolf & Zölzer, DAFx-11), trong dk, deck ngspice và C++. `12AX7`: tham số đo thật (Table 1, đèn RSD-1). `12AU7`: fit một ECC82 đo bằng uTracer (manual tr. 52, `models/curves/12AU7_ig_vg.csv`, sai lớn nhất 9,4 % ở +5/+10 V); `CG` mượn của 12AX7.
- Tầng 12AX7 (lưới 68k, +10 dBu): mức ra −2,6 dB, H2 −21,5 → −10,3 dBc so với card cũ. dk và ngspice lệch 0,001 dB, C++ null −223 dB. Ba đèn 12AX7 trong paper khác nhau khoảng 0,1 dB mức ra.
- Deck ngspice của triode: dòng anode bị giữ ở exp(50) khi lưới dương mạnh, lệch dk 0,12 dB ở +24 dBu. Đã sửa, còn ≤ 0,001 dB.
- Thêm 14 card đèn từ circuit-codex (CC0): 12AY7, 12AT7, 6SL7GT, 6CG7, 6AT6, EL84, EL34, 6L6GC, KT66, EF86, 6SJ7, 5879, 6973, 7591. UNVERIFIED, mỗi card fit một điểm datasheet, chưa có dòng lưới.

## 0.16.15 (15/12, auditor tổng; test: `kit/tests/test_bridge_rates.py`, `test_bridge_gate.py`)
- `dk bridge`: hệ số oversampling giảm nửa mỗi octave host rate (8x @44.1/48k, 4x @88.2/96k, 2x @176.4/192k), latency không đổi (79 mẫu). Trước: 8x ở mọi rate, 1 tầng 12AX7 stereo = 129 % một nhân ở 192k.
- `gmk_dk_runtime.h`: Newton dừng theo ước lượng sai số còn lại (`GMK_DK_STEP_TOL` 1e-7 V), dòng linh kiện lấy từ chính bước đó (không eval lại), đoán bậc 2, triode/pentode chỉ một `pow`. So nghiệm cũ ≤ −160 dB. Fuzz BJT+2 diode 48k: 37,9 → 24,4 %; 12AX7: 40,0 → 17,3 % (stereo, một nhân, Xeon 2,3 GHz).
- `os-pick`: cửa sổ Hann, bỏ 50 ms cuối. "+1,1 dB" của `xfmr_amp` ở 8x là rò phổ từ mép mảng, không phải sản phẩm (nay −22,0 dB, PASS). In sha netlist.
- Gate bridge: os-pick và audit-4b chỉ được tính khi làm trên netlist đã lock, đúng DSP source, không có verdict xấu. Trước: os-pick của mạch khác, hoặc 4b 5 kHz kết bằng `=> SỬA`, vẫn cho `check --release` PASS.
- `dk thd`, `audit-4b`: WARN khi lưới đèn bị kéo dương mà `.MODEL` không có dòng lưới (`ISG`). Card `12AX7`, `12AU7`, `6V6GT` của kit không có `ISG`.

## 0.16.9 (15/12)
- Gear mẫu TS500 không còn dòng ACCEPT chờ ký (r5 đã bị r10 thay); selftest và `test_audit_fixes.py` kiểm ACCEPT chưa ký trên bản copy có mục giả.

## 0.16.8 (15/12)
- `check`: ACCEPT chưa được người duyệt không còn in là "đã duyệt" khi dùng `--allow-accept` (in "ACCEPT CHƯA duyệt"); selftest kiểm chuỗi này.

## 0.16.5 (14/12, CPU runtime DK, cùng nghiệm)
- `kit/templates/gmk_dk_runtime.h`: BJT dùng nghịch đảo tính sẵn (`Dev::c[]`, 1 phép chia `1/qb`), lõi bão hòa dùng chuỗi Taylor cho |a|<1 (không `sinh/cosh`) và 1 `exp` cho |a|≥1, `refreshJ` dùng con trỏ + `invd`, fast path unroll khi ncore==2. Không đổi thuật toán/ngưỡng Newton. MP573 mono 96 kHz: −21…−24 % CPU; lệch so với 0.16.4 ≤ 4.4e-9 V (rms −238…−248 dB), `fails` giống bản cũ.
- Đã thử và bỏ (nghiệm sai hoặc không lợi): thoát Newton theo tốc độ hội tụ, bỏ refreshJ ở it==1, predictor bậc 2, thoát solveCores sớm (sai −28 V vs −24.29 V ở hot_glide).

## 0.16.4 (12/12, neo hardware không còn im lặng)
- `check --release`: Gate không khai `targets:` (Lớp 5 External Reality Anchor) thì in `UNANCHORED: …` thay vì im lặng. Vẫn không FAIL (khai `targets:` là tùy chọn; biến thành bắt buộc là quyết định của user). Test: `test_audit_fixes.py` F13 (TS500 hiện chưa khai `targets:` → có dòng), `test_anchor.py` (có `targets:` → không có dòng). Negative control: bỏ dòng → chỉ F13 FAIL.
- Hiện trạng (đối chiếu 12/12): TS500 tham chiếu số đo máy thật JPK + 4 builder (`bench_jpk` 23/23) nhưng chưa khai `targets:` trong Gate; MP573 và strip không có capture/số đo máy thật, chỉ schematic + manual.

## 0.16.3 (12/12, replay + sửa lỗi phát hiện khi xem lại 4b)
- Mới `gmk.py replay <evidence.txt> [--tol 0.2]`: chạy lại dòng `# cmd` (chỉ `python3 -I <kit>/gmk.py audit-4b|audit-diff|dk verify-cpp|ear`, đường dẫn thay bằng kit đang chạy; lệnh khác bị từ chối, không chạy) và so từng dòng không-`#`: cùng khung chữ (kể cả verdict), số lệch ≤ tol. Số bịa, verdict đổi, dòng mất = `DRIFT` rc 1. Evidence TS500 audit4b r5: các dòng H2–H9 khớp ≤0.1 dB, chỉ lệch dòng `Oracle config` (tool cũ chưa in `--rs 0`) → cần sinh lại evidence trước khi nối vào CI (sinh lại đổi sha ACCEPT = quyết định của người duyệt).
- `ear --thd`: hết traceback `TypeError` khi f0 của A và B nằm hai bên ranh giới fs/2 (audit-4b ở 8 kHz); test F11, F12 trong `test_audit_fixes.py`.
- Phát hiện (chưa sửa, cần quyết): 4b TS500 ở 8 kHz product lệch Oracle pha +7.07° (≈2.5 µs, tỉ lệ theo f; null sau bù −104.5 dB) nên gate pha 5° báo `SỬA`; 100 Hz gain −0.32 dB.

## 0.16.2 (12/12, Sửa theo kiểm toán đối kháng `AUDIT_REPORT.md`; test đỏ trên 0.16.1 → xanh: `kit/tests/test_audit_fixes.py`)
- `check --release`: đếm ACCEPT chờ duyệt không phân biệt hoa/thường (trước: `accept` viết thường qua mặt rc 2); không đọc `APPROVALS.tsv` trong Project (chỉ `--approvals FILE` ngoài cây Project; file trong cây bị báo FAIL).
- `check --release`: tiêu đề block cuối phải có `PASS`; chạy S0–S2 (`gmk stage`); regex verdict rộng hơn (`rc=-11`, `FAILED:`, `Segmentation fault`, `Mutation score: a / b`); trần CPU mặc định 25 % (Gate chỉ hạ được, tối đa 50 %), đọc cả dòng `x% CPU`; `negctrl*` phải chứa dòng FAIL, `audit_diff*` phải có LAYER 1A/1C + dGain.
- Header sinh bởi `dk emit` được emit lại từ netlist và so từng dòng khi `--release` (Gate `- emit: <header> --in A,B --out C,D`); sửa tay hệ số trong khối `gmk:off` + sửa stamp không còn qua.
- `dsp_src: source/*` stamp cả thư mục con; MANIFEST bắt file chưa liệt kê (vd `tools/glob.py` che stdlib); `version --write` dùng chung bộ ghi với `manifest --update`; netlist dòng thiếu giá trị = audit FAIL; `capability` quét cả ledger của Gate; `ACCEPT_SRC` trong code fence không có hiệu lực.
- Chưa sửa (ghi ở AUDIT_REPORT): evidence là chữ, không chữ ký (kit không giữ khoá); `check_sync` miễn kiểm khi có stamp DK giả, bỏ sót biến không `const`.

## 0.16.1 (10/12, Sửa thư viện BJT dùng chung từ kiểm chứng V-STRIP X r5)
- `kit/models/audio_std.lib`: thêm `BC850C` & `BC550C` (Nexperia `BC850C` Ext 42/2018 Date 2026-03-10, kiểm chứng ngspice `@2 mA, 5 V` vs datasheet Philips `BC549; BC550` p.4: `VBE=660.0 mV`, `Ic=-1.73%`, `hFE=496.8 vs 520 -4.46%`); thay `2N6488` thô (`10^7%` sai số theo `fit_curve.py`) bằng bản fit ON Semi `2N6487/D` Fig.7/8/10, khai báo `> max 10%` và giữ `UNVERIFIED` (trên 12 điểm trích từ vector PDF: `Ic max=71.56%, median=20.24%` do 1 px Fig.10 ≈ 19 mV ≈ 2× `Ic`, `hFE max=10.82%, median=3.96%`).
- `kit/models/curves/`: thêm `BC550C_vbe_hfe.csv` (`method=table`) và `2N6488_vbe_hfe.csv` (`method=vector`, sinh bởi `evidence/extract_2n6488_vector.py`) để `gmk curve-check` kiểm tự động.
- `kit/tools/sources/manifest.tsv`: thêm `ds_nexperia_bc850c`, `ds_philips_bc550` cho 2 model BJT mới trong `audio_std.lib`.
- `kit/tests/test_bjt_models.py`: kiểm chứng hồi quy curve + provenance của `BC850C`/`BC550C`/`2N6488`, nối vào `selftest_standalone()`; `kit/tools/gmk/selftest.py` cập nhật fixture `audit4b.log` trong test `C4` thêm dòng số đo `Null`/`Gain` theo yêu cầu 0.16.x. (Các ghi chú riêng theo mạch Neve/Carnhill giữ ở Project `mp573_gate/`, không nhồi vào kit dùng chung.)

## 0.15.3 (10/12, Vá bug kit tái hiện khi làm V-STRIP X, nguồn: vstripx/work/CASE_STUDY.md)
Mỗi mục: test đỏ trên 0.15.2 → sửa → xanh (`kit/tests/test_v0153.py`, nối vào selftest). Thứ tự = mức ảnh hưởng tới độ đúng.
- `ear --thd` (**sai số đo**): `harmonics()` không fit bậc h·f0 ≥ fs/2 (H7/H9 của 15 kHz @48k cùng gập về 9 kHz → ma trận suy biến, ra −22…−37 dBc rác, `audit-4b` SỬA giả ở mọi bài 15 kHz). Thêm dòng `Spur không hài (alias)` (Blackman-Harris 4 term, che DC + bậc trong băng): BỎ QUA < −80 dBc (THEORY) hoặc B−A < 1 dB, SỬA khi B−A > 6 dB. F1a–d.
- Oracle ≠ mạch sản phẩm (**kết quả sai**): `spice thd/ac/op` có `--rs`; `dk verify-cpp --oracle-spice` truyền `--load/--rs` (trước: bỏ qua, so hai mạch khác nhau); `dk --load A=R` một đầu nối vào net đầu tiên của `--gnd` (trước: cứng `GND`, tải treo khi gnd là `0V`); `dk emit` ghi `// gmk dk circuit | rs | load | gnd`; `audit-4b --dsp` FAIL khi `--rs/--load` khác header; dòng `Oracle config` in `--rs`; `-h` liệt kê `--load/--rs`. Thread V-STRIP X xác nhận: MP573 50 Hz +20 dBu gain B/A −0,251 → −0,000 dB khi truyền rs 150 + 24k. F2a–d.
- Sổ ở `docs/` hoặc tên `DECISIONS_X.md` (**gate sai**): `find_ledger` tìm thêm `root/docs/DECISIONS*.md`; `sources` (ACCEPT_SRC, plan, grep) đọc sổ của Gate thay vì cứng `root/DECISIONS.md`; `check` truyền sổ cho `sources audit`; `study digest --decisions`, `CASE_STUDY.md` ở `docs/`. Trước: evidence ghi `# dsp stamp: none (FAIL no DECISIONS*.md)` rồi gate coi chính dòng đó là FAIL. F3a–c.
- `gmk_dk_runtime.h` (**CPU**): fast path tuyến tính quanh điểm DC port từ MP573DK, opt-in `GMK_DK_FASTPATH 1` (mặc định 0 = 0.15.2 bit-identical), `GMK_DK_NEWTON_TOL` (mặc định 1e-10). Chỉ bật cho mạch toàn BJT: thread X phát hiện bản port tuyến tính hoá lõi biến áp, mất H2 LF (−55,6 → −170 dBc @20 Hz +4 dBu). BJT CE −40 dBu: Newton 19200 → 0 lần lặp, null −94,8 dB. Bản core-exact (X r3b) chưa port. `dk emit` gặp runtime sửa tay: WARN + giữ `.bak-<sha8>` thay vì ghi đè im lặng. F4a–d, `evidence/fastpath_mp573_2026-12-10.txt`.
- `lock` cập nhật dòng Gate `- netlist:` sang file mới; `check` khi Gate trỏ netlist cũ đã lock báo đúng nguyên nhân (trước: "changed after lock"). `.include "<path>"` có ngoặc kép (path có dấu cách làm ngspice FAIL). F5a–c.
- `doctor`: tìm `cl.exe` + cmake của Visual Studio dưới Program Files (không cần PATH/vswhere), cây JUCE (`JUCE_DIR`, `C:\JUCE`, `~/JUCE`, `<root>/../JUCE`, `/opt/JUCE`), ghi chú ngspice GUI vs `ngspice_con` trên Windows. F6a.
- Hook Claude Code: thêm `hooks/hooks.json` (matcher `Write|Edit|MultiEdit|Bash|PowerShell`, đường dẫn `${CLAUDE_PLUGIN_ROOT}`); `gmk_hooks.py` đọc payload `tool_name/tool_input`, trả `hookSpecificOutput` (deny / SessionStart additionalContext). `hooks.json` gốc (Antigravity) giữ nguyên. F6b–d.
- Không làm (cần Thang duyệt vì là tính năng): lệnh migrate project 0.8–0.10 → 0.15; mặc định `audit-4b` tự thêm 20–50 Hz khi có lõi (mới ghi vào `-h`); template strip nhiều donor; lint "hai lời gọi có state trong một biểu thức".

## 0.15.2 (10/12, Vá P0/P1 kiểm toán beta 0.15.1)
- `gate.py` + `anchor.py` (**P0**, PASS giả): `check --release` khoá `targets:` theo đường dẫn tương đối với root thay vì basename; `anchor` ghi `targets <relpath>` vào header. Trước đó hai Gate targets cùng tên `targets.tsv` ở hai thư mục được một bằng chứng anchor phủ cả hai.
- `core.gate_cfg` (**P0**, PASS giả): khoá Gate lặp (hai dòng `- targets:`) nối thêm vào danh sách; trước đó chỉ giữ dòng cuối, các dòng trên bị bỏ im lặng.
- `stage.py` `_holes()` (P1): không coi autolink `<https://…>` và so sánh dính chữ (`THD<0.1% … Zin>10k`) là ô chưa điền; placeholder template vẫn bị bắt.
- `admin.py` `doctor` (P1): báo `numpy=`/`scipy=` của đúng Python chạy gmk (`-I`), kèm lệnh `"<python>" -m pip install …`.
- Nhỏ: `make_slim.py` loại `telemetry.jsonl`; `PostToolUse` resolve `Path` tương đối theo `payload.cwd`; `anchor` ghi dòng `# cmd:`.
- Test: `test_anchor.py` +5 (va chạm basename, dòng `targets:` lặp, positive control, relpath header, `# cmd`), `test_stage_hooks.py` +3, `test_study_telemetry.py` +1; mỗi kiểm mới đã thử hoàn tác bản vá → test đỏ.

## 0.15.1 (10/12, Vá blocker kiểm toán đối kháng trước beta)
- `gate.py`: chặn giả mạo tên file `targets` trong `evidence/anchor*.txt` khi kiểm `--release` (`mt_.group(1) not in tgt_map` + kiểm phủ đủ `targets:`); chuẩn hoá `sources/manifest.tsv` relpath theo `/` trên Windows; thêm `encoding='utf-8'`, `timeout=120` và sửa ưu tiên toán tử fallback `rc` cho `s1_check.py`.
- `stage.py`: sửa va chạm prefix `_section_prefix(text, 'Gap')` với `## Gap map`; sửa `_holes()` tránh bắt nhầm `< -60 dB ... > +20 dBu` xuyên dòng; thêm `timeout=60`.
- `anchor.py` & `kit/templates/targets.tsv`: sửa ví dụ `gr_db` sang `-4.2` và từ chối `gr_db > 0`; báo lỗi khi `tp_v` tra node không tồn tại (`S['m']['nodes']`) thay vì trả `0.0`; validate sớm `tol`, `in_dbu` cho `tau_atk_ms`/`tau_rel_ms`, và tham số `cond`.
- `gmk_hooks.py` & `hooks.json` & `SKILL.md`: sửa 3 lỗ hổng `PreToolUse` (đường dẫn tương đối theo `payload['cwd']`, `cd`/chuỗi nhiều lệnh `gmk.py`, không phân biệt hoa/thường trên Windows), loại `/fixtures/` khỏi `PostToolUse`, sửa crash `SessionStart` khi `cwd=kit/`, hỗ trợ `python || python3` trong `hooks.json` và ghi rõ lệnh Windows/Unix trong `SKILL.md`.
- `study.py`, `admin.py`, `S0_init.md`: kiểm `--root` tồn tại, đếm `corrupt_events` trong `telemetry.jsonl`, sửa `--stage "Tổng kết"`; `doctor` in tóm tắt toolchain ra màn hình; `S0_init.md` thêm `CASE_STUDY.md` và ví dụ Sound Brief 5 dòng.
- `selftest.py` & `kit/tests/`: thêm `encoding='utf-8'` cho các `subprocess.run` trong `selftest.py`, sửa lỗi CRLF `s8()` trong `test_release_verdict.py`, bổ sung regression & negative controls vào `test_stage_hooks.py`, `test_anchor.py`, `test_study_telemetry.py`.

## 0.15.0 (10/12, Lớp 5 External Reality Anchor: `gmk.py anchor`)
- `kit/tools/gmk/anchor.py` + `kit/templates/targets.tsv`: kiểm chứng toàn mạch (`ac` `fr_db` hỗ trợ `ref_node=`, `dk op` `tp_v`, `dk thd` `thd_pct`/`thd_max_pct`/`out_dbu`, `dk gr` `gr_db`/`tau_atk_ms`/`tau_rel_ms`) với nguồn bench công khai (`src_id` tra `sources/manifest.tsv`, `grade`, `cond` tường minh).
- Bắt buộc phân tách `role=fit` và `role=holdout` (0 dòng `holdout` → FAIL), in riêng 2 bảng **FIT** / **HOLDOUT**, ghi `# netlist sha256`, `# targets sha256`, `# dsp sha256`.
- Gate tùy chọn: khi `## Gate` khai `- targets: targets.tsv`, `check` kiểm format + provenance + `holdout >= 1`, và `check --release` đòi `evidence/anchor*.txt` `=> PASS` khớp sha `netlist` + `targets` + `dsp_src`.
- Test `kit/tests/test_anchor.py` (12 kiểm: diode clipper, compressor `gr_db`, overfit bị bắt ở holdout, 0 holdout FAIL, unknown `src_id` FAIL, stale `targets.tsv` FAIL); kiểm chứng thêm trên netlist thật `VDLTS500_0_1_6` vs số JPK (`J1/J2/J5` khớp ≤ 0,22 dB).

## 0.14.3 (10/12, Beta Case Study template + `PostToolUse` telemetry + `gmk.py study`)
- `kit/templates/CASE_STUDY.md`: template case study gọn (không chép lại `DECISIONS.md`), mổ sẻ tư duy + bất ngờ + suýt sót/ma sát theo từng stage `S0–S5` + tổng kết beta 3 câu; `gmk.py init` tạo sẵn đi kèm (hỗ trợ `--no-study`, không cưỡng chế gate).
- `kit/tools/gmk_hooks.py` + `hooks.json`: thêm `PostToolUse` (`run_command|write_file|edit_file`) tự ghi hộp đen `<proj>/evidence/telemetry.jsonl` im lặng (0 token thừa).
- `kit/tools/gmk/study.py`: `gmk.py study check [--stage S0..S5]` và `gmk.py study digest [--json]` gom `telemetry.jsonl` + `CASE_STUDY.md` + `DECISIONS.md` + `probe_*.txt` thành báo cáo 1 trang (tỷ lệ lỗi theo stage, retry loop, lỗi hay gặp, ghi chú ma sát).
- Test mới: `kit/tests/test_study_telemetry.py` (nối vào `selftest_standalone()`).

## 0.14.2 (10/12, `gmk.py stage` S0–S2 + Antigravity hooks `SessionStart`/`PreToolUse`)
- `kit/tools/gmk/stage.py`: `gmk.py stage [check S0|S1|S2 | next] [--root P] [--decisions F] [--json]` đánh giá và gate 3 giai đoạn HW (`S0` Đích/Bản đồ linh hồn/manifest/search_log/lib; `S1` golden netlist đã lock/audit/Gap map/Gap/bom_args/wire_args/VERIFIED curve-check; `S2` block mod trong `## Block`/file bằng chứng/verdict `ear`).
- `kit/tools/gmk_hooks.py` + `hooks.json`: `SessionStart` tiêm tóm tắt stage/netlist khi mở workspace có `DECISIONS*.md` (trả `{}` ngoài GMK); `PreToolUse` (`write_file|edit_file|run_command`) chặn sửa tay `kit/MANIFEST`, chép `AGENTS.md` vào Project, viết code DSP hoặc chạy `dk emit|bridge|verify-cpp`/`audit-4b` trước khi lock S1, và chép tay `# dsp sha256` vào file bằng chứng. Đã probe thực tế trên Antigravity (subagent `Hook Probe`: ghi nhận cả `SessionStart` và `PreToolUse`).
- UTF-8 Windows: `gmk.py` reconfigure `stdout`/`stderr` sang UTF-8; `selftest_standalone()` chạy test con với `-X utf8` và `encoding='utf-8'`.
- Test mới: `kit/tests/test_stage_hooks.py` (17 kiểm, nối vào `selftest_standalone()`).

## 0.14.1 (09/12, vá lỗ hổng niềm tin M3/VERIFIED/S1 + ma sát)
- Việc 1: Gate `dsp_src:`; `audit-4b`, `dk verify-cpp` ghi `# dsp sha256 <file>=<8hex>`; `dsp-stamp` cho evidence chạy tay (cpu*); `check --release` FAIL STALE khi lệch/thiếu/đổi tập file. Test `tests/test_dsp_stamp.py` (X0, X1, X1b-f).
- Việc 2: `curve-check` PASS ghi `evidence/curve_<MODEL>.txt` (sha card + sha CSV + `method`); `check` FAIL nếu model VERIFIED (loại D/NPN/PNP/NJF/PJF/TRIODE, dùng trên board Gate) thiếu/lệch evidence, hoặc CSV không có `# ... method=table`. Test X2, X2b-e.
- Việc 3: Gate `bom_args:` / `wire_args:` → `check` chạy lại `bom-diff` / `wire-diff` với đúng cờ. Test X3. (Tùy chọn: không khai thì không kiểm.)
- Việc 4: `audit-4b --band 20000` mặc định (+ `--json`; THD/alias không lọc); `check --json`; `templates/search_log.tsv`; compiler/diagnostics không dùng /tmp noexec; `fit_curve.py` sys.path; S4 pluginval 10.
- Sau rà lỗi: stamp so mọi dòng `# dsp sha256` (ghép nhiều lần chạy → MIXED = STALE), `dsp_src:` đệ quy (`**`); 19 CSV kit gắn `# method=plot` (đọc từ hình datasheet); 11 model kit D/BJT/JFET/triode hạ VERIFIED → UNVERIFIED (luật: plot không cho VERIFIED; DX/JX của OPA2134 giữ).
- Spec gốc `tests/spec/test_trust_attacks.py` (sha 3881df29) giữ nguyên; baseline của nó không có `dsp_src:`/stamp nên không thể xanh cùng việc 1.

## 0.14.0 (09/12, Bước 2: làm gọn, không đổi hành vi gate)
- `gmk.py` 5 014 → 79 dòng; module `kit/tools/gmk/` (core, ac, ear, spice, dkcmd, sources, gate, audit, admin, selftest). Lệnh hiếm sang `kit/tools/extra/` (`s1_check.py`, `audit_mutate.py`, `import_cir.py`); tên cũ in `moved:` rồi exit 2.
- `selftest --fast` (142 PASS, ~26 s) và đầy đủ (224 PASS, ~4,5 phút); nối đủ 10 file `kit/tests/test_*.py`, ca FAIL nếu có file test mới chưa nối.
- Đường đọc staff `SKILL.md` + `kit/AGENTS.md` + `kit/stages/*.md`: 4 833 → 3 478 chữ. `kit/SOUL.md` gộp §1/§3 vào AGENTS (bản đồ linh hồn, chuỗi tìm mạch, tường chặn) rồi xoá; §2, §4, §6, §7 chỉ còn ở `docs/archive/SOUL_0.13.8.md`. Phần bảo trì nội bộ và "Giữ kit gọn" ra khỏi AGENTS (bản cũ: `docs/archive/AGENTS_0.13.8.md`). Lệnh `python3 -I <kit>/tools/gmk.py` viết tắt `gmk.py` trong stage.
- AGENTS: trần oversampling `~192 kHz` mặc định, `~384 kHz` khi clip nối tiếp + aliasing 5k/15k; Bất biến #5 trỏ `extra/audit_mutate.py`. S1 thêm dòng `D2 <MODEL> UNVERIFIED: dưới ngưỡng (<lệnh>, <số>)`; S5 bước 1 bỏ câu lỗi thời.
- `make_slim.py` bỏ `docs/HANDOFF.md`. DECISIONS/HANDOFF của TS500: bỏ đường dẫn trỏ file đo không còn ship. Danh sách `dk` hỗ trợ chuyển từ AGENTS sang `kit/README.md`.

## 0.13.8 (08/12, đóng băng)
- Gỡ `capture_sig` HMAC của 0.13.7: khóa nằm trong mã nguồn nên agent tự ký được (không chặn gì), và làm `check --release` TS500 FAIL vì log S013 cũ không có chữ ký. Giữ `body_sha` + câu trích nguyên văn. Giới hạn đã biết: header `tool=kit-fetch` viết tay với body_sha đúng vẫn qua; chỉ người duyệt bắt được.
- `test_release_attacks.py` A11 đổi thành "sửa body sau khi capture" (body_sha); đã kiểm đột biến: tắt kiểm body_sha → A11 báo PASS → test FAIL.
- Dòng kết luận `check` ghi số ACCEPT: `=> PASS (1 ACCEPT chờ người duyệt)`.
- `selftest` chạy `check --root VDLTS500_0_1_6 --release` (thiếu project = FAIL, không bỏ qua).
- `VDLTS500_0_1_6`: xóa `tools/check_sync.py` cũ (v0.3.6) và `AGENTS.md` sao chép cũ; `tests/CHECK_SYNC.txt` chạy lại bằng kit (PASS 58, netlist r3 278d31f2); sửa đường dẫn chết trong START_HERE/DECISIONS/README; chép `evidence/pluginval_ts500_2026-12-07.txt`, `evidence/probe_2026-12-07.txt` vào project.

## 0.13.7 (07/12, adversarial gate & test matrix)
- `check --release` bắt buộc `FAIL` khi Gate thiếu `lib:`.
- `check` in toàn bộ các dòng `ACCEPT` / `ACCEPT_SRC` (ngoài code fence) lên đầu output ngay dưới `DECISIONS`.
- `check_sync.py`: hằng trùng tên linh kiện netlist hoặc khóa `sync_map` đặt trong vùng `gmk:off` vẫn bị kiểm tra trị số và `FAIL` nếu sai.
- [gỡ ở 0.13.8] `sources`: `kit-fetch` gắn `capture_sig` HMAC-SHA256; `sources audit` từ chối header `tool=kit-fetch` tự viết tay thiếu `capture_sig` hợp lệ.
- Thêm `kit/tests/test_release_attacks.py` (ma trận 16 đòn tấn công đối kháng) chạy tự động trong `selftest`.

## 0.13.6 (07/12, audit hardening)
- C1–C4: `ACCEPT` bắt buộc `sha256=<hash>` trong khối cuối (bỏ code fence); `--release` kiểm whitelist nội dung bằng chứng (`verify_cpp`, `audit4b`, `cpu`, `pluginval`) + sha256 khớp netlist mới nhất (H1); siết `release_verdict_bad` bắt `compile : FAIL`, `NOT RUN`, `:\s*FAIL`, `Mutation score` lệch; `check_sync.py` lọc bỏ comment và string literal trước khi tìm `net::`.
- H2–H9 & bảo mật GĐ3: `--release` chặn khối cuối còn `GAP`/`chờ ABX` không `ACCEPT` và bắt model `UNVERIFIED` trên Gate `board` phải có dòng xác minh trong `DECISIONS.md`; `audit-4b` và `dk fit` FAIL khi Oracle không hội tụ; `dk.py dc()` AND toàn bộ 20 bước ramp (`all_ok &= ok`, khớp C++); `audit-mutate` chạy clean baseline + khớp `FAIL SHADOW`; thay `tempfile.mktemp` bằng `NamedTemporaryFile` + gắn `timeout` cho `pdftotext` và binary chạy thử; xóa `continuity/` đóng băng; sửa `BOM_ts500_r2.csv` thật cho `VDLTS500_0_1_6`.

## 0.13.5 + L43 (07/12, chưa phát hành)
- L50 `sources fetch|attach` + audit theo công cụ: kit tự tải trang (direct → UA trình duyệt → Wayback), tự quyết FOUND/NOT_FOUND, FOUND cần câu trích nguyên văn trong trang, 403/wall → BLOCKED rồi `attach` từ browser (text + ảnh thật); `sources audit` từ chối `tool=WebFetch|WebSearch|manual` (escape `ACCEPT_SRC S0nn: lý do` trong DECISIONS.md), kiểm body_sha, trang có ảnh nội dung ở class forum/build/bench cần `attach --shot`. Test `kit/tests/test_sources_fetch.py` (21 kiểm, sập trên gmk.py cũ).
- L45 `check --release` chặn evidence audit4b*/verify_cpp* có verdict SỬA/FAIL trừ khi DECISIONS.md có `ACCEPT <file>: <lý do>`; `selftest` FAIL (không còn bỏ qua) khi thiếu file test (#102); dựng lại test_reg_adj (L28), test_audit_indeterminate (L29), test_opamp_slew (L33), test_sources_plan (K-A.9), thêm test_release_verdict (L45).
- L43 zener breakdown chỉ chiều ngược: `dk.py` Devices.eval, `gmk_dk_runtime.h` (`vv[k] < 0`), deck ngspice (nguồn B `max(V,0)` thay diode D_R; RS nối tiếp). Z2V4 @+0,2 V: 6,01e-7 A → <1e-9 A. Test `test_zener_forward_leak.py` (FAIL cũ / PASS mới), `test_zener_knee.py` cập nhật. audit-4b TS500: −20/−10 dBu BỎ QUA; 0 dBu còn H4 SỬA (chưa chứng minh). models.lib giữ nguyên.

## 0.13.5 — audit đóng băng (mỗi lỗi tái hiện bằng máy trên 0.13.4, có test trong `selftest_v135`)
- B1 `audit-4b` cho PASS sản phẩm lệch gain (+6 dB, −20 dB): `ear --align` bù gain không chấm. Thêm `ear --abs-gain` (ngưỡng tai gain 0.1/0.5 dB), `audit-4b` dùng nó.
- B2 `dk bridge` + mạch có bias: `dsp/run.py check` FAIL vì silence đòi bit-exact 0, DK dư ~3e-10 V (−190 dBFS). `core_check.cpp` dưới `GMK_DK_BRIDGE` nhận |x| ≤ 1e-6 (−120 dBFS); DC thật ở `--out` vẫn FAIL.
- B3 `check` không bắt `_dk.h` cũ khi `.model`/`sync_map` đổi: header ghi `// gmk dk inputs` (sha256 models + map, đường dẫn tương đối header), `check_sync` kiểm; header cũ không có dòng này = STALE.
- B4 `dk verify-cpp --outdir` tương đối (đúng lệnh S3) crash: `outdir` → abspath.
- B5 `--oracle-spice` luôn crash (IndexError) và lệch bậc hài một bậc; không ảnh hưởng PASS/FAIL. Sửa chỉ số, cùng cửa sổ chu kỳ 11–15 với `spice thd`, thành gate: gain ≤ 0.05 dB, mỗi H2..H7 ≤ 0.2 dB hoặc phần dư ≤ −70 dBc. Negative control: `IRB/RBM` (dk bỏ) → FAIL.
- B6 Project vừa `init` → `check` 7 dòng `FAIL map` giả (chú thích trong dòng `map:`). Template tách chú thích; parser bỏ ` (…)` cuối dòng Gate.
- B7 `grDb()` của bridge = insertion loss (chia áp 10k/10k báo 6.02 dB mọi mức). Nay = gain tín hiệu nhỏ @1 kHz tuyến tính hoá tại điểm làm việc (`Model::gainAt`, khớp `dk thd` −40 dBu 0.01 dB) − RMS ra/vào; test tautology `grDb>=0` thay bằng tone nhỏ → |GR| ≤ 0.1 dB.
- B8 `dk emit`/`bridge`/`verify-cpp` chạy mọi pot ở 0.5, bỏ vị trí `--set`/`--config` (verify-cpp `P1=0.1` null +12 dB FAIL; bridge −6.04 thay vì −20.01 dB). `Config.pot0` mang vị trí cấu hình; `prepare(.., nullptr)` và bridge dùng nó.
- B9 `resetToDC()` sau `setPots` trả về điểm làm việc DC của vị trí pot cũ: pot bias (CE, P1 0.5→0.2) bụp 1.46 V mỗi lần reset. `setPots` đánh dấu, `resetToDC` giải lại `dc()` (không cấp phát); bridge `reset()` cập nhật tham chiếu GR.
- B10 `audit-4b` trên sản phẩm thật (lần đầu có): (a) S4 không có công cụ render sản phẩm → `--dsp <dsp>` render qua `Engine` của VDL base (`diagnostics.Probe`: `Params.h`, oversampling, Block), bù đúng `latencySamples`; (b) `--align` trên sin nhầm trễ ±T/2 (null +6 dB) → `ear --lag N`; (c) Oracle 4a chạy ở fs không oversample, tự alias → Oracle 8x + `resample_poly` (8x vs 16x ≤ −99 dB); (d) dòng FR từ sin lấy tỉ số harmonic nhỏ làm FR (2.2 dB giả) → `ear --no-fr`, harmonic chấm bằng `--thd`. Tầng CE bridge: null −118/−75/−64 dB @ −20/0/+10 dBu PASS; Output +1 dB và Drive +6/Output −6 FAIL.
- S5 `check --release` đòi file bằng chứng bước 3 (verify_cpp*, audit4b*, cpu*, pluginval* nếu có .vst3) được block cuối trích, không rỗng. Selftest S5 FAIL trên code cũ (rc 0 → FAIL).
- K6 `spice thd`/`gr`: ngspice abort ("Timestep too small") vẫn ghi dữ liệu dở → kit in số rác rc 0 (zener Z2V4, −10 dBu, ppc 2048: gain −85 dB). Nay `ng_tran` FAIL khi log abort hoặc dữ liệu dừng trước t_tot. Selftest K6 + NBV (zener clamp dk vs spice ≤0.05 dB ở 0/+10 dBu).
- Dọn: Gate template điền sẵn `map/lib/sources`, `dsp:` → `dsp/source/` (bỏ `Source/` song song); `init` chép `audio_std.lib` → `spice/models.lib`, `check` tra `src=` ở sổ Project rồi sổ kit; ví dụ `sync_map.tsv` đã comment (dòng `VP … 24` cũ bơm rail giả); `check --release` thêm cấm PLACEHOLDER, thiếu `dsp:`, ô `<…>` block cuối; MANIFEST phủ `models/` + `templates/`; `CHECK_RESULTS.json` thứ tự cố định; 3 số curve-check cũ trong `audio_std.lib` (2N4403, 2N5460, 2N5462) đo lại ngspice-42; selftest chạy curve-check `--max-err 10` trên mọi CSV kit (trừ nhãn khai `> max 10%`); S3 viết lại theo luồng thật; `kit/README.md` đủ lệnh.

## 0.13.4
- Đổi dạng model `OPTO` (`VTL5C3`): thêm `R_MIN=381.56`, `R_ON=618.54`, `GAMMA=1.1922` (khớp `0.00%` tại `dark=10M, 1mA=10k, 10mA=1k, 40mA=500`) trên `dk.py`, `gmk_dk_runtime.h`, `spice_deck`, `dk_emit`.
- `fit_curve.py`: thêm kiểm `hFE` khi CSV BJT có cột `ib_a`, thêm `ISE`/`NE` và cận dưới vật lý (`RB>=0.05`, `RE>=0.005`, `NF>=0.98`, `IKF<=20`) vào `fit_bjt`.
- Số hoá vector lại `2N4401` (`Ic<=6.03%, hFE<=3.50%`), `2N4403` (`Ic<=4.64%, hFE<=4.14%`), áp `BC547B` phương án C (`UNVERIFIED`), refit `BC556B`, `2N3906`, `2N3055`, `2N5087` (`RB` vật lý), `2N5089`, `2N5461` (`<=4.10%`); đồng bộ `manifest.tsv` (`42/42` model sạch lỗi provenance).
- `gmk.py` & `VDL_COMP_DSP_Base_1_0_4`: hỗ trợ subckt 5 chân cho `OPAMP1`, `selftest_v133` chạy trong `cwd` (tránh `/tmp` `noexec`), `--oracle-wav` kiểm `rw == fs_eff` và chấm `null <= -60 dB`, thêm `Block::reset()`/`Runtime::reset()`/`CompModel::reset()` và cập nhật `FILES_SHA256.json`.

## 0.13.3
- Hạ tag VERIFIED -> UNVERIFIED cho model có curve-check max > 10% (và 1N914 cùng card 1N4148). Trị số .model không đổi.
- Sửa lỗi audit (đã tái hiện): subckt op-amp đơn trên package kép; resetToDC OPTO/CORE; DC OPTO tự nhất quán; zero pivot; dk emit POT preset; BUSSED_RN trong spice; --oracle-wav; audit-diff bỏ sót node / PASS giả; fit_curve jfet --pol P và PASS giả; check_sync STALE; bom-diff không cột board; 12AU7 KG1; src 2N5462; comment số đo cũ trong audio_std.lib.

## 0.13.2 (chỉ tài liệu + đóng gói; `kit/tools/*.py` không đổi)
- Một cửa vào: `SKILL.md` (+ `plugin.json`). Bỏ `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` trùng ở gốc; `fixtures/README.txt` → `README.md`.
- `kit/AGENTS.md` viết lại (khôi phục persona HW/DSP, câu "móc mạch", bảng tai đủ cột Sửa, 4b ba bậc, quy tắc thiết kế/SPICE; giữ 4 lớp Oracle và ANTI_SYCOPHANCY của 0.13). Sửa: `audit-4b` mặc định `--null -60` (ngưỡng tai), không phải −120.
- Stages S0, S3, S4, S5, S1: sửa cú pháp `sources init/add/check` (sai ở S0/S5), bỏ luật ">= 6 cột Dây chuyền" (code không kiểm), thêm `audit-diff`, `audit-mutate`, `dk bridge`, `curve-check`, `audit-4b`, baseline CPU. `kit/README.md` bỏ câu rác và luật không còn.
- Skills dùng `<kit>` thay `${CLAUDE_PLUGIN_ROOT}` (chạy được cả khi upload làm skill trong chat). `docs/HANDOFF.md` viết lại: định nghĩa "xong" D1–D4, việc chưa xong gom lại, danh sách gác lại.
- Bảng sự cố → quy tắc (từ AGENTS v0.12.1) chuyển xuống phụ lục cuối file này.

## 1. Mục tiêu & Nguyên tắc bất biến

**Mục tiêu:** Hệ thống white-box modeling chuẩn công nghiệp để biến schematic của *bất kỳ* analog gear nào thành C++ DSP nghe giống hardware nhất có thể — không có chỗ cho AI bịa số, search qua loa, hay mất hàng giờ chỉnh sự khác biệt 0.05 dB không nghe ra.

**Nguyên tắc cốt lõi:**
1. **Một nguồn sự thật:** `netlist/<máy>.net` cho topology và trị số. Lớp mạch DSP chỉ sinh từ netlist (`gen_consts.py`, `gmk.py dk`).
2. **Mọi con số có nguồn:** Không nguồn = gap. Không tự điền `.model` hay trị số từ trí nhớ.
3. **Đáng mới làm, nghe ra mới làm:** Triage bằng `ac --sens` / `spice thd` + `ear` trước khi săn datasheet hay tối ưu CPU (`S4b`).
4. **Luật làm việc của agent:**
   - Minimal work: **KHÔNG đọc lại toàn bộ kit từng dòng** (chỉ mở đúng file/hàm cần sửa); **KHÔNG chạy full `selftest` đầu phiên** (chỉ chạy test riêng của WP đang làm, chạy full `selftest` 1 lần lúc chốt gói nếu cần).
   - Bị hỏi *"chắc chưa?"*: chạy lại lệnh kiểm chứng liên quan; chỉ đổi đáp án khi output lệnh, KCL/KVL hoặc nguồn đã mở chứng minh sai.
   - **Làm từng WP một:** xong 1 WP → self-verify → cập nhật `docs/HANDOFF.md` → `version --write` → đóng gói zip mới để người dùng chuyển chat.
   - Giao tiếp: tiếng Việt ngắn gọn, kết luận trước. Code & comment: 100% tiếng Anh.

---

## 2. Môi trường & Workflow (Gemini Desktop App Windows)

- **Nền tảng:** Gemini app for Windows (không có Connected Folders local; sandbox `bash` chạy trên cloud Linux VM).
- **Mạng trong sandbox:**
  - `github.com` và `raw.githubusercontent.com`: **mở (`200 OK`)** → dùng `curl` / `git` kéo thẳng tài nguyên mở.
  - `ti.com`, `vishay.com`, `mouser.com`, `alldatasheet.com`, `archive.org`: **bị chặn `curl` (`000`)** → dùng `google:search` trước; nếu thiếu bảng số/đồ thị thì dùng `web_browser_agent` (đã bật `Always allow`) mở tab đọc trực tiếp hoặc lấy link PDF cho người dùng tải về kéo thả vào chat để `gmk.py sources add` hash `VERIFIED`.
  - `ngspice`: mỗi phiên mới cần cài lại nếu chạy `spice`/`dk`: `apt-get update && apt-get install -y ngspice`.

---

## 3. Hiện trạng đã xong (`v0.13.0` — KHÔNG làm lại)

- **Hoàn thiện `v0.13.0`:** Thêm `PENTODE` (`6V6GT`, kind 9) & `CORE HYST` (`*_HYST`, hysteresis 1-pole), rút gọn `kit/AGENTS.md` (~50 dòng thực chất), thêm `selftest_v120()` kiểm toàn bộ tính năng mới + đồng bộ phiên bản tự động.

- **Đòn bẩy Pro-Audio & Bridge (`v0.12.0`):**
  - Thêm `VCA` (`THAT2181`, `6.1 mV/dB`), `OTA` (`LM13700`, `tanh` + `IABC`), `DG412` (`R_ON=25 Ω` theo bitmask `--set U6=1010`) vào `dk.py`, `gmk_dk_runtime.h`, `gmk.py` (`audit-diff` khớp `ngspice` `0.0000 mV` / `0.00–0.01 dBc`, C++ `-Werror` null `-314.32 dB` & `-320.80 dB`).
  - Thêm `THAT2181` & `LM13700` `VERIFIED` vào `kit/models/audio_std.lib` (`34` model) + `sources/manifest.tsv`.
  - Thêm `gmk.py dk bridge` xuất `<ns>_dk.h` + `CompModel.h` vào `VDL_COMP_DSP_Base_1_0_4/source/` (đã kiểm `core_check.cpp`: `new/reset/malloc/RT 5 rates PASS`).

- **Tổng kiểm toán & nâng cấp `v0.11.0`:**
  - Vá toàn bộ bug vòng 1 trong `dk.py`, `gmk_dk_runtime.h` (thêm Zener `BV`/`IBV` + kẹp `pnjlim`, `nv==0`, `LinAlgError`, `_spice_num`, `element_nodes`), `gmk.py` (`spice --in/--out` ground alias, `dk_emit` tên pot như `GAIN` & `RHEOSTAT` `@`, `BUSSED_RN`, `wire-diff` comment `#`/`.`, `bom-diff` `qty` float & `2x`, `--close` pin/SI, `op-compare` node `-`), `check_sync.py` (`OHM`, `10'000`, east-const, `uint32_t`, `/* */` trước marker), `audit_netlist.py` (board prefix `-`).
  - Thêm 4 lớp đối chiếu Oracle độc lập & tự động hóa: `gmk.py init [--comp-base]` (tích hợp `VDL_COMP_DSP_Base_1_0_4` + `gmk_dk_runtime.h`), `gmk.py audit-diff` (`dk` vs `ngspice` OP/FR/THD), `gmk.py audit-mutate` (20 ca Mutation Testing), `gmk.py curve-check` & `fit_curve.py` (`diode`, `zener`, `bjt`, `jfet`, `triode`, `--verify-spice`), `dk verify-cpp --oracle-spice / --oracle-wav`.
  - Bỏ kiểm đếm dấu `;` hình thức trong `gmk.py check`; bổ sung `12AX7` (0.00% err vs RCA RC-19) và `VTL5C3` (PerkinElmer p.1) vào `kit/models/audio_std.lib` + `kit/tools/sources/manifest.tsv`.
- **Nền tảng & Sửa lỗi (`v0.10.2`):** Sửa `selftest` đếm `NOT RUN` (exit 1 nếu thiếu tool), `fixtures()` + `check_sync.si` đọc số mũ (`2e0`), `dk.parse_models` chuẩn SPICE (`1M=1e-3`, `1meg=1e6`, `4p=4e-12`), sửa thứ tự "Sửa tool" (`VERSION` + `AGENTS.md` → `selftest` → `version --write`), dọn `/tmp`, kiểm tham số (`--outdir`, `next(..., None)`, `--param *_SAT`, `ac/dk --f x:y:1`), thay `eval()` trong `check_sync.py` bằng parser số học an toàn, dọn biến thừa ở `gmk_dk_runtime.h` & `tools/*.py`, thêm `selftest_v102`.
- **WP1 — Sổ nguồn & Thư viện `.lib` (`v0.10.3` → `v0.10.4`):**
  - `kit/templates/sources_manifest.tsv` + `gmk.py sources init|add|check` + `- sources:` trong `kit/templates/DECISIONS.md`.
  - `gmk.py check` kiểm chứng manifest (file tồn tại, SHA256 khớp), `src=<id>` trong `lib:` (`VERIFIED` bắt buộc `kind=file` + có `page`, `url` tối đa `UNVERIFIED`), và bảng `## Gap` mở phải có `>= 6` mục ở cột `Dây chuyền`.
  - `kit/models/audio_std.lib`: 31 model/subckt audio chuẩn (5 diode, 13 BJT, 10 JFET, `OPA2134` kèm tag cho `DX`/`JX`); đã nâng **31/31 mục** (toàn bộ 5 diode, 13 BJT, 10 JFET, `OPA2134` + `DX`/`JX`) lên `VERIFIED` theo 21 datasheet PDF hãng + TI `sbom042.zip` trong `kit/tools/sources/manifest.tsv` (`sources/*.pdf`/`*.zip` không đóng gói vào zip theo luật bản quyền WP1); 6 JFET lệch spec (`2N5484–2N5486`, `2N5460–2N5462`) đã được fit lại bằng `fit_curve.py` theo datasheet Central Semi / Onsemi và kiểm `IDSS`/`gfs`/`VGS(off)` trong `ngspice`; toàn bộ 31 tag đều có `range="..."` ghi rõ dải dòng/áp đã đo qua nhiều điểm làm việc; `gmk.py sources add` cập nhật theo `id` (không trùng dòng); đã kiểm `dk.parse_models` (30 model) + `gmk.py check` PASS.
  - `kit/tools/fit_curve.py`: fit diode (`IS, N, RS`), JFET (`VTO, BETA, LAMBDA`), triode Koren từ CSV ra `.MODEL` kèm nhãn nguồn.
  - `selftest_wp1` (7 bài): PASS.
- **WP2 — Đối chiếu BOM, Wire & Operating Point (`v0.10.5`):**
  - `gmk.py bom-diff <net> <bom.csv> [--board B] [--ignore REF,...] [--allow SPEC,...]`: đối chiếu ref/trị số (kể cả tương đương SI `1k2=1.2K`, `100n=0.1uF`)/trạng thái `fitted` & `source_NC`/gang switch giữa netlist và `BOM.csv`.
  - `gmk.py wire-diff <net> <groups.txt> [--board B] [--pins PINS.csv] [--modes MODES.tsv]`: đối chiếu nhóm dây, open throw (`/`), unshown (`?`), `PINS.csv` và bảng công tắc cơ `MODES.tsv`.
  - `gmk.py op-compare <net> <tp.tsv> [--mode dk|spice] [--tol 0.1] [--rel 0.0]`: so điểm tĩnh DC (`dk op` cho cả mạch tuyến tính & phi tuyến, hoặc `spice op`) với bảng test point schematic.
  - `selftest_wp2` (9 bài, gồm `--modes` và tương đương SI), `wire-diff --pins --modes` / `bom-diff` trên `fixtures/ts500_golden/` (134 nhóm, 629 chân, 12 mode) và `op-compare` (`dk`/`spice`) trên BJT `2N3904`: PASS.

---

- **WP4 — Mở rộng DK cho JFET, Triode (Koren) & Op-amp rail/clipping (`v0.10.6`):**
  - `kit/tools/dk.py` + `kit/templates/gmk_dk_runtime.h` + `kit/tools/gmk.py` (`dk_setup`, `dk match`, `dk emit`, `spice_deck`):
    - **JFET (`NJF`/`PJF`, kind 3):** Shichman-Hodges Level 1 (`VTO, BETA, LAMBDA, IS, N, RD, RS`) với `pnjlim` 2 cổng (`vgs, vgd`) và Jacobian giải tích kiểm SymPy + sai phân hữu hạn.
    - **Triode Koren (`TRIODE`/`V`/`TUBE`, kind 4):** `MU, EX, KG1, KP, KVB` (+ tùy chọn `ISG, NG` dẫn lưới) với công thức ổn định số và Jacobian giải tích.
    - **Op-amp rail/clipping (`OPAMP`, kind 5):** tự nhận rail `V+`/`V-` trong `sync_map.tsv` (hoặc `.MODEL ... OPAMP (A0, GBW, VHR)`), bão hòa `tanh` trên nhánh cực đơn + bộ chống nhảy qua vùng tuyến tính trong `limit()`.
    - Sửa lỗi đăng ký node `vsrc` trước khi tính `N` trong `dk.build` (tránh đè chỉ số khi rail chỉ có mặt trong `vsrc`).
  - `selftest_wp4` (9 bài: sai phân hữu hạn Jacobian, `dk thd` vs `spice thd` và C++ `-Werror` null trên `2N5484` `-240.1 dB`, `2N5460` `-241.5 dB`, `12AX7` `-247.2 dB`, `OPA2134` rail clipping `-268.2 dB`): PASS.
- **WP5 — Đường điều khiển compressor (`v0.10.6`):**
  - `gmk.py dk gr` và `gmk.py spice gr`: đo `gr_ss` (dB) và $\tau_{63}$ attack/release (ms) từ step-envelope carrier (`--lo`, `--hi`, `--pre`, `--atk`, `--rel`).
  - Phần tử **`OPTO` (LDR / Vactrol, kind 6)** trong `dk.py`, `gmk_dk_runtime.h`, `gmk.py` (`IS_LED, N_LED, R_LED, I_REF, R_DARK, R_ON, GAMMA, TAU_A, TAU_R`): cập nhật trạng thái cell bất đối xứng $\tau_a / \tau_r$ mỗi mẫu.
  - `selftest_wp5` (3 bài: FET comp `2N5484` `dk gr` vs `spice gr` khớp `0.003 dB` & `0.00 ms`, `OPTO VTL5C1` `dk gr` vs `spice gr` khớp `0.02 dB` & `<= 1.0 ms`, C++ `-Werror` null `-219.4 dB`): PASS.

- **WP6 — `dk verify-cpp` tự động (`v0.10.7`):**
  - `gmk.py dk verify-cpp <net> --models lib --map m [--config ...] [--name ns] [--outdir DIR] --in A[,B] --out C[,D] [--fs 48000] [--os 4]`: chạy khép kín `dk emit` → `check_sync.py` (0 SHADOW) → `g++ -std=c++17 -O2 -Wall -Wextra -Werror` → null vs Python `dk` (`<= -120 dB`) → benchmark CPU (`ns/sample`, `% @ fs`, `x RT`) → đo aliasing floor tại `15 kHz` (`dBc`).
  - `selftest_wp6` (PASS: `compile PASS`, `null -235.81 dB <= -120 dB`, `CPU 283.4 ns/spl`, `alias@15k -44.1 dBc`).

- **WP3 — Runbook từng stage `S0`–`S5` (`v0.10.8`):**
  - `kit/stages/S0_init.md` (`1912 B`), `S1_golden_netlist.md` (`1879 B`), `S2_mod_block.md` (`1876 B`), `S3_dsp_oracle.md` (`1885 B`), `S4_dsp_product.md` (`1854 B`), `S5_release_gate.md` (`1619 B`): tất cả `<= 2 KB`, đủ 5 mục chuẩn `Vào / Bước / Ra / Cấm / Xử lý kẹt`.
  - `selftest_wp3` (7 bài: kiểm dung lượng/cấu trúc `S0`–`S5` + chạy khép kín `S2` `ac --sens` → `ac --csv` → `ear` → `lock`): PASS.

---

## 4. Lộ trình tiếp theo (làm lần lượt từng WP)

| WP | Việc cần làm | Chấp nhận |
|---|---|---|
| ~~WP2~~ (Xong) | Khái quát hóa prototype `fixtures/ts500_golden/audit/`: thêm lệnh `gmk.py bom-diff`, `gmk.py wire-diff`, `gmk.py op-compare tp.tsv` (so `dk op`/`spice op` với bảng test point schematic) | Đổi 1 trị số/pin/test point trong netlist mẫu → FAIL đúng ref |
| ~~WP4~~ (Xong) | Mở rộng `dk` + `gmk_dk_runtime.h`: **JFET**, **Triode (Koren)**, **Op-amp rail/clipping** (SymPy sinh Jacobian, kiểm sai phân hữu hạn, đối chiếu `ngspice`) | `dk thd` == `spice thd`, null C++ `<= -120 dB` |
| ~~WP5~~ (Xong) | Đường điều khiển compressor (detector, GR smoothing, opto/FET/vari-mu) | Đo GR $\tau_{63}$ khớp SPICE |
| ~~WP6~~ (Xong) | `gmk.py dk verify-cpp` tự động (emit → compile `-Werror` → null `<= -120 dB` → benchmark CPU → aliasing) | Null `<= -120 dB` trên dự án thật |
| ~~WP3~~ (Xong) | Runbook từng stage `S0`–`S5` (`<= 2 KB`/file theo khuôn Vào/Bước/Ra/Cấm/Xử lý kẹt) | Agent mới chạy được `S2` chỉ bằng file stage |
| **WP7 (Tiếp theo)** | Chạy thử 3 gear tham chiếu và đóng băng `v1.0` | 3 gear qua gate |

---

## 5. Prompt mở chat tiếp theo (dán nguyên)

> Dùng Gear Mod Kit v0.13.0. Đọc `docs/HANDOFF.md` rồi **làm thẳng WP7 ngay** (chạy thử 3 gear tham chiếu qua gate và đóng băng `v1.0`). Chạy full `selftest` + `check --root fixtures/demo`, cập nhật `docs/HANDOFF.md` + `VERSION` + `MANIFEST`, đóng gói zip `v1.0` rồi dừng.

## 0.13.1 — audit sau 0.13.0 (số thật, ngspice 42)

Đã đo: `selftest` PASS 133 dòng, 0 NOT RUN (2m20s); `check fixtures/demo` PASS; `VDL_COMP_DSP_Base run.py check` 5/5 native PASS; `bom-diff ts500_golden --allow …` PASS (217 ref, 0 mismatch).
Đã sửa (mỗi lỗi có test trong `selftest_v131`, có negative control):
- Stages S0/S1/S2/S3/S5 gọi `<kit>/scripts/` (không tồn tại, 16 chỗ) → `<kit>/tools/`. Test: mọi `<kit>/<path>` và `gmk.py <cmd>` trong tài liệu phải có thật.
- AGENTS khôi phục rule ANTI_SYCOPHANCY ("chắc chưa?" → giữ đáp án, đổi khi có output) + UNVERIFIED/PROXY không dừng việc.
- SOUL §5: thang 403 6 bước (retry → Wayback → distributor, ≥6 truy vấn/≥3 nguồn → browser → hỏi 1 lần → ghi gap).
- `audio_std.lib`: bỏ nhãn "31/31 VERIFIED" gây hiểu nhầm. `VERIFIED` = đạt spec datasheet tại điểm đo (vd 1N4148 VF<1V@10mA), KHÔNG phải đường cong khớp; `range=` là dải model mô phỏng.
Còn mở (chưa làm, cần dữ liệu/nhu cầu): `curve-check` mới có CSV cho ít model (cần số hoá đồ thị datasheet); chưa có `gmk next`; fixture VDLTS500_0_1_6 (16 SHADOW) không có trong gói nên chưa kiểm được; WP7 chạy 3 gear thật chưa làm.
- `audit-4b` trước đây thoát mã 0 cả khi null FAIL (−53.4 dB, verdict SỬA); nay thoát mã 1 (test âm trong `selftest`). Lưu ý: `gmk.py ear` vẫn thoát 0 theo thiết kế (kết luận để người đọc), chỉ `audit-4b` là cổng tự động.

---

## Phụ lục: sự cố → quy tắc (chuyển từ AGENTS v0.12.1)

| Quy tắc | Sự cố nó ngăn |
|---|---|
| Một nguồn sự thật, `gen_consts.py`, `check_sync.py` | Lệch netlist/BOM, dịch sai trị số sang DSP, nhầm phiên bản |
| SHADOW | VDL542T 0.8.2: 22 trị số gõ tay; đổi C30/C24 vẫn PASS 42 |
| `gmk.py check` thay bốn bước tự khai; kit chỉ ở plugin | Nhắn lại một yêu cầu hàng chục lần; zip v0.3.8 lệch bốn số phiên bản; AGENTS cũ khác nhau giữa các Project; migrate mỗi lần nâng kit |
| `gmk.py lock`, một sổ | sha chép tay; bảng thay đổi lệch netlist; một thay đổi ghi ở sáu chỗ (REPORT ba bảng, sổ, dòng sha, handoff) |
| `gmk.py ac` | SPICE `.ac` mỗi block (v0.3.7) luôn NOT RUN vì thiếu ngspice; deck tay không ai kiểm |
| `gmk.py ear`, ABX mù | Bảng ngưỡng không có phép đo; "nghe ra" là cảm giác |
| Bốn dòng đầu mục "Làm việc" | Nhắc lại: đọc sổ, ở yên trong vai, đảo hướng đã chốt, liệt kê lại gap, chạy thứ không đổi quyết định |
| Mục Fit | Grey-box dry/wet chạy đến r100 mà không hội tụ |
| Sound brief, điều kiện dừng 4b | VDL542T 0.1 → 0.8.2 trong hai ngày không có điểm dừng |
| CPU ba bậc | Port 1:1 đẩy CPU cao, phải vá ở cuối (0.8.2) |
| Câu Objective về móc | Mod gắn khối lạ rồi đi vá tác dụng phụ |
| Tiêu chí = verdict `ear` so với đích; `check` in verdict từ file, không chấm bảng Yêu cầu | Gate tự khai: agent tự đặt tiêu chí, tự ghi PASS (12/2026); gate chấm bảng Yêu cầu chỉ thêm thủ tục, trích `REPORT.md` là qua (v0.4.2) |
| Luật đứng chỉ ở mục Làm việc, skill không chép | Skill chép luật rồi lệch ngưỡng (0,2 dB, v0.4.2) |
| `ac --sens` | Chỉnh, đo, giữ gap cho trị số không nghe ra; SPICE thừa (TS500) |
| ABX chỉ khi `ear` ra GHI | ABX mỗi phiên bản tốn giờ nghe mà không đổi quyết định |
| `ac` FAIL khi OPEN cắt đường | Quên `--close` vẫn ra FR (−200 dB qua GMIN) trông như số thật |
| Tìm hết nguồn trước NOT AVAILABLE; đọc nguồn sơ cấp, không lấy snippet | Loại donor hoặc đóng gap khi chưa tìm web (Magnetismus); search vài link rồi điền gap cho xong (12/2026) |
| `gmk.py spice`, fixture ở cột 5 sync_map | MP573 (12/2026): agent tự viết ~150 dòng sinh deck + quét THD; fixture khai ba nơi |
| Hỏi "có nghe ra không" trước khi đào | MP573: G1 2N6488 để mở vì 403; swap model cho lệch dưới ngưỡng, gap không cần đào |
| Bản đồ linh hồn (SOUL.md) | MP573: gap biến áp xét ở góc 5 Hz (không nghe), trong khi méo lõi (nghe được) không được mô hình |
| Lệch quá cột Sửa không được ghi nhận cho qua | MP573: gain thấp 4 dB ở 60 dB để "ghi nhận" |
| Không file PLAN riêng | V-STRIP X: PLAN v1, v2, v3 |
| Thang linh kiện thiếu dữ liệu; bench không chặn | Bỏ cuộc trước linh kiện thiếu số, hoặc đòi bench một con máy thật mới làm (12/2026) |
| Khối linh hồn đóng dưới ngưỡng như mọi khối | "Luôn ghi lệch nhỏ" đẩy agent đuổi số tai không nghe ra (12/2026) |
| `spice ac`, `ac --map`, một model biến áp/op-amp cho mọi tool | MP573 G3 (12/2026): `ac` coi XFMR lý tưởng (lệch tới 1,7 dB, 25° so ngspice), agent phải đổi dòng analysis của deck bằng tay để có FR; `ac` và `spice` dùng hai model op-amp |
| `gmk.py dk` (DK sinh từ netlist, kiểm bằng song tuyến của `ac`) | Topology dịch tay sang DSP (lỗi dịch chỉ bắt được sau khi so FR); MP573 (12/2026): class A + hai biến áp chưa có DSP sau GĐ2 |
| `selftest` in NOT RUN khi thiếu fixtures; so version plugin.json | selftest in PASS khi đã bỏ qua hồi quy; plugin.json 0.5.0 trong gói 0.6.0 |
| Câu minimal mod ≠ giữ nguyên kit | TS500 → Magnetismus: giữ T1, DRIVE, output amp, meter LED, half op-amp đỗ vì hiểu "minimal mod" là giữ kit; phải dọn lại ở FX-B2 |
| Nhãn nguồn `* gmk:` cho mọi model, FAIL khi thiếu | Agent tự điền `.model`/`.subckt` khi thiếu dữ liệu, không để lại dấu vết nguồn (báo cáo 12/2026) |
| Bị hỏi "chắc chưa" chỉ đổi đáp án khi có bằng chứng (lệnh, KCL/KVL, nguồn) | Agent xin lỗi và đổi đáp án khi bị hỏi lại, không có bằng chứng (báo cáo 12/2026) |
