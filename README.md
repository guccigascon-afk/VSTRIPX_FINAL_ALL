# V-STRIP X — final package for review

Mục tiêu: strip analog-modeling (C++/JUCE/VST3) ghép từ donor: MP573 (DK) -> TGL Levels (LA502/MU524 dynamics, SC filter) -> TS500 (Drive, POST) -> output. Dựng bằng Gear Mod Kit (gmk).

## Trạng thái thật (r4b)
- **Mục tiêu CPU CHƯA đạt.** r4b trên MSVC: ~28% CPU ở 48 kHz nominal, ~95% khi nóng.
- **Chưa ai nghe** (chưa ABX/nghe thử bản r4/r4b). Bản r3 nghe thử trên Ableton: saturation yếu, có artifact số.
- **Chưa kiểm chéo chuỗi ghép** (MP573 -> TGL -> TS500 end-to-end).
- Bước giảm CPU của MP573 chưa chạy (gate kit cho phép bỏ qua).
- Nhánh `feat/vstripx-r5-gmk-0.16.1` chứa công việc r5/gmk 0.16.1 do người khác đẩy, chưa review; `main` chỉ có gói r4b.

## Thứ tự đọc cho reviewer
1. `AUDIT_HANDOFF.md` (khối cập nhật r4b)
2. `vstripx/x/r4/STATUS_FINAL.md`
3. `vstripx/x/r4/DECISIONS_r4b.md`
4. `AUDIT_REPORT.md`
Sau đó: `vstripx/PLAN_VSTRIPX_v4_LOCK.md`, `vstripx/x/DECISIONS_X.md`, `vstripx/work/CASE_STUDY.md`.

## Cấu trúc
- `gmk/` — Gear Mod Kit 0.15.3 (full/slim zip, patch, changelog)
- `vstripx/x/` — các bản build X (r1–r4b: `*_src.zip`, `*_linux_vst3.zip`), `r4/` có patch và evidence
- `vstripx/work/`, `vstripx/pc_mirror/` — netlist MP573, báo cáo, nguồn bằng chứng, DSP MP573DK
- Zip nguồn/binary lớn nhất ~19 MB; không có file >100 MB nên không dùng LFS. Binary Windows (MSVC) không nằm trong repo.

## Clone
`git clone https://github.com/guccigascon-afk/vstripx_final_all`
