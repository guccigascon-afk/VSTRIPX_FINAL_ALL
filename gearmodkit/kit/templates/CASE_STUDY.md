# Case Study — <Donor> → <Gear đích>

> Không chép lại bảng số của `DECISIONS.md`. Ghi ngắn tư duy, ma sát và chỗ suýt sót ngay ở mỗi stage (hoặc điền khi kết thúc phiên).

## 0. Phiên & Môi trường
- Tester / Vai: <tên, HW | DSP | full | non-IT>
- Môi trường (`gmk.py doctor`): <OS, python, ngspice, g++/MSVC, pluginval — trích evidence/probe_*.txt>
- Mục tiêu 1 câu: <gear đích, donor, tiêu chí đạt>

## S0 — Khởi tạo & Bản đồ linh hồn
- **Tư duy chọn hướng:** <vì sao chọn donor này; phương án khác đã loại>
- **Nguồn tìm & kẹt:** <mấy nguồn mở được, tường chặn 403/login nào, browser/attach có mượt không>
- **Suýt sót / Ma sát kit:** <bước nào dễ quên, cờ CLI hoặc hướng dẫn nào gây nhầm>
- **Tự tin (1–5) & Còn hở:** <điểm 1–5; giả định nào chưa chứng minh>
- **Chốt S0:** <`gmk.py stage check S0` + file/sha chính>

## S1 — Golden Netlist & Gap Triage
- **Độ khớp schematic ↔ netlist:** <bom-diff / netgen / op-compare bắt được lỗi gì hay trơn tru>
- **Tư duy triage Gap:** <gap nào BỎ QUA qua `ac --sens`/`ear`, gap nào phải đào thang 6 bậc>
- **Bất ngờ phần cứng:** <điểm DC/tải/pinout nào khác dự đoán ban đầu>
- **Suýt sót / Ma sát kit:** <lỗi cú pháp `.net`, model `.lib`, hoặc chỗ định điền tay>
- **Tự tin (1–5) & Còn hở:** <điểm 1–5; model UNVERIFIED/PROXY nào đáng lo nhất>
- **Chốt S1:** <`gmk.py stage check S1` + netlist sha8>

## S2 — Vòng Block Mod
- **Móc mạch & Phương án bỏ:** <đã bám vào móc nào; mod nào thử rồi bỏ vì `ear` ra BỎ QUA / SỬA>
- **Nhịp đo tai (`ear`):** <số đo hoặc hành vi nghe quyết định giữ/bỏ block>
- **Suýt sót / Ma sát kit:** <`--set`/`--close`/`--map` có vướng không; bao nhiêu vòng mới lock>
- **Tự tin (1–5) & Còn hở:** <điểm 1–5; block nào chưa có số đích thật (THEORY)>
- **Chốt S2:** <`gmk.py stage check S2` + `ear_*.txt`>

## S3 — Oracle DSP (`4a`)
- **Chênh lệch Mạch vs Oracle:** <`audit-diff` (OP/FR/THD), `audit-mutate` (x/20), `verify-cpp` null/gain/H2..H7>
- **Newton / Hội tụ / Pinout:** <vấn đề ổn định hoặc khác biệt `dk` vs `ngspice` nếu có>
- **Suýt sót / Ma sát kit:** <lỗi `check_sync`, `sync_map`, compiler, hoặc `dk bridge`>
- **Tự tin (1–5) & Còn hở:** <điểm 1–5; gap target-fit nào còn bật>
- **Chốt S3:** <`verify_cpp*` + `dsp/run.py check`>

## S4 — Sản phẩm DSP & Tối ưu CPU (`4b`)
- **Ngân sách & Cắt gì:** <baseline ns/spl → sau tối ưu ns/spl; kỹ thuật nào ăn nhiều CPU nhất mà `ear` BỎ QUA>
- **Chất lượng & Độ phủ:** <`audit-4b` (mức, `15 kHz` aliasing, negative control), build VST3 + `pluginval` strictness 10>
- **Suýt sót / Ma sát kit:** <lệch gain/pha/PDC, `/tmp noexec`, CMake/JUCE trên máy test>
- **Tự tin (1–5) & Còn hở:** <điểm 1–5; điều gì chưa test trên DAW thật>
- **Chốt S4:** <`audit4b*` + `cpu*` + `pluginval*`>

## S5 — Release Gate & Tai người nghe
- **Gate bắt được gì:** <`check --release` từng chặn lỗi nào (STALE, ACCEPT, curve-check, search_log) trước khi xanh>
- **Kiểm chứng S5:** `ear.py` + `os-pick` (NMR ≤ 0 dB) + `pluginval --strictness-level 10`: <NMR dB, kết quả pluginval, file bằng chứng>
- **Chốt S5:** <`check --release` kết luận cuối>

## Tổng kết Beta & Đề xuất sửa Kit (điền cuối phiên)
- **Top 3 ma sát nặng nhất (đối chiếu `gmk.py study digest`):** <1… 2… 3…>
- **Top 3 chỗ suýt sai/sót nếu không có gate/template:** <1… 2… 3…>
- **Phản hồi người test (3 câu):** (1) Cài & khởi động có mượt? (2) Tin tưởng bản DSP tạo ra không? (3) Muốn sửa đúng 1 thứ gì nhất ở bộ kit?
