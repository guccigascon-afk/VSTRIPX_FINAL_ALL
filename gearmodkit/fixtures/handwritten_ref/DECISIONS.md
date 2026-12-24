# Synthetic Handwritten Reference — DECISIONS

## Gate

- board: MAIN
- map: sync_map.tsv
- lib: spice/models.lib
- sources: sources/manifest.tsv
- schematic: ref_sch
- bom_args: sources/BOM.csv
- op_args: NONE passive divider, every DC voltage is 0 V
- targets: targets.tsv
- dsp: source/ModelData.h+sync_map.tsv@MAIN
- dsp_src: source/*

## Đích và cách đo

- Tham chiếu: synthetic fixture `sources/ev/ref_bench.txt` (zero external IP, 0 PDFs).
- Sound brief: flat resistive divider `R1+R5+P1` with `RL=10k` and light `1N4148` clamp `D1`.
- Điều kiện: `P1=0.6` (`drive=0` dB), `drive=-1.583625` dB gives `P1=0.5`.
- Dung sai: FR ±0.5 dB; Oracle vs DSP per kit defaults.

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| Ref r1 | `netlist/REF.net` | 195e83a8 | 2026-12-21 | golden |

## Block

### Ref r1 — PASS (netlist Ref r1 195e83a8)

- 1N4148: `UNVERIFIED` (`ref_d1`), `ear` `BỎ QUA` (synthetic reference fixture, zero external IP).
- Evidence: `tests/verify_cpp_ref.txt`, `tests/audit4b_ref.txt` (`P1=0.6`), `tests/audit4b_ref_p05.txt` (`P1=0.5`), `tests/cpu_ref.txt`, `tests/anchor_ref.txt`, `tests/netgen_ref.txt`, `tests/audit_diff_ref.txt`.
