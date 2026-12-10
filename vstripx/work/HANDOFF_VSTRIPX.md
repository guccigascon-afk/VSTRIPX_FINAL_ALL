# HANDOFF V-STRIP X | 2026-12-10 r3 (agent mới nhận việc, không cần hỏi Thang)

> Đóng gói audit 2026-12-10: vào cửa `/mnt/project-files/AUDIT_HANDOFF.md`. File này là sổ việc dev; khi lệch, AUDIT_HANDOFF thắng.

## Goal
Ship V-STRIP X theo `vstripx/PLAN_VSTRIPX_v4_LOCK.md` (v4.1). Sub-goal: case study Gear Mod Kit 0.15.2 (work/CASE_STUDY.md, đã có phần r3 + đề xuất kit; thread "Sửa Gear Mod Kit từ case study" đang làm 0.15.3).
Chain khóa: MP573 (LINE, SW4 30, trim P1 ±10 dB) -> LA502 opto + MU524 vari-mu (1 CV, Timing F/S/A) [SC: Stock 235 / HPF 90 / 90+6k] -> TS500 (VDLTS500 0.1.6, frozen, knob Drive) -> TGL output driver. Controls: Gain, Compress, Drive, Output, Timing, SC.

## Bản hiện hành = 0.1.0-r3 (CMake vẫn 0.1.0)
- `x/VDLVStripX_0_1_0r3_src.zip` (+ `_linux_vst3.zip`): r2 + `source/mp573/gmk_dk_runtime.h` 9d37f681 (fast-path giữ lõi T1/T2 chính xác). Không file nào khác đổi.
- MP573 canonical cho same_files arg 4: `x/r3/MP573X` (Source/ = runtime 9d37f681, mp573_dk.h fac5c508, mp573_trim.h 156f821e).
- Bằng chứng: `x/r3/evidence/` (audit4b_r3b_*, audit4b_r2neg_30 = negative control, fastpath_*, cpu_r2_vs_r3b, verify_x_r3b, ctest_r3b, vst3_validator_r3b, pluginval_s10_r3b, la502_xcheck, same_files_r3b_partial). Sổ MP573 mới nhất: `x/r3/DECISIONS_MP573.md` (bản đầy đủ từ zip + mục r3; work/DECISIONS_MP573.md là bản cũ 12-03, đã gắn SUPERSEDED).
- r2 không dùng nữa (fast-path xóa H2 lõi LF). Bản PC `0_1_1wip` bỏ.

## Trạng thái (đã chạy lại trên cloud 2026-12-10)
| Khối | Trạng thái |
|---|---|
| r2 rerun từ zip | ctest 3/3, verify_x 16 PASS (trùng số), validator 47/47, pluginval s10 SUCCESS |
| Offset −0,25 dB | ĐÓNG: audit thiếu `--rs 150 --load OUT_P,OUT_N=24k`; có tải 0,000 dB |
| MP573 fast-path | ĐÓNG r3b: audit-4b có tải 1 kHz ×5, 20 Hz ×3, 30 Hz ×2, 15 kHz ×2, 50 Hz ×4 PASS (xem DECISIONS_MP573) |
| X r3b regate | ctest 3/3, verify_x 16 PASS, validator 47/47, pluginval s10 SUCCESS; same_files 19/19 PASS (donor kéo từ PC về `pc_mirror/`, `x/r3/evidence/same_files_r3_19of19.txt`) |
| CPU X (Xeon cloud, stereo) | 48k nominal 22,8 % (r2 17,8), gain+10 26,7, gain+10 lvl+5 40,2; 96k nominal 40,2; 96k gain+10 lvl+10 130 % (vùng clip MP573, như r2) |
| LA502 | 78/78 trị số khớp schematic Rev 2.1; topology La502.h khớp. Không viết .net (không đổi DSP) |
| Windows build, DAW nghe, ABX | NOT RUN, cần máy Thang: `x/r3/WINDOWS_BUILD_ABX.md` |
| `gmk check` MP573 | 0.15.3 PASS rc 0 (`x/r3/MP573_gate_root.zip`, `x/r3/evidence/gmk_check_MP573_0153_PASS.txt`); Gate `dsp:` giờ trỏ header X |

## Việc mở (thứ tự)
1. Windows build + pluginval + bench trên BATROC (lệnh trong WINDOWS_BUILD_ABX.md). Copy `x/r3/MP573X/Source/gmk_dk_runtime.h` cả vào MP573DK độc lập nếu còn ship nó (cùng bug).
2. Thang nghe 6 bài (10 phút); ABX r2 vs r3b chỉ khi còn nghi bài 2.
3. (đóng) same_files 19/19.
4. ACCEPT_SRC S002–S004 (`x/r3/DECISIONS_MP573.md`): đóng, không cần Thang duyệt (ghi trong sổ). Freeze sau audit + nghe thử.

## Bẫy
- MP573: P2 = 0.11287; OS 2x khi host < 88.2k; glide P1; fast-path r3b (lõi chính xác, guard BJT 0,35 Vt, Newton tol 1e-7). Kit emit bỏ fast-path. audit-4b phải có `--rs 150 --load OUT_P,OUT_N=24k` và 20/30 Hz.
- TGL 1.3.3: TS500 4x ở ≥ 88.2k (cặp B riêng); PDC 76; bug drive2x() Strip.h:216 còn trong TGL gốc.
- SC = ColourStrip G2 canonical + Stock 235, không tự chế bell.
- Cloud setup: apt ngspice + JUCE deps + xvfb + libgtkmm-3.0-dev; gỡ python3-scipy apt, `pip install scipy`; JUCE 8.0.12 clone; pluginval release zip; vst3sdk validator.
