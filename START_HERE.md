# START HERE — VSTRIPX_FINAL_ALL
Gear Mod Kit (GMK): từ netlist gear thật ra plugin VST3. Chủ: Thang (V Doan Audio). Không có máy thật để đo. Nhánh làm việc: `feat/v1-kit-and-vstripx`.

**Agent mới:** đọc `gearmodkit/docs/NEXT_AGENT_PROMPT.md` (đích, hiện trạng, plan chỉ nằm ở đây) rồi `gearmodkit/CLAUDE.md`.

**Nhân viên chỉ có gói slim** (`python3 make_slim.py` trong `gearmodkit/` ra `dist/gearmodkit_*_slim.zip`; slim không có file này, CLAUDE.md, `docs/` hay project gear): đọc `kit/README.md`, rồi thử đường netlist→bridge trên mạch mẫu `gearmodkit/fixtures/bridge_suite/ce_bjt.net` (trong gói slim: `fixtures/bridge_suite/ce_bjt.net`) (mục “Netlist → plugin” trong README). TS500 là DSP viết tay nên không đi qua `dk bridge`.

| Thư mục | Là gì |
|---|---|
| `gearmodkit/kit/` | công cụ (`tools/gmk.py`), luật, các bước, test |
| `gearmodkit/docs/` | sổ việc, bảo trì kit, lỗi đã gặp, lời gốc của Thang |
| `gearmodkit/evidence/` | bằng chứng còn dùng |
| `gearmodkit/refs/soundskulptor/` | kho số đo Sound Skulptor |
| `gearmodkit/fixtures/` | mạch mẫu cho test (`handwritten_ref/`, `ts500_r2/`, `bridge_suite/`, …) |
| `gearmodkit/VDL_*_DSP_Base_*/` | khung plugin |
| `ops/` | Control Tower (`PLAN.md`, `LEDGER.md`, `ZERO_DROP_MASTER_LEDGER.md`, `FORENSIC_AUDIT_2026_12_28.md`, `BUILDER_SOP.md`, `BUILDER_PROMPTS.md`, `FALLBACK_RUNBOOK.md`, `scripts/`) |
| `gearmodkit/rd/` | không gian R&D/stress/audit (`audit_6as6_pin7/`, `ec6_la2a_eqp1a/`, `vdlmu524_2koren/`, `vstripx_stress/`, `vstrix_shared_os/`) |
| `gearmodkit/skills/` | skill theo vai trò (`gmk-hw/`, `gmk-dsp/`, `gmk-gate/`) |
| (repo riêng `guccigascon-afk/gmk-gears`) | `VDLTS500_0_1_6/`, `mp573_gate/`, `vstripx_src/`, `rude_tube_proj_*`: project từng gear (kit repo giờ chứa **0 gear thật**). CI của chúng nằm ở đó, checkout kit này theo nhánh `feat/v1-kit-and-vstripx` |

Lệnh nền: `python3 -I gearmodkit/kit/tools/gmk.py check --root <Project>`. `dist/` và `telemetry.jsonl` không commit.
