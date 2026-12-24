# S4 — Rút gọn Model sản phẩm (`ROLE: DSP · 4b`)

## Vào
- Oracle DSP đã qua S3 (`null <= -120 dB`, `fails == 0`).

## Bước
- Tool: `gmk.py tools S4`.
0. `gmk.py os-pick $NL --levels <làm việc>,<ép mạnh nhất>` TRƯỚC (nhiều nấc: `--config`), `dk bridge` đúng `--os N [--linearize ..]` nó in (ghi vào `- emit:`), rồi `os-pick --cpu-only --dsp dsp`: CPU **stereo cả plugin** (WARN > `25 %` một nhân, FAIL > `95 %`). Bảng CPU vào `DECISIONS.md`.
1. Tối ưu theo AGENTS › 4b, dừng khi lợi CPU `< 5%`. `os-pick` đã tự bỏ linh kiện không nghe ra.
2. `gmk.py audit-4b $NL --dsp dsp --levels <d1,d2,d3> --f 1000,5000 --neg [--config ..]`: so Oracle 8x: null, gain (> 0.5 dB = SỬA), THD; `--neg` FAIL. 3 mức khác nhau, 1 mức `THD .. PASS`; thêm lần nữa, mọi pot ở chỗ khác. SAT: `--vfs-in/--vfs-out`; WAV: `--product`.
3. Đo lại CPU cùng máy/`--fs`/`--os`; bảng trước/sau vào `DECISIONS.md`. Oversampling, aliasing, PDC theo AGENTS › 4b; RT safety, bypass, ổn định mọi preset/pot.
4. `extra/wrapper_check.py dsp --juce <JUCE> --save evidence/wrapper.txt`: build, plugin = `Engine`; `gmk.py dsp-stamp --vst3 <.vst3> > evidence/pluginval.txt`; `pluginval --strictness-level 10 --validate <.vst3> >> evidence/pluginval.txt`. Có `CASE_STUDY.md`: ghi `## S4`.
5. Strip: mỗi số hardware (số + nguồn + loại DESIGNER/builder/manual) có 1 test đo; lệch xếp bảng ngưỡng tai trước; kết quả KHỚP/LỆCH/ĐÃ BIẾT/KHÔNG KIỂM ĐƯỢC. Không nói "1:1 hardware" khi còn LỆCH/ĐÃ BIẾT.

## Ra
- Bảng CPU trước/sau, `os-pick`; VST3 sạch warning, `pluginval` PASS.

## Cấm
- Không ghi "xong" khi chưa build VST3 và chạy `pluginval`; không cắt mù khi chưa có `os-pick`.

## Xử lý kẹt
- `audit-4b --f 5000` chỉ trượt Spur/Null (gain, hài BỎ QUA): tới mức làm việc thì tăng `--os`; quá tải thì `os-pick` quyết.
- `os-pick` báo `over`: hoàn tác, tăng `--os`, hoặc mức nó in (ghi Gap).
