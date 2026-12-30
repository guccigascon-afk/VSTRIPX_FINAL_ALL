# HANDOFF — Gear Mod Kit 0.16.32 (bảo trì và phát hành kit)

> Đích, hiện trạng, hàng đợi: chỉ ở `docs/NEXT_AGENT_PROMPT.md`. Luật làm gear: `kit/AGENTS.md`. Trạng thái từng gear: `HANDOFF.md` của repo `guccigascon-afk/gmk-gears` (repo kit chứa **0 gear thật**, test dùng `fixtures/`).
> File này chỉ giữ thứ còn hiệu lực khi sửa kit. Bàn giao 21–23/12 cũ: `git show 71e5203:gearmodkit/docs/HANDOFF.md`; kế hoạch và số đo 21/12: `git show 2507e25:gearmodkit/STATE.md`.

## 0. Luật nền (từ `STATE.md` §0e cũ, 21/12; phần chưa có ở `docs/NEXT_AGENT_PROMPT.md` §1)
- **Chữ trạng thái:** ĐẠT = lệnh + `rc` cùng phiên. "Đóng băng" chỉ là quy ước cấm sửa, không nói chất lượng. "Hết cỡ", "phẳng", `VERIFIED` chỉ khi có số đo qua ngưỡng. `FROZEN` kèm `--allow-accept` phải ghi "chưa người duyệt". `ACCEPT` chỉ người ký (`--approvals FILE` ngoài Project).
- **Tự quyết:** không hỏi Thang việc kỹ thuật nhỏ. Câu mỉa hoặc câu chửi không phải lệnh mở rộng phạm vi hay đổi plan; lấy ý đích.
- **Thứ tự việc** chỉ đổi khi Thang nói hoặc có số đo mới.
- **Đổi cấu trúc kit:** tìm một lượt thực hành ngoài trước, ghi nguồn; không biết thì nói không biết.
- **Mỗi file một việc:** trùng nội dung giữa hai file là lỗi. Luật đã chốt nằm ở file luật, không để trong file trạng thái (`AGENT_ERRORS` #169).
- **Selftest kit không tăng theo số gear.** Build, VST3, bằng chứng từng sản phẩm nằm ở repo gear.

## 1. Đã loại bằng số, đừng thử lại (chép từ `STATE.md` §0c cũ và sổ việc 23/12; ai cần dựa vào số thì chạy lại)
| Hướng | Vì sao loại |
|---|---|
| CPU phẳng ≤ 1,10x bằng Newton thích nghi | sàn ~3,0–4,3x (`rude_tube` 4,4x; MP573 11,9x). In CPU thật, không ghi nhãn "phẳng" |
| Newton số vòng cố định K | `rude_tube` cần K=12 mới ≤ −60 dB, CPU 2,2 lần đỉnh cũ; MP573 +24 dBu sai 0 dB ở mọi K ≤ 8 |
| `L1_CACHE`, Broyden, chord/`SKIPJ1`, `nldecompose` | chậm hơn 19–70 %; null đỉnh −68,9 dB; chậm hơn; chỉ có 1 thành phần liên thông |
| S13a: bước tuyến tính / Schur rút gọn quanh điểm DC (30/12, `d676b4af`, 96 kHz) | chốt cặn 1e-8 V: chậm 2,0–3,3 lần trên BJT, JFET, triode, biến áp ở 0,1–0,5 V; preamp nv 18 chậm 2,5 lần ở 10 mV. Chốt 1e-6 V: null chỉ −66…−75 dB. Chỉ lợi khi ≤ 2/36 cổng nóng (nhanh 5 lần, mạch tự dựng) |
| Bảng cổng cho tầng đèn nhiều pot | 256²×3×5³ ô ≈ 200 MB mỗi tầng; bản k=2 N=256 tràn 48–95 % mẫu ở 4,5 V |
| Cắt tầng qua lưới đèn mà bỏ tải | dòng lưới mất tải: null OD −33…−40 dB. Phải dùng `--cut-load on` (mặc định) |
| SymPy `cse`, Eigen cho ma trận nhỏ, `lmfit`, `jafit` | không nhanh hơn; chậm 13 lần; cùng nghiệm; không hội tụ |
| Tool đọc ảnh schematic ra netlist | 5 tool chạy thử, không cái nào dùng được. Số hóa đồ thị: WebPlotDigitizer |

**Bẫy:**
- `test_audit_fixes.py`, `test_sources_*.py`, `test_opamp_slew.py` cần tham số 1 = đường dẫn `gmk.py`. F10 chỉ chạy khi `mp573_gate/` nằm cạnh `gearmodkit/`.
- CI kit: PR cùng repo bị `skipped`, không phải PASS. Push `feat/**` chạy `--fast`; nhánh tên khác không chạy gì; đầy đủ chỉ ở `main` hoặc `workflow_dispatch`. Push mới hủy lượt đang chạy của cùng nhánh.
- CI gears có `cancel-in-progress: true`. Runner có lúc tắt giữa bước ASAN: chạy lại 1 lần rồi mới kết luận.
- `gmk freeze` MP573 quá 400 s. `audit-4b` MP573 đọc WAV tĩnh: phải render lại mới kiểm được runtime mới. MP573 `check --release` không cờ ra rc=2; CI dùng `--allow-accept`.
- Việc dài chạy `setsid nohup`, xem dòng `rc=` cuối log.

## 2. Phát hành một bản kit
1. `gmk_dk_runtime.h` parity trong repo kit (`bundle_runtime.py --check` + `manifest --check --verify-copies`). 4 bản gear cũ (`vstripx_src/source/mp573`, `mp573_gate/dsp/MP573DK/Source`, `mp573_gate/dsp/source`, `rude_tube_proj_src/dsp/source`) đã chuyển sang repo `guccigascon-afk/gmk-gears` (đang đóng băng tới T8; chỉ đồng bộ khi mở băng `gmk-gears`).
2. Runtime đổi thì chạy lại bộ test runtime/parity của kit (đo lại 5 bằng chứng MP573 nằm bên `gmk-gears` khi mở băng), rồi mới selftest.
3. Cập nhật CHANGELOG, `docs/NEXT_AGENT_PROMPT.md`, phiên bản (mục 3), `gmk.py manifest --update`.
4. `gmk.py selftest` bản full một lần (gồm `test_slim_portable.py`: dựng gói slim, giải nén, chạy `check`). Push, đợi CI Linux + Windows của đúng commit đó.
5. `python3 make_slim.py` ra gói cho nhân viên.

## 3. Quy tắc cho người sửa kit
- Sửa tool: đổi version ở `kit/VERSION`, `README.md`, `SKILL.md`, `.claude-plugin/plugin.json`, `kit/AGENTS.md`, `docs/HANDOFF.md` → chạy `gmk.py selftest` → chạy `gmk.py version --write` cập nhật `kit/MANIFEST`.
- Mỗi lỗi tái hiện được phải kèm test hồi quy trong `selftest`.
- Xóa hoặc đổi tên file: kiểm không còn chỗ trỏ chết (phải không in gì):
  `git grep -nE 'STATE\.md|docs/archive|evidence/archive' -- '*.md' '*.py' ':!*USER_PROMPTS.md' ':!*AGENT_ERRORS.md' ':!*CHANGELOG.md' | grep -vE 'git (show|grep)|STATE.md. §0|make_slim.py|test_slim_portable.py|core.py:730'`
