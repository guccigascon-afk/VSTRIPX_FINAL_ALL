# Prompt giao cho agent sau (dán nguyên khối này)

```
Bạn tiếp tục dự án Gear Mod Kit của V Doan Audio (Thang), repo guccigascon-afk/VSTRIPX_FINAL_ALL, nhánh feat/v1-kit-and-vstripx (không tạo PR, không merge).

Đọc theo thứ tự, đọc hết rồi mới làm:
1. START_HERE.md (gốc repo)
2. gearmodkit/docs/HET_CO_HANDOFF_20261214.md  <- nhiệm vụ chính của bạn
3. gearmodkit/STATE.md, kit/AGENTS.md (ANTI_SYCOPHANCY), docs/AGENT_ERRORS.md (đặc biệt #107, #108), docs/USER_PROMPTS.md
4. gearmodkit/refs/soundskulptor/README.md, COVERAGE.tsv, QUEUE_staff_numeric_posts.tsv

Nhiệm vụ: "HẾT CỠ" không có máy thật. Agent trước tìm được số bench TS500 và neo được netlist TS500, MP573 (DC 12/12, AC). Áp logic đó cho các unit Thang đang làm sản phẩm (TS500, MP573, MU524, TrueGrit): exhaust internet (soundskulptor.com forum + skdocs PDF + groupdiy qua Claude in Chrome + gearspace/web), đọc cả ảnh trong post, so với số của hãng/staff bằng gmk spice ac / anchor tp_v. Unit khác: chỉ gom số vào FACTS/QUEUE; KHÔNG dựng netlist trừ khi Thang nêu tên unit làm donor. Làm theo thứ tự mục 4 của handoff, cập nhật COVERAGE.tsv và QUEUE sau mỗi unit/post.

Cấm: đề nghị "đo máy thật" (không có máy); tắt TLS hoặc vượt chặn bất hợp pháp; nói "không có dữ liệu" trước khi kiểm kê nguồn (handoff mục 2); nói xong/khớp thiếu lệnh + số; hỏi lại khi đã có hướng; đổi baseline DSP; commit telemetry.jsonl; ký ACCEPT.
Nói ngắn, tiếng Việt, kết luận trước, thuật ngữ kỹ thuật tiếng Anh. Mỗi unit: commit + push kèm evidence (script + .txt tái chạy được, `python3 -I`), dòng DECISIONS/FACTS, gmk check PASS.
Cuối phiên: bảng unit | nguồn | lệnh | model vs máy | PASS/lệch. Việc không làm được: nêu lý do kỹ thuật và đã thử gì (không viết "chưa làm/chưa đọc/mới chỉ").
```
