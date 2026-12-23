# S4 — Rút gọn Model sản phẩm (`ROLE: DSP · 4b`)

## Vào
- Oracle DSP đã qua S3 (`null <= -120 dB`, `fails == 0`).

## Bước
- Trước khi viết mã hoặc đọc bằng mắt: `gmk.py tools S4` (hoặc `gmk.py tools <việc>`).
0. `gmk.py os-pick $NL --levels <làm việc>,<ép mạnh nhất>` TRƯỚC, `dk bridge` với đúng `--os N [--linearize ..]` nó in (ghi vào `- emit:`), rồi `os-pick --cpu-only --dsp dsp`: CPU **stereo cả plugin** (WARN > `25 %` một nhân, FAIL > `95 %`). Bảng CPU vào `DECISIONS.md`.
1. Tối ưu theo AGENTS › 4b, dừng khi lợi CPU `< 5%`. `os-pick` đã tự bỏ linh kiện không nghe ra.
2. `gmk.py audit-4b $NL --dsp dsp --levels <d1,d2,d3> [--params '{"drive":0}']`: render qua `Engine` plugin (bù PDC), so Oracle 8x: null, gain tuyệt đối (> 0.5 dB = SỬA), THD; thêm 1 negative control FAIL (`--params '{"output":1}'`). SAT base: `--vfs-in/--vfs-out`; WAV ngoài: `--product`.
3. Đo lại CPU cùng máy/`--fs`/`--os`; bảng trước/sau vào `DECISIONS.md`. Oversampling, aliasing, PDC theo AGENTS › 4b; RT safety, bypass, ổn định mọi preset/pot.
4. Build: `python3 dsp/run.py build --juce <JUCE>`; `gmk.py dsp-stamp > evidence/pluginval.txt`, rồi `pluginval --strictness-level 10 --validate <.vst3> >> evidence/pluginval.txt` (bắt buộc). (Nếu có `CASE_STUDY.md`, ghi ngắn mục `## S4`.)
5. Strip: mỗi số hardware (số + nguồn + loại DESIGNER/builder/manual) có 1 test đo; lệch xếp bảng ngưỡng tai trước; kết quả KHỚP/LỆCH/ĐÃ BIẾT/KHÔNG KIỂM ĐƯỢC. Không nói "1:1 hardware" khi còn LỆCH/ĐÃ BIẾT.

## Ra
- Bảng CPU trước/sau, `os-pick`; VST3 sạch warning, `pluginval` PASS.

## Cấm
- Không ghi "xong" khi chưa build VST3 và chạy `pluginval`; không cắt mù khi chưa có `os-pick`.

## Xử lý kẹt
- `audit-4b --f 5000` chỉ trượt Spur/Null (gain, hài BỎ QUA): tới mức làm việc thì tăng `--os`; quá tải thì `os-pick` quyết.
- `os-pick` báo `over`: hoàn tác hoặc tăng `--os`.
