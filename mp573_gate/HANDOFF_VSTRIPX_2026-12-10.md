# HANDOFF V-STRIP X | 2026-12-10 (agent mới nhận việc, không cần hỏi Thang)

## Goal
Ship V-STRIP X theo `vstripx/PLAN_VSTRIPX_v4_LOCK.md` (v4.1). Sub-goal: case study Gear Mod Kit 0.15.2 theo template kit (work/CASE_STUDY.md).
Chain khóa: MP573 (LINE, SW4 30 cố định, trim P1 ±10 dB) -> LA502 opto + MU524 vari-mu (1 CV, Timing F/S/A) [SC: Stock 235 / HPF 90 / 90+6k] -> TS500 (VDLTS500 0.1.6, frozen Mid/15"/EQ~, knob Drive) -> TGL output driver.
Controls: Gain, Compress, Drive, Output, Timing, SC. Còn lại đóng cứng. Fork từ TGL_Levels 1.3.3.

## File (bản lâu dài)
- project files `vstripx/x/`: DECISIONS_X.md, VDLVStripX_0_1_0_src.zip + linux_vst3.zip (bản đã gate), VDLVStripX_0_1_1wip_src.zip (0.1.0 + header MP573 mới, CHƯA gate đủ), mp573_reemit/ (MP573_X_reemit.zip = docs/netlist/spice/dsp/nt.cpp/verify_cpp/audit4b; mp573_dk.h fac5c508, gmk_dk_runtime.h 1572142e (kit 0.15.2 + fast-path port), gmk_dk_runtime_kit.h gốc), la502/LA502_src.zip (ảnh render schematic s-1..3).
- PC `work\dsp\`: cùng các zip trên; `work\docs\DECISIONS_X.md`, `work\CASE_STUDY.md`.

## Trạng thái
| Khối | Trạng thái | Bằng chứng |
|---|---|---|
| X 0.1.0 | PASS: verify_x 18/18, ctest 3/3, Steinberg validator 47/47, pluginval strict10, same_files 19/19 | src zip evidence/ |
| MP573 re-emit | `gmk dk match` -> models_dk.lib b1b0cdff (2N6488 card Rev.16); emit LINE30 config `SW4?30=HI,RLY1?=LO,SW1=LO,RLY2?=HI,RLY3?=LO,P2=0.11287`, netlist MP573_R2 42b27d1c, 35 state/14 nl port | mp573_reemit zip |
| verify-cpp | null −160 dB, ngspice gain −0.138 vs −0.139 dB PASS (chạy KHÔNG --load/--rs do bug kit) | verify_cpp_LINE30_X.txt |
| fast-path vs kit runtime | null −125..−63 dB (1k −10..+26, 50 Hz/15k +20 dBu), 0 Newton fail; ~9x nhanh ở mức thường | nt.cpp |
| audit-4b header mới | 1 kHz −10/0/+10/+20 dBu: null −112.5/−111.7/−105.0/−89.3 PASS (−60). +26 dBu, 50 Hz +20, 15 kHz +20: CHƯA XONG (bị dừng vì tắt máy) | audit4b_X_1000_partial.txt |
| X với header mới | verify_x 16 gate PASS; CPU 48k 17.2% nominal / 39.5% gain10+level5 / 65.5% gain10+level10; 96k 31.8/60.6/117.8 | evidence/verify_x_mp573reemit.txt, cpu_X_mp573reemit.txt |
| X với header mới: build/ctest/validator/pluginval/same_files | CHƯA CHẠY lại. same_files sẽ DIFF mp573_dk.h + gmk_dk_runtime.h: cập nhật pin canonical = mp573_reemit/ | — |
| LA502 netlist | CHƯA viết. Nguồn: schematic Rev 2.1 (LA502 Opto DSP/la502 Opto schematics), đã đọc trang 1–2 (topology dưới). Cross-check trị số với TGL `source/dynamics/VtrcLa502Constants.h` (sinh từ vtrc_fuse_r3.net R3 33e0be39; file .net đó không có) | la502 zip |

## Việc mở (thứ tự)
1. audit-4b phần còn lại (1k +26, 50 Hz +20, 15k +20; P1 0.5) với ntA (fast-path) vs oracle 8x: `gmk audit-4b`, null −60.
2. Rebuild X 0.1.1, ctest, vst3 validator trực tiếp (wrapper pluginval truyền .so -> fail giả), pluginval strict 10, cập nhật same_files pin, DECISIONS_X + DECISIONS_MP573 (DSP section) + case study.
3. LA502_R1.net (kit format như MP573_R2.net): trang 1 audio (T1 1:1 + R1 12k, R2 22k -> Side Chain, SW1b ratio R3/R4 1k, OC1b LDR, R5 100k, U1b R6 100k/C4 47p/P1 4k7C/R7 47R/C5 1000u, 7 buffer x 12R R8–R14 -> TP1 -> T2 1:2 + R17 1k, R16 4k7 bus feed); trang 2 SC (P2 100kB, R19 2M2, U5b R21 47k/C14 470p/R20 470R+C13 100u, R22 2k2, HPF SW3 C15 10u/C16 22n/R23 2M2/R24/R25 68k, rectifier U6a R26/R27 10k D2/D3 1N914 R28 4k7, R29 100k, TP3 C17 100n via J111 SW4b R30/R31 100k, C18 220n, R32 2M2, U6b D4 -> OC1a LED, P3 2k2, R33 1k). Loại PSU/meter/relay coil, ghi trong header. Trang 3 chưa xem (có lẽ GR meter). `gmk check`. Không viết được thì ghi gap.
4. Windows build trên PC (BATROC: chưa có pluginval/ngspice; doctor kit không thấy MSVC/JUCE).
5. DAW/ABX. 2 dòng ACCEPT_SRC trong DECISIONS_X chờ Thang.

## Bẫy
- MP573: P2 = 0.11287 (re-fit với card mới, không phải 0.11162 cũ). OS 2x khi host < 88.2k. Glide P1. Fast-path (dvNorm<0.35, guard vbc BJT, Newton tol 1e-7) phải giữ; kit emit bỏ fast-path (bug kit).
- TGL 1.3.3: TS500 phải chạy 4x host ở ≥88.2k (cặp B riêng); PDC 76; bug unsequenced drive2x() Strip.h:216 (cũng còn trong TGL gốc).
- SC = ColourStrip G2 canonical + Stock 235 (R18‖R19·C15 MU524), không tự chế bell.
- CPU 77% từng báo là do đỉnh ~+28 dBu vượt clip, không phải blocker.
- Bug kit 0.15.2: ear --thd > Nyquist, không có migrate, doctor miss MSVC/JUCE, dk emit bỏ fast-path, verify-cpp --load/--rs.
- Cloud setup: apt ngspice + JUCE deps + xvfb; JUCE 8.0.12 git clone; pluginval release zip; build vst3sdk validator (~5 phút).
