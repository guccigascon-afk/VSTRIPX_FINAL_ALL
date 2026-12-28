# S4 — Rút gọn Model sản phẩm (`ROLE: DSP · 4b`)

## Vào
- Oracle DSP đã qua S3 (`null <= -120 dB`, `fails == 0`).

## Bước
- Tool: `gmk.py tools S4`.
- Tùy chọn (out-of-process): `DawDreamer`.
0. `gmk.py os-pick $NL --levels <làm việc>,<ép>` TRƯỚC (`--config` nếu nhiều nấc), `dk bridge` đúng `--os N [--linearize ..]` (ghi `- emit:`), rồi `os-pick --cpu-only --dsp dsp`: CPU stereo cả plugin (`os-pick` tại `NMR <= 0 dB` = thước tối ưu duy nhất; `FAIL > 95%` @ `<= 96 kHz` = cầu chì RT; ghi `%` thực đo & flatness `worst/1kHz`). Bảng→`DECISIONS.md`.
1. Tối ưu (AGENTS›4b), dừng khi lợi CPU `< 5%`. `os-pick` tự bỏ linh kiện không nghe ra.
2. `gmk.py audit-4b $NL --dsp dsp --levels <d1,d2,d3> --f 1000,5000 --neg [--config ..]`: so Oracle 16x (null, gain>0.5dB=SỬA, THD; `--neg` FAIL); 3 mức, ≥1 `THD..PASS`, mọi pot. SAT: `--vfs-in/--vfs-out`; WAV: `--product`.
3. Đo lại CPU cùng máy/`--fs`/`--os`→`DECISIONS.md`; OS, alias, PDC (AGENTS›4b); RT safety, bypass, preset/pot.
4. `extra/wrapper_check.py dsp --juce <JUCE> --save evidence/wrapper.txt` (build=`Engine`); `gmk.py dsp-stamp --vst3 <.vst3> > evidence/pluginval.txt`; `pluginval --strictness-level 10 --validate <.vst3> >> evidence/pluginval.txt`. `CASE_STUDY.md`: ghi `## S4`.
5. Strip: mỗi số HW (số+nguồn+DESIGNER/builder/manual) 1 test; lệch xếp ngưỡng tai; KHỚP/LỆCH/ĐÃ BIẾT/KHÔNG KIỂM ĐƯỢC. Cấm ghi "1:1 hardware" khi còn LỆCH/ĐÃ BIẾT.

## Ra
- Bảng CPU trước/sau, `os-pick`; VST3 sạch warning, `pluginval` PASS.

## Cấm
- Không ghi "xong" khi chưa build VST3+`pluginval`; không cắt mù khi chưa có `os-pick`.

## Xử lý kẹt
- `audit-4b --f 5000` chỉ trượt Spur/Null (gain/hài BỎ QUA): mức làm việc→tăng `--os`; quá tải→`os-pick` quyết.
- `os-pick` báo `over`: hoàn tác, tăng `--os`, hoặc mức nó in (ghi Gap).
