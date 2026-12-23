# S0 — Khởi tạo Project & Bản đồ linh hồn (`ROLE: HW · Mở đầu`)

## Vào
- Gear đích + phạm vi đo/âm thanh.

## Bước
- Trước khi viết mã hoặc đọc bằng mắt: `gmk.py tools S0` (hoặc `gmk.py tools <việc>`).
1. `gmk.py init <Project> --name <Tên> --code <Mã4KýTự> --comp-base` (tạo `DECISIONS.md`, `sync_map.tsv`, `sources/manifest.tsv`, `sources/search_log.tsv`, `netlist/`, `spice/`, `results/`, `dsp/`).
2. Sound Brief 5 dòng cạnh đích đo trong `DECISIONS.md`; **Bản đồ linh hồn** (AGENTS › HW) **trước** bảng Gap.
   Ví dụ: `Ấm nhẹ bậc 2 ở dải thấp, nén mượt từ +4 dBu, không bệt transient.`
3. Chọn donor có schematic; mỗi tài liệu sơ cấp: `gmk.py sources add <id> <file> --page <N> --note "<mô tả>" --root <Project>`.
4. `gmk.py sources check --root <Project>`. 
   `--release` đòi `search_log.tsv` 7 lớp (repo, designer-forum, build-thread, bench, patent, datasheet, web): `gmk.py sources plan` in từng lệnh (tìm theo LINH KIỆN; nguồn đã mở: lấy HẾT loại số, gồm méo; ghi đúng mã được đo); mở mà không có thì `NOT_FOUND`; web chặn `sources fetch` ở 2 URL khác nhau thì lớp đó qua.
5. Strip (nhiều gear): ghi kiến trúc ghép, mỗi chỗ lai = SAI LỆCH ĐÃ BIẾT vào `DECISIONS.md`. Trước khi ghi "không có dữ liệu": `unzip -l` mọi zip trong repo và `donors/`, ghi số file đã mở.

## Ra
- `DECISIONS.md` có Sound Brief, Bản đồ linh hồn; `sources/manifest.tsv` hợp lệ (`VERIFIED` cần `kind=file` + `page`); `gmk.py stage check S0` PASS.

## Cấm
- Không viết DSP; không bịa trị số hay `.model` (thiếu nguồn ghi `## Gap`); không `VERIFIED` cho link chưa có PDF/capture đối chiếu.

## Xử lý kẹt
- Web chặn (403/000): `gmk.py sources fetch <class> <url> --quote "câu nguyên văn"`. BLOCKED thì mở browser: `sources attach <class> <url> --text F --shot PNG --quote "…"`. Audit từ chối trang agent đọc web hoặc chép tay. Thiếu số liệu linh kiện: sang S1, kiểm độ nhạy trước khi đào.
