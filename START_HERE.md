# START HERE — VSTRIPX_FINAL_ALL
Gear Mod Kit (GMK): từ netlist gear thật ra plugin VST3. Chủ: Thang (V Doan Audio). Không có máy thật để đo. Nhánh làm việc: `feat/v1-kit-and-vstripx`.

**Agent mới:** đọc `gearmodkit/CLAUDE.md` rồi `gearmodkit/STATE.md`. Đích, hiện trạng và plan chỉ nằm ở STATE.

| Thư mục | Là gì |
|---|---|
| `gearmodkit/kit/` | công cụ (`tools/gmk.py`), luật, các bước, test |
| `gearmodkit/docs/` | bảo trì kit, lỗi đã gặp, lời gốc của Thang; `archive/` là lịch sử |
| `gearmodkit/evidence/` | bằng chứng còn dùng; `archive/` là bản cũ |
| `gearmodkit/refs/soundskulptor/` | kho số đo Sound Skulptor |
| `gearmodkit/fixtures/` | mạch mẫu cho test |
| `gearmodkit/VDLTS500_0_1_6/` | gear mẫu, đóng băng |
| `gearmodkit/VDL_*_DSP_Base_*/` | khung plugin |
| `mp573_gate/` | project MP573, mạch thử khó nhất |
| `vstripx_src/` | V-STRIP X, không sửa khi chưa hỏi |
| `donors/` | zip donor: MU524 (có capture máy thật), TGL Levels |

Lệnh nền: `python3 -I gearmodkit/kit/tools/gmk.py check --root <Project>`. `dist/` và `telemetry.jsonl` không commit.
