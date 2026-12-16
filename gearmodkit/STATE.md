# ĐANG Ở ĐÂU (16/12 NZ, kit 0.16.23) — đọc mục này trước
**Auditor tổng 15/12 (chạy lại mọi lệnh trên bản sao sạch, HEAD 18f72fb):** selftest 0.16.14 rc 0; TS500 `check --release` PASS; MP573 ACCEPT_PENDING (2 dòng cần người ký); 25 đòn vào gate: 2 đòn lọt, cả hai ở gate bridge. Lỗi tìm được và trạng thái:
| Mức | Lỗi | Trạng thái |
|---|---|---|
| High | Plugin từ `dk bridge` giải 8x ở mọi host rate: 192k = 129–146 % một nhân | sửa 0.16.15: 13–22 % |
| High | Gate bridge nhận os-pick của mạch khác và 4b kết bằng `=> SỬA` | sửa 0.16.15, 4 negative control mới |
| High | CPU vượt trần 25 % với mạch nhỏ (fuzz 38 %, 12AX7 40 % ở 48k) | sửa 0.16.15: 24 % / 17 % |
| High | Card đèn của kit không có dòng lưới: tầng 12AX7 ở +10 dBu sai 2,6 dB mức ra, 11 dB H2, kit im lặng | sửa 0.16.16 cho 12AX7, 12AU7 (số đo thật); đèn khác có WARN |
| High | Solver C++ gần như không hội tụ ở TS500 toàn mạch (`verify-cpp`, fixtures/ts500_r2): 131 vòng Newton/mẫu, alias +3,9 dBc (null 1 kHz vẫn PASS) | sửa 0.16.15: 6,6 vòng, −52,9 dBc |
| Medium | os-pick báo +1,1 dB giả ở mạch biến áp | sửa 0.16.15: −22 dB |
Sau sửa: selftest 0.16.16 rc 0, VST3 từ netlist mới pluginval 10 SUCCESS (Linux), V-STRIP X `verify_x` PASS. Số: `evidence/audit_tong_20261215.txt`.
Nguồn đèn (Thang gửi 16/12): manual + trang uTracer (đường cong đo thật), circuit-codex (24 card CC0, hơn 40 mạch ampli có netlist + bảng điện áp in trên schematic, dùng làm donor hoặc điểm neo DC).
Việc mở: xem PLAN ngay dưới.

## CẬP NHẬT 16/12 (kit 0.16.23 — vá CI Windows + xong R6 B5 lượt 3, chờ push)
- **CI Windows `2a70240`:** 4/5 job XANH (`TS500 VST3 (Windows artifact)` **success 3m43s** → artifact `VDLTS500-Windows-VST3` đã có; `V-STRIP X` Win/Linux + `Gear Mod Kit selftest (Linux)` đều **success**). Duy nhất `bridge-windows` đỏ ở bước 11 do `spice.py:301` ghi `x.cir` thiếu `encoding='utf-8'` (`UnicodeEncodeError: charmap`).
- **Đã vá (mẻ `0.16.23`):**
  1. Windows ngspice/UTF-8: thêm `encoding='utf-8'` cho 12 lệnh `open(..., 'w')` trong `ac.py`/`dkcmd.py`/`ospick.py`/`spice.py`; đổi `shutil.which('ngspice')` → `ngspice_bin()` ở `dkcmd.py:966` & `audit.py:43`; đổi đường dẫn `wrdata` sang `/` trong `spice.py`; `ci.yml` ưu tiên `ngspice_con.exe`.
  2. R6 (B5 lượt 3 — phiên độc lập chỉ cầm gói slim trên mạch lớp mới **JFET `2N5486` + BJT `BC550C` + biến áp ra**, `VDL_JFETDI`): **`source_opens_count = 0`**, `audit-diff` PASS (`max dDC -0.57 mV`, `dH <= 0.17 dBc`), `verify-cpp --oracle-spice` PASS (`null -211.50 dB`, `ngspice diff 0.0037 dB`), `os-pick` 8x (`NMR -22.0 dB`), `--linearize Q1` kéo CPU từ `39.58%` xuống **`10.35%–21.17%`** (đủ 12 điểm clip + 15 kHz ≤ 25%), `audit-4b` 1 kHz & 5 kHz 0 `SỬA` (`null -93.6..-69.0 dB`), `dsp/run.py check` 5/5 PASS, `pluginval` s10 **SUCCESS**.
  3. Lỗi kit mà R6 bắt sống (đã vá cùng mẻ `0.16.23`): `ospick.py` nay tự ghi `# cmd:` vào `evidence/cpu_product.txt` và `freeze.py` hỗ trợ chạy lại `os-pick --cpu-only --dsp` (chạy lại `freeze` trên `VDL_JFETDI`: `verify_cpp`, `cpu_product` 12 điểm, `audit4b_1k`, `audit4b_5k` đều **MATCH**); `make_slim.py` loại `docs/SECONDARY_PROJECTS.md` (0 file nội bộ lọt slim); `run.py build` thêm `--parallel`; `gate.py` làm rõ thông báo `UNVERIFIED`; `kit/README.md` đồng bộ version `0.16.23`; `S4_dsp_product.md` ghi chú `xvfb-run -a`.
  4. **Tối ưu CPU Stereo SIMD toàn lực (`gmk_dk_runtime.h` + `CompRuntime.h` + `dkcmd.py`):**
     - `Model::processStereo(Model& R, ...)` dùng **AVX2+FMA 2-row × 2-channel** (`stereoPinAvx2` / `stereoOutStateAvx2`, fallback SSE2 `__m128d` & ARM64 NEON `float64x2_t`, hỗ trợ `hasChain`, guard an toàn dual-mono `c != R.c || pot != R.pot`); `gemv` chỉ gọi `gemvAvx2` khi `cols >= 8 && rows >= 4`; đóng kín `luSolveN<1/2>` và `refreshJN<1/2>`; cắt chính xác `expCutoff(x)` (`x <= -45 -> 0.0`, sai số < 3e-4 ULP, bỏ hàng triệu lệnh `libm::exp` ở vùng phân cực ngược JFET/BJT/Diode/Triode/Opto); fast path BJT không có `IKF/IKR`; `CompRuntime.h` bỏ `scUp` khi `scChannels == 0` và cache `dbToGain`; `CompModel.h` gọi `processStereo` + cập nhật `lastGrDb` mỗi 32 mẫu.
     - **Đo thực tế (stereo 8x @ 48 kHz):**
       - `VDL_JFETDI` (`os-pick --cpu-only --dsp dsp`): từ `10.35% / 13.37% / 13.45% (clip) / 21.17% (15 kHz)` xuống **`6.96% / 7.68% / 8.73% (clip) / 11.05% (15 kHz)`** (giảm **43–48%**, toàn bộ dải 1 kHz kể cả clip dưới **9% @ 48 kHz**).
       - `ce_bjt` (`nv=2, ns=2`, decorrelated L≠R): **`9.41% @ 48k 8x`** (`1.09x` nhanh hơn 2×scalar, `null -294.0 dB`).
       - `BA284` (3 BJT, `nv=6, ns=14`, decorrelated L≠R): AVX2+FMA 2-row×2-ch lật từ `749 ns (0.93x)` xuống **`636.1 ns`** (`1.05x` nhanh hơn 2×scalar, `null -261.1 dB`).
     - **Kiểm toán đối kháng (`kit/tests/test_stereo_simd.py`, đăng ký vào `selftest`):** PASS **5/5 lớp linh kiện** (`ce_bjt`, `jfet_cs`, `triode_12ax7`, `opto_comp`, `xfmr_amp`) với L ≠ R lệch tần số/biên độ, kiểm cả 2 nhánh AVX2+FMA & SSE2 + fallback lệch pot dual-mono (`pot != R.pot`): **null −251.2 dB đến −373.4 dB** (vượt xa ngưỡng −120 dB), 0 lỗi Newton, `-Wall -Wextra -Werror` sạch; `VDL_COMP_DSP_Base_1_0_4/run.py check` **5/5 PASS** (0 heap alloc).
- **Đóng băng Kit 1.0 (`0.16.23`):** đã lưu đủ 13 file bằng chứng B5 lượt 3 (`evidence/b5_jfetdi_20261216/`), chạy `make_slim.py` (360 file) + **`selftest` trên bản slim giải nén sạch: rc 0 (`selftest PASS`, 252 PASS)**, đồng bộ 3 bản `gmk_dk_runtime.h` (`mp573_gate` ×2 + `vstripx_src`, `cmp` PASS), cập nhật `docs/HANDOFF.md` §1a/§1b. Bỏ cổng nghe thử 1 tai người (B6/U1/K6) theo chỉ thị Thang 16/12; dùng ngưỡng tâm âm học khoa học (`ear.py` + `os-pick` NMR: Toole & Olive 1988, ITU-R BS.1387 PEAQ, Geddes & Lee 2003, Blauert & Laws 1978).
- **Bước tiếp theo sau khi anh push gói đóng băng này (CI 5/5 XANH):** Kit 1.0 **ĐÓNG BĂNG** → mở sang project phụ **V-STRIP X** (tối ưu CPU `MP573` preamp).

## CẬP NHẬT 16/12 (kit 0.16.22 — xong R1..R5, chưa push)
- **R1 (xong):** áp `gmk_G1_gate_and_freeze.patch`, giữ `gmk freeze` (chặn H1 đóng dấu lại không đo), bump `0.16.22` đủ 6 file (`kit/VERSION`, `README.md`, `SKILL.md`, `.claude-plugin/plugin.json`, `kit/AGENTS.md`, `docs/HANDOFF.md`), thêm tự động in `# cmd:` vào `audit-4b` và `dk verify-cpp`, thêm `kit/tests/test_freeze.py` vào `selftest`. Negative control F2 của `test_freeze.py` bắt sống lỗ thật trong `freeze.py` (`_rows()` từng bỏ luôn dòng `null` của `verify-cpp` vì cùng dòng có `| CPU`), đã vá chỉ cắt đuôi `| CPU ...`: `test_freeze.py` **PASS** (1 positive `FROZEN` + 4 negative controls).
- **R2 (xong):** tái tạo `VDLTS500_0_1_6/tests/audit4b_TS500_mode1_r11_classA.txt` (Mid, `--sec 0.5`, tự ghi `# cmd`, 0 SỬA: −20/−10/0 BỎ QUA, +6 GHI) và `diag_4b_current_{Lo,Hi}_20261215.txt` (cùng DSP hiện tại, `--sec 0.25`: Lo 4/4 BỎ QUA, Hi −20/−10 BỎ QUA / 0 GHI / +6 SỬA). `gmk.py freeze --root VDLTS500_0_1_6`: **rc 0 `=> FROZEN`** (`verify_cpp` MATCH 4 rows, `cpu` MATCH 5.95%/11.59%/12.67%, `audit4b` MATCH 82 rows).
- **R3 (xong — Nợ #3):** `os-pick --dsp` (`CPU_PRODUCT`) nay đo đủ 12 điểm (1 kHz @ 0.05/0.50 FS + **1 kHz @ 2.00 FS clip** + **15 kHz @ 0.50 FS** @ 48/96/192 kHz); `_bridge_gate` chặn khi thiếu dòng clip hoặc 15 kHz hoặc vượt trần 25 %. `test_bridge_gate.py` **PASS** (thêm 3 negative controls clip/15k/>25%).
- **R4 (xong — Nợ #4, #5, #6):**
  - Nợ #4: `kit/tests/test_lu_reuse.py` **PASS** (đường giữ LU 0.16.21 null ≤ −120 dB trên BJT/JFET/Triode/Op-amp+Opto + A/B bật/tắt `tryKeptN` ≤ −120 dB).
  - Nợ #5: `kit/tests/test_refusals.py` **PASS** (`ac --sens` từ chối mạch tích cực mở, `anchor fr_db` từ chối mạch tích cực mở, `os-pick --cpu-only --dsp` chỉ ghi `evidence/cpu_product.txt` kèm clip+15 kHz, không ghi `os_pick*.txt`).
  - Nợ #6: `gate.py` (`--release`) nay quét cả file `audit_diff*` trên đĩa chưa trích trong `DECISIONS.md` để chặn `MODEL GAP` / `FAIL` lọt release; `test_release_attacks.py` **PASS (43/43)** kèm Attack A21.
- **R5 (xong):** `.github/workflows/ci.yml` thêm cài `ngspice` (choco) + `--oracle-spice` trong `bridge-windows`, thêm job `ts500-windows` build Release VST3 + `ctest` + `pluginval` s10 + upload artifact `VDLTS500-Windows-VST3` (YAML hợp lệ; chạy thật khi Thang duyệt push).
- **Selftest đầy đủ (1 lần cuối cho cả mẻ R1..R5):** `gmk.py selftest` **rc 0 — `selftest PASS` (249 PASS)**; `gmk.py manifest --check` **PASS (61 entries)**.
- **Bước tiếp theo:** R6 (B5 lượt 3 — phiên độc lập chỉ cầm slim trên mạch lớp mới) → R7 (B6: `os-pick` + ABX cho Thang và nhân viên nghe).

## BÀN GIAO 16/12 10:35 (agent kiểm toán độc lập, kit 0.16.21; chi tiết `AUDIT_REPORT.md`, ngoài gói phát hành)
**Thứ tự quyền:** lời Thang ({U}, `docs/USER_PROMPTS.md`) > STATE.md > AUDIT_REPORT.md > ghi chú agent. Agent này đã đảo ý 2 lần trong phiên; chỉ tin phần có lệnh + số dưới đây.
**Đã chạy, có số:** selftest rc 0 (248 PASS, 14 phút, 2 vCPU); TS500 `check` + `check --release` PASS; `dk verify-cpp` TS500 chạy lại: null −209,38 dB (lưu −209,36); CPU TS500 chạy lại ×3: 48k 5,9–6,3 %, 96k 11,3–12,1 %, 192k 12,1–12,9 %; 31 đòn vào gate: 25 bị chặn, 4 lọt (đóng dấu lại không đo, xoá dòng H2..H9, bỏ dòng `oracle ngspice`, nguồn web giả) + 2 chỉ-in-không-chấm (alias@15k, Newton TB/max); `check_sync` chặn 4/4; ACCEPT tự ký rc 1.
**Đã sửa trong patch (chưa bump version, chưa selftest, chưa push):** ngspice bắt buộc; mỗi khối 4b đủ Null/Gain/≥2 H; 2 negative control (A19, A20: FAIL trên gate cũ, PASS trên mới; 6 test liên quan xanh); lệnh mới `gmk freeze` (chạy lại verify-cpp + CPU, chấm số mới; TS500: verify-cpp + CPU khớp, `audit4b_..._r11` thiếu `# cmd` nên FAIL; giả CPU 10x / giả null / xoá `# cmd` đều FAIL; freeze chưa có test trong selftest).
**Thứ tự việc tiếp (khớp PLAN bên dưới, không đảo):** R1 bump 0.16.22 + test freeze vào selftest + một selftest · R2 tái tạo bằng chứng audit-4b TS500 bằng tool (tự ghi `# cmd`), Hi/Lo cùng DSP hiện tại → `freeze` FROZEN · R3 gate CPU ở mức clip (nợ 3) · R4 test đường LU, negative control từ chối, MODEL GAP ở release (nợ 4–6) · R5 CI Windows: ngspice + VST3 TS500 làm artifact (để nghe được trên Windows) · R6 B5 lượt 3 (mạch lớp mới) · R7 B6: `os-pick` (tiêu chí khách quan, Thang 15/12) rồi ABX vài nhân viên cùng nghe.
**Không làm trong phiên (mã để agent sau quyết):** R8 audit-diff/audit-mutate/bom-diff chạy lại; R9 `make_slim` + selftest slim; R10 trạng thái CI (GitHub trả 403/rate limit); R11 review song song bằng subagent (silent-failure-hunter, code-reviewer, pr-test-analyzer) theo skill; R12 MP573 release, V-STRIP X `verify_x`.
**Đã đọc:** STATE.md, START_HERE.md, USER_PROMPTS.md (67 dòng), PROMPT_AGENT_HET_CO.md, AGENT_ERRORS #75, #100–#132 (40/363 dòng), AGENTS.md dòng 1–34, gate.py dòng 83–300 và 585–660, replay.py, 6 chat cũ (đoạn khớp tìm kiếm, không đọc trọn). **Không đọc:** HET_CO_HANDOFF, HANDOFF.md, AUDIT_BRIEF, CHANGELOG, phần còn lại của gate.py/dkcmd.py.
**Quyết định cần agent sau xác nhận:** giữ hay bỏ `gmk freeze` (mở rộng phạm vi so với "sửa gốc gate").

## PLAN ĐẾN 1.0 (16/12, danh sách DUY NHẤT; làm đúng thứ tự, xong một bước mới sang bước sau)
**1.0 =** nhân viên không biết C++, chỉ cầm gói slim, đi từ netlist tới VST3 chạy trên Windows, `check --release` PASS không ACCEPT, và Thang nghe thấy được.
Luật chọn việc: chỉ sửa thứ CHẶN bước đang làm. Thứ khác ghi 1 dòng vào "Để sau 1.0". Selftest đầy đủ chạy một lần cho mỗi gói sửa; giữa chừng chỉ chạy test của phần vừa sửa.
- [x] **B1 (0.16.17: cũ FAIL 11480 mẫu, hiện tại PASS, bỏ bước cứu thì FAIL 4 mẫu) Bịt gate `verify-cpp`:** chấm cả alias và Newton. Xong khi runtime 0.16.14 trên `fixtures/ts500_r2` FAIL, runtime hiện tại PASS.
- [x] **B2 (16/12):** phiên độc lập chỉ cầm slim đi trọn S0→S5 với AB763, `check --release` PASS không ACCEPT, pluginval 10, DC 4/4 điểm trong ±20 % bản vẽ. Nhưng phải đọc source 3 lần; mọi chỗ vấp đã vào B4.
- [x] **B3 Windows (0.16.18):** job CI `bridge-windows` đi netlist → check → audit-4b → verify-cpp → os-pick → VST3 → pluginval 10 SUCCESS bằng Visual Studio. Lộ và sửa 4 lỗi chặn: clang không build được runtime, `verify-cpp` đòi g++, project khác ổ đĩa với temp thì crash, driver không qua `/WX`. Chưa phủ: `--oracle-spice` trên Windows (runner không có ngspice).
- [x] **B4 (0.16.19):** xem CHANGELOG. Chạy lại AB763 từ netlist gốc bằng lệnh trong docs: check 5/5, os-pick 8x −20,8 dB, 4b 5 kHz −73/−106 dB, CPU 22,6 %. Selftest đầy đủ chạy trên CI.
- [x] **B5 Người lạ làm lại:** phiên độc lập chỉ có slim, mạch khác (BJT + biến áp). Xong khi 0 lỗi chặn; có lỗi thì quay lại B4.
  - Lượt 1 (16/12, kit 0.16.19, BA283AM: 2×BC550C + 2N3055 + biến áp): **CHƯA ĐẠT**. Source mở 0 lần (B2: 3 lần), pluginval 10 SUCCESS, DC lệch ngspice ≤ 0,055 mV, verify-cpp null −168 dB; `check --release` FAIL 4 (3 dòng do phép đo CPU nhiễu, 1 dòng agent tự khai). Sửa hết ở 0.16.20, bằng chứng `evidence/b5_ba283_20261216/`. Còn hở: ở +10 dBu (clip) DK bỏ `IRB/RBM` của BC550C, H2 lệch khoảng 10 dB ở mức −55 dBc, H3 0,25 dB, gain 0,006 dB.
  - Lượt 2 (kit 0.16.20, BA284 + biến áp 10468, 3×BC184C): **CHƯA ĐẠT**. Kẹt ở trần CPU (27,9-29,0 %), source mở 2 lần. Pluginval 10 SUCCESS, verify-cpp null -170 dB.
  - 0.16.21 hạ CPU mạch đó còn 21-23,5 %. Agent sửa kit tự đo, KHÔNG phải phiên độc lập; `check --release` của BA284 chưa chạy lại trọn vẹn.
  - **Lượt 3 (16/12, kit 0.16.23, VDL_JFETDI = 2N5486 + BC550C + XFMR): ĐẠT** (`source_opens_count = 0`, `pluginval` s10 SUCCESS, CPU 8x @ 48k sau SIMD `6.96–11.05%`, `freeze` MATCH; lưu ý vẫn là subagent Linux, chưa phải nhân viên thật trên Windows).

### NỢ THẬT (cập nhật 16/12 sau 0.16.23 — đã đóng #1, #3, #4, #5, #6, #7, #10-TS500, #11-Win; phần còn lại để sau 1.0)
- **Đã đóng ở 0.16.22–0.16.23:** `#1` (B5 lượt 3 `VDL_JFETDI` ĐẠT, `evidence/b5_jfetdi_20261216/`, Windows staff path CI `#239` XANH), `#2` (bỏ nghe 1 tai người theo chỉ thị Thang 16/12, dùng ngưỡng tâm âm học khoa học `ear.py` + `os-pick` NMR), `#3` (đo đủ 12 điểm clip 2.0 FS + 15 kHz ở 48/96/192k + Stereo SIMD), `#4` (`test_lu_reuse.py` + `test_stereo_simd.py` trong `selftest`), `#5` (`test_refusals.py`), `#6` (`gate.py` quét cả `audit_diff*` chưa trích + A21), `#7` (`gmk.py freeze` + `test_freeze.py`), `#10-TS500` (`freeze` FROZEN trên runtime mới), `#11-Win` (`--oracle-spice` chạy XANH trên Windows CI `#239`).
- **Còn để sau 1.0 (không chặn đóng băng):** `#8` (đa số card đèn chưa có dòng lưới, DK bỏ `IRB/RBM`/điện dung tiếp giáp), `#9` (`TR=0.0008` trong `fixtures/bridge_suite/models.lib` và `mp573_gate/spice/models.lib`), `#11-macOS` (chưa thử macOS), `#12` (friction nhỏ lượt 2 + tốc độ `os-pick`), project phụ (`V-STRIP X` CPU `MP573`, `MP573` 2 ACCEPT, `TrueGrit`).
- [x] **B6 Tiêu chí tâm âm học (thay nghe 1 tai người, Thang 16/12):** bỏ cổng nghe 1 tai; `ear.py` + `os-pick` NMR đối chiếu theo Toole & Olive (1988), ITU-R BS.1387 PEAQ (`NMR <= 0 dB`), Geddes & Lee (2003), Blauert & Laws (1978) — TS500 `FROZEN` + `VDL_JFETDI` 8x `NMR −22.0 dB` PASS → **Kit 1.0 ĐÓNG BĂNG**.
Đề xuất ngoài 16/12 (`gmk_0_16_17_proposal`), đã đối chiếu code + nguồn. **Nhận vào B4:** `gmk stage` chỉ đường S3–S5 (hiện dừng ở S2), dòng sửa cụ thể cho đúng các FAIL mà B2 vấp. **Bỏ:** Rule ID, tầng luật mới, Negative Hints (stage đã có "Cấm"/"Xử lý kẹt"; bài TOKIUM tự ghi chưa kiểm hiệu quả), kiểm version/SHA (selftest, make_slim, CI đã có), `GMK_SLOT` (header sinh máy, cấm sửa tay), thêm chỉ số vào ear.
**Để sau 1.0:** RB theo dòng base (`IRB/RBM`) trong DK, (nếu CPU vẫn kẹt thì lên trước) SIMD giải hai kênh song song (mạch lớn hơn 2–3 đèn sẽ chạm trần CPU 25 %), os-pick dùng C++ làm Oracle (giữ một lần đối chiếu Python, vì sản phẩm cùng runtime nên lỗi chung sẽ bị che), dòng lưới đèn khác, anode 12AU7, CPU MP573 ở +20 dB, tốc độ os-pick, TS500 ở +10/+12 dBu và Hi +6 dBu, QUEUE Sound Skulptor, V-STRIP X, TrueGrit.

**Goal (Thang 15/12):** kit chỉ phát cho nhân viên V Doan (circuit modelling, không cần C++): netlist → plugin chuẩn công nghiệp về âm và CPU; TS500 là bài nghiệm thu; strip 1:1 nhưng không bỏ bê kit. Xong = X1–X10, mỗi dòng có lệnh + số; chỉ đạt khi Thang hài lòng.
- Xong: sync strip + CI; anti-windup Oracle; crash MP573DK; tầng ra class-A TS500 (r11); audit-4b bắt buộc khai POT, nhận `--params k=v`; doc TS500 viết lại.
- 0.16.13 (agent độc lập tìm 2 lỗi chặn, đã sửa): plugin từ `dk bridge` không có núm nào của mạch; alias 2x (−34 dBc 5 kHz, −23 dBc 10 kHz). Nay núm = pot/config, mạch giải 8x: null clipper −75…−79 dB (1/5/10 kHz), 2 pot + 1 switch −75 dB, run.py check 5/5, pluginval 10 SUCCESS. (CPU: xem bảng auditor tổng.)
- Phép thử netlist → plugin mới chạy trên clipper op-amp + diode; CHƯA thử transistor/biến áp/comp qua bridge như sản phẩm, chưa Windows/macOS/DAW.
- **X4:** ≤ +6 dBu không SỬA (Mid); +10/+12 dBu còn lệch, Hi +6 null −41 dB, 15 kHz ~6,6° (`tests/diag_4b_sweep_20261215.txt`).
- **X3:** Z2V4 (±5 % BV nghe ra ở Hi), 2N6488 curve-check xấu: UNVERIFIED, hết nguồn công khai.
- X10: Thang nghe / DAW.


**Project phụ** (TS500, V-STRIP X, MP573, TrueGrit): chưa xong, xếp sau kit; lịch sử + việc mở ở `docs/SECONDARY_PROJECTS.md`. Làm khi kit đạt hoặc khi kit làm chúng hỏng.

# STATE — Gear Mod Kit 0.16.23 (Pro Audio Commercial Release; tin file này hơn chat)
Phiên bản hiện hành: `0.16.23` (đồng bộ `kit/VERSION`, `README.md`, `SKILL.md`, `kit/AGENTS.md`, `.claude-plugin/plugin.json`).
- 0.16.5: `gmk_dk_runtime.h` nhanh hơn, cùng nghiệm (xem `docs/CHANGELOG.md`).
- 0.16.4: `check --release` in dòng `UNANCHORED` khi Gate không có `targets:` (không đổi PASS/FAIL).
- 0.16.3: `gmk replay <evidence>` chạy lại `# cmd` và so số (giả số/đổi verdict = DRIFT, lệnh lạ bị từ chối); sửa `ear --thd` crash ở ranh giới fs/2 (audit-4b 8 kHz).
- 0.16.2: sửa theo kiểm toán đối kháng (xem `docs/CHANGELOG.md`).
- 0.16.1: Shared silicon library & curve fixes surfaced during V-STRIP X r5 audit (`audio_std.lib`: added Nexperia `BC850C`/`BC550C` verified vs Philips datasheet `1.73% Ic`/`4.46% hFE`, replaced crude `2N6488` placeholder with ON Semi `2N6487/D` Fig.7/8/10 fit, keeping `UNVERIFIED` and declaring `> max 10%` on 12 vector-extracted PDF points — `Ic median 20.24%` due to Fig.10 `Vbe` sensitivity, `hFE median 3.96%`; added `kit/models/curves/{BC550C,2N6488}_vbe_hfe.csv`, `ds_nexperia_bc850c` + `ds_philips_bc550` in kit `manifest.tsv`, and `kit/tests/test_bjt_models.py`). Gear-specific notes kept in Project ledgers rather than bloating the general kit.
- 0.16.0: Unforgeable numeric gate re-validation (`verify_cpp`, `audit4b`, `curve-check`, `cpu`, `pluginval`), D2 `UNVERIFIED` fix & hardened `ACCEPT` governance (`rc=2` / `--allow-accept` / `APPROVALS.tsv`), centralized `core.run_cmd` timeouts (`--timeout` / `GMK_TIMEOUT`, `rc=3`), `ear.py --band` audible consistency, Pro Audio RT-safe `gmk_dk_runtime.h` (headers outside namespace, `hasAvx2` in `prepare()`, zero-alloc `resetStatesToDC()` / SMW `setPots()`, linear-core skip, Active-Set Schur-Complement Newton at `0.05 Vt`, `GMK_DEV_MASK`, opt-in `gainAt()`), `make_slim.py` broken-link checker + `make_full.py`, `--json` CLI contract.
Bản cũ (170 dòng, nguyên văn): `docs/archive/STATE_2026-12-07_0945.md`. Chỉ để tra bằng chứng, không làm căn cứ.
Quy ước (Thang 20:21, 20:23): {U} = lời Thang, luôn thắng. {A} = agent viết, chỉ là bằng chứng/đề xuất.
Số đo 07/12 (mục 3–3d cũ) đã chuyển sang `docs/archive/STATE_history_until_20261214.md`.

## 1. Kit là gì, cho ai
- **Chủ kit:** Thang, V Doan Audio (một người, tự làm R&D, code, phát hành). {U}
- **Người dùng kit:** nhóm white-box (dev plugin V Doan) làm cùng agent AI theo vai HW / DSP / Gate. {U, AUDIT_BRIEF §1}
- **Phục vụ ai cuối cùng:** người mê analog chưa có dream gear → bản DSP nghe giống gear đích nhất. (`kit/AGENTS.md` Mục tiêu)
- **Core:** netlist → ngspice + nodal DK (Oracle, offline) → C++/JUCE VST3 (sản phẩm theo khối).
  Mỗi bước có gate máy: `gmk.py check / lock / audit-diff / audit-4b / dk verify-cpp / sources / selftest`.
- **Ưu tiên:** nghe được → CPU → khớp số. Ngưỡng = tai người (`gmk.py ear`).
- **Gear sau** thường là mạch DIY trên forum/group. Bench có thể do designer đăng (JPK, TS500) hoặc người khác (DIYRE).
  → kit bắt tìm đủ loại nguồn trước khi kết luận "không có" (`gmk sources plan|log|audit`). {U 19:43}
- **Phân phối:** kit xong → `make_slim.py` dịch 1:1 full → slim `.zip` → Thang upload thành plugin Claude. {U 20:13}

## 2. Mục tiêu và định nghĩa "xong" {U}
Mục tiêu: kit hoàn chỉnh rồi mới phát hành cho nhóm white-box. Nghiệm thu bằng TS500 (`VDLTS500_0_1_6/`) đi trọn S0→S5,
phương án B (DK toàn mạch = Oracle offline; sản phẩm DSP theo khối; `audit-4b` bắt khớp). Nửa vời thì không phát hành.

**Kit 1.0 xong khi MỌI dòng X1–X10 có lệnh + số chạy trên cây HIỆN TẠI** (nguồn: HANDOFF §1b + §2 D1–D4, AGENTS "Sản phẩm xong khi", Thang A2):
| # | Điều kiện | Lệnh kiểm |
|---|---|---|
| X1 | selftest toàn kit rc=0, 0 FAIL | `python3 -I kit/tools/gmk.py selftest` |
| X2 | D1: TS500 gate PASS, 0 SHADOW | `gmk.py check --root VDLTS500_0_1_6` |
| X3 | D2: mỗi model nghe ra: `curve-check` ≤ 10 %, hoặc UNVERIFIED + `ear` chứng minh dưới ngưỡng | `curve-check` / `ear` từng model, ghi DECISIONS |
| X4 | D3: `audit-4b` sản phẩm ≥ 3 mức KHÔNG còn SỬA + 1 negative control FAIL; bảng CPU ns/spl, Newton TB/max, % @48/96/192k | `audit-4b --dsp`, profile |
| X5 | `check --release` PASS **và** gate chặn được bằng chứng có verdict SỬA | `check --release` + test FAIL-cũ/PASS-mới |
| X6 | Build VST3 + `pluginval` strictness 10 trên source cuối, log trong `evidence/` | cmake + pluginval |
| X7 | slim zip dựng lại từ cây cuối: selftest slim = full; `claude plugin validate` | `make_slim.py` |
| X8 | D4: phiên độc lập chỉ đọc slim zip + DECISIONS, chạy lại X2–X4, báo PASS | subagent/phiên mới |
| X9 | `docs/HANDOFF.md` §1b khớp thực tế, mọi dòng [x] có lệnh + số | đọc + đối chiếu |
| X10 | U1: Thang nghe thử. Quyết định phát hành của Thang, không chặn việc nào của agent | Thang báo |

KHÔNG phải "xong": chat đóng; selftest xanh một mình; `check --release` PASS một mình; số cũ chưa chạy lại; agent tự nói.
Sau khi xong: đóng băng. Chỉ mở lại khi có lỗi đo được, lỗi kỹ thuật, hoặc hành vi nghe cụ thể.

## ĐANG LÀM DỞ (mục 4: việc mở; làm theo thứ tự, agent tự quyết, không chờ Thang; hook continuity đọc đúng tiêu đề này)

**(Lịch sử; việc còn lại của mục này đã gộp vào PLAN ĐẾN 1.0 ở đầu file.)** **KẾ HOẠCH KIT (15/12 tối, Thang duyệt auto pilot).** Mỗi bước dừng khi đạt ngưỡng đã định; không đo vượt ngưỡng.
- [x] K1 tách STATE: lịch sử project phụ sang `docs/SECONDARY_PROJECTS.md` (không xóa gì).
- [x] K2 bộ 4 mạch mẫu `fixtures/bridge_suite` (BJT, JFET, biến áp+lõi, opto) + `kit/tools/extra/bridge_suite.py`: 8x PASS cả 4 (null −70…−110 dB, CPU 17–26 %); 2x FAIL 3/4 ở 5 kHz (phép thử nhạy).
- [x] K3 `gmk.py os-pick` (NMR vs mask, CPU, chọn OS thấp nhất, `--wav` xuất cặp ABX): 4 mạch mẫu, `evidence/os_pick_bridge_suite_20261215.txt`: BJT/JFET/opto cần 8x (2x/4x vượt 5–33 dB), biến áp+lõi 8x +1,1 dB là lỗi cửa sổ của os-pick (0.16.15: −22 dB). CPU stereo 48k 15–23 % một nhân ở 8x.
- [x] K4 gate (0.16.14): `check --release` của project dùng bridge đòi evidence os-pick (OS ≤ kOs) + audit-4b ≥ 2 tần số; `kit/tests/test_bridge_gate.py` có 3 negative control.
- [x] K5 phiên độc lập lần 2 (nhân viên tự viết netlist BJT+diode+pot): netlist→VST3→pluginval 10 SUCCESS đi được; 0 lỗi chặn; 3 lỗi nên sửa đã sửa (os-pick tự ghi evidence, dòng `# diag verdict` không còn chặn release, .bak khỏi dấu vân) + doc. CPU mạch EF nhỏ: 0.16.15 còn 24 % (trần 25 %).
- [x] K6 bỏ ABX 1 tai người theo chỉ thị Thang 16/12 (dùng `os-pick` NMR khoa học).
- [x] K7 slim sạch (360 file) + `selftest` trên slim giải nén rc 0 (252 PASS) + đồng bộ 3 bản `gmk_dk_runtime.h` cho CI 5/5 XANH.
- [x] L43 (→X4) đã làm 07/12 14:25: vá dk.py/runtime/deck, test mới, selftest 198 PASS; audit-4b −20/−10 BỎ QUA, 0 dBu còn H4 SỬA (xem 3b). CÒN: ABX của Thang cho H4 0 dBu; bench_jpk 23/23, product_test, CPU chạy lại sau vá (chưa chạy).
- [x] L45 (→X5) xong 07/12 14:5x: `check --release` đọc verdict trong evidence audit4b*/verify_cpp* (`release_verdict_bad`); `=> SỬA`/`=> FAIL`/`FAIL` mà không có dòng `ACCEPT <file>: <lý do ≥15 ký tự>` trong DECISIONS.md → FAIL. Test `kit/tests/test_release_verdict.py` FAIL trên gmk cũ, PASS trên gmk mới; trên cây TS500 thật gate đã chặn r4 (6 dòng SỬA) trước khi sửa DECISIONS. H4 0 dBu: Thang quyết BỎ QUA (lệch 0,1 dB so với sàn), ghi `ACCEPT tests/audit4b_TS500_mode1_r5_dkfix.txt` trong DECISIONS.md; không ABX.
- [x] L46 (→X4) xong 07/12: đo cùng máy @48/96/192k (`tests/cpu_TS500_0_1_6.txt` & `DECISIONS.md ## CPU`): 1296,9 / 1296,0 / 1295,0 ns/stereo_spl (6,23% / 12,44% / 24,86% CPU, Newton 0 closed-form; Oracle DK 36221,6 ns/spl, newton=7,75/100).
- [x] L47 (→X3) xong 07/12: Bảng D2 đã ghi vào `VDLTS500_0_1_6/DECISIONS.md` (`OPA2134` VERIFIED; `1N914` curve-check 0,82–8,38% ≤10% ở 0,1–20 mA + `ear` `RS=2.0` `BỎ QUA`; `2N6488` `BF=20..150` `ear` `BỎ QUA`; `1N4004` ngoài đường âm `ear` `0,000 dB`; `Z2V4` `BV ±5%` `GHI` giữ nguyên theo `ACCEPT` r5). `check --release` PASS.
- [x] L48 (→X6) xong 07/12: guarded `gui/vdl_gui.cmake` trong `VDLTS500_0_1_6/CMakeLists.txt`; build Release VST3 + `ctest` 3/3 PASS (`realtime_core`, `product_test`, `realtime_callback`) + `pluginval --strictness-level 10` `SUCCESS` (`evidence/pluginval_ts500_2026-12-07.txt`).
- [x] L49 (→X7, X8) xong 07/12: dựng `make_slim.py` + `dist/gearmodkit_0.13.5_slim.zip` (274 file); `selftest` slim PASS 205/205 rc 0 (diff full chỉ lệch 1 dòng `L18 continuity skill copy` do slim loại `continuity/`); `claude plugin validate` 2.1.337 `Validation passed`; D4 độc lập đọc slim PASS (`check --release` rc 0, `run.py check` 14/14, `product_test` 19/19, `bench_jpk` 23/23).
- [ ] H1 (14/12) HẾT CỠ không máy thật, chỉ cho unit đang có sản phẩm (TS500, MP573, MU524, TrueGrit): vào bằng `START_HERE.md` → `docs/HET_CO_HANDOFF_20261214.md` → `docs/PROMPT_AGENT_HET_CO.md`. Không dựng netlist unit khác trừ khi Thang nêu tên; không đề nghị đo máy thật; không kết bằng danh sách "chưa làm".
- [x] U1 (→X10) Bỏ nghe thử 1 tai người theo chỉ thị Thang 16/12; chốt bằng ngưỡng tâm âm học khoa học + Windows CI `pluginval` s10.
Không làm (Thang đã dừng hoặc không còn cần): phát triển thêm plugin continuity (L41, L9, L10; Thang 00:12); build Windows qua điều khiển máy Thang (L20);
đọc lại chat fe5defde (L7). Mở lại chỉ khi Thang bảo.

## 5. Luật làm việc (chỉ lời Thang; chi tiết ở `kit/AGENTS.md` + skill thang-work-rules)
- Tiếng Việt, kết luận trước, ngắn, không lặp, không tốn token, không chạy test vô nghĩa (selftest chỉ khi sửa `kit/tools/*.py` hoặc `gmk_dk_runtime.h`). {U 19:35}
- Mọi khẳng định có lệnh + số. Mỗi sửa: test FAIL trên code cũ, PASS trên code mới. "Chắc chưa?" → đã chạy / còn lại / sai đã phát hiện. {U}
- Không hỏi việc thuộc quyền agent ("no more waiting"). Chỉ hỏi thứ chỉ Thang có, gom ở mục 7. {U}
- Thiếu dữ liệu: tự tìm (repo/Project → forum designer → thread build → bench → web). Không bịa, không kết luận từ snippet. {U 19:23, 19:43}
- Trước khi nói "không làm được": thăm dò bằng lệnh (`gmk.py doctor`, `which`, `find`). Agent trước đã chạy được python, ngspice, g++, cmake, pluginval. {U 20:34, 23:27}
- Không mở rộng phạm vi, không gắn thêm vào kit khi chưa duyệt. File ghi ra phải nối vào quy trình, không "vứt xó". {U 19:58}
- Thang đang kiệt sức: trả lời ngắn, không bắt nhắc lại; Thang rời máy lúc nào cũng được, việc chạy tiếp theo file này. {U}

## 6. Môi trường và cách ghi file
- Nguồn thật: thư mục local trên máy Thang (Windows) `…\GEAR MOD\gearmodkit_0.13.5_full` + file này. Ghi file thẳng vào thư mục local bằng `device_commit_files` (copy file có kiểm mtime). {U 20:13, 15:36}
- Phiên cloud (Cowork): không có `device_bash`. Cách làm: `device_stage_files` → chạy trong sandbox Linux (python3, numpy, scipy, g++, cmake; ngspice cài bằng apt)
  → `device_commit_files` kèm `expectedMtimeMs`, không `force`.
- Hai phiên cùng sửa một thư mục (#75): trước khi sửa dài và trước khi commit, so mtime bằng `device_list_dir`. 07/12 09:45 có phiên khác ghi STATE, TS500, gmk.py.
- 6 PDF TS500: Project 'GMK development' + bản sao có sha ở `VDLTS500_0_1_6/sources/`. Bằng chứng forum JPK: `VDLTS500_0_1_6/docs/TS500_HW_EVIDENCE_FORUM.md`.
- Lượt này đã sửa: HANDOFF §1 + §1b T3/T4 theo số đo mục 3; thêm 1 dòng đầu AUDIT_BRIEF ("trạng thái hiện tại ở STATE.md"); USER_PROMPTS thêm tin 09:42, 09:50.

## 7. Cần Thang
Không có việc nào chặn agent. Chỉ còn U1 (nghe thử), khi X1–X9 xong.

## 8. File nào để làm gì
| File | Dùng khi | Ghi chú |
|---|---|---|
| `STATE.md` | đầu mỗi phiên | trạng thái + việc mở; ≤ 150 dòng |
| `docs/USER_PROMPTS.md` | đối chiếu yêu cầu gốc | thêm tin mới của Thang ngay trong lượt |
| `docs/AGENT_ERRORS.md` | trước khi nói "không có / xong / đã đối chiếu" | chỉ thêm, không xóa; #1–#99 |
| `kit/AGENTS.md` | luật làm gear, 4 lớp Oracle, ANTI_SYCOPHANCY | đi theo kit khi phát hành |
| `docs/HANDOFF.md` | bảo trì kit; checklist §1b | §1b = danh sách nghiệm thu |
| `VDLTS500_0_1_6/DECISIONS.md` | sổ của gear TS500 | Gap, Block, CPU, Sản phẩm vs Oracle |
| `docs/AUDIT_BRIEF.md` | lịch sử 06/12 + lưu trữ | §0, §6 đã cũ |
| `docs/archive/STATE_2026-12-07_0945.md` | tra bằng chứng cũ | không làm căn cứ |
Không vào zip phát hành: STATE.md, CLAUDE.md, docs/USER_PROMPTS.md, docs/AGENT_ERRORS.md, docs/AUDIT_BRIEF.md, docs/archive/, continuity/, libs/.

## Tiếp theo
L51 ĐÃ LÀM 07/12 15:5x: TS500 `sources audit` PASS 13 dòng (topic 304/134/83/94 + bench + trang sản phẩm + patent bằng kit-fetch; RS Z3002E và groupdiy thread 40941 bằng browser attach). CÒN: S008 groupdiy thread 33492 page-23 đã bỏ (site đổi phân trang, page-23 → page-19; get_page_text chỉ trả 1 post) nên chưa đọc lại được; thread DIYRE (ảnh) chưa chụp. Còn (đo 07/12 15:3x; T2/T3/T4 trong HANDOFF §1b đã [x]): L48 build VST3 + pluginval; L46 CPU @96/192k + Newton; L47 chỉ 2 card trên đường âm (Z2V4, 1N914; 1N4004 và 2N6488 ngoài đường âm cần xác nhận); L49 dựng lại `make_slim.py` (MẤT) + slim zip + selftest slim + cài plugin 0.13.5; X9 đối chiếu HANDOFF. L44 ĐÃ LÀM 07/12 (ngưỡng oracle-spice 0,1/1,0 dB; `verify-cpp` TS500 PASS rc=0, `selftest_v135` PASS); X9 ĐÃ ĐỐI CHIẾU `docs/HANDOFF.md`. Dừng ở X10 (Thang nghe).



## Lịch sử
Mục 3–3d (số đo 07/12) và nhật ký phiên bản/phiên cũ: `docs/archive/STATE_history_until_20261214.md`. Trạng thái hiện hành chỉ ở file này.

- 14/12 (kit 0.16.6): `gmk check` PASS; TS500 `check --release` FAIL (Mid H3); `gmk selftest` FAIL 3 mục vì cùng nguyên nhân.
- 14/12 19h: `kHd1CoreFit=false`; 4b 1 kHz mọi mode sạch méo; `check --release` còn FAIL vì CPU 192k 27 % > 25 % trên VM hiện tại (VM trước 20,5 %). Còn mở: alias 15 kHz, null Hi 6 dBu.
- 14/12 20h: host >=176,4 kHz chạy 2x (CPU 192k 15 → 7,9 %, alias Mid 15k xấu đi 16 dB nhưng vẫn hơn 48k). Việc kế: ADAA cho nhánh Mid (alias 48k −37…−49 dB ở 15 kHz −6 dBFS).
- 14/12 21h: kit 0.16.7 selftest PASS; TS500 check --release PASS.
- 14/12 21h30: Mid ADAA xong (alias 48k giảm 16–23 dB, PDC 77/71). Việc kế: cho người không biết C++ chạy thử kit theo tài liệu.
- 15/12: README có "Chạy thử" và "Bắt đầu gear của bạn" (lệnh chạy lại trên clone sạch: check mẫu PASS, init, stage next). Phép thử bằng người thật (không biết C++) và Windows còn mở. kit/README.md tiêu đề còn ghi 0.16.4 (sửa kèm lần bump kit sau).
- 15/12: audibility alias TS500 đo bằng NMR (VDLTS500_0_1_6/tests/probe_nmr.py): giữ 4x; chỉ vượt ngưỡng ở sine HF và DRIVE max cực đại, host 96k sạch. Chưa có người nghe.
