# AUDIT_REPORT — V-STRIP X 0.1.0-r3 + kit 0.15.3 (2026-12-10)
Giới hạn Thang đặt: chỉ 5 điểm yếu đầu của AUDIT_HANDOFF §4, mỗi điểm một lần chạy. Cập nhật ngay sau mỗi điểm.

## Đã chạy
- sha256 mọi canonical (src r3, VST3 r3, reemit, kit full/slim, patch, TGL, MU524, gate_root, 3 header MP573X): KHỚP bảng §2. (chạy lại, tự tính)

### W1 MU524 version — XONG
Kết quả: zip `1_2_1` chứa code 1.2.1 thật, nhãn lệch. Bằng chứng: CMakeLists.txt:5 `VERSION 1.2.1`, DECISIONS.md:1 "1.2.1 (2026-11-26)", CompModel.h:1/131/162 ghi thay đổi 1.2.1 (alpha_eff 2.93875, p 16), tests/runtime_check.cpp:151 assert 2.93875 (khớp code). Nhưng `VERSION`, README.md, HANDOFF_MU524.md, params/scorecard json còn ghi 1.2.0.
Mức: Medium (nhãn tài liệu, không ảnh hưởng DSP). Không sửa (donor khóa byte-identity).

### W2 Nguồn gốc binary — XONG (PASS, tự chạy)
Build sạch từ `VDLVStripX_0_1_0r3_src.zip` (JUCE 8.0.12, Release, thư mục mới): BUILD_RC=0, `ctest` 3/3 pass (native_check, sc_check, callback_check, 66,5 s).
So .so build sạch với .so trong `VDLVStripX_0_1_0r3_linux_vst3.zip`: cùng kích thước 10 694 088 B, `.text` trích bằng objcopy trùng sha (ff110b087a8900d7), chỉ lệch 26 byte (không phải code; sha file khác nhau do đó). Kết luận: .so trong zip r3 = code của src r3. Mối lo "build trong thư mục r2" không còn lỗ về nội dung. Còn thiếu: bằng chứng sha nối trong repo (chưa ghi) — Low.

### W3 audit-4b dưới kit 0.15.3 — XONG một phần (30 Hz)
Chạy lại 30 Hz +4/+14 dBu bằng kit 0.15.3 (không còn 0.15.2), header r3b, đúng điều kiện `--rs 150 --load OUT_P,OUT_N=24k`: null −107,1 dB (+4) và −97,6 dB (+14), cùng số với bằng chứng 0.15.2 (−107,1 / −97,6). 0.15.3 chấp nhận header không stamp (dòng "dsp stamp: none", không crash, không FAIL).
Negative control (runtime r2 1572142e, cùng lệnh, +14 dBu): FAIL, null −49,8 dB, H2 −57,2 vs −89,1 dBc, rc 1 ("verdict SỬA"). Khớp C6 đến từng số. Gate này có răng.
Chưa chạy lại: 20/50 Hz, 1 kHz, 15 kHz (giới hạn ngân sách của Thang). Quan sát (Low): verdict từng mức hiển thị "BỎ QUA" khi null PASS nhưng THD dưới ngưỡng ear; đọc PASS dựa vào dòng Null, không phải dòng `=>`.

### W4 K3 timeout — XONG (không phải treo)
Chạy riêng lệnh K3 (fixtures/ts500_r2, level −10 dBu), đo thời gian: tổng 71 s, rc 0, `null −178,62 dB PASS, dc 1,1e-07 V PASS, newton=115,69/200`, nhưng DK bench trong tay chỉ 0,1x realtime (43 µs/mẫu). Trần 120 s nằm ở `dkcmd.py:671` (subprocess của binary đã compile); selftest đầy đủ chạy chung với lệnh khác nên vượt. Kết luận: timeout do tốc độ máy + trần 120 s cố định, không phải treo. (Medium) trần cứng 120 s làm selftest full đỏ giả trên máy chậm. Ghi chú: mô hình TS500 DK full-Newton 0,1x RT chỉ là bench của verify-cpp, không phải đường chạy của plugin (plugin chạy 22,8 %).

### W5 CPU r3 — XONG (tái hiện)
Máy cloud hiện tại, `b/bench` từ build sạch, 3 lần 48 kHz nominal: 22,98 / 22,42 / 22,79 % (tuyên bố 22,8 %). gain=10 level=10: 48 kHz 72,1 % (tuyên bố 70,2 %), 96 kHz 132,8 % (tuyên bố 130,3 %). Tuyên bố đúng.
Phát hiện (High về dùng, không về độ chính xác): ở 96 kHz với Gain và Level cao nhất, plugin dùng 133 % một core: không realtime, sẽ vỡ tiếng trong DAW. Plan không có ngưỡng CPU, Windows chưa đo. Không phải lỗi gate; cần quyết định (giảm OS hoặc fast-path khi >88,2k) trước khi freeze nếu hỗ trợ 96k.
Chưa chạy: so xen kẽ r2/r3 (cần build r2).

## Chưa chạy (ngoài 5 điểm theo giới hạn Thang)
Điểm yếu 6–13: LA502 netlist, ACCEPT_SRC, `gmk check` MP573, MP573DK độc lập (#9, đọc handoff: vẫn mang lỗi fast-path, chỉ nguy hiểm nếu ship riêng), lõi T1/T2 so phần cứng, 7 gate corrections (#11, chưa kiểm từng cái có nới để qua không), ma trận đòn `check --release`, verify_x 16, pluginval, validator 47/47. Không chạy selftest đầy đủ.

## Kết luận một câu
Trong 5 điểm yếu đầu không tìm thấy lỗi làm sai âm thanh hay làm PASS giả: binary r3 khớp src, audit-4b dưới 0.15.3 khớp và negative control FAIL đúng. Hai điểm cần xử lý: CPU 133 % ở 96 kHz hot (quyết định thiết kế) và nhãn MU524 lệch. Chưa đủ cơ sở nói "freeze được": còn #6–#13 và ma trận đòn chưa chạy.

## Sửa code
Không sửa gì.

---
# Phần 2 (bỏ giới hạn 5 điểm, theo yêu cầu Thang 10:55Z)

### C10/#8 `gmk check` MP573 (kit 0.15.3) — chạy lại
- `check . --decisions docs/DECISIONS_MP573.md` (gate_root.zip): `=> PASS (2 ACCEPT chờ người duyệt)` rc 0. Tái hiện đúng.
- **`check --release` cùng root: `=> FAIL (9)`** (verify_cpp_LINE30_noload, audit4b_LINE30_1k_2x, audit4b_LINE30_15k_2x, cpu_LINE30_win: thiếu `# dsp sha256` stamp, thiếu netlist sha 42b27d1c, có dòng verdict FAIL "dsp stamp: none"). Bằng chứng trong `reports/` là bản MP573DK độc lập cũ (kit 0.15.2/0.10), không phải X r3. AUDIT_HANDOFF chỉ nêu `check` PASS, không nêu release FAIL. **Mức: High (tuyên bố "gate PASS" chỉ đúng với `check` thường).** Cách sửa nhỏ nhất: chạy lại verify-cpp / audit-4b / cpu dưới 0.15.3 trên header X và thay file trong `reports/` (hoặc xin ACCEPT có chữ ký Thang cho từng file).
- **Lỗ: `check` PASS khi sửa DSP header.** `check_sync: PASS 0 constants checked ... 18 lines skipped (gmk:off)`. Sửa 1 hằng ma trận trong `dsp/source/mp573_dk.h` (`{0,0,0.00066..}`→`0.00166..`): `check` vẫn `=> PASS` (rc 0); `check --release` mới FAIL (nhưng đã FAIL từ trước). Netlist đổi (`R1 6k8→6k9`) thì FAIL đúng ("file changed after lock" + "STALE ... generated from netlist sha256 42b27d1c"). Mức: Medium (kit sinh header, đường tấn công cần sửa tay header; release chặn qua stamp).
- **Bù lại, kiểm độc lập:** `dk emit` lại bằng 0.15.3 từ netlist R2 (cùng `--config`, `--rs 150 --load OUT_P,OUT_N=24k`) → thân `mp573_dk.h` **byte-giống** header trong X (md5 cùng, 9 913 B sau khi bỏ dòng đầu). Header trong X đúng là emit của netlist 42b27d1c. Khác biệt duy nhất: header X thiếu dòng `// gmk dk circuit | rs 150 | load OUT_P,OUT_N=24k | gnd GND,0V` mà 0.15.3 thêm (#3 đã biết; Low, thêm bằng re-emit hoặc chèn dòng).

### Ma trận đòn `check --release` (kit 0.15.3, trên VDLTS500_0_1_6 baseline PASS 1 ACCEPT)
Tự chạy, mỗi đòn reset từ bản sao:
| # | Đòn | Kết quả |
|---|---|---|
| 1 | evidence = "hello" | FAIL (8) đúng |
| 2 | file ACCEPT bị làm xấu (sha không đổi lại) | FAIL đúng |
| 3 | **agent làm xấu file ACCEPT rồi tự hash lại dòng ACCEPT** | **PASS rc 0** (chỉ in "1 ACCEPT chờ người duyệt") |
| 4 | compile FAIL | FAIL đúng |
| 5 | oracle NOT RUN | FAIL đúng |
| 6 | sha netlist cũ | FAIL (2) đúng |
| 7 | Gate thiếu `lib:` | FAIL (4) đúng |
| 8 | sửa ngưỡng "PASS <= -120 dB"→"-1 dB" trong evidence | **PASS** |
| 9 | **sửa số null −198.10 → −50.00 dB, giữ nhãn PASS** | **PASS rc 0** |
| 10 | số xấu + nhãn FAIL | FAIL đúng |
| 11 | thêm dòng rác vào cpu evidence | FAIL |
| 12 | sửa source/DspCore.h sau stamp | FAIL (3) đúng |
| 13 | sửa hằng ModelData.h | FAIL (3) đúng |
| 14 | xoá sources/ev | FAIL đúng |
Kết luận kit: **High** — gate đọc chữ: ai viết nhãn "PASS" (hoặc hash lại dòng ACCEPT) thì qua; không chạy lại số. Đây là thiết kế đã biết của loại gate này nhưng nghĩa là `check --release` PASS **không** chứng minh số; bằng chứng số phải do audit chạy lại như báo cáo này. Fix nhỏ nhất: parse số null/gain và so với ngưỡng thay vì tin nhãn; ACCEPT phải gắn sha của dòng và in rc ≠ 0 khi file được ACCEPT đang FAIL-labelled (hoặc ghi người duyệt). Không sửa kit (ngoài phạm vi, chưa có fix chắc chắn).
Chưa chạy trong ma trận: ACCEPT trong code fence, xoá D2, model UNVERIFIED không dùng, sources tự ký tool=kit-fetch, đột biến test bằng `pass`.

### C4 same_files — chạy lại
19/19 (TGL 1.3.3 từ pc_mirror, TS500 0.1.6 từ kit, MU524 zip, MP573X) `RESULT: PASS`. Negative control: nối `// x` vào `CompModel.h` của MU524 → `RESULT: FAIL ['mu524/CompModel.h']` rc 1. Có răng. Lưu ý: nhánh mp573 so X với `x/r3/MP573X` (tự tham chiếu), neo sha nằm ở AUDIT_HANDOFF §2 (đã khớp).

### C2 verify_x — chạy lại
Build ablation 5 render + ts500_render từ src r3 sạch; `verify_x.py render x ts500_render` → **16 PASS / 0 FAIL, RESULT PASS rc 0**, số khớp thang tuyên bố (cal ±0,01 dB, alias-strip +0,19 dB, alias-driver +0,02 dB). Negative control: dùng `render_ID` (ablate preamp+dyn+driver) làm render chính → cal FAIL (−17,519 dBFS) và gr FAIL (GR 0). Có răng.
Quan sát (không gate, thực): `[INFO] alias +20 dB over 0 VU (trim +10, −8 dBFS, 19,1 kHz): −15,28 dBc`; alias tuyệt đối tệ nhất −32,48 dBc ở 19,1 kHz @44,1k trim +10. Medium về âm thanh ở vùng đẩy cực mạnh, chưa nghe; plan không đặt ngưỡng này. Timing=1 (Slow) và 2 (Auto) cho GR bằng hệt (9,40/13,15/17,35 dB): có thể Auto = Slow ở trạng thái ổn định, nhưng cần xác nhận động học Auto.

---
# Phần 3 — kit 0.15.3 + tính trung thực AUDIT_HANDOFF (không phụ thuộc binary X)

**Thay đổi phạm vi (11:02Z):** thread CPU đang tạo r4, nên phần audit X trên r3 dừng. Chờ r4 (chạy một lần): audit-4b MP573 đủ tần số (20/50 Hz, 1 kHz, 15 kHz — em đã kill các job nền), pluginval/validator (C3), CPU/bench (C8) và build/ctest/so binary lặp lại (W2 trên r4), same_files + verify_x trên r4. Kết quả r3 ở trên (W2, W3-30 Hz, W5, C2, C4) chỉ có giá trị cho r3, không tính cho r4.

## K1 test_v0153 — chạy lại
- 0.15.3: `PASS (0.15.3 regressions)`, 23 check PASS + dòng tổng, 0 FAIL.
- 0.15.2 (dựng bằng `patch -R` từ patch đã ghi): 3 PASS (F1d, F4c x2 — đúng là các control) và **29 dòng FAIL**. AUDIT_HANDOFF ghi "20 FAIL / 3 PASS": hướng đúng, **số FAIL không khớp** (29 dòng, nhiều dòng thuộc cùng một check). Mức: Low (sai số trong sổ, không ảnh hưởng kết luận). Test có răng: đỏ trên 0.15.2, xanh trên 0.15.3.
## K2 selftest --fast — chạy lại
0.15.3: `selftest --fast PASS`, rc 0, 146 dòng `: PASS`, bỏ qua khối chậm v090/v100/wp4/wp5/v120/v135. "148 ok" của sổ không in ra ở output này nên không đối chiếu được con số, chỉ đối chiếu được rc 0. Không chạy selftest đầy đủ (theo giới hạn).
## K3 (timeout) — xem W4: 71 s, rc 0, không phải treo; trần cứng 120 s ở `dkcmd.py:671`.
## Kit — các phát hiện khác (tự chạy / đọc)
- (High, đã tái hiện) Gate `check --release` tin chữ trong evidence: sửa số null −198,10→−50,00 dB giữ nhãn "PASS" → PASS rc 0; agent làm xấu file ACCEPT rồi hash lại dòng ACCEPT → PASS rc 0 (xem ma trận phần 2). Đây là lỗ lớn nhất của kit: PASS của gate không chứng minh số.
- (Medium) `STATE.md` trong gói 0.15.3 vẫn là bản viết 07/12, nói "repo 0.13.5", trong khi `CLAUDE.md` bảo "tin file này hơn chat". Phiên bản trong README/AGENTS/VERSION/plugin.json/MANIFEST đều 0.15.3 (khớp); chỉ STATE lỗi thời. (Tái hiện: `grep` STATE.md)
- (Low) 8 trên 102 lệnh `subprocess.run` không có `timeout` (vd `dkcmd.py:605,667,724`, `audit.py:68-69`, `stage.py:159`): một ngspice treo sẽ treo gate. Đọc code, chưa tái hiện treo.
- (Low) Slim: tài liệu của dự án tham chiếu TS500 (DECISIONS/START_HERE) trỏ tới `docs/...`, `evidence/...` mà slim loại bỏ (7 tham chiếu). Slim không trỏ file thiết yếu cho gate (selftest slim chưa chạy lại).
- Quét bảo mật: không có `shell=True`, `pickle`, `extractall`, `exec`. `urlopen` có timeout (`sources.py:333`, `download_wp1_sources.py:38`); `eval` chỉ là phương thức thiết bị DK.
## AUDIT_HANDOFF — tính trung thực
- sha256 mọi canonical: khớp. Mọi đường dẫn nêu trong file tồn tại (3 đường `gearmodkit/...` nằm trong full zip, đúng như ghi).
- Sửa sổ #12: `verify_x` "16 PASS" đúng (em đếm 16 `[PASS]`, 0 `[FAIL]`); `audit4b_r3_1000.txt` đúng là 0 byte.
- **Sai/thiếu so với thực tế:** (1) C10 chỉ nêu `check` PASS, **không nêu `check --release` FAIL (9)** trên root MP573; (2) K1 "20 FAIL" thực đo 29 dòng; (3) §3 nói "Đã chạy: có" cho C5 mà bằng kit 0.15.2 — sổ có ghi, đã kiểm lại dưới 0.15.3 chỉ ở 30 Hz.
- Chưa đối chiếu: 7 "Gate corrections" trong DECISIONS_X (#11), LA502 78/78 (#6, đọc ảnh bằng mắt), ACCEPT_SRC (#7), MP573DK độc lập (#9), lõi T1/T2 so phần cứng (#10).

## Kết luận một câu (cập nhật)
Không thấy lỗi làm sai âm thanh ở phần đã chạy; nhưng **chưa thể nói "freeze được"**: kit 0.15.3 có lỗ High (gate tin chữ), `check --release` của MP573 FAIL (9), và toàn bộ phần X phải chạy lại trên r4.
