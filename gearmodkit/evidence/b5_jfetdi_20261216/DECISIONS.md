# VDL_JFETDI (Original Class-A JFET + BJT + XFMR DI/Preamp) | Sổ

Sổ duy nhất của Project. Bảng Netlist và mục Block do `gmk.py lock` ghi; phần còn lại viết một lần, sửa khi đổi.

## Gate

- board: MAIN
- map: sync_map.tsv
- lib: spice/models.lib
- sources: sources/manifest.tsv
- mod: none
- dsp: dsp/source/jfetdi_dk.h@MAIN
- emit: dsp/source/jfetdi_dk.h --in IN --out OUT
- dsp_src: dsp/source/*

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| VDL_JFETDI R1 | `netlist/VDL_JFETDI_R1.net` | 882efd0c | 2026-12-15 | golden |

## Đích và cách đo (chốt 2026-12-16)

- Tham chiếu: Thiết kế mới V Doan Audio Class-A JFET + BJT + Transformer DI/Preamp trên nguồn đơn +24 V (`netlist/VDL_JFETDI_R1.net`, đối chiếu chuẩn mạch bằng `ngspice` qua `audit-diff` và `dk verify-cpp --oracle-spice`).
- Sound brief:
  1. Ở mức nhỏ (−20 dBu): sạch, băng thông phẳng toàn dải, tăng ích khoảng +10.8 dB tại P1=0.5 (SW1=LO).
  2. Công tắc Pad SW1 (LO = 0 dB bypass, HI = −12 dB chia áp 30k/10k) giữ độ sạch cho nguồn nóng.
  3. Khi đẩy mức vào (−10 đến 0 dBu): tầng JFET 2N5486 Class-A nén mềm tự nhiên (giảm gain ~0.74 dB tại 0 dBu), giàu hài bậc 2 ấm áp.
  4. Tầng đệm BC550C emitter-follower kéo biến áp ra T1 1:1 (15 H, DCR 50/50 Ω, k=0.999) vào tải 10 kΩ giữ transient chắc, không sụp tải.
  5. Không phát sinh aliasing nghe được ở 15 kHz; CPU stereo mục tiêu ≤ 25% một nhân ở 48/96/192 kHz.
- Điều kiện: IN → OUT tải 10 kΩ, nguồn V+ = +24 V, cấu hình mặc định `SW1=LO, P1=0.5`, cấu hình phụ `SW1=HI` (Pad −12 dB).
- Mốc mức của donor: 1.0 FS = 1 V tại IN/OUT; mức kiểm tra chuẩn −20, −10, 0 dBu.

## Bản đồ linh hồn (AGENTS › HW)

| Khối linh hồn | Tai nghe gì | Đại lượng + mức | Dữ liệu cần | Số đích có (nguồn) |
|---|---|---|---|---|
| Tầng khuếch đại JFET `J1` (`2N5486`) | Ấm bậc 2, nén mềm Class-A khi đẩy drive | DC OP (`VD≈14.2 V, VS≈2.5 V`), THD @ −20/−10/0 dBu | Model SPICE `2N5486` (`VTO`, `BETA`, `LAMBDA`) | `kit/models/audio_std.lib` (`ds_fairchild_2n5486`) |
| Tầng đệm BJT `Q1` (`BC550C`) | Đệm trở kháng thấp kéo biến áp, sạch ở mức định mức | DC OP (`VB≈11.7 V, VE≈11.0 V`), THD @ −20/−10/0 dBu | Model SPICE `BC550C` (`BF`, `IS`, `VAF`, `IKF`) | `kit/models/audio_std.lib` (`ds_nexperia_bc850c`) |
| Biến áp ra `T1` (`XFMR 1:1`) | Roll-off LF nhẹ theo Lm và HF theo độ ghép k | FR 20 Hz–20 kHz, suy hao DCR | `T1_LM=15 H`, `T1_DCR_P/S=50 Ω`, `T1_K=0.999` | Thông số thiết kế nội bộ (`sync_map.tsv`) |

## Gap map

| Khối của đích | Donor có gì | Khoảng cách | Móc sẵn có | Phụ thuộc gap |
|---|---|---|---|---|
| Input Pad `SW1` (0/−12 dB) | Thiết kế gốc (`R1=30k, R2=10k, SW1`) | Không | `SW1` SPDT | Không |
| JFET Gain `J1` (`2N5486`) | Thiết kế gốc | Không | `P1` 10kA sau `C2` | Model `2N5486` UNVERIFIED |
| BJT Buffer `Q1` (`BC550C`) | Thiết kế gốc | Không | `RE=3k3` | Model `BC550C` UNVERIFIED |
| Output XFMR `T1` (1:1) | Thiết kế gốc | Không | `T1` 1:1 → `RLOAD=10k` | Thông số `T1_*` thiết kế |

Đã tìm: Sử dụng thư viện model chuẩn của kit (`slim_r6/kit/models/audio_std.lib`) cho `2N5486` (`ds_fairchild_2n5486`) và `BC550C` (`ds_nexperia_bc850c`); mạch là thiết kế gốc V Doan Audio nên không có donor thương mại cần sửa mod (`mod: none`).
Thứ tự block: 1. Toàn mạch `VDL_JFETDI_R1` — chốt golden netlist, không mod (`mod: none`).

## Gap

| Gap | Nghe ra? (lệnh) | Dây chuyền (bậc: nguồn → có gì) | Đang dùng | Trạng thái |
|---|---|---|---|---|
| `2N5486` model UNVERIFIED | `audit-diff` (dGain ≤ 0.001 dB, dH ≤ 0.17 dBc) | 1: Central Semi/Fairchild datasheet (`ds_fairchild_2n5486` trong kit, curve-check max 6.12%, median 3.53% PASS (`evidence/curve_2N5486.txt`)) | Card `2N5486` từ `audio_std.lib` | mở (UNVERIFIED, dưới ngưỡng) |
| `BC550C` model UNVERIFIED (IRB/RBM bỏ qua ở DK) | `audit-diff` (OP `Q1_E` lệch −0.57 mV < 1.0 mV; THD dH ≤ 0.17 dBc) | 1: Nexperia BC850C / Philips BC550 (`ds_nexperia_bc850c` trong kit, curve-check Ic 1.73%, hFE 4.46% PASS (`evidence/curve_BC550C.txt`)) | Card `BC550C` từ `audio_std.lib` | mở (UNVERIFIED, dưới ngưỡng) |

- D2 2N5486 UNVERIFIED: dưới ngưỡng (`evidence/audit_diff.txt`: dGain <= 0.001 dB, dH <= 0.17 dBc; `evidence/verify_cpp.txt`: oracle ngspice diff 0.0037 dB).
- D2 BC550C UNVERIFIED: dưới ngưỡng (`evidence/audit_diff.txt`: OP Q1_E -0.57 mV, dH <= 0.17 dBc).

## Block

### VDL_JFETDI R1 DSP Oracle & Product 4b — PASS (netlist VDL_JFETDI R1 882efd0c)

- Chạy lại 16/12 bằng kit 0.16.26 (os-pick chấm bằng nhạc, so Oracle 16x). Lượt 0.16.24 (kiểm toán đối kháng): Bản trước dùng `--linearize Q1`: ở P1=1, +6 dBu lệch Oracle −24 dB null, NMR +20,3 dB (nghe ra). Nay KHÔNG linearize.
- `audit-diff` (`evidence/audit_diff.txt`): PASS.
- `dk verify-cpp --oracle-spice` (`evidence/verify_cpp.txt`): BYPASS null −158,23 dB, PAD12 −196,40 dB; ngspice lệch gain 0,0007 dB, hài tối đa 0,22 dB.
- `os-pick` (`evidence/os_pick_20261216.txt`): 8x NMR −13,9 dB; 4x +0,7 dB (vượt sát, solo nốt 3,1 kHz ở +6 dBu); 2x +18,4 dB.
- `audit-4b` 1 kHz, 5 kHz ở −20/−10/0/+6 dBu (`evidence/audit4b_1k.txt`, `evidence/audit4b_5k.txt`) và P1=1 ở 0/+6/+10 dBu (`evidence/audit4b_1k_P1max.txt`): 0 dòng SỬA. Đối chứng âm `output=+1 dB` (`evidence/negctrl_output1.txt`): FAIL đúng.
- CPU stereo 12 điểm (`evidence/cpu_product.txt`): 15,50–28,39 % một nhân Xeon cloud đang bận (0.16.25 cùng DSP đo 13,71–25,11 % lúc vắng hơn). Kit 0.16.26: trên 25 % là WARN, không còn FAIL (A/B xen kẽ với bản 0.16.24 cùng giờ: 15 kHz nhẹ hơn 5–16 %, 1 kHz như nhau).
- VST3 Linux, JUCE 8.0.12, `pluginval` s10 (`evidence/pluginval.txt`): SUCCESS.

## Trả lại từ DSP
