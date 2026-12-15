# S3 — Dịch Oracle DSP (`ROLE: DSP · 4a`)

## Vào
- Netlist đã lock từ S1/S2 + `sync_map.tsv` + `<models.lib>`.

## Bước
Từ thư mục Project, `NL="<net> --models spice/models.lib --map sync_map.tsv --in <IN> --out <OUT>"` (+ `--set SW1=HI,P1=0.3`: pot vào C++; nhiều cấu hình `--config "A=..;B=.."`).
1. `gmk.py audit-diff $NL --levels -10,0,10` và `audit-mutate` (AGENTS › Bất biến 5, `20/20 CAUGHT`).
2. `gmk.py dk verify-cpp $NL --fs 48000 --os 4 --oracle-spice` (`-Werror`, null `<= -120 dB`, `fails == 0`, gain/H2..H7 vs ngspice).
3. `gmk.py dk bridge $NL --outdir dsp --name <ns>` → `python3 dsp/run.py check` (5/5). Gate: `- dsp: dsp/source/<ns>_dk.h@<B>` (STALE khi netlist/`.model`/map đổi). DSP tay theo `net::`: `gen_consts.py` → `net_consts.h`, khai vào `dsp:`. Đèn hoặc ngõ ra vài chục V: thêm `--vfs-out <V>` (V tại `--out` ứng 1.0 FS; `audit-4b`, `os-pick` tự đọc lại), không thêm pad vào netlist. Tên núm: `--names "P1=Volume,P2=Treble"`; pot đuôi `A`/`C` tự có hành trình log/antilog.
4. FR `dk ir` vs `ac` (`ear`); THD `dk thd` vs `spice thd` (biến áp `dk fit --param T1_SAT`); comp `dk gr` vs `spice gr`; có `targets.tsv` thì `gmk.py anchor <net> --targets targets.tsv --save <project>/evidence/anchor_main.txt`. Mức: 1.0 FS = 1 V tại `--in`/`--out`, 0 dBFS ↔ dBu chốt ở S4. (Nếu có `CASE_STUDY.md`, ghi ngắn mục `## S3`.)
5. Strip: ghi gain từng gear, bù digital, headroom dBu; đổi vị trí/config thì so `spice thd` với `dk thd` trước khi gọi là lỗi.

## Ra
- `dsp/source/<ns>_dk.h`, `gmk_dk_runtime.h`, `CompModel.h`; `check` PASS (0 `SHADOW`, không STALE); `dsp/run.py check` 5/5; `verify-cpp` PASS.

## Cấm
- Không sửa netlist (lỗi mạch: 1 dòng dưới `## Trả lại từ DSP` trong `DECISIONS.md`); không gõ tay trị số (mảng sinh bằng script bọc `// gmk:off <lý do>` … `// gmk:on`).

## Xử lý kẹt
- `SHADOW`/`STALE`: chạy lại `gen_consts.py` / `dk emit` đúng netlist mới nhất.
- Newton fail / lệch `spice`: kiểm rails `V+`/`V-` trong `sync_map.tsv` hoặc tăng `--ppc`.
