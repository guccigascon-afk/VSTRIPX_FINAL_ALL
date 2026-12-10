# AUDIT HANDOFF — V-STRIP X 0.1.0-r3 + Gear Mod Kit 0.15.3 (2026-12-10)

> **CẬP NHẬT CUỐI (2026-12-10 tối): bản mới nhất là r4b, không phải r3.** Đọc `vstripx/x/r4/STATUS_FINAL.md` trước (cái đã chạy / chưa kiểm / giới hạn). Phần dưới đây mô tả r3 và vẫn đúng cho r3; r4b = r3 + MP573 1x host ở ≥88,2 kHz, cập nhật pot Sherman-Morrison, Newton nới, bypass từng khối + SC Off, pad cố định −16 dB trước LA502/MU524, AVX2.
> Anchor r4b: `x/r4/VDLVStripX_0_1_0r4b_src.zip` sha256 f1db1603761b01f7…, `x/r4/VDLVStripX_0_1_0r4b_linux_vst3.zip` 5dba69ff9db98a4c…. MP573 `mp573_dk.h` fac5c508 và `mp573_trim.h` 156f821e giữ nguyên so với r3; `gmk_dk_runtime.h` ĐỔI 9d37f681 → 4b9ddb5f (Sherman-Morrison, có chủ đích).
> **Chưa chạy lại cho r4b:** audit-4b với oracle ngspice, pluginval/validator trên MSVC, same_files, nghe/ABX. Các mục C1–C10 và điểm yếu bên dưới nói về r3. Kết quả audit đối kháng (`AUDIT_REPORT.md`) cũng chạy trên r3. CPU r4b đo trên MSVC máy Thang: 28 % ở 48k nominal, 95 % ở Gain 10 Level 10 (mục tiêu 10 %/25 % không đạt).
> Việc PC: thư mục `vstripx_r4` còn nằm trên máy Thang, Thang tự xoá. Mục "PC đang lỗi thời" bên dưới đã cũ.


Một cửa vào cho agent audit đối kháng (skill `gmk-adversarial-audit`). Không tin số nào trong file này: mỗi dòng có lệnh tái hiện. Mọi đường dẫn tương đối tính từ `/mnt/project-files/`.

## 1. Goal
- **V-STRIP X**: channel strip VST3 ghép từ donor đã khóa, theo `vstripx/PLAN_VSTRIPX_v4_LOCK.md` (v4.1). Chain: MP573 Line (SW4 30, trim P1 ±10 dB) → LA502 opto + MU524 vari-mu (1 CV, Timing F/S/A) [SC Stock 235 / HPF 90 / 90+6k] → TS500 (VDLTS500 0.1.6, knob Drive) → TGL 1.3.3 output driver. Knob: Gain, Compress, Drive, Output; switch Timing, SC. Strip không có netlist riêng: mỗi khối giữ netlist/sổ của donor.
- **Gear Mod Kit 0.15.3**: bản vá 0.15.2 từ case study V-STRIP X (`gmk/CHANGELOG_0.15.3.md`).
- Đích audit: quyết định freeze được hay chưa. Chưa có ai nghe, chưa build Windows.

## 2. Bản canonical (sha256, 16 ký tự đầu)
| Thứ | Đường dẫn | sha256 |
|---|---|---|
| X src r3 | `vstripx/x/VDLVStripX_0_1_0r3_src.zip` | 90ab95fd7ea7f166 |
| X VST3 Linux r3 | `vstripx/x/VDLVStripX_0_1_0r3_linux_vst3.zip` | e3865fb8df946c4b |
| MP573 trong X | `vstripx/x/r3/MP573X/Source/` gmk_dk_runtime.h / mp573_dk.h / mp573_trim.h | 9d37f681a445ce48 / fac5c508cd890f42 / 156f821efb80f4b9 |
| MP573 netlist R2, models, sync_map, nt.cpp | trong `vstripx/x/mp573_reemit/MP573_X_reemit.zip` | a4debad9321cde0c (netlist MP573_R2 42b27d1c) |
| Kit full / slim | `gmk/gearmodkit_0.15.3_full.zip` / `_slim.zip` | bf443b08774d7d53 / a4a943ffbbd5c5eb |
| Patch 0.15.2→0.15.3 | `gmk/gmk_0.15.2_to_0.15.3.patch` | 5d8a44bdc6e16825 |
| Donor TGL 1.3.3 (kéo từ PC hôm nay) | `vstripx/pc_mirror/work/TGL_Levels_1.3.3.zip` | 4be897f914e1b1ee |
| Donor TS500 0.1.6 | trong kit full zip `gearmodkit/VDLTS500_0_1_6/` | (theo zip) |
| Donor MU524 1.2.1 (kéo từ PC) | `vstripx/pc_mirror/ext/mu524/VDLMU524_Hardware_1_2_1_Source.zip` | c83e025237b6c733 |
| Root `gmk check` MP573 chạy được | `vstripx/x/r3/MP573_gate_root.zip` (giải nén, cd `DSP Proj in prog/V STRIP NAVY BLUE DSP/work`) | caa5ff011bcc2f85 |

Sổ hiện hành: `vstripx/x/DECISIONS_X.md` (mới hơn bản trong src zip), `vstripx/x/r3/DECISIONS_MP573.md`, `vstripx/work/HANDOFF_VSTRIPX.md` (sổ việc dev), `vstripx/work/CASE_STUDY.md`. Trạng thái từng file trong `x/`: `vstripx/x/README.md`. SUPERSEDED (giữ làm bằng chứng): plan v1/v2/v3, `work/DECISIONS_MP573.md`, zip r1 và r2, runtime trong `mp573_reemit/`.

## 3. Tuyên bố → bằng chứng → lệnh tái hiện (cloud)
Cột "Đã chạy" = trạng thái thật ở các thread trước. Không dòng nào được audit độc lập.

| # | Tuyên bố | Bằng chứng | Tái hiện | Đã chạy |
|---|---|---|---|---|
| C1 | X r3 build Linux, ctest 3/3 (native_check alloc 0, sc_check, callback_check) | `x/r3/evidence/ctest_r3b.txt` | unzip src r3; `cmake -B b -S vsx -DCMAKE_BUILD_TYPE=Release -DVDL_JUCE_DIR=<JUCE 8.0.12>`; `cmake --build b -j`; `ctest --test-dir b` | có (cloud) |
| C2 | verify_x 16 PASS / 0 FAIL, số trùng r2 | `x/r3/evidence/verify_x_r3b.txt` | `python3 vsx/tests/verify_x.py b/render x <ts500_render>`; cần build thêm render ablation `_TAPE/_DRIVER/_TAPE_DRIVER/_ID/_ID_PRE` và `ts500_render` (xem docstring verify_x.py, CMake không build chúng) | có |
| C3 | VST3 Steinberg validator 47/47, pluginval 1.0.4 strictness 10 SUCCESS | `x/r3/evidence/vst3_validator_r3b.txt`, `pluginval_s10_r3b.txt` | `validator <V-STRIP X.vst3>`; `pluginval --strictness-level 10 --validate-in-process --validate <.vst3>` (xvfb) | có |
| C4 | Donor byte-identity 19/19 PASS | `x/r3/evidence/same_files_r3_19of19.txt` | `python3 vsx/tests/same_files.py <TGL_Levels_1.3.3> <VDLTS500_0_1_6> <VDLMU524_Hardware 1.2.1> x/r3/MP573X` (donor ở mục 2) | có hôm nay |
| C5 | MP573 r3b = oracle ngspice (audit-4b có tải): 1 kHz −10…+26 dBu, 20 Hz 4/10/20, 30 Hz 4/14, 50 Hz, 15 kHz đều PASS null ≤ −60 | `x/r3/evidence/audit4b_r3b_{1000,20,30,50,15000}.txt` | unzip MP573_X_reemit.zip; chép `x/r3/MP573X/Source/*` vào `dsp/source/`; `g++ -O2 -std=c++17 nt.cpp -Idsp/source -o nt`; chạy `x/r3/evidence/a4b.sh` (sửa đường dẫn kit). Bắt buộc `--rs 150 --load OUT_P,OUT_N=24k` | có, **bằng kit 0.15.2** |
| C6 | Negative control: runtime r2 (1572142e, lõi bị tuyến tính hoá) FAIL ở 30 Hz | `x/r3/evidence/audit4b_r2neg_30.txt` (+4 dBu null −55,4 qua; +14 dBu null −49,8 FAIL, H2 −57,2 vs −89,1 dBc) | như C5 với runtime `mp573_reemit/gmk_dk_runtime.h` | có |
| C7 | Offset −0,25 dB MP573 = audit thiếu `--rs/--load`; có tải 0,000 dB | `x/r3/evidence/audit4b_50_load_vs_noload.txt` | audit-4b 50 Hz +20 dBu, có và không `--rs/--load` | có |
| C8 | CPU X r3b 48k nominal 22,8 % một core (r2 17,8 %), 96k gain+10 level+10 130 % | `x/r3/evidence/cpu_r2_vs_r3b.txt` | `b/bench 48000 10 [gain=10] [level=..]`, chạy xen kẽ r2/r3 cùng máy | có (Xeon cloud, jitter ~±20 %) |
| C9 | LA502: 78/78 trị số header = schematic Sound Skulptor Rev 2.1 | `x/r3/evidence/la502_xcheck.txt`, script `la_xcheck.py`, ảnh `x/la502/LA502_src.zip` | `python3 la_xcheck.py <VtrcLa502Constants.h>` | có; bảng trị số trong script do agent **đọc ảnh bằng mắt** |
| C10 | `gmk check` MP573 (0.15.3) PASS: netlist 42b27d1c, audit, sources 7/7, check_sync header X fac5c508, search_log | `x/r3/evidence/gmk_check_MP573_0153_PASS.txt` | giải nén `MP573_gate_root.zip`; `python3 -I gmk.py check . --decisions docs/DECISIONS_MP573.md` | có hôm nay, rc 0 |
| K1 | Kit 0.15.3: test_v0153.py 23 check PASS; trên 0.15.2 20 FAIL / 3 PASS (3 là control) | `gearmodkit/evidence/selftest_0.15.3_2026-12-10.txt` trong full zip | `python3 -I gearmodkit/kit/tests/test_v0153.py` trên 0.15.3 và 0.15.2 | có |
| K2 | selftest --fast PASS (0.15.2 147 ok, 0.15.3 148 ok); full 233 PASS, 1 FAIL K3 timeout | như K1 | `gmk.py selftest --fast` (~3,5 phút), full > 15 phút / 4 core | có |
| K3 | MP573 fast-path BJT CE: Newton 19200 → 0, null −94,8 dB | `gearmodkit/evidence/fastpath_mp573_2026-12-10.txt` | xem file | có |

## 4. Điểm yếu đã biết (nên tấn công trước)
1. **MU524 version**: zip tên 1_2_1 nhưng file VERSION bên trong ghi 1.2.0 (header ghi 1.2.1). same_files khớp byte với zip này; chưa kiểm zip là bản 1.2.1 thật.
2. **Nguồn gốc binary**: log pluginval r3/r3b ghi đường build `/home/claude/w/r2/vsx/build/...`: r3b được build trong thư mục r2 sau khi thay runtime. `.so` trong zip r3 không có bằng chứng sha nối với src zip r3. Cần build lại từ src zip r3 sạch.
3. **audit-4b MP573 chạy bằng kit 0.15.2**, header `mp573_dk.h` emit bởi 0.15.2 nên không có stamp `// gmk dk circuit`. Chưa chạy audit-4b dưới 0.15.3; chưa biết 0.15.3 `--dsp` phản ứng thế nào với header không stamp.
4. **K3 timeout** selftest full: TS500 verify-cpp > 120 s, tái hiện cả trên 0.15.2 (124 s). Chưa chứng minh là tốc độ máy chứ không phải treo.
5. **CPU r3 tăng**: +5 điểm @48k nominal so r2, 96k vùng clip 130 % (không realtime). Không có ngưỡng CPU trong plan; Windows chưa đo.
6. **LA502 không có `.net`**: chỉ đối chiếu trị số + topology bằng mắt; luật OC1 (LDR) và DCR T1/T2 UNVERIFIED. LA502 trong X = byte-copy TGL 1.3.3.
7. **2 ACCEPT_SRC** (`x/r3/DECISIONS_MP573.md`, S002/S003, S004): chấp nhận nguồn text vì ảnh GroupDIY không có số liệu mạch. Gate chỉ đếm là thông báo, không FAIL. Thang không cần duyệt riêng (ghi trong sổ). Auditor có thể mở `pc_mirror/work/sources/ev/` để kiểm.
8. **`gmk check` MP573 chỉ PASS sau 2 chỉnh hôm nay**: Gate `dsp:` đổi từ MP573DK độc lập cũ (d3c0ffad, không stamp) sang header X (`dsp/source/`, fac5c508), và dùng `models_dk.lib` b1b0cdff của emit. `spice/models_dk.lib` trên PC (bb7098f2) là thẻ Cordell PROXY cũ, khác thẻ 2N6488 Rev.16 đã emit: PC lỗi thời, đừng dùng. Gate in `audit4b_LINE30_15k_2x.txt => SỬA` (bằng chứng cũ 0.15.2, lỗi ear >Nyquist) nhưng không tính FAIL.
9. **MP573DK độc lập** (`pc_mirror/work/dsp/MP573DK`, runtime be5177fe) vẫn mang fast-path tuyến tính hoá lõi (cùng lỗi r2). Không nằm trong X, nhưng nếu ship riêng là ship lỗi.
10. **Lõi biến áp T1/T2**: target-fit (sách + spec), không có capture máy thật. Tự tin 4/5 chỉ là so với oracle, không phải so với phần cứng.
11. **Gate đổi sau khi chạy**: 7 lần, liệt kê trong `DECISIONS_X.md` mục "Gate corrections". Đáng kiểm từng cái có phải nới để qua hay không.
12. **Lỗi sổ đã sửa hôm nay** (dấu hiệu sổ cũ không đáng tin): DECISIONS_X ghi verify_x "18 PASS" trong khi file bằng chứng r1 có 16; HANDOFF ghi ACCEPT_SRC ở DECISIONS_X (thật ra ở DECISIONS_MP573); `same_files_r3b_partial.txt` ghi "12 TGL files" (thật là 9 TGL + OutputDriver + 2 MU524); `audit4b_r3_1000.txt` rỗng 0 byte (bản r3 trước r3b, đã thay bằng r3b).
13. **Chưa làm**: Windows build, DAW nghe, ABX (`x/r3/WINDOWS_BUILD_ABX.md`). Không có bằng chứng tai người nào.

## 5. Cloud setup (đã dùng)
`apt-get update && apt-get install ngspice xvfb libgtkmm-3.0-dev` + deps JUCE Linux (alsa, freetype, x11, xrandr, xinerama, xcursor, gl); gỡ `python3-scipy` apt rồi `pip install scipy` (python `-I` + numpy 2 làm scipy apt gãy); `git clone --branch 8.0.12 JUCE`; pluginval 1.0.4 release zip; build `validator` từ vst3sdk. Wrapper `--vst3validator` của pluginval hỏng trên Linux (đưa đường .so), chạy validator trực tiếp.

## 6. Còn cần máy Thang (BATROC), sau audit
- Windows build + ctest + pluginval + bench, cài VST3, nghe 6 bài (10 phút), ABX r2 vs r3b nếu bài 2 còn nghi: `vstripx/x/r3/WINDOWS_BUILD_ABX.md`.

## 7. Đồng bộ PC ↔ project files (kiểm 2026-12-10)
- Ngoài thư mục V STRIP, đã kéo `vstripx/pc_mirror/ext/`: MU524 1.2.1 source zip, 4 PDF MP573 (schematic, partslist, setup, manual), Cordell-Models.txt.
- Đã kéo từ PC lên `vstripx/pc_mirror/work/` (116 file, 5,6 MB, bản chụp chỉ đọc): TGL_Levels_1.3.3.zip, MP573DK độc lập, reports/evidence/sources MP573 (datasheet 2N6487, ev S001–S014), spice/models_dk.lib, các sổ cũ trên PC. Không kéo: TGL_Levels_1.3.0.zip, `0_1_1wip` (bỏ), MP573DK `bin/`, dossier v1.
- **PC đang lỗi thời**, chưa có: X r3 (src, VST3, `x/r3/`), kit 0.15.3, `PLAN_VSTRIPX_v4_LOCK.md`, `x/DECISIONS_X.md` mới, `x/r3/DECISIONS_MP573.md`. Thư mục PC còn `gearmodkit` 0.15.2 và `VDLVStripX_0_1_1wip_src.zip` (bỏ). Chưa ghi gì xuống PC (không cần cho audit; PC chỉ cần r3 khi build Windows).
