# S1 — Golden Netlist & Kiểm chứng phần cứng (`ROLE: HW`)

## Vào
- Schematic donor + BOM + bảng chân + `DECISIONS.md` từ S0.

## Bước
1. Dựng `netlist/<MÁY>_R1.net` đúng `.section <BOARD> 1` và pin.
   - `XFMR a:b` là tỉ số **mỗi cuộn** (`P*`/`S*`). Partslist hay ghi tỉ số tổng (vd 2 cuộn nối tiếp, sơ cấp song song → `1:1`). Kiểm `spice ac` trước/sau biến áp.
2. Chạy `python3 -I <kit>/tools/extra/s1_check.py`:
   - `bom-diff <net> <BOM.csv> --board <B> [--allow REF:NET=BOM,..] [--ignore REF,..]`
   - Đọc ảnh schematic hai lần độc lập (lần hai không nhìn bản một) thành hai file `.net`, so bằng netgen: `netgen-lvs -batch lvs "a.spice top" "b.spice top" setup.tcl out.txt -blackbox`. Phải có `Result: Circuits match uniquely.`; cách đổi `.net` sang SPICE ở `kit/TOOLS.md`.
   - `op-compare <net> <tp.tsv> --mode dk --models <lib> --map <map.tsv>`
3. Triage `## Gap` (AGENTS): `gmk.py ac <net> ... --sens 20%` hoặc `spice thd` + `ear a.csv b.csv`. Dưới Bỏ qua → đóng; UNVERIFIED dưới ngưỡng ghi `D2 <MODEL> UNVERIFIED: dưới ngưỡng (<lệnh>, <số>)`; nghe ra → thang 6 bậc, `fit_curve.py`.
4. Model nghe ra `* gmk: VERIFIED` chưa có đường cong: `gmk.py curve-check <lib> <MODEL> <data.csv> --kind diode|zener|bjt|jfet|triode [--pol N|P]` (lệch >10% → `fit_curve.py` hoặc `UNVERIFIED`; CSV cần `# src=<id> page=<p> method=table` mới gắn `VERIFIED`, từ đồ thị ghi `method=plot tool=<tên>`, thiếu `tool=` là FAIL, giữ `UNVERIFIED`).
5. `gmk.py lock <net> --root <Project>`.

## Ra
- `netlist/<MÁY>_R1.net` đã lock (sha ở `DECISIONS.md`); `bom-diff`, `op-compare` PASS, netgen `match uniquely` (`--allow` có lý do); gap mở ghi bậc thang; `gmk.py stage check S1` PASS.

## Cấm
- Không sửa DSP; không giữ `SHADOW` hay node hở; không đóng gap nghe ra khi chưa chạy `ear`.

## Xử lý kẹt
- Số đồ thị: chạy tool số hóa ở `kit/TOOLS.md` → CSV → `targets.tsv`/`fit_curve.py`.
- Lệch `op-compare`: kiểm `V+`/`V-` ở `sync_map.tsv` hoặc `--mode spice`. Thiếu `.model`: `audio_std.lib`/`fit_curve.py`.
