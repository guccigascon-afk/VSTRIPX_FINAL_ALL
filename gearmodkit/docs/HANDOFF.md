# HANDOFF — Gear Mod Kit 0.16.29 (chỉ dành cho bảo trì/phát triển bộ kit)

> Luật làm gear ở `kit/AGENTS.md`; đích, hiện trạng, plan ở `STATE.md`. File này chỉ nói cách bảo trì và phát hành kit. Bản cũ: `docs/archive/HANDOFF_until_20261217.md`.

## 1a. Trạng thái 16/12 (kit 0.16.27; CHƯA xác nhận lại ở 0.16.29: chạy lại `check`/`selftest` trước khi phát hành, xem STATE §0) — thay cho mọi số cũ hơn ở dưới
| Mục | Kết quả | Lệnh |
|---|---|---|
| selftest full / slim | rc 0 cả hai: full 252 PASS, slim 251 PASS, không bỏ mục nào; slim 360 file, 0 file nội bộ | `gmk.py selftest` |
| TS500 | PASS; `=> FROZEN` (verify-cpp 4 dòng, 4b 82 dòng khớp, CPU 5,4/12,3/13,9 %), chạy ở code page cp1252 | `check --release` (không cờ), `freeze` |
| MP573 | 5 bằng chứng đo lại trên runtime `9d04784f`; release chỉ còn 2 dòng ACCEPT chờ người | `check --root mp573_gate --release` |
| B5 (`VDL_JFETDI`) | không linearize: NMR 8x −13,9 dB, 4x +0,7 dB (so Oracle 16x, nhạc), CPU 13,7–25,1 %, pluginval 10 SUCCESS | `evidence/b5_jfetdi_20261216/` |
| Tiêu chí tai | bảng `AGENTS.md` (hài theo `n²/4`, Shorter 1950) + NMR đơn giản hoá của `os-pick` (Schroeder/Terhardt, không phải PEAQ đầy đủ) | `ear.py`, `ospick.py` |

## 1a-cũ. Trạng thái 15/12 (kit 0.16.9) — thay cho mọi số cũ hơn ở dưới
| Mục | Kết quả | Bằng chứng / lệnh |
|---|---|---|
| TS500 `check --release` (không cờ) | PASS, không còn dòng ACCEPT | `gmk.py check --release` trong `VDLTS500_0_1_6/` |
| TS500 4b | Mid, Lo không SỬA; Hi không SỬA ở −20…0 dBu; Hi 6 dBu null −41 dB | `VDLTS500_0_1_6/tests/diag_4b_current_{Lo,Hi}_20261215.txt`, audit4b r10 |
| VST3 Linux + ctest + pluginval 10 | PASS (PDC 77, 71 ở ≥176,4k) | `VDLTS500_0_1_6/evidence/pluginval_ts500_2026-12-15.txt` |
| Alias | giữ OS 4x, quyết định có số | `VDLTS500_0_1_6/tests/probe_nmr.py` |
| Gói slim | `make_slim.py` PASS; `claude plugin validate` PASS | |
| Còn mở | phiên độc lập (D4) trên cây 0.16.9; Windows/macOS; DAW; nghe; người không biết C++ chạy thử | |

Các PASS trên chứng minh sản phẩm khớp netlist. Khớp máy thật: xem `STATE.md` mục 3 (S1, S2, S5).

## 2. Phát hành một bản kit
1. Đồng bộ `gmk_dk_runtime.h` sang `vstripx_src/source/mp573`, `mp573_gate/dsp/MP573DK/Source`, `mp573_gate/dsp/source`.
2. Runtime đổi thì đo lại bằng chứng MP573 và B5, rồi mới selftest.
3. Cập nhật CHANGELOG, STATE, phiên bản (mục 4), `gmk.py manifest --update`.
4. `gmk.py selftest` bản full và bản slim giải nén, mỗi bản một lần. Push, đợi CI Linux + Windows của đúng commit đó.
5. `python3 make_slim.py` ra gói cho nhân viên.

## 4. Quy tắc cho người sửa kit
- Sửa tool: đổi version ở `kit/VERSION`, `README.md`, `SKILL.md`, `.claude-plugin/plugin.json`, `kit/AGENTS.md`, `docs/HANDOFF.md` → chạy `gmk.py selftest` → chạy `gmk.py version --write` cập nhật `kit/MANIFEST`.
- Mỗi lỗi tái hiện được phải kèm test hồi quy trong `selftest`.
