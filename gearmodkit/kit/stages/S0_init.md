# S0 — Khởi tạo Project & Bản đồ linh hồn (`ROLE: HW · Mở đầu`)

## Vào
- Gear đích + phạm vi đo/âm thanh.

## Bước
1. `gmk.py init <Project> --name <Tên> --code <Mã4KýTự> --comp-base` (tạo `DECISIONS.md`, `CASE_STUDY.md`, `sync_map.tsv`, `sources/manifest.tsv`, `sources/search_log.tsv`, `netlist/`, `spice/`, `results/`, `dsp/`).
2. Sound Brief 5 dòng cạnh đích đo trong `DECISIONS.md`; **Bản đồ linh hồn** (AGENTS › HW) **trước** bảng Gap.
   Ví dụ mẫu ngắn cho `## Đích và cách đo`:
   - `Tham chiếu`: `manual GearX p.4 + review AP bench`
   - `Sound brief`: `Ấm nhẹ bậc 2 ở dải thấp, nén mượt ở +4 dBu trở lên, giữ độ mở high-end > 15 kHz, bypass không đổi mức, không bệt transient trống.`
3. Chọn donor có schematic; mỗi tài liệu sơ cấp: `gmk.py sources add <id> <file> --page <N> --note "<mô tả>" --root <Project>`.
4. `gmk.py sources check --root <Project>`. (Nếu beta test có `CASE_STUDY.md`, ghi ngắn mục `## 0` & `## S0` khi xong bước.)
   `check --release` đòi `sources/search_log.tsv` đủ 8 lớp: repo, project, designer-forum, build-thread, bench, patent, datasheet, web. Làm ngay từ S0: `gmk.py sources plan --root <Project>` in lệnh cho từng lớp (`sources grep` cho repo, `sources fetch`/`attach` cho trang web, `sources log` cho project). Lớp không có gì thì ghi `NOT_FOUND` kèm trang đã mở.
5. Strip (nhiều gear): ghi kiến trúc ghép, mỗi chỗ lai = SAI LỆCH ĐÃ BIẾT vào `DECISIONS.md`. Trước khi ghi "không có dữ liệu": `unzip -l` mọi zip trong repo và `donors/`, ghi số file đã mở.

## Ra
- `DECISIONS.md` có Sound Brief, Bản đồ linh hồn; `sources/manifest.tsv` hợp lệ (`VERIFIED` cần `kind=file` + `page`); `gmk.py stage check S0` PASS.

## Cấm
- Không viết DSP; không bịa trị số hay `.model` (thiếu nguồn ghi `## Gap`); không `VERIFIED` cho link chưa có PDF/capture đối chiếu.

## Xử lý kẹt
- Web chặn (403/000): `gmk.py sources fetch <class> <url> --quote "câu nguyên văn"`. BLOCKED thì mở browser: `sources attach <class> <url> --text F --shot PNG --quote "…"`. Audit từ chối tool=WebFetch/manual. Thiếu số liệu linh kiện: sang S1, kiểm độ nhạy trước khi đào.
