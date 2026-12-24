# S0 — Khởi tạo & Bản đồ linh hồn (`ROLE: HW`)

## Vào
- Gear đích + phạm vi đo/âm thanh.

## Bước
- Tool: `gmk.py tools S0`.
1. `gmk.py doctor` (cài đủ thứ nó in), rồi `gmk.py init <P> --name <Tên> --code <Mã4> --comp-base` (tạo `DECISIONS.md`, `sync_map.tsv`, `sources/`, `netlist/`, `spice/`, `results/`, `dsp/`). **Bắt buộc `--comp-base` cho MỌI gear** khi dùng `dk bridge`.
2. Sound Brief 5 dòng + **Bản đồ linh hồn** trong `DECISIONS.md` trước bảng Gap (vd: `Ấm bậc 2, nén mượt +4 dBu.`).
3. Chọn donor; mỗi tài liệu sơ cấp: `gmk.py sources add <id> <file> --page <N> --note "<mô tả>" --root <P>`. Bản vẽ mạch: thêm `--drawing`. Chỉ có chữ trích của máy tìm kiếm / kể lại: `--excerpt` (không bao giờ `VERIFIED`).
4. `gmk.py sources check --root <P>`. `--release` cần `search_log.tsv` 8 lớp (`repo`, `project`, `designer-forum`, `build-thread`, `bench`, `patent`, `datasheet`, `web`); chạy `gmk.py sources plan`. Không có → `NOT_FOUND`; chặn 2 URL → qua (`project` bỏ qua nếu không có file dự án).
   **4-hop** (URL gốc sạch, **cấm** `google.com/search`):
   - H1 gear/schematic: `groupdiy.com`, `schematicheaven.net`.
   - H2 forum/repo: `github.com`, `diystompboxes.com`.
   - H3 linh kiện/SPICE: `ti.com`, `onsemi.com`, `frank.pocnet.net`, `jensen-transformers.com`.
   - H4 đo/patent: `hsu-hh.de`, `dos4ever.com`, `patents.google.com`.
5. Strip: ghi kiến trúc ghép + sai lệch vào `DECISIONS.md`. `unzip -l` mọi zip trong repo/`donors/`.

## Ra
- `DECISIONS.md` có Sound Brief, Bản đồ linh hồn; `sources/manifest.tsv` hợp lệ; `gmk.py stage check S0` PASS.

## Cấm
- Không viết DSP; không bịa trị số/`.model` (thiếu ghi `## Gap`); không `VERIFIED` cho link chưa có PDF/capture.

## Xử lý kẹt
- Chặn web: `gmk.py sources fetch <class> <url> --quote "…"`; nếu BLOCKED: `sources attach <class> <url> --text F --shot PNG --quote "…"`. Thiếu số: sang S1 kiểm độ nhạy.
