# S1 — Golden Netlist & Kiểm chứng phần cứng (`ROLE: HW`)

## Vào
- Schematic donor + BOM + bảng chân + `DECISIONS.md` từ S0.

## Bước
1. Dựng `netlist/<MÁY>_R1.net` đúng `.section <BOARD> 1` và pin.
   - `XFMR a:b` là tỉ số **mỗi cuộn** (mỗi cặp `P*`/`S*` là một cuộn). Partslist thường ghi tỉ số **tổng**: thứ cấp 2 cuộn nối tiếp + sơ cấp song song, tổng 1:2 → khai `1:1`. Đối chiếu bằng `spice ac` một điểm trước/sau biến áp (TS500 T2 từng sai).
2. Đối chiếu bằng `python3 -I <kit>/tools/extra/s1_check.py`:
   - `bom-diff <net> <BOM.csv> --board <B> [--allow REF:NET=BOM,..] [--ignore REF,..]`
   - `wire-diff <net> <groups.txt> --board <B> [--pins PINS.csv] [--modes MODES.tsv]`
   - `op-compare <net> <tp.tsv> --mode dk --models <lib> --map <map.tsv>`
3. Triage `## Gap` (AGENTS › linh kiện thiếu dữ liệu): `gmk.py ac <net> ... --sens 20%` hoặc `spice thd` + `ear a.csv b.csv`. Dưới Bỏ qua → đóng; UNVERIFIED dưới ngưỡng ghi `D2 <MODEL> UNVERIFIED: dưới ngưỡng (<lệnh>, <số>)`; nghe ra → thang 6 bậc, `fit_curve.py`.
4. Model nghe ra mà `* gmk: VERIFIED` chưa có đường cong: `gmk.py curve-check <lib> <MODEL> <data.csv> --kind diode|zener|bjt|jfet|triode [--pol N|P]` (lệch > 10% thì `fit_curve.py` hoặc hạ `UNVERIFIED`; CSV cần dòng đầu `# src=<id> page=<p> method=table` để được gắn `VERIFIED`, đọc từ đồ thị ghi `method=plot` và giữ `UNVERIFIED`).
5. `gmk.py lock <net> --root <Project>`.

## Ra
- `netlist/<MÁY>_R1.net` đã lock (sha trong `DECISIONS.md`); `bom-diff`, `wire-diff`, `op-compare` PASS (`--allow` ghi lý do); gap mở ghi bậc thang đã đi; `gmk.py stage check S1` PASS.

## Cấm
- Không sửa DSP; không giữ `SHADOW` hay node hở không rõ nguyên nhân; không đóng gap nghe được khi chưa chạy `ear`.

## Xử lý kẹt
- Số trong đồ thị: skill `pdf-reading` xuất ảnh, đọc ra CSV → `targets.tsv` hoặc `fit_curve.py`.
- Lệch `op-compare`: kiểm `V+`/`V-` trong `sync_map.tsv`, hoặc `--mode spice`. Thiếu `.model`: `audio_std.lib` hoặc `fit_curve.py`.
