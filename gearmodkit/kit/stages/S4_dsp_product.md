# S4 — Rút gọn Model sản phẩm (`ROLE: DSP · 4b`)

## Vào
- Oracle DSP đã qua S3 (`null <= -120 dB`, `fails == 0`).

## Bước
0. Baseline Oracle (DK C++, không phải phần cứng): `gmk.py dk verify-cpp <net> ... --fs 48000|96000|192000 --os <N> --bench-sec 0.5`, mỗi `--fs` một lần, lấy dòng `CPU` (ns/spl, `% @fs`, `x RT`, `newton`). Chốt ngân sách với người dùng; bảng CPU vào `DECISIONS.md`, output lưu `cpu*.txt`.
1. Tối ưu theo AGENTS › 4b, dừng khi lợi CPU `< 5%`: trùng bit (gộp hằng số, precompute ma trận); dưới ngưỡng tai (`--linearize REF,...`, `gmk.py ear oracle.wav product.wav --null <ngưỡng>`); vùng GHI: `abx make` / `abx score` (`>= 12/16`).
2. `gmk.py audit-4b $NL --dsp dsp --levels <d1,d2,d3> [--params '{"drive":0}']`: render qua `Engine` plugin (bù PDC), so Oracle 8x: null, gain tuyệt đối (> 0.5 dB = SỬA), THD; thêm 1 negative control FAIL (`--params '{"output":1}'`). SAT base: `--vfs-in/--vfs-out`; WAV ngoài: `--product`.
3. Đo lại CPU cùng máy/`--fs`/`--os`; bảng trước/sau vào `DECISIONS.md`. Oversampling, aliasing, PDC theo AGENTS › 4b; RT safety, bypass, ổn định mọi preset/pot.
4. Build VST3/AU, `pluginval` (strictness 10, như gate). (Nếu có `CASE_STUDY.md`, ghi ngắn mục `## S4`.)
5. Strip: mỗi số hardware (số + nguồn + loại DESIGNER/builder/manual) có 1 test đo; lệch xếp bảng ngưỡng tai trước; kết quả KHỚP/LỆCH/ĐÃ BIẾT/KHÔNG KIỂM ĐƯỢC. Không nói "1:1 hardware" khi còn LỆCH/ĐÃ BIẾT.

## Ra
- Bảng CPU trước/sau, `ear --null` / `abx`; VST3 sạch warning, `pluginval` PASS.

## Cấm
- Không ghi "xong" khi chưa build VST3 và chạy `pluginval`; không cắt mù khi chưa có `ear`/`abx`.

## Xử lý kẹt
- Aliasing cao ở `15 kHz`: tăng `--os` hoặc lọc quanh khâu phi tuyến. `abx` nghe ra: hoàn tác bước đó hoặc tăng Newton/`--os`.
