# S1 — Golden Netlist (`ROLE: HW`)

## Vào
- Schematic + BOM + `DECISIONS.md`.

## Bước
- Tool: `gmk.py tools S1`.
- Tùy chọn (out-of-process, S1/S2): `universal-netlist`.
1. Dựng `netlist/<MÁY>_R1.net` đúng `.section <BOARD> 1` và pin. Gate `- schematic: <id>` = bản vẽ đã đọc (`--drawing`); không có: `NONE <lý do>`, cấm phát hành.
   - `XFMR a:b` là tỉ số **mỗi cuộn** (`P*`/`S*`). Partslist ghi tổng. Kiểm bằng `spice ac`.
2. `python3 -I <kit>/tools/extra/s1_check.py`:
   - `bom-parse <partslist> -o sources/BOM.csv`, soát `not read`, `gmk.py sources plan` (theo linh kiện, `- family:`); mở bản cũ, tìm đồ thị
   - `bom-diff <net> BOM.csv [--allow ..] [--ignore-file ..]`, cờ ở Gate `- bom_args:`
   - Đọc lần 2: `read2` (`EYE`), `lvs <net> <lần 2.net> --save evidence/netgen.txt`
   - `op-compare <net> <tp.tsv> --models .. --map ..` (rail tự gõ: bỏ), Gate `- op_args:`
3. Triage `## Gap`: `gmk.py spice ac <net> ... --sens 20%`, `spice thd` + `ear a.csv b.csv`. Dưới ngưỡng Bỏ qua → đóng (`D2 <MODEL> UNVERIFIED: dưới ngưỡng (<lệnh>, <số>)`); nghe ra → thang 7 bậc, `fit_curve.py`.
4. Model nghe ra `* gmk: VERIFIED` thiếu đường cong: `gmk.py curve-check <lib> <MODEL> <data.csv> --kind diode|zener|bjt|jfet|triode [--pol N|P]` (>10% → `fit_curve.py`; CSV cần `# src=<id> page=<p> method=table`, đồ thị: `method=plot tool=<tên>`, thiếu `tool=`=FAIL→`UNVERIFIED`).
5. `gmk.py lock <net> --root <Project>`.

## Ra
- `netlist/<MÁY>_R1.net` đã lock; `bom-diff`, `op-compare` PASS, netgen khớp (`--allow` có lý do); gap mở ghi bậc thang; `stage check S1` PASS.

## Cấm
- Không sửa DSP; không giữ `SHADOW` hay node hở; không đóng gap nghe ra khi chưa `ear`.

## Xử lý kẹt
- Số đồ thị: `kit/TOOLS.md` → CSV.
- Lệch `op-compare`: `V+`/`V-` ở `sync_map.tsv`, `--mode spice`. Thiếu `.model`: `audio_std.lib`/`fit_curve.py`; `.cir`: `check_deck.py`.
