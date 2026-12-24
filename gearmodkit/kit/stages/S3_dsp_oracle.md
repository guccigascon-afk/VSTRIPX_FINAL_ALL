# S3 — Dịch Oracle DSP (`ROLE: DSP · 4a`)

## Vào
- Netlist đã lock + `sync_map.tsv` + `<models.lib>`.

## Bước
- Tìm tool trước: `gmk.py tools S3`.
Từ thư mục Project, `NL="<net> --models spice/models.lib --map sync_map.tsv --in <IN> --out <OUT>"` (+ `--set SW1=HI,P1=0.3`: pot vào C++; nhiều cấu hình `--config "A=..;B=.."`).
1. `gmk.py audit-diff $NL --levels -10,0,10` và `audit-mutate` (AGENTS › Bất biến 5, `20/20 CAUGHT`).
2. `gmk.py dk verify-cpp $NL --os 8 --oracle-spice --level <dBu dưới clip>` (mặc định 0 dBu, quá clip với mic pre; null `<= -120 dB`, `fails == 0`).
3. `gmk.py dk bridge $NL --outdir dsp --name <ns>` (**bắt buộc** `init --comp-base` cho **mọi** loại gear: preamp, EQ, tube, sat, comp...) → `python3 dsp/run.py check` (5/5). Gate: `- dsp: dsp/source/<ns>_dk.h@<B>` (STALE khi netlist/`.model`/map đổi). DSP tay theo `net::`: `gen_consts.py` → `net_consts.h`, khai vào `dsp:`. Ngõ ra vài chục V: `--vfs-out <V>` (V ứng 1.0 FS), không thêm pad vào netlist. Tên núm: `--names "P1=Volume"`.
4. FR `dk ir` vs `ac` (`ear`); THD `dk thd` vs `spice thd` (biến áp `dk fit --param T1_SAT`; đơn vị `T_SAT` là **`V·s`** — volt-seconds, từ thông bão hòa λ_sat = N·Φ, vd `0.005` = `5 mV·s`); comp `dk gr` vs `spice gr`; có `targets.tsv` thì `gmk.py anchor <net> --targets targets.tsv --save <project>/evidence/anchor_main.txt`. Mức: 1.0 FS = 1 V tại `--in`/`--out`, 0 dBFS ↔ dBu chốt ở S4. (Có `CASE_STUDY.md`: ghi mục `## S3`.)
5. Strip: ghi gain từng gear, bù digital, headroom dBu; đổi vị trí/config thì so `spice thd` với `dk thd` trước khi gọi lỗi.

## Ra
- `dsp/source/<ns>_dk.h`, `gmk_dk_runtime.h`, `CompModel.h`; `check` PASS (0 `SHADOW`, không STALE); `dsp/run.py check` 5/5; `verify-cpp` PASS.

## Cấm
- Không sửa netlist (lỗi mạch: 1 dòng dưới `## Trả lại từ DSP` trong `DECISIONS.md`); không gõ tay trị số (mảng sinh bằng script bọc `// gmk:off <lý do>` … `// gmk:on`).

## Xử lý kẹt
- `SHADOW`/`STALE`: chạy lại `gen_consts.py` / `dk emit` đúng netlist mới.
- Newton fail / lệch `spice`: kiểm `V+`/`V-` ở `sync_map.tsv` hoặc tăng `--ppc`.
