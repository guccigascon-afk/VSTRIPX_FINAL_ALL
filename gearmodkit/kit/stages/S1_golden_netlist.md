# S1 — Golden Netlist (`ROLE: HW`)

## Vào
- Schematic donor + BOM + bảng chân + `DECISIONS.md`.

## Bước
- Tool: `gmk.py tools S1`.
1. Dựng `netlist/<MÁY>_R1.net` đúng `.section <BOARD> 1` và pin. Gate `- schematic: <id>` = bản vẽ đã đọc; không có: `NONE <lý do>`, cấm phát hành.
   - `XFMR a:b` là tỉ số **mỗi cuộn** (`P*`/`S*`). Partslist hay ghi tỉ số tổng (2 cuộn nối tiếp, sơ cấp song song → `1:1`). Kiểm `spice ac` trước/sau biến áp.
2. `python3 -I <kit>/tools/extra/s1_check.py`:
   - `bom-parse <partslist> -o BOM.csv` (soát dòng `not read`); `bom-diff <net> BOM.csv --board <B> [--allow ..] [--ignore-file ..]`
   - Đọc ảnh schematic 2 lần độc lập, `netgen-lvs` 2 `.net`: phải ra `Circuits match uniquely.`
   - `op-compare <net> <tp.tsv> --models <lib> --map <map.tsv>` (rail tự gõ = `FIXTURE`, không tính)
3. Triage `## Gap`: `gmk.py spice ac <net> ... --sens 20%`, `spice thd` + `ear a.csv b.csv`. Dưới Bỏ qua → đóng; UNVERIFIED dưới ngưỡng ghi `D2 <MODEL> UNVERIFIED: dưới ngưỡng (<lệnh>, <số>)`; nghe ra → thang 7 bậc, `fit_curve.py`.
4. Model nghe ra `* gmk: VERIFIED` chưa có đường cong: `gmk.py curve-check <lib> <MODEL> <data.csv> --kind diode|zener|bjt|jfet|triode [--pol N|P]` (lệch >10% → `fit_curve.py` hoặc `UNVERIFIED`; CSV cần `# src=<id> page=<p> method=table` mới gắn `VERIFIED`, đồ thị: `method=plot tool=<tên>`, giữ `UNVERIFIED`).
5. `gmk.py lock <net> --root <Project>`.

## Ra
- `netlist/<MÁY>_R1.net` đã lock; `bom-diff`, `op-compare` PASS, netgen khớp (`--allow` có lý do); gap mở ghi bậc thang; `gmk.py stage check S1` PASS.

## Cấm
- Không sửa DSP; không giữ `SHADOW` hay node hở; không đóng gap nghe ra khi chưa chạy `ear`.

## Xử lý kẹt
- Số trên đồ thị: `kit/TOOLS.md` → CSV → `targets.tsv`/`fit_curve.py`.
- Lệch `op-compare`: kiểm `V+`/`V-` ở `sync_map.tsv` hoặc `--mode spice`. Thiếu `.model`: `audio_std.lib`/`fit_curve.py`.
