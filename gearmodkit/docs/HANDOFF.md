# HANDOFF — Gear Mod Kit 0.16.31 (bảo trì kit + bàn giao giữa agent)

> Luật làm gear ở `kit/AGENTS.md`; đích, hiện trạng, plan ở `STATE.md`. File này nói cách bảo trì/phát hành kit, và §0 là bàn giao cuối 18/12 (Claude -> agent sau, chỉ đọc git). Bản cũ: `docs/archive/HANDOFF_until_20261217.md`.

## 0. KIỂM LẠI CHAT 18/12 (bàn giao cho agent sau; đọc trước khi làm tiếp)
Thang dừng dùng Claude, agent sau chỉ đọc git (không có memory của Claude). Nhánh: `feat/v1-kit-and-vstripx` = kit 0.16.31 (PR #3–#6 merge, CI xanh). PR #2 (nhánh này -> `main`) còn mở; `main` = `d6085a1`, cũ 147 commit, KHÔNG đụng.

**Việc chính tiếp theo = đích STATE §1: một kit tổng quát cho nhiều gear, không làm tay từng gear.** Thang phàn nàn (18/12): mỗi gear xong kit lại phình thêm thư mục gate/evidence riêng. Số đo ngày 18/12 bằng `find`: 2 thư mục `*_gate` (`ab528_gate` 3,2 MB, `mp573_gate` 8,4 MB) ở gốc repo, 113 thư mục tổng (Thang nói ~176, chưa tái hiện được con số đó); kit lõi `gearmodkit/kit` 1,5 MB, `VDLTS500_0_1_6` 3,3 MB, `evidence` 0,7 MB. Hướng: tách dữ liệu từng gear (`*_gate`, `evidence`, gear mẫu đóng băng) khỏi kit lõi; kit chỉ giữ công cụ + template + selftest; gear mới không được làm kit lớn thêm. Làm có số (trước/sau), không phá `selftest`/CI, không đụng `vstripx_src` và TS500 khi chưa hỏi. Trước khi chọn việc, đọc lại `docs/USER_PROMPTS.md` và STATE §6 (lời Thang).

**Đã hoãn theo ý Thang (18/12), đừng tự khởi động lại:** chạy lại AB528 từ đầu bằng agent mới tinh; đọc nốt GroupDIY (dossier `gearmodkit/refs/groupdiy_dossier_20261218.md` chỉ đọc một phần: chưa đọc Calrec PQ 10, Neve Portico, DIY DUAL GE, [BUILD] The F, DB54, GSSL add-on, TG1 Zener, PYE, SB4000, STA Level); MP573 CPU (~92 %, Newton).

**Sự thật đã kiểm, giữ nguyên:**
1. Phép thử agent độc lập mới đạt MỘT PHẦN: agent AB528 đã đọc STATE + memory (không phải agent mới tinh), đo trên VM nhiễu 1,4-1,8x. "Tái lập giữa hai agent" là báo quá tay.
2. Chưa hết cỡ: MP573 ~92 % CPU; AB528 17-60 % CPU stereo 96k, CHƯA release (4 PROXY, lõi biến áp UTM2545/3523 không có dữ liệu, anchor 3/16, audit_diff 1,7 mV). Thiếu Windows/macOS/DAW/ABX (pluginval chỉ Linux). Woods/X8 TS500 chưa đóng (méo biến áp trầm đi ngược Woods, NMR ≤ -18 dB). A28-A30 chưa làm. SPICE card thiếu (BC560C/2N6491/Z5V1/LED) cần proxy cho phép onsemi.com + assets.nexperia.com, hoặc Thang tự tải. groupdiy.com bị proxy chặn qua curl, browser pane của app đọc được.
3. Nợ kit: `--config` bỏ qua `--set` toàn cục (thêm P1=1 vào từng config); thiếu hướng dẫn chọn V/FS trong tài liệu slim (một `--level` cho 18 gain config làm Z6k_G1 FAIL ở -50, dùng -40); nhãn "kept nonlinear (heard)" của os-pick gây hiểu nhầm; `compiler.py` của SAT và TS500 chưa vá STB_GNU_UNIQUE (không có block_probe nên rủi ro thấp); YAML tên bước CI không được chứa ": ".
4. Nhánh merge rồi, xoá được (proxy chặn xoá từ phiên Claude): `fix/ospick-bass-signal-0.16.29`, `fix/tblshare-rt-0.16.30`, `feat/preamp7t-port-table`.
5. Cách Thang làm việc: quyết và làm, không hỏi lại; CI xanh thì tự merge vào `feat/v1-kit-and-vstripx`, không xin duyệt; kết luận trước, ngắn, tiếng Việt, không nịnh; ít thread, ít token; không chạy lại full selftest khi CI xanh; không đề xuất đo máy thật.
6. Claude đã sai, đừng lặp: giả thuyết MP573 "clean" do -0,8 dBu (đã rút); đẩy việc Chrome sang máy Thang dù Thang cấm động vào máy; chồng chỉ thị lên thread Thang vừa thêm; tự chấm "hết cỡ" khi chưa đạt; mỗi gear làm xong lại để kit phình thêm.

## 1a. Trạng thái 16/12 (kit 0.16.27; CHƯA xác nhận lại ở 0.16.31: chạy lại `check`/`selftest` trước khi phát hành, xem STATE §0) — thay cho mọi số cũ hơn ở dưới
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
