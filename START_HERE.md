# START HERE — VSTRIPX_FINAL_ALL

Gear Mod Kit (GMK): netlist → ngspice + nodal DK Oracle → C++/JUCE VST3 cho gear analog. Chủ: Thang (V Doan Audio). Không có máy thật nào để đo.

| Thư mục | Là gì |
|---|---|
| `gearmodkit/` | Kit + luật + tài liệu. Vào bằng `CLAUDE.md`, `STATE.md`, `docs/HET_CO_HANDOFF_20261214.md`, `docs/PROMPT_AGENT_HET_CO.md` |
| `gearmodkit/kit/` | Công cụ (`tools/gmk.py`). Sửa tool = bump VERSION + selftest (xem CLAUDE.md) |
| `gearmodkit/refs/soundskulptor/` | Nguồn Sound Skulptor: FACTS, SPECS, URLS, QUEUE, COVERAGE, ảnh, scripts rebuild |
| `gearmodkit/VDLTS500_0_1_6/` | Project TS500 (Gate, netlist, targets.tsv, tests/probe_*) |
| `mp573_gate/` | Project MP573 (Gate, netlist, targets.tsv, reports/) |
| `vstripx_src/` | Mã V-STRIP X (không có Gate) |
| `donors/` | Zip donor: MU524 (có capture thật của Thang trong `reports/`), TGL Levels |
| `gearmodkit/docs/archive/` | Bản cũ (AGENTS/SOUL 0.13.8, STATE history, AUDIT_REPORT 0.16.1 đã thay thế): chỉ lịch sử |

Lệnh nền: `python3 -I gearmodkit/kit/tools/gmk.py check --root <Project>`.
Không commit `*/evidence/telemetry.jsonl`; `dist/` bị gitignore.

Bản sao Project (claude.ai): `TrueGrit_R4_S5_fixed.zip` chỉ nằm trong Project, KHÔNG có trong repo (đọc bằng `project_read`).
Telemetry: `*/evidence/telemetry.jsonl` bị gitignore, không commit.
