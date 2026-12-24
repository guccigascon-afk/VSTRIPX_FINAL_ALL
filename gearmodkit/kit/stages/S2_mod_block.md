# S2 — Vòng Block Mod (`ROLE: HW · <block>`)

## Vào
- Netlist đã lock từ S1, `sync_map.tsv`, `<lib>`; đích nghe được của block (Sound Brief).

## Bước
- Tìm tool trước: `gmk.py tools S2`.
1. Tính tay (`đích ← thay đổi`, node, lý do). Độ nhạy: `gmk.py ac <net_old> --in <IN> --out <OUT> --board <B> [--map <map>] [--set <S>] --sens 5%`.
2. Baseline trước khi sửa: tuyến tính `gmk.py ac <net_old> ... --csv pre.csv` (thêm `--close REF:A-B` nếu có phần tử OPEN trên đường tín hiệu, hoặc `--allow-open` nếu chủ đích bỏ qua phần tử phi tuyến/tích cực khi chỉ kiểm phần thụ động); phi tuyến/compressor `dk thd` hoặc `spice thd` (+ `dk gr`/`spice gr`) → `pre_nl.csv`.
3. Sửa đúng block đang làm sang `<net_new>`, chạy lại bước 2 → `post.csv` / `post_nl.csv`.
4. `gmk.py ear pre.csv post.csv > ear_<block>.txt` (nghe ra mới giữ).
5. Đạt thì `gmk.py lock <net_new> --root <Project>`, ghi Lý do + Kết quả vào `DECISIONS.md` (và mục `## S2` trong `CASE_STUDY.md` nếu có).

- Không mod: khai `- mod: none` ở Gate.

## Ra
- `<net_new>` đã lock, `ear_<block>.txt`, bảng Netlist/Block đủ Lý do + Kết quả + nhãn bằng chứng; `gmk.py stage check S2` PASS.

## Cấm
- Không sửa nhiều block cùng lúc; quá 2 lần thử thì dừng, ghi `## Gap` (AGENTS › S2).

## Xử lý kẹt
- `ac` báo node không tới `--out`: kiểm `--set`, hoặc `--close` nối tạm phần tử OPEN. `ear` ra `BỎ QUA`: kiểm mức drive/headroom (`0 VU`) hoặc bỏ mod.
