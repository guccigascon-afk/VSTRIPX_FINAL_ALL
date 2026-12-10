# vstripx/x — trạng thái file (2026-12-10)
**Bản mới nhất: r4b** (`r4/`, xem `r4/STATUS_FINAL.md`). Các dòng r3 dưới đây là bản gate đầy đủ gần nhất (audit-4b, same_files); r4b chưa chạy lại các gate đó.
Vào cửa audit: `/mnt/project-files/AUDIT_HANDOFF.md`.
| File | Trạng thái |
|---|---|
| `VDLVStripX_0_1_0r3_src.zip`, `_0_1_0r3_linux_vst3.zip` | **CANONICAL** (0.1.0-r3) |
| `r3/` (MP573X, evidence, DECISIONS_MP573, WINDOWS_BUILD_ABX) | **CANONICAL** |
| `DECISIONS_X.md` | **CANONICAL**, mới hơn bản trong src zip |
| `VDLVStripX_0_1_0_*` (r1), `VDLVStripX_0_1_0r2_*` (r2) | SUPERSEDED, giữ làm bằng chứng/ABX (r2 = bản lõi tuyến tính hoá) |
| `mp573_reemit/` | SUPERSEDED cho runtime (r2); `mp573_dk.h`, netlist R2, models, nt.cpp trong zip vẫn dùng để tái hiện audit-4b |
| `la502/LA502_src.zip` | ảnh render schematic LA502 Rev 2.1 (= `pc_mirror/work/dsp/LA502_sch_render.zip`, cùng sha 5cd1d25d) |
| `r3/MP573_gate_root.zip` | root `gmk check` MP573 (PASS 0.15.3) |
