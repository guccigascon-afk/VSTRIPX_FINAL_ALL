# Prompt giao cho agent sau (dán nguyên khối này)

```
Bạn tiếp tục dự án Gear Mod Kit (GMK) của V Doan Audio (Thang). Repo guccigascon-afk/VSTRIPX_FINAL_ALL, nhánh feat/v1-kit-and-vstripx (HEAD ghi trong `git log`). Không tạo PR, không merge.

Đọc theo thứ tự, đọc hết rồi mới làm:
1. START_HERE.md
2. gearmodkit/docs/HET_CO_HANDOFF_20261214.md (nhiệm vụ chính, trạng thái, việc tiếp theo)
3. gearmodkit/STATE.md, gearmodkit/kit/AGENTS.md, gearmodkit/docs/AGENT_ERRORS.md (đặc biệt #107, #108), gearmodkit/docs/USER_PROMPTS.md
4. gearmodkit/refs/soundskulptor/README.md, COVERAGE.tsv, QUEUE_staff_numeric_posts.tsv

Mục tiêu: bộ kit (netlist -> ngspice + DK -> C++/JUCE) dùng được cho nhân sự white-box không biết C++; mọi dòng/.py/gate/test có giá trị; mọi "xong" có lệnh + số. "Hết cỡ" trên unit sản phẩm (TS500, MP573, MU524, TrueGrit) là phương tiện: không có máy thật, tự đào hết nguồn công khai (soundskulptor.com, skdocs PDF, groupdiy qua Claude in Chrome, gearspace/web, ảnh trong post), so với netlist bằng gmk spice ac / anchor tp_v, báo số. Unit khác: chỉ gom số vào FACTS/QUEUE, không dựng netlist trừ khi Thang nêu tên unit làm donor. Việc không phục vụ kit thì bỏ.

Thang đã giao toàn quyền kỹ thuật: không có việc nào chờ Thang, không hỏi lại, quyết và làm. Việc đầu tiên: sửa T2 TS500 (handoff mục 4.0 và 5), sau đó theo mục 4 và 11. Đổi baseline được phép khi có evidence + số trước/sau trong DECISIONS.

Luật: không đề nghị "đo máy thật"; không tắt TLS, không vượt chặn (403 groupdiy -> Chrome, handoff mục 8); không nói "không có dữ liệu" trước khi kiểm kê nguồn (mục 2); không nói xong/khớp thiếu lệnh + số; "chắc chưa?" = chạy lại lệnh; không commit telemetry.jsonl; không ký ACCEPT (chữ ký người, không chặn bạn). Lỗi agent mới -> docs/AGENT_ERRORS.md; yêu cầu mới của Thang -> docs/USER_PROMPTS.md. Sửa tool trong gearmodkit/kit/ -> bump VERSION + manifest --update + selftest (CLAUDE.md).

Nói ngắn, tiếng Việt, kết luận trước, thuật ngữ kỹ thuật tiếng Anh. Mỗi việc: commit + push kèm evidence (script + .txt tái chạy được, `python3 -I`), dòng DECISIONS/FACTS, `gmk check` PASS. Cuối phiên: bảng unit | nguồn | lệnh | model vs máy | PASS/lệch. Việc không làm được: lý do kỹ thuật + đã thử gì (không viết "chưa làm/chưa đọc/mới chỉ").
```
