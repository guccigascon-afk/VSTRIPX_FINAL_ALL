# S4 — Rút gọn Model sản phẩm (`ROLE: DSP · 4b`)

## Vào
- Oracle DSP đã qua S3 (`null <= -120 dB`, `fails == 0`).

## Bước
- Tool: `gmk.py tools S4`.
- Tùy chọn (out-of-process, S4): `DawDreamer`.
0. `gmk.py os-pick $NL --levels <làm việc>,<ép mạnh nhất>` TRƯỚC (nhiều nấc: `--config`), `dk bridge` đúng `--os N [--linearize ..]` nó in (ghi vào `- emit:`), rồi `os-pick --cpu-only --dsp dsp`: CPU **stereo cả plugin** (`os-pick` tại `NMR <= 0 dB` là thước đo tối ưu duy nhất; `FAIL > 95%` @ `<= 96 kHz` chỉ là cầu chì chống dropout/xrun RT, không phải chuẩn chất lượng; báo cáo `%` thực đo và flatness `worst/1kHz`). Bảng CPU→`DECISIONS.md`.
1. Tối ưu theo AGENTS › 4b, dừng khi lợi CPU `< 5%`. `os-pick` đã tự bỏ linh kiện không nghe ra.
2. `gmk.py audit-4b $NL --dsp dsp --levels <d1,d2,d3> --f 1000,5000 --neg [--config ..]`: so Oracle 16x (null, gain >0.5 dB=SỬA, THD; `--neg` FAIL). 3 mức, 1 mức `THD .. PASS`; lặp lại, mọi pot khác chỗ. SAT: `--vfs-in/--vfs-out`; WAV: `--product`.
3. Đo lại CPU cùng máy/`--fs`/`--os`→`DECISIONS.md`. OS, alias, PDC (AGENTS›4b); RT safety, bypass, ổn định mọi preset/pot.
4. `extra/wrapper_check.py dsp --juce <JUCE> --save evidence/wrapper.txt`: build, plugin = `Engine`; `gmk.py dsp-stamp --vst3 <.vst3> > evidence/pluginval.txt`; `pluginval --strictness-level 10 --validate <.vst3> >> evidence/pluginval.txt`. Có `CASE_STUDY.md`: ghi `## S4`.
5. Strip: mỗi số HW (số+nguồn+DESIGNER/builder/manual) có 1 test; lệch xếp ngưỡng tai trước; KHỚP/LỆCH/ĐÃ BIẾT/KHÔNG KIỂM ĐƯỢC. Không nói "1:1 hardware" khi còn LỆCH/ĐÃ BIẾT.

## Ra
- Bảng CPU trước/sau, `os-pick`; VST3 sạch warning, `pluginval` PASS.

## Cấm
- Không ghi "xong" khi chưa build VST3 và chạy `pluginval`; không cắt mù khi chưa có `os-pick`.

## Xử lý kẹt
- `audit-4b --f 5000` chỉ trượt Spur/Null (gain, hài BỎ QUA): tới mức làm việc thì tăng `--os`; quá tải thì `os-pick` quyết.
- `os-pick` báo `over`: hoàn tác, tăng `--os`, hoặc mức nó in (ghi Gap).
