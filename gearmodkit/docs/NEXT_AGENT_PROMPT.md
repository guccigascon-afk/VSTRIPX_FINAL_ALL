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
**ĐƯỜNG DUY NHẤT (Thang 23/12: "tiếng + cpu", "cứ viết đủ mọi loại tools từ đầu đến đít à"):**
1. Kit ĐÓNG BĂNG TÍNH NĂNG: không viết tool, gate, cảnh báo mới. Chỉ sửa lỗi chặn gear đang làm. Đóng nốt #6, #7, #17, #18.
2. **Tiếng** `rude_tube` (#8): card đèn theo số đo thật → điện áp DC → gain, méo so với ngspice và datasheet. Null với ngspice KHÔNG chứng minh giống máy thật: hai bên dùng chung card nên sai cùng nhau (lưới V3 lệch +2 V từng lọt qua).
3. **CPU** `rude_tube` (#23): chỉ khi tiếng đã khóa; mỗi lần giảm phải qua `audit-4b` so với bản đã khóa.
4. **Giảm cân** (#30): lệnh nào làm trọn `rude_tube` không cần, và MP573/TS500 cũng không dùng, thì xóa; chỗ có tool ngoài tốt hơn (`netgen`) thì thay.
Việc khác chỉ nằm chờ trong bảng.

| # | Việc | Đích | Trạng thái, bước kế |
|---|---|---|---|
| 30 | **GIẢM CÂN KIT** bằng tool có sẵn cho S0-S5 (không phải nén zip); GIỮ lõi DSP | Đ1 | Khảo sát xong 2 vòng (gears `docs/evidence_2026-12-23/reuse_*.txt`). Con số "300 dòng thay được" KHÔNG đứng vững: 0 dòng đã chứng minh, ~60 dòng code chết. Ảnh schematic → netlist: 5 tool chạy thử, không cái nào ra netlist dùng được. Hướng còn lại: xóa lệnh mà `rude_tube`, MP573, TS500 đều không dùng, làm sau khi `rude_tube` xong |
| 3 | XONG: đo 5 tool số hóa, 3 tool fit đèn | Đ1 Đ2 | WebPlotDigitizer thắng rõ (0,17/2,6 %; 4 skill khác tối đa 695–942 %). Bản quét Philips dày chạy được: xoay, ngưỡng, opening 5 px, tự khai trục (0,45/3,5 %). Reefman (safe-tube-model-fit) trung vị 1,16 % so với Koren 2,48 % nhưng tối đa 35,2 % so với 26,0 %: GIỮ Koren. Chép vào `kit/TOOLS.md` ở #7 |
| 4 | XONG: rà `libs.zip` (sha256 `2bb03dff…`, 26 file, gửi lại 23/12) | Đ2 | `circuit-codex` RÀ XONG: không có 6AS6, E88CC, không có số liệu biến áp ngõ ra; sinh ra #15, #16. PDF RÀ XONG: sinh ra #17, #18, #19; không có gì cho TS500 (biến áp OEP), EF86, 6AS6, E88CC. `uTracer` xem #11 |
| 5 | XONG: soát 71 yêu cầu cũ: 44 xong, 5 bị thay, 19 dở, 2 chưa làm, 1 không rõ | tất cả | Việc sót thành #20–#27 |
| 6 | Đồng bộ runtime `2abb3d79` (sau kit#23) sang 4 bản gears + báo cáo MP573 | Đ1 | Subagent đang chạy, nhánh gears `chore/sync-runtime-2f9d2655` (tên cũ, nội dung mới) |
| 7 | Card EF86 (#15), `kit/TOOLS.md` | Đ2 | Xong code `c863866`, `--fast` rc=0; đang duyệt. EF86 mới: 12 tầng khuếch đại datasheet lệch −0,74..+0,84 dB (cũ −8,97..−2,79), đường cong median 7,8 %; fit trên chính bảng đó nên chưa phải kiểm độc lập, giữ UNVERIFIED |
| 8 | `rude_tube` TIẾNG. CHUẨN MỚI: sơ đồ PCB + BOM MAJ1 V1.0 (gears `rude_tube_raw/01_*/01_schematics_and_bom_full/`, lỗi in đã đính chính ở `03_thread_logs/rude_tube_49623_full_verified.md`), KHÔNG phải bản phác 29/9/2011 mà R5/R6 dựa vào. Đang dựng R7. Còn: 6AS6 (gain triode x23, đo thật x11–19); DSP còn sinh từ R5 | Đ2 | R7 xong + có card 6AS6 (#31) → sinh lại DSP → kiểm → khóa tiếng → CPU |
| 32 | Netlist phải theo bản vẽ CUỐI và BOM của máy. `rude_tube` đang làm ở #8; sau đó soát cùng lỗi (sai bản vẽ, trị số bị đổi) ở MP573, TS500 | Đ2 | Soát mọi file nguồn đã có trong repo TRƯỚC khi dựng hay tìm thêm |
| 31 | Đồ LÀM SẴN: đã tìm. Không ai công bố model hoàn chỉnh của Rude Tube, TS500, MP573. Card EF86/E88CC đo sẵn (Reefman) khớp datasheet kém hơn card của ta. 6AS6: không có model đo thật; dùng lại bản fit Raytheon (đang so trong R7) | Đ2 | Capture máy thật họ hàng để ĐỐI CHIẾU (TONE3000, tải thử chưa): Culture Vulture Super 15, Chandler REDD.47, PreQ-73. Dùng khi khóa tiếng. Tìm chưa kỹ: 2N6488, OEP, Sowter, IR, cặp dry/wet |
| 9 | TS500: null +12 dBu −38 dB, pha 15 kHz, `K` biến áp tạm, `--vfs-out 62.326` fit tay | Đ2 | `libs.zip` không có số liệu. Kế: tìm datasheet OEP của đúng mã biến áp, đo ngoài |
| 10 | MP573: đo CPU bằng `os-pick --cpu-only --dsp dsp` | Đ3 | Chưa làm |
| 11 | Dòng lưới `12AU7`: fit từ Vg +5/+10 V, manual uTracer tr. 51 ghi sai số có thể cỡ 1 V | Đ2 | Chưa tính ảnh hưởng |
| 12 | Tài liệu lệch: gears `HANDOFF.md` dòng 10/12, gears `docs/NEXT_AGENT_PROMPT.md` cũ, `DECISIONS_X` dòng `e9ad4ad8`, kit `HANDOFF.md` §0 còn số runtime cũ | Đ1 | Chưa làm; gộp vào PR gears kế tiếp |
| 13 | Cho một LLM khác (không phải Claude) làm trọn một gear mẫu bằng kit slim | Đ1 | Chưa làm: container không có tài khoản Codex/Gemini |
| 15 | Card EF86 trong `audio_std.lib` (từ circuit-codex) lệch đường cong datasheet trung vị 14,5 %, tối đa 72,5 %: thay bằng card fit đường cong (trung vị 2,6 %) | Đ2 | Làm cùng #7 |
| 16 | Dùng `ab763`, `jtm45`, `6g3`, `5f6a` của circuit-codex làm test neo điện áp DC (netlist + điện áp in, dung sai ±20 %, CC-BY-SA) | Đ2 | Chưa làm; kit chưa dùng mạch nào để kiểm |
| 17 | Card `12AX7` fit lại theo đường cong GE | Đ2 | Đã push `fix/model-cards` (`30c1742`); chờ selftest + duyệt |
| 18 | Card `VTL5C3` fit lại theo PerkinElmer; slew NE5532/34; chặn VERIFIED khi ít điểm | Đ1 Đ2 | Đã push `fix/model-cards` (`7f00188`); chờ selftest + duyệt |
| 19 | `NE5532`/`NE5534` chạy SR mặc định 10 V/µs, datasheet TI trong `libs.zip`: 5 và 6 (theo điều kiện đo): ghi `SR=`; điện dung liên cực của triode; test biến áp bằng số Lundahl | Đ2 | SR cùng nhánh #17; phần còn lại chưa làm |
| 20 | V-STRIP X: CPU ~40 %, chưa có gate riêng, alias chưa chặn, hài MU524 chưa chấm | Đ2 Đ3 | Trước đây không nằm trong plan nào. Xếp sau #9 |
| 21 | Nguồn: đã chạy đủ 18/18 dòng cho cả MP573 và `rude_tube` | Đ2 | Kết quả + trích dẫn: gears nhánh `feat/rude-tube-tube-cards`, `*/sources/search_results_2026-12-23.tsv` (dòng `extra` gồm cả TS500). Dùng vào #8: dòng lưới 6922EH đo thật, gm g3 của 6AS6. Còn: đổi `search_plan.tsv` khỏi TODO bằng `sources log`; đưa Zout 66 Ω, EIN −126,5 dBu, max in +20/+17/+3 dBu vào `targets.tsv` MP573. KHÔNG TÌM THẤY: THD theo mức của MP573, THD bằng số của Rude Tube, mã biến áp T2 của TS500 |
| 22 | 219 bài SoundSkulptor chưa trích, chưa gắn vào node mạch | Đ2 | Chưa làm; giao subagent |
| 23 | CPU: `rude_tube` 73 %, V-STRIP X 40 %; đo trên máy của Thang | Đ3 | Đo lại sau #8; máy Thang chưa nối |
| 24 | Tiêu chí "hết cỡ" chỉ còn trong archive; chưa gear nào được chấm theo nó | Đ2 | Đưa lại vào `kit/AGENTS.md`, chấm TS500 đầu tiên |
| 25 | Cài kit trên máy sạch như một nhân viên (Windows; macOS chưa kiểm); chạy thử trong DAW thật | Đ1 | Chưa làm |
| 26 | Bỏ chữ ABX còn sót (`kit/README.md`, `ear.py`, skill gmk-dsp) theo yêu cầu cũ | Đ1 | Chưa làm |
| 27 | Skill `dsp-master` Thang nhắc: không thấy trong 2 repo | ? | Tìm trong prompt gốc rồi quyết |
| 28 | Dọn file nặng (phần phụ của #30): gói slim 569 kB. Repo vẫn 5,1 MB, `refs/soundskulptor` 729 kB (nén) không tool nào đọc | Đ1 | Chưa làm; trích xong #22 rồi mới bỏ khỏi kit |
| 29 | Phần thừa: script tự viết `digitize_e88cc_pC.py` ở gears trùng việc với WebPlotDigitizer | Đ1 | Bỏ khi #8 số hóa lại xong; giữ CSV |
| 14 | Tag Kit 1.0 | Đ1 | Sau #1, #2, #7, #17, #18 và selftest đầy đủ xanh trên HEAD |

**Chờ tín hiệu, không tự làm:** VS1 segfault pluginval (cần backtrace từ `run_crashcatch.sh`); rewrite lịch sử PDF trên repo public (Thang chưa quyết).

## 5. Xong gần đây (bằng chứng)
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
