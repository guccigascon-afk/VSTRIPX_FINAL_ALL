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
5. Trước khi tự viết tool: `kit/TOOLS.md`, rồi tìm trên mạng, ghi truy vấn đã chạy.
6. Xong = lệnh + rc + commit ghi ở cột cuối, rồi chuyển dòng xuống §5. Hết lượt thì commit sổ.

## 3. Luật không thương lượng (Thang)
- **Strict TDD:** viết test FAIL (RED) trước → sửa tối thiểu → PASS (GREEN) → verify. Không nới ngưỡng để qua.
- **ĐẠT = lệnh + `rc` trong cùng phiên.** Không tin lời agent trước nếu chưa chạy lại.
- **Nhánh & PR:** Kit chỉ PR vào `feat/v1-kit-and-vstripx`; `gmk-gears` qua PR vào `main`. Không force-push, không rewrite history. **Thang duyệt sẵn (23/12): push, mở PR và merge PR trong 2 repo này khi test/CI đạt, KHÔNG dừng lại hỏi.** Kit merge trước, gears ngay sau rồi chạy lại CI gears. CI kit `skipped` trên PR cùng repo, chạy thật sau merge: phải xem kết quả đó.
- **Không đóng băng** thứ chưa hết cỡ. **`ACCEPT` chỉ người ký** (`--approvals FILE` ngoài Project), agent không tự ký. MP573 S002–S004: Thang ĐÃ ACCEPT 23/12, không hỏi lại.
- **Không tạo file `.md` kế hoạch mới:** sửa tại chỗ `STATE.md`, `HANDOFF.md`, file này.
- Trả lời tiếng Việt, ngắn gọn, kết luận trước, không hỏi việc kỹ thuật nhỏ.

## 4. Việc mở (làm từ trên xuống)
| # | Việc | Đích | Trạng thái, bước kế |
|---|---|---|---|
| 1 | Pentode GG/XI/CG + WARN lệch DC lưới, kit#23 | Đ2 | Duyệt đạt. Chờ selftest đầy đủ run 51224208665 xanh thì merge |
| 2 | Kit slim chuẩn Agent Skills + `kit/TOOLS.md` + chặn đọc mắt, nhánh `feat/slim-portable` | Đ1 | `--fast` rc=0; cài thử 7 agent PASS. Đã gộp sẵn kit#23. Cần: PR, selftest đầy đủ, merge |
| 3 | Đo tool số hóa đồ thị và tool fit đèn; tìm số đo uTracer của EF86/6AS6/E88CC; trả lời "tôi cài gì được" | Đ1 Đ2 | Subagent đang chạy. Kết quả vào `kit/TOOLS.md` |
| 4 | XONG: rà `libs.zip` (sha256 `2bb03dff…`, 26 file, gửi lại 23/12) | Đ2 | `circuit-codex` RÀ XONG: không có 6AS6, E88CC, không có số liệu biến áp ngõ ra; sinh ra #15, #16. PDF RÀ XONG: sinh ra #17, #18, #19; không có gì cho TS500 (biến áp OEP), EF86, 6AS6, E88CC. `uTracer` xem #11 |
| 5 | Soát toàn bộ prompt cũ, tìm việc sót | tất cả | Subagent đang chạy. Mỗi việc sót thành một dòng ở đây |
| 6 | Đồng bộ runtime `2f9d2655` sang 4 bản gears + 5 báo cáo MP573 | Đ1 | Subagent đang chạy (`chore/sync-runtime-2f9d2655`). Sau kit#23 runtime đổi nữa: phải đồng bộ lại, gộp với #8 |
| 7 | Fit pentode (`fit_curve.py pentode` hoặc tool có sẵn), 6 dòng EF86 sai trong fixture, 4 điểm nhỏ còn lại của kit#23 | Đ2 | TẠM DỪNG chờ #3 để khỏi tự viết thừa |
| 8 | `rude_tube`: thay 3 card đèn, số hóa lại E88CC/6AS6 bằng tool, sinh lại DSP + bằng chứng, đo CPU tầng pentode GG | Đ2 Đ3 | Chờ #1, #3, #4, #7. Dữ liệu: gears nhánh `feat/rude-tube-tube-cards`, cuối `DECISIONS.md` |
| 9 | TS500: null +12 dBu −38 dB, pha 15 kHz, `K` biến áp tạm, `--vfs-out 62.326` fit tay | Đ2 | `libs.zip` không có số liệu. Kế: tìm datasheet OEP của đúng mã biến áp, đo ngoài |
| 10 | MP573: đo CPU bằng `os-pick --cpu-only --dsp dsp` | Đ3 | Chưa làm |
| 11 | Dòng lưới `12AU7`: fit từ Vg +5/+10 V, manual uTracer tr. 51 ghi sai số có thể cỡ 1 V | Đ2 | Chưa tính ảnh hưởng |
| 12 | Tài liệu lệch: gears `HANDOFF.md` dòng 10/12, gears `docs/NEXT_AGENT_PROMPT.md` cũ, `DECISIONS_X` dòng `e9ad4ad8`, kit `HANDOFF.md` §0 còn số runtime cũ | Đ1 | Chưa làm; gộp vào PR gears kế tiếp |
| 13 | Cho một LLM khác (không phải Claude) làm trọn một gear mẫu bằng kit slim | Đ1 | Chưa làm: container không có tài khoản Codex/Gemini |
| 15 | Card EF86 trong `audio_std.lib` (từ circuit-codex) lệch đường cong datasheet trung vị 14,5 %, tối đa 72,5 %: thay bằng card fit đường cong (trung vị 2,6 %) | Đ2 | Làm cùng #7 |
| 16 | Dùng `ab763`, `jtm45`, `6g3`, `5f6a` của circuit-codex làm test neo điện áp DC (netlist + điện áp in, dung sai ±20 %, CC-BY-SA) | Đ2 | Chưa làm; kit chưa dùng mạch nào để kiểm |
| 17 | Card `12AX7` sai độ khuếch đại: gm 800 (RCA: 1250 µS), rp 103k (80k) ở 100 V/−1 V, tự tính lại 23/12. Fit lại theo đường cong datasheet, kiểm bằng bảng khuếch đại GE tr. 2 | Đ2 | Giao subagent, nhánh `fix/model-cards` |
| 18 | Card `VTL5C3` gắn VERIFIED nhãn PerkinElmer nhưng số lấy từ datasheet bản nhái Coolaudio; R lệch 2–5 lần, nhả ~150 ms so với ≤ 35 ms. Fit lại; chặn VERIFIED khi chỉ có điểm tiêu biểu mà datasheet có đường cong | Đ1 Đ2 | Cùng nhánh #17 |
| 19 | `NE5532`/`NE5534` chạy SR mặc định 10 V/µs, datasheet TI trong `libs.zip`: 5 và 6 (theo điều kiện đo): ghi `SR=`; điện dung liên cực của triode; test biến áp bằng số Lundahl | Đ2 | SR cùng nhánh #17; phần còn lại chưa làm |
| 14 | Tag Kit 1.0 | Đ1 | Sau #1, #2, #7, #17, #18 và selftest đầy đủ xanh trên HEAD |

**Chờ tín hiệu, không tự làm:** VS1 segfault pluginval (cần backtrace từ `run_crashcatch.sh`); rewrite lịch sử PDF trên repo public (Thang chưa quyết).

## 5. Xong gần đây (bằng chứng)
- 23/12 gears#11 merge `fd7a3dc`, CI 4/4 xanh. kit#22 merge `0ccded0e`, selftest đầy đủ run 51214033433 xanh Linux + Windows.
- 23/12 2 PDF uTracer: rà hết, xem `AGENT_ERRORS.md` #157.
- MP573 S002–S004: Thang đã ACCEPT. Runner gears: repo public, không còn giới hạn phút.
- CPU phẳng tuyệt đối (≤ 1,10x) bất khả thi với Newton thích nghi (sàn 3,0–4,3x): không lặp lại hướng cũ (`STATE.md` §0c).

## 6. Bẫy
- Sửa file trong `kit/`: `gmk.py manifest --update` trước khi chạy gate.
- `gmk freeze` MP573 quá 400 s. `audit-4b` MP573 đọc WAV tĩnh: phải render lại mới kiểm được runtime mới.
- PR kit cùng repo: check `skipped` không phải PASS; selftest đầy đủ phải chạy `workflow_dispatch`.
- `check --release` MP573 không cờ vẫn rc=2 (`ACCEPT_SRC` không được `--approvals` khớp): dùng `--allow-accept` như CI.
