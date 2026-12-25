# S3 — Dịch Oracle DSP (`ROLE: DSP · 4a`)

## Vào
- Netlist đã lock + `sync_map.tsv` + `<models.lib>`.

## Bước
- Tool: `gmk.py tools S3`.
`NL="<net> --models spice/models.lib --map sync_map.tsv --in <IN> --out <OUT>"` (+ `--set ...`, `--config "A=..;B=.."`).
1. `gmk.py audit-diff $NL --levels -10,0,10` và `python3 -I kit/tools/extra/audit_mutate.py audit-mutate` (`20/20 CAUGHT`).
2. `gmk.py dk verify-cpp $NL --os 8 --oracle-spice --level <dBu>` (mặc định 0 dBu; null `<= -120 dB`, `fails == 0`).
3. `gmk.py dk bridge $NL --outdir dsp --name <ns>` (**bắt buộc** `init --comp-base` cho **mọi** gear; có `TRIODE`/`PENTODE`: chạy `gmk.py highway fetch` trước, một lần mỗi máy, nhẹ CPU 4-6 lần) → `python3 dsp/run.py check` (5/5). Gate: `- dsp: dsp/source/<ns>_dk.h@<B>`. Rồi chạy lại đúng lệnh bước 2 `> evidence/verify_cpp.txt`: tool tự lấy header đó. Gain > 20 dB hoặc ngõ ra lớn: `--vfs-in/--vfs-out` mà `os-pick` (S4) in; tên núm: `--names "P1=Vol"`.
4. FR `dk ir` vs `ac`; THD `dk thd` vs `spice thd` (biến áp: có đồ thị FR của hãng (`pdf_curve.py` ra CSV) thì chạy trước `dk fit <net> --map sync_map.tsv --xfmr T1 --fr fr.csv --spec "rs=600 rl=6k pri=series sec=parallel" --src <id>` ra T1_LM, T1_K, T1_C; rồi `--spec "1% 0dBu 30Hz rs=600 rl=10k"` ra T1_SAT; cả hai in sẵn dòng map, câu "min", "at least", "±1 dB" chỉ là cận: trạng thái `BOUND`; **`T_SAT = V·s`**); comp `dk gr` vs `spice gr`; có `targets.tsv` → `gmk.py anchor <net> --targets targets.tsv --save <project>/evidence/anchor_main.txt`. 1.0 FS = 1 V tại `--in`/`--out`.
5. Strip: ghi gain từng gear, bù digital, headroom dBu.

## Ra
- `dsp/source/<ns>_dk.h`, `gmk_dk_runtime.h`, `CompModel.h`; `check` PASS (0 `SHADOW`, không STALE); `dsp/run.py check` 5/5; `verify-cpp` PASS.

## Cấm
- Không sửa netlist (trả lại dưới `## Trả lại từ DSP` trong `DECISIONS.md`); không gõ tay trị số (dùng `// gmk:off ... // gmk:on`).

## Xử lý kẹt
- `SHADOW`/`STALE`, đổi trị số: `gmk.py dk regen dsp` (in trước/sau) hoặc `gen_consts.py`. Newton fail/lệch `spice`: kiểm `V+`/`V-` ở `sync_map.tsv` hoặc tăng `--ppc`.
