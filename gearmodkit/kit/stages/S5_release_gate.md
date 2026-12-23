# S5 — Gate & Chốt phát hành (`ROLE: Gate`)

## Vào
- Project hoàn chỉnh sau S0–S4.

## Bước
- Trước khi viết mã hoặc đọc bằng mắt: `gmk.py tools S5` (hoặc `gmk.py tools <việc>`).
1. `gmk.py check --root <Project> --release`: thêm cấm PROXY, PLACEHOLDER, thiếu `dsp:`, ô `<…>` ở block cuối. Block Gate cuối phải trích file không rỗng khớp `verify_cpp*`, `audit4b*`, `cpu*` (và `pluginval*` nếu trích `.vst3`). Verdict trong file (`=> FAIL`, `=> SỬA`, `NOT RUN`, `rc=1`, compile FAIL) chặn, trừ khi DECISIONS có `ACCEPT <file> sha256=<8 hex>: <lý do>`. Gate không build: bước 3 bắt buộc. `verify_cpp*`, `audit4b*`, `cpu*` phải mang dòng `# dsp sha256 <file>=<8 hex> …` của các file Gate `dsp_src:` + `lib:` (`audit-4b`, `dk verify-cpp` tự ghi; `cpu*` chạy tay: `gmk.py dsp-stamp`); DSP đổi sau evidence → `FAIL STALE`, chạy lại tool (không ACCEPT, không sửa stamp tay).
2. `gmk.py sources check --root <Project>`.
3. Sau lần sửa DSP cuối: `dk verify-cpp ... --oracle-spice` PASS, `python3 dsp/run.py check` 5/5, `audit-4b` bản sản phẩm ≥ 3 mức PASS + 1 negative control FAIL (nếu Gate có `targets:`, thêm `anchor*.txt` PASS).
4. Rà `DECISIONS.md`: bảng Netlist khớp sha `.net` cuối; không còn `SHADOW`, `UNREADABLE`, `AMBIGUOUS`; mỗi gap mở ghi bậc thang đã đi (người kiểm). Nếu có `CASE_STUDY.md`, chạy `gmk.py study digest --root <Project>` để rà ma sát + tổng kết. Báo xong theo AGENTS.
5. `gmk.py freeze --root <Project>`: tự chạy lại bằng chứng, phải ra `=> FROZEN`.

## Ra
- `check --release` `=> PASS` (exit `0`) cùng các bước 2–3 PASS; `pluginval` PASS nếu có plugin.

## Cấm
- Không sửa tay `MANIFEST`, không bỏ qua dòng `FAIL`; không nói "giống máy thật" hay "sẵn sàng phát hành" khi thiếu số đo.

## Xử lý kẹt
- `netlist changed after lock`: xem diff, `gmk.py lock <net>` nếu thay đổi đã duyệt.
- `SHADOW` / `mismatch`: chạy lại `gen_consts.py` / `dk emit` từ đúng netlist đã chốt.
